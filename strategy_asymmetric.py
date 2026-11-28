#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Original combination (Oct 2026) — Bollerslev, Tauchen & Zhou (2009, RFS) VRP + ensemble stress throttle
  - URL: n/a
  - Status: original research
  - What we implemented: 100% SPY with 0.5 ensemble-stress throttle on the way down; throttle REMOVED (full risk-on) when VRP exceeds trailing 252d 80th percentile.
  - Our deviations: n/a - original research (asymmetric construction is our combination)
  - Validation: 10.74%/0.64/-45.22% (2007-05-30→2026-10-12, post-fix).
  - 2026-10-12: execution timing standardized to Convention A (t+1) — removed
    the internal B_t.shift(1), which had stacked with the runner's shift into
    a two-day stale signal. Pre-fix: 10.76%/0.64/-41.45%.

ASYMMETRIC STRESS/VRP — throttle on the way down, full risk-on at bottoms.
--------------------------------------------------------------------------------
Original combination (Oct 2026). Base: 100% SPY with the ensemble stress
throttle (0.5) scaling equity down as stress rises (stress_overlay.py).
Asymmetry: when the variance risk premium exceeds its trailing 252d 80th
percentile — the bottom signal from Bollerslev-Tauchen-Zhou (2009) — the
throttle is REMOVED entirely (100% SPY). Throttle protects on the way
down; VRP gets you back in fast at the bottom instead of waiting for
stress to decay.

CITATIONS:
  - Stress throttle: strategy_stress_ensemble.py / stress_overlay.py.
  - VRP: Bollerslev, Tauchen & Zhou (2009, RFS).
  - The asymmetric construction is OUR combination (labeled).

ASSUMPTIONS (flagged):
  - A1: throttle=0.5, same as the library-wide stress test.
  - A2: VRP computed exactly as in strategy_vrp.py (80th pct rule).
  - A3: VRP override is binary (full on/off), our spec.
  - A4: daily signals, next-day application, no lookahead.
  - A5: Nov 2026 (attempt-34 fix): _vrp_series raises on a failed/empty
    ^VIX download instead of degrading the VRP (all-NaN on Yahoo 429).

Mode:
  asymmetric_stressvrp: as described above.

ALGORITHM INTUITION:
  100% SPY with an asymmetric risk overlay: an ensemble stress score throttles exposure down to 0.5× when stress is high, but a high variance-risk-premium reading (VRP > trailing 80th percentile) removes the throttle entirely — full risk-on. The bet: stress says de-risk, but when investors are already being paid for the risk (high VRP predicts high forward returns), stay fully invested.

WHEN IT WORKS:
  Volatility spikes with high option-implied premia (2020): stress throttles the initial shock, VRP re-risks for the rebound — the two signals complement each other.

WHEN IT DOESN'T:
  Slow-burn stress where VRP never spikes (2022): the throttle halves exposure through a grinding bear with no compensating forward-return signal — the asymmetry buys nothing and the 0.5× drag compounds.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: unmapped.

DRAWDOWN ANATOMY:
  - Episode: Whipsaw regimes: repeated -3% to -8% adaptation losses
    Cause: whipsaw
    Mechanism: The adaptation rule triggers defensive shifts on noise, then re-risks into continued chop. Each adaptation cycle costs turnover and timing slippage without capturing a real regime change.
    Recovery: Quick per-episode, but cumulative drag compounds in trendless markets.
    Lesson: Adaptive allocation needs a real regime to adapt to. In trendless chop, the adaptation IS the cost — consider whether the adaptation rule has a deadband or confirmation requirement.
    [inferred from strategy type]
  - Episode: 2020: adaptation lag in V-recovery
    Cause: V-shaped recovery
    Mechanism: Defensive adaptation triggered correctly into the crash, but the re-risking rule (requiring sustained calm or momentum recovery) lagged the violent rebound by weeks to months.
    Recovery: Re-risked late; missed the fastest gains.
    Lesson: Adaptive strategies are asymmetric: fast to defend, slow to re-risk. This is by design, but in V-recoveries it's expensive. Don't override mid-episode, but size knowing this failure mode.
    [observed 2020 across adaptive strategies]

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
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY", "^VIX"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

THROTTLE = 0.5
RV_WINDOW = 21
Q_LOOKBACK = 252
ENTER_Q = 0.80


# ============================================================
# MODE REGISTRY
# ============================================================
ASYMMETRIC_MODE_REGISTRY = {
    "asymmetric_stressvrp": {
        "tickers": {"equity": "SPY", "cash": "BIL", "vix": "^VIX"},
        "label": "Asymmetric: stress throttle down, VRP full risk-on",
        "funds": ["SPY", "BIL"],
        "citation": (
            "Original combo (Oct 2026): 100% SPY base with 0.5 stress "
            "throttle; VRP > 80th pct removes throttle entirely."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"AsymmetricStressVRP": ["asymmetric_stressvrp"]}


# ============================================================
# ASYMMETRIC STRESS/VRP
# ============================================================
class AsymmetricStressVRP(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "AsymmetricStressVRP":
        key = mode.lower()
        if key not in ASYMMETRIC_MODE_REGISTRY:
            raise ValueError(f"Unknown Asymmetric registry mode: {mode}")
        cfg = ASYMMETRIC_MODE_REGISTRY[key].copy()
        return AsymmetricStressVRP(
            funds=kwargs.pop("funds", cfg["funds"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(self, funds, mode="asymmetric_stressvrp", config=None, **kwargs):
        super().__init__(min_history_days=400, **kwargs)
        self.config = config if config is not None else {}
        self.funds = list(funds)
        self.mode = mode
        self.investable = sorted(set(self.funds))

    @staticmethod
    def _vrp_series(px_index, spy_prices, vix_ticker) -> pd.Series:
        # Fail loudly (Nov 2026, attempt-34 fix): a failed ^VIX download
        # used to surface as an opaque KeyError, or — on a Yahoo 429 that
        # returns all-NaN closes without raising — as a silent all-NaN
        # series that zeroed the VRP. There is no local ^VIX cache read
        # here (data/vix_cache.csv ends Oct 30, 2026 — stale vs a Nov-20
        # panel), so under TAA_OFFLINE=1 the download is still attempted
        # (yfinance bypasses the socket block taa_testdata installs) and
        # any failure raises instead of degrading.
        start = (px_index[0] - pd.offsets.BDay(700)).date().isoformat()
        try:
            raw = yf.download(vix_ticker, start=start, auto_adjust=True)["Close"]
        except Exception as e:
            raise RuntimeError(
                f"[asymmetric] Yahoo download failed for {vix_ticker} "
                f"(start {start}, TAA_OFFLINE={os.environ.get('TAA_OFFLINE')!r}); "
                f"aborting instead of degrading the VRP: {e}"
            ) from e
        if isinstance(raw, pd.DataFrame):
            raw = raw.iloc[:, 0]
        if raw is None or len(raw) == 0 or raw.notna().sum() == 0:
            raise RuntimeError(
                f"[asymmetric] Yahoo download for {vix_ticker} returned no "
                f"usable data (start {start}); aborting instead of degrading "
                "the VRP."
            )
        vix = raw.reindex(px_index).ffill()
        logret = np.log(spy_prices / spy_prices.shift(1))
        rv = logret.rolling(RV_WINDOW, min_periods=RV_WINDOW).var() * 252
        iv = (vix**2) / 10000.0
        return iv - rv

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        from strategy_stress_ensemble import StressEnsemble

        tickers = self.config["tickers"]
        eq, cash = tickers["equity"], tickers["cash"]
        px = prices_daily[self.investable].sort_index()

        # base: 100% SPY
        B = pd.DataFrame(0.0, index=px.index, columns=self.investable)
        B[eq] = 1.0

        # stress throttle
        se = StressEnsemble()
        score = se.stress_score(prices=px).reindex(px.index).ffill().fillna(0)
        scale = (1 - THROTTLE * score / 100).clip(0, 1)

        # VRP override: bottom signal -> full risk-on
        vrp = self._vrp_series(px.index, px[eq], tickers["vix"])
        thr = vrp.rolling(Q_LOOKBACK, min_periods=Q_LOOKBACK).quantile(ENTER_Q)
        bottom = (vrp > thr).fillna(False)
        scale[bottom] = 1.0
        self._n_bottom_days = int(bottom.sum())

        B_t = B.copy()
        B_t[eq] = scale.values
        B_t[cash] = 1.0 - scale.values

        X_d = px.pct_change().add(1.0).fillna(1.0)
        # Convention A (standardized 2026-10-12): B_d[t] = weights decided at
        # close t; the runner's B.shift(1) applies the one-day execution lag.
        # (The old code pre-shifted here, which stacked with the runner's
        # shift into a two-day stale signal.)
        B_d = B_t.fillna(0.0)
        zero = B_d.sum(axis=1) < 1e-12
        B_d.loc[zero, cash] = 1.0

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def compute_valid_start_date(self, prices_daily):
        px = prices_daily[self.investable].dropna()
        return px.index[400]

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


def main():
    from utils_plotting import compute_stats

    for mode in ASYMMETRIC_MODE_REGISTRY:
        algo = AsymmetricStressVRP.from_registry(mode)
        print(f"\n>>> Running: {mode}")
        prices = yf.download(algo.funds, start="2005-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()
        res = algo.run(prices)
        print(f"VRP bottom days (throttle off): {algo._n_bottom_days}")
        active = res.B.sum(axis=1) > 1e-12
        first_active = active[active].index[0]
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )


if __name__ == "__main__":
    main()
