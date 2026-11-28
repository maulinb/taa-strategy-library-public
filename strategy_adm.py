#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Oct  9 2026

@author: maulin

ACCELERATING DUAL MOMENTUM — AllocateSmartly bottom-up (continued)
--------------------------------------------------------------------
Engineered Portfolio. Single-asset monthly rotation: the stronger of
US large-cap (SPY) and international small-cap (SCZ) by 1/3/6-month
average momentum, else the stronger of long Treasuries (TLT) and TIPS
(TIP) by 1-month return.

Rules (AllocateSmartly's public specification — FULLY SPECIFIED):
  1. 100% of the portfolio in a single asset each month.
  2. At the close on the last trading day of month M, compute a
     momentum score for SPY and SCZ = average of the 1-, 3- and
     6-month total returns.
  3. If score(SPY) > score(SCZ) and score(SPY) > 0 -> hold SPY.
     If score(SCZ) > score(SPY) and score(SCZ) > 0 -> hold SCZ.
  4. Otherwise -> hold whichever of TLT / TIP has the highest
     1-month total return.
  5. Hold until the final trading day of M+1. Rebalance monthly.

CITATIONS:
  - AllocateSmartly, "TAA Strategy: Accelerating Dual Momentum":
    https://allocatesmartly.com/taa-strategy-accelerating-dual-momentum/
    (original test 1990→; follow-up to 1970 with EFA as pre-1990 SCZ
    substitute:
    https://allocatesmartly.com/accelerating-dual-momentum-redux-longer-history-tempered-expectations/)
  - Engineered Portfolio (author).

NOTES:
  - Month-end signals apply to the following month (no lookahead).
  - No weights are emitted before 6 months of history exist.
  - AllocateSmartly notes this has the highest portfolio volatility
    of any strategy they track.
  - OVERFIT FLAG (from source): alternate-trading-day analysis showed
    end-of-month execution (the author's version) is the best of all
    trading days — a red flag. The author has since revised the
    strategy (Engineered Dual Momentum: drop the 1-month component,
    split across assets when scores are close, add T-bills). This
    file implements the original published version only.

ASSUMPTIONS (flagged):
  - A1: momentum score = (r1 + r3 + r6) / 3 on month-end total-return
    closes.
  - A2: real-ticker start ~2007 (SCZ inception Jan 2007) vs AS 1990
    test (index data) and 1970 follow-up (EFA substitute).

SOURCE:
  - Paper/site: Engineered Portfolio, "Accelerating Dual Momentum"
    (via AllocateSmartly public specification)
  - URL: https://allocatesmartly.com/taa-strategy-accelerating-dual-momentum/
  - Local PDF: docs/literature/priority/allocatesmartly-accelerating-dual-momentum.pdf
  - Status: verified replication of the public spec (original version)
  - What we implemented: monthly single-asset rotation — stronger of
    SPY/SCZ by avg 1/3/6m momentum if >0, else best 1m of TLT/TIP.
  - Our deviations: none vs the public spec (assumptions A1/A2 flagged
    in the header docstring).
  - Validation: no paper figure on file for the original version.
  - 2026-10-12: execution timing standardized to Convention A (t+1; this file was missed by the earlier batches). Post-fix: 14.05%/0.89/-25.26% (2008-06-30→2026-10-12).

ALGORITHM INTUITION:
  Bets that recent acceleration (1/3/6m average) identifies which equity region leads, and that a hard absolute-momentum gate (>0) keeps you out of equities when both regions are falling. Single-asset concentration is the point: maximum conviction, maximum whipsaw.

WHEN IT WORKS:
  Persistent regional leadership — long US or long international trends where the 1/3/6m average stays pointed one way for quarters.

WHEN IT DOESN'T:
  Leadership that flips every few months (whipsaw between SPY and SCZ); fast crashes where the monthly signal is too slow to reach the TLT/TIP fallback. AllocateSmartly notes this has the highest portfolio volatility of any strategy they track. The author's own alternate-trading-day analysis flagged end-of-month execution as the best of all trading days (overfit red flag, noted in header).

PAPER-UNIQUE ITEMS:
  Documented deviations from source: none — implements the original
  published version only (the author's revised "Engineered Dual
  Momentum" is NOT implemented). Replication status: verified.

DRAWDOWN ANATOMY:
  - needs review: no strategy-specific drawdown episodes measured yet;
    single-asset concentration implies drawdowns near the held asset's
    own (expect equity-like drawdowns when the gate is late).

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
    "yahoo": ["SCZ", "SPY", "TIP", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# ADM MODE REGISTRY
# ============================================================
ADM_MODE_REGISTRY = {
    "adm_standard": {
        "label": "Accelerating Dual Momentum (standard)",
        "risky": ["SPY", "SCZ"],
        "defensive": ["TLT", "TIP"],
        "citation": (
            "Engineered Portfolio via AllocateSmartly: monthly "
            "1/3/6m avg momentum SPY vs SCZ -> winner if >0, else "
            "best 1m of TLT/TIP; single-asset"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"AcceleratingDualMomentum": ["adm_standard"]}


# ============================================================
# ACCELERATING DUAL MOMENTUM
# ============================================================
class AcceleratingDualMomentum(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "AcceleratingDualMomentum":
        key = mode.lower()

        if key not in ADM_MODE_REGISTRY:
            raise ValueError(f"Unknown ADM registry mode: {mode}")

        cfg = ADM_MODE_REGISTRY[key].copy()

        return AcceleratingDualMomentum(
            risky=kwargs.pop("risky", cfg["risky"]),
            defensive=kwargs.pop("defensive", cfg["defensive"]),
            mode=key,
            **kwargs,
        )

    def __init__(self, risky, defensive, mode="adm_standard", **kwargs):
        super().__init__(min_history_months=7, **kwargs)

        self.risky = list(risky)
        self.defensive = list(defensive)
        self.mode = mode

        self.all_assets = self.risky + self.defensive
        self.investable = sorted(set(self.all_assets))
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.all_assets if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        need_months = 7  # 6m score + 1 buffer
        valid_dates = []
        for asset in self.all_assets:
            s = prices_daily[asset].dropna()
            monthly = s.dropna(how="all").groupby(s.dropna(how="all").index.to_period("M")).tail(1)
            if len(monthly) < need_months:
                raise ValueError(f"{asset} has only {len(monthly)} monthly observations; {need_months} required.")
            valid_dates.append(monthly.index[need_months - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.all_assets]
        prices_m = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1)

        r1 = prices_m.pct_change(1)
        r3 = prices_m.pct_change(3)
        r6 = prices_m.pct_change(6)
        score = (r1 + r3 + r6) / 3.0

        B = pd.DataFrame(np.nan, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            srow = score.loc[date][self.risky]
            drow = r1.loc[date][self.defensive]
            if srow.isna().any() or drow.isna().any():
                # Insufficient history: no position (warmup).
                continue

            row = pd.Series(0.0, index=self.investable)
            s0, s1 = self.risky[0], self.risky[1]
            if srow[s0] > srow[s1] and srow[s0] > 0:
                row[s0] = 1.0
            elif srow[s1] > srow[s0] and srow[s1] > 0:
                row[s1] = 1.0
            else:
                row[drow.idxmax()] = 1.0
            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-6)
        if bad.any():
            raise RuntimeError(f"Monthly ADM weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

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

        # Convention A (standardized 2026-10-12): B_d[t] = weights decided at
        # close t; the runner's B.shift(1) applies the one-day execution lag.
        # (This file was missed by the Oct-12 timing-standardization batches
        # and still carried the old .ffill().shift(1) double-shift.)
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-6)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily ADM weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    cfg = ADM_MODE_REGISTRY["adm_standard"]
    universe = cfg["risky"] + cfg["defensive"]

    print("\n>>> Running: adm_standard")
    prices = yf.download(universe, start="2006-01-01", auto_adjust=True)["Close"]
    if isinstance(prices.columns, pd.MultiIndex):
        prices.columns = prices.columns.get_level_values(-1)
    prices = prices.ffill()

    algo = AcceleratingDualMomentum.from_registry("adm_standard")
    res = algo.run(prices)

    active = res.B.sum(axis=1) > 1e-12
    first_active = active[active].index[0]
    rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
    equity = (1 + rets).cumprod()
    stats = compute_stats(equity)
    print(
        f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
        f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
        f"MaxDD: {stats['MaxDD']:.2%} | Vol: {stats['Vol']:.2%}"
    )


if __name__ == "__main__":
    main()
