#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Golden Cross rotation — 50-day / 200-day moving-average crossover stock system.

SOURCE:
  - Paper/site: practitioner literature (no single canonical paper). The
    golden cross (50d MA crossing above 200d MA) is the standard long-term
    trend-following signal documented across technical-analysis literature
    (Murphy, "Technical Analysis of the Financial Markets", 1999; Siegel's
    survey of trend signals). This file implements the classic single-stock
    rotation: hold S&P 500 members while their 50d MA exceeds their 200d MA.
  - Replication status: ORIGINAL RESEARCH / community spec — a faithful
    implementation of the textbook rule, not a replication of a specific
    published backtest. No published composite number is claimed.
  - What we implemented: monthly check on the S&P 500 point-in-time
    membership (data.investable_universe.members_on). At each month-end, a
    member is held iff its 50-day MA > 200-day MA (both computed on daily
    closes, no lookahead). Equal-weight all qualifying members. Months with
    zero qualifiers -> 100% BIL.
  - Validation (re-measured 2026-10-15 after #102 _recalculate lookahead fix):
    ours 12.23%/0.70/-56.07%, avg 200 names
    (1995-10-31->2026-10-09). No published composite backtest; numbers
    stand alone. See data/goldencross_validation.csv.
  - Our deviations: textbook rule has no cap on names and no stop; we hold
    all qualifiers equal-weighted (can be 300+ names in bull markets —
    effectively an index tilt, documented).

ALGORITHM INTUITION:
  The 200-day MA is the long-term trend; the 50-day MA is the intermediate
  trend. When the intermediate trend crosses above the long-term trend, the
  stock has repaired its damage and re-entered a structural uptrend — the
  "golden cross". Holding only stocks above their golden cross keeps the
  portfolio in the market's healthy cohort and steps aside from stocks in
  structural decline. It's Minervini's template stripped to its single most
  famous condition.

WHEN IT WORKS:
  Long grinding bull markets where most members sit above their 200d MAs
  (2013-2019, 2021): the screen holds nearly the whole index and matches
  it, while cutting the worst structural decliners.
  [inferred from strategy type]

WHEN IT DOESN'T:
  Whipsaw markets: MAs lag, so the screen sells after the damage and
  re-buys after the repair — classic trend-following whipsaw at the single-
  stock level. Fast crashes (2020): the 200d MA is far below price, so the
  screen stays fully invested into the crash and only exits months later.
  [inferred from strategy type]

PAPER-UNIQUE ITEMS:
  - Pure textbook rule: 50d > 200d, nothing else (no RS, no 52wk, no volume).
  - PIT membership (no survivorship bias); price panel shared with
    strategy_stockmom.py / strategy_minervini.py.
  - BIL cash slot from data/taa_prices.csv.

DRAWDOWN ANATOMY:
  - Episode: 2020 COVID crash (expected): screen held ~all members into
    March (50d > 200d for nearly everything pre-crash), then rotated to
    BIL progressively as MAs crossed down — late exit, late re-entry.
    Cause: MA lag on a V-shaped shock.
    Mechanism: 200d MA is a slow filter; it cannot react to a 30-day crash.
    Recovery: re-qualified through mid/late 2020 as MAs repaired.
    Lesson: golden-cross screens are not crash protection; they are
    bear-market avoidance (they miss the first 20-30% of any fast drop).
    [inferred — update with observed after validation]
  - Episode: 2022 bear market (expected): progressive exit as breadth
    deteriorated; heavy BIL by late 2022.
    [inferred — update with observed after validation]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "goldencross")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/goldencross_validation.csv (written by __main__)
  - Plots: plots/ (dashboard PNGs)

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

from algo import Algo
from data.ensure_cache import ensure_cache
from data.investable_universe import members_on
from result import AlgoResult
from taa_common.loaders import main_plus_pit_panel

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_pit_prices.parquet", "sp500_prices.parquet"],
    "csv": ["goldencross_validation.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
MAIN_PANEL = os.path.join(DATA, "sp500_prices.parquet")
PIT_PANEL = os.path.join(DATA, "sp500_pit_prices.parquet")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

# ============================================================
# GOLDEN CROSS MODE REGISTRY
# ============================================================
GOLDENCROSS_MODE_REGISTRY = {
    "goldencross_50_200": {
        "label": "Golden Cross 50/200 (SP500 PIT, monthly, EW)",
        "tickers": {"cash": "BIL"},
        "index": "sp500",
        "fast": 50,
        "slow": 200,
        "citation": (
            "Textbook golden cross (Murphy 1999): hold S&P 500 PIT members "
            "with 50d MA > 200d MA, equal-weight, monthly check, BIL when "
            "none qualify."
        ),
    },
}

MODE_REGISTRY = GOLDENCROSS_MODE_REGISTRY


def load_stock_panel():
    return main_plus_pit_panel(ensure_cache("sp500_prices.parquet"), ensure_cache("sp500_pit_prices.parquet"))


class GoldenCross(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "GoldenCross":
        key = mode.lower()
        if key not in GOLDENCROSS_MODE_REGISTRY:
            raise ValueError(f"Unknown GoldenCross mode: {mode}")
        cfg = GOLDENCROSS_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return GoldenCross(
            tickers=tickers,
            mode=key,
            index=kwargs.pop("index", cfg.get("index", "sp500")),
            fast=kwargs.pop("fast", cfg.get("fast", 50)),
            slow=kwargs.pop("slow", cfg.get("slow", 200)),
            **kwargs,
        )

    def __init__(self, tickers, mode="goldencross_50_200", index="sp500", fast=50, slow=200, **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.index = index
        self.fast = fast
        self.slow = slow
        self.cash = self.tickers["cash"]
        self.investable = []
        self._picks = {}

    def _compute_monthly_weights(self, px_daily):
        months = (
            px_daily[px_daily.notna().any(axis=1)]
            .groupby(px_daily[px_daily.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .index
        )  # last tradable day of each month (signal dates must be trading days)
        ma_f = px_daily.rolling(self.fast).mean()
        ma_s = px_daily.rolling(self.slow).mean()

        all_tickers = sorted(set(px_daily.columns) - {self.cash})
        cols = all_tickers + [self.cash]
        B = pd.DataFrame(0.0, index=months, columns=cols)
        self.investable = cols

        first_valid = ma_s.dropna(how="all").index.min()
        for rdate in months:
            if rdate < first_valid:
                continue
            try:
                members = set(members_on(self.index, rdate.date().isoformat()))
            except FileNotFoundError as e:
                raise RuntimeError(str(e)) from e
            d = px_daily.index[px_daily.index <= rdate].max()
            mf, ms = ma_f.loc[d], ma_s.loc[d]
            qual = [
                t
                for t in members
                if t in px_daily.columns
                and np.isfinite(mf.get(t, np.nan))
                and np.isfinite(ms.get(t, np.nan))
                and mf[t] > ms[t]
            ]
            self._picks[rdate] = qual
            if qual:
                w = 1.0 / len(qual)
                for t in qual:
                    B.loc[rdate, t] = w
            else:
                B.loc[rdate, self.cash] = 1.0

        first_r = next((d for d in months if d in self._picks and d >= first_valid), None)
        if first_r is None:
            return B
        rvalid = [d for d in months if d >= first_r]
        B = B.loc[rvalid].reindex(months).ffill().fillna(0.0)
        sums = B.sum(axis=1)
        active = sums > 1e-12
        bad = active & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"GoldenCross weights do not sum to 1.0. First bad: {B.index[bad][0]}")
        return B

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        panel = prices_daily if prices_daily is not None else load_stock_panel()
        B_m = self._compute_monthly_weights(panel)
        bil_d = (
            prices_daily[self.cash].astype(float)
            if prices_daily is not None
            else pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True)[self.cash].astype(float)
        )
        px = panel.copy()
        px[self.cash] = bil_d
        start = B_m[B_m.sum(axis=1) > 1e-12].index.min()
        px = px.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        keep = [c for c in self.investable if c in px.columns]
        X_d, B_m = X_d[keep], B_m[keep]
        B_d = B_m.reindex(px.index).ffill().fillna(0.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(None)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    for mode in GOLDENCROSS_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = GoldenCross.from_registry(mode)
            res = algo.run(None)
            s = compute_stats(res.equity)
            n_picks = np.mean([len(v) for v in algo._picks.values()]) if algo._picks else 0
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  avg names {n_picks:.1f}  "
                f"({s['Start']} -> {s['End']})"
            )
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "avg_names": n_picks,
                    "start": str(s["Start"]),
                    "end": str(s["End"]),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "error": str(e)})
    out_path = os.path.join(DATA, "goldencross_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
