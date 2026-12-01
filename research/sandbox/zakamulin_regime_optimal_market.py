#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zakamulin (2026), SSRN 6376479: paper-faithful U.S. market replication.

Uses the Kenneth French FF3 monthly market excess return and RF series from
July 1926 through December 2025. Reproduces the paper's fixed-training,
expanding-cutoff Table 2 (two-state OPT vs TSM) and Table 5 (four-state OPT
vs DSM). The separate 48-industry extension remains in
zakamulin_regime_optimal_fulltext.py.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

TRAIN_START = "1926-07-01"
TRAIN_ENDS = tuple(f"{year}-12-31" for year in range(1968, 2004, 5))

FACTOR_PATH = ROOT / "data" / "french_ff3_monthly.parquet"
SAMPLE_END = "2025-12-31"


def load_us_market_panel() -> pd.DataFrame:
    """Load CRSP-based French market total return, Mkt-RF, and RF in decimals."""
    from data.ensure_cache import ensure_cache

    ensure_cache("french_ff3_monthly.parquet")
    factors = pd.read_parquet(FACTOR_PATH).copy()
    factors.index = pd.to_datetime(factors.index).to_period("M").to_timestamp("M")
    factors = factors.sort_index()
    required = {"Mkt-RF", "RF"}
    if not required.issubset(factors.columns):
        raise ValueError(f"French monthly factors missing columns: {sorted(required - set(factors.columns))}")
    panel = pd.DataFrame(
        {
            "market_excess": pd.to_numeric(factors["Mkt-RF"], errors="coerce") / 100.0,
            "rf": pd.to_numeric(factors["RF"], errors="coerce") / 100.0,
        },
        index=factors.index,
    )
    panel["market_total"] = panel["market_excess"] + panel["rf"]
    panel = panel.loc[TRAIN_START:SAMPLE_END].dropna()
    if panel.empty or panel.index[0] != pd.Timestamp("1926-07-31"):
        raise ValueError("French market panel must begin in July 1926 for the paper's U.S. sample.")
    if panel.index[-1] < pd.Timestamp(SAMPLE_END):
        raise ValueError("French market panel does not reach the paper's December 2025 endpoint.")
    return panel


def _annualized_paper_sharpe(excess: pd.Series, total: pd.Series | None = None) -> float:
    # SSRN 6376479 defines R_t as the strategy's excess return and uses
    # E[R_t] / sqrt(Var[R_t]); RF is not added back in the denominator.
    values = pd.to_numeric(excess, errors="coerce").dropna()
    if len(values) < 2:
        return float("nan")
    vol = float(values.std(ddof=1))
    return float(values.mean() * np.sqrt(12.0) / vol) if vol > 0 else float("nan")


def _regime_weight_series(regimes: pd.Series, weights: dict[int, float]) -> pd.Series:
    return regimes.map(weights).astype(float).rename("decision_exposure")


def _dsm_weights_from_mixing(
    alpha_correction: float,
    alpha_rebound: float,
) -> dict[int, float]:
    """Map the paper's [0,1] mixing coefficients to DSM regime exposures."""
    if not 0.0 <= alpha_correction <= 1.0 or not 0.0 <= alpha_rebound <= 1.0:
        raise ValueError("DSM mixing coefficients must lie in [0, 1].")
    # Equation (20): w_t = (1-alpha_s) * w_SLOW + alpha_s * w_FAST.
    # Correction (+1,-1): w=1-2*alpha; Rebound (-1,+1): w=-1+2*alpha.
    return {
        0: 1.0,
        1: 1.0 - 2.0 * float(alpha_correction),
        2: -1.0,
        3: -1.0 + 2.0 * float(alpha_rebound),
    }


def fit_dsm_weights(
    market_excess: pd.Series,
    rf: pd.Series,
    regimes: pd.Series,
    train_end: str | pd.Timestamp,
) -> dict[int, float]:
    """Fit paper's four-state DSM mixing coefficients in the training window.

    Bull and Bear exposures are fixed at +1 and -1. The paper constrains the
    slow/fast mixing coefficients alpha_Correction and alpha_Rebound to [0, 1];
    because the slow and fast signals disagree in those states, the resulting
    Correction and Rebound exposures each range over [-1, 1]. The two mixing
    coefficients are jointly selected to maximize the unconditional Sharpe ratio.
    """
    if not market_excess.index.equals(regimes.index) or not market_excess.index.equals(rf.index):
        raise ValueError("Market excess returns, RF, and regimes must share an exact index.")
    prior_state = regimes.shift(1)
    mask = (
        (market_excess.index >= pd.Timestamp(TRAIN_START))
        & (market_excess.index <= pd.Timestamp(train_end))
        & prior_state.notna().to_numpy()
    )
    x = market_excess.loc[mask].astype(float)
    state = prior_state.loc[mask].astype(int)
    if set(state.unique()) != {0, 1, 2, 3}:
        raise ValueError("DSM training sample must contain all four regimes.")

    def score(candidate: np.ndarray) -> float:
        mapping = _dsm_weights_from_mixing(*map(float, candidate))
        exposure = state.map(mapping).to_numpy(dtype=float)
        excess_strategy = exposure * x.to_numpy(dtype=float)
        vol = float(np.std(excess_strategy, ddof=1))
        if vol <= 0 or not np.isfinite(vol):
            return -1e6
        return float(np.mean(excess_strategy) / vol)

    candidates = []
    for initial in ([0.0, 0.0], [1.0, 1.0], [0.5, 0.5], [0.0, 1.0], [1.0, 0.0]):
        fit = minimize(
            lambda value: -score(value),
            np.asarray(initial, dtype=float),
            method="SLSQP",
            bounds=[(0.0, 1.0), (0.0, 1.0)],
            options={"maxiter": 1000, "ftol": 1e-12},
        )
        if fit.success and np.isfinite(fit.fun):
            candidates.append((float(fit.fun), fit.x.copy()))
    if not candidates:
        raise RuntimeError("Four-state DSM Sharpe optimization did not converge.")
    _, best = min(candidates, key=lambda item: item[0])
    return _dsm_weights_from_mixing(*map(float, best))


def _oos_strategy(
    panel: pd.DataFrame,
    regimes: pd.Series,
    decision_weights: dict[int, float],
    train_end: str | pd.Timestamp,
) -> tuple[pd.Series, pd.Series]:
    """Apply decision-date regime exposure once, to the following month's return."""
    decision_exposure = _regime_weight_series(regimes, decision_weights)
    held_exposure = decision_exposure.shift(1)
    excess = held_exposure * panel["market_excess"]
    total = panel["rf"] + excess
    oos = panel.index > pd.Timestamp(train_end)
    return excess.loc[oos].rename("strategy_excess"), total.loc[oos].rename("strategy_total")


def run_market_replication(panel: pd.DataFrame | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Reproduce the U.S. market expanding-window results in Tables 2 and 5."""
    from research.sandbox.zakamulin_regime_optimal_fulltext import (
        estimate_regime_exposures,
        market_regimes,
    )

    data = load_us_market_panel() if panel is None else panel.copy()
    data = data.sort_index().loc[TRAIN_START:SAMPLE_END]
    if not {"market_excess", "market_total", "rf"}.issubset(data.columns):
        raise ValueError("Panel must contain market_excess, market_total, and rf.")
    regimes_by_count = {n: market_regimes(data["market_excess"], n) for n in (2, 4)}
    result_rows: list[dict[str, object]] = []
    weight_rows: list[dict[str, object]] = []

    for n_regimes, benchmark_name in ((2, "TSM"), (4, "DSM")):
        regimes = regimes_by_count[n_regimes]
        for train_end in TRAIN_ENDS:
            exposures, counts = estimate_regime_exposures(
                data[["market_excess"]], regimes, TRAIN_START, train_end, n_regimes
            )
            opt_weights = {int(state): float(exposures.loc["market_excess", state]) for state in range(n_regimes)}
            if n_regimes == 2:
                benchmark_weights = {0: 1.0, 1: -1.0}
            else:
                benchmark_weights = fit_dsm_weights(
                    data["market_excess"], data["rf"], regimes, train_end
                )

            for name, weights in (("OPT", opt_weights), (benchmark_name, benchmark_weights)):
                excess, total = _oos_strategy(data, regimes, weights, train_end)
                result_rows.append(
                    {
                        "n_regimes": n_regimes,
                        "train_end": str(pd.Timestamp(train_end).date()),
                        "oos_start": str((pd.Timestamp(train_end).to_period("M") + 1).to_timestamp("M").date()),
                        "oos_end": str(excess.index[-1].date()),
                        "strategy": name,
                        "annualized_sharpe": _annualized_paper_sharpe(excess, total),
                        "annualized_mean_excess": float(excess.mean() * 12.0),
                        "annualized_excess_volatility": float(excess.std(ddof=1) * np.sqrt(12.0)),
                        "annualized_total_volatility": float(total.std(ddof=1) * np.sqrt(12.0)),
                    }
                )
                for state, weight in weights.items():
                    weight_rows.append(
                        {
                            "n_regimes": n_regimes,
                            "train_end": str(pd.Timestamp(train_end).date()),
                            "strategy": name,
                            "regime": state,
                            "weight": weight,
                            "training_observations": int(counts.loc["market_excess", state]) if name == "OPT" else np.nan,
                        }
                    )
    return pd.DataFrame(result_rows), pd.DataFrame(weight_rows)


def main() -> None:
    results, weights = run_market_replication()
    out = ROOT / "research" / "sandbox" / "results"
    out.mkdir(parents=True, exist_ok=True)
    results.to_csv(out / "zakamulin_6376479_us_market_oos.csv", index=False)
    weights.to_csv(out / "zakamulin_6376479_us_market_weights.csv", index=False)
    print(results.to_string(index=False, float_format=lambda value: f"{value:.4f}"))
    print("Paper Table 2 (1968 cutoff): TSM 0.413, OPT 0.559; OPT weights (1.00, 0.05).")
    print("Paper Table 5 (1968 cutoff): DSM 0.504, OPT 0.625; OPT weights (1.00, 0.61, 0.01, 0.09).")


if __name__ == "__main__":
    main()
