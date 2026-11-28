#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dividend growth streak — buy S&P 500 dividend growers.

SOURCE:
  - Paper/site: practitioner literature; the canonical tradable version is
    the S&P 500 Dividend Aristocrats (S&P Dow Jones Indices, >=25 years of
    consecutive increases). This file implements a looser >=10-year streak
    screen on the full S&P 500 point-in-time membership.
  - Replication status: ORIGINAL RESEARCH / community spec — the >=10-year
    cutoff is our choice (Aristocrats use 25; 10 widens the portfolio).
    No published composite backtest is replicated.
  - What we implemented: annual January rebalance. At each year-end, a
    stock qualifies iff (a) it was an S&P 500 member on Dec 31
    (data.investable_universe.members_on — PIT), and (b) its trailing
    streak of consecutive calendar years with non-decreasing split-adjusted
    annual DPS is >= 10 (data/divstreak_cache.csv, built by
    data/build_divstreak_cache.py from FMP stable/dividends; registered in
    data/ensure_cache.py so it builds on demand). Equal-weight qualifiers,
    held 12 months. A flat year does NOT break the streak (non-decreasing,
    not strictly increasing — documented choice); a cut or omission resets
    to 0.
  - Our deviations: 10-year cutoff (not Aristocrats' 25); January rebalance
    (not S&P's Jan/Jul); no liquidity/market-cap screens beyond membership.
  - Validation: ours 11.11%/0.72/-44.18%, avg 131.6 names
    (pre-2026-10-12 main-shift fix; re-measured 2026-10-12 on
    1996-01-31->2026-10-09: 11.00%/0.72/-42.79% unshifted (lookahead) ->
    10.96%/0.72/-43.11% shifted (runner convention), avg 139.7 names.
    BIL leg sourced from yfinance; taa_prices.csv was mid-rebuild.)
    (1996-01-31->2026-10-09). See data/divstreak_validation.csv.

ALGORITHM INTUITION:
  A decade of consecutive dividend increases is a revealed-preference
  signal: management teams only raise through recessions when cash flows
  are genuinely durable. The screen buys shareholder-friendly compounders
  (JNJ, PG, KO archetypes) and structurally avoids unprofitable growers,
  leveraged cyclicals, and cutters. It's a quality factor expressed through
  the dividend record instead of accounting ratios.

WHEN IT WORKS:
  Late-cycle and defensive rotations when the market pays for earnings
  durability (2018, 2022): growers hold up while unprofitable growth
  collapses. Compounding regimes where reinvested dividends dominate
  total return.
  [inferred from strategy type]

WHEN IT DOESN'T:
  Growth bubbles (1999, 2020-21): the screen owns none of the leadership
  and lags badly. Dividend traps: a long streak can persist into distress
  (the cut hasn't happened yet at rebalance) — the screen holds the name
  through the cut year. Rate-driven value rotations can leave it
  over-concentrated in staples/utilities.
  [inferred from strategy type]

PAPER-UNIQUE ITEMS:
  - PIT membership + FMP dividend history (split-adjusted DPS so splits
    never fake-break a streak).
  - Non-decreasing (not strictly increasing) streak definition — documented.
  - January rebalance on prior year-end streaks (no lookahead: the year's
    final dividend is known by Dec 31).
  - Equal-weight; no cap on names.

DRAWDOWN ANATOMY:
  - Episode: 2008-09 financials (expected): several long-streak financials
    (BAC, C, GE) cut dividends; the screen held them through the cut year
    because the streak was intact at the prior year-end.
    Cause: lookback-based screen can't foresee cuts.
    Mechanism: annual rebalance + streak defined on realized history.
    Recovery: cutters drop out at the next January rebalance.
    Lesson: dividend streaks are backward-looking quality; pair with a
    forward screen (payout ratio) if the drawdown proves large.
    [inferred — update with observed after validation]
  - Episode: observed episodes appended after the validation run.
    [to be observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "divstreak")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/divstreak_validation.csv (written by __main__)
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

# Explicit data sources: only yahoo/fmp names reach the price loader.
# BIL is the cash leg; the equity universe is dynamic (PIT S&P 500).
DATA_SOURCES = {
    "yahoo": ["BIL"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_prices.parquet", "sp500_pit_prices.parquet"],
    "csv": ["divstreak_cache.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
MAIN_PANEL = os.path.join(DATA, "sp500_prices.parquet")
PIT_PANEL = os.path.join(DATA, "sp500_pit_prices.parquet")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

# ============================================================
# DIVIDEND STREAK MODE REGISTRY
# ============================================================
DIVSTREAK_MODE_REGISTRY = {
    "divstreak_10y": {
        "label": "Dividend growth streak >=10y (SP500 PIT, annual Jan, EW)",
        "tickers": {"cash": "BIL"},
        "index": "sp500",
        "min_streak": 10,
        "rebalance_month": 1,
        "citation": (
            "Dividend-grower screen (>=10 consecutive years of "
            "non-decreasing split-adjusted annual DPS, FMP "
            "stable/dividends), S&P 500 PIT membership, equal-weight, "
            "annual January rebalance."
        ),
    },
}

MODE_REGISTRY = DIVSTREAK_MODE_REGISTRY


def load_stock_panel():
    return main_plus_pit_panel(ensure_cache("sp500_prices.parquet"), ensure_cache("sp500_pit_prices.parquet"))


def load_streaks():
    path = ensure_cache("divstreak_cache.csv")
    df = pd.read_csv(path)
    # (symbol, year) -> streak
    return df.set_index(["symbol", "year"])["streak"].to_dict()


class DividendStreak(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DividendStreak":
        key = mode.lower()
        if key not in DIVSTREAK_MODE_REGISTRY:
            raise ValueError(f"Unknown divstreak mode: {mode}")
        cfg = DIVSTREAK_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return DividendStreak(
            tickers=tickers,
            mode=key,
            index=kwargs.pop("index", cfg.get("index", "sp500")),
            min_streak=kwargs.pop("min_streak", cfg.get("min_streak", 10)),
            rebalance_month=kwargs.pop("rebalance_month", cfg.get("rebalance_month", 1)),
            **kwargs,
        )

    def __init__(self, tickers, mode="divstreak_10y", index="sp500", min_streak=10, rebalance_month=1, **kwargs):
        super().__init__(min_history_months=15, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.index = index
        self.min_streak = min_streak
        self.rebalance_month = rebalance_month
        self.cash = self.tickers["cash"]
        self.investable = []
        self._picks = {}

    def _compute_monthly_weights(self, px_daily, streaks):
        months = (
            px_daily[px_daily.notna().any(axis=1)]
            .groupby(px_daily[px_daily.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .index
        )  # last tradable day of each month (signal dates must be trading days)
        all_tickers = sorted(set(px_daily.columns))
        cols = all_tickers + [self.cash]
        # NaN (not 0.0): ffill carries holdings forward between annual
        # rebalances; 0.0 would block ffill. fillna(0.0) at the end for
        # the pre-first-rebalance period.
        B = pd.DataFrame(np.nan, index=months, columns=cols)
        self.investable = cols

        rdates = [d for d in months if d.month == self.rebalance_month]
        # need streaks through prior year-end; cache must cover it
        for rdate in rdates:
            yr = rdate.year - 1
            try:
                members = set(members_on(self.index, rdate.date().isoformat()))
            except FileNotFoundError as e:
                raise RuntimeError(str(e)) from e
            qual = [t for t in members if t in px_daily.columns and streaks.get((t, yr), 0) >= self.min_streak]
            self._picks[rdate] = qual
            # Zero the row first (ffill must not merge old + new holdings)
            B.loc[rdate] = 0.0
            if qual:
                w = 1.0 / len(qual)
                for t in qual:
                    B.loc[rdate, t] = w
            else:
                B.loc[rdate, self.cash] = 1.0

        first_r = next((d for d in rdates if d in self._picks and self._picks[d]), None)
        if first_r is None:
            return B
        rvalid = [d for d in months if d >= first_r]
        B = B.loc[rvalid].reindex(months).ffill().fillna(0.0)
        sums = B.sum(axis=1)
        active = sums > 1e-12
        bad = active & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"DivStreak weights do not sum to 1.0. First bad: {B.index[bad][0]}")
        return B

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        panel = prices_daily if prices_daily is not None else load_stock_panel()
        streaks = load_streaks()
        B_m = self._compute_monthly_weights(panel, streaks)
        bil_d = (
            prices_daily[self.cash].astype(float)
            if prices_daily is not None
            else pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True)[self.cash].astype(float)
        )
        px = panel.copy()
        px[self.cash] = bil_d
        act = B_m[B_m.sum(axis=1) > 1e-12]
        if len(act) == 0:
            raise ValueError("No valid divstreak rebalances — check cache coverage")
        start = act.index.min()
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
    for mode in DIVSTREAK_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = DividendStreak.from_registry(mode)
            res = algo.run(None)
            # Runner convention: B_d carries signal-date weights
            # (Convention A); apply the 1-day execution lag here so the
            # quoted validation numbers match the library run.
            # (res.equity itself uses unshifted B — 1-day lookahead;
            # fixed 2026-10-12.)
            rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
            first = (res.B.abs().sum(axis=1) > 1e-12).idxmax()
            s = compute_stats((1 + rets).cumprod().loc[first:])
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
    out_path = os.path.join(DATA, "divstreak_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
