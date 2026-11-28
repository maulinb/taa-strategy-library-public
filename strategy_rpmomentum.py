#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Schwoerer (2026), "Risk Parity Momentum (BestFolio card)"
  - URL: https://bestfolio.app/blog/taa-scoreboard-2026-09
  - Status: labeled reconstruction
  - What we implemented: Risk parity over QQQ/GLD/TLT; 200d SMA filter; inverse-vol weighting; BIL fallback.
  - Our deviations: Card unreachable at build — rule template borrowed from sibling RP Gold+SCV card.
  - Validation: Ours 11.52%/0.911/-22.01% (2008-03-20→2026-10-12, POST-FIX Oct 12 2026 — weekend month-end signal bug fixed); Sep2026 ours 3.32% vs Scoreboard 3.20% ✓; YTD2026 ours -1.07% vs Scoreboard -0.40% (gap 0.7pp — the pre-fix +8.7pp gap is EXPLAINED by the bug)

Created on Fri Oct  9 05:35:00 2026

@author: maulin

RISK PARITY MOMENTUM (SCHWOERER) — BestFolio September 2026 scoreboard
-----------------------------------------------------------------------
Risk parity over QQQ (Nasdaq-100), GLD (gold) and TLT (long Treasuries)
with a momentum filter. One of the two lowest-drawdown members of
BestFolio's aggressive walk-forward sleeve.

Rules:
  Universe: QQQ, GLD, TLT.
  At each month-end (last trading day):
    1. Trend/momentum filter: exclude any asset trading below its 200-day
       SMA of daily closes.
    2. Compute 60-day rolling volatility (std of daily returns) for the
       qualifying assets.
    3. Allocate by inverse-volatility weighting among qualifiers.
    4. If no asset qualifies -> 100% BIL (cash proxy).

ASSUMPTION: the strategy's own BestFolio card was not reachable at build
  time, so the rule template is taken from Schwoerer's sibling strategy
  RP Gold+SCV (https://bestfolio.app/strategies/schwoerer-rp-gold-scv),
  which documents exactly this template (200d SMA filter, 60d rolling
  vol, inverse-vol weighting, BIL fallback). The QQQ/GLD/TLT universe and
  the "momentum filter" description are confirmed by BestFolio's
  walk-forward portfolios post
  (https://bestfolio.app/blog/walk-forward-portfolios): "risk parity over
  QQQ, GLD, TLT with a momentum filter".

CITATIONS:
  - Schwoerer; BestFolio TAA Scoreboard Sep 2026:
    https://bestfolio.app/blog/taa-scoreboard-2026-09
    (Risk Parity Momentum, RP+Momentum (QQQ/GLD/TLT): +3.2% Sep,
    -0.4% YTD, +2.3% 1Y)
  - Template: https://bestfolio.app/strategies/schwoerer-rp-gold-scv
  - https://bestfolio.app/blog/walk-forward-portfolios

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT month
    (no lookahead).
  - Also ships a no-filter variant (pure inverse-vol) for comparison.

ALGORITHM INTUITION:
  Risk-parity sizing over QQQ/GLD/TLT (inverse 60-day volatility weights) with a 200-day momentum filter: any sleeve below its trend is excluded, and if none qualify the book sits in BIL.

WHEN IT WORKS:
  Dispersed trends where at least one of growth/gold/bonds trends — the filter keeps the book in the working sleeves.

WHEN IT DOESN'T:
  Correlated drawdowns where all three sleeves fail the trend test — the book sits in BIL and misses the rebound; the vol-weighting can concentrate in a low-vol sleeve that then crashes.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Card unreachable at build — rule template borrowed from sibling RP Gold+SCV card. Replication status: assumed.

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
    "yahoo": ["BIL", "GLD", "QQQ", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# RISK PARITY MOMENTUM MODE REGISTRY
# ============================================================
# Per-algorithm ticker roles — the single place to update tickers for
# RP Momentum. "risky" is a role-less universe list (kept as-is, never merged
# into the tickers dict); only cash is a named role.
_TICKERS = {
    "cash": "BIL",  # cash fallback when no risky asset qualifies
}

RPMOM_MODE_REGISTRY = {
    "rp_momentum": {
        "tickers": _TICKERS,
        "label": "Risk Parity Momentum (QQQ/GLD/TLT, 200d SMA filter)",
        "risky": ["QQQ", "GLD", "TLT"],
        "sma_days": 200,
        "vol_days": 60,
        "use_filter": True,
        "citation": (
            "Schwoerer; risk parity over QQQ/GLD/TLT with momentum filter; template per RP Gold+SCV card (ASSUMPTION)"
        ),
    },
    "rp_momentum_nofilter": {
        "tickers": _TICKERS,
        "label": "Risk Parity Momentum (QQQ/GLD/TLT, no SMA filter)",
        "risky": ["QQQ", "GLD", "TLT"],
        "sma_days": 200,
        "vol_days": 60,
        "use_filter": False,
        "citation": ("Schwoerer variant without the 200d SMA filter; pure inverse-volatility risk parity"),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"RiskParityMomentum": ["rp_momentum", "rp_momentum_nofilter"]}


# ============================================================
# RISK PARITY MOMENTUM
# ============================================================
class RiskParityMomentum(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "RiskParityMomentum":
        key = mode.lower()

        if key not in RPMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown RP Momentum registry mode: {mode}")

        cfg = RPMOM_MODE_REGISTRY[key].copy()

        return RiskParityMomentum(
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
        mode="rp_momentum",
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
                raise RuntimeError(f"Daily RP Momentum weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["rp_momentum", "rp_momentum_nofilter"]:
        cfg = RPMOM_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["risky"]) | {cfg["tickers"]["cash"]})

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2000-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = RiskParityMomentum.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | MaxDD: {stats['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
