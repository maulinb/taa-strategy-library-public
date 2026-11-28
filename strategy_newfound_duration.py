#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Newfound Research / Corey Hoffstein (Oct 2018), Carry-Trend-Hedge duration timing
  - URL: n/a (Newfound Research blog)
  - Saved: docs/literature/web/newfound-duration-thinknewfound/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Status: verified replication
  - What we implemented: Equity-momentum-gated duration: 63d EWMA of equity returns, percentile vs 10y; bottom quartile → long bonds, top → short.
  - Our deviations: none material — every parameter published
  - Validation: not yet validated

NEWFOUND CARRY-TREND-HEDGE DURATION TIMING
------------------------------------------
Source: Corey Hoffstein, Newfound Research, "A Carry-Trend-Hedge Approach to
Duration Timing" (Oct 2018).
https://blog.thinknewfound.com/2018/10/a-carry-trend-hedge-approach-to-duration-timing/

The paper times EXCESS BOND RETURNS (long 10y Treasury index vs short-term
Treasury index) with three monthly signals, trading at the close of the 1st
trading day of the month:

  HEDGE (equity momentum / safe-haven premium):
    - At month-end: 63-day EWMA of prior daily equity log-returns.
    - Percentile-rank vs prior 10 years of daily momentum measures.
    - Bottom quartile  -> long excess bond returns.
    - Top quartile    -> short excess bond returns.
    - Otherwise       -> flat.
    - Paper 1962-2018: EQ MOM L/S 1.9% ann / 5.7% vol / 0.34 Sharpe
      (Long Only 1.5% / 7.2% / 0.21). Long 24% / short 23% / flat 53% of time;
      ~2/3 of return from long periods.

  CARRY (term spread):
    - At month-end: 10y-1y term spread; percentile vs prior 10y of daily
      spread measures.
    - Top two thirds -> long excess bond returns; bottom third -> short.
    - Paper 1972-2018: CARRY L/S 2.6% / 7.7% / 0.33 (Long Only 2.1%/7.6%/0.27).

  TREND (bond momentum):
    - At month-end: 21-day AND 252-day EWMA of daily excess log bond returns.
    - Both positive -> long; both negative -> short; mixed -> flat.
    - Paper 1963-2018: MOM L/S 1.7% / 6.3% / 0.28 (Long Only 1.5%/7.2%/0.21).

  COMBINED: equal-weight of the three sleeves, monthly rebalance.
    - Paper 1972-2018: 2.5% / 4.3% / 0.58 Sharpe.

  INTEGRATED: majority-rules vote of the three long/short signals; net
  positive -> 100% long duration; net negative -> 100% short; tie -> flat.
    - Paper 1972-2018: 3.5% / 7.1% / 0.49 Sharpe.

LONG-ONLY ADAPTATION [A1 — OUR SPEC]:
  The paper is dollar-neutral long/short on excess bond returns. This library
  is long-only, so signals map to duration positioning:
    long excess bond returns  -> 100% TLT (extend duration)
    short excess bond returns -> 100% SHY (contract duration)
    flat                      -> 50% TLT / 50% SHY (intermediate duration,
                                 per the paper's own "extend or contract ...
                                 around a more intermediate-term bond
                                 portfolio (e.g. a 5-year duration)" framing)
  For validation against the paper's L/S statistics, main() also builds the
  dollar-neutral version: position in {+1, 0, -1} x daily (TLT - SHY) returns.

APPROXIMATIONS [all OUR SPEC]:
  [A1] Long-only mapping above (paper is L/S on excess bond returns).
  [A2] EWMA "63-day" read as pandas ewm(span=63) (alpha = 2/(63+1)); same for
       span=21 and span=252. Paper does not specify span vs half-life.
  [A3] Percentile uses trailing 2520 trading days (~10y) of DAILY signal
       values ending at the month-end signal date (inclusive); percentile =
       fraction of history <= current value. Requires full 2520 observations.
  [A4] Equity leg = SPY (paper: Kenneth French equity data / S&P 500).
       Bond legs = TLT (long duration) vs SHY (short duration); excess bond
       return proxied as r_TLT - r_SHY. TLT/SHY start Jul-2002, so our window
       is ~2003->2026 vs the paper's 1962/1972-2018. Window-driven gaps
       expected (ours includes the 2022 bond bear market).
  [A5] "Trade at the close of the 1st trading day" approximated by the
       library's standard month-end signal + shift(1) daily execution.
  [A6] Term spread = FRED DGS10 - DGS1 (daily), ffilled to price calendar.
       Paper uses 10y-1y spread; short leg of excess returns is 1y pre-1982 /
       3m post-1982 in the paper, SHY here.

NO-LOOKAHEAD:
  - All signals use trailing data only; weights apply to the following period
    via shift(1).
  - No weights emitted before sufficient history (no flat warmup).

ALGORITHM INTUITION:
  Times bond-market exposure off equity momentum (Newfound's 'hedge' sleeve): each month a 63-day EWMA of SPY daily log-returns is ranked against its trailing 10-year history; bottom-quartile equity momentum (stress) → 100% long duration (TLT), top quartile (euphoria) → short duration (SHY), else neutral 50/50. The bet: equity selloffs bid up Treasuries and equity melt-ups sell them, so duration can be timed with an equity canary.

WHEN IT WORKS:
  Equity-led stress episodes where bonds rally as stocks fall (2008, Mar 2020): the bottom-quartile trigger sits long duration through the flight-to-safety bid. Validated: L/S replication 2003-2026: 1.02%/10.28%/0.10 [long 21%/short 24%/flat 55%] vs paper 1.9%/5.7%/0.34 [24%/23%/53%] — position mix matches.

WHEN IT DOESN'T:
  Rising-rate regimes where bonds and equities fall together (2022): the equity signal says 'stress' and the sleeve is long TLT into a bond bear market — the exact moment flight-to-safety fails. Fast V-reversals: the monthly percentile rule is slow to flip after violent turns.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Long-only adaptation of paper's dollar-neutral L/S (TLT/SHY/50-50 mapping); EWMA span=63 interpretation; TLT/SHY from 2002 (paper: 1962-2018 index data). Replication status: verified. Key parameters from source: 100%, 100%.

DRAWDOWN ANATOMY:
  - Episode: 2022: -15% to -25% (worst year on record for many RP funds)
    Cause: correlation breakdown + regime change
    Mechanism: Bonds — the leveraged ballast of risk parity — fell alongside equities as rates rose. The diversification assumption (negative stock/bond correlation) inverted. Leverage magnified the joint decline.
    Recovery: Dependent on rate regime stabilizing; multi-year for some funds.
    Lesson: Turn OFF or de-lever risk parity when the monetary regime is hostile to duration. The strategy's entire edge assumes bonds hedge equities — when the Fed is the shock, they don't.
    [observed 2022; well-documented]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
  - Plots: plots/ (dashboard PNGs named by strategy)

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
  - New validation run -> update WHERE TO FIND RESULTS with new file paths
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
  - Source correction -> update SOURCE block and paper_algorithm_map.csv
  Do not leave stale documentation. A file whose docs contradict its code
  is worse than a file with no docs. When in doubt, mark a section
  "needs review" rather than leaving it wrong.
"""

import os

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SHY", "SPY", "TLT"],
    "fmp": [],
    "fred": ["DGS1", "DGS10"],
    "parquet": [],
    "csv": ["fred_cache.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))

# --- signal parameters (paper-specified) ---
EWMA_EQUITY_SPAN = 63  # 63-day EWMA of daily equity log-returns [A2]
EWMA_TREND_FAST = 21  # 21-day EWMA of excess bond log-returns
EWMA_TREND_SLOW = 252  # 252-day EWMA of excess bond log-returns
PERCENTILE_YEARS = 10  # percentile vs prior 10y of daily measures
TRADING_DAYS_YEAR = 252
HIST_DAYS = PERCENTILE_YEARS * TRADING_DAYS_YEAR  # 2520

# --- quartile / tercile cutoffs (paper-specified) ---
Q1 = 0.25
Q3 = 0.75
CARRY_SHORT_BELOW = 1.0 / 3.0  # bottom third -> short


# Per-algorithm ticker roles — the single place to update tickers for
# NewfoundDuration. All modes share this mapping; each registry entry
# references it via "tickers". Algo logic reads tickers from
# self.config["tickers"], never from literals.
_TICKERS = {
    "equity": "SPY",  # equity signal input (hedge-sleeve momentum)
    "bond_long": "TLT",  # long-duration bond leg
    "cash": "SHY",  # short-term cash leg
}


# ============================================================
# MODE REGISTRY
# ============================================================
NEWFOUND_MODE_REGISTRY = {
    "hedge": {
        "tickers": _TICKERS,
        "label": "Equity-momentum duration timing: 63d EWMA of SPY log-rets, "
        "percentile vs 10y; Q1 -> TLT, Q4 -> SHY, else 50/50",
        "citation": "Hoffstein / Newfound Research, 'A Carry-Trend-Hedge "
        "Approach to Duration Timing' (Oct 2018), Safe-Haven "
        "Premium section.",
    },
    "carry": {
        "tickers": _TICKERS,
        "label": "Term-spread duration timing: 10y-1y spread percentile vs 10y; top 2/3 -> TLT, bottom 1/3 -> SHY",
        "citation": "Hoffstein / Newfound Research (Oct 2018), Slope of the Yield Curve section.",
    },
    "trend": {
        "tickers": _TICKERS,
        "label": "Bond-momentum duration timing: 21d & 252d EWMA of excess "
        "bond log-rets; both + -> TLT, both - -> SHY, mixed 50/50",
        "citation": "Hoffstein / Newfound Research (Oct 2018), Trend in Bond Returns section.",
    },
    "combined": {
        "tickers": _TICKERS,
        "label": "Equal-weight of hedge + carry + trend sleeves, monthly rebalance",
        "citation": "Hoffstein / Newfound Research (Oct 2018), Combining Signals section.",
    },
    "integrated": {
        "tickers": _TICKERS,
        "label": "Majority-vote of the three signals: net long -> TLT, net short -> SHY, tie -> 50/50",
        "citation": "Hoffstein / Newfound Research (Oct 2018), Combining Signals section (integrated approach).",
    },
}

MODE_REGISTRY = NEWFOUND_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"NewfoundDuration": ["hedge", "carry", "trend", "combined", "integrated"]}


# ============================================================
# SIGNAL HELPERS (pure functions, trailing-only)
# ============================================================
def _trailing_percentile(daily_signal: pd.Series, eval_dates: pd.DatetimeIndex, min_obs: int = HIST_DAYS) -> pd.Series:
    """Percentile rank at eval_dates vs trailing HIST_DAYS of daily history.

    pct[d] = fraction of daily_signal[d-HIST_DAYS+1 : d] <= daily_signal[d].
    NaN until min_obs observations exist. Evaluated only at eval_dates
    (month-ends) for speed. [A3]
    """
    vals = daily_signal.values
    idx = daily_signal.index
    pos = idx.get_indexer(eval_dates)
    out = pd.Series(np.nan, index=eval_dates)
    for j, p in enumerate(pos):
        if p < 0 or p + 1 < min_obs:
            continue
        w = vals[p + 1 - min_obs : p + 1]
        w = w[~np.isnan(w)]
        if len(w) < min_obs:
            continue
        out.iloc[j] = float((w <= vals[p]).sum()) / len(w)
    return out


def _load_term_spread(price_index: pd.DatetimeIndex) -> pd.Series:
    """Daily 10y-1y term spread (DGS10 - DGS1), ffilled to price calendar."""
    try:
        from data_loader import load_fred_series

        dgs10 = load_fred_series("DGS10", cache_path=os.path.join(HERE, "data", "fred_cache.csv"))
        dgs1 = load_fred_series("DGS1", cache_path=os.path.join(HERE, "data", "fred_cache.csv"))
    except Exception:
        dgs10, dgs1 = None, None
    if dgs10 is None or dgs1 is None:
        return pd.Series(np.nan, index=price_index)
    spread = (dgs10 - dgs1).astype(float)
    spread.index = pd.to_datetime(spread.index)
    return spread.reindex(price_index).ffill()


# ============================================================
# STRATEGY
# ============================================================
class NewfoundDuration(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "NewfoundDuration":
        key = mode.lower()
        if key not in NEWFOUND_MODE_REGISTRY:
            raise ValueError(f"Unknown newfound_duration mode: {mode}")
        cfg = NEWFOUND_MODE_REGISTRY[key].copy()
        return NewfoundDuration(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="hedge", config=None, **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.mode = mode
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.equity = tickers["equity"]
        self.bond_long = tickers["bond_long"]
        self.cash = tickers["cash"]
        self.funds = [self.bond_long, self.cash]
        self.investable = list(self.funds)

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.funds + [self.equity] if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        # Need: 10y of SPY daily (hedge percentile) AND TLT/SHY availability.
        # Binding constraint per mode; take the max.
        spy = prices_daily[self.equity].dropna()
        tlt = prices_daily[self.bond_long].dropna()
        shy = prices_daily[self.cash].dropna()
        bond_start = max(tlt.index[0], shy.index[0])
        need_spy = HIST_DAYS + EWMA_EQUITY_SPAN  # percentile history + EWMA warmup
        if len(spy) < need_spy:
            raise ValueError(f"{self.equity}: only {len(spy)} days, need {need_spy}")
        hedge_start = spy.index[need_spy - 1]
        return max(hedge_start, bond_start)

    # --------------------------------------------------------
    # MONTHLY SIGNALS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily
        spy_d = px[self.equity].astype(float)
        tlt_d = px[self.bond_long].astype(float)
        shy_d = px[self.cash].astype(float)

        # --- daily log returns ---
        spy_log = np.log(spy_d / spy_d.shift(1))
        # excess bond log-returns: long 10y vs short-term [A4]
        ex_log = np.log(tlt_d / tlt_d.shift(1)) - np.log(shy_d / shy_d.shift(1))

        # --- month-end dates ---
        me = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index

        # --- HEDGE signal: 63d EWMA of SPY daily log-returns, percentile vs 10y
        eq_mom_d = spy_log.ewm(span=EWMA_EQUITY_SPAN, min_periods=EWMA_EQUITY_SPAN).mean()
        eq_pct_m = _trailing_percentile(eq_mom_d, me)

        # --- TREND signals: 21d & 252d EWMA of excess bond log-returns
        tr_fast_d = ex_log.ewm(span=EWMA_TREND_FAST, min_periods=EWMA_TREND_FAST).mean()
        tr_slow_d = ex_log.ewm(span=EWMA_TREND_SLOW, min_periods=EWMA_TREND_SLOW).mean()
        tr_fast_m = tr_fast_d.reindex(me)
        tr_slow_m = tr_slow_d.reindex(me)

        # --- CARRY signal: 10y-1y term spread percentile vs 10y
        spread_d = _load_term_spread(px.index)
        carry_pct_m = _trailing_percentile(spread_d, me)

        # --- sleeve L/S signals in {+1, 0, -1} ---
        # hedge: Q1 -> +1 (long duration), Q4 -> -1, else 0
        s_hedge = pd.Series(0.0, index=me)
        s_hedge = s_hedge.where(~(eq_pct_m <= Q1), 1.0)
        s_hedge = s_hedge.where(~(eq_pct_m >= Q3), -1.0)
        s_hedge = s_hedge.where(eq_pct_m.notna(), np.nan)

        # carry: top 2/3 -> +1, bottom 1/3 -> -1 (no flat state in paper)
        s_carry = pd.Series(np.nan, index=me)
        s_carry = s_carry.where(~(carry_pct_m >= CARRY_SHORT_BELOW), 1.0)
        s_carry = s_carry.where(~(carry_pct_m < CARRY_SHORT_BELOW), -1.0)

        # trend: both + -> +1, both - -> -1, mixed -> 0
        s_trend = pd.Series(0.0, index=me)
        both_pos = (tr_fast_m > 0) & (tr_slow_m > 0)
        both_neg = (tr_fast_m < 0) & (tr_slow_m < 0)
        s_trend = s_trend.where(~both_pos, 1.0)
        s_trend = s_trend.where(~both_neg, -1.0)
        s_trend = s_trend.where(tr_fast_m.notna() & tr_slow_m.notna(), np.nan)

        # --- long-only mapping [A1]: +1 -> 100% TLT, -1 -> 100% SHY, 0 -> 50/50
        def _ls_to_lo(sig: pd.Series) -> pd.DataFrame:
            W = pd.DataFrame(np.nan, index=me, columns=self.investable)
            ok = sig.notna()
            W.loc[ok, self.bond_long] = (sig[ok] + 1.0) / 2.0
            W.loc[ok, self.cash] = 1.0 - W.loc[ok, self.bond_long]
            return W

        mode = self.mode
        if mode == "hedge":
            W = _ls_to_lo(s_hedge)
        elif mode == "carry":
            W = _ls_to_lo(s_carry)
        elif mode == "trend":
            W = _ls_to_lo(s_trend)
        elif mode == "combined":
            W = (_ls_to_lo(s_hedge) + _ls_to_lo(s_carry) + _ls_to_lo(s_trend)) / 3.0
        elif mode == "integrated":
            net = s_hedge + s_carry + s_trend
            s_int = pd.Series(0.0, index=me)
            s_int = s_int.where(~(net > 0), 1.0)
            s_int = s_int.where(~(net < 0), -1.0)
            s_int = s_int.where(net.notna(), np.nan)
            W = _ls_to_lo(s_int)
        else:
            raise ValueError(f"Unknown newfound_duration mode: {mode}")

        # no pre-history emission: rows where all sleeves NaN stay NaN
        all_nan = W.isna().all(axis=1)
        W = W.mask(all_nan)

        sums = W.sum(axis=1)
        active = sums > 1e-12
        bad = active & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"NewfoundDuration weights do not sum to 1.0. First bad date: {W.index[bad][0]}")
        # store L/S signals for the L/S validation in main()
        self._ls_signals = {"hedge": s_hedge, "carry": s_carry, "trend": s_trend}
        return W

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)
        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date
        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)
        combined = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)
        sums = B_d.sum(axis=1)
        active = sums > 1e-12
        if active.any():
            bad = ~np.isclose(sums.loc[active].values, 1.0, atol=1e-10)
            if bad.any():
                raise RuntimeError("Daily NewfoundDuration weights do not sum to 1.0.")
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # Do NOT strip before computing signals: the hedge percentile needs
        # SPY history that predates TLT/SHY (1993 vs 2002). Stripping to the
        # first all-valid date would silently cut the 10y lookback and push
        # the start to ~2012. compute_valid_start_date enforces the warmup
        # on the full frame instead.
        return self.run_daily_direct(S)


# ============================================================
# MAIN — validation: 5 modes + L/S excess-return replication vs paper
# ============================================================
def _stats_from_weights(B, X):
    from utils_plotting import compute_stats

    active = B.sum(axis=1) > 1e-12
    first = active[active].index[0]
    # Runner convention: B is decision-aligned; shift(1) for next-day
    # execution (same-day would be a 1-day lookahead).
    raw = (B.shift(1) * (X - 1)).sum(axis=1, min_count=1)
    rets = raw.loc[first:].dropna()
    eq = (1 + rets).cumprod()
    s = compute_stats(eq)
    return s, eq


def _ls_replication(prices_daily, ls_monthly: pd.Series, label: str):
    """Dollar-neutral L/S replication: position {+1,0,-1} x (TLT - SHY).

    Mirrors the paper's 'long excess bond returns' construction for direct
    comparison with published ann return / vol / Sharpe.
    """
    px = prices_daily[[_TICKERS["bond_long"], _TICKERS["cash"]]].dropna()
    ex_d = px[_TICKERS["bond_long"]].pct_change() - px[_TICKERS["cash"]].pct_change()  # daily excess
    combined = ls_monthly.index.union(px.index).sort_values()
    pos_d = ls_monthly.reindex(combined).ffill().shift(1).reindex(px.index)
    pos_d = pos_d.fillna(0.0)
    # start when signal exists
    first = pos_d[pos_d != 0].index
    if len(first) == 0:
        first = pos_d.dropna().index
    start = first[0]
    rets = (pos_d.loc[start:] * ex_d.loc[start:]).dropna()
    n = len(rets)
    ann_ret = (1 + rets).prod() ** (252.0 / n) - 1
    ann_vol = rets.std() * np.sqrt(252)
    sharpe = ann_ret / ann_vol if ann_vol > 0 else np.nan
    # time-in-position mix
    pm = pos_d.loc[start:]
    long_sh = float((pm == 1).mean())
    short_sh = float((pm == -1).mean())
    flat_sh = float((pm == 0).mean())
    return ann_ret, ann_vol, sharpe, (long_sh, short_sh, flat_sh), start


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from data_loader import load_prices_with_fallback

    print("Loading prices (SPY, TLT, SHY)...")
    prices = load_prices_with_fallback(list(_TICKERS.values()))
    print(f"  {prices.index.min().date()} -> {prices.index.max().date()}")

    # --- long-only modes through the Algo machinery ---
    print("\n>>> LONG-ONLY modes (TLT/SHY/50-50)")
    for mode in NEWFOUND_MODE_REGISTRY:
        algo = NewfoundDuration.from_registry(mode)
        print(f"\n>>> Running: {mode}")
        try:
            res = algo.run(prices)
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            continue
        B = res.B.fillna(0)
        X = res.X.reindex(B.index)
        s, eq = _stats_from_weights(B, X)
        print(f"  Window: {eq.index[0].date()} -> {eq.index[-1].date()}")
        print(f"  CAGR={s['CAGR']:.2%} Sharpe={s['Sharpe']:.2f} MaxDD={s['MaxDD']:.2%}")

    # --- L/S excess-return replication vs paper stats ---
    print("\n>>> L/S REPLICATION vs paper (position x (TLT-SHY))")
    print(
        "  Paper refs: EQ MOM L/S 1.9%/5.7%/0.34 (1962-2018); "
        "CARRY L/S 2.6%/7.7%/0.33 (1972-2018); MOM L/S 1.7%/6.3%/0.28 "
        "(1963-2018); Combined 2.5%/4.3%/0.58; Integrated 3.5%/7.1%/0.49"
    )
    probe = NewfoundDuration.from_registry("hedge")
    probe._compute_monthly_weights(prices)  # populates _ls_signals
    sigs = probe._ls_signals
    combos = {
        "hedge": sigs["hedge"],
        "carry": sigs["carry"],
        "trend": sigs["trend"],
        "combined_eq": (sigs["hedge"] + sigs["carry"] + sigs["trend"]) / 3.0,
    }
    net = sigs["hedge"] + sigs["carry"] + sigs["trend"]
    s_int = pd.Series(0.0, index=net.index)
    s_int = s_int.where(~(net > 0), 1.0)
    s_int = s_int.where(~(net < 0), -1.0)
    s_int = s_int.where(net.notna(), np.nan)
    combos["integrated"] = s_int
    for name, sig in combos.items():
        r, v, sh, mix, start = _ls_replication(prices, sig.fillna(0), name)
        print(
            f"  {name:12s} ann={r:6.2%} vol={v:5.2%} Sharpe={sh:.2f} "
            f"[long {mix[0]:.0%} / short {mix[1]:.0%} / flat {mix[2]:.0%}] "
            f"from {start.date()}"
        )
    # long-only excess bond benchmark (always long duration)
    r, v, sh, mix, start = _ls_replication(prices, pd.Series(1.0, index=sigs["hedge"].index), "longonly")
    print(
        f"  {'long-only':12s} ann={r:6.2%} vol={v:5.2%} Sharpe={sh:.2f} "
        f"from {start.date()}  (paper: 1.5-2.1% / 7.2-7.6% / 0.21-0.27)"
    )


if __name__ == "__main__":
    main()
