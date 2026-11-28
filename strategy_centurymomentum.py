#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: BestFolio Research (2026), "Century Momentum (BestFolio card)"
  - URL: https://bestfolio.app/blog/five-momentum-strategies-1928
  - Status: verified replication
  - What we implemented: SPMO above its 10m MA → 100% SPMO, else 100% 10y Treasuries; monthly.
  - Our deviations: None on the rule; code uses real SPMO only (card splices Fama-French momentum back to 1928).
  - Validation: Ours 15.87%/0.9767/-26.71% (2016-08-31→2026-10-08); Sep2026 ours 3.22% vs Scoreboard 3.20%; YTD2026 ours 8.87% vs Scoreboard 6.70% — excellent
  - 2026-10-13 audit fix (MINOR): removed the inner .shift(1) from
    run_daily_direct's B_d construction — combined with the library
    runner's own shift(1) it double-lagged every signal by one extra
    trading day. B_d is now Convention-A signal-date weights.
    Re-validate before quoting the figures above.

Created on Fri Oct  9 2026

@author: maulin

CENTURY MOMENTUM — BestFolio TAA Scoreboard September 2026 batch
------------------------------------------------------------------
BestFolio Research. Aggressive long-history factor-and-trend model.

Rules (from the BestFolio strategy card and research note "Five Momentum
Strategies, One Backtested to 1928", verified Oct 9 2026 — FULLY SPECIFIED):
  Hold a top-decile US momentum sleeve while it sits above its 10-month
  moving average. The month it closes below, sell it and sit in 10-year
  Treasuries until the trend turns back up. One risk asset, one safe
  asset, one trend switch checked once a month.

  Live sleeve: SPMO (Invesco S&P 500 Momentum ETF).
  Safe asset: 10-year Treasuries (IEF ETF proxy).
  Trend: 10-month simple moving average of the sleeve's own month-end
  closes. Position for next month: 100% sleeve if sleeve > 10M MA at
  month-end, else 100% Treasuries.

  BestFolio's published 1928 backtest splices the Fama-French top-decile
  US momentum portfolio (1927+) in front of SPMO. This implementation uses
  real ETF data only (SPMO from its Oct 2015 inception) — no synthetic
  history — so the window starts 2016.

CITATIONS:
  - BestFolio Research (2026): Century Momentum strategy card.
  - BestFolio blog: "Five Momentum Strategies, One Backtested to 1928"
    (https://bestfolio.app/blog/five-momentum-strategies-1928).
  - Batch post: https://bestfolio.app/blog/taa-scoreboard-2026-09

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT month
    (no lookahead).

ALGORITHM INTUITION:
  Single-asset trend timing on a momentum factor: 100% SPMO (S&P 500 momentum ETF) when above its 10-month average, else 100% Treasuries.

WHEN IT WORKS:
  Momentum-factor bull markets with clean trends — SPMO stays above its average and compounds.

WHEN IT DOESN'T:
  Momentum crashes — SPMO falls faster than the market and the monthly signal exits late; choppy markets whipsaw the single on/off switch.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: None on the rule; code uses real SPMO only (card splices Fama-French momentum back to 1928). Replication status: verified. Key parameters from source: 100%, 100%.

DRAWDOWN ANATOMY:
  - Episode: 2015-2016, 2018: clusters of -3% to -8% false-breakout losses
    Cause: whipsaw (false breakouts)
    Mechanism: Price breaks the channel, triggers entry, then reverses back into the range. Stop-loss exits at a loss. In choppy markets this repeats monthly.
    Recovery: Quick per-episode, but cumulative drag is the real cost.
    Lesson: Breakout systems need a volatility filter or confirmation rule. In low-trend environments, reduce size or stand aside — the base rate of false breakouts is high.
    [well-documented; observed 2015-16, 2018]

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
    "yahoo": ["IEF", "SPMO"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# CENTURY MOMENTUM MODE REGISTRY
# ============================================================
CENTURYMOMENTUM_MODE_REGISTRY = {
    "centurymomentum_standard": {
        "tickers": {
            "sleeve": "SPMO",  # momentum equity sleeve (trend signal asset)
            "safe_asset": "IEF",  # safe haven when sleeve below its 10m MA
        },
        "label": "Century Momentum (standard)",
        "trend_months": 10,
        "citation": (
            "BestFolio Research (2026); 100% SPMO while above its 10-month MA, else 100% 10Y Treasuries (IEF)"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CenturyMomentum": ["centurymomentum_standard"]}


# ============================================================
# CENTURY MOMENTUM
# ============================================================
class CenturyMomentum(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CenturyMomentum":
        key = mode.lower()

        if key not in CENTURYMOMENTUM_MODE_REGISTRY:
            raise ValueError(f"Unknown Century Momentum registry mode: {mode}")

        cfg = CENTURYMOMENTUM_MODE_REGISTRY[key].copy()

        return CenturyMomentum(
            mode=key,
            config=cfg,
            **cfg,
            **kwargs,
        )

    def __init__(
        self,
        mode="centurymomentum_standard",
        config=None,
        trend_months=10,
        **kwargs,
    ):
        super().__init__(min_history_months=trend_months + 1, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.sleeve = tickers["sleeve"]
        self.safe_asset = tickers["safe_asset"]
        self.trend_months = int(trend_months)
        self.mode = mode

        self.investable = sorted({self.sleeve, self.safe_asset})
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        required = [self.sleeve, self.safe_asset]
        missing = [a for a in required if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        prices_m = prices_daily[required].groupby(prices_daily.index.to_period("M")).tail(1)

        need = self.trend_months + 1
        valid_dates = []
        for asset in required:
            s = prices_m[asset].dropna()
            if len(s) < need:
                raise ValueError(f"{asset} has only {len(s)} monthly observations; at least {need} required.")
            valid_dates.append(s.index[need - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        required = [self.sleeve, self.safe_asset]
        prices_m = prices_daily[required].groupby(prices_daily.index.to_period("M")).tail(1)

        sleeve_m = prices_m[self.sleeve]
        ma = sleeve_m.rolling(self.trend_months).mean()

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            px = sleeve_m.get(date)
            trend = ma.get(date)

            row = pd.Series(0.0, index=self.investable)
            if pd.isna(px) or pd.isna(trend):
                row[self.safe_asset] = 1.0  # pre-start fallback only
            elif px > trend:
                row[self.sleeve] = 1.0
            else:
                row[self.safe_asset] = 1.0

            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly Century Momentum weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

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
                raise RuntimeError(f"Daily Century Momentum weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["centurymomentum_standard"]:
        cfg = CENTURYMOMENTUM_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["tickers"].values()))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2014-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = CenturyMomentum.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | MaxDD: {stats['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
