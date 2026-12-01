#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Jose Blanchet, Lin Chen & Xun Yu Zhou (2022), "Distributionally
    Robust Mean-Variance Portfolio Selection with Wasserstein Distances",
    Management Science 68(9), 6382-6410, DOI 10.1287/mnsc.2021.4155.
    Author PDF: https://www.columbia.edu/~xz2574/download/BCZ-final.pdf
  - Exact core result: Theorem 1, equation (3). Under an order-2
    Wasserstein ambiguity set with squared norm transport cost, the
    distributionally robust mean-variance problem is equivalent to
    minimizing empirical portfolio standard deviation plus
    sqrt(delta)*||w||_p, subject to full investment and a robust
    expected-return floor mu'w >= alpha_bar + sqrt(delta)*||w||_p.
  - This file implements that finite-dimensional theorem for p=2.
    Long-only weights are an additional implementation constraint;
    the paper's unconstrained feasible set is not long-only by default.
    Rolling monthly use is the paper's stated heuristic for a dynamic
    market, not a multi-period theorem.

ALGORITHM INTUITION:
  Estimate the recent return distribution, then choose the portfolio
  that minimizes volatility plus a Wasserstein-induced norm penalty.
  The same penalty tightens the return floor: the estimated portfolio
  return must clear the target by an uncertainty buffer. Larger delta
  makes the solution more conservative and usually more diversified.

WHEN IT WORKS:
  Most useful when sample means/covariances are noisy and the asset
  universe is small relative to the estimation window. The paper
  motivates this with reduced sensitivity to estimation error.

WHEN IT DOESN'T:
  The theorem's inference calibration assumes stationary/ergodic data
  and finite fourth moments. Abrupt regime changes violate the spirit
  of a rolling stationary estimate. A target return that is too high,
  or delta too large, can make the robust target constraint infeasible;
  this implementation fails loudly rather than silently relaxing it.

PAPER-UNIQUE ITEMS:
  - Wasserstein order 2, squared transport cost; p=2 norm and dual
    regularization exactly as Theorem 1, equation (3).
  - Objective is sqrt(w' Cov w) + sqrt(delta)*||w||_2, NOT a
    worst-case mean shift along volatility and NOT covariance inflation.
  - Robust return constraint: mean'w >= alpha_bar + sqrt(delta)*||w||_2.
  - Daily closes are sampled at each month's last available trading day;
    estimation uses 120 trailing monthly simple returns (10 years), matching the paper's rolling estimation horizon. This is
    a practical rolling-horizon adaptation, not the paper's S&P 500
    single-stock empirical design.
  - Long-only and fully invested are additional library constraints.
  - The bcz_l2_rwpi_95 mode estimates delta from the Theorem 2 / p=2
    limiting RWP statistic and alpha_bar from Proposition 1, using plug-in
    estimates and Newey-West HAC covariance for monthly data. This is an
    asymptotic time-series adaptation; long-only constraints are a library
    extension and not part of the paper theorem. Fixed-delta modes remain
    sensitivity controls, not calibrated paper replications.

DRAWDOWN ANATOMY:
  - Full-universe RWPI 95% mode (2016-05-31 to 2026-11-30): 5.33% gross
    CAGR, 6.97% annual volatility, 0.766 Sharpe, -18.87% MaxDD.
  - Top-four six-month momentum + RWPI extension: 10.97% gross / 10.60%
    estimated net CAGR at 10 bp costs, -19.71% gross / -19.89% net MaxDD.
  - Top-four six-month momentum + 250-day SPY/BIL gate: 10.21% gross /
    9.30% estimated net CAGR at 10 bp costs (8.40% at 20 bp), -14.46%
    gross / -15.07% net MaxDD.
  - Same-window SPY buy-and-hold: 14.47% CAGR, -33.72% MaxDD.
  - Momentum selection and trend gating are practical extensions, not part
    of the BCZ theorem. See WASSERSTEIN_BCZ_RESULTS.md for full diagnostics.

WHERE TO FIND RESULTS:
  - Source PDF: https://www.columbia.edu/~xz2574/download/BCZ-final.pdf
  - Strategy: research/sandbox/sandbox_strategy_wassdro_bcz.py
  - Optimizer/calibration core: research/sandbox/wassdro_bcz_core.py
  - Validation: research/sandbox/validate_wassdro_bcz.py
  - Results: research/sandbox/WASSERSTEIN_BCZ_RESULTS.md and the
    wassdro-bcz-backtest-results GitHub Actions artifact.

MAINTENANCE NOTE FOR AI AGENTS: This file follows the TAA Strategy Library standard.
If you modify the strategy logic, thresholds, universe, rebalancing rules, or data sources,
you MUST update the SOURCE, PAPER-UNIQUE ITEMS, and WHERE TO FIND RESULTS sections above.
Stale documentation is worse than no documentation. When in doubt, mark a section as
"needs review" rather than leaving it incorrect. See docs/AGENT_PROCEDURES.md for the
full procedural guide.
"""

import os  # noqa: I001 -- local algo/result/research imports are intentionally grouped below

import numpy as np
import pandas as pd
from algo import Algo
from research.sandbox.wassdro_bcz_core import (
    calibrate_bcz_rwpi,
    select_top_momentum_assets,
    solve_bcz_weights,
)
from result import AlgoResult

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
DATA = os.path.join(ROOT, "data")
TAA_PRICES = os.path.join(DATA, "wassdro_bcz_prices.csv")

WASSDRO_BCZ_MODE_REGISTRY = {
    "bcz_l2_control": {
        "label": "BCZ delta=0 control (2% annual return floor)",
        "tickers": {"universe": ["SPY", "EFA", "EEM", "VNQ", "GLD", "DBC", "TLT", "IEF"]},
        "params": {"lookback_months": 120, "delta": 0.0, "alpha_bar": 0.02},
    },
    "bcz_l2_target10_control": {
        "label": "Classical minimum-variance control (10% annual target)",
        "tickers": {"universe": ["SPY", "EFA", "EEM", "VNQ", "GLD", "DBC", "TLT", "IEF"]},
        "params": {"lookback_months": 120, "delta": 0.0, "alpha_bar": 0.10},
    },
    "bcz_l2_delta_1e4": {
        "label": "BCZ Theorem 1, p=2, delta=1e-4",
        "tickers": {"universe": ["SPY", "EFA", "EEM", "VNQ", "GLD", "DBC", "TLT", "IEF"]},
        "params": {"lookback_months": 120, "delta": 1e-4, "alpha_bar": 0.02},
    },
    "bcz_l2_rwpi_95": {
        "label": "BCZ Theorem 1 with 95% plug-in RWPI calibration",
        "tickers": {"universe": ["SPY", "EFA", "EEM", "VNQ", "GLD", "DBC", "TLT", "IEF"]},
        "params": {"lookback_months": 120, "target_return": 0.10, "confidence": 0.95, "calibrate_rwpi": True},
    },
    "bcz_l2_top4_6m_classical10": {
        "label": "Classical minimum variance, 10% target, top-4 six-month momentum universe",
        "tickers": {"universe": ["SPY", "EFA", "EEM", "VNQ", "GLD", "DBC", "TLT", "IEF"]},
        "params": {
            "lookback_months": 120,
            "delta": 0.0,
            "alpha_bar": 0.10,
            "momentum_top_n": 4,
            "momentum_lookback_months": 6,
        },
    },
    "bcz_l2_rwpi_top4_3m_95": {
        "label": "BCZ RWPI 95% calibrated, top-4 trailing 3-month momentum universe",
        "tickers": {"universe": ["SPY", "EFA", "EEM", "VNQ", "GLD", "DBC", "TLT", "IEF"]},
        "params": {
            "lookback_months": 120,
            "target_return": 0.10,
            "confidence": 0.95,
            "calibrate_rwpi": True,
            "momentum_top_n": 4,
            "momentum_lookback_months": 3,
        },
    },
    "bcz_l2_rwpi_top4_9m_95": {
        "label": "BCZ RWPI 95% calibrated, top-4 trailing 9-month momentum universe",
        "tickers": {"universe": ["SPY", "EFA", "EEM", "VNQ", "GLD", "DBC", "TLT", "IEF"]},
        "params": {
            "lookback_months": 120,
            "target_return": 0.10,
            "confidence": 0.95,
            "calibrate_rwpi": True,
            "momentum_top_n": 4,
            "momentum_lookback_months": 9,
        },
    },
    "bcz_l2_rwpi_top3_95": {
        "label": "BCZ RWPI 95% calibrated, top-3 trailing 12-month momentum universe",
        "tickers": {"universe": ["SPY", "EFA", "EEM", "VNQ", "GLD", "DBC", "TLT", "IEF"]},
        "params": {
            "lookback_months": 120,
            "target_return": 0.10,
            "confidence": 0.95,
            "calibrate_rwpi": True,
            "momentum_top_n": 3,
            "momentum_lookback_months": 12,
        },
    },
    "bcz_l2_rwpi_top5_95": {
        "label": "BCZ RWPI 95% calibrated, top-5 trailing 12-month momentum universe",
        "tickers": {"universe": ["SPY", "EFA", "EEM", "VNQ", "GLD", "DBC", "TLT", "IEF"]},
        "params": {
            "lookback_months": 120,
            "target_return": 0.10,
            "confidence": 0.95,
            "calibrate_rwpi": True,
            "momentum_top_n": 5,
            "momentum_lookback_months": 12,
        },
    },
    "bcz_l2_rwpi_top4_6m_95": {
        "label": "BCZ RWPI 95% calibrated, top-4 trailing 6-month momentum universe",
        "tickers": {"universe": ["SPY", "EFA", "EEM", "VNQ", "GLD", "DBC", "TLT", "IEF"]},
        "params": {
            "lookback_months": 120,
            "target_return": 0.10,
            "confidence": 0.95,
            "calibrate_rwpi": True,
            "momentum_top_n": 4,
            "momentum_lookback_months": 6,
        },
    },
    "bcz_l2_rwpi_top4_95": {
        "label": "BCZ RWPI 95% calibrated, top-4 trailing 12-month momentum universe",
        "tickers": {"universe": ["SPY", "EFA", "EEM", "VNQ", "GLD", "DBC", "TLT", "IEF"]},
        "params": {
            "lookback_months": 120,
            "target_return": 0.10,
            "confidence": 0.95,
            "calibrate_rwpi": True,
            "momentum_top_n": 4,
        },
    },
    "bcz_l2_rwpi_60m": {
        "label": "BCZ RWPI 95% confidence, 10% target, 60-month lookback",
        "tickers": {"universe": ["SPY", "EFA", "EEM", "VNQ", "GLD", "DBC", "TLT", "IEF"]},
        "params": {"lookback_months": 60, "target_return": 0.10, "confidence": 0.95, "calibrate_rwpi": True},
    },
    "bcz_l2_rwpi_84m": {
        "label": "BCZ RWPI 95% confidence, 10% target, 84-month lookback",
        "tickers": {"universe": ["SPY", "EFA", "EEM", "VNQ", "GLD", "DBC", "TLT", "IEF"]},
        "params": {"lookback_months": 84, "target_return": 0.10, "confidence": 0.95, "calibrate_rwpi": True},
    },
    "bcz_l2_rwpi_90": {
        "label": "BCZ RWPI calibrated at 90% confidence, 10% target",
        "tickers": {"universe": ["SPY", "EFA", "EEM", "VNQ", "GLD", "DBC", "TLT", "IEF"]},
        "params": {"lookback_months": 120, "target_return": 0.10, "confidence": 0.90, "calibrate_rwpi": True},
    },
    "bcz_l2_rwpi_99": {
        "label": "BCZ RWPI calibrated at 99% confidence, 10% target",
        "tickers": {"universe": ["SPY", "EFA", "EEM", "VNQ", "GLD", "DBC", "TLT", "IEF"]},
        "params": {"lookback_months": 120, "target_return": 0.10, "confidence": 0.99, "calibrate_rwpi": True},
    },
    "bcz_l2_rwpi_rho8": {
        "label": "BCZ RWPI calibrated at 95% confidence, 8% target",
        "tickers": {"universe": ["SPY", "EFA", "EEM", "VNQ", "GLD", "DBC", "TLT", "IEF"]},
        "params": {"lookback_months": 120, "target_return": 0.08, "confidence": 0.95, "calibrate_rwpi": True},
    },
    "bcz_l2_rwpi_rho12": {
        "label": "BCZ RWPI calibrated at 95% confidence, 12% target",
        "tickers": {"universe": ["SPY", "EFA", "EEM", "VNQ", "GLD", "DBC", "TLT", "IEF"]},
        "params": {"lookback_months": 120, "target_return": 0.12, "confidence": 0.95, "calibrate_rwpi": True},
    },
    "bcz_l2_delta_4e4": {
        "label": "BCZ Theorem 1, p=2, delta=4e-4",
        "tickers": {"universe": ["SPY", "EFA", "EEM", "VNQ", "GLD", "DBC", "TLT", "IEF"]},
        "params": {"lookback_months": 120, "delta": 4e-4, "alpha_bar": 0.02},
    },
}

MODE_REGISTRY = WASSDRO_BCZ_MODE_REGISTRY
MODES = {"WassersteinBCZ": list(WASSDRO_BCZ_MODE_REGISTRY)}


class WassersteinBCZ(Algo):
    """Rolling BCZ (2022) Wasserstein DRO mean-variance portfolio."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "WassersteinBCZ":
        key = mode.lower()
        if key not in WASSDRO_BCZ_MODE_REGISTRY:
            raise ValueError(f"Unknown Wasserstein BCZ mode: {mode}")
        cfg = WASSDRO_BCZ_MODE_REGISTRY[key].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        cfg["params"] = cfg["params"].copy()
        cfg["params"].update(kwargs)
        return WassersteinBCZ(mode=key, tickers=cfg["tickers"], **cfg["params"])

    def __init__(
        self,
        mode,
        tickers,
        lookback_months=120,
        delta=1e-4,
        alpha_bar=0.02,
        target_return=0.10,
        confidence=0.95,
        calibrate_rwpi=False,
        momentum_top_n=None,
        momentum_lookback_months=12,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.mode = mode
        self.universe = list(tickers["universe"])
        self.lookback_months = int(lookback_months)
        self.delta = float(delta)
        self.alpha_bar = float(alpha_bar)
        self.target_return = float(target_return)
        self.confidence = float(confidence)
        self.calibrate_rwpi = bool(calibrate_rwpi)
        self.momentum_top_n = None if momentum_top_n is None else int(momentum_top_n)
        self.momentum_lookback_months = int(momentum_lookback_months)
        self.calibration_log = []
        if self.lookback_months < 2:
            raise ValueError("lookback_months must be >= 2")

    def _monthly_weights(self, prices: pd.DataFrame) -> pd.DataFrame:
        px = prices[self.universe].dropna(how="all")
        monthly_px = px.groupby(px.index.to_period("M")).tail(1).ffill()
        monthly_returns = monthly_px.pct_change(fill_method=None)
        B = pd.DataFrame(np.nan, index=monthly_returns.index, columns=self.universe)
        for i in range(self.lookback_months, len(monthly_returns)):
            selected = self.universe
            if self.momentum_top_n is not None:
                selected = select_top_momentum_assets(
                    monthly_px[self.universe], i, self.momentum_top_n, self.momentum_lookback_months
                )
                if len(selected) < self.momentum_top_n:
                    continue
            sample = monthly_returns.iloc[i - self.lookback_months : i][selected]
            sample = sample.dropna(how="any")
            if len(sample) < self.lookback_months:
                continue
            sample_values = sample.to_numpy(dtype=float)
            if self.calibrate_rwpi:
                try:
                    calibration = calibrate_bcz_rwpi(
                        sample_values,
                        target_return=self.target_return / 12.0,
                        confidence=self.confidence,
                    )
                    mu = sample.mean().to_numpy(dtype=float)
                    cov = np.cov(sample_values, rowvar=False, ddof=0)
                    weights = solve_bcz_weights(mu, cov, calibration["delta"], calibration["alpha_bar"])
                    B.iloc[i] = 0.0
                    B.loc[monthly_returns.index[i], selected] = weights
                    self.calibration_log.append(
                        {
                            "date": monthly_returns.index[i],
                            "selected_assets": selected,
                            **{k: v for k, v in calibration.items() if np.isscalar(v) and k != "classical_weights"},
                        }
                    )
                except (RuntimeError, ValueError) as exc:
                    self.calibration_log.append(
                        {
                            "date": monthly_returns.index[i],
                            "selected_assets": selected,
                            "error": str(exc),
                        }
                    )
                    continue
            else:
                mu = sample.mean().to_numpy(dtype=float) * 12.0
                # P_n uses the empirical (1/n) covariance, not pandas' n-1 sample covariance.
                cov = np.cov(sample_values, rowvar=False, ddof=0) * 12.0
                try:
                    weights = solve_bcz_weights(mu, cov, self.delta, self.alpha_bar)
                    B.iloc[i] = 0.0
                    B.loc[monthly_returns.index[i], selected] = weights
                    self.calibration_log.append(
                        {
                            "date": monthly_returns.index[i],
                            "selected_assets": selected,
                            "delta": self.delta,
                            "alpha_bar": self.alpha_bar,
                        }
                    )
                except (RuntimeError, ValueError) as exc:
                    self.calibration_log.append({"date": monthly_returns.index[i], "error": str(exc)})
                    continue
        return B

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily[self.universe].sort_index()
        monthly_B = self._monthly_weights(px)
        valid = monthly_B.notna().all(axis=1)
        if not valid.any():
            raise ValueError("No feasible BCZ allocation in the supplied history/window")
        first = valid[valid].index[0]
        px = px.loc[first:]
        X = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        # Month-end decisions are forward-filled to daily dates without an
        # inner shift. The engine applies the sole Convention-A T+1 lag.
        idx = monthly_B.index.union(px.index).sort_values()
        B = monthly_B.reindex(idx).ffill().reindex(px.index)
        B = B.reindex(columns=self.universe)
        res = AlgoResult(X, B, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.calibration_log = pd.DataFrame(self.calibration_log)
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S[self.universe])
        return self.run_daily_direct(S_clean)


def main():
    prices = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).sort_index()
    for mode in WASSDRO_BCZ_MODE_REGISTRY:
        result = WassersteinBCZ.from_registry(mode).run(prices)
        print(mode, "decisions", int(result.B.notna().all(axis=1).sum()))


if __name__ == "__main__":
    main()
