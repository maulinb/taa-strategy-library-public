import logging
import sys

import numpy as np
import pandas as pd
from tqdm import tqdm

from result import AlgoResult, ListResult
from utils_plotting import plot_standard_dashboard

logger = logging.getLogger(__name__)


def relabel_to_trading_days(index, trading_index, shift_months=0):
    """Relabel month-end labels to last trading days (Track W shared helper).

    Unifies the three hand-rolled month-end relabelings that grew up around
    the Nov 2026 #40 fix (calendar month-end labels landing on weekends /
    holidays, silently dropping ~30% of months from intersections):

    * ivol's positional decision-month shift (``strategy_ivol.py``):
      ``relabel_to_trading_days(idx, idx, shift_months=1)``.
    * pead's ``_relabel_to_trading_days`` (``strategy_pead.py``):
      ``relabel_to_trading_days(idx, px_daily.index)`` (``shift_months=0``).
    * tutor's groupby-tail(1) month-ends
      (``strategy_tutor_student_keller.py``, ``strategy_tutor_student.py``):
      ``relabel_to_trading_days(calendar_index, trading_index)`` where
      ``calendar_index`` is the resampled (``"ME"``) calendar month-end
      index — the helper maps each calendar label to the last trading day
      of its month, which is exactly the groupby-tail(1) set.

    Equivalence against all three hand-rolled spellings was verified on
    the live ``data/sp500_prices.parquet`` panel (7996x503,
    1995-01-03 -> 2026-10-09): ivol 382 months (including the 1994-12-31
    first decision label and the ``Date`` index name), pead 382 SUE
    months, tutor 382 months.

    Parameters
    ----------
    index : DatetimeIndex
        Labels to relabel — usually calendar month-ends, but any dates
        work: each label maps to the last trading day of its own calendar
        month.
    trading_index : DatetimeIndex
        Trading days (e.g. a daily price index, already restricted to
        rows with data). The last trading day of each calendar month is
        taken from this index.
    shift_months : int, default 0
        Positional shift of the relabeled labels, for decision-month
        semantics: with ``shift_months=1`` row m carries the previous
        row's month-end label (ivol: Bm is "held during month m", decided
        at end of m-1). Leading entries are filled with
        ``index[i] - MonthEnd(shift_months)``, matching ivol's original
        first-label convention (1994-12-31 for a 1995-01-31 first label).

    Returns
    -------
    DatetimeIndex
        Relabeled labels, with the input index name preserved. A label
        whose calendar month has no trading day in ``trading_index``
        keeps its own label (pead's fallback).
    """
    if shift_months < 0:
        raise ValueError("shift_months must be >= 0")
    index = pd.DatetimeIndex(index)
    trading_index = pd.DatetimeIndex(trading_index)
    _td = trading_index.to_series().groupby(trading_index.to_period("M")).tail(1)
    _td_by_p = pd.Series(_td.index.values, index=_td.index.to_period("M"))
    mapped = pd.DatetimeIndex([_td_by_p.get(p, d) for d, p in zip(index, index.to_period("M"), strict=True)])
    if shift_months:
        _s = mapped.to_series().shift(shift_months)
        for _i in range(shift_months):
            _s.iloc[_i] = index[_i] - pd.offsets.MonthEnd(shift_months)
        mapped = pd.DatetimeIndex(_s)
    mapped.name = index.name
    return mapped


class Algo(object):
    """Base class for algorithm calculating weights for online portfolio."""

    REPLACE_MISSING = False
    PRICE_TYPE = "ratio"

    def __init__(
        self,
        min_history_days: int = 0,
        min_history_months: int = 0,
        warmup_days: int = 0,
        warmup_months: int = 0,
        frequency: int = 1,
        **kwargs,
    ):
        """
        min_history_days / min_history_months:
            Explicit calendar-based minimum history requirement.
            Algo will compute the exact date when this requirement is satisfied.

        warmup_days / warmup_months:
            Additional execution delay after min-history is satisfied.
        """
        self.min_history_days = min_history_days
        self.min_history_months = min_history_months
        self.warmup_days = warmup_days
        self.warmup_months = warmup_months
        self.frequency = frequency
        self.kwargs = kwargs

        # Tracking dates
        self.first_all_valid_date = None
        self.min_history_offset_date = None
        self.warmup_offset_date = None
        self.first_allocation_date = None

    # ---------------------------------------------------------
    # VALIDITY DATE COMPUTATION
    # ---------------------------------------------------------
    def compute_validity_dates(self, X: pd.DataFrame):
        """
        Compute:
          1. first_all_valid_date: first date where all tickers have valid data
          2. min_history_offset_date: date when min-history requirement is satisfied
          3. warmup_offset_date: date when warm-up requirement is satisfied
        """

        # 1. First date where all tickers have data
        mask = X.notna().all(axis=1)
        if mask.any():
            self.first_all_valid_date = mask.idxmax()
        else:
            self.first_all_valid_date = None
            return  # cannot compute offsets

        # 2. Compute min-history offset date
        d0 = self.first_all_valid_date

        if self.min_history_days > 0:
            self.min_history_offset_date = d0 + pd.Timedelta(days=self.min_history_days)
        elif self.min_history_months > 0:
            self.min_history_offset_date = d0 + pd.DateOffset(months=self.min_history_months)
        else:
            self.min_history_offset_date = d0

        # 3. Compute warm-up offset date
        d1 = self.min_history_offset_date

        if self.warmup_days > 0:
            self.warmup_offset_date = d1 + pd.Timedelta(days=self.warmup_days)
        elif self.warmup_months > 0:
            self.warmup_offset_date = d1 + pd.DateOffset(months=self.warmup_months)
        else:
            self.warmup_offset_date = d1

    # ---------------------------------------------------------
    # PANEL CONTRACT (Oct 18, 2026)
    # ---------------------------------------------------------
    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        """
        Strategy-declared panel contract.

        The runner calls this hook — instead of guessing — to let the
        strategy declare how its price panel should be prepared before
        algo.run() is invoked.

        Default: trim to the common valid period. Drop any row where ANY
        ticker is NaN, so the backtest covers only dates where every
        ticker has data (e.g. SPY from 1993 + BIL from 2007 -> start
        2007). This is the correct behavior for strategies whose signals
        only need concurrently-valid data.

        Strategies that compute rolling indicators on FULL history and
        trim their own track record (e.g. PAA's 13-month SMA, which needs
        pre-trim month-ends) MUST override this to return the panel
        untrimmed (or trimmed by their own logic). Trimming the panel
        BEFORE indicator computation destroys the warmup history the
        indicators need: for any rolling window of length L it delays the
        first valid signal by up to L and silently changes every signal
        that reaches into the trimmed region.

        Exceptions honored by the default (panel returned untrimmed):
          - PIT_MANAGED_UNIVERSE=True: point-in-time stock pickers manage
            their own universe; the common-period filter would wipe out
            their entire panel.
          - SELF_LOADING=True: the strategy ignores the runner's panel
            entirely and loads its own data, so filtering it is pointless.

        This contract is part of each strategy's Algorithm Strat spec
        (docs/specs/<strategy>.md): the spec author declares the panel
        contract and the reviewer verifies it.
        """
        if getattr(self, "PIT_MANAGED_UNIVERSE", False) or getattr(self, "SELF_LOADING", False):
            return panel
        return panel.dropna(axis=0, how="any")

    # ---------------------------------------------------------
    # WEIGHTS / RETURNS ALIGNMENT (Oct 30, 2026, worktree only)
    # ---------------------------------------------------------
    @staticmethod
    def align_weights_returns(B, rets):
        """Trim weights and returns to their common date index.

        Some run_daily_direct strategies compute weights from one
        panel and returns from another (e.g. Bollinger/Keltner/
        Ichimoku: signals from turtle_etf_ohlc.parquet, returns from
        taa_prices.csv). The two panels can diverge by one session at
        the tail — in the Oct 30, 2026 run the turtle panel ran
        through 2026-10-29 while taa_prices ran through 2026-10-28
        — and a strict ``rets.loc[B.index]`` then raises KeyError and
        skips the whole strategy. Trimming to the intersection fixes
        only that tail edge: signals are causal, so every retained
        row is unchanged, and a dropped final signal has no
        next-day return in the returns panel to execute against
        under next-open execution.

        This is purely additive: it changes no existing Algo method,
        signature, or default. Callers must invoke it inside their
        own run_daily_direct — strategies that override run() to
        call run_daily_direct directly bypass Algo.run(), so placing
        this logic only in Algo.run() would not catch them.

        Parameters
        ----------
        B : pd.DataFrame
            Weights over time (index=dates).
        rets : pd.DataFrame
            Gross returns over time (index=dates).

        Returns
        -------
        (B, rets) : tuple of pd.DataFrame
            Both trimmed to their common index, in weights order.

        Raises
        ------
        ValueError
            If the two indexes share no dates.
        """
        common = B.index.intersection(rets.index, sort=False)
        if len(common) == 0:
            raise ValueError("No common dates between weights and returns panels; cannot align.")
        return B.loc[common], rets.loc[common]

    # ---------------------------------------------------------
    # PRICE CONVERSION (NO PRUNING)
    # ---------------------------------------------------------
    @classmethod
    def _convert_prices(self, S, method, replace_missing=False):
        """Convert prices to format suitable for weight or step function."""
        if method == "raw":
            r = {}
            for name, s in S.items():
                init_val = s.loc[s.first_valid_index()]
                r[name] = s / init_val
            X = pd.DataFrame(r)
            if replace_missing:
                X.iloc[0] = 1.0
                X = X.ffill()
            return X

        elif method == "absolute":
            X = S
            if replace_missing:
                X = X.ffill()
            return X

        elif method in ("ratio", "log"):
            X = S / S.shift(1).ffill()
            # #217: direct positional assignment on X itself. The old
            # `X[name].iloc[...] = 1.0` is chained assignment: under
            # pandas 3 CoW it raises ChainedAssignmentError and the write
            # is silently lost (the ratio at the first-valid-price date
            # stays NaN instead of 1.0). Same pattern as the PR #189
            # volmanaged fix (direct .loc assignment). Restores the
            # pandas-2 behavior; value-neutral for published numbers
            # (verified by before/after runner trials on all 7 legacy
            # strategies + vmm, and a unit proof on the AlgoResult path).
            for j, (name, s) in enumerate(X.items()):
                fvi = s.first_valid_index()
                if fvi is None:  # #71: all-NaN column -> clear error, not KeyError
                    raise ValueError(f"No valid (non-NaN) prices for ticker '{name}'; cannot compute price ratios.")
                first_valid_idx = s.index.get_loc(fvi) - 1
                if first_valid_idx >= 0:
                    X.iloc[first_valid_idx, j] = 1.0
            if replace_missing:
                X = X.fillna(1.0)
            return np.log(X) if method == "log" else X

        else:
            raise ValueError("invalid price conversion method")

    # ---------------------------------------------------------
    # WEIGHTS
    # ---------------------------------------------------------
    def init_weights(self, columns):
        """Default initial weights: all zeros (uninvested) until first signal fires.
        Strategies can override for custom initialization."""
        import pandas as pd

        return pd.Series(0.0, index=columns)

    def init_step(self, X):
        """Optional one-time initialization before the weight loop.
        Default is a no-op; strategies can override for precomputation."""
        pass

    def weights(self, X, min_history=None, log_progress=True):
        """
        Sequential weight computation with explicit date-based min-history and warm-up.
        """
        # Compute validity dates once
        self.compute_validity_dates(X)

        # All-NaN input (no date with valid data for all tickers): fail with
        # a clear message instead of a confusing TypeError from `date < None`
        # in the loop below (#71).
        if self.min_history_offset_date is None:
            raise ValueError("No date with valid (non-NaN) data for all tickers; cannot compute weights.")

        B = X.copy() * 0.0
        last_b = self.init_weights(X.columns)
        if isinstance(last_b, np.ndarray):
            last_b = pd.Series(last_b, X.columns)

        self.init_step(X)

        iter_range = tqdm(
            X.iterrows(),
            total=len(X),
            desc=f"{self.__class__.__name__} Progress",
            disable=not log_progress,
            file=sys.stdout,
            ascii=True,
        )

        for t, (date, x) in enumerate(iter_range):
            B.iloc[t] = last_b

            # Skip until min-history date
            if date < self.min_history_offset_date:
                continue

            # Skip until warm-up date
            if date < self.warmup_offset_date:
                continue

            # Frequency control
            if (t % self.frequency) != 0:
                continue

            history = X.loc[:date]
            last_b = self.step(x, last_b, history)

            # Record first allocation date
            if self.first_allocation_date is None:
                self.first_allocation_date = date

        return B

    # ---------------------------------------------------------
    # RUN
    # ---------------------------------------------------------
    def run(self, S, n_jobs=1, log_progress=True):
        # Oct 12, 2026: 315 strategies implement run_daily_direct instead of
        # weights()/step(). Delegate to it when the subclass defines it.
        # Oct 15, 2026 (#131): use hasattr to catch inherited definitions too.
        if hasattr(self, "run_daily_direct"):
            if isinstance(S, ListResult):
                P = S.to_dataframe()
            else:
                P = S
            res = self.run_daily_direct(P)
            self._last_result = res  # #71: base run() now records this so
            return res  # plot()/compute_equity()/get_tax_stats() work
        if isinstance(S, ListResult):
            P = S.to_dataframe()
        else:
            P = S

        X = self._convert_prices(P, self.PRICE_TYPE, self.REPLACE_MISSING)

        B = self.weights(X, log_progress=log_progress)

        if isinstance(S, ListResult):
            B = sum(result.B.mul(B[col], axis=0) for result, col in zip(S, B.columns, strict=False))
            res = AlgoResult(S[0].X, B)
        else:
            res = AlgoResult(self._convert_prices(S, "ratio"), B)
        self._last_result = res
        return res

    # ---------------------------------------------------------
    # TAX-LOT TURNOVER TRACKING (additive analytics)
    # ---------------------------------------------------------
    # FIFO tax-lot analysis from a weights DataFrame. This is purely
    # additive: it does not affect strategy logic. When a position's
    # weight increases, a tax lot opens; when it decreases, the oldest
    # lots close first (FIFO). Closed lots are classified long-term
    # (>365 days holding) vs short-term so the frontend can blend tax
    # rates (default assumption 15% LT / 32% ST, configurable there).
    # Only long positions (weight > 0) are tracked.
    #
    # Usage:
    #   result = algo.run(prices)
    #   stats = algo.get_tax_stats(result.B)

    def get_tax_stats(self, B=None):
        """
        Compute FIFO tax-lot turnover statistics from weights.

        Parameters
        ----------
        B : pd.DataFrame, optional
            Weights over time (index=dates, columns=tickers). If None,
            falls back to self._last_result.B when available.

        Returns
        -------
        dict with:
            lt_pct / st_pct : share of closed position weight held
                              >365 days / <=365 days
            lt_weight / st_weight : absolute closed weight per bucket
            total_closed_weight   : sum of all closed weight
            annual_turnover       : one-way turnover per year
                                    (fraction of NAV)
            avg_holding_days      : weight-averaged holding period of
                                    closed lots
            n_lots_closed / n_lots_open
            unrealized_avg_holding_days : age of currently open lots
            n_rebalances          : dates with any weight change
            period_years / period_start / period_end
        """
        if B is None:
            last = getattr(self, "_last_result", None)
            if last is None:
                raise ValueError(
                    "No weights provided and no _last_result. Run the strategy first or pass B explicitly."
                )
            B = last.B

        if (
            isinstance(B, pd.DataFrame)
            and len(B.columns)
            and all(t == np.float64 or np.issubdtype(t, np.integer) for t in B.dtypes)
        ):
            lots, closed, n_rebalances, idx = self._tax_lots_fast(B)
            if idx is None:
                return self._empty_tax_stats()
        else:
            lots, closed, n_rebalances, idx = self._tax_lots_legacy(B)
            if idx is None:
                return self._empty_tax_stats()

        total_closed = sum(w for _, w in closed)
        years = (idx[-1] - idx[0]).days / 365.25

        base = self._empty_tax_stats()
        base.update(
            {
                "n_lots_open": sum(len(q) for q in lots.values()),
                "unrealized_avg_holding_days": self._open_lot_age(lots, idx[-1]),
                "n_rebalances": n_rebalances,
                "period_years": years,
                "period_start": str(idx[0].date()),
                "period_end": str(idx[-1].date()),
            }
        )
        if total_closed <= 0:
            return base

        lt_w = sum(w for d, w in closed if d > 365)
        st_w = total_closed - lt_w
        base.update(
            {
                "lt_pct": lt_w / total_closed,
                "st_pct": st_w / total_closed,
                "lt_weight": lt_w,
                "st_weight": st_w,
                "total_closed_weight": total_closed,
                "annual_turnover": total_closed / years if years > 0 else 0.0,
                "avg_holding_days": sum(d * w for d, w in closed) / total_closed,
                "n_lots_closed": len(closed),
            }
        )
        return base

    def _tax_lots_legacy(self, B):
        """Original pandas FIFO walk (kept for non-numeric frames)."""
        from collections import deque

        B = B.copy()
        B.index = pd.to_datetime(B.index)
        B = B.sort_index()
        B = B.dropna(how="all").fillna(0.0)
        B = B.clip(lower=0.0)  # long positions only
        B = B.where(B > 1e-10, 0.0)  # dust -> 0

        if len(B) == 0:
            return None, None, 0, None

        lots = {c: deque() for c in B.columns}  # ticker -> deque[(open_date, weight)]
        closed = []  # list of (holding_days, weight)
        n_rebalances = 0
        idx = B.index

        # Opening lots from the first row
        first = B.iloc[0]
        for t in B.columns:
            w = float(first[t])
            if w > 0:
                lots[t].append((idx[0], w))

        # Subsequent rebalances via weight diffs
        if len(B) > 1:
            dW = B.diff().iloc[1:]
            for i, date in enumerate(dW.index):
                row = dW.iloc[i]
                nz = row[abs(row) > 1e-12]
                if len(nz) == 0:
                    continue
                n_rebalances += 1
                for t, dw in nz.items():
                    dw = float(dw)
                    if dw > 0:
                        lots[t].append((date, dw))
                    else:
                        to_close = -dw
                        q = lots[t]
                        while to_close > 1e-12 and q:
                            od, lw = q[0]
                            take = min(to_close, lw)
                            closed.append(((date - od).days, take))
                            to_close -= take
                            if take >= lw - 1e-12:
                                q.popleft()
                            else:
                                q[0] = (od, lw - take)
                        # residual close > open (rounding) is ignored
        return lots, closed, n_rebalances, idx

    @staticmethod
    def _tax_lots_fast(B):
        """MEM-06 (Oct 17, 2026): same FIFO walk on one float64 array.

        The pandas version kept ~3 full-size copies alive (copy, fillna,
        clip, where, diff) and built a pandas Series per row; for a
        3,000-column daily weights frame that is ~1 GB transient and most of
        the tax-stat time. Identical arithmetic: NaN/negative/dust -> 0,
        row diffs, |dw| > 1e-12, columns in frame order.
        """
        from collections import deque

        B = B.copy(deep=False)
        B.index = pd.to_datetime(B.index)
        B = B.sort_index()
        keep = B.notna().any(axis=1).to_numpy()
        if not keep.all():
            B = B.loc[keep]
        if len(B) == 0:
            return None, None, 0, None
        v = B.to_numpy(dtype="float64", copy=True)
        v[~(v > 1e-10)] = 0.0  # fillna(0) + clip(lower=0) + where(B > 1e-10, 0)
        cols = list(B.columns)
        idx = B.index
        lots = {c: deque() for c in B.columns}
        closed = []
        n_rebalances = 0
        for k in np.nonzero(v[0] > 0)[0]:
            lots[cols[k]].append((idx[0], float(v[0, k])))
        for i in range(1, len(v)):
            row = v[i] - v[i - 1]
            nzk = np.nonzero(np.abs(row) > 1e-12)[0]
            if len(nzk) == 0:
                continue
            n_rebalances += 1
            date = idx[i]
            for k in nzk:
                t = cols[k]
                dw = float(row[k])
                if dw > 0:
                    lots[t].append((date, dw))
                else:
                    to_close = -dw
                    q = lots[t]
                    while to_close > 1e-12 and q:
                        od, lw = q[0]
                        take = min(to_close, lw)
                        closed.append(((date - od).days, take))
                        to_close -= take
                        if take >= lw - 1e-12:
                            q.popleft()
                        else:
                            q[0] = (od, lw - take)
        return lots, closed, n_rebalances, idx

    @staticmethod
    def _empty_tax_stats():
        return {
            "lt_pct": 0.0,
            "st_pct": 0.0,
            "lt_weight": 0.0,
            "st_weight": 0.0,
            "total_closed_weight": 0.0,
            "annual_turnover": 0.0,
            "avg_holding_days": 0.0,
            "n_lots_closed": 0,
            "n_lots_open": 0,
            "unrealized_avg_holding_days": 0.0,
            "n_rebalances": 0,
            "period_years": 0.0,
            "period_start": None,
            "period_end": None,
        }

    @staticmethod
    def _open_lot_age(lots, as_of):
        tot_w, tot_dw = 0.0, 0.0
        for q in lots.values():
            for od, w in q:
                tot_w += w
                tot_dw += (as_of - od).days * w
        return tot_dw / tot_w if tot_w > 0 else 0.0

    # ---------------------------------------------------------
    # DOLLAR TAX IMPLICATIONS (additive analytics)
    # ---------------------------------------------------------
    # Builds on the FIFO tax-lot machinery of get_tax_stats, but tracks
    # dollar cost basis per lot (via the portfolio-value curve) so it can
    # compute actual realized gains and apply user-supplied federal and
    # state tax rates.
    #
    # Usage:
    #   result = algo.run(prices)
    #   tax = algo.get_tax_implications(lt_rate=0.15, st_rate=0.32,
    #                                   state_rate=0.123)

    # Default rates (Maulin, 2026-10-15): 15% LT / 32% ST federal,
    # 12.3% California state. All overridable per call.
    DEFAULT_LT_RATE = 0.15
    DEFAULT_ST_RATE = 0.32
    DEFAULT_STATE_RATE = 0.123

    def get_tax_implications(
        self,
        B=None,
        equity=None,
        lt_rate=None,
        st_rate=None,
        state_rate=None,
        initial_wealth=10000.0,
        wash_sale_adjust=True,
        simulate_tax_payments=False,
    ):
        """
        Estimate dollar federal + state taxes on realized gains using
        FIFO tax lots.

        Each time a position's weight increases, a tax lot opens with a
        dollar cost basis of (weight x portfolio value at open). When the
        weight decreases, the oldest lots close first (FIFO); the closed
        portion's gain is (weight_closed x portfolio value at close) minus
        its pro-rata cost basis. Closed lots held >365 days are long-term,
        the rest short-term.

        Parameters
        ----------
        B : pd.DataFrame, optional
            Weights over time (index=dates, columns=tickers). If None,
            falls back to self._last_result.B when available.
        equity : pd.Series, optional
            Portfolio value in dollars, indexed by date. If None, uses
            self._last_result.equity * initial_wealth when available.
        lt_rate : float, optional
            Federal long-term capital gains rate (e.g. 0.15).
            Default: 0.15.
        st_rate : float, optional
            Federal short-term capital gains rate (e.g. 0.32).
            Default: 0.32.
        state_rate : float, optional
            State tax rate, applied flat to TOTAL net gains (LT + ST
            combined). California, for example, has no separate
            long-term capital gains rate — all capital gains are taxed
            as ordinary income at the state level. Default: 0.123 (CA).
        initial_wealth : float, optional
            Starting portfolio value in dollars used to scale the equity
            curve. Default: 10000.0. Ignored when `equity` is passed
            explicitly.
        wash_sale_adjust : bool, optional
            If True (default), apply the IRS wash-sale rule: when a lot
            closes at a loss and the same ticker is repurchased within
            30 days before or after the sale date, the loss is disallowed
            (added back to taxable gains). The 30-day window is applied
            per ticker. If False, losses are fully deductible as normal.
            Note: disallowed losses are simply added back; they are not
            carried into the replacement shares' cost basis (simplified
            vs. a full tax return).
        simulate_tax_payments : bool, optional
            If True, simulate paying taxes annually: walk year by year,
            withdraw each year's tax bill from the portfolio at year-end,
            and compound forward on the reduced capital. Returns the
            after-tax equity curve (`after_tax_equity`) and computes tax
            drag from it — a more accurate cash-drag model than the
            default end-of-period tax subtraction. Default: False.

        Returns
        -------
        dict with:
            lt_gains / lt_losses : gross realized long-term gains/losses ($)
            st_gains / st_losses : gross realized short-term gains/losses ($)
            wash_sale_disallowed : dollar losses disallowed under the
                wash-sale rule ($) — $0 when wash_sale_adjust=False
            net_lt_gains / net_st_gains : netted per bucket, floored at 0 ($)
            net_gains : net_lt_gains + net_st_gains ($)
            federal_tax : net_lt*lt_rate + net_st*st_rate ($)
            state_tax : net_gains * state_rate ($)
            total_tax : federal_tax + state_tax ($)
            effective_tax_rate : total_tax / net_gains (0 when net_gains=0)
            pre_tax_return / pre_tax_cagr
            after_tax_return / after_tax_cagr : from the end-of-period tax
                subtraction, or from the simulated curve when
                simulate_tax_payments=True
            tax_drag_bps_annual : (pre_tax_cagr - after_tax_cagr) in bps;
                uses the simulated curve when available
            unrealized_gains : market value minus cost basis of open lots ($)
            unrealized_lt / unrealized_st : split by holding period ($)
            deferred_tax_liability : estimated tax if open lots were
                liquidated today ($)
            annual_breakdown : list of per-year dicts (year, lt_gains,
                st_gains, lt_losses, st_losses, federal_tax, state_tax,
                total_tax). Each year's tax is netted within that year and
                floored at 0 (no loss carryforward modeled), so the annual
                taxes can sum to more than total_tax, which nets globally.
            after_tax_equity : pd.Series of simulated after-tax portfolio
                value (only when simulate_tax_payments=True, else None)
            n_lots_closed, n_lots_open, period_years, period_start,
                period_end
            lt_rate / st_rate / state_rate : rates actually applied
            wash_sale_adjust / simulate_tax_payments : flags as passed

        Methodology notes / limitations
        -------------------------------
        - FIFO lot matching; long positions only (weights clipped at 0,
          mirroring get_tax_stats).
        - Basic netting: LT losses offset LT gains and ST losses offset ST
          gains within each bucket; a net-negative bucket contributes $0
          tax (no carryforward modeling, no LT/ST cross-netting).
        - State tax is a single flat rate on combined net gains (correct
          for California, which taxes all capital gains as ordinary
          income); states with preferential LT treatment are not modeled.
        - Tax is computed once on cumulative realized gains at the end of
          the period, not annually as paid — ignores time value of money.
          Pass simulate_tax_payments=True for a year-by-year withdrawal
          model that compounds on post-tax capital instead.
        - No AMT, no Net Investment Income Tax (NIIT). This is an
          estimate for comparing strategies, not tax advice.
        - Open (unrealized) lots are not taxed; their deferred liability
          is reported separately via deferred_tax_liability.
        """
        from collections import deque

        if lt_rate is None:
            lt_rate = self.DEFAULT_LT_RATE
        if st_rate is None:
            st_rate = self.DEFAULT_ST_RATE
        if state_rate is None:
            state_rate = self.DEFAULT_STATE_RATE

        last = getattr(self, "_last_result", None)
        if B is None:
            if last is None:
                raise ValueError(
                    "No weights provided and no _last_result. Run the strategy first or pass B explicitly."
                )
            B = last.B

        if equity is None:
            if last is None:
                raise ValueError(
                    "No equity curve provided and no _last_result. Run the strategy first or pass equity explicitly."
                )
            equity = last.equity * float(initial_wealth)

        B = B.copy()
        B.index = pd.to_datetime(B.index)
        B = B.sort_index()
        B = B.dropna(how="all").fillna(0.0)
        B = B.clip(lower=0.0)  # long positions only
        B = B.where(B > 1e-10, 0.0)  # dust -> 0

        pv = pd.Series(equity).copy()
        pv.index = pd.to_datetime(pv.index)
        pv = pv.sort_index()
        # Align the value curve to the weight dates; ffill across gaps.
        pv = pv.reindex(B.index).ffill().bfill()
        pv = pv.clip(lower=0.0)

        def _empty():
            return {
                "lt_gains": 0.0,
                "lt_losses": 0.0,
                "st_gains": 0.0,
                "st_losses": 0.0,
                "wash_sale_disallowed": 0.0,
                "net_lt_gains": 0.0,
                "net_st_gains": 0.0,
                "net_gains": 0.0,
                "federal_tax": 0.0,
                "state_tax": 0.0,
                "total_tax": 0.0,
                "pre_tax_return": 0.0,
                "after_tax_return": 0.0,
                "tax_drag_bps_annual": 0.0,
                "n_lots_closed": 0,
                "period_years": 0.0,
                "period_start": None,
                "period_end": None,
                "lt_rate": lt_rate,
                "st_rate": st_rate,
                "state_rate": state_rate,
                "wash_sale_adjust": wash_sale_adjust,
                "simulate_tax_payments": simulate_tax_payments,
            }

        if len(B) == 0 or len(pv) == 0:
            return _empty()

        idx = B.index
        # ticker -> deque[(open_date, weight, dollars_invested)]
        lots = {c: deque() for c in B.columns}
        # ticker -> list of all buy (lot-open) dates, for wash-sale checks
        buy_dates = {c: [] for c in B.columns}
        # closed lots: (ticker, open_date, close_date, holding_days,
        #               dollar_gain)
        closed = []

        # Opening lots from the first row
        pv0 = float(pv.iloc[0])
        first = B.iloc[0]
        for t in B.columns:
            w = float(first[t])
            if w > 0:
                lots[t].append((idx[0], w, w * pv0))
                buy_dates[t].append(idx[0])

        # Subsequent rebalances via weight diffs (mirrors get_tax_stats)
        if len(B) > 1:
            dW = B.diff().iloc[1:]
            for i, date in enumerate(dW.index):
                row = dW.iloc[i]
                nz = row[abs(row) > 1e-12]
                if len(nz) == 0:
                    continue
                pv_close = float(pv.loc[date])
                for t, dw in nz.items():
                    dw = float(dw)
                    if dw > 0:
                        lots[t].append((date, dw, dw * pv_close))
                        buy_dates[t].append(date)
                    else:
                        to_close = -dw
                        q = lots[t]
                        while to_close > 1e-12 and q:
                            od, lw, di = q[0]
                            take = min(to_close, lw)
                            # Pro-rata cost basis of the closed slice
                            cost = (take / lw) * di if lw > 0 else 0.0
                            proceeds = take * pv_close
                            closed.append((t, od, date, (date - od).days, proceeds - cost))
                            to_close -= take
                            if take >= lw - 1e-12:
                                q.popleft()
                            else:
                                q[0] = (od, lw - take, di - cost)
                        # residual close > open (rounding) is ignored

        out = _empty()
        years = (idx[-1] - idx[0]).days / 365.25
        out.update(
            {
                "n_lots_closed": len(closed),
                "period_years": years,
                "period_start": str(idx[0].date()),
                "period_end": str(idx[-1].date()),
            }
        )

        pv_start = float(pv.iloc[0])
        pv_end = float(pv.iloc[-1])
        pre_tax_return = (pv_end / pv_start - 1.0) if pv_start > 0 else 0.0
        out["pre_tax_return"] = pre_tax_return

        if not closed:
            out["after_tax_return"] = pre_tax_return
            return out

        # Wash-sale rule (IRS): a loss is disallowed when the same ticker
        # is repurchased within 30 days before or after the sale. Check
        # every loss close against that ticker's buy dates (excluding the
        # buy that opened the lot being sold — that is the sale itself,
        # not a replacement purchase).
        WASH_WINDOW_DAYS = 30
        wash_disallowed = 0.0
        kept = []  # closed lots surviving the wash-sale filter
        if wash_sale_adjust:
            for t, od, cd, days, gain in closed:
                if gain < 0:
                    hit = any(bd != od and abs((bd - cd).days) <= WASH_WINDOW_DAYS for bd in buy_dates[t])
                    if hit:
                        wash_disallowed += -gain
                        continue
                kept.append((t, od, cd, days, gain))
        else:
            kept = closed
        out["wash_sale_disallowed"] = wash_disallowed

        lt_gains = sum(g for _, _, _, d, g in kept if d > 365 and g > 0)
        lt_losses = sum(-g for _, _, _, d, g in kept if d > 365 and g < 0)
        st_gains = sum(g for _, _, _, d, g in kept if d <= 365 and g > 0)
        st_losses = sum(-g for _, _, _, d, g in kept if d <= 365 and g < 0)

        net_lt = max(0.0, lt_gains - lt_losses)
        net_st = max(0.0, st_gains - st_losses)
        net_gains = net_lt + net_st

        federal_tax = net_lt * lt_rate + net_st * st_rate
        state_tax = net_gains * state_rate
        total_tax = federal_tax + state_tax
        effective_tax_rate = (total_tax / net_gains) if net_gains > 0 else 0.0

        # --- Unrealized gains on open lots (deferred liability) ---
        # For each open lot, market value = lot_weight x pv_end (the lot's
        # slice of current NAV); unrealized = market value - cost basis.
        # Split by holding period for the deferred-liability estimate.
        unrealized_lt = 0.0
        unrealized_st = 0.0
        n_lots_open = 0
        end_date = idx[-1]
        for q in lots.values():
            for od, lw, di in q:
                n_lots_open += 1
                u = lw * pv_end - di
                if (end_date - od).days > 365:
                    unrealized_lt += u
                else:
                    unrealized_st += u
        unrealized_gains = unrealized_lt + unrealized_st
        # Deferred liability: tax as if liquidated today (losses netted
        # within bucket, floored at 0 — same convention as realized).
        def_lt = max(0.0, unrealized_lt)
        def_st = max(0.0, unrealized_st)
        deferred_tax_liability = def_lt * lt_rate + def_st * st_rate + (def_lt + def_st) * state_rate

        # --- Annual breakdown (wash-sale-filtered lots grouped by close year)
        from collections import defaultdict

        by_year = defaultdict(list)
        for lot in kept:
            by_year[lot[2].year].append(lot)
        annual_breakdown = []
        for y in sorted(by_year):
            yl = by_year[y]
            y_lt_g = sum(g for _, _, _, d, g in yl if d > 365 and g > 0)
            y_lt_l = sum(-g for _, _, _, d, g in yl if d > 365 and g < 0)
            y_st_g = sum(g for _, _, _, d, g in yl if d <= 365 and g > 0)
            y_st_l = sum(-g for _, _, _, d, g in yl if d <= 365 and g < 0)
            y_net_lt = max(0.0, y_lt_g - y_lt_l)
            y_net_st = max(0.0, y_st_g - y_st_l)
            y_fed = y_net_lt * lt_rate + y_net_st * st_rate
            y_state = (y_net_lt + y_net_st) * state_rate
            annual_breakdown.append(
                {
                    "year": y,
                    "lt_gains": y_lt_g,
                    "lt_losses": y_lt_l,
                    "st_gains": y_st_g,
                    "st_losses": y_st_l,
                    "federal_tax": y_fed,
                    "state_tax": y_state,
                    "total_tax": y_fed + y_state,
                }
            )

        # --- After-tax equity simulation (optional) ---
        # Walk year by year: compound at pre-tax daily returns on the
        # after-tax capital, withdraw each year's tax bill at year-end.
        # Gains for year k are scaled by (after-tax capital / pre-tax pv)
        # at the start of year k, so later-year dollar gains reflect the
        # shrunken capital base.
        after_tax_equity = None
        sim_after_tax_cagr = None
        if simulate_tax_payments and annual_breakdown:
            # Map year -> lots. IMPORTANT: iterate over ALL calendar years
            # in the pv index (not just years with closed lots), so the
            # after-tax capital compounds through quiet years too.
            sorted(by_year)
            # Year boundaries: first/last pv date of each calendar year
            year_start = {}
            year_end = {}
            for d in pv.index:
                y = d.year
                if y not in year_start:
                    year_start[y] = d
                year_end[y] = d
            all_years = sorted(year_start)
            at_cap = pv_start
            at_vals = {}
            sim_annual = []
            for y in all_years:
                ys, ye = year_start[y], year_end[y]
                pv_ys = float(pv.loc[ys])
                scale = (at_cap / pv_ys) if pv_ys > 0 else 1.0
                yl = by_year.get(y, [])
                y_lt_g = sum(g for _, _, _, d, g in yl if d > 365 and g > 0) * scale
                y_lt_l = sum(-g for _, _, _, d, g in yl if d > 365 and g < 0) * scale
                y_st_g = sum(g for _, _, _, d, g in yl if d <= 365 and g > 0) * scale
                y_st_l = sum(-g for _, _, _, d, g in yl if d <= 365 and g < 0) * scale
                y_net_lt = max(0.0, y_lt_g - y_lt_l)
                y_net_st = max(0.0, y_st_g - y_st_l)
                y_tax = y_net_lt * lt_rate + y_net_st * st_rate + (y_net_lt + y_net_st) * state_rate
                # Compound the after-tax capital through the year, then
                # withdraw the tax bill at year-end.
                gross = at_cap * (float(pv.loc[ye]) / pv_ys) if pv_ys > 0 else at_cap
                at_cap = gross - y_tax
                # Only report years that had closed lots in the breakdown
                if yl:
                    sim_annual.append(
                        {
                            "year": y,
                            "lt_gains": y_lt_g,
                            "lt_losses": y_lt_l,
                            "st_gains": y_st_g,
                            "st_losses": y_st_l,
                            "federal_tax": (y_net_lt * lt_rate + y_net_st * st_rate),
                            "state_tax": (y_net_lt + y_net_st) * state_rate,
                            "total_tax": y_tax,
                            "scale": scale,
                        }
                    )
                at_vals[y] = at_cap
            annual_breakdown = sim_annual
            # Build the daily after-tax curve: within each year, track the
            # pre-tax curve shape from that year's starting after-tax
            # capital; step down by the tax bill at each year-end.
            at_curve = pd.Series(index=pv.index, dtype=float)
            running = pv_start
            tax_by_year = {a["year"]: a["total_tax"] for a in sim_annual}
            for y in all_years:
                ys, ye = year_start[y], year_end[y]
                pv_ys = float(pv.loc[ys])
                seg = pv.loc[ys:ye]
                seg_vals = (running * seg / pv_ys) if pv_ys > 0 else seg * 0 + running
                # Withdraw this year's tax at the segment's last date
                y_tax = tax_by_year.get(y, 0.0)
                seg_vals.iloc[-1] = seg_vals.iloc[-1] - y_tax
                at_curve.loc[ys:ye] = seg_vals.values
                running = float(seg_vals.iloc[-1])
            # Fill any dates outside year segments (shouldn't happen, but
            # be safe) by forward-filling from the pre-tax shape.
            at_curve = at_curve.ffill().bfill()
            after_tax_equity = at_curve
            at_end = float(at_curve.iloc[-1])
            if years > 0 and pv_start > 0 and at_end > 0:
                sim_after_tax_cagr = (at_end / pv_start) ** (1.0 / years) - 1.0

        # --- CAGR-based tax drag ---
        pre_tax_cagr = (
            ((pv_end / pv_start) ** (1.0 / years) - 1.0) if years > 0 and pv_start > 0 and pv_end > 0 else 0.0
        )
        if sim_after_tax_cagr is not None:
            after_tax_cagr = sim_after_tax_cagr
            # Simple-subtraction return still reported for reference
            after_tax_return_simple = ((pv_end - total_tax) / pv_start - 1.0) if pv_start > 0 else 0.0
        else:
            after_tax_return_simple = ((pv_end - total_tax) / pv_start - 1.0) if pv_start > 0 else 0.0
            after_tax_cagr = (
                ((max(pv_end - total_tax, 1e-9) / pv_start) ** (1.0 / years) - 1.0)
                if years > 0 and pv_start > 0
                else 0.0
            )
        tax_drag_bps_annual = (pre_tax_cagr - after_tax_cagr) * 10000.0

        out.update(
            {
                "lt_gains": lt_gains,
                "lt_losses": lt_losses,
                "st_gains": st_gains,
                "st_losses": st_losses,
                "net_lt_gains": net_lt,
                "net_st_gains": net_st,
                "net_gains": net_gains,
                "federal_tax": federal_tax,
                "state_tax": state_tax,
                "total_tax": total_tax,
                "effective_tax_rate": effective_tax_rate,
                "after_tax_return": after_tax_return_simple,
                "pre_tax_cagr": pre_tax_cagr,
                "after_tax_cagr": after_tax_cagr,
                "tax_drag_bps_annual": tax_drag_bps_annual,
                "unrealized_gains": unrealized_gains,
                "unrealized_lt": unrealized_lt,
                "unrealized_st": unrealized_st,
                "deferred_tax_liability": deferred_tax_liability,
                "annual_breakdown": annual_breakdown,
                "after_tax_equity": after_tax_equity,
                "n_lots_open": n_lots_open,
            }
        )
        return out

    # ---------------------------------------------------------
    # GETTERS
    # ---------------------------------------------------------
    def get_first_all_valid_date(self):
        return self.first_all_valid_date

    def get_min_history_offset_date(self):
        return self.min_history_offset_date

    def get_warmup_offset_date(self):
        return self.warmup_offset_date

    def get_first_allocation_date(self):
        return self.first_allocation_date

    def strip_until_all_tickers_valid(self, S: pd.DataFrame):
        """
        Strip all rows until *all* tickers in S have valid (non-NaN) data.

        Returns
        -------
        S_clean : DataFrame
            Prices starting from the first fully-populated date.
        first_valid_date : Timestamp
            The first date where all tickers have valid data.
        """
        tickers = list(S.columns)

        sub = S[tickers]
        mask = sub.notna().all(axis=1)

        if not mask.any():
            raise ValueError("No date found where all tickers have valid data.")

        first_valid_date = mask.idxmax()
        S_clean = S.loc[first_valid_date:].copy()

        # #108: was self._first_all_valid_date (underscore) — mismatched the
        # getter get_first_all_valid_date() which reads self.first_all_valid_date.
        self.first_all_valid_date = first_valid_date
        return S_clean, first_valid_date

    # --------------------------------------------------------
    # Compute daily returns from X and B
    # --------------------------------------------------------
    def compute_daily_returns(self):
        if not hasattr(self, "_last_result") or self._last_result is None:
            raise ValueError("Run the strategy before computing returns.")

        X = self._last_result.X
        B = self._last_result.B

        rets = (B.shift(1) * (X - 1)).sum(axis=1).dropna()
        return rets

    # --------------------------------------------------------
    # Compute equity curve
    # --------------------------------------------------------
    def compute_equity(self):
        rets = self.compute_daily_returns()
        return (1 + rets).cumprod()

    # --------------------------------------------------------
    # Summary statistics
    # --------------------------------------------------------
    def summarize(self, label=None):
        from utils_plotting import annualized_vol_and_sharpe

        eq = self.compute_equity()

        years = (eq.index[-1] - eq.index[0]).days / 365.25
        cagr = (eq.iloc[-1] / eq.iloc[0]) ** (1 / years) - 1
        vol, sharpe = annualized_vol_and_sharpe(eq, cagr)
        if vol == 0:
            sharpe = np.nan
        mdd = (eq / eq.cummax() - 1).min()

        name = label or self.__class__.__name__

        print(f"\n===== {name} SUMMARY =====")
        print(f"CAGR:   {cagr:6.2%}")
        print(f"Vol:    {vol:6.2%}")
        print(f"Sharpe: {sharpe:6.2f}")
        print(f"MaxDD:  {mdd:6.2%}")

        return {"Start": eq.index[0].date(), "CAGR": cagr, "Vol": vol, "Sharpe": sharpe, "MaxDD": mdd}

    # --------------------------------------------------------
    # Unified plot for all strategies
    # --------------------------------------------------------
    def plot(self, benchmark, label=None):
        eq = self.compute_equity()
        rets = self.compute_daily_returns()
        B = self._last_result.B

        title = label or self.__class__.__name__
        plot_standard_dashboard(eq, benchmark, rets, B, title)
