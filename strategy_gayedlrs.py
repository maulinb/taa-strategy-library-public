#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Gayed-Bilello LRS "Leverage for the Long Run" (Gayed & Bilello 2016).

SOURCE:
  - Paper: Michael A. Gayed & Charlie Bilello (2016), "Leverage for the
    Long Run" (PDF bundled in the repo below).
  - Implementation spec: https://github.com/whiplash9102/
    Long-run-signal-LRS-strategy (README; repo builds a backtesting
    engine around the paper).
  - Replication status: FAITHFUL PORT of the repo's fixed-rule core:
    a long-term moving average gates leveraged-ETF exposure — LONG the
    leveraged ETF when its price is above its 200-day SMA, otherwise
    rotate to cash (T-bills). The repo's documented extension (per-ETF
    signaling: each ETF's own price vs its own MA, rather than the
    paper's universal SPY signal) is what we implement.
  - What we implemented: At each month-end, if the leveraged ETF's
    close > its 200-day SMA of daily closes -> 100% leveraged ETF next
    month; else 100% BIL. Modes: gayedlrs_sso (SSO = 2x S&P 500),
    gayedlrs_qqq (QLD = 2x Nasdaq-100).
  - Validation (repo README, Phase 1): the timing rule cuts MaxDD
    roughly in half vs buy-and-hold while keeping most CAGR; their
    TQQQ (3x) + EMA200 example: ~33% CAGR, MaxDD 82% -> 58%.
  - Our deviations: (a) monthly month-end signals / next-open
    execution vs the repo's daily engine (library convention);
    (b) SMA200 fixed (repo also tests EMA 180-210; SMA200 is the
    paper's canonical filter); (c) 2x ETFs (SSO/QLD) rather than 3x
    TQQQ — a deliberately less extreme execution mapping; (d) no
    transaction costs modeled (repo config supports them; library
    convention is frictionless).

ALGORITHM INTUITION:
  Leveraged ETFs compound beautifully in smooth uptrends and decay
  viciously in choppy drawdowns (volatility drag scales with leverage
  squared). A slow 200-day trend filter keeps the leverage deployed
  only when the primary trend is up and parks in T-bills when it
  breaks — harvesting the leveraged upside while sidestepping the
  leveraged drawdown. The filter is slow on purpose: it must survive
  noise without whipsawing the 2x exposure.

WHEN IT WORKS:
  Long grinding bull markets with shallow pullbacks (2012-2019,
  2023-2024): the filter stays long for years and the 2x compounds.
  Works in protracted bears (2008, 2022): exits within weeks-to-months
  of the break and avoids the leveraged drawdown that destroys
  buy-and-hold leveraged ETFs.

WHEN IT DOESN'T:
  Whipsaw regimes (2010-2011, 2015-2016, 2018 Q4): the 200-day SMA
  lags — it sells after the drop and re-buys after the recovery,
  paying the whipsaw on 2x notional. Fast V-crashes (2020): a 200-day
  MA cannot exit a 30-day -30% fall in time; the 2x takes most of the
  hit before the filter fires.

PAPER-UNIQUE ITEMS:
  - Per-ETF signaling (the repo's extension over the paper): SSO is
    gated by SSO's own 200d SMA, QLD by QLD's — not by a universal
    SPY signal.
  - Execution mapping is pure 2x (SSO/QLD) with a binary 100%/0%
    switch; no partial exposure, no 3x.
  - Risk-off leg is BIL (T-bills), matching the paper's cash parking.

DRAWDOWN ANATOMY:
  - Episode: 2011 debt-ceiling whipsaw (OBSERVED, gayedlrs_sso):
    MaxDD -33.16% troughing 2011-08-10 — the strategy's worst drawdown.
    The 200d SMA exited SSO late into the summer-2011 fall and
    re-entered into the chop, paying the whipsaw on 2x notional.
    [observed 2026-10-14]
  - Episode: 2020 COVID crash (OBSERVED, gayedlrs_qqq): MaxDD -51.72%
    troughing 2020-03-20. The 200d SMA could not exit a 33-day crash
    on 2x Nasdaq notional — held QLD through most of the fall, the
    textbook slow-MA failure the paper's critics predict.
    [observed 2026-10-14]
  - Episode: 2008 GFC (OBSERVED): gayedlrs_sso +1.8% calendar-2008
    (filter fired early, parked in BIL — the intended behavior);
    gayedlrs_qqq -34.4% calendar-2008 — QLD's 200d SMA broke months
    after SSO's because 2x leverage left price far above its own MA
    at the top, so most of the leveraged drawdown happened before the
    exit. Per-ETF signaling is not uniformly safer than a universal
    SPY signal. [observed 2026-10-14]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "gayedlrs")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/gayedlrs_validation.csv (written by __main__)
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
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "QLD", "SSO"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["gayedlrs_validation.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

MA_WINDOW = 200  # 200-day SMA regime filter (paper's canonical filter)

# ============================================================
# GAYED-BILELLO LRS MODE REGISTRY
# ============================================================
GAYEDLRS_MODE_REGISTRY = {
    "gayedlrs_sso": {
        "tickers": {"lev": "SSO", "cash": "BIL"},
        "label": "LRS on SSO (2x S&P 500): long SSO > 200d SMA else BIL",
        "citation": (
            "Gayed & Bilello (2016) 'Leverage for the Long Run' via "
            "whiplash9102/Long-run-signal-LRS-strategy: per-ETF "
            "signal — SSO close vs its own 200-day SMA gates 2x "
            "S&P 500 exposure; T-bills below."
        ),
    },
    "gayedlrs_qqq": {
        "tickers": {"lev": "QLD", "cash": "BIL"},
        "label": "LRS on QLD (2x Nasdaq-100): long QLD > 200d SMA else BIL",
        "citation": (
            "Same LRS rule on QLD (2x Nasdaq-100): QLD close vs its "
            "own 200-day SMA; BIL below. Higher-beta execution of "
            "the same filter."
        ),
    },
}

MODE_REGISTRY = GAYEDLRS_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"GayedLRS": ["gayedlrs_sso", "gayedlrs_qqq"]}


class GayedLRS(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "GayedLRS":
        key = mode.lower()
        if key not in GAYEDLRS_MODE_REGISTRY:
            raise ValueError(f"Unknown GayedLRS mode: {key}")
        cfg = GAYEDLRS_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return GayedLRS(tickers=tickers, mode=key, **kwargs)

    def __init__(self, tickers, mode="gayedlrs_sso", **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.lev = self.tickers["lev"]
        self.cash = self.tickers["cash"]
        self.investable = []

    def _load_prices(self):
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).astype(float)
        px = px.sort_index()
        # Trading-days-only: drop weekend rows the panel carries.
        px = px[px.index.weekday < 5]
        needed = [self.lev, self.cash]
        missing = [t for t in needed if t not in px.columns]
        if missing:
            raise ValueError(f"taa_prices.csv missing: {missing}")
        return px[needed]

    def _compute_monthly_weights(self, px_daily):
        lev = px_daily[self.lev].dropna()
        sma200 = lev.rolling(MA_WINDOW).mean().reindex(px_daily.index)

        months = (
            px_daily[px_daily.notna().any(axis=1)]
            .index.to_series()
            .groupby(px_daily[px_daily.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .index
        )
        cols = [self.lev, self.cash]
        B = pd.DataFrame(0.0, index=months, columns=cols)
        self.investable = cols

        first_valid = sma200.dropna().index.min()
        if pd.isna(first_valid):
            return B

        for rdate in months:
            if rdate < first_valid:
                continue
            # Last daily observation on or before month-end (no lookahead).
            d = px_daily.index[px_daily.index <= rdate].max()
            if pd.isna(d):
                continue
            s = lev.loc[d] if d in lev.index else np.nan
            m = sma200.loc[d]
            if not (np.isfinite(s) and np.isfinite(m)):
                continue
            if s > m:
                B.loc[rdate, self.lev] = 1.0
            else:
                B.loc[rdate, self.cash] = 1.0

        # Trim pre-history: no weights before first valid signal.
        active = B.sum(axis=1) > 1e-12
        if not active.any():
            return B
        first_r = B.index[active][0]
        B = B.loc[first_r:].reindex(months).ffill().fillna(0.0)

        sums = B.sum(axis=1)
        bad = active.reindex(months).fillna(False) & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"GayedLRS weights do not sum to 1.0. First bad: {B.index[bad][0]}")
        return B

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily if prices_daily is not None else self._load_prices()
        B_m = self._compute_monthly_weights(px)
        start = B_m[B_m.sum(axis=1) > 1e-12].index.min()
        px = px.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        keep = [c for c in self.investable if c in px.columns]
        X_d, B_m = X_d[keep], B_m[keep]
        # Convention A: B_d[t] = weights decided at close t (no lookahead);
        # the runner's B.shift(1) applies the one-day execution lag.
        B_d = B_m.reindex(px.index).ffill().fillna(0.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    for mode in GAYEDLRS_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = GayedLRS.from_registry(mode)
            res = algo.run(None)
            s = compute_stats((1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod())
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  "
                f"({s['Start']} -> {s['End']})"
            )
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "start": str(s["Start"]),
                    "end": str(s["End"]),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "error": str(e)})
    out_path = os.path.join(DATA, "gayedlrs_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
