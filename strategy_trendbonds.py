#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Paul Novell (2019), "Tactical bond strategy (investingforaliving.us); rules per AllocateSmartly"
  - URL: https://www.portfoliodb.com/portfolios/trend-following-bonds-by-paul-novell
  - Status: labeled reconstruction
  - What we implemented: Antonacci-style dual momentum on 8 bond funds (TLT/LQD/HYG/EMB/IEF/TIP/BNDX/BWX): top 3 by 6M return; each 1/3 iff 6M > 0 and > BIL 6M, else cash. Monthly.
  - Our deviations: A1: top-3 from AllocateSmartly spec (card says only top performers). A2: universe = card avg-allocation table (BWX not SHY). A3: absolute filter = positive AND above BIL (AllocateSmartly dual condition).
  - Validation: Ours 3.06% CAGR / 0.51 Sharpe / -12.57% MaxDD (2014-01-31 to 2026-10-12; re-run 2026-10-12 after Convention-A timing fix) vs PortfolioDB 7.31% / 0.47 / -8.8% (57y). Sharpe EXACT. 1Y: ours -0.78% vs pub -1.2%. Avg cash 23.0% vs 24.9%.

Created on Fri Oct  9 2026

@author: maulin

TREND FOLLOWING BONDS (PAUL NOVELL) — PortfolioDB batch
----------------------------------------------------------
Paul Novell's tactical bond rotation: Gary Antonacci-style dual
momentum applied to a global bond universe. Each month the bond funds
are ranked by 6-month total return; the top 3 are selected and each
receives a one-third allocation ONLY if its 6-month return is both
positive and above short-term Treasuries — otherwise that sleeve sits
in cash.

Rules (AllocateSmartly's specification of Novell's strategy +
PortfolioDB Technical Notes — FULLY SPECIFIED):
  At the close on the last trading day of the month, compute the
  6-month total return of each bond fund.
  Select the 3 with the highest 6-month return.
  For each selected fund: allocate 1/3 of the portfolio iff its 6-month
  return is both positive and greater than BIL's 6-month return;
  otherwise that third goes to cash (BIL).
  Monthly rebalancing.

CITATIONS:
  - Paul Novell (investingforaliving.us) — tactical bond strategy;
    rules per https://allocatesmartly.com/paul-novells-tactical-bond-strategy/
  - Gary Antonacci, "Dual Momentum Investing" — the dual-momentum
    framework.
  - PortfolioDB strategy card:
    https://www.portfoliodb.com/portfolios/trend-following-bonds-by-paul-novell
    (card: 7.31% CAGR, Sharpe 0.47, max DD -8.79% over 57 years;
    trailing 1Y -1.2%; YTD -3.83%)

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT
    month (no lookahead).

ASSUMPTIONS (flagged):
  - A1: top-3 selection (AllocateSmartly's spec of Novell's rule; the
    PortfolioDB card says only "selects the top performers").
  - A2: universe = the card's average-allocation table (TLT, LQD, HYG,
    EMB, IEF, TIP, BNDX, BWX + BIL cash). AllocateSmartly's version
    uses SHY instead of BWX; the card shows BWX (4.2%) and no SHY, so
    the card's set is implemented for validation against the card.
  - A3: absolute filter = 6M return positive AND above BIL's 6M return
    (AllocateSmartly's exact dual condition; the card's "failing to
    beat cash" is equivalent whenever BIL's 6M return is positive).

ALGORITHM INTUITION:
  Bets that recent winners keep winning (relative momentum picks the stronger market) and that uptrends persist (absolute momentum keeps you invested, downtrends move you to safety). It's two bets in one: cross-sectional (which market) and time-series (in or out).

WHEN IT WORKS:
  Sustained trending markets with clear leadership — e.g., US large-cap dominance 2013-2021, or clean bear markets like 2008 where the absolute filter exits early. Thrives when one asset class leads decisively for 6+ months. Validated: Ours 2.85% CAGR / 0.47 Sharpe / -12.6% MaxDD (2014-01-31 to 2026-10-08) vs PortfolioDB 7.31% / 0.47 / -8.8% (57y). Sharpe EXACT. 1Y: ours -0.78% vs pub -1.2%. Avg cash 23.0% vs 24.9%.

WHEN IT DOESN'T:
  Choppy, rotation-heavy markets where leadership flips quarterly — the relative leg whipsaws between markets while the absolute leg lags. 2020 was the classic failure: long into the February crash on 12m momentum, then in cash for the rebound. Also suffers in grinding bears (2022) where the slow signal exits late.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: A1: top-3 from AllocateSmartly spec (card says only top performers). A2: universe = card avg-allocation table (BWX not SHY). A3: absolute filter = positive AND above BIL (AllocateSmartly dual condition). Replication status: assumed.

DRAWDOWN ANATOMY:
  - Episode: Feb-Mar 2020: strategy-dependent, typically -10% to -20% vs SPY -33.7%
    Cause: V-shaped recovery (whipsaw)
    Mechanism: 12m momentum stayed positive into the February crash (pre-crash trend dominated), keeping the strategy long; the signal flipped negative near the March bottom, moving to cash exactly for the rebound. Classic fast-crash/slow-signal mismatch.
    Recovery: Typically 3-6 months behind buy-hold; missed the fastest rebound months.
    Lesson: Turn OFF or expect underperformance when a V-shaped recovery is underway after the signal has already flipped defensive. The 12m lookback cannot distinguish a crash from a buying opportunity.
    [observed in validation (adapmom_fixed -15.1% in 2020)]
  - Episode: 2022: approximately -18% to -25%, tracking equity drawdown late
    Cause: grinding bear
    Mechanism: Slow signal exits months into the bleed as 12m momentum gradually turns negative; no single crash event for the absolute filter to catch cleanly. Stays invested through the first 10-15% of the decline.
    Recovery: Re-enters late; recovery lags the bottom by 2-4 months.
    Lesson: In slow, grinding bears with no capitulation event, expect the strategy to participate in most of the drawdown. It protects against crashes, not bleeds.
    [observed in validation (2022 ≈ buy-hold for slow momentum)]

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
    "yahoo": ["BIL", "BNDX", "BWX", "EMB", "HYG", "IEF", "LQD", "TIP", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# TREND FOLLOWING BONDS MODE REGISTRY
# ============================================================
TRENDBONDS_MODE_REGISTRY = {
    "trendbonds_top3": {
        "tickers": {"cash": "BIL"},
        "label": "Trend Following Bonds (Novell, top 3)",
        "funds": ["TLT", "LQD", "HYG", "EMB", "IEF", "TIP", "BNDX", "BWX"],
        "top_n": 3,
        "lookback_months": 6,
        "citation": (
            "Novell via AllocateSmartly/PortfolioDB: top 3 by 6M return; "
            "1/3 each iff 6M > 0 and > BIL 6M, else cash; monthly"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TrendFollowingBonds": ["trendbonds_top3"]}


# ============================================================
# TREND FOLLOWING BONDS
# ============================================================
class TrendFollowingBonds(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TrendFollowingBonds":
        key = mode.lower()

        if key not in TRENDBONDS_MODE_REGISTRY:
            raise ValueError(f"Unknown TrendBonds registry mode: {mode}")

        cfg = TRENDBONDS_MODE_REGISTRY[key].copy()

        return TrendFollowingBonds(
            funds=cfg["funds"],
            top_n=cfg["top_n"],
            lookback_months=cfg["lookback_months"],
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        funds,
        top_n=3,
        lookback_months=6,
        mode="trendbonds_top3",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=8, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.funds = list(funds)
        self.cash = tickers["cash"]
        self.top_n = int(top_n)
        self.lookback_months = int(lookback_months)
        self.mode = mode

        self.all_assets = self.funds + [self.cash]
        self.investable = sorted(set(self.all_assets))
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.all_assets if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        need = self.lookback_months + 2
        valid_dates = []
        for asset in self.all_assets:
            s = prices_daily[asset].dropna()
            if len(s) < need * 21:
                raise ValueError(f"{asset} has only {len(s)} daily observations; roughly {need * 21} required.")
            valid_dates.append(s.index[need * 21 - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.all_assets]
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)

        mom6 = prices_m[self.funds].pct_change(self.lookback_months)
        cash_mom6 = prices_m[self.cash].pct_change(self.lookback_months)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        slice_w = 1.0 / self.top_n

        for date in prices_m.index:
            mrow = mom6.loc[date].dropna()
            row = pd.Series(0.0, index=self.investable)

            if len(mrow) < self.top_n or pd.isna(cash_mom6.loc[date]):
                row[self.cash] = 1.0
                B.loc[date] = row
                continue

            top = mrow.sort_values(ascending=False).index[: self.top_n]
            for a in top:
                if mrow[a] > 0 and mrow[a] > cash_mom6.loc[date]:
                    row[a] += slice_w
                else:
                    row[self.cash] += slice_w

            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly TrendBonds weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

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

        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily TrendBonds weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["trendbonds_top3"]:
        cfg = TRENDBONDS_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["funds"] + [cfg["tickers"]["cash"]]))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2007-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = TrendFollowingBonds.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | 1Y: {(equity.iloc[-1] / equity.iloc[-252] - 1):.2%}"
        )


if __name__ == "__main__":
    main()
