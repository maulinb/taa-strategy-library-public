#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MOVING AVERAGE DISTANCE — cross-sectional 21d/200d MA ratio, long top decile.

Signal: for each stock, MA-distance = 21-day moving average / 200-day moving
average of the close. At each month-end, rank the universe by the ratio and
go long the top decile (equal-weight); a top-quintile mode is included as a
robustness check. Long-only, monthly rebalance, S&P 500 PIT members.

The rule is deliberately "retail": the ratio is 1.0 when the short trend
sits exactly on the long trend, >1 when the stock is extended above its
long-run average (persistent uptrend / recent strength), <1 in a drawdown
relative to its own history. Buying the top of the cross-section is a
trend-persistence bet dressed as a moving-average rule.

Modes:
  madist_topdecile   — long the top decile by 21d/200d MA ratio, equal-weight
  madist_topquintile — long the top quintile (robustness check: less
                       concentrated, lower turnover)

SOURCE — LABELED RECONSTRUCTION:
  - Aligrithm (practitioner, 2026), "10.20 Moving Average Distance: The
    Technical Indicator That Passed the Cross-Section".
    https://aligrithm.com/moving-average-distance-the-technical-indicator-that-passed-the-cross-section/
    Reports on Avramov, Kaplanski & Subrahmanyam: 21-day / 200-day MA
    ratio, 13,828 US firms, 1,353,679 monthly returns, July 1977 - Dec 2018.
    Value-weighted hedge portfolio: 9.05% ANNUAL ALPHA vs the five
    Fama-French factors + momentum + a crisis dummy (t = 3.02). The entire
    alpha sits on the LONG leg (short-leg alpha -0.05%/yr, t = -0.02).
    $1 in the top decile (Jul 1977) -> $959.69 vs $92.47 for the CRSP
    value-weighted market. Notably, the standard winner-minus-loser
    momentum spread's alpha collapses (17.58% -> 2.25%, t = 0.96) once the
    MA-distance factor is added to the regression.
  - Status: LABELED RECONSTRUCTION. Forum/practitioner source with limited
    rule detail: the article pins down the signal (21d/200d ratio) and the
    top-decile long leg, but not the rebalance frequency, weighting, or
    universe filters. We assume monthly rebalance, equal-weighting, and an
    S&P 500 PIT universe (all flagged below).
  - Our deviations:
    (a) Universe: S&P 500 PIT members (1995+) vs the paper's CRSP all-firm
        cross-section (1977-2018). Narrower, large-cap-only, shorter window.
    (b) Weighting: equal-weight vs the paper's value-weighted hedge leg.
    (c) Long-only: we keep the long leg only, per the article's finding
        that the short leg pays nothing (-0.05%/yr).
    (d) Monthly rebalance assumed (article: sorts on monthly returns;
        rebalance cadence not stated).
    (e) No factor regression: the 9.05% figure is ALPHA against six
        factors, not raw CAGR, and our window (1995+) cannot reproduce
        1977-2018. Validation is directional: does the long-only top
        decile beat the market on our window, and does the quintile mode
        behave as a diluted version of the decile (robustness)?
  - Coverage caveat: the price panel holds ~503 tickers (survivors +
    current members); delisted historical constituents without price
    history cannot be picked, which flatters all stock-picker modes
    (documented data-coverage gap; direction ambiguous, likely upward for
    a winners-tilted sort since missing bankruptcies = dodged losers).

ALGORITHM INTUITION:
  The 21d/200d ratio compresses "where is this stock vs its own long-run
  trend" into one number. High-ratio stocks are in persistent uptrends
  (the short average has pulled decisively above the long average);
  low-ratio stocks are in persistent drawdowns relative to their history.
  The bet is cross-sectional trend persistence: stocks extended above
  their 200-day average keep drifting up next month (underreaction /
  slow information diffusion), while the ratio's mean-reversion risk is
  diversified away across ~50 names. It is momentum with a built-in
  time-scale contrast (1 month vs ~10 months) rather than a raw trailing
  return.

WHEN IT WORKS:
  Sustained, broad-based trends — the ratio cleanly separates leaders
  from laggards when trends persist across months (e.g. 1995-1999,
  2003-2007, 2009-2019 stretches). Works best when leadership is
  persistent rather than rotating: the monthly rebalance harvests drift,
  not reversals.

WHEN IT DOESN'T:
  Sharp reversals and V-bottoms: the top decile is, by construction, the
  most extended-above-trend names — exactly what gets cut hardest when
  leadership flips (momentum-crash episodes: 2009 rebound, 2020 whipsaw).
  Also lags in narrow melt-ups led by names the ratio ranks mid-pack,
  and bleeds via turnover in choppy range-bound markets where the
  extension signal is noise.

PAPER-UNIQUE ITEMS:
  - The signal itself: 21-day MA / 200-day MA ratio — a retail-simple
    statistic that subsumes standard momentum in the paper's regressions
    (WML alpha 17.58% -> 2.25% once MA-distance is controlled for).
  - ALL of the alpha is on the long leg (short leg -0.05%/yr): justifies
    our long-only construction, unusual for a cross-sectional sort.
  - The $959.69 vs $92.47 terminal-wealth gap (Jul 1977 - Dec 2018, top
    decile vs CRSP value-weighted market) — the article's headline
    illustration of the long leg's power.

DRAWDOWN ANATOMY (madist_topdecile, measured 1995-10-31 -> 2026-10-09):
  - Episode 1: peak 2007-12-26, trough 2009-03-09, -55.00%, recovered
    2012-09-13. Cause: GFC + 2009 momentum crash — the top decile held
    pre-crisis winners (energy, materials, financials) into the crash and
    then missed the March-2009 rotation into prior losers. Mechanism: the
    ratio is a slow-moving extension gauge; the 200-day leg kept 2008
    leaders ranked top deep into the rebound. [observed]
  - Episode 2: peak 2020-02-19, trough 2020-03-23, -35.97%, recovered
    2020-08-04. Cause: COVID crash — indiscriminate selloff hit extended
    winners alongside everything else in four weeks. Mechanism:
    cross-sectional dispersion collapsed; the sort had no defensive
    information. [observed]
  - Episode 3: peak 2000-12-28, trough 2002-07-23, -35.95%, recovered
    2003-10-09. Cause: dot-com unwind — top-decile tech names extended
    far above their 200-day averages were the epicenter of the bust.
    Mechanism: extension cuts both ways; maximum ratio = maximum
    vulnerability when the trend breaks. [observed]
  Lesson: this is a momentum strategy wearing a moving-average costume —
  every deep drawdown is the known momentum failure mode (reversals after
  extended trends), and the 200-day denominator makes it SLOWER to adapt
  than 12-1 momentum.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    source's claimed alpha vs our long-only result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: run `python3 strategy_madistance.py` (per-mode
    validation output below)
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
from taa_common.signals import month_ends_from_panel as _month_ends
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_prices.parquet", "turtle_etf_ohlc.parquet"],
    "csv": [],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
CLOSE_CACHE = os.path.join(DATA, "sp500_prices.parquet")  # 1995+ daily closes

MA_FAST = 21  # 21-day moving average (numerator)
MA_SLOW = 200  # 200-day moving average (denominator)


# ============================================================
# MODE REGISTRY
# ============================================================
MADIST_MODE_REGISTRY = {
    "madist_topdecile": {
        "label": "Long top decile by 21d/200d MA ratio, equal-weight, monthly rebalance (paper's long leg)",
        "citation": "Aligrithm (2026), reporting Avramov, Kaplanski & "
        "Subrahmanyam: 9.05% annual alpha (t=3.02) for the "
        "value-weighted hedge leg, Jul 1977-Dec 2018; long leg "
        "carries all of it.",
        "tickers": {"cash": None},  # long-only; uninvested weight sits in 0
        "top_frac": 0.10,
    },
    "madist_topquintile": {
        "label": "ROBUSTNESS: long top quintile by 21d/200d MA ratio, equal-weight, monthly rebalance",
        "citation": "Robustness mode: dilutes concentration/turnover vs madist_topdecile; no separate paper claim.",
        "tickers": {"cash": None},
        "top_frac": 0.20,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MaDistanceAlgo": ["madist_topdecile", "madist_topquintile"]}


# ============================================================
# DATA LOADING
# ============================================================
_panel_cache = {}


def _load_panels():
    if "panels" in _panel_cache:
        return _panel_cache["panels"]
    px = pd.read_parquet(ensure_cache("sp500_prices.parquet")).sort_index()
    px.columns = [c.replace(".", "-") for c in px.columns]
    _panel_cache["panels"] = px
    return px


# ============================================================
# STRATEGY
# ============================================================
class MaDistanceAlgo(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "MaDistanceAlgo":
        key = mode.lower()
        if key not in MADIST_MODE_REGISTRY:
            raise ValueError(f"Unknown MA-distance mode: {mode}")
        cfg = MADIST_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        return MaDistanceAlgo(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(self, mode="madist_topdecile", tickers=None, top_frac=0.10, index="sp500", **kwargs):
        # Longest lookback is the 200-day moving average.
        super().__init__(min_history_days=MA_SLOW, **kwargs)
        self.mode = mode
        # Ticker ROLES live in config; logic never uses ticker literals.
        self.tickers = dict(tickers) if tickers else {}
        self.top_frac = float(top_frac)
        self.index = index
        self.investable = []
        self._diag = {}  # month -> dict (n eligible, n picked)

    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily):
        px = _load_panels()
        ma_fast = px.rolling(MA_FAST, min_periods=MA_FAST).mean()
        ma_slow = px.rolling(MA_SLOW, min_periods=MA_SLOW).mean()
        ratio = ma_fast / ma_slow  # computed from closes through t (no lookahead)

        months = _month_ends(px)
        tickers = list(px.columns)
        self.investable = tickers
        # NaN (not 0.0) on months with no picks: run_daily_direct ffill's
        # the last portfolio forward, so a 0.0 row would wrongly zero the
        # book at a month-end with no eligible candidates.
        B = pd.DataFrame(np.nan, index=months, columns=tickers)

        for m in months:
            r = ratio.loc[m].dropna()
            if r.empty:
                continue
            pit = set(members_on(self.index, m.date()))
            cand = [c for c in r.index if c in pit]
            if not cand:
                continue
            s = r.loc[cand].sort_values(ascending=False)
            n = max(1, int(round(self.top_frac * len(s))))
            picks = s.head(n).index
            # Full row: picks equal-weighted, 0.0 elsewhere (a partial row
            # would let ffill stack the prior portfolio underneath).
            row = pd.Series(0.0, index=tickers)
            row[picks] = 1.0 / len(picks)
            B.loc[m] = row.values
            self._diag[m] = {"n_eligible": int(len(s)), "n_picked": int(len(picks))}
        return B

    def compute_valid_start_date(self, prices_daily):
        px = _load_panels()
        months = _month_ends(px)
        # First trading day with a valid 200-day MA, then the first
        # month-end on/after it.
        first_valid = px.index[MA_SLOW - 1]
        start_m = months[months >= first_valid][0]
        months_d = month_end(prices_daily[prices_daily.notna().any(axis=1)], "last").index
        return max(start_m, months_d[0])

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
        # single-sleeve strategy: load constituent panel internally
        px = _load_panels()
        return self.run_daily_direct(px)

    def required_tickers(self):
        # Self-contained S&P 500 PIT panel strategy: ignores the runner's
        # price frame. Return a benign ticker so the runner's non-empty
        # panel gate passes (the frame itself is unused).
        return ["SPY"]


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("MOVING AVERAGE DISTANCE — 21d/200d MA ratio, long top decile")
    print("Source: Aligrithm (2026), reporting Avramov, Kaplanski &")
    print("Subrahmanyam: 9.05% annual ALPHA (t=3.02), value-weighted hedge")
    print("leg, Jul 1977-Dec 2018. LABELED RECONSTRUCTION: our panel starts")
    print("1995 and we run the long leg only, equal-weight.")
    print("=" * 72)
    _load_panels()
    for mode in MADIST_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        algo = MaDistanceAlgo.from_registry(mode)
        res = algo.run(None)
        # Convention A: signal at t applies from t+1. res.equity uses
        # same-day B (1-day lookahead in the smoke-test printout), so
        # recompute shift-based here.
        eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()
        stats = compute_stats(eq)
        diag = algo._diag
        avg_names = np.mean([d["n_picked"] for d in diag.values()]) if diag else float("nan")
        print(
            f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {stats['CAGR']:.2%}  Sharpe {stats['Sharpe']:.2f}  "
            f"MaxDD {stats['MaxDD']:.2%}  avg names {avg_names:.0f}",
            flush=True,
        )
    # Reference: SPY buy-and-hold over the same window (context only —
    # the paper's claim is alpha vs factors, not raw CAGR).
    from data.ensure_cache import ensure_cache as _ec

    tq = pd.read_parquet(_ec("turtle_etf_ohlc.parquet"))
    spy = tq["SPY"]["Close"].sort_index()
    # Same shift-based equity as above (window alignment only).
    eq0 = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()
    s_stats = compute_stats((spy / spy.loc[: eq0.index[0]].iloc[-1]).loc[eq0.index[0] : eq0.index[-1]].dropna())
    print(
        f"\nSPY same window: CAGR {s_stats['CAGR']:.2%}  Sharpe {s_stats['Sharpe']:.2f}  MaxDD {s_stats['MaxDD']:.2%}"
    )
    print(
        "\nTest = long-leg direction vs market on 1995+ window; quintile as a diluted-robustness check of the decile."
    )


if __name__ == "__main__":
    main()
