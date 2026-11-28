#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LIQUIDITY-FILTERED 12-1 MOMENTUM on S&P 500 point-in-time members.
------------------------------------------------------------------
Academic basis: Jegadeesh & Titman (1993, Journal of Finance),
"Returns to Buying Winners and Selling Losers": 6-month formation /
6-month holding long-short momentum earns ~1% per month (1965-1989).
The 12-1 variant (12-month return skipping the most recent month, after
Jegadeesh 1990 / the short-term reversal finding) is the modern workhorse.

This file implements LONG-ONLY 12-1 momentum on S&P 500 PIT members with
a liquidity screen: exclude stocks below the median 63-trading-day median
dollar volume (close x volume). Motivation: momentum crashes concentrate
in illiquid names (the filter is our addition, not Jegadeesh-Titman's —
a long-only large-cap momentum sleeve has no paper benchmark; the TEST
is the filter's marginal effect, nofilter vs filtered).

Modes:
  liqmom_top20    — 12-1 momentum, top 20 equal-weight, liquidity filter ON
  liqmom_nofilter — identical momentum WITHOUT the liquidity filter
                    (measures the filter's marginal contribution)
  liqmom_top10    — filter ON, top 10 (concentration check)

CITATIONS:
  - Jegadeesh & Titman (1993, JF): ~1%/month long-short (6/6), 1965-1989.
  - Jegadeesh (1990, JF): short-term reversal — the "skip-a-month" in 12-1.
  - Daniel & Moskowitz (2016, JFE): momentum crashes (why a liquidity
    screen is motivated — crashes concentrate in illiquid losers).
  - The median-dollar-volume filter is our construction (no paper claims
    it); liqmom_nofilter exists to measure it.

ASSUMPTIONS (flagged):
  - A1: Long-only (no short leg): the paper's ~1%/month is long-short;
    ours cannot match it by construction — validate the FILTER's marginal
    effect (nofilter vs filtered), not the raw number vs 1993.
  - A2: Both modes share the same candidate universe (13 months of price
    history + 63 days of volume history + PIT membership), so nofilter
    vs filtered isolates the filter cleanly.
  - A3: Dollar volume = 63-trading-day MEDIAN of (close x volume) —
    median resists single-day volume spikes better than the mean.
  - A4: Equal-weight top-N, monthly rebalance, no transaction costs
    (monthly single-stock turnover is high — costs would bite).
  - A5: Momentum = month-end close(t-1) / close(t-13) - 1 on the 1995+
    close panel — the 12 monthly returns from t-12 through t-1, with the
    most recent month skipped (reversal). (Fixed Oct 2026: was t-12,
    an 11-1, off-by-one.)
  - A6: Uninvested weight sits in 0 (cash at 0%); the sleeve is long-only.

SOURCE:
  - Paper/site: Jegadeesh & Titman (1993, JF) — "Returns to Buying Winners
    and Selling Losers".
  - URL: n/a (journal).
  - Status: verified rules (12-1 momentum ranking); liquidity filter is
    ORIGINAL RESEARCH (our addition, motivated by Daniel & Moskowitz 2016
    on momentum crashes concentrating in illiquid names).
  - What we implemented: long-only 12-1 momentum on S&P 500 PIT members,
    top-20/top-10 equal weight, above-median 63d median dollar-volume
    screen, monthly rebalance.
  - Our deviations: long-only (paper is long-short); large-cap PIT
    universe (paper is CRSP all-stocks); liquidity filter is ours.
  - Validation: the test is liqmom_top20 vs liqmom_nofilter (filter's
    marginal effect). Measured 2015-04-30 -> 2026-10-09 (runner path,
    Nov 2026): top20 19.79% / 0.70 / -36.44% vs nofilter 19.12% / 0.69 /
    -39.59% — the filter adds +0.67pp CAGR, +0.02 Sharpe and cuts MaxDD
    by 3.1pp. top10 (filtered): 23.35% / 0.72 / -38.53%. J-T's ~1%/mo
    is LONG-SHORT and not a level benchmark for this long-only
    large-cap sleeve.
    (Fix history: Oct 2026 — momentum corrected from 11-1 (t-1/t-12)
    to true 12-1 (t-1/t-13). Nov 2026 #40: the Oct 2026 month-end
    conversion is proven result-neutral for this file — pre/post code
    are bit-identical on the same data on all 3 modes. The drift vs
    the Oct 15 baseline (top20 17.00%, nofilter 17.31%, top10 18.48%)
    is price-panel data vintage: three surviving pulls of the S&P 500
    panel give top20 19.79% (Oct 11 pull), 18.07% (Oct 15 23:41 pull)
    and 17.00% (baseline pull) — between the Oct 11 and Oct 15 pulls
    2.3M of 4.0M overlapping closes changed (24k cells by >1%, 409 of
    503 tickers), i.e. Yahoo dividend/split adjustments restate history
    between pulls, and the concentrated top-10 is the most sensitive.
    No code change; re-baseline on a frozen snapshot to close the gate.)

ALGORITHM INTUITION:
  Bets that relative-strength persists at 3-12 month horizons (slow
  information diffusion / herding / disposition effects), and that
  screening out illiquid names avoids the stocks where momentum crashes
  and implementation shortfall concentrate.

WHEN IT WORKS:
  Trending, leadership-driven markets with persistent sector rotation
  (e.g. 2016-2019, 2023-2024). Large-cap momentum is smoother than the
  all-stock version — lower return, lower crash risk.

WHEN IT DOESN'T:
  Sharp reversals / momentum crashes (Mar-2009, Mar-2020 rebounds):
  winners keep falling, losers snap back. Monthly rebalancing lags the
  turn by design.

PAPER-UNIQUE ITEMS:
  - 12-1 momentum (skip-a-month) on PIT S&P 500, top-20/top-10
    equal-weight, monthly.
  - Liquidity filter: above cross-sectional MEDIAN of 63d median dollar
    volume — our addition; nofilter mode isolates its contribution.
  - Same candidate universe for filtered/unfiltered (A2) for a clean
    ablation.
  - Nov 2026 #40 verdict: month-end conversion result-neutral
    (bit-identical pre/post on the same data, all 3 modes); drift vs
    the Oct 15 baseline is price-panel data vintage (see SOURCE).
    No logic change in this fix.

DRAWDOWN ANATOMY (liqmom_top20, measured 2015-04-30 -> 2026-10-09,
post-Oct-2026 12-1 fix, re-measured Nov 2026):
  - Episode 1: peak 2020-02-19, trough 2020-03-23, -36.44%, recovered
    2020-07-22. Cause: COVID crash — momentum whipsaw (winners sold,
    the March rebound favored prior losers).
    Mechanism: classic momentum crash; the strategy kept holding
    pre-crash winners into the fastest drawdown on record. [observed]
  - Episode 2: peak 2026-06-22, trough 2026-07-29, -34.74%, NOT
    recovered by 2026-10-09. Cause: mid-2026 rotation/selloff in
    prior winners.
    Mechanism: concentrated winner book hit by a sharp leadership
    rotation; monthly rebalance lagged the turn. [observed]
  - Episode 3: peak 2018-10-01, trough 2018-12-24, -29.59%, recovered
    2019-08-29. Cause: Q4 2018 selloff — momentum winners de-rated
    with the broad market. [observed]
  (The Q1 2025 tariff episode, -28.65% peak 2025-02-18 -> trough
  2025-04-08, is now the 4th-deepest on current data.)
  Lesson: the liquidity filter dampens but does not prevent momentum
  crashes — all three episodes are reversal/rotation events, the known
  failure mode of cross-sectional momentum.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none yet — see validation output below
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
from data.ensure_cache import ensure_cache
from data.investable_universe import members_on
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_ohlcv.parquet", "sp500_prices.parquet"],
    "csv": [],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
CLOSE_CACHE = os.path.join(DATA, "sp500_prices.parquet")  # 1995+ daily closes
OHLCV_CACHE = os.path.join(DATA, "sp500_ohlcv.parquet")  # 2015+ OHLCV

MOM_LOOKBACK = 13  # 12-1 momentum (A5): P(t-1)/P(t-13) spans the 12
# months ending one month ago (most recent skipped).
DVOL_WINDOW = 63  # 63-trading-day median dollar volume (A3)


# ============================================================
# MODE REGISTRY
# ============================================================
LIQMOM_MODE_REGISTRY = {
    "liqmom_top20": {
        "label": "12-1 momentum top 20, above-median 63d dollar volume",
        "citation": "Jegadeesh & Titman (1993); liquidity filter (our addition).",
        "tickers": {"cash": None},  # long-only; uninvested weight sits in 0 (A6)
        "top_n": 20,
        "liquidity_filter": True,
    },
    "liqmom_nofilter": {
        "label": "12-1 momentum top 20 WITHOUT liquidity filter (ablation)",
        "citation": "Ablation mode: isolates the liquidity filter's contribution.",
        "tickers": {"cash": None},
        "top_n": 20,
        "liquidity_filter": False,
    },
    "liqmom_top10": {
        "label": "12-1 momentum top 10, above-median 63d dollar volume",
        "citation": "Concentration check on the filtered version.",
        "tickers": {"cash": None},
        "top_n": 10,
        "liquidity_filter": True,
    },
}


# ============================================================
# DATA LOADING
# ============================================================
_panel_cache = {}


def _load_panels():
    if "panels" in _panel_cache:
        return _panel_cache["panels"]
    px = pd.read_parquet(ensure_cache("sp500_prices.parquet")).sort_index()
    px.columns = [c.replace(".", "-") for c in px.columns]
    o = pd.read_parquet(ensure_cache("sp500_ohlcv.parquet")).sort_index()
    o.columns = pd.MultiIndex.from_tuples(
        [(f, c.replace(".", "-")) for f, c in o.columns],
        names=o.columns.names,
    )
    _panel_cache["panels"] = (px, o["Close"], o["Volume"])
    return _panel_cache["panels"]


# ============================================================
# STRATEGY
# ============================================================
class LiqMomAlgo(Algo):
    PIT_MANAGED_UNIVERSE = True  # #25: loads own panel; runner supplies minimal frame
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "LiqMomAlgo":
        key = mode.lower()
        if key not in LIQMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown LiqMom mode: {mode}")
        cfg = LIQMOM_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        return LiqMomAlgo(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(self, mode="liqmom_top20", tickers=None, top_n=20, liquidity_filter=True, index="sp500", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        # Ticker ROLES live in config; logic never uses ticker literals.
        self.tickers = dict(tickers) if tickers else {}
        self.top_n = int(top_n)
        self.liquidity_filter = bool(liquidity_filter)
        self.index = index
        self.investable = []
        self._filter_cut = {}  # month -> # cut by liquidity filter (diagnostic)

    # --------------------------------------------------------
    def _compute_monthly_weights(self, px_daily):
        px, o_close, o_vol = _load_panels()
        # 63d median dollar volume on the OHLCV panel (A3), month-end sampled
        dvol = (o_close * o_vol).rolling(DVOL_WINDOW).median()
        # last-tradable-day labels (values unchanged; signal dates must be trading days)
        _td = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        px_m = month_end(px[px.notna().any(axis=1)], "last")
        px_m = px_m.set_axis(px_m.index.to_period("M")).reindex(_td.to_period("M"))
        px_m.index = _td
        months = px_m.index
        # 12-1 momentum on month-end closes (A5)
        mom = px_m.shift(1) / px_m.shift(MOM_LOOKBACK) - 1.0
        _dvol_m = month_end(dvol[dvol.notna().any(axis=1)], "last")
        _dvol_m = _dvol_m.set_axis(_dvol_m.index.to_period("M")).reindex(months.to_period("M"))
        _dvol_m.index = months
        tickers = list(px.columns)
        self.investable = tickers
        B = pd.DataFrame(0.0, index=months, columns=tickers)

        mom = mom.reindex(months)
        dvol_m = _dvol_m
        # align dvol columns to px columns (intersection; both normalized)
        common = px.columns.intersection(dvol_m.columns)

        for M in months:
            pit = set(members_on(self.index, M.date()))
            mrow = mom.loc[M].dropna()
            drow = dvol_m.loc[M].reindex(mrow.index).dropna()
            # candidate universe: PIT + momentum + volume history (A2)
            cand = mrow.index[mrow.index.isin(pit) & mrow.index.isin(drow.index) & mrow.index.isin(common)]
            if len(cand) == 0:
                continue
            if self.liquidity_filter:
                med = drow.loc[cand].median()
                keep = cand[drow.loc[cand] >= med]
                self._filter_cut[M] = len(cand) - len(keep)
                cand = keep
            if len(cand) == 0:
                continue
            picks = mrow.loc[cand].sort_values(ascending=False).head(self.top_n).index.tolist()
            if picks:
                B.loc[M, picks] = 1.0 / len(picks)
        return B

    def compute_valid_start_date(self, prices_daily):
        # Binding constraint: 63 trading days of OHLCV (from 2015-01-02) for
        # the dollar-volume panel. 12-1 momentum on the 1995 close panel is
        # valid long before that, so start = first month-end with dvol data.
        _, _, o_vol = _load_panels()
        dvol_m = month_end(o_vol.rolling(DVOL_WINDOW).median(), "last").dropna(how="all")
        months = month_end(prices_daily[prices_daily.notna().any(axis=1)], "last").index
        months = months.intersection(dvol_m.index)
        return months[0] if len(months) else prices_daily.index[0]

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        B_m = self._compute_monthly_weights(prices_daily)
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(px.index).ffill().fillna(0.0).reindex(columns=self.investable)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # single-stock sleeve: load constituent panel internally
        px, _, _ = _load_panels()
        return self.run_daily_direct(px)


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("LIQUIDITY-FILTERED 12-1 MOMENTUM — validation")
    print("=" * 72)
    for mode in LIQMOM_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        algo = LiqMomAlgo.from_registry(mode)
        res = algo.run(None)
        eq = res.equity
        stats = compute_stats(eq)
        avg_cut = np.mean(list(algo._filter_cut.values())) if algo._filter_cut else float("nan")
        print(
            f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {stats['CAGR']:.2%}  Sharpe {stats['Sharpe']:.2f}  "
            f"MaxDD {stats['MaxDD']:.2%}  avg names cut by filter: "
            f"{avg_cut:.0f}",
            flush=True,
        )
    print(
        "\nTest = liqmom_top20 vs liqmom_nofilter (filter's marginal effect). "
        "J-T (1993) ~1%/mo is LONG-SHORT; ours is long-only — not comparable "
        "in level."
    )


if __name__ == "__main__":
    main()
