#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Oct  9 2026

@author: maulin

JPMORGAN EFFICIENTE INDEX — AllocateSmartly bottom-up batch
---------------------------------------------------------------
Mean-variance optimization on a broad multi-asset universe with a
short 6-month lookback — "a momentum strategy in disguise." Maximizes
expected return subject to a 10% volatility cap and asset/class
constraints.

Rules (AllocateSmartly's public specification — FULLY SPECIFIED):
  At the close on the last trading day of month M, using the prior
  126 trading days of total-return data:
    Find the long-only, unlevered portfolio with the highest expected
    (126-day mean) return such that annualized realized volatility
    <= 10%, subject to per-ETF min/max and per-class max constraints
    (table below).
    Drop any allocation < 2% and redistribute proportionally.
  Hold until the final trading day of month M+1. Rebalance monthly.

  Constraints:
    Developed Equities (max 50%): SPY 0-20%, IWM 0-10%, EFA 0-20%
    US Fixed Income   (max 50%): TLT 0-20%, LQD 0-20%, HYG 0-20%
    Emerging Markets  (max 25%): EEM 0-20%, EMB 0-20%
    Alternatives      (max 25%): GSG 0-10%, GLD 0-10%, IYR 0-20%
    Defensive         (max 50%): TIP 0-50%, SHV 0-50%

CITATIONS:
  - AllocateSmartly, "Testing the Efficiente Index":
    https://allocatesmartly.com/testing-efficiente-index/
    (rules above; 1989 backtest, net of costs; "reducing peak
    drawdowns in the 60/40 benchmark by more than half")
  - J.P. Morgan Efficiente Index strategy guide (SEC filing).
  - Constraint table per https://portfoliooptimizer.io/blog/replicating-the-jp-morgan-efficiente-index/

NOTES:
  - AllocateSmartly notes the published description is "a little
    light on details" and they may be "a little off at the
    periphery." Two known deviations from the original: (a) they
    ignore the 5%-multiple weight requirement; (b) they drop <2%
    allocations (we do both).
  - Month-end signals apply to the following month (no lookahead).
  - No weights are emitted before 126 trading days of history exist.

ASSUMPTIONS (flagged):
  - A1: defensive cash leg = SHV (constraint table names SGOV, which
    starts 2020; SHV is the long-history equivalent).
  - A2: expected return = 126-day mean daily total return, annualized;
    covariance = 126-day daily sample covariance, annualized.
  - A3: real-ticker start ~2008 (SHV/GSG constraints) vs AS 1989
    backtest (index data).

SOURCE:
  - Paper/site: J.P. Morgan Efficiente Index strategy guide (SEC
    filing); replication spec via AllocateSmartly, "Testing the
    Efficiente Index" (allocatesmartly.com).
  - Status: labeled reconstruction — AllocateSmartly notes the
    published description is "a little light on details" and they may
    be "a little off at the periphery."
  - What we implemented: monthly MVO — max 126-day mean return s.t.
    annualized vol <= 10%, long-only, per-ETF and per-class caps
    (table in header); drop <2% allocations, redistribute.
  - Deviations: 5%-multiple weight requirement ignored (per AS); SHV
    stands in for SGOV (A1); expected return = 126d mean, covariance =
    126d sample covariance (A2).
  - Validation: none on file vs AS 1989 backtest [needs review].

ALGORITHM INTUITION:
  Mean-variance optimization on a short 6-month lookback — "a momentum
  strategy in disguise." With only 126 days of history, the max-return
  leg of the optimizer chases whatever asset class has been hot, while
  the 10% vol cap and class constraints keep it diversified. Monthly
  re-optimization rotates the book as leadership changes.

WHEN IT WORKS:
  Trending multi-asset regimes where 6-month winners keep winning for
  another month; the vol cap keeps equity-heavy phases in check.

WHEN IT DOESN'T:
  Sharp reversals (the optimizer loads up on what just crashed);
  optimizer instability — small input changes reshuffle weights
  (mitigated by the 2% drop rule and caps).

PAPER-UNIQUE ITEMS:
  126-trading-day estimation window; 10% annualized vol cap as the
  binding constraint (not a vol target); per-CLASS max constraints
  (eq/fi 50%, em/alt 25%, def 50%) on top of per-ETF caps; sub-2%
  allocations dropped and redistributed.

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
from scipy.optimize import minimize

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "EEM",
        "EFA",
        "EMB",
        "GLD",
        "GSG",
        "HYG",
        "IWM",
        "IYR",
        "LQD",
        "SHV",
        "SPY",
        "TIP",
        "TLT",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# EFFICIENTE MODE REGISTRY
# ============================================================
EFFICIENTE_MODE_REGISTRY = {
    "efficiente_standard": {
        "label": "Efficiente Index (JPM, standard)",
        "tickers": {
            "us_large": "SPY",
            "us_small": "IWM",
            "dev_intl": "EFA",
            "treas_long": "TLT",
            "corp_ig": "LQD",
            "corp_hy": "HYG",
            "em_equity": "EEM",
            "em_bond": "EMB",
            "commodity": "GSG",
            "gold": "GLD",
            "reit": "IYR",
            "tips": "TIP",
            "cash": "SHV",
        },
        "universe": ["SPY", "IWM", "EFA", "TLT", "LQD", "HYG", "EEM", "EMB", "GSG", "GLD", "IYR", "TIP", "SHV"],
        "max_w": {
            "us_large": 0.20,
            "us_small": 0.10,
            "dev_intl": 0.20,
            "treas_long": 0.20,
            "corp_ig": 0.20,
            "corp_hy": 0.20,
            "em_equity": 0.20,
            "em_bond": 0.20,
            "commodity": 0.10,
            "gold": 0.10,
            "reit": 0.20,
            "tips": 0.50,
            "cash": 0.50,
        },
        "class_max": {
            "us_large": 0.50,
            "us_small": 0.50,
            "dev_intl": 0.50,
            "treas_long": 0.50,
            "corp_ig": 0.50,
            "corp_hy": 0.50,
            "em_equity": 0.25,
            "em_bond": 0.25,
            "commodity": 0.25,
            "gold": 0.25,
            "reit": 0.25,
            "tips": 0.50,
            "cash": 0.50,
        },
        "class_of": {
            "us_large": "eq",
            "us_small": "eq",
            "dev_intl": "eq",
            "treas_long": "fi",
            "corp_ig": "fi",
            "corp_hy": "fi",
            "em_equity": "em",
            "em_bond": "em",
            "commodity": "alt",
            "gold": "alt",
            "reit": "alt",
            "tips": "def",
            "cash": "def",
        },
        "lookback_days": 126,
        "vol_cap": 0.10,
        "min_weight": 0.02,
        "citation": (
            "JPM Efficiente via AllocateSmartly: monthly MVO max "
            "126d mean return, vol<=10%, per-ETF/class caps, drop <2%; "
            "13-ETF universe"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"Efficiente": ["efficiente_standard"]}


# ============================================================
# EFFICIENTE
# ============================================================
class Efficiente(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Efficiente":
        key = mode.lower()

        if key not in EFFICIENTE_MODE_REGISTRY:
            raise ValueError(f"Unknown Efficiente registry mode: {mode}")

        cfg = EFFICIENTE_MODE_REGISTRY[key].copy()

        return Efficiente(
            mode=key,
            config=cfg,
            **cfg,
            **kwargs,
        )

    def __init__(
        self,
        universe,
        lookback_days=126,
        vol_cap=0.10,
        min_weight=0.02,
        mode="efficiente_standard",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=8, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        # Constraint dicts are role-keyed; resolve to tickers.
        self.max_w = {tickers[role]: v for role, v in kwargs.pop("max_w", {}).items()}
        self.class_max = {tickers[role]: v for role, v in kwargs.pop("class_max", {}).items()}
        self.class_of = {tickers[role]: v for role, v in kwargs.pop("class_of", {}).items()}
        self.cash = tickers["cash"]  # optimizer fallback asset

        self.universe = list(universe)
        self.lookback_days = int(lookback_days)
        self.vol_cap = float(vol_cap)
        self.min_weight = float(min_weight)
        self.mode = mode

        self.all_assets = self.universe
        self.investable = sorted(set(self.all_assets))
        self._start_date = None

    # --------------------------------------------------------
    # MONTHLY MVO
    # --------------------------------------------------------
    def _mvo_weights(self, rets_126: pd.DataFrame) -> pd.Series:
        """Max 126d mean return s.t. vol<=cap, long-only, caps."""
        assets = self.universe
        mu = rets_126[assets].mean().values * 252
        cov = rets_126[assets].cov().values * 252
        n = len(assets)

        # class index sets
        classes = {}
        for a in assets:
            classes.setdefault(self.class_of[a], []).append(assets.index(a))

        def neg_ret(w):
            return -float(w @ mu)

        cons = [{"type": "eq", "fun": lambda w: np.sum(w) - 1.0}]
        # volatility cap
        cons.append({"type": "ineq", "fun": lambda w: self.vol_cap**2 - float(w @ cov @ w)})
        # class max constraints
        for _cname, idxs in classes.items():
            cmax = self.class_max[assets[idxs[0]]]
            cons.append({"type": "ineq", "fun": lambda w, idxs=idxs, cmax=cmax: cmax - float(np.sum(w[idxs]))})

        bounds = [(0.0, self.max_w[a]) for a in assets]
        w0 = np.ones(n) / n

        res = minimize(
            neg_ret, w0, method="SLSQP", bounds=bounds, constraints=cons, options={"maxiter": 500, "ftol": 1e-9}
        )
        if not res.success:
            # Fallback: lowest-vol feasible (all defensive)
            w = np.zeros(n)
            w[assets.index(self.cash)] = 1.0
            return pd.Series(w, index=assets)

        w = pd.Series(np.clip(res.x, 0, None), index=assets)
        # Drop <2% and redistribute proportionally
        w[w < self.min_weight] = 0.0
        if w.sum() > 0:
            w = w / w.sum()
        else:
            w[assets.index(self.cash)] = 1.0
        return w

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.all_assets if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        need = self.lookback_days + 21
        valid_dates = []
        for asset in self.all_assets:
            s = prices_daily[asset].dropna()
            if len(s) < need:
                raise ValueError(f"{asset} has only {len(s)} daily observations; roughly {need} required.")
            valid_dates.append(s.index[need - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.all_assets]
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)
        rets_d = px.pct_change(fill_method=None)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            hist = rets_d.loc[:date].tail(self.lookback_days)
            if len(hist) < self.lookback_days:
                # Insufficient history: no position (warmup).
                continue
            w = self._mvo_weights(hist.dropna(axis=1, how="all"))
            for a in self.universe:
                B.loc[date, a] = w.get(a, 0.0)

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-6)
        if bad.any():
            raise RuntimeError(f"Monthly Efficiente weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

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

        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-6)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily Efficiente weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["efficiente_standard"]:
        cfg = EFFICIENTE_MODE_REGISTRY[mode]

        print(f"\n>>> Running: {mode}")
        prices = yf.download(cfg["universe"], start="2007-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = Efficiente.from_registry(mode)
        res = algo.run(prices)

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
