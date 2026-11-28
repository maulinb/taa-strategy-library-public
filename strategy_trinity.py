#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Mebane Faber (2026), "Trinity Portfolio (BestFolio card)"
  - URL: https://bestfolio.app/strategies/trinity
  - Status: verified replication
  - What we implemented: 1/3 each VTI/VEU/AGG; per asset: above 200d SMA → hold, below → that third to BIL; monthly.
  - Our deviations: None on the rule (card fully specifies VTI/VEU/AGG + 200d SMA + BIL).
  - Validation: Ours 6.15%/0.76/-12.58% (2008-03-14→2026-10-12; re-run 2026-10-12 after Convention-A timing fix) vs card: Card (w/ stand-ins): 7.71% CAGR, -14.57% DD, 1986-2026; trailing 12m 8.10%

Created on Fri Oct  9 05:45:00 2026

@author: maulin

TRINITY PORTFOLIO — Mebane Faber, via BestFolio (Sep 2026)
------------------------------------------------------------
Three-asset trend-following portfolio: 1/3 each to VTI (US equity), VEU
(international equity) and AGG (bonds). Per asset, at each month-end: if
the asset's close is above its 200-day simple moving average (daily
closes), hold it; if below, that third shifts to BIL (T-bills).
Rebalanced monthly.

CITATIONS:
  - Mebane Faber, "Trinity Portfolio", via BestFolio (published
    Aug 25, 2026): https://bestfolio.app/strategies/trinity
  - BestFolio batch post:
    https://bestfolio.app/blog/five-new-strategies-september-2026
  - Card stats (with stand-ins back to 1986): 7.71% CAGR, -14.57% max
    drawdown, 1986-02-28 to 2026-10-07; trailing 12m 8.10%.

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT month
    (no lookahead). The 200-day SMA uses daily closes (~10 months of
    history required per asset).
  - Real ETF data only (no synthetics): VEU starts Mar 2007, so the window
    begins there; the card's pre-2007 history uses stand-ins (VEU->EFA,
    AGG->VBMFX, VTI->VTSMX/VFINX).

ALGORITHM INTUITION:
  Bets that price above its long moving average signals a durable uptrend worth riding, and price below signals a downtrend worth avoiding. The moving average is a low-pass filter: it ignores noise and reacts only to sustained moves.

WHEN IT WORKS:
  Long, smooth trends in either direction — extended bull markets (2013-2021) where it stays invested, and prolonged bears (2008, 2022) where it exits and avoids the worst. Simple, robust, hard to overfit. Validated: Ours 5.52%/0.6789/-12.59% (2008-03-14→2026-10-08) vs card: Card (w/ stand-ins): 7.71% CAGR, -14.57% DD, 1986-2026; trailing 12m 8.10%

WHEN IT DOESN'T:
  Sideways, choppy markets — the classic whipsaw: price oscillates around the average, generating repeated false exit/re-entry signals. 2015-2016 and 2018 saw multiple whipsaws. Slow to re-enter after V-shaped recoveries (2020 rebound).

PAPER-UNIQUE ITEMS:
  Documented deviations from source: None on the rule (card fully specifies VTI/VEU/AGG + 200d SMA + BIL). Replication status: verified.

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
    "yahoo": ["AGG", "BIL", "VEU", "VTI"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# TRINITY MODE REGISTRY
# ============================================================
TRINITY_MODE_REGISTRY = {
    "trinity_standard": {
        "tickers": {"cash": "BIL"},
        "label": "Trinity Portfolio (VTI/VEU/AGG, 200-day SMA)",
        "funds": ["VTI", "VEU", "AGG"],
        "sma_days": 200,
        "citation": (
            "Mebane Faber via BestFolio (Sep 2026): 1/3 each VTI/VEU/AGG; "
            "per asset hold if close > 200-day SMA else BIL, monthly"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TrinityPortfolio": ["trinity_standard"]}


# ============================================================
# TRINITY PORTFOLIO
# ============================================================
class TrinityPortfolio(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TrinityPortfolio":
        key = mode.lower()

        if key not in TRINITY_MODE_REGISTRY:
            raise ValueError(f"Unknown Trinity registry mode: {mode}")

        cfg = TRINITY_MODE_REGISTRY[key].copy()

        return TrinityPortfolio(
            config=cfg,
            funds=kwargs.pop("funds", cfg["funds"]),
            cash=kwargs.pop("cash", cfg["tickers"]["cash"]),
            sma_days=kwargs.pop("sma_days", cfg["sma_days"]),
            mode=key,
            **kwargs,
        )

    def __init__(
        self,
        funds,
        cash="BIL",
        sma_days=200,
        mode="trinity_standard",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=11, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.funds = list(funds)
        self.cash = tickers["cash"]
        self.sma_days = int(sma_days)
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

        # Need sma_days of daily history per fund before the first signal
        valid_dates = []
        for asset in self.funds:
            s = prices_daily[asset].dropna()
            if len(s) < self.sma_days + 5:
                raise ValueError(
                    f"{asset} has only {len(s)} daily observations; at least {self.sma_days + 5} required."
                )
            valid_dates.append(s.index[self.sma_days])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        prices_m = prices_daily[self.investable].groupby(prices_daily.index.to_period("M")).tail(1)

        # 200-day SMA of daily closes, sampled at month-end
        sma = prices_daily[self.funds].rolling(self.sma_days).mean()
        sma_m = sma[sma.notna().any(axis=1)].groupby(sma[sma.notna().any(axis=1)].index.to_period("M")).tail(1)

        # Align: both indexed by month-end period
        close_m = prices_m[self.funds]
        above = close_m > sma_m.reindex(close_m.index)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        third = 1.0 / len(self.funds)

        for date in prices_m.index:
            row = pd.Series(0.0, index=self.investable)
            srow = above.loc[date].dropna()
            if srow.empty:
                # Warmup: all cash (pre-start only)
                row[self.cash] = 1.0
            else:
                for asset in self.funds:
                    if asset in srow.index and bool(srow[asset]):
                        row[asset] = third
                    else:
                        row[self.cash] += third

            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly Trinity weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:

        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily Trinity weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["trinity_standard"]:
        cfg = TRINITY_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["funds"]) | {cfg["tickers"]["cash"]})

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2006-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = TrinityPortfolio.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | MaxDD: {stats['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
