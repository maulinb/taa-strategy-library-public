#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TURN-OF-THE-MONTH (TOM) SEASONALITY — calendar anomaly on SPY.

Academic basis:
  - Ariel (1987), "A Monthly Effect in Stock Returns", Journal of Financial
    Economics 18: mean daily return on the first half of the trading month
    (incl. the last trading day of the prior month) is significantly
    positive; the second half averages ~zero. The bulk of the monthly
    market return accrues in the first-half window.
  - Lakonishok & Smidt (1988), "Are Seasonal Anomalies Real? A Ninety-Year
    Perspective", Review of Financial Studies 1: the turn-of-the-month —
    roughly the last trading day plus the first three trading days — shows
    persistently positive abnormal returns over 90 years of DJIA data.
    Later literature converges on a ~4-day window (last 1 + first 3) as
    the classic TOM definition, with wider (last 2 + first 4) variants.

Rule: hold the equity leg (SPY) ONLY during the turn-of-month window,
otherwise hold the cash leg (BIL). The window is a pure calendar
construction — no lookahead by definition (month boundaries are known
ex ante); weights are set from the trading calendar and applied directly.

Modes:
  tom_4d       — classic: last trading day + first 3 trading days of month
                 in SPY, else BIL
  tom_6d       — wider window: last 2 + first 4 trading days in SPY, else BIL
  tom_spy_only — classic 4-day window in SPY, else uninvested (0)

CITATIONS:
  - Ariel (1987), JFE 18: first-half-of-month mean return >> second half;
    bulk of monthly return accrues in the TOM window.
  - Lakonishok & Smidt (1988), RFS 1: 90-year DJIA evidence for the
    turn-of-the-month effect (last 1 + first 3 trading days).

ASSUMPTIONS (flagged):
  - A1: Calendar effect implemented on TRADING days (exchange calendar),
    not calendar days. A month whose last trading day is e.g. the 29th
    still counts that day as "last".
  - A2: No transaction costs. The strategy trades ~8-12 round trips/year;
    costs would be small but nonzero.
  - A3: Cash leg is BIL (1-3m T-bill ETF, from 2007-05-30); pre-BIL the
    strategy cannot run — valid start is BIL inception. tom_spy_only
    holds 0 (uninvested) outside the window, so its economics are
    window-only by construction.
  - A4: Execution: weights are calendar-known ex ante, so they are
    applied directly to the day's return (equivalent to setting the
    position at the prior close / trading at the open).
  - A5: This is a documented ANOMALY, not a risk-based strategy. The
    literature shows the effect attenuating post-publication; the
    backtest should be read as a measurement of the anomaly's historical
    footprint, not a live trading recommendation.

SOURCE:
  - Papers: Ariel (1987), JFE 18; Lakonishok & Smidt (1988), RFS 1.
  - Status: rule replication of the classic TOM window definitions on
    SPY total-return prices.
  - What we implemented: hold-SPY-only-in-window / BIL-outside, daily,
    three window definitions.
  - Our deviations: SPY instead of the papers' value-weighted CRSP/DJIA
    index; BIL as the out-of-window leg (papers measure raw returns);
    no cost model (A2).
  - Validation: papers claim the bulk of monthly return accrues in the
    TOM window. Ours on SPY 1993-01-29 -> 2026-10-09: in-window mean
    8.0 bps/day vs out-of-window 4.0 bps/day (4-day window, 19.1% of
    trading days); 34.4% of SPY's cumulative log-return accrues
    in-window (6-day window: 47.9% in 28.7% of days). Strategy
    2007-05-30 -> 2026-10-09: tom_4d 3.69% / 0.45 / -15.81%, tom_6d
    4.28% / 0.41 / -32.85%; tom_spy_only (1993-01-29 ->) 3.55% / 0.45 /
    -18.36% (Nov 11 run, after the Nov 14 #100 fix below). VERDICT: the
    anomaly's DIRECTION replicates (in-window daily mean 2x
    out-of-window) but is attenuated vs the papers' "bulk" claim —
    consistent with post-publication decay. Labeled anomaly, not
    risk-based (A5).
  - EXECUTION NOTE (Nov 14, 2026; #100 Pattern-A): A4 says the weights
    are calendar-known and applied directly to the day's return, but
    the runner's B.shift(1) made them earn the day AFTER the window
    (one day late — the runner reported tom_4d 3.60% / 0.41 / −27.72%,
    tom_6d 3.43% / 0.34 / −29.59%, tom_spy_only 4.35% / 0.53 / −28.96%).
    Now each day's weights are recorded one day early (B[d] = W[d+1])
    so the runner's shift lands them on the correct day, and
    res.equity_net is the honest A4 equity. Verified Nov 14: the runner
    now reproduces equity_net to machine precision (max|dret| =
    1.11e-16), and the MaxDDs match the documented A4 figures exactly.
    This is a B-recording fix, not fill-aware X: fill-aware X cannot
    encode tom_spy_only's window-entry days (B.shift(1) is all-zero
    coming out of cash). Recording calendar-known weights a day early
    is sanctioned by A4 — it is not data lookahead.

ALGORITHM INTUITION:
  Bets that the turn-of-the-month return concentration documented by
  Ariel and Lakonishok & Smidt persists: whatever its cause (payday
  liquidity flows, institutional window-dressing, settlement mechanics),
  the first few trading days of the month have historically earned most
  of the equity premium while the rest of the month earned ~nothing.
  Holding SPY only in-window harvests the premium with ~80% less time
  in the market.

WHEN IT WORKS:
  When the seasonal pattern holds — historically most decades. The
  strategy sidesteps mid-month drawdowns by construction (it is in BIL
  ~75-80% of trading days), so it shines in choppy, range-bound markets
  and in crashes that unfold mid-month.

WHEN IT DOESN'T:
  In strong trending bull markets where mid-month days also rally — the
  strategy forfeits all of that. Documented post-publication decay of
  calendar anomalies applies: if the effect has been arbitraged away,
  the strategy is just a low-exposure SPY timer.

PAPER-UNIQUE ITEMS:
  - The window definitions themselves: last 1 + first 3 (Lakonishok &
    Smidt's 4-day TOM) and last 2 + first 4 (wider literature variant).
  - Ariel's first-half/second-half split: we report the diagnostic
    (in-window vs out-of-window mean daily return) alongside the
    strategy, which is the paper's actual test statistic.
  - Labeled explicitly as an anomaly, not risk-based (standing rule
    for calendar effects).

DRAWDOWN ANATOMY:
  - Episode 1 (tom_4d, 2007-05-30 -> 2026-10-09): peak 2007-10-31,
    trough 2008-12-01, -15.81%, recovered 2009-06-01. Cause: GFC — even
    TOM-window days fell hard; but sitting in BIL ~80% of days cut
    SPY's -55% to -15.8%. Mechanism: time-out-of-market as the
    diversifier. [observed]
  - Episode 2 (tom_6d): peak 2007-12-20, trough 2009-03-30, -32.85%,
    recovered 2014-03-31. Cause: GFC again — the wider 6-day window
    held more of the crash, and the 2009 rebound's mid-month rallies
    were missed. [observed]
  - Episode 3 (tom_spy_only, 1993-01-29 -> 2026-10-09): peak 2002-05-01,
    trough 2002-10-31, -18.36%, recovered 2004-04-05. Cause: dot-com
    unwind final leg — TOM windows fell with the market. [observed]
  Lesson: the TOM construction cuts drawdowns roughly in proportion to
  time out of the market, but forfeits every mid-month rally; 3.6-4.5%
  CAGR is the price of the anomaly harvest. Matches the literature's
  attenuated post-publication footprint.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for
    strategy_turnmonth.py — has our result vs the source's claimed
    result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window; after next full run)
  - Strategy-specific: run `python3 strategy_turnmonth.py` (validation
    output incl. in-window vs out-of-window diagnostics)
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

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

# Paths come from ensure_cache(...) so TAA_DATA_DIR / offline sync is honored.


# ============================================================
# MODE REGISTRY
# ============================================================
TURNMONTH_MODE_REGISTRY = {
    "tom_4d": {
        "label": "Turn-of-month classic: SPY on last trading day + first 3 trading days of month, BIL otherwise",
        "citation": "Lakonishok & Smidt (1988), RFS: 90-year DJIA turn-of-the-month effect.",
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "last_days": 1,
        "first_days": 3,
        "cash_mode": "bil",
    },
    "tom_6d": {
        "label": "Turn-of-month wide: SPY on last 2 + first 4 trading days of month, BIL otherwise",
        "citation": "Wider TOM window variant from the seasonality literature (Ariel 1987 first-half logic).",
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "last_days": 2,
        "first_days": 4,
        "cash_mode": "bil",
    },
    "tom_spy_only": {
        "label": "Turn-of-month classic window in SPY, uninvested (0) outside the window",
        "citation": "Ablation: isolates the window's return contribution vs tom_4d's BIL carry.",
        "tickers": {"equity": "SPY", "cash": None},
        "last_days": 1,
        "first_days": 3,
        "cash_mode": "zero",
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TurnMonthAlgo": ["tom_4d", "tom_6d", "tom_spy_only"]}


# ============================================================
# DATA
# ============================================================
_px_cache = {}


def _load_prices():
    if "px" in _px_cache:
        return _px_cache["px"]
    px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True).sort_index()
    _px_cache["px"] = px
    return px


def _tom_window_mask(dates, last_days, first_days):
    """
    Boolean mask: True on trading days inside the TOM window.

    Window = last `last_days` trading days of each month plus the first
    `first_days` trading days of each month. Pure calendar construction —
    no lookahead (A1, A4).
    """
    dates = pd.DatetimeIndex(dates)
    ym = dates.to_period("M")
    mask = np.zeros(len(dates), dtype=bool)
    # positions within each month
    for _, grp in pd.Series(np.arange(len(dates)), index=dates).groupby(ym):
        idx = grp.values
        n = len(idx)
        last_idx = idx[max(0, n - last_days) :]
        first_idx = idx[: min(first_days, n)]
        mask[last_idx] = True
        mask[first_idx] = True
    return pd.Series(mask, index=dates)


# ============================================================
# STRATEGY
# ============================================================
class TurnMonthAlgo(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TurnMonthAlgo":
        key = mode.lower()
        if key not in TURNMONTH_MODE_REGISTRY:
            raise ValueError(f"Unknown turn-of-month mode: {mode}")
        cfg = TURNMONTH_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        return TurnMonthAlgo(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(self, mode="tom_4d", tickers=None, last_days=1, first_days=3, cash_mode="bil", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        # Ticker ROLES live in config; logic never uses ticker literals.
        self.tickers = dict(tickers) if tickers else {}
        self.equity = self.tickers.get("equity", "SPY")
        self.cash = self.tickers.get("cash")
        self.last_days = int(last_days)
        self.first_days = int(first_days)
        self.cash_mode = cash_mode

    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily):
        eq = prices_daily[self.equity].dropna()
        start = eq.index[0]
        if self.cash_mode == "bil" and self.cash in prices_daily.columns:
            start = max(start, prices_daily[self.cash].dropna().index[0])
        return start

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        cols = [self.equity]
        if self.cash_mode == "bil" and self.cash in prices_daily.columns:
            cols.append(self.cash)
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily.loc[start:, cols].sort_index().dropna(how="all")
        px = px.dropna()  # both legs must trade (A3)

        in_window = _tom_window_mask(px.index, self.last_days, self.first_days)
        W = pd.DataFrame(0.0, index=px.index, columns=cols)
        W.loc[in_window, self.equity] = 1.0
        if self.cash_mode == "bil":
            W.loc[~in_window, self.cash] = 1.0
        # cash_mode == "zero": out-of-window weight sits in 0 (uninvested)

        # Execution fix (2026-11-14 per #100 Pattern-A): A4 says the
        # weights are calendar-known ex ante, so they are applied directly
        # to the day's return (W[d] earns day d's return — "equivalent to
        # setting the position at the prior close"). The runner always
        # computes B.shift(1)*(X-1), so recording W as-is makes the
        # window-day weights earn the day AFTER the window (one day late).
        # Record each day's weights one day early (B[d] = W[d+1]) so the
        # runner's shift lands them on the correct day. This is a
        # B-recording fix, not a fill-aware-X one: fill-aware X cannot
        # encode tom_spy_only's window-entry days (B.shift(1) is all-zero
        # when coming out of cash, so no X can attach that day's return).
        # The weights are calendar-known, so recording them a day early
        # is sanctioned by A4 itself — it is not data lookahead.
        B = W.shift(-1)
        B.iloc[-1] = W.iloc[-1].values  # last row: no next day; keep the holding
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        # Honest A4 equity: W[d] applied directly to day d's return.
        honest_rets = (W * (X_d - 1.0)).sum(axis=1)
        eq = (1.0 + honest_rets).cumprod() * initial_wealth
        res = AlgoResult(X_d, B, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.execution = "open"  # calendar-known weights (A4)
        res.equity_net = eq
        res.in_window_frac = float(in_window.mean())
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        px = _load_prices()
        return self.run_daily_direct(px)


def _window_diagnostics():
    """Ariel/Lakonishok-style test: in-window vs out-of-window SPY returns."""
    px = _load_prices()
    spy = px["SPY"].dropna()
    r = spy.pct_change(fill_method=None)
    out = {}
    for name, (ld, fd) in {"tom_4d": (1, 3), "tom_6d": (2, 4)}.items():
        m = _tom_window_mask(r.index, ld, fd)
        ri, ro = r[m], r[~m]
        # fraction of cumulative log-return accruing in-window
        lr = np.log1p(r.fillna(0))
        frac = lr[m].sum() / lr.sum() if lr.sum() != 0 else np.nan
        out[name] = {
            "frac_days": float(m.mean()),
            "mean_in_bps": float(ri.mean() * 1e4),
            "mean_out_bps": float(ro.mean() * 1e4),
            "frac_cumret": float(frac),
            "start": r.index[0].date(),
            "end": r.index[-1].date(),
        }
    return out


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("TURN-OF-THE-MONTH — validation vs Ariel (1987); Lakonishok & Smidt (1988)")
    print("Paper: bulk of monthly return accrues in last-1 + first-3 window.")
    print("=" * 72)
    diag = _window_diagnostics()
    for name, d in diag.items():
        print(
            f"  {name}: {d['frac_days']:.1%} of trading days in window | "
            f"mean daily in-window {d['mean_in_bps']:.1f} bps vs "
            f"out-of-window {d['mean_out_bps']:.1f} bps | "
            f"fraction of SPY cumulative log-return in window: "
            f"{d['frac_cumret']:.1%}  ({d['start']} -> {d['end']})"
        )
    print()
    for mode in TURNMONTH_MODE_REGISTRY:
        print(f"--- {mode} ---", flush=True)
        algo = TurnMonthAlgo.from_registry(mode)
        res = algo.run(None)
        eq = res.equity
        stats = compute_stats(eq)
        print(
            f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {stats['CAGR']:.2%}  Sharpe {stats['Sharpe']:.2f}  "
            f"MaxDD {stats['MaxDD']:.2%}  days-in-window "
            f"{res.in_window_frac:.1%}",
            flush=True,
        )
    print(
        "\nTest = in-window vs out-of-window daily means (Ariel's test), "
        "fraction of cumulative return in window (Lakonishok & Smidt's "
        "claim), and strategy level vs SPY buy-and-hold."
    )


if __name__ == "__main__":
    main()
