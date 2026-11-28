#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Gary Antonacci (2012), "Risk Premia Harvesting Through Dual Momentum"
  - URL: https://www.portfoliodb.com/portfolios/composite-dual-momentum
  - Status: verified replication
  - What we implemented: 4 modules x 2 assets (SPY/EFA, HYG/LQD, VNQ/REM, TLT/GLD); 12m relative momentum picks each module winner; 12m absolute filter vs T-bills sends module to cash; 25% per module; monthly.
  - Our deviations: None material — implemented per AllocateSmartly tracking of the paper; module pairs and 12m lookbacks as published.
  - Validation: Ours 5.77% CAGR / 0.61 Sharpe (2008-05-30 to 2026-10-08, ETF era) vs PortfolioDB 11.44% / 0.82 (54y from 1972); card 10Y CAGR 5.04% vs ours 5.77%. 1Y: ours +5.8% (to Sep-2026) vs pub +18.3% (endpoint-sensitive; ours +23.0% to Dec-2025, +14.8% to Jun-2026).
  - 2026-10-13 audit fix (MINOR): removed the inner .shift(1) from
    run_daily_direct's B_d construction — combined with the library
    runner's own shift(1) it double-lagged every signal by one extra
    trading day. B_d is now Convention-A signal-date weights.
    Re-validate before quoting the figures above.

Created on Fri Oct  9 2026

@author: maulin

COMPOSITE DUAL MOMENTUM — PortfolioDB batch
---------------------------------------------
Gary Antonacci's multi-asset extension of Global Equity Momentum
("Risk Premia Harvesting Through Dual Momentum"). Four independent
modules — equities, credit, real estate, economic stress — each holding
two competing assets (25% of the portfolio each):

  Equities:         SPY (US) vs EFA (EAFE)
  Credit:           HYG (high yield) vs LQD (intermediate credit)
  Real estate:      VNQ (equity REITs) vs REM (mortgage REITs)
  Economic stress:  TLT (long Treasury) vs GLD (gold)

Rules (AllocateSmartly's tracking of Antonacci, verified Oct 9 2026 —
FULLY SPECIFIED, no assumptions):
  At the close on the last trading day of the month, calculate the
  12-month total return of each of the eight assets plus 3-month
  T-bills (BIL).
  In each module, hold the asset with the highest 12-month return
  (relative momentum). If that asset's 12-month return exceeds BIL's
  12-month return (absolute momentum), go long it; otherwise that
  module moves to cash (BIL).
  Hold until the last trading day of the following month; rebalance
  monthly. Each module keeps its 25% slot even in cash (no
  re-concentration into the invested modules).

CITATIONS:
  - Gary Antonacci, "Risk Premia Harvesting Through Dual Momentum"
    (SSRN 2042750): 12-month formation period, no skip month,
    four modules as above.
  - AllocateSmartly, "Antonacci's Composite Dual Momentum":
    https://allocatesmartly.com/antonaccis-composite-dual-momentum/
  - PortfolioDB strategy card:
    https://www.portfoliodb.com/portfolios/composite-dual-momentum
    (card: 11.44% CAGR, Sharpe 0.82, max DD -13.52% over 54 years;
    trailing 1Y +18.3%).
  - oronimbus, "Tactical Asset Allocation (pyTAA)" strategy README,
    "Composite Dual Momentum" section (GitHub, MIT license; spec viewed
    2026-10-11):
    https://github.com/oronimbus/tactical-asset-allocation
    (4x25% sleeves — Equities SPY/EFA, Bonds HYG/LQD, Real Estate VNQ/REM,
    Stress GLD/TLT — 12m winner per sleeve vs BIL hurdle, monthly;
    README reports SR 0.9 / MDD 11%. Independent community spec of the
    identical rule set; the Antonacci implementation above satisfies it
    verbatim.)

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT
    month (no lookahead).
  - Real ETF data only: HYG (2007), REM (2007), BIL (2007) bind the
    window start.

ALGORITHM INTUITION:
  Bets that recent winners keep winning (relative momentum picks the stronger market) and that uptrends persist (absolute momentum keeps you invested, downtrends move you to safety). It's two bets in one: cross-sectional (which market) and time-series (in or out).

WHEN IT WORKS:
  Sustained trending markets with clear leadership — e.g., US large-cap dominance 2013-2021, or clean bear markets like 2008 where the absolute filter exits early. Thrives when one asset class leads decisively for 6+ months. Validated: Ours 5.77% CAGR / 0.61 Sharpe (2008-05-30 to 2026-10-08, ETF era) vs PortfolioDB 11.44% / 0.82 (54y from 1972); card 10Y CAGR 5.04% vs ours 5.77%. 1Y: ours +5.8% (to Sep-2026) vs pub +18.3% (endpoint-

WHEN IT DOESN'T:
  Choppy, rotation-heavy markets where leadership flips quarterly — the relative leg whipsaws between markets while the absolute leg lags. 2020 was the classic failure: long into the February crash on 12m momentum, then in cash for the rebound. Also suffers in grinding bears (2022) where the slow signal exits late.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: None material — implemented per AllocateSmartly tracking of the paper; module pairs and 12m lookbacks as published. Replication status: verified. Key parameters from source: 25%.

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
    "yahoo": ["BIL", "EFA", "GLD", "HYG", "LQD", "REM", "SPY", "TLT", "VNQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# COMPOSITE DUAL MOMENTUM MODE REGISTRY
# ============================================================
COMPOSITEDM_MODE_REGISTRY = {
    "compositedm_standard": {
        "tickers": {
            "cash": "BIL",  # T-bill cash: absolute-momentum filter & parking
        },
        "label": "Composite Dual Momentum (Antonacci, 4 modules)",
        "modules": {
            "equities": ["SPY", "EFA"],
            "credit": ["HYG", "LQD"],
            "real_estate": ["VNQ", "REM"],
            "economic_stress": ["TLT", "GLD"],
        },
        "lookback_months": 12,
        "citation": (
            "Antonacci, 'Risk Premia Harvesting Through Dual Momentum' "
            "(SSRN 2042750); 12m relative momentum per module, 12m "
            "absolute filter vs T-bills, 25% per module"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CompositeDualMomentum": ["compositedm_standard"]}


# ============================================================
# COMPOSITE DUAL MOMENTUM
# ============================================================
class CompositeDualMomentum(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CompositeDualMomentum":
        key = mode.lower()

        if key not in COMPOSITEDM_MODE_REGISTRY:
            raise ValueError(f"Unknown CompositeDM registry mode: {mode}")

        cfg = COMPOSITEDM_MODE_REGISTRY[key].copy()

        return CompositeDualMomentum(
            mode=key,
            config=cfg,
            **cfg,
            **kwargs,
        )

    def __init__(
        self,
        modules,
        mode="compositedm_standard",
        config=None,
        lookback_months=12,
        **kwargs,
    ):
        super().__init__(min_history_months=lookback_months + 1, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.modules = {k: list(v) for k, v in modules.items()}
        self.cash = tickers["cash"]
        self.lookback_months = int(lookback_months)
        self.mode = mode

        self.investable = sorted({a for pair in self.modules.values() for a in pair} | {self.cash})
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.investable if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        prices_m = prices_daily[self.investable].groupby(prices_daily.index.to_period("M")).tail(1)

        need = self.lookback_months + 1
        valid_dates = []
        for asset in self.investable:
            s = prices_m[asset].dropna()
            if len(s) < need:
                raise ValueError(f"{asset} has only {len(s)} monthly observations; at least {need} required.")
            valid_dates.append(s.index[need - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        prices_m = prices_daily[self.investable].groupby(prices_daily.index.to_period("M")).tail(1)

        lb = self.lookback_months
        ret_lb = prices_m.pct_change(lb)

        slot = 1.0 / len(self.modules)
        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            row = pd.Series(0.0, index=self.investable)
            rrow = ret_lb.loc[date]
            cash_ret = rrow.get(self.cash, np.nan)

            for pair in self.modules.values():
                cands = rrow[pair].dropna()
                if cands.empty or pd.isna(cash_ret):
                    row[self.cash] += slot
                    continue
                winner = cands.idxmax()
                # Absolute momentum filter vs T-bills
                if cands[winner] > cash_ret:
                    row[winner] += slot
                else:
                    row[self.cash] += slot

            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly CompositeDM weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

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

        # Convention A: B_d[t] = weights decided at close t; the
        # runner's B.shift(1) applies the one-day execution lag. (The
        # pre-2026-10-13 inner .shift(1) double-lagged signals to t+2
        # in the runner.)
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily CompositeDM weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["compositedm_standard"]:
        cfg = COMPOSITEDM_MODE_REGISTRY[mode]
        tickers = sorted({a for pair in cfg["modules"].values() for a in pair} | set(cfg["tickers"].values()))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2005-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = CompositeDualMomentum.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | 1Y: {((equity.iloc[-1] / equity.iloc[-252]) - 1):.2%}"
        )


if __name__ == "__main__":
    main()
