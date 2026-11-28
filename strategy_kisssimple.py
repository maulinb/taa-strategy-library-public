#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
KISS SIMPLE MOMENTUM — plain 12-month cross-asset momentum, top-3 equal-weight.

SOURCE:
  - Paper/site: "KISS" (Keep It Simple, Stupid) momentum — the generic
    practitioner shorthand for plain 12-1/12-0 cross-sectional momentum
    across asset classes. Distinct from the BestFolio "KISS Momentum"
    dual-system card (strategy_kissmomentum.py), which blends a
    multi-lookback inverse-vol system with a YTD picker. This file is the
    *simple* variant the October 2026 research queue specified: 12-month
    momentum, hold top 3, monthly rebalance.
  - Status: labeled reconstruction / original-research synthesis — there is
    no single canonical "KISS simple" paper; the rule is the textbook
    cross-sectional momentum sort (Jegadeesh & Titman 1993, JF) applied to
    a 6-asset-class universe.
  - What we implemented: at each month-end, score 6 assets
    (US equity / intl equity / EM equity / bonds / REITs / commodities) by
    trailing 12-month total return; hold the top 3 equal-weighted for the
    next month. Cash (BIL) is available in config but the base mode stays
    fully invested (no absolute-momentum filter) to isolate the pure
    cross-sectional effect; a filtered mode adds the cash fallback.
  - Our deviations: universe choice [SPY, EFA, EEM, AGG, VNQ, DBC] is ours
    (documented assumption A1); 12-0 lookback (no 1-month skip) is the
    practitioner default — a 12-1 skip mode is included for comparison.
  - Validation: see report — no single published number to match; the
    honest test is (a) top3 vs equal-weight-all baseline and (b) filtered
    vs unfiltered.

ALGORITHM INTUITION:
  Cross-sectional momentum: assets that outperformed over the past year
  tend to keep outperforming for a few more months (behavioral
  underreaction + herding). Applied across *asset classes* instead of
  stocks, it rotates the portfolio into whatever regime is working —
  equities in expansions, bonds/commodities in stress — without any macro
  model. The bet: 12-month winners persist for 1-3 months more.

WHEN IT WORKS:
  Trending, dispersed regimes — 2003-07 (EM/commodities), 2009-19 (US
  equity dominance), 2022 (commodities while stocks/bonds fell). Works when
  leadership is persistent and asset classes diverge.

WHEN IT DOESN'T:
  Momentum crashes: sharp reversals (Mar 2009, Apr 2020) flip last year's
  winners into losers just as the sort loads up on them. Correlated bears
  (2022 for the unfiltered mode: all 6 down together, the sort just picks
  the least-bad). Directionless chop whipsaws the monthly rebalance.

PAPER-UNIQUE ITEMS:
  - A1: 6-asset universe [SPY, EFA, EEM, AGG, VNQ, DBC] — our choice; the
    "major asset classes" spec. Cash role = BIL.
  - A2: 12-month lookback measured month-end to month-end, no skip in base
    mode (12-1 skip in the comparison mode).
  - A3: Top 3 equal-weighted, monthly rebalance, fully invested in base
    mode. Filtered mode: assets must ALSO have positive 12m return, else
    that sleeve sits in BIL (absolute-momentum gate).
  - A4: DBC inception Feb 2006 and BIL May 2007 bound the start; 12m
    lookback means first signals mid-2007 (unfiltered) / mid-2008
    (filtered needs BIL).

DRAWDOWN ANATOMY:
  needs review — populate from a validation run. Expected episodes:
  momentum-crash months (2009-03, 2020-03/04) where the top-3 loads the
  prior year's winners into a reversal; 2022 correlated drawdown for the
  unfiltered mode.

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
from data.ensure_cache import ensure_cache
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["AGG", "BIL", "DBC", "EEM", "EFA", "SPY", "VNQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}


HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")


# ============================================================
# MODE REGISTRY
# ============================================================
KISSSIMPLE_MODE_REGISTRY = {
    "kisssimple_top3": {
        "label": "KISS simple: 12m momentum, top-3 equal-weight, monthly",
        "citation": "Jegadeesh-Titman cross-sectional momentum applied to 6 asset classes; top-3 EW.",
        "tickers": {
            "us_equity": "SPY",
            "intl_equity": "EFA",
            "em_equity": "EEM",
            "bonds": "AGG",
            "reits": "VNQ",
            "commodities": "DBC",
            "cash": "BIL",
        },
        "lookback_months": 12,
        "skip_months": 0,
        "top_n": 3,
        "abs_filter": False,
    },
    "kisssimple_top3_skip1": {
        "label": "KISS simple, 12-1 momentum (skip most recent month)",
        "citation": "Same with Jegadeesh-Titman 1-month reversal skip.",
        "tickers": {
            "us_equity": "SPY",
            "intl_equity": "EFA",
            "em_equity": "EEM",
            "bonds": "AGG",
            "reits": "VNQ",
            "commodities": "DBC",
            "cash": "BIL",
        },
        "lookback_months": 12,
        "skip_months": 1,
        "top_n": 3,
        "abs_filter": False,
    },
    "kisssimple_filtered": {
        "label": "KISS simple + absolute-momentum gate (losers -> BIL)",
        "citation": "Top-3 by 12m; any pick with negative 12m return sits in cash.",
        "tickers": {
            "us_equity": "SPY",
            "intl_equity": "EFA",
            "em_equity": "EEM",
            "bonds": "AGG",
            "reits": "VNQ",
            "commodities": "DBC",
            "cash": "BIL",
        },
        "lookback_months": 12,
        "skip_months": 0,
        "top_n": 3,
        "abs_filter": True,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"KissSimple": ["kisssimple_top3", "kisssimple_top3_skip1", "kisssimple_filtered"]}


# ============================================================
# ALGO
# ============================================================
class KissSimple(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "KissSimple":
        key = mode.lower()
        if key not in KISSSIMPLE_MODE_REGISTRY:
            raise ValueError(f"Unknown KISS-simple registry mode: {mode}")
        cfg = KISSSIMPLE_MODE_REGISTRY[key].copy()
        return KissSimple(
            tickers=kwargs.pop("tickers", cfg["tickers"]),
            lookback_months=kwargs.pop("lookback_months", cfg["lookback_months"]),
            skip_months=kwargs.pop("skip_months", cfg["skip_months"]),
            top_n=kwargs.pop("top_n", cfg["top_n"]),
            abs_filter=kwargs.pop("abs_filter", cfg["abs_filter"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        tickers,
        lookback_months=12,
        skip_months=0,
        top_n=3,
        abs_filter=False,
        mode="kisssimple_top3",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=lookback_months + 2, **kwargs)
        self.config = config if config is not None else {}
        self.tickers = dict(tickers)
        self.assets = [v for k, v in self.tickers.items() if k != "cash"]
        self.cash = self.tickers["cash"]
        self.investable = sorted(set(self.assets) | {self.cash})
        self.lookback_months = int(lookback_months)
        self.skip_months = int(skip_months)
        self.top_n = int(top_n)
        self.abs_filter = bool(abs_filter)
        self.mode = mode

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        valid_dates = []
        for asset in self.investable:
            s = prices_daily[asset].dropna()
            if len(s) < 252:
                raise ValueError(f"{asset} has only {len(s)} observations; ~252 required.")
            valid_dates.append(s.index[0])
        # 12m lookback needs lookback+1 month-ends of history
        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.investable]
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        lb = self.lookback_months
        sk = self.skip_months

        for i, date in enumerate(prices_m.index):
            if i < lb + sk:
                continue  # warmup: insufficient lookback
            row = pd.Series(0.0, index=self.investable)
            p_now = prices_m.iloc[i - sk]
            p_then = prices_m.iloc[i - sk - lb]
            mom = p_now[self.assets] / p_then[self.assets] - 1.0
            mom = mom.dropna()
            if len(mom) == 0:
                continue
            picks = mom.sort_values(ascending=False).head(self.top_n)
            if self.abs_filter:
                picks = picks[picks > 0]
            if len(picks) == 0:
                row[self.cash] = 1.0
            else:
                w = 1.0 / len(picks)
                row[picks.index] = w
                if self.abs_filter and len(picks) < self.top_n:
                    # unfilled sleeves sit in cash
                    row[self.cash] = 1.0 - w * len(picks)
            B.loc[date] = row

        # integrity: rows sum to 0 (warmup) or 1
        sums = B.sum(axis=1)
        bad = (sums > 1e-12) & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Weights do not sum to 1.0; first bad: {B.index[bad][0]}")
        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)
        start_date = self.compute_valid_start_date(prices_daily)
        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()
        B_d = (
            monthly_weights.reindex(combined_index)
            .ffill()
            .reindex(px.index)
            .fillna(0.0)
            .reindex(columns=self.investable)
        )

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad.any():
                raise RuntimeError("Daily weights do not sum to 1.0.")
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

    px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col="Date", parse_dates=True)
    for mode in KISSSIMPLE_MODE_REGISTRY:
        cfg = KISSSIMPLE_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["tickers"].values()))
        print(f"\n>>> Running: {mode}")
        algo = KissSimple.from_registry(mode)
        res = algo.run(px[tickers])
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        rets = rets.loc[res.B.sum(axis=1).shift(1).fillna(0) > 1e-12]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )


if __name__ == "__main__":
    main()
