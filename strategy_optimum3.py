#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Oct 9 2026

@author: maulin

OPTIMUM3 — Todd Tresidder (FinancialMentor.com), via AllocateSmartly
---------------------------------------------------------------------
*** LABELED RECONSTRUCTION — DO NOT ATTRIBUTE TO TREASIDDER/FINANCIAL
MENTOR. AllocateSmartly explicitly withholds the exact rules ("we are
unable to disclose the specific rules... We've skipped over some
strategy details"). What follows implements the PUBLICLY DESCRIBED
concept with explicit assumptions (A1-A5 below). ***

Public concept (AllocateSmartly):
  On the last trading day of each month, consider a 15-ETF global
  universe and select roughly the top half by dual momentum (assets
  must show BOTH positive absolute momentum and strong relative
  momentum). From that screened list, hold the 3 assets with the
  lowest average correlation to the other assets in the list (akin
  to Varadi's Minimum Correlation algorithm), equal-weighted.
  Rebalance monthly. Uses daily data.

CITATIONS:
  - AllocateSmartly, "Financial Mentor's Optimum3 Strategy":
    https://allocatesmartly.com/financial-mentors-optimum3-strategy/
    (universe list, dual-momentum screen, min-correlation trio;
    exact parameters explicitly undisclosed)
  - Varadi, Kapler & Bee (2012), "The Minimum Correlation Algorithm"
    (selection concept reference only)

ASSUMPTIONS (all flagged; this is a reconstruction, not the strategy):
  - A1: momentum = 126-trading-day (≈6m) total return, honoring the
    page's "relies on daily data". The page's toy example uses 6-month
    returns; the true lookback is undisclosed.
  - A2: "roughly the top half" = top 7 of 15 by 126d return, restricted
    to positive-momentum assets (dual momentum = absolute + relative).
  - A3: correlation = 60-trading-day daily-return Pearson correlation;
    each screened asset's score = mean correlation vs all other screened
    assets (self excluded); select the 3 lowest; equal weight 1/3.
  - A4: if fewer than 3 assets pass the dual-momentum screen, hold 100%
    BIL (cash fallback; undisclosed by the source).
  - A5: month-end signals apply to the following month (no lookahead),
    per library convention.

NOTES:
  - No published numbers to validate against (AS member-only track
    record). Results below are the reconstruction's own, for comparison
    of the concept only.
  - Universe: SPY, QQQ, VNQ, REM, IEF, TLT, TIP, VGK, EWJ, SCZ, EEM,
    RWX, BWX, DBC, GLD (per the AS page's end notes).

SOURCE:
  - Paper/site: AllocateSmartly, "Financial Mentor's Optimum3 Strategy" (Todd Tresidder) — exact rules explicitly undisclosed by AS
  - URL: https://allocatesmartly.com/financial-mentors-optimum3-strategy/
  - Status: LABELED RECONSTRUCTION — do NOT attribute to Tresidder/FinancialMentor
  - What we implemented: Public concept with explicit assumptions: 15-ETF universe; 126d dual-momentum screen (positive absolute + top-7 relative); hold the 3 with lowest 60d average correlation vs the screened set, equal-weighted; < 3 passing -> 100% BIL. Monthly, next-month application.
  - Our deviations: Everything parametric is assumed (A1-A5: 126d lookback, top-7 screen, 60d correlation window, BIL fallback) — the source discloses none of it.
  - Validation: Reconstruction 12.52%/1.03/-18.47% (2008→2026) vs Maulin-supplied actuals 15.2%/1.24 (30Y): gap -2.7pp/-0.21 (window + parameters); qualitative claims confirmed same-window. No public figures to match.
  - NOTE 2026-10-13: removed internal .shift(1) in run_daily_direct (was double-lagging every monthly rebalance by a day under the runner's B.shift(1); B is now decision-aligned per Convention A). main() now uses B.shift(1).

ALGORITHM INTUITION:
  Bets on combining momentum with diversification: dual momentum (absolute + relative) selects assets that are both working and leading, then the minimum-correlation trio picks the three that zig while the others zag — harvesting the momentum premium without concentrating in a single correlated bet. Equal-weighting the trio keeps it simple.

WHEN IT WORKS:
  Dispersed momentum regimes — when several uncorrelated assets all show strong dual momentum (e.g., 2009-2019: US equity, REITs, long bonds taking turns), the min-correlation screen builds a genuinely diversified winner basket.

WHEN IT DOESN'T:
  Correlated momentum (everything that wins is the same trade — e.g., 2020-2021 tech/growth): the screen can't find uncorrelated winners and the trio concentrates anyway. Also struggles when few assets pass the dual-momentum screen — frequent 100% BIL months in choppy markets create cash drag.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: ALL parameters assumed (A1-A5) — the source discloses only the concept. Replication status: labeled reconstruction, do-not-attribute. Key parameters from source: none disclosed (15-ETF universe list is public).

DRAWDOWN ANATOMY:
  - Episode: 2022: correlated drawdown across the screened set
    Cause: regime change (all diversifiers failed together)
    Mechanism: The min-correlation screen assumes the screened winners are diversifiable; in 2022 bonds, REITs, and equities fell together, so the "low correlation" trio was low-correlation only on the 60d trailing window — realized correlations spiked to 1.
    Recovery: As dispersion returned.
    Lesson: Trailing correlation screens fail exactly when diversification is needed most. The BIL fallback is the only true defense — respect it.
    [inferred from construction; needs review]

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

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "BWX",
        "DBC",
        "EEM",
        "EWJ",
        "GLD",
        "IEF",
        "QQQ",
        "REM",
        "RWX",
        "SCZ",
        "SPY",
        "TIP",
        "TLT",
        "VGK",
        "VNQ",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# OPTIMUM3 MODE REGISTRY
# ============================================================
OPTIMUM3_MODE_REGISTRY = {
    "optimum3_reconstruction": {
        "label": "Optimum3 (labeled reconstruction — see A1-A5)",
        # Per-algorithm ticker roles — the single place to update tickers.
        # "universe" stays a role-less list (never merged into tickers).
        "tickers": {"fallback": "BIL"},
        "universe": [
            "SPY",
            "QQQ",
            "VNQ",
            "REM",
            "IEF",
            "TLT",
            "TIP",
            "VGK",
            "EWJ",
            "SCZ",
            "EEM",
            "RWX",
            "BWX",
            "DBC",
            "GLD",
        ],
        "mom_days": 126,
        "top_n": 7,
        "select_n": 3,
        "corr_days": 60,
        "citation": (
            "RECONSTRUCTION per AllocateSmartly's public concept description; "
            "exact rules undisclosed at author's request. Assumptions A1-A5 "
            "in module docstring. NOT attributable to Tresidder/FinancialMentor."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"Optimum3": ["optimum3_reconstruction"]}


# ============================================================
# OPTIMUM3
# ============================================================
class Optimum3(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Optimum3":
        key = mode.lower()
        if key not in OPTIMUM3_MODE_REGISTRY:
            raise ValueError(f"Unknown Optimum3 registry mode: {mode}")
        cfg = OPTIMUM3_MODE_REGISTRY[key].copy()
        return Optimum3(
            universe=kwargs.pop("universe", cfg["universe"]),
            mom_days=kwargs.pop("mom_days", cfg["mom_days"]),
            top_n=kwargs.pop("top_n", cfg["top_n"]),
            select_n=kwargs.pop("select_n", cfg["select_n"]),
            corr_days=kwargs.pop("corr_days", cfg["corr_days"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        universe,
        mom_days=126,
        top_n=7,
        select_n=3,
        corr_days=60,
        mode="optimum3_reconstruction",
        config=None,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.fallback = tickers["fallback"]
        self.universe = list(universe)
        self.mom_days = int(mom_days)
        self.top_n = int(top_n)
        self.select_n = int(select_n)
        self.corr_days = int(corr_days)
        self.mode = mode

        self.investable = sorted(set(self.universe) | {self.fallback})
        self.all_assets = list(self.investable)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.all_assets]
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)

        # Daily-data momentum: 126-trading-day total return at month-end.
        mom = px[self.universe] / px[self.universe].shift(self.mom_days) - 1.0
        mom_m = mom[mom.notna().any(axis=1)].groupby(mom[mom.notna().any(axis=1)].index.to_period("M")).tail(1)
        # Align to prices_m.index (mom_m starts later due to 126d warmup);
        # the .dropna() on mrow below handles warmup months.
        mom_m = mom_m.reindex(prices_m.index)

        # Daily log returns for the correlation screen.
        logret = np.log(px[self.universe] / px[self.universe].shift(1))

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            row = pd.Series(0.0, index=self.investable)

            mrow = mom_m.loc[date].dropna()
            # Dual momentum: positive absolute momentum + top-half relative.
            positive = mrow[mrow > 0]
            if len(positive) < self.select_n:
                row[self.fallback] = 1.0  # A4
                B.loc[date] = row
                continue
            screened = positive.nlargest(min(self.top_n, len(positive))).index.tolist()

            # Min-correlation trio: lowest mean correlation vs the other
            # screened assets, over corr_days of daily returns through date.
            window = logret.loc[:date].tail(self.corr_days)
            if len(window) < self.corr_days or len(screened) < self.select_n:
                row[self.fallback] = 1.0  # A4
                B.loc[date] = row
                continue
            corr = window[screened].corr()
            avg_corr = corr.apply(lambda s: s.drop(s.name).mean())
            trio = avg_corr.nsmallest(self.select_n).index.tolist()
            for a in trio:
                row[a] = 1.0 / len(trio)
            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly Optimum3 weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(
        self,
        prices_daily: pd.DataFrame,
        initial_wealth: float = 1.0,
    ) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)

        # Valid start: need mom_days + corr_days of daily history.
        first_valid = monthly_weights.index[(monthly_weights.sum(axis=1) > 1e-12).argmax()]
        px = prices_daily[self.investable].loc[first_valid:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()
        # Convention A: B_d is decision-aligned (B_d[M] = signal decided at
        # month-end M's close). The runner applies B.shift(1), so the
        # signal earns returns from the next trading day. (An extra
        # .shift(1) here would double-lag every rebalance by a day.)
        B_d = (
            monthly_weights.reindex(combined_index)
            .ffill()
            .reindex(px.index)
            .fillna(0.0)
            .reindex(columns=self.investable)
        )

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    mode = "optimum3_reconstruction"
    cfg = OPTIMUM3_MODE_REGISTRY[mode]
    tickers = sorted(set(cfg["universe"]) | {cfg["tickers"]["fallback"]})

    print(f"\n>>> Running: {mode}")
    prices = yf.download(tickers, start="2005-01-01", auto_adjust=True)["Close"]
    if isinstance(prices.columns, pd.MultiIndex):
        prices.columns = prices.columns.get_level_values(-1)
    prices = prices.ffill()

    algo = Optimum3.from_registry(mode)
    res = algo.run(prices)

    # Runner convention: B is decision-aligned; shift(1)
    # for next-day execution (same-day = 1-day lookahead).
    rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
    equity = (1 + rets).cumprod()
    # Trim warmup: start at first invested date.
    first = (res.B.sum(axis=1) > 1e-12).idxmax()
    equity = equity.loc[first:]
    stats = compute_stats(equity)
    print(f"  window {equity.index[0].date()} -> {equity.index[-1].date()}")
    print(
        f"  CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
        f"MaxDD: {stats['MaxDD']:.2%} | Vol: {stats['Vol']:.2%} | "
        f"$1 -> ${equity.iloc[-1]:.2f}"
    )
    # Turnover diagnostic: AS notes high turnover for this concept family.
    n_months = len(res.B.groupby(res.B.index.to_period("M")).tail(1))
    print(f"  months: {n_months}")


if __name__ == "__main__":
    main()
