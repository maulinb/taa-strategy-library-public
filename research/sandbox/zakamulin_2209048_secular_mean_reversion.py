#!/usr/bin/env python3
"""Paper-faithful recursive forecasts for Zakamulin (2015), SSRN 2209048.

This module implements the paper's annual long-horizon forecast horse race:
permutation-bias-adjusted selection among 10–20-year horizons, then recursive
MR/HM/PE10/PD/LTY forecasts with overlapping targets. It is deliberately
separate from monthly CAPE timing strategies.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PANEL_PATH = ROOT / "research" / "sandbox" / "results" / "zakamulin_2209048_annual_panel.csv"
RESULTS_DIR = ROOT / "research" / "sandbox" / "results"

PAPER_HORIZONS = tuple(range(10, 21))
PAPER_OOS_START = 1921
PAPER_OOS_END = 1997
PAPER_INITIAL_TRAIN_END = 1920
PAPER_SAMPLE_END = 2011
PREDICTORS = {
    "PE10": "log_pe10",
    "PD": "log_pd",
    "LTY": "log_lty",
}
FORECAST_MODELS = ("MR", "HM", "PE10", "PD", "LTY")


def _validate_annual_returns(returns: pd.Series) -> pd.Series:
    """Return sorted finite annual log returns with a consecutive integer index."""
    series = pd.to_numeric(returns, errors="coerce").dropna().astype(float).sort_index()
    years = np.asarray(series.index, dtype=int)
    if len(series) < 3 or not np.all(np.diff(years) == 1):
        raise ValueError("Annual returns must have a consecutive integer year index.")
    if not np.isfinite(series.to_numpy()).all():
        raise ValueError("Annual returns must be finite.")
    series.index = pd.Index(years, name="year")
    return series


def forward_k_year_returns(returns: pd.Series, k: int) -> pd.Series:
    """Compute overlapping k-year cumulative log returns, indexed by start year."""
    if k < 1:
        raise ValueError("k must be positive.")
    series = _validate_annual_returns(returns)
    values = series.to_numpy(dtype=float)
    if len(values) < k:
        return pd.Series(dtype=float, name=f"return_{k}y")
    prefix = np.concatenate(([0.0], np.cumsum(values)))
    sums = prefix[k:] - prefix[:-k]
    index = series.index[: len(sums)]
    return pd.Series(sums, index=index, name=f"return_{k}y", dtype=float)


def overlapping_ac1(returns: pd.Series, k: int) -> float:
    """OLS slope in the paper's overlapping forward-k on preceding-k regression."""
    series = _validate_annual_returns(returns)
    values = series.to_numpy(dtype=float)
    n = len(values)
    if k < 1 or n < 2 * k + 1:
        return float("nan")
    prefix = np.concatenate(([0.0], np.cumsum(values)))
    count = n - 2 * k + 1
    past = prefix[k : k + count] - prefix[:count]
    future = prefix[2 * k : 2 * k + count] - prefix[k : k + count]
    centered_past = past - past.mean()
    centered_future = future - future.mean()
    denominator = float(np.dot(centered_past, centered_past))
    if denominator <= 0.0:
        return float("nan")
    return float(np.dot(centered_past, centered_future) / denominator)


def overlapping_variance_ratio(returns: pd.Series, k: int) -> float:
    """Paper VR(k): variance of rolling k-year log returns / k times annual variance."""
    series = _validate_annual_returns(returns)
    if k < 1 or len(series) < k + 1:
        return float("nan")
    multi = forward_k_year_returns(series, k)
    denominator = k * float(series.var(ddof=1))
    if denominator <= 0.0:
        return float("nan")
    return float(multi.var(ddof=1) / denominator)


def _permuted_rows(
    values: np.ndarray,
    n_permutations: int,
    bins: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """Generate independent row permutations, optionally within chronological bins."""
    n = len(values)
    if n_permutations < 1:
        raise ValueError("n_permutations must be positive.")
    if bins < 1 or bins > n:
        raise ValueError("bins must be between 1 and the sample length.")
    samples = np.broadcast_to(values, (n_permutations, n)).copy()
    for positions in np.array_split(np.arange(n), bins):
        order = np.argsort(rng.random((n_permutations, len(positions))), axis=1)
        samples[:, positions] = values[positions][order]
    return samples


def _ac1_batch(samples: np.ndarray, k: int) -> np.ndarray:
    """Vectorized OLS slopes for a batch of annual-return permutations."""
    n = samples.shape[1]
    if n < 2 * k + 1:
        return np.full(samples.shape[0], np.nan)
    prefix = np.concatenate(
        [np.zeros((samples.shape[0], 1)), np.cumsum(samples, axis=1)],
        axis=1,
    )
    count = n - 2 * k + 1
    past = prefix[:, k : k + count] - prefix[:, :count]
    future = prefix[:, 2 * k : 2 * k + count] - prefix[:, k : k + count]
    past_centered = past - past.mean(axis=1, keepdims=True)
    future_centered = future - future.mean(axis=1, keepdims=True)
    denominator = np.sum(past_centered**2, axis=1)
    numerator = np.sum(past_centered * future_centered, axis=1)
    return np.divide(
        numerator,
        denominator,
        out=np.full(samples.shape[0], np.nan),
        where=denominator > 0.0,
    )


def _vr_batch(samples: np.ndarray, k: int) -> np.ndarray:
    """Vectorized overlapping variance ratios for a batch of permutations."""
    n = samples.shape[1]
    if n < k + 1:
        return np.full(samples.shape[0], np.nan)
    prefix = np.concatenate(
        [np.zeros((samples.shape[0], 1)), np.cumsum(samples, axis=1)],
        axis=1,
    )
    multi = prefix[:, k:] - prefix[:, :-k]
    numerator = multi.var(axis=1, ddof=1)
    denominator = k * samples.var(axis=1, ddof=1)
    return np.divide(
        numerator,
        denominator,
        out=np.full(samples.shape[0], np.nan),
        where=denominator > 0.0,
    )


def permutation_bias_table(
    returns: pd.Series,
    horizons: tuple[int, ...] = PAPER_HORIZONS,
    n_permutations: int = 10_000,
    bins: int = 1,
    random_state: int | np.random.Generator | None = 2209048,
    statistic: str = "ac1",
) -> pd.DataFrame:
    """Estimate null bias and one-tailed randomization p-values for AC1 or VR.

    Stratification partitions the annual chronology into equal consecutive bins
    and permutes observations only within each bin, preserving coarse variance
    regimes as in the paper's robustness tables.
    """
    series = _validate_annual_returns(returns)
    values = series.to_numpy(dtype=float)
    rng = (
        random_state
        if isinstance(random_state, np.random.Generator)
        else np.random.default_rng(random_state)
    )
    if statistic not in {"ac1", "vr"}:
        raise ValueError("statistic must be 'ac1' or 'vr'.")
    randomized = _permuted_rows(values, n_permutations, bins, rng)
    rows: list[dict[str, float | int | str]] = []
    for k in horizons:
        if statistic == "ac1":
            observed = overlapping_ac1(series, k)
            null = _ac1_batch(randomized, k)
        else:
            observed = overlapping_variance_ratio(series, k)
            null = _vr_batch(randomized, k)
        null = null[np.isfinite(null)]
        if not np.isfinite(observed) or null.size == 0:
            bias = adjusted = p_value = float("nan")
        else:
            bias = float(null.mean())
            adjusted = float(observed - bias) if statistic == "ac1" else float(observed - bias + 1.0)
            p_value = float(np.mean(null < observed))
        rows.append(
            {
                "statistic": statistic,
                "horizon": int(k),
                "bins": int(bins),
                "n_permutations": int(n_permutations),
                "observed": float(observed),
                "null_mean": bias,
                "bias_adjusted": adjusted,
                "one_tailed_p_value": p_value,
            }
        )
    return pd.DataFrame(rows)


def select_mean_reversion_horizon(
    history: pd.Series,
    horizons: tuple[int, ...] = PAPER_HORIZONS,
    n_permutations: int = 10_000,
    random_state: int | np.random.Generator | None = 2209048,
) -> tuple[int, pd.DataFrame]:
    """Select k with the lowest permutation-bias-adjusted AC1(k)."""
    table = permutation_bias_table(
        history,
        horizons=horizons,
        n_permutations=n_permutations,
        bins=1,
        random_state=random_state,
        statistic="ac1",
    )
    valid = table.loc[np.isfinite(table["bias_adjusted"])].sort_values(
        ["bias_adjusted", "horizon"], kind="stable"
    )
    if valid.empty:
        raise ValueError("No usable AC1 horizon in the current expanding training sample.")
    return int(valid.iloc[0]["horizon"]), table


def _ols_prediction(y: np.ndarray, x: np.ndarray, current_x: float) -> tuple[float, int, float, float]:
    """Fit intercept/slope by OLS and return forecast, n, intercept, slope."""
    y = np.asarray(y, dtype=float)
    x = np.asarray(x, dtype=float)
    mask = np.isfinite(y) & np.isfinite(x)
    y = y[mask]
    x = x[mask]
    if len(y) < 3 or not np.isfinite(current_x):
        return float("nan"), int(len(y)), float("nan"), float("nan")
    design = np.column_stack([np.ones(len(x)), x])
    coefficients, *_ = np.linalg.lstsq(design, y, rcond=None)
    forecast = float(coefficients[0] + coefficients[1] * current_x)
    return forecast, int(len(y)), float(coefficients[0]), float(coefficients[1])


def forecast_at_origin(panel: pd.DataFrame, origin_year: int, k: int) -> dict[str, float | int]:
    """Fit all five paper forecasts using only returns known before origin_year."""
    required = {"annual_log_real_total_return", *PREDICTORS.values()}
    missing = required.difference(panel.columns)
    if missing:
        raise ValueError(f"Annual panel missing required columns: {sorted(missing)}")
    if origin_year not in panel.index:
        raise ValueError(f"Missing predictor observation for forecast origin {origin_year}.")

    returns = _validate_annual_returns(panel["annual_log_real_total_return"])
    history = returns.loc[returns.index < int(origin_year)]
    if history.empty or int(history.index.max()) != int(origin_year) - 1:
        raise ValueError("Training history must end at the year immediately before the forecast origin.")

    forward = forward_k_year_returns(history, k)
    last_training_start = int(origin_year) - k
    target = forward.loc[forward.index <= last_training_start]
    if target.empty:
        raise ValueError("Insufficient history for the selected k-year forecast model.")

    output: dict[str, float | int] = {
        "origin_year": int(origin_year),
        "k": int(k),
        "forecast_HM": float(target.mean()),
        "n_HM": int(target.notna().sum()),
    }

    # The MR predictor is the immediately preceding k-year cumulative return.
    past = forward.reindex(target.index - k)
    current_past = forward.get(last_training_start, np.nan)
    mr, n_mr, mr_intercept, mr_slope = _ols_prediction(
        target.to_numpy(dtype=float),
        past.to_numpy(dtype=float),
        float(current_past),
    )
    output.update(
        {
            "forecast_MR": mr,
            "n_MR": n_mr,
            "MR_intercept": mr_intercept,
            "MR_slope": mr_slope,
        }
    )

    for model, predictor in PREDICTORS.items():
        x_train = pd.to_numeric(panel[predictor].reindex(target.index), errors="coerce")
        current_x = pd.to_numeric(pd.Series([panel.loc[origin_year, predictor]]), errors="coerce").iloc[0]
        forecast, count, intercept, slope = _ols_prediction(
            target.to_numpy(dtype=float),
            x_train.to_numpy(dtype=float),
            float(current_x) if pd.notna(current_x) else float("nan"),
        )
        output.update(
            {
                f"forecast_{model}": forecast,
                f"n_{model}": count,
                f"{model}_intercept": intercept,
                f"{model}_slope": slope,
            }
        )
    return output


def recursive_forecasts(
    panel: pd.DataFrame,
    oos_start: int = PAPER_OOS_START,
    oos_end: int = PAPER_OOS_END,
    horizons: tuple[int, ...] = PAPER_HORIZONS,
    n_permutations: int = 10_000,
    random_state: int = 2209048,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run the paper's expanding-window, annual-origin OOS forecasting procedure."""
    if "annual_log_real_total_return" not in panel:
        raise ValueError("Annual panel must contain annual_log_real_total_return.")
    returns = _validate_annual_returns(panel["annual_log_real_total_return"])
    rng = np.random.default_rng(random_state)
    forecast_rows: list[dict[str, float | int]] = []
    horizon_rows: list[pd.DataFrame] = []

    for origin_year in range(int(oos_start), int(oos_end) + 1):
        history = returns.loc[returns.index < origin_year]
        selected_k, selection = select_mean_reversion_horizon(
            history,
            horizons=horizons,
            n_permutations=n_permutations,
            random_state=rng,
        )
        forecast = forecast_at_origin(panel, origin_year, selected_k)
        actual_path = forward_k_year_returns(returns, selected_k)
        actual = actual_path.get(origin_year, np.nan)
        forecast["actual_k_year_return"] = float(actual)
        forecast["selected_adjusted_ac1"] = float(
            selection.loc[selection["horizon"] == selected_k, "bias_adjusted"].iloc[0]
        )
        forecast["selected_ac1_null_mean"] = float(
            selection.loc[selection["horizon"] == selected_k, "null_mean"].iloc[0]
        )
        forecast_rows.append(forecast)
        selection = selection.copy()
        selection.insert(0, "origin_year", int(origin_year))
        horizon_rows.append(selection)

    return pd.DataFrame(forecast_rows), pd.concat(horizon_rows, ignore_index=True)


def forecast_mspe_table(forecasts: pd.DataFrame) -> pd.DataFrame:
    """Compute paper Table 5 MSPE-R ratios, without bootstrap p-values."""
    periods = (
        ("1921-1997", 1921, 1997),
        ("1921-1959", 1921, 1959),
        ("1959-1997", 1959, 1997),
    )
    rows: list[dict[str, float | int | str]] = []
    for period, start, end in periods:
        sample = forecasts.loc[
            forecasts["origin_year"].between(start, end)
            & forecasts["actual_k_year_return"].notna()
            & forecasts["forecast_HM"].notna()
        ]
        mse_hm = float(np.mean((sample["actual_k_year_return"] - sample["forecast_HM"]) ** 2))
        for model in ("MR", "PE10", "PD", "LTY"):
            valid = sample.loc[sample[f"forecast_{model}"].notna()]
            mse_restricted = float(
                np.mean((valid["actual_k_year_return"] - valid["forecast_HM"]) ** 2)
            )
            mse_model = float(
                np.mean((valid["actual_k_year_return"] - valid[f"forecast_{model}"]) ** 2)
            )
            rows.append(
                {
                    "period": period,
                    "model": model,
                    "observations": int(len(valid)),
                    "mspe_hm": mse_restricted,
                    "mspe_model": mse_model,
                    "mspe_ratio_hm_over_model": (
                        mse_restricted / mse_model if mse_model > 0.0 else float("nan")
                    ),
                }
            )
    return pd.DataFrame(rows)


def cumulative_mspe_difference(forecasts: pd.DataFrame, model: str) -> pd.Series:
    """Return cumulative MSPE(HM) minus MSPE(model), as plotted in the paper."""
    required = {"actual_k_year_return", "forecast_HM", f"forecast_{model}", "origin_year"}
    missing = required.difference(forecasts.columns)
    if missing:
        raise ValueError(f"Forecast frame missing columns: {sorted(missing)}")
    sample = forecasts.dropna(
        subset=["actual_k_year_return", "forecast_HM", f"forecast_{model}"]
    ).sort_values("origin_year")
    error_hm = (sample["actual_k_year_return"] - sample["forecast_HM"]) ** 2
    error_model = (sample["actual_k_year_return"] - sample[f"forecast_{model}"]) ** 2
    result = (error_hm - error_model).cumsum()
    result.index = pd.Index(sample["origin_year"].astype(int), name="origin_year")
    return result.rename(f"cumulative_mspe_difference_{model}")


def mean_variance_allocation_weight(
    forecast_k_year_return: float,
    k: int,
    q: int,
    forecast_q_year_variance: float,
    risk_aversion: float = 5.0,
    real_risk_free_return: float = 0.0,
) -> float:
    """Paper's unconstrained mean-variance risky weight for q-year rebalancing."""
    if k < 1 or q < 1 or risk_aversion <= 0.0 or forecast_q_year_variance <= 0.0:
        raise ValueError("k, q, risk_aversion, and forecast variance must be positive.")
    forecast_q = float(forecast_k_year_return) * float(q) / float(k)
    return (forecast_q - float(real_risk_free_return)) / (
        float(risk_aversion) * float(forecast_q_year_variance)
    )


def randomization_diagnostics(
    panel: pd.DataFrame,
    n_permutations: int = 10_000,
    random_state: int = 2209048,
    windows: tuple[tuple[str, int, int], ...] = (
        ("1871-2011", 1871, 2011),
        ("1871-1956", 1871, 1956),
        ("1926-2011", 1926, 2011),
    ),
    bins: tuple[int, ...] = (1, 2, 3, 4, 5),
) -> pd.DataFrame:
    """Reproduce the paper's AC1(k) and VR(k) stratified-randomization grids."""
    if "annual_log_real_total_return" not in panel:
        raise ValueError("Annual panel must contain annual_log_real_total_return.")
    returns = _validate_annual_returns(panel["annual_log_real_total_return"])
    rng = np.random.default_rng(random_state)
    rows: list[pd.DataFrame] = []
    for label, start, end in windows:
        sample = returns.loc[start:end]
        if sample.empty:
            raise ValueError(f"No annual returns in diagnostic window {label}.")
        for n_bins in bins:
            ac1 = permutation_bias_table(
                sample,
                horizons=tuple(range(10, 21)),
                n_permutations=n_permutations,
                bins=n_bins,
                random_state=rng,
                statistic="ac1",
            )
            ac1.insert(0, "window", label)
            ac1["window_start"] = int(start)
            ac1["window_end"] = int(end)
            rows.append(ac1)
            vr = permutation_bias_table(
                sample,
                horizons=tuple(range(20, 41)),
                n_permutations=n_permutations,
                bins=n_bins,
                random_state=rng,
                statistic="vr",
            )
            vr.insert(0, "window", label)
            vr["window_start"] = int(start)
            vr["window_end"] = int(end)
            rows.append(vr)
    return pd.concat(rows, ignore_index=True)


def run_paper_replication(
    panel: pd.DataFrame | None = None,
    n_permutations: int = 10_000,
    random_state: int = 2209048,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Run recursive OOS forecasts and paper Table 5 MSPE ratios."""
    data = pd.read_csv(PANEL_PATH, index_col="year") if panel is None else panel.copy()
    data.index = pd.Index(pd.to_numeric(data.index, errors="raise").astype(int), name="year")
    forecasts, horizons = recursive_forecasts(
        data,
        n_permutations=n_permutations,
        random_state=random_state,
    )
    mspe = forecast_mspe_table(forecasts)
    return forecasts, horizons, mspe


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    panel = pd.read_csv(PANEL_PATH, index_col="year")
    panel.index = pd.Index(pd.to_numeric(panel.index, errors="raise").astype(int), name="year")
    forecasts, horizons, mspe = run_paper_replication(panel=panel)
    randomization = randomization_diagnostics(panel)
    forecasts.to_csv(RESULTS_DIR / "zakamulin_2209048_recursive_forecasts.csv", index=False)
    horizons.to_csv(RESULTS_DIR / "zakamulin_2209048_horizon_selection.csv", index=False)
    mspe.to_csv(RESULTS_DIR / "zakamulin_2209048_mspe_table.csv", index=False)
    randomization.to_csv(
        RESULTS_DIR / "zakamulin_2209048_randomization_table.csv", index=False
    )
    print("Selected horizon counts:")
    print(forecasts["k"].value_counts().sort_index().to_string())
    print("\nPaper Table 5 MSPE-R (bootstrap p-values not yet implemented):")
    print(mspe.to_string(index=False, float_format=lambda value: f"{value:.4f}"))
    print(f"Saved research outputs to {RESULTS_DIR}")


if __name__ == "__main__":
    main()
