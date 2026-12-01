#!/usr/bin/env python3
"""Zakamulin & Giner (2023), SSRN 3997837: ESMSM model-implied ACF/AC1.

The expanded-state Markov engine is shared with the 4217513 implementation.
This paper-specific runner applies the 3997837 S&P Composite and DJIA Table 1
calibrations, compares NB(q), q=1..4, and reproduces the model-implied monthly
return ACF and overlapping multi-month first-order autocorrelation AC1(k).

This is a theoretical-model replication, not a portfolio strategy or a
reconstruction of the paper's empirical S&P/DJIA return histories.
"""

from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from research.sandbox.zakamulin_two_state_optimal_trend import (
    RegimeParameters,
    first_order_aggregated_return_autocorrelation,
    regime_return_autocorrelations,
)

PAPER_CALIBRATIONS = {
    "sp_composite": RegimeParameters(
        annual_bull_mean=0.2300,
        annual_bear_mean=-0.2733,
        annual_state_volatility=0.18,
        annual_risk_free=0.0414,
        mean_bull_duration_months=29.03,
        mean_bear_duration_months=14.52,
        annual_bull_volatility=0.1551,
        annual_bear_volatility=0.1847,
    ),
    "djia": RegimeParameters(
        annual_bull_mean=0.2392,
        annual_bear_mean=-0.2887,
        annual_state_volatility=0.18,
        annual_risk_free=0.0414,
        mean_bull_duration_months=27.11,
        mean_bear_duration_months=13.00,
        annual_bull_volatility=0.1595,
        annual_bear_volatility=0.1908,
    ),
}


def build_model_acf_tables(
    n_lags: int = 60,
    max_aggregation_months: int = 30,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Build model-implied ACF, AC1(k), and compact parameter diagnostics."""
    acf_rows: list[dict[str, float | int | str]] = []
    ac1_rows: list[dict[str, float | int | str]] = []
    summary_rows: list[dict[str, float | int | str]] = []
    for market, parameters in PAPER_CALIBRATIONS.items():
        for q in range(1, 5):
            rho, transition = regime_return_autocorrelations(
                q=q,
                s=q,
                n_lags=n_lags,
                parameters=parameters,
            )
            alpha = 1.0 / parameters.mean_bull_duration_months
            beta = 1.0 / parameters.mean_bear_duration_months
            pi_bull = beta / (alpha + beta)
            pi_bear = alpha / (alpha + beta)
            for lag, value in enumerate(rho[1:], start=1):
                acf_rows.append(
                    {
                        "market": market,
                        "q": q,
                        "lag_months": lag,
                        "return_acf": float(value),
                    }
                )
            ac1_values = [
                first_order_aggregated_return_autocorrelation(rho, k)
                for k in range(1, max_aggregation_months + 1)
            ]
            for horizon, value in enumerate(ac1_values, start=1):
                ac1_rows.append(
                    {
                        "market": market,
                        "q": q,
                        "aggregation_months": horizon,
                        "ac1": float(value),
                    }
                )
            summary_rows.append(
                {
                    "market": market,
                    "q": q,
                    "mean_bull_duration_months": parameters.mean_bull_duration_months,
                    "mean_bear_duration_months": parameters.mean_bear_duration_months,
                    "bull_to_bear_probability": alpha,
                    "bear_to_bull_probability": beta,
                    "stationary_bull_probability": pi_bull,
                    "stationary_bear_probability": pi_bear,
                    "transition_matrix_states": int(transition.shape[0]),
                    "acf_min": float(np.min(rho[1:])),
                    "acf_first_negative_lag": (
                        int(np.flatnonzero(rho[1:] < 0.0)[0] + 1)
                        if np.any(rho[1:] < 0.0)
                        else np.nan
                    ),
                    "ac1_first_negative_horizon": (
                        int(np.flatnonzero(np.asarray(ac1_values) < 0.0)[0] + 1)
                        if np.any(np.asarray(ac1_values) < 0.0)
                        else np.nan
                    ),
                }
            )
    return (
        pd.DataFrame(acf_rows),
        pd.DataFrame(ac1_rows),
        pd.DataFrame(summary_rows),
    )


def main() -> None:
    out_dir = ROOT / "research" / "sandbox" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    acf, ac1, summary = build_model_acf_tables()
    acf.to_csv(out_dir / "zakamulin_3997837_model_acf.csv", index=False)
    ac1.to_csv(out_dir / "zakamulin_3997837_model_ac1.csv", index=False)
    summary.to_csv(out_dir / "zakamulin_3997837_model_summary.csv", index=False)
    print("Zakamulin 3997837 ESMSM model-implied autocorrelation calibration")
    print(summary.to_string(index=False, float_format=lambda value: f"{value:.5f}"))
    print("AC1(k), NB(4):")
    print(
        ac1.loc[ac1["q"].eq(4)].pivot(
            index="aggregation_months", columns="market", values="ac1"
        ).to_string(float_format=lambda value: f"{value:.5f}")
    )


if __name__ == "__main__":
    main()
