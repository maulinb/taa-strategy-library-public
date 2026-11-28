#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Schwoerer (2025), "RP Gold+SCV (BestFolio card)"
  - URL: https://bestfolio.app/strategies/schwoerer-rp-gold-scv
  - Status: verified replication
  - What we implemented: Risk parity over GLD/VIOV/IEF; 200d SMA filter; inverse-vol weighting; BIL fallback.
  - Our deviations: None — fully specified on the card.
  - Validation: Ours 4.02%/0.417/-34.04% (2011-06-30→2026-10-12, POST-FIX Oct 12 2026 — weekend month-end signal bug fixed); Sep2026 ours -5.85% vs Scoreboard -6.20% ✓; YTD2026 ours -3.69% vs Scoreboard -4.30% (gap 0.6pp, was 2.8pp pre-fix)

Created on Fri Oct  9 05:32:00 2026

@author: maulin

RP GOLD+SCV (SCHWOERER) — BestFolio September 2026 scoreboard
--------------------------------------------------------------
Risk parity with Gold (GLD), Small Cap Value (VIOV) and Intermediate
Treasuries (IEF), with a 200-day SMA trend filter. Original research
published 2025-05-04 (results after that are out-of-sample).

Rules (FULLY SPECIFIED — no assumptions on the signal):
  Universe: GLD (Gold), VIOV (S&P SmallCap 600 Value), IEF (7-10Y
    Treasuries).
  At each month-end (last trading day):
    1. If the SMA filter is enabled: exclude any asset trading below its
       200-day SMA of daily closes.
    2. Compute 60-day rolling volatility (std of daily returns) for the
       qualifying assets.
    3. Allocate by inverse-volatility weighting among qualifiers.
    4. If no asset qualifies -> 100% BIL (cash proxy).

CITATIONS:
  - Schwoerer (2025); BestFolio card:
    https://bestfolio.app/strategies/schwoerer-rp-gold-scv
  - BestFolio TAA Scoreboard Sep 2026:
    https://bestfolio.app/blog/taa-scoreboard-2026-09
    (RP Gold+SCV (GLD/VIOV/IEF): -6.2% Sep, -4.3% YTD, -1.6% 1Y)

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT month
    (no lookahead).
  - VIOV starts Sep 2010 -> clean window starts ~2011 (200d SMA warmup).
  - Also ships a no-filter variant (pure inverse-vol) for comparison.

ALGORITHM INTUITION:
  Risk parity over gold (GLD), small-cap value (VIOV), and intermediate bonds (IEF) by inverse 60-day volatility, with a 200-day SMA trend filter per sleeve — sleeves below trend are dropped, BIL if none qualify.

WHEN IT WORKS:
  Regimes where at least one sleeve trends — risk-parity sizing lets the working sleeve carry the book while the filter drops laggards.

WHEN IT DOESN'T:
  Joint drawdowns (2022: gold flat, SCV down, bonds down) — everything fails the filter and the book sits in cash; whipsaw around the 200-day line churns sleeves.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: None — fully specified on the card. Replication status: verified.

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
    "yahoo": ["BIL", "GLD", "IEF", "VIOV"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# RP GOLD+SCV MODE REGISTRY
# ============================================================
# Per-algorithm ticker roles — the single place to update tickers for
# RP Gold+SCV. "risky" is a role-less universe list (kept as-is, never merged
# into the tickers dict); only cash is a named role.
_TICKERS = {
    "cash": "BIL",  # cash fallback when no risky asset qualifies
}

RPGOLDSCV_MODE_REGISTRY = {
    "rp_gold_scv": {
        "tickers": _TICKERS,
        "label": "RP Gold+SCV (GLD/VIOV/IEF, 200d SMA filter)",
        "risky": ["GLD", "VIOV", "IEF"],
        "sma_days": 200,
        "vol_days": 60,
        "use_filter": True,
        "citation": ("Schwoerer (2025); 200d SMA trend filter, 60d vol inverse weighting, BIL if none qualify"),
    },
    "rp_gold_scv_nofilter": {
        "tickers": _TICKERS,
        "label": "RP Gold+SCV (GLD/VIOV/IEF, no SMA filter)",
        "risky": ["GLD", "VIOV", "IEF"],
        "sma_days": 200,
        "vol_days": 60,
        "use_filter": False,
        "citation": ("Schwoerer (2025) variant without the 200d SMA filter; pure inverse-volatility risk parity"),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"RPGoldSCV": ["rp_gold_scv", "rp_gold_scv_nofilter"]}


# ============================================================
# RP GOLD+SCV
# ============================================================
class RPGoldSCV(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "RPGoldSCV":
        key = mode.lower()

        if key not in RPGOLDSCV_MODE_REGISTRY:
            raise ValueError(f"Unknown RP Gold+SCV registry mode: {mode}")

        cfg = RPGOLDSCV_MODE_REGISTRY[key].copy()

        return RPGoldSCV(
            risky=kwargs.pop("risky", cfg["risky"]),
            sma_days=kwargs.pop("sma_days", cfg["sma_days"]),
            vol_days=kwargs.pop("vol_days", cfg["vol_days"]),
            use_filter=kwargs.pop("use_filter", cfg["use_filter"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        risky,
        sma_days=200,
        vol_days=60,
        use_filter=True,
        mode="rp_gold_scv",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=11, **kwargs)

        self.config = config if config is not None else {}
        self.risky = list(risky)
        self.cash = self.config["tickers"]["cash"]
        self.sma_days = int(sma_days)
        self.vol_days = int(vol_days)
        self.use_filter = bool(use_filter)
        self.mode = mode

        self.investable = sorted(set(self.risky) | {self.cash})
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.investable if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        # Need sma_days of daily history for the trend filter + vol window
        need_days = max(self.sma_days, self.vol_days) + 5
        valid_dates = []
        for asset in self.risky:
            s = prices_daily[asset].dropna()
            if len(s) < need_days:
                raise ValueError(f"{asset} has only {len(s)} daily observations; at least {need_days} required.")
            valid_dates.append(s.index[need_days - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        # Last TRADING day of each month (Convention A). NOTE: do NOT use
        # resample("ME").last().index here — a calendar month-end falling
        # on a weekend has no price bar, so reindexing the daily SMA/vol
        # series to it injects NaN and the SMA filter then fails every
        # asset -> spurious 100% BIL for ~28% of months (fixed Oct 2026).
        month_ends = prices_daily.groupby(prices_daily.index.to_period("M")).tail(1).index

        sma = prices_daily[self.risky].rolling(self.sma_days).mean()
        vol = prices_daily[self.risky].pct_change().rolling(self.vol_days).std()

        sma_m = sma.reindex(month_ends)
        vol_m = vol.reindex(month_ends)
        px_m = prices_daily[self.risky].reindex(month_ends)

        B = pd.DataFrame(0.0, index=month_ends, columns=self.investable)

        for date in month_ends:
            if self.use_filter:
                qual = [
                    a
                    for a in self.risky
                    if pd.notna(px_m.loc[date, a])
                    and pd.notna(sma_m.loc[date, a])
                    and px_m.loc[date, a] > sma_m.loc[date, a]
                ]
            else:
                qual = [a for a in self.risky if pd.notna(vol_m.loc[date, a])]

            # Keep only qualifiers with a valid vol reading
            qual = [a for a in qual if pd.notna(vol_m.loc[date, a]) and vol_m.loc[date, a] > 0]

            if not qual:
                B.loc[date, self.cash] = 1.0
                continue

            inv = pd.Series({a: 1.0 / vol_m.loc[date, a] for a in qual})
            w = inv / inv.sum()
            for a in qual:
                B.loc[date, a] = w[a]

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

        B_d = monthly_weights.reindex(combined_index).ffill().shift(1).reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily RP Gold+SCV weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["rp_gold_scv", "rp_gold_scv_nofilter"]:
        cfg = RPGOLDSCV_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["risky"]) | {cfg["tickers"]["cash"]})

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2009-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = RPGoldSCV.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | MaxDD: {stats['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
