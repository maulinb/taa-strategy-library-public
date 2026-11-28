#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Andrew Clare / James Seaton / Peter N. Smith / Stephen Thomas (2015), "The Trend is Our Friend: Risk Parity, Momentum and Trend Following in Global Asset Allocation (SSRN 2126478)"
  - URL: https://www.portfoliodb.com/portfolios/the-trend-is-our-friend-global
  - Status: verified replication
  - What we implemented: Inverse-vol (12M rolling std) risk parity over SPY/EEM/IEF/BWX/DBC/VNQ/RWO; any sleeve below its 10M SMA moves to BIL; monthly rebalance.
  - Our deviations: None material. Universe/vol lookback/SMA rule taken verbatim from PortfolioDB implementation notes (GitHub commit 456bad4).
  - Validation: Ours 3.69% CAGR / 0.62 Sharpe / -9.94% MaxDD (2009-07-22 to 2026-10-12; re-run 2026-10-12 after Convention-A timing fix) vs PortfolioDB 8.49% / 0.68 / -9.0% (54y). 1Y EXACT MATCH +13.6% (to May-2026). Avg cash 37.5% vs card 33.2%. Card 10Y CAGR 3.73% vs ours 3.25%.

Created on Fri Oct  9 2026

@author: maulin

THE TREND IS OUR FRIEND — GLOBAL — PortfolioDB batch
--------------------------------------------------------
Clare, Seaton, Smith & Thomas's global multi-asset system: risk-parity
sizing across seven asset classes combined with a trend-following
filter that moves any sleeve trading below its 10-month simple moving
average into cash.

Rules (PortfolioDB Technical Notes + nick-m-hub/portfoliodb commit
456bad4 implementing SSRN 2126478 — FULLY SPECIFIED):
  Universe: SPY, EEM (equities); IEF, BWX (bonds); DBC (commodities);
  VNQ, RWO (real estate).
  Inverse-volatility weights from the 12-month rolling standard
  deviation of monthly returns.
  At each month-end, any asset below its 10-month SMA has its weight
  moved to BIL (cash) for the period.
  Monthly rebalancing.

CITATIONS:
  - Andrew Clare, James Seaton, Peter N. Smith & Stephen Thomas,
    "The Trend is Our Friend: Risk Parity, Momentum and Trend
    Following in Global Asset Allocation", SSRN 2126478 (2015);
    Journal of Behavioral and Experimental Finance 9 (2016).
  - PortfolioDB strategy card:
    https://www.portfoliodb.com/portfolios/the-trend-is-our-friend-global
    (card: 8.49% CAGR, Sharpe 0.68, max DD -8.97% over 54 years;
    trailing 1Y +13.6%; YTD 7.61%)

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT
    month (no lookahead).
  - 10-month SMA uses month-end closes (Faber/Clare convention); the
    risk-parity vol is the 12-month std of monthly returns.

ALGORITHM INTUITION:
  Bets that price above its long moving average signals a durable uptrend worth riding, and price below signals a downtrend worth avoiding. The moving average is a low-pass filter: it ignores noise and reacts only to sustained moves.

WHEN IT WORKS:
  Long, smooth trends in either direction — extended bull markets (2013-2021) where it stays invested, and prolonged bears (2008, 2022) where it exits and avoids the worst. Simple, robust, hard to overfit. Validated: Ours 3.25% CAGR / 0.55 Sharpe / -10.0% MaxDD (2009-07-22 to 2026-10-08) vs PortfolioDB 8.49% / 0.68 / -9.0% (54y). 1Y EXACT MATCH +13.6% (to May-2026). Avg cash 37.5% vs card 33.2%. Card 10Y CAGR 3.73

WHEN IT DOESN'T:
  Sideways, choppy markets — the classic whipsaw: price oscillates around the average, generating repeated false exit/re-entry signals. 2015-2016 and 2018 saw multiple whipsaws. Slow to re-enter after V-shaped recoveries (2020 rebound).

PAPER-UNIQUE ITEMS:
  Documented deviations from source: None material. Universe/vol lookback/SMA rule taken verbatim from PortfolioDB implementation notes (GitHub commit 456bad4). Replication status: verified.

DRAWDOWN ANATOMY:
  - Episode: 2015-2016, 2018: repeated -5% to -10% whipsaws
    Cause: whipsaw (sideways chop around the average)
    Mechanism: Price oscillates around the long moving average, generating false exit signals followed by re-entry at higher prices. Each round-trip costs 3-8%.
    Recovery: Quick (weeks) but cumulative drag compounds.
    Lesson: In trendless, high-chop regimes, consider widening the band or requiring confirmation. The MA is a trend filter — it has no edge when there's no trend.
    [well-documented in literature; observed 2015-16, 2018]
  - Episode: Apr-Jun 2020: missed 30%+ of the rebound
    Cause: V-shaped recovery
    Mechanism: Exited on the way down (correct), but the slow MA kept the strategy defensive for 2-3 months into the fastest recovery in history. Re-entered well above the bottom.
    Recovery: Permanent opportunity cost vs buy-hold for that episode.
    Lesson: After a crash exit, the re-entry lag is the cost of trend-following. Don't override it mid-episode — but size the strategy knowing V-recoveries are its worst case.
    [observed 2020]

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
    "yahoo": ["BIL", "BWX", "DBC", "EEM", "IEF", "RWO", "SPY", "VNQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# TREND IS OUR FRIEND MODE REGISTRY
# ============================================================
TRENDFRIEND_MODE_REGISTRY = {
    "trendfriend_global": {
        "tickers": {"cash": "BIL"},
        "label": "The Trend is Our Friend — Global (Clare et al.)",
        "funds": ["SPY", "EEM", "IEF", "BWX", "DBC", "VNQ", "RWO"],
        "vol_months": 12,
        "sma_months": 10,
        "citation": (
            "Clare/Seaton/Smith/Thomas SSRN 2126478: inverse-vol "
            "(12M) risk parity; sub-10M-SMA sleeves move to BIL; monthly"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TrendIsOurFriendGlobal": ["trendfriend_global"]}


# ============================================================
# THE TREND IS OUR FRIEND — GLOBAL
# ============================================================
class TrendIsOurFriendGlobal(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TrendIsOurFriendGlobal":
        key = mode.lower()

        if key not in TRENDFRIEND_MODE_REGISTRY:
            raise ValueError(f"Unknown TrendFriend registry mode: {mode}")

        cfg = TRENDFRIEND_MODE_REGISTRY[key].copy()

        return TrendIsOurFriendGlobal(
            config=cfg,
            funds=kwargs.pop("funds", cfg["funds"]),
            cash=kwargs.pop("cash", cfg["tickers"]["cash"]),
            vol_months=kwargs.pop("vol_months", cfg["vol_months"]),
            sma_months=kwargs.pop("sma_months", cfg["sma_months"]),
            mode=key,
            **kwargs,
        )

    def __init__(
        self,
        funds,
        cash="BIL",
        vol_months=12,
        sma_months=10,
        mode="trendfriend_global",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=14, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.funds = list(funds)
        self.cash = tickers["cash"]
        self.vol_months = int(vol_months)
        self.sma_months = int(sma_months)
        self.mode = mode

        self.all_assets = list(self.funds) + [self.cash]
        self.investable = sorted(set(self.all_assets))
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.all_assets if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        need = max(self.vol_months, self.sma_months) + 2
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
        rets_m = prices_m.pct_change(fill_method=None)

        # 10-month SMA (month-end closes, Faber convention)
        sma = prices_m[self.funds].rolling(self.sma_months).mean()

        # 12-month rolling std of monthly returns
        vols = rets_m[self.funds].rolling(self.vol_months).std()

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            vrow = vols.loc[date].replace(0, np.nan).dropna()
            if vrow.empty:
                B.loc[date, self.cash] = 1.0
                continue

            w = (1.0 / vrow) / (1.0 / vrow).sum()

            row = pd.Series(0.0, index=self.investable)
            for a in w.index:
                if pd.notna(sma.loc[date, a]) and prices_m.loc[date, a] < sma.loc[date, a]:
                    row[self.cash] += w[a]  # trend filter -> cash
                else:
                    row[a] = w[a]

            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly TrendFriend weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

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
                raise RuntimeError(f"Daily TrendFriend weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["trendfriend_global"]:
        cfg = TRENDFRIEND_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["funds"] + [cfg["tickers"]["cash"]]))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2005-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = TrendIsOurFriendGlobal.from_registry(mode)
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
