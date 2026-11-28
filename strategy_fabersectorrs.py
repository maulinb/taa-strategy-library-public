#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MEB FABER SECTOR RELATIVE STRENGTH — "Relative Strength Strategies for
Investing" (2010).

Rules (public spec, summarized in own words):
  1. Universe: the nine sector SPDRs — XLE, XLF, XLI, XLK, XLP, XLU,
     XLV, XLY, XLB.
  2. At each month-end, rank sectors by 3-month rate of change
     (close_t / close_{t-3} - 1); hold the top 3 equal-weighted
     (1/3 each). Rotate monthly: sectors falling out of the top 3
     are sold, newcomers bought.
  3. Market gate: invest only when the S&P 500 (SPY) closes above its
     10-month simple moving average at month-end. When SPY is below
     its 10-month SMA, exit all positions and park in cash.
  4. Signals computed at month-end apply to the following month
     (no lookahead).

Created Oct 9 2026.

CITATIONS:
- Mebane Faber, "Relative Strength Strategies for Investing" (2010),
  SSRN: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=1585517
- Strategy summary: https://therobusttrader.com/meb-fabers-sector-rotation-strategy-what-is-it/

ASSUMPTIONS / DEVIATIONS:
- A1: The paper's "sell all positions" on a gate-off signal is
  implemented as 100% BIL (T-bill ETF) — the paper's backtest used
  cash; BIL is this library's standard cash proxy.
- A2: The paper backtested 10 Fama-French industry sectors (1920s
  data); this implementation uses the 9 tradable sector SPDRs
  (XLC did not exist until 2018 and is excluded for a clean
  real-ticker universe).
- A3: Ties in the 3-month ROC ranking are broken by ticker order
  (deterministic); ties are rare with real data.
TIMING: run_daily_direct() returns signal-date weights: B_d.loc[t] is the
target decided at close t. Apply B.shift(1) before daily returns (the
runner does); AlgoResult equity read standalone is not timing-safe.

SOURCE:
  - Paper/site: Mebane Faber, "Relative Strength Strategies for
    Investing" (2010), SSRN abstract_id=1585517.
  - Status: verified spec (rules summarized from the public paper).
  - What we implemented: 9 sector SPDRs ranked by 3-month ROC at
    month-end; hold top 3 equal-weighted; SPY 10-month SMA market
    gate — below the gate, 100% BIL (paper's "cash").
  - Deviations: BIL as the cash proxy (A2); XLC excluded — did not
    exist until 2018 (9-ETF universe for clean history).
  - Validation: none on file vs paper figures [needs review].

ALGORITHM INTUITION:
  Sector leadership persists for months: the sectors leading the last
  quarter tend to keep leading the next. The 10-month SMA gate is the
  crash brake — when the broad market breaks trend, no sector bet is
  worth taking, so the whole book goes to cash.

WHEN IT WORKS:
  Sector-rotation regimes (energy 2021-22, tech 2019-20): the top-3
  basket concentrates in the working theme while the gate stays open.

WHEN IT DOESN'T:
  Market-wide drawdowns where the gate triggers late (whipsaw around
  the 10m SMA); narrow leadership where the top-3 churns monthly
  without follow-through.

PAPER-UNIQUE ITEMS:
  3-month ROC (not 12-1) for sector ranking; top-3 equal weight (not
  top-1); the gate is on SPY's 10-month SMA specifically (not each
  sector's own trend); gate-off = 100% exit, no partial.

DRAWDOWN ANATOMY:
  - No measured drawdown episodes recorded for this implementation yet
    [needs review].

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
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
        "BIL",
        "SPY",
        "XLB",
        "XLE",
        "XLF",
        "XLI",
        "XLK",
        "XLP",
        "XLU",
        "XLV",
        "XLY",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# FABER SECTOR RELATIVE STRENGTH MODE REGISTRY
# ============================================================
FABERSECTORRS_MODE_REGISTRY = {
    "fabersectorrs_standard": {
        "label": "Faber Sector Relative Strength (top-3, 3m ROC, 10m SMA gate)",
        "tickers": {
            "market": "SPY",  # 10m SMA gate reference
            "cash": "BIL",  # gate-off parking
        },
        "sectors": ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"],
        "top_n": 3,
        "roc_months": 3,
        "sma_months": 10,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"FaberSectorRS": ["fabersectorrs_standard"]}


# ============================================================
# FABER SECTOR RELATIVE STRENGTH
# ============================================================
class FaberSectorRS(Algo):
    """Meb Faber sector rotation: top-3 by 3-month ROC behind a
    10-month SMA market gate."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "FaberSectorRS":
        key = mode.lower()
        if key not in FABERSECTORRS_MODE_REGISTRY:
            raise ValueError(f"Unknown FaberSectorRS registry mode: {mode}")
        cfg = FABERSECTORRS_MODE_REGISTRY[key].copy()
        label = cfg.pop("label")
        return FaberSectorRS(
            sectors=kwargs.pop("sectors", cfg["sectors"]),
            top_n=kwargs.pop("top_n", cfg["top_n"]),
            roc_months=kwargs.pop("roc_months", cfg["roc_months"]),
            sma_months=kwargs.pop("sma_months", cfg["sma_months"]),
            mode=key,
            name=label,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        sectors,
        top_n=3,
        roc_months=3,
        sma_months=10,
        mode="fabersectorrs_standard",
        name="FaberSectorRS",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=sma_months + 1, **kwargs)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.sectors = list(sectors)
        self.market = tickers["market"]
        self.cash = tickers["cash"]
        self.top_n = int(top_n)
        self.roc_months = int(roc_months)
        self.sma_months = int(sma_months)
        self.mode = mode
        self.name = name
        self.investable = sorted(set(self.sectors) | {self.market, self.cash})
        self._start_date = None

    def required_tickers(self):
        return list(self.investable)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS (signal at month-end t -> position for month t+1)
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        prices_m = prices_daily[self.investable].groupby(prices_daily.index.to_period("M")).tail(1).sort_index()

        roc = prices_m[self.sectors].pct_change(self.roc_months)
        sma = prices_m[self.market].rolling(self.sma_months).mean()
        gate_on = prices_m[self.market] > sma

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            row = pd.Series(0.0, index=self.investable)
            rrow = roc.loc[date].dropna()
            if gate_on.loc[date] and len(rrow) >= self.top_n:
                # A3: deterministic tie-break via sort order
                top = rrow.sort_values(ascending=False).head(self.top_n).index
                row[top] = 1.0 / self.top_n
            else:
                row[self.cash] = 1.0  # A1: gate-off -> cash (BIL)
            B.loc[date] = row

        sums = B.sum(axis=1)
        bad = ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly FaberSectorRS weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
        return B, gate_on

    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        prices_m = prices_daily[self.investable].groupby(prices_daily.index.to_period("M")).tail(1).sort_index()
        roc = prices_m[self.sectors].pct_change(self.roc_months)
        sma = prices_m[self.market].rolling(self.sma_months).mean()
        valid = roc.notna().all(axis=1) & sma.notna()
        if not valid.any():
            raise ValueError("Insufficient history for FaberSectorRS signals.")
        return valid.idxmax()

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        monthly_weights, gate_on = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date
        self._gate_on = gate_on

        # Runner convention: rets = B.shift(1) * (X - 1), so B[d] holds the
        # weights DECIDED at the close of day d. The month-end-t signal is
        # therefore valid from day t itself (ffill, no extra shift); the
        # runner applies it starting day t+1.
        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        # union keeps month-end signal rows so ffill can carry each signal
        # forward to the trading days of the month it governs
        combined_index = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily FaberSectorRS weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


__all__ = ["FaberSectorRS", "FABERSECTORRS_MODE_REGISTRY"]


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    for mode in ["fabersectorrs_standard"]:
        cfg = FABERSECTORRS_MODE_REGISTRY[mode]
        t = cfg["tickers"]
        tickers = sorted(set(cfg["sectors"]) | {t["market"], t["cash"]})

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="1998-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()
        prices = prices[prices.index.dayofweek < 5]  # weekday filter

        algo = FaberSectorRS.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"Window: {stats['Start']} -> {stats['End']} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )

        # --- gate sanity check ---
        gate = algo._gate_on.loc[algo._start_date :]
        n_off = int((~gate).sum())
        print(f"Gate OFF (cash) months: {n_off}/{len(gate)} ({n_off / len(gate):.1%})")
        for yr in (2008, 2009, 2020, 2022):
            sub = gate[gate.index.year == yr]
            if len(sub):
                print(
                    f"  {yr}: gate ON {int(sub.sum())}/{len(sub)} months "
                    f"(OFF: {[d.strftime('%Y-%m') for d in sub[~sub].index]})"
                )


if __name__ == "__main__":
    main()
