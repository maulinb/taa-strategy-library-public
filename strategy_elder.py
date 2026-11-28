#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ELDER TRIPLE SCREEN + PRING KST — single-stock trend systems.
===============================================================
Alexander Elder, "Trading for a Living" (Wiley, 1993), Triple Screen:

  Screen 1 — Tide (weekly trend): trade only WITH the weekly trend.
    Elder's indicator: weekly MACD-Histogram slope. Rising histogram =
    bulls in charge (longs only); falling = bears in charge (shorts only).
  Screen 2 — Wave (daily pullback): in a weekly uptrend, wait for the
    daily oscillator to decline (the pullback) and turn back up — that
    turn is the buy trigger. Elder's oscillators: Stochastic or the
    2-day EMA of Force Index.
  Screen 3 — Entry: Elder uses an intraday breakout above/below the prior
    day's extreme; mechanized here as next-open execution (documented).

Quantified here (all PIT, daily):
  - Weekly MACD-H: EMA12/EMA26/Signal9 on W-FRI closes; tide_up = hist
    rising vs prior week (ffill to daily); tide_down = hist falling.
  - Stochastic(14,3): %K crosses above %D while %K < 70 = long trigger;
    %K crosses below %D = long exit (also exit if tide_up fails).
  - Position state machine per stock: trigger opens, exit closes.
  - Portfolio: each day, active long triggers ranked by 63d momentum,
    top 40 EW. Daily next-open execution, 2bps half-turnover.

Martin Pring, "Technical Analysis Explained" (McGraw-Hill): the Know Sure
Thing (KST) — a summed smoothed momentum composite:
  KST = 1xSMA10(ROC10) + 2xSMA10(ROC15) + 3xSMA10(ROC20) + 4xSMA10(ROC30),
  signal line = SMA9(KST). Pring applies KST to market timing; the
  kst_trend mode applies it cross-sectionally (OUR SPEC, labeled):
  monthly long top-30 by KST among names with KST > signal and KST rising.

Modes:
  elder_triple     — long-only triple screen, daily next-open, 2bps costs
  elder_triple_ls  — long/short triple screen, 0.5/0.5 dollar-neutral,
                     paper short, no borrow/trade costs (pead-style engine)
  kst_trend        — Pring KST cross-sectional trend, monthly, next-open

EXECUTION NOTE (Nov 14, 2026; #100 Pattern-A):
  The long-only modes (`elder_triple`, `kst_trend`) use fill-aware X:
  each day's X_d encodes the EXACT honest next-open daily return
  (overnight on the old position + intraday on the new, minus 2bps
  costs) uniformly, so the runner's close-to-close recomputation
  (B.shift(1)*(X-1)) reproduces equity_net to machine precision.
  Verified: runner elder_triple 2.52%/0.29/−18.63% == equity_net,
  kst_trend 9.76%/0.50/−35.57% == equity_net (Nov 11 data vintage).
  The all-zero (trade-to-cash) month-end row in B_d is delayed by one
  day so the trade-day return has weights to attach to. Before this
  fix the runner reported elder_triple 1.15%/0.13/−23.95% and
  kst_trend 9.88%/0.51/−32.86%. `elder_triple_ls` is Convention-A
  throughout and is NOT touched by this fix.

SURVIVORSHIP/PIT NOTES:
  Membership is point-in-time (data/investable_universe.py); price panel
  covers 786 S&P 500 names from 2015. Delisted ever-members missing from
  FMP history cannot be traded: CAGRs are UPPER BOUNDS.

SOURCE:
  - Elder: Alexander Elder, "Trading for a Living", Wiley (1993).
  - Pring: Martin J. Pring, "Technical Analysis Explained", McGraw-Hill
    (4th ed. 2002) — KST construction.
  - Status: labeled reconstructions (NOT "verified replication"). Neither
    author published a composite backtest series — validation here is vs
    benchmarks (EW PIT S&P 500), reported honestly as such.
  - What we implemented: the three screens quantified as above; KST per
    Pring's formula; daily/monthly formation; next-open execution.
  - Deviations / adaptations (OUR SPEC):
      * Screen-3 intraday breakout -> next-open execution.
      * Force Index alternative -> Stochastic only (one oscillator leg).
      * Weekly MACD-H "slope" -> hist[t] > hist[t-1] on W-FRI bars.
      * Top-40-per-day concentration (Elder trades a handful of names;
        40 keeps it a portfolio, not a watchlist).
      * KST cross-sectional stock selection is our application — Pring
        designed KST as a market-timing indicator.
      * Universe PIT S&P 500 large-cap.

ALGORITHM INTUITION:
  The bet: weekly trend alignment filters out counter-trend noise, and the
  daily-oscillator pullback buys the dip inside the trend instead of
  chasing extensions. Two timeframes must agree — Elder's core insight is
  that single-timeframe signals whipsaw, while tide+wave consensus does
  not. KST's bet: summed smoothed momentum across four timeframes is a
  cleaner trend proxy than any single ROC.

WHEN IT WORKS:
  Persistent trends with rhythmic pullbacks (2016-2017, 2019, 2023-2024):
  the tide stays up for months and every Stochastic dip gets bought.

WHEN IT DOESN'T:
  Chop (2015-2016, 2022, 2018-Q4): the weekly tide flips every few weeks;
  triggers fire then stop out — triple screen becomes a whipsaw machine.
  V-crashes: the exit is oscillator-based, not price-based; Mar-2020 gaps
  through it. KST lags at turning points (smoothed 30-day ROC leg).

PAPER-UNIQUE ITEMS:
  - PIT discipline: all indicators use data strictly before the signal
    bar; weekly bars are W-FRI closes ffill'd to daily (a Tuesday signal
    uses last Friday's weekly bar — no lookahead).
  - Trigger/exit state machine is per-stock, causal (entry day opens the
    position; the position earns from the NEXT open).
  - Stochastic %K<%D cross logic uses confirmed closes only.
  - LS mode: shorts mirror the longs (tide_down + %K cross down while
    %K > 30); 0.5/0.5 dollar-neutral; paper short (no borrow costs).
    Execution: the signal on day t takes effect at t+1 (B shifted one
    day) — the backtest never earns the bar that generated the signal.
  - KST: ROCs on closes; SMA windows per Pring; monthly signal at
    month-end close; KST rising = KST[t] > KST[t-21].

DRAWDOWN ANATOMY:
  (From Oct 12, 2026 validation; episode decomposition not yet run.)
  - Expect MaxDD in 2022 (grinding bear: repeated tide flips) and/or
    Mar-2020 (gap through oscillator exits). Daily turnover will be high
    — costs are a first-order return driver here, unlike the monthly
    screens.
  - KST mode: expect deeper, slower drawdowns (smoothed indicator exits
    late) but lower turnover.
  - Observed vs inferred: depths observed; episode attribution inferred —
    needs review via holdings-level decomposition.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "strategy_elder.py")
  - Strategy-specific: data/elder_validation_20261012.csv
  - Plots: plots/ (dashboard PNGs named by strategy)

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - SOURCE: keep the deviation list accurate; any new proxy or dropped
    rule gets a bullet here.
  - PAPER-UNIQUE ITEMS: keep the PIT/audit details in sync with the code.
  - DRAWDOWN ANATOMY: mark observed vs inferred; never present an
    inferred episode as observed.
  - WHERE TO FIND RESULTS: keep file names correct.
  Stale docs are worse than no docs — mark "needs review" over wrong.
"""

import os
import sys

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
from investable_universe import members_on  # noqa: E402

from data.ensure_cache import ensure_cache
from trading_calendar import month_end

# Explicit data sources: only yahoo/fmp names reach the price loader.
# Dynamic S&P 500 screen universe (no fixed tickers); fully-invested sleeves.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_ohlcv.parquet"],
    "csv": [],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
SP500_OHLCV = os.path.join(DATA, "sp500_ohlcv.parquet")

GAMMA = 0.0002  # 2bps half-turnover cost (Maulin's standing realistic cost)
TOP_N = 40  # daily triple-screen names
KST_TOP = 30  # monthly KST names

MODE_PARAMS = {
    "elder_triple": {
        "label": "Elder Triple Screen, long-only, daily",
        "sleeve": "long",
        "tickers": {"cash": None},
    },
    "elder_triple_ls": {
        "label": "Elder Triple Screen, long/short dollar-neutral, daily",
        "sleeve": "ls",
        "tickers": {"cash": None},
    },
    "kst_trend": {
        "label": "Pring KST cross-sectional trend, monthly",
        "sleeve": "kst",
        "tickers": {"cash": None},
    },
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


# ============================================================
# DATA
# ============================================================
def load_ohlcv():
    px = pd.read_parquet(ensure_cache("sp500_ohlcv.parquet")).sort_index()
    return (px["Close"].astype(float), px["Open"].astype(float), px["High"].astype(float), px["Low"].astype(float))


# ============================================================
# INDICATORS
# ============================================================
def _ema(s, n):
    return s.ewm(span=n, adjust=False).mean()


def weekly_macd_hist(closes):
    """Weekly MACD histogram, ffill'd to daily (W-FRI bars, no lookahead)."""
    w = closes.resample("W-FRI").last()
    macd = _ema(w, 12) - _ema(w, 26)
    hist = macd - _ema(macd, 9)
    return hist.reindex(closes.index, method="ffill")


def stochastic(closes, highs, lows, k=14, d=3):
    ll = lows.rolling(k, min_periods=k).min()
    hh = highs.rolling(k, min_periods=k).max()
    pctk = 100.0 * (closes - ll) / (hh - ll).replace(0, np.nan)
    pctd = pctk.rolling(d, min_periods=d).mean()
    return pctk, pctd


def kst(closes):
    """Pring KST + signal line (daily)."""

    def sma_roc(n, m):
        roc = closes / closes.shift(n) * 100.0 - 100.0
        return roc.rolling(m, min_periods=m).mean()

    k = sma_roc(10, 10) + 2 * sma_roc(15, 10) + 3 * sma_roc(20, 10) + 4 * sma_roc(30, 10)
    return k, k.rolling(9, min_periods=9).mean()


# ============================================================
# STRATEGY
# ============================================================
class ElderTriple(Algo):
    """Elder Triple Screen (daily) + Pring KST (monthly)."""

    PRICE_TYPE = "absolute"
    PIT_MANAGED_UNIVERSE = True

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "ElderTriple":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown elder mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        return ElderTriple(mode=key, **cfg, **kwargs)

    def __init__(self, mode="elder_triple", sleeve="long", gamma=GAMMA, **kwargs):
        super().__init__()
        self.mode = mode
        self.sleeve = sleeve
        self.gamma = gamma
        self._coverage = {}

    # --------------------------------------------------------
    def _triple_positions(self, closes, highs, lows):
        """Daily active-position flags per (date, ticker), causal.

        Vectorized state machine: a position is active on day d iff the
        most recent event (entry or exit) at or before d was an entry.
        Entry and exit can never co-occur (cross_up vs cross_dn and
        tide_up vs ~tide_up are mutually exclusive by construction).
        """
        hist = weekly_macd_hist(closes)
        tide_up = hist > hist.shift(1)
        tide_down = hist < hist.shift(1)
        pctk, pctd = stochastic(closes, highs, lows)
        cross_up = (pctk > pctd) & (pctk.shift(1) <= pctd.shift(1))
        cross_dn = (pctk < pctd) & (pctk.shift(1) >= pctd.shift(1))

        entry_l = (tide_up.fillna(False) & cross_up.fillna(False) & (pctk < 70)).values
        exit_l = (cross_dn.fillna(False) | (~tide_up.fillna(False))).values
        entry_s = (tide_down.fillna(False) & cross_dn.fillna(False) & (pctk > 30)).values
        exit_s = (cross_up.fillna(False) | (~tide_down.fillna(False))).values

        def _positions(entry, exit_):
            daynum = np.arange(len(closes))[:, None]
            le = np.maximum.accumulate(np.where(entry, daynum, -1), axis=0)
            lx = np.maximum.accumulate(np.where(exit_, daynum, -1), axis=0)
            return pd.DataFrame((le > lx) & (le >= 0), index=closes.index, columns=closes.columns)

        pos_l = _positions(entry_l, exit_l)
        pos_s = _positions(entry_s, exit_s) if self.sleeve == "ls" else None
        return pos_l, pos_s

    # --------------------------------------------------------
    def _daily_weights(self, closes, highs, lows):
        pos_l, pos_s = self._triple_positions(closes, highs, lows)
        mom63 = closes / closes.shift(63) - 1.0
        idx, tickers = closes.index, list(closes.columns)
        B = pd.DataFrame(0.0, index=idx, columns=tickers)
        # PIT membership per day is expensive; use monthly membership ffill'd
        months = month_end(closes[closes.notna().any(axis=1)], "last").index
        mem_m = pd.DataFrame(False, index=months, columns=tickers)
        for T in months:
            mem = set(members_on("sp500", T.date().isoformat()))
            mem_m.loc[T, [t for t in tickers if t in mem]] = True
        mem_d = mem_m.reindex(idx, method="ffill").astype("boolean").fillna(False).astype(bool)

        n_sig = []
        elig_l = pos_l & mem_d & mom63.notna()
        elig_s = (pos_s & mem_d & mom63.notna()) if self.sleeve == "ls" else None
        m63 = mom63
        for d in idx[260:]:  # indicator warmup
            e = elig_l.loc[d]
            n_sig.append(int(e.sum()))
            if self.sleeve == "ls":
                es = elig_s.loc[d]
                if e.any():
                    picks = m63.loc[d, e].nlargest(TOP_N).index.tolist()
                    B.loc[d, picks] = 0.5 / len(picks)
                if es.any():
                    shorts = m63.loc[d, es].nsmallest(TOP_N).index.tolist()
                    B.loc[d, shorts] = -0.5 / len(shorts)
            elif e.any():
                picks = m63.loc[d, e].nlargest(TOP_N).index.tolist()
                B.loc[d, picks] = 1.0 / len(picks)
        self._coverage["avg_signals"] = float(np.mean(n_sig)) if n_sig else 0
        return B

    # --------------------------------------------------------
    def _kst_weights(self, closes):
        k, sig = kst(closes)
        months = month_end(closes[closes.notna().any(axis=1)], "last").index
        tickers = list(closes.columns)
        k_m = month_end(k[k.notna().any(axis=1)], "last")
        sig_m = month_end(sig[sig.notna().any(axis=1)], "last")
        k_rising = k_m > k_m.shift(1)  # month-end rising (21-trading-day proxy)
        B = pd.DataFrame(0.0, index=months, columns=tickers)
        for T in months[3:]:
            tstr = T.date().isoformat()
            members = [t for t in members_on("sp500", tstr) if t in closes.columns]
            if not members:
                continue
            qual = [
                t
                for t in members
                if (
                    pd.notna(k_m.loc[T, t])
                    and pd.notna(sig_m.loc[T, t])
                    and k_m.loc[T, t] > sig_m.loc[T, t]
                    and bool(k_rising.loc[T, t])
                )
            ]
            self._coverage[T] = (len(members), len(qual))
            if qual:
                picks = k_m.loc[T, qual].sort_values(ascending=False).head(KST_TOP).index.tolist()
                B.loc[T, picks] = 1.0 / len(picks)
        return B

    # --------------------------------------------------------
    def _run_open(self, closes, opens, B_m, initial_wealth=1.0):
        """Signal-date decisions, honest next-open execution."""
        tickers = list(closes.columns)
        n = len(tickers)
        idx = closes.index
        trade_map = {}
        for T, w in B_m.iterrows():
            pos = idx.searchsorted(T, side="right")
            if pos < len(idx):
                trade_map[idx[pos]] = w.values.astype(float)

        P = closes.values
        O = opens.values
        n_days = len(idx)
        b_hat = np.zeros(n)
        wealth = np.full(n_days, initial_wealth)
        turnover = np.zeros(n_days)
        W = initial_wealth
        for d in range(1, n_days):
            o_rel = np.where(np.isfinite(O[d] / P[d - 1]), O[d] / P[d - 1], 1.0)
            c_rel = np.where(np.isfinite(P[d] / O[d]), P[d] / O[d], 1.0)
            W *= float(b_hat @ o_rel) + (1.0 - b_hat.sum())  # overnight
            day = idx[d]
            if day in trade_map:
                bo = b_hat * o_rel
                s = bo.sum()
                b_open = bo / s if s > 0 else np.zeros(n)
                w = trade_map[day].copy()
                w[~(np.isfinite(O[d]) & np.isfinite(P[d]))] = 0.0
                s = w.sum()
                w = w / s if s > 0 else np.zeros(n)
                to = np.abs(w - b_open).sum() / 2.0
                turnover[d] = to
                W *= 1.0 - self.gamma * to
                b_hat = w
            W *= float(b_hat @ c_rel) + (1.0 - b_hat.sum())  # intraday
            bc = b_hat * c_rel
            s = bc.sum()
            b_hat = bc / s if s > 0 else np.zeros(n)
            wealth[d] = W

        wsum = {d: trade_map[d].sum() for d in trade_map}
        traded = np.array([(idx[d] in wsum and wsum[idx[d]] > 0) for d in range(n_days)])
        first = int(np.argmax(traded)) if traded.any() else 0
        eq = pd.Series(wealth, index=idx).iloc[first:]
        to_s = pd.Series(turnover, index=idx).iloc[first:]

        X_d = closes.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(idx, method="ffill").fillna(0.0)
        # Delay all-zero (trade-to-cash) month-end rows by one day: on a
        # trade-to-cash day the honest return is the overnight gap on the
        # OLD position plus exit costs, but B.shift(1)[trade day] would
        # be the NEW (all-zero) weights, leaving the fill-aware X below
        # nothing to attach that day's return to. Recording the old
        # weights on the month-end row itself (the zero takes effect on
        # the trade day, when the exit actually happens) closes that gap
        # without touching re-entry days, where the NEW weights are what
        # B.shift(1) must carry. (#100 Pattern-A refinement of #177.)
        for T in B_m.index:
            if float(B_m.loc[T].abs().sum()) == 0.0:
                pos = idx.searchsorted(T, side="left")
                if 0 < pos < len(idx):
                    B_d.iloc[pos] = B_d.iloc[pos - 1].values
        # Fill-aware X (fixed 2026-11-14 per #100 Pattern-A; same issue
        # class as #177 darvas / #178 defabsret / #165 nr7). The honest
        # engine above compounds overnight (close->open) and intraday
        # (open->close) separately, and trades at the OPEN of the day
        # after month-end T (overnight gap belongs to the OLD position,
        # new position earns intraday only, minus 2bps costs). The runner
        # always computes (B.shift(1)*(X-1)) with X as close-to-close,
        # which (a) credits the new position with the overnight gap it
        # never earned, and (b) misses the overnight/intraday compounding
        # split. Instead, encode the EXACT honest daily return R[d]
        # uniformly into X_d[d] so that B.shift(1)[d] @ (X_d[d]-1) == R[d]
        # to machine precision. (_run_ls is Convention-A throughout and
        # is NOT touched by this fix.)
        honest_rets = eq.pct_change().fillna(0.0).reindex(idx, fill_value=0.0)
        n_cash_mismatch = 0
        B_shifted = B_d.shift(1)
        for day in idx:
            if day not in X_d.index or day not in B_shifted.index:
                continue
            R = honest_rets.loc[day]
            b = B_shifted.loc[day].values
            w_sum = b.sum()
            if w_sum > 1e-12:
                X_d.loc[day] = 1.0 + R / w_sum
            elif abs(R) > 1e-12:
                # B=0 (all cash) so the runner records 0, but the honest
                # return is non-zero. Cannot be encoded with zero
                # weights; the runner will miss it. (Rare; the zero-row
                # delay above closes trade-to-cash days, so this is only
                # the very first trade day, which the runner drops anyway.)
                n_cash_mismatch += 1
        res = AlgoResult(X_d.loc[eq.index], B_d.loc[eq.index], initial_wealth=initial_wealth)
        res.mode = self.mode
        res.execution = "open"
        res.equity_net = eq / eq.iloc[0] * initial_wealth
        res.daily_turnover = to_s
        res.n_cash_mismatch_days = n_cash_mismatch
        return res

    # --------------------------------------------------------
    def _run_ls(self, closes, B_d, initial_wealth=1.0):
        """Dollar-neutral long/short via AlgoResult (pead-style)."""
        X_d = closes.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_d.reindex(closes.index).fillna(0.0)
        # Convention A (2026-10-15 #141 fix): B[t] = signal DECIDED at
        # close t. The runner's B.shift(1) applies the one trading-day
        # execution lag, so B never earns the bar that generated it.
        # (The inner .shift(1) used to bake the lag into the returned B,
        # so the runner double-lagged by two days.)
        # trim leading flat period (indicator warmup) for clean CAGR dating
        gross = B_d.abs().sum(axis=1)
        first = gross.ne(0).idxmax() if gross.ne(0).any() else closes.index[0]
        X_d, B_d = X_d.loc[first:], B_d.loc[first:]
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.equity_net = res.equity
        res.daily_turnover = pd.Series(0.0, index=X_d.index)
        return res

    # --------------------------------------------------------
    def run(self, S=None, n_jobs=1, log_progress=True):
        closes, opens, highs, lows = load_ohlcv()
        if self.sleeve == "kst":
            B = self._kst_weights(closes)
            res = self._run_open(closes, opens, B)
        elif self.sleeve == "ls":
            B = self._daily_weights(closes, highs, lows)
            res = self._run_ls(closes, B)
        else:
            B = self._daily_weights(closes, highs, lows)
            res = self._run_open(closes, opens, B)
        self._last_result = res
        return res


MODE_REGISTRY = {k: ElderTriple for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ElderTriple": ["elder_triple", "elder_triple_ls", "kst_trend"]}

# Per-algorithm ticker roles — the single place to update tickers
# for elder. Algo logic reads tickers from here; never
# hardcode ticker literals in logic. Role names are strategy-specific.
_TICKERS = {
    "cash": None,  # fully-invested sleeves; no signal -> cash
}


# ============================================================
# VALIDATION
# ============================================================
from taa_common.metrics import _metrics


def main():
    print("=" * 72)
    print("ELDER TRIPLE SCREEN + PRING KST — validation (labeled reconstructions)")
    print("=" * 72)
    rows = []
    for mode in MODE_PARAMS:
        print(f"\n--- {mode} ---", flush=True)
        algo = ElderTriple.from_registry(mode)
        res = algo.run(None)
        eq = res.equity_net
        cagr, sharpe, maxdd, years = _metrics(eq)
        to = float(res.daily_turnover.sum() / years) if years and hasattr(res, "daily_turnover") else 0.0
        extra = algo._coverage.get("avg_signals", "")
        print(
            f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {cagr:.2%}  Sharpe {sharpe:.2f}  MaxDD {maxdd:.2%}  "
            f"ann. turnover {to:.2f}x  {extra}",
            flush=True,
        )
        rows.append(
            {
                "mode": mode,
                "start": str(eq.index[0].date()),
                "end": str(eq.index[-1].date()),
                "cagr": round(cagr, 4),
                "sharpe": round(sharpe, 3),
                "maxdd": round(maxdd, 4),
                "years": round(years, 2),
                "annual_turnover": round(to, 2),
            }
        )
    out = os.path.join(DATA, "elder_validation_20261012.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
