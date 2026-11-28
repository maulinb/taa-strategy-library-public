#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: BestFolio Research (2024), "Momentum-Correlation Triplet (BestFolio card)"
  - URL: https://bestfolio.app/strategies/momentum-correlation-triplet
  - Status: labeled reconstruction
  - What we implemented: Score 14 assets by avg(3/6/12m); absolute filter vs BIL; top-5 → hold lowest-corr trio.
  - Our deviations: 14-asset universe partly assumed (card names 11; +QQQ/GLD/DBC); 12m trailing correlation assumed.
  - Validation: Ours 13.15%/1.0406/-17.01% (2009-01-02→2026-10-08); Sep2026 ours 2.84% vs Scoreboard 1.50%; YTD2026 ours 15.12% vs Scoreboard 19.20% — moderate miss both

Created on Fri Oct  9 05:42:00 2026

@author: maulin

MOMENTUM-CORRELATION TRIPLET — BestFolio September 2026 scoreboard
-------------------------------------------------------------------
BestFolio Research (2024; results after that are out-of-sample). Scores
14 assets by momentum, filters by absolute momentum, then holds the
3-asset group that "moves least alike".

Rules (from the BestFolio card):
  1. Score 14 assets by avg(3m, 6m, 12m total returns).
  2. Filter by absolute momentum vs BIL (keep only assets beating cash).
  3. Take the top 5 scorers; test every possible group of 3 (10 groups
     when all 5 qualify).
  4. Hold the group with the lowest average pairwise correlation, in
     equal parts (1/3 each). Rebalanced monthly.

ASSUMPTIONS (card leaves these unspecified):
  - 14-asset universe: SPY, QQQ, SCZ, EEM, VGK, EWJ, VNQ, RWX, TLT, IEF,
    TIP, BWX, GLD, DBC. The card's stand-in list names 11 unique tickers
    (SCZ, BWX, RWX, VGK, VNQ, TIP, EEM, TLT, IEF, EWJ, SPY); QQQ, GLD and
    DBC are the natural complements to reach 14.
  - Absolute-momentum filter: an asset qualifies only if its momentum
    score exceeds BIL's momentum score at the same month-end.
  - Correlation: 12-month trailing correlation of monthly total returns;
    the group's score is the mean of its 3 pairwise correlations.
  - If fewer than 3 assets qualify -> 100% BIL for the next month.

CITATIONS:
  - BestFolio Research (2024); card:
    https://bestfolio.app/strategies/momentum-correlation-triplet
  - BestFolio TAA Scoreboard Sep 2026:
    https://bestfolio.app/blog/taa-scoreboard-2026-09
    (Triplet Standard: +1.5% Sep, +19.2% YTD, +25.3% 1Y)

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT month
    (no lookahead).

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies. Validated: Ours 13.15%/1.0406/-17.01% (2009-01-02→2026-10-08); Sep2026 ours 2.84% vs Scoreboard 1.50%; YTD2026 ours 15.12% vs Scoreboard 19.20% — moderate miss both

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: 14-asset universe partly assumed (card names 11; +QQQ/GLD/DBC); 12m trailing correlation assumed. Replication status: assumed.

DRAWDOWN ANATOMY:
  - Episode: Mar 2020: -15% to -25% despite diversification
    Cause: correlation breakdown (all assets fell together)
    Mechanism: Ranking cannot help when every candidate is negative — the cross-sectional edge disappears in correlated crashes. Relies entirely on the cash/bond filter, which triggers on absolute momentum with a lag.
    Recovery: Rotation resumes once dispersion returns; typically recovers with the market.
    Lesson: In correlated panics, this behaves like its cash filter, not like a diversified portfolio. Don't expect the ranking to protect you — check the absolute-momentum gate.
    [inferred from strategy type; observed Mar 2020 across rotation strategies]
  - Episode: 2022: -15% to -30% as bonds failed as diversifier
    Cause: regime change (rising rates broke stock/bond diversification)
    Mechanism: Bond sleeve — normally the defensive anchor — fell alongside equities. Rotation among losers. Strategies with commodity exposure fared better.
    Recovery: Dependent on regime normalization.
    Lesson: Turn OFF bond-heavy rotation when the rate regime is hostile to duration. The diversification assumption fails when the Fed is the shock.
    [observed 2022]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific:
      data/bestfolio_october_replication.csv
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

import itertools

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
# MOMENTUM-CORRELATION TRIPLET MODE REGISTRY
# ============================================================
# Per-algorithm ticker roles — the single place to update tickers for the
# Momentum-Correlation Triplet. Each registry entry references this via
# "tickers". Algo logic reads tickers from self.config["tickers"], never
# from literals.
_TICKERS = {
    "cash": "BIL",  # cash fallback when fewer than group_n assets qualify
}

MCTRIPLET_MODE_REGISTRY = {
    "triplet_standard": {
        "label": "Momentum-Correlation Triplet (Standard)",
        "tickers": _TICKERS,
        "funds": ["SPY", "QQQ", "SCZ", "EEM", "VGK", "EWJ", "VNQ", "RWX", "TLT", "IEF", "TIP", "BWX", "GLD", "DBC"],
        "score_months": [3, 6, 12],
        "top_k": 5,
        "group_n": 3,
        "corr_months": 12,
        "citation": (
            "BestFolio Research (2024); avg(3/6/12m) score, absolute filter vs BIL, top 5 -> lowest-correlation triplet"
        ),
    },
    "triplet_top5_equal": {
        "label": "Momentum-Correlation Triplet (top-5 equal, no correlation step)",
        "tickers": _TICKERS,
        "funds": ["SPY", "QQQ", "SCZ", "EEM", "VGK", "EWJ", "VNQ", "RWX", "TLT", "IEF", "TIP", "BWX", "GLD", "DBC"],
        "score_months": [3, 6, 12],
        "top_k": 5,
        "group_n": 5,
        "corr_months": 12,
        "citation": (
            "Comparison variant: holds the top 5 equal-weight, skipping the lowest-correlation triplet selection"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MomentumCorrelationTriplet": ["triplet_standard", "triplet_top5_equal"]}


# ============================================================
# MOMENTUM-CORRELATION TRIPLET
# ============================================================
class MomentumCorrelationTriplet(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "MomentumCorrelationTriplet":
        key = mode.lower()

        if key not in MCTRIPLET_MODE_REGISTRY:
            raise ValueError(f"Unknown Triplet registry mode: {mode}")

        cfg = MCTRIPLET_MODE_REGISTRY[key].copy()

        return MomentumCorrelationTriplet(
            funds=kwargs.pop("funds", cfg["funds"]),
            score_months=kwargs.pop("score_months", cfg["score_months"]),
            top_k=kwargs.pop("top_k", cfg["top_k"]),
            group_n=kwargs.pop("group_n", cfg["group_n"]),
            corr_months=kwargs.pop("corr_months", cfg["corr_months"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        funds,
        score_months=None,
        top_k=5,
        group_n=3,
        corr_months=12,
        mode="triplet_standard",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=14, **kwargs)

        self.config = config if config is not None else {}
        self.funds = list(funds)
        self.cash = self.config["tickers"]["cash"]
        self.score_months = list(score_months or [3, 6, 12])
        self.top_k = int(top_k)
        self.group_n = int(group_n)
        self.corr_months = int(corr_months)
        self.mode = mode

        self.investable = sorted(set(self.funds) | {self.cash})
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.investable if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)

        need = max(max(self.score_months), self.corr_months) + 1
        valid_dates = []
        for asset in self.funds:
            s = prices_m[asset].dropna()
            if len(s) < need:
                raise ValueError(f"{asset} has only {len(s)} monthly observations; at least {need} required.")
            valid_dates.append(s.index[need - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        cols = self.funds + [self.cash]
        prices_m = prices_daily[cols].groupby(prices_daily.index.to_period("M")).tail(1)

        # Momentum score: mean of 3/6/12-month total returns
        score = pd.DataFrame(
            {a: sum(prices_m[a].pct_change(m) for m in self.score_months) / len(self.score_months) for a in cols}
        )

        # Trailing correlation of monthly returns (for the triplet step)
        rets_m = prices_m[self.funds].pct_change()

        B = pd.DataFrame(np.nan, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            srow = score.loc[date].dropna()
            if self.cash not in srow.index or len(srow) < self.group_n + 1:
                continue  # pre-start

            cash_score = srow[self.cash]
            # Absolute-momentum filter vs BIL
            qual = [a for a in self.funds if a in srow.index and srow[a] > cash_score]
            # Top-k by score
            qual = sorted(qual, key=lambda a: srow[a], reverse=True)[: self.top_k]

            if len(qual) < self.group_n:
                B.loc[date, self.cash] = 1.0
                continue

            if self.group_n >= len(qual):
                chosen = qual
            else:
                # Lowest average pairwise correlation triplet
                corr = rets_m.loc[:date].tail(self.corr_months).corr()
                best, best_val = None, np.inf
                for grp in itertools.combinations(qual, self.group_n):
                    vals = [corr.loc[a, b] for a, b in itertools.combinations(grp, 2)]
                    vals = [v for v in vals if pd.notna(v)]
                    if not vals:
                        continue
                    avg_c = float(np.mean(vals))
                    if avg_c < best_val:
                        best, best_val = list(grp), avg_c
                chosen = best if best is not None else qual[: self.group_n]

            w = 1.0 / len(chosen)
            for a in chosen:
                B.loc[date, a] = w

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

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        # A decided month holds 0 in every unlisted column; otherwise the

        # ffill below carries last month's weights into it (sum > 1).

        _decided = monthly_weights.notna().any(axis=1)

        monthly_weights = monthly_weights.copy()

        monthly_weights.loc[_decided] = monthly_weights.loc[_decided].fillna(0.0)

        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily Triplet weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["triplet_standard", "triplet_top5_equal"]:
        cfg = MCTRIPLET_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["funds"]) | {cfg["tickers"]["cash"]})

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2004-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = MomentumCorrelationTriplet.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | MaxDD: {stats['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
