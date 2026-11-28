#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Brian Livingston (2018), "Muscular Portfolios (BenBella Books)"
  - URL: https://www.portfoliodb.com/portfolios/papa-bear-portfolio
  - Status: labeled reconstruction
  - What we implemented: Top 3 of 14-asset menu by mean(3m,6m,12m) total returns, equal weight, no cash filter; monthly.
  - Our deviations: Universe = PortfolioDB card 14 tickers (card text says 13; Livingston own list differs slightly) — A1. Execution refinements (20% rebalance band, spread check) not modeled.
  - Validation: Ours 7.36% CAGR / 0.53 Sharpe / -23.5% MaxDD (2014-06-30 to 2026-10-08) vs PortfolioDB 12.72% / 0.64 / -20.8% (47y). 1Y: ours +15.0% (to Sep-2026) vs pub +27.4% (endpoint-sensitive; ours +22.5% to +30.7% at Dec-25/Mar-26/Jun-26 endpoints).
  - NOTE 2026-10-13: removed internal .shift(1) in run_daily_direct (was double-lagging every monthly rebalance by a day under the runner's B.shift(1); B is now decision-aligned per Convention A). main() now uses B.shift(1).

Created on Fri Oct  9 2026

@author: maulin

PAPA BEAR PORTFOLIO — PortfolioDB batch
------------------------------------------
Brian Livingston's "Muscular Portfolios" (BenBella Books, 2018) strategy:
a clone of Mebane Faber's 2013 whitepaper, extending the Ivy Portfolio
concept. Each month, rank the asset-class menu by the average of 3, 6
and 12-month total returns and hold the top 3 in equal weight. There is
no cash filter — the top 3 are held even if their momentum is negative.

Rules (muscularportfolios.com/papa-bear, verified Oct 9 2026 — FULLY
SPECIFIED):
  At each month-end, score every fund by the mean of its trailing 3, 6
  and 12-month nominal total returns (Livingston: average gain over the
  past 63, 126 and 252 trading days).
  Hold the top 3 equal-weighted (1/3 each) for the next month, whether
  their momentum is positive or negative.
  (Livingston's execution refinements — skip rebalance unless a position
  is >20% off target; 1% bid-ask spread check — are not modeled; the
  backtest rebalances cleanly each month.)

CITATIONS:
  - Brian Livingston, "Muscular Portfolios" (BenBella Books, 2018);
    strategy rules: https://muscularportfolios.com/papa-bear/
  - Mebane Faber (2013 whitepaper) / "The Ivy Portfolio" — the cloned
    framework.
  - PortfolioDB strategy card:
    https://www.portfoliodb.com/portfolios/papa-bear-portfolio
    (card: 12.72% CAGR, Sharpe 0.64, max DD -20.80% over 47 years;
    trailing 1Y +27.4%; GFC CAGR +14.3%; dot-com CAGR +0.6%)

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT
    month (no lookahead).

ASSUMPTIONS (flagged):
  - A1: universe = the 14 tickers on the PortfolioDB card (EEM, IWF, VNQ,
    IWN, IWO, TLT, GLD, DBC, IWD, EFA, IEF, LQD, BNDX, BWX). The card's
    philosophy text says "13 asset classes" but its allocation table
    lists 14; Livingston's own current list differs slightly
    (VTV/VUG/VIOV/VIOG/VEA/VWO/VNQ/PDBC/IAU/EDV/VGIT/VCLT/BNDX).
    Implemented with the card's 14 since validation is against the
    card's numbers.

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies. Validated: Ours 7.36% CAGR / 0.53 Sharpe / -23.5% MaxDD (2014-06-30 to 2026-10-08) vs PortfolioDB 12.72% / 0.64 / -20.8% (47y). 1Y: ours +15.0% (to Sep-2026) vs pub +27.4% (endpoint-sensitive; ours +22.5% to +30

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Universe = PortfolioDB card 14 tickers (card text says 13; Livingston own list differs slightly) — A1. Execution refinements (20% rebalance band, spread check) not modeled. Replication status: assumed.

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
      data/portfoliodb_replication.csv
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
        "BNDX",
        "BWX",
        "DBC",
        "EEM",
        "EFA",
        "GLD",
        "IEF",
        "IWD",
        "IWF",
        "IWN",
        "IWO",
        "LQD",
        "TLT",
        "VNQ",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# PAPA BEAR MODE REGISTRY
# ============================================================
PAPABEAR_MODE_REGISTRY = {
    "papabear_standard": {
        "label": "Papa Bear Portfolio (Livingston, top 3)",
        "funds": [
            "EEM",
            "IWF",
            "VNQ",
            "IWN",
            "IWO",
            "TLT",
            "GLD",
            "DBC",
            "IWD",
            "EFA",
            "IEF",
            "LQD",
            "BNDX",
            "BWX",
        ],
        "top_n": 3,
        "score_months": [3, 6, 12],
        "citation": (
            "Livingston, Muscular Portfolios (2018); top 3 of 14 by "
            "mean 3/6/12-month total return, equal weight, no cash filter"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"PapaBearPortfolio": ["papabear_standard"]}


# ============================================================
# PAPA BEAR PORTFOLIO
# ============================================================
class PapaBearPortfolio(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "PapaBearPortfolio":
        key = mode.lower()

        if key not in PAPABEAR_MODE_REGISTRY:
            raise ValueError(f"Unknown PapaBear registry mode: {mode}")

        cfg = PAPABEAR_MODE_REGISTRY[key].copy()

        return PapaBearPortfolio(
            funds=kwargs.pop("funds", cfg["funds"]),
            top_n=kwargs.pop("top_n", cfg["top_n"]),
            score_months=kwargs.pop("score_months", cfg["score_months"]),
            mode=key,
            **kwargs,
        )

    def __init__(
        self,
        funds,
        top_n=3,
        score_months=None,
        mode="papabear_standard",
        **kwargs,
    ):
        super().__init__(min_history_months=13, **kwargs)

        self.funds = list(funds)
        self.top_n = int(top_n)
        self.score_months = list(score_months or [3, 6, 12])
        self.mode = mode

        self.investable = sorted(set(self.funds))
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.funds if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)

        need = max(self.score_months) + 1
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
        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)

        # Mean of 3/6/12-month total returns (index-preserving)
        score = pd.DataFrame(
            {a: sum(prices_m[a].pct_change(m) for m in self.score_months) / len(self.score_months) for a in self.funds}
        )

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        slice_w = 1.0 / self.top_n

        for date in prices_m.index:
            srow = score.loc[date].dropna()
            top = srow.sort_values(ascending=False).index[: self.top_n].tolist()

            row = pd.Series(0.0, index=self.investable)
            if not top:
                row[:] = 1.0 / len(self.investable)
            else:
                for asset in top:
                    row[asset] += slice_w

            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly PapaBear weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:

        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        # Convention A: B_d is decision-aligned (B_d[M] = signal decided at
        # month-end M's close). The runner applies B.shift(1), so the
        # signal earns returns from the next trading day. (An extra
        # .shift(1) here would double-lag every rebalance by a day.)
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily PapaBear weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["papabear_standard"]:
        cfg = PAPABEAR_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["funds"]))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2005-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = PapaBearPortfolio.from_registry(mode)
        res = algo.run(prices)

        # Runner convention: B is decision-aligned; shift(1)
        # for next-day execution (same-day = 1-day lookahead).
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | 1Y: {(equity.iloc[-1] / equity.iloc[-252] - 1):.2%}"
        )


if __name__ == "__main__":
    main()
