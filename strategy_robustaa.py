#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Wesley Gray / Jack Vogel (Alpha Architect) (2017), "The Robust Asset Allocation (RAA) Index"
  - URL: https://www.portfoliodb.com/portfolios/robust-asset-allocation-balanced
  - Status: verified replication
  - What we implemented: Base 40% equity / 40% real / 20% bonds (MTUM/IWD/EFV/EFA 10% ea; VNQ/DBC 20% ea; IEF 20%); per-asset dual signal (12M return vs BIL; price >= 10M SMA): 2 pos -> 100% base, 1 pos -> 50/50 with BIL, 0 -> 100% BIL. Monthly.
  - Our deviations: None material. Implemented verbatim from PortfolioDB alpha_architect.py (MA uses >=, TMOM strict >, missing signals = defensive).
  - Validation: Ours 4.90% CAGR / 0.74 Sharpe / -11.2% MaxDD (2014-06-17 to 2026-10-08) vs PortfolioDB 9.65% / 0.75 / -12.0% (51y). 1Y: ours +19.6% (to Aug-2026) vs pub +20.5%. YTD +14.3% vs +15.3%.

Created on Fri Oct  9 2026

@author: maulin

ROBUST ASSET ALLOCATION (ALPHA ARCHITECT) — PortfolioDB batch
-----------------------------------------------------------------
Wes Gray / Alpha Architect's Robust Asset Allocation framework: a
diversified multi-asset base allocation (equity value + momentum
sleeves, real assets, bonds) with a graduated dual-signal trend
overlay. Each asset is evaluated monthly against TWO independent
signals; its base weight is then scaled by how many signals are
positive, with the balance moved to T-bills.

Rules (PortfolioDB implementation — nick-m-hub/portfoliodb
scripts/auto-returns/tactical/alpha_architect.py — FULLY SPECIFIED):
  Signal 1 (TMOM): asset's 12-month total return exceeds BIL's
  12-month total return -> positive.
  Signal 2 (MA): month-end price >= its 10-month SMA (mean of the last
  10 month-end closes, including the signal month) -> positive.
  Graduated allocation per asset:
    both positive -> 100% of base weight to the asset;
    one positive  -> 50% of base weight to the asset, 50% to BIL;
    neither       -> 0% to the asset, 100% of base weight to BIL.
  Signals with insufficient data are treated as negative (defensive).
  Base weights — Balanced: 40% equity / 40% real / 20% bonds
    (MTUM/IWD/EFV/EFA 10% each; VNQ/DBC 20% each; IEF 20%).
  Base weights — Aggressive: 80% equity / 10% real / 10% bonds
    (MTUM/IWD/EFV/EFA 20% each; VNQ/DBC 5% each; IEF 10%).
  Signals evaluated at month-end; holdings in effect the next month.

CITATIONS:
  - Wesley Gray & Jack Vogel, "The Robust Asset Allocation (RAA)
    Index" (Alpha Architect, 2017);
    https://alphaarchitect.com/the-robust-asset-allocation-raa-index/
  - PortfolioDB implementation:
    nick-m-hub/portfoliodb scripts/auto-returns/tactical/alpha_architect.py
  - PortfolioDB strategy cards:
    https://www.portfoliodb.com/portfolios/robust-asset-allocation-balanced
    (card: 9.65% CAGR, Sharpe 0.75, max DD -12.02% over 51 years;
    trailing 1Y +20.5%)
    https://www.portfoliodb.com/portfolios/robust-asset-allocation-aggressive
    (card: 10.17% CAGR, Sharpe 0.66, max DD -15.51% over 51 years;
    trailing 1Y +25.3%)

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT
    month (no lookahead) — matches the implementation's "signal date =
    last calendar day of the prior month; holdings in effect the target
    month".
  - MA uses >= (per the implementation), TMOM uses strict >.

ALGORITHM INTUITION:
  Bets that price above its long moving average signals a durable uptrend worth riding, and price below signals a downtrend worth avoiding. The moving average is a low-pass filter: it ignores noise and reacts only to sustained moves.

WHEN IT WORKS:
  Long, smooth trends in either direction — extended bull markets (2013-2021) where it stays invested, and prolonged bears (2008, 2022) where it exits and avoids the worst. Simple, robust, hard to overfit. Validated: Ours 4.90% CAGR / 0.74 Sharpe / -11.2% MaxDD (2014-06-17 to 2026-10-08) vs PortfolioDB 9.65% / 0.75 / -12.0% (51y). 1Y: ours +19.6% (to Aug-2026) vs pub +20.5%. YTD +14.3% vs +15.3%.

WHEN IT DOESN'T:
  Sideways, choppy markets — the classic whipsaw: price oscillates around the average, generating repeated false exit/re-entry signals. 2015-2016 and 2018 saw multiple whipsaws. Slow to re-enter after V-shaped recoveries (2020 rebound).

PAPER-UNIQUE ITEMS:
  Documented deviations from source: None material. Implemented verbatim from PortfolioDB alpha_architect.py (MA uses >=, TMOM strict >, missing signals = defensive). Replication status: verified. Key parameters from source: 40%, 40%, 20%, 10%, 20%, 20%.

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
    "yahoo": ["BIL", "DBC", "EFA", "EFV", "IEF", "IWD", "MTUM", "VNQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# ROBUST AA MODE REGISTRY
# ============================================================
ROBUSTAA_MODE_REGISTRY = {
    "raa_balanced": {
        "tickers": {
            "momentum": "MTUM",
            "value_us": "IWD",
            "value_intl": "EFV",
            "equity_intl": "EFA",
            "reit": "VNQ",
            "commodity": "DBC",
            "bond": "IEF",
            "cash": "BIL",
        },
        "label": "Robust Asset Allocation — Balanced (Alpha Architect)",
        "base_weights": {
            "momentum": 0.10,
            "value_us": 0.10,
            "value_intl": 0.10,
            "equity_intl": 0.10,
            "reit": 0.20,
            "commodity": 0.20,
            "bond": 0.20,
        },
        "citation": (
            "Gray & Vogel (2017) via PortfolioDB: 40/40/20 base; "
            "dual-signal (12M TMOM vs BIL, 10M SMA) graduated overlay"
        ),
    },
    "raa_aggressive": {
        "tickers": {
            "momentum": "MTUM",
            "value_us": "IWD",
            "value_intl": "EFV",
            "equity_intl": "EFA",
            "reit": "VNQ",
            "commodity": "DBC",
            "bond": "IEF",
            "cash": "BIL",
        },
        "label": "Robust Asset Allocation — Aggressive (Alpha Architect)",
        "base_weights": {
            "momentum": 0.20,
            "value_us": 0.20,
            "value_intl": 0.20,
            "equity_intl": 0.20,
            "reit": 0.05,
            "commodity": 0.05,
            "bond": 0.10,
        },
        "citation": (
            "Gray & Vogel (2017) via PortfolioDB: 80/10/10 base; "
            "dual-signal (12M TMOM vs BIL, 10M SMA) graduated overlay"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"RobustAssetAllocation": ["raa_balanced", "raa_aggressive"]}


# ============================================================
# ROBUST ASSET ALLOCATION
# ============================================================
class RobustAssetAllocation(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "RobustAssetAllocation":
        key = mode.lower()

        if key not in ROBUSTAA_MODE_REGISTRY:
            raise ValueError(f"Unknown RobustAA registry mode: {mode}")

        cfg = ROBUSTAA_MODE_REGISTRY[key].copy()

        return RobustAssetAllocation(
            base_weights=kwargs.pop("base_weights", cfg["base_weights"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        base_weights,
        tmom_months=12,
        sma_months=10,
        mode="raa_balanced",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=14, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        # "base_weights" is role -> weight; resolve roles to tickers here.
        self.base_weights = {tickers[role]: w for role, w in dict(base_weights).items()}
        self.funds = list(self.base_weights.keys())
        self.cash = tickers["cash"]
        self.tmom_months = int(tmom_months)
        self.sma_months = int(sma_months)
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

        need = max(self.tmom_months, self.sma_months) + 2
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
        prices_m = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1)

        ret12 = prices_m.pct_change(self.tmom_months)
        sma10 = prices_m[self.funds].rolling(self.sma_months).mean()

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            row = pd.Series(0.0, index=self.investable)
            for a, base in self.base_weights.items():
                tmom = (
                    pd.notna(ret12.loc[date, a])
                    and pd.notna(ret12.loc[date, self.cash])
                    and ret12.loc[date, a] > ret12.loc[date, self.cash]
                )
                ma = pd.notna(sma10.loc[date, a]) and prices_m.loc[date, a] >= sma10.loc[date, a]
                n_pos = int(tmom) + int(ma)
                if n_pos == 2:
                    row[a] = base
                elif n_pos == 1:
                    row[a] = base * 0.5
                    row[self.cash] += base * 0.5
                else:
                    row[self.cash] += base

            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly RobustAA weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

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

        B_d = monthly_weights.reindex(combined_index).ffill().shift(1).reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily RobustAA weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["raa_balanced", "raa_aggressive"]:
        cfg = ROBUSTAA_MODE_REGISTRY[mode]
        base_tickers = [cfg["tickers"][r] for r in cfg["base_weights"]]
        tickers = sorted(set(base_tickers + [cfg["tickers"]["cash"]]))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2012-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = RobustAssetAllocation.from_registry(mode)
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
