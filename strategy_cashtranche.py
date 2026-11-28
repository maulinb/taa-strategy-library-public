#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Cash-Deploy Tranches (tactical cash reserve deployment).

SOURCE:
  - Strategy spec: https://github.com/valuecodes/market-simulation-lab
    ("Portfolio Research Lab", MIT) — README feature "Tactical cash
    deployment": "Hold a cash reserve, deploy it into stocks in tranches
    as the market falls from its highs, and drip it back to target once
    the market recovers. Compared against buy-and-hold and a static
    split." The repo's engine (src/portfolio_research_lab/cash_deploy.py)
    plus a Bayesian optimizer over the tranche parameters.
  - Replication status: FAITHFUL PORT of the concept with FIXED,
    DOCUMENTED parameters (the repo optimizes them per-run via Optuna
    walk-forward; we fix them — see defaults below).
  - What we implemented (monthly, month-end): base 80% SPY / 20% BIL
    cash reserve. Each month-end, compute SPY's drawdown from its
    trailing 252-trading-day high; deploy +5% of the reserve into SPY
    per 5% of drawdown (floor(dd/5%) tranches, max 4 = full 20%
    reserve -> 100% equity at -20% from the high). As the market
    recovers, the drawdown shrinks and deployed tranches drip back to
    the 80/20 target automatically.
  - Our deviations: (a) monthly month-end signals / next-open
    execution vs the repo's daily simulation engine (library
    convention); (b) fixed tranche schedule (20% reserve, 5% per 5%
    drawdown) instead of the repo's Bayesian-optimized parameters —
    documented defaults, not fitted; (c) no transaction costs (repo:
    frictionless rebalancing except the trend-timing engine; same
    here).

ALGORITHM INTUITION:
  A standing cash reserve is dry powder with a rule for spending it:
  buy progressively more aggressively the further the market falls
  from its trailing-year high. It is mechanical "buy the dip" —
  averaging down on a schedule instead of on emotion — funded by the
  opportunity cost of holding 20% in T-bills during bull markets. The
  drip-back on recovery re-locks profits into the reserve so the
  powder is dry for the next drawdown. Unlike trend-following, it
  never goes to zero equity; unlike buy-and-hold, it leans into
  declines.

WHEN IT WORKS:
  V-shaped crashes with fast recoveries (2020, 2018 Q4): the reserve
  deploys near the lows and the recovery rally is ridden on up to
  100% equity, then drips back to target. Works in grinding bears
  with sharp snap-backs (2008-09 bottom, 2022 H2): tranches average
  the entry down through the decline.

WHEN IT DOESN'T:
  Secular bull markets (2012-2019, 2023-2024): the 20% reserve is a
  permanent drag — buy-and-hold at 100% equity wins by roughly the
  reserve's opportunity cost every year. Fails in L-shaped
  stagnation: deploys the full reserve into a market that keeps
  grinding sideways-down, then sits at 100% equity with no powder
  left and no recovery to drip back on.

PAPER-UNIQUE ITEMS:
  - Drawdown-from-trailing-252d-high is the ONLY signal — no moving
    averages, no momentum, no valuation.
  - Tranched deployment (5% equity per 5% drawdown) rather than a
    binary all-in at a threshold — averages the dip-buying entry.
  - Symmetric drip-back: recovery automatically rebuilds the reserve;
    no separate exit signal needed.
  - The reserve is a fixed fraction of the portfolio (20%), so the
    strategy is always between 80% and 100% equity — a tilt, not a
    timing system.

DRAWDOWN ANATOMY:
  - Episode: 2008 GFC (OBSERVED): trough 2009-03-09, MaxDD -48.64%.
    Deployed progressively through 2008 (90% equity Jan, 100% by
    Sep-08 at -20% from high), rode 100% equity through the bottom,
    dripped back to 85% by Sep-09. Deeper than static 80/20 (-42.08%)
    because it holds MORE equity at the lows — dip-buying is not
    protection — but recovered on a larger equity base.
    [observed 2026-10-14]
  - Episode: 2020 COVID crash (expected): -30%+ drawdown should have
    deployed the full reserve within weeks; the V-recovery then ran on
    100% equity — the design case, expect outperformance vs static
    80/20 in 2020. [inferred — update with observed]
  - Episode: 2022 bear market (expected): slow grind deployed tranches
    progressively with no V-recovery to reward them — likely trailed
    static 80/20 through 2022, then benefited on the 2023 rebound
    while tranches were still deployed. [inferred — update with
    observed]
  - Full-window (OBSERVED, 1994-01-31 -> 2026-10-14): 9.54%/0.59/
    -48.64% vs static 80/20 9.36%/0.64/-42.08% on the same data.
    The tranche rule earns +18bps/yr of dip-buying premium at the cost
    of a ~6.5pp deeper MaxDD and slightly lower Sharpe — the honest
    price of leaning into declines instead of diversifying across
    them. [observed 2026-10-14]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "cashtranche")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/cashtranche_validation.csv (written by __main__)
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
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["cashtranche_validation.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

# Per-algorithm ticker roles.
_TICKERS = {
    "equity": "SPY",  # stocks the reserve deploys into
    "cash": "BIL",  # the cash reserve (T-bills)
}

BASE_EQUITY = 0.80  # base allocation before any deployment
RESERVE = 0.20  # cash reserve (documented default)
TRANCHE_STEP = 0.05  # +5% equity deployed ...
DD_STEP = 0.05  # ... per 5% drawdown from the trailing high
HIGH_WINDOW = 252  # trailing-high window (trading days)

# ============================================================
# CASH-TRANCHE MODE REGISTRY
# ============================================================
CASHTRANCHE_MODE_REGISTRY = {
    "cashtranche_base": {
        "tickers": _TICKERS,
        "label": "Cash-deploy tranches: 20% reserve, +5% equity per 5% DD",
        "citation": (
            "Hold a 20% BIL cash reserve on an 80% SPY base; "
            "deploy +5% into SPY per 5% drawdown from the trailing "
            "252d high (full reserve at -20%); drip back to 80/20 "
            "as the market recovers. valuecodes/"
            "market-simulation-lab tactical cash deployment, fixed "
            "documented parameters (repo optimizes them)."
        ),
    },
}

MODE_REGISTRY = CASHTRANCHE_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CashTranche": ["cashtranche_base"]}


class CashTranche(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CashTranche":
        key = mode.lower()
        if key not in CASHTRANCHE_MODE_REGISTRY:
            raise ValueError(f"Unknown CashTranche mode: {key}")
        cfg = CASHTRANCHE_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return CashTranche(tickers=tickers, mode=key, **kwargs)

    def __init__(self, tickers, mode="cashtranche_base", **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.equity = self.tickers["equity"]
        self.cash = self.tickers["cash"]
        self.investable = []

    def _load_prices(self):
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).astype(float)
        px = px.sort_index()
        # Trading-days-only: drop weekend rows the panel carries.
        px = px[px.index.weekday < 5]
        needed = [self.equity, self.cash]
        missing = [t for t in needed if t not in px.columns]
        if missing:
            raise ValueError(f"taa_prices.csv missing: {missing}")
        return px[needed]

    def _compute_monthly_weights(self, px_daily):
        eq = px_daily[self.equity].dropna()
        # Trailing 252-trading-day high, strictly no lookahead.
        trail_high = eq.rolling(HIGH_WINDOW).max().reindex(px_daily.index)

        months = (
            px_daily[px_daily.notna().any(axis=1)]
            .index.to_series()
            .groupby(px_daily[px_daily.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .index
        )
        cols = [self.equity, self.cash]
        B = pd.DataFrame(0.0, index=months, columns=cols)
        self.investable = cols

        first_valid = trail_high.dropna().index.min()
        if pd.isna(first_valid):
            return B

        max_tranches = int(round(RESERVE / TRANCHE_STEP))
        for rdate in months:
            if rdate < first_valid:
                continue
            # Last daily observation on or before month-end (no lookahead).
            d = px_daily.index[px_daily.index <= rdate].max()
            if pd.isna(d):
                continue
            try:
                p = eq.loc[d]
            except KeyError:
                continue
            h = trail_high.loc[d]
            if not (np.isfinite(p) and np.isfinite(h) and h > 0):
                continue
            dd = (h - p) / h  # >= 0 by construction
            tranches = int(np.floor(dd / DD_STEP + 1e-9))
            deployed = min(max_tranches, max(0, tranches)) * TRANCHE_STEP
            w_eq = BASE_EQUITY + deployed
            B.loc[rdate, self.equity] = w_eq
            B.loc[rdate, self.cash] = 1.0 - w_eq

        # Trim pre-history: no weights before first valid signal.
        active = B.sum(axis=1) > 1e-12
        if not active.any():
            return B
        first_r = B.index[active][0]
        B = B.loc[first_r:].reindex(months).ffill().fillna(0.0)

        sums = B.sum(axis=1)
        bad = active.reindex(months).fillna(False) & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"CashTranche weights do not sum to 1.0. First bad: {B.index[bad][0]}")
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
    for mode in CASHTRANCHE_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = CashTranche.from_registry(mode)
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
    out_path = os.path.join(DATA, "cashtranche_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
