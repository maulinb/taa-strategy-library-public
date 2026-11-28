#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zakamulin (2026), SSRN 7116239: Momentum-Augmented Realized Volatility.

This is a forecasting-model replication, not a portfolio strategy. It implements
BRV, D-BRV, MARV, and D-MARV and evaluates recursive one-month-ahead forecasts
of log realized variance. Any later position-sizing overlay must be separate.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
RESULTS_DIR = ROOT / "research" / "sandbox" / "results"
sys.path.insert(0, str(ROOT))

# Preserve six months of pre-sample history for the first full 12-month momentum observation.
# This yields 1,182 usable target months beginning July 1927.
SAMPLE_START = "1926-07-01"
SAMPLE_END = "2025-12-31"
INITIAL_OOS_OBSERVATIONS = 240
HAC_LAGS = 12
EPSILON_SQUARED_FLOOR = 1e-8

MODEL_COLUMNS = {
    "BRV": ["log_rv2_lag", "log_epsilon2"],
    "D-BRV": ["log_rv2_lag", "log_epsilon2", "downside_epsilon2"],
    "MARV": ["log_rv2_lag", "log_epsilon2", "momentum", "momentum2"],
    "D-MARV": [
        "log_rv2_lag",
        "log_epsilon2",
        "downside_epsilon2",
        "momentum",
        "momentum2",
    ],
}

SERIES_FILES = {
    "Market": "market",
    "Size Lo20": "size:Lo 20",
    "Size Qnt2": "size:Qnt 2",
    "Size Qnt3": "size:Qnt 3",
    "Size Qnt4": "size:Qnt 4",
    "Size Hi20": "size:Hi 20",
    "Value Lo20": "beme:Lo 20",
    "Value Qnt2": "beme:Qnt 2",
    "Value Qnt3": "beme:Qnt 3",
    "Value Qnt4": "beme:Qnt 4",
    "Value Hi20": "beme:Hi 20",
    "Industry NoDur": "industry:NoDur",
    "Industry Durbl": "industry:Durbl",
    "Industry Manuf": "industry:Manuf",
    "Industry Enrgy": "industry:Enrgy",
    "Industry HiTec": "industry:HiTec",
    "Industry Telcm": "industry:Telcm",
    "Industry Shops": "industry:Shops",
    "Industry Hlth": "industry:Hlth",
    "Industry Utils": "industry:Utils",
    "Industry Other": "industry:Other",
}


def _period_compound_percent(frame: pd.DataFrame | pd.Series) -> pd.DataFrame | pd.Series:
    """Compound daily percentage returns to calendar-month percentage returns."""
    periods = frame.index.to_period("M")

    def compound(values: pd.Series) -> float:
        valid = values.dropna().astype(float)
        if valid.empty:
            return np.nan
        return float((np.prod(1.0 + valid.to_numpy() / 100.0) - 1.0) * 100.0)

    grouped = frame.groupby(periods)
    result = grouped.aggregate(compound)
    result.index = result.index.to_timestamp("M")
    result.index.name = "Date"
    return result


def build_monthly_series(
    daily_total_returns: pd.Series | None,
    daily_market_excess: pd.Series,
    daily_rf: pd.Series,
    is_market: bool = False,
) -> pd.DataFrame:
    """Build monthly excess returns and daily realized variance in decimal units."""
    market = pd.to_numeric(daily_market_excess, errors="coerce").sort_index()
    rf = pd.to_numeric(daily_rf, errors="coerce").sort_index()
    common = market.index.intersection(rf.index)
    market = market.reindex(common)
    rf = rf.reindex(common)

    if is_market:
        daily_excess = market
        monthly_excess = _period_compound_percent(market)
    else:
        if daily_total_returns is None:
            raise ValueError("Portfolio series requires daily total returns.")
        total = pd.to_numeric(daily_total_returns, errors="coerce").sort_index().reindex(common)
        daily_excess = total - rf
        monthly_total = _period_compound_percent(total)
        monthly_rf = _period_compound_percent(rf)
        monthly_excess = monthly_total - monthly_rf

    periods = daily_excess.index.to_period("M")
    realized_variance = daily_excess.pow(2).groupby(periods).sum(min_count=1)
    realized_variance.index = realized_variance.index.to_timestamp("M")
    realized_variance.index.name = "Date"
    # French files store percentages; the paper's regression variables use
    # decimal returns. Convert excess returns and squared daily returns once.
    monthly_excess = (monthly_excess / 100.0).rename("excess_return")
    realized_variance = (realized_variance / 10000.0).rename("realized_variance")
    panel = pd.concat([monthly_excess, realized_variance], axis=1)
    panel = panel.loc[SAMPLE_START:SAMPLE_END]
    panel["log_rv2"] = np.log(panel["realized_variance"].where(panel["realized_variance"] > 0.0))
    return panel


def next_month_target(log_rv2: pd.Series) -> pd.Series:
    """Align realized log variance at t+1 to predictors dated t, without gap skipping."""
    values = pd.to_numeric(log_rv2, errors="coerce").astype(float)
    periods = values.index.to_period("M")
    by_period = pd.Series(values.to_numpy(), index=periods)
    target = by_period.reindex(periods + 1)
    target.index = values.index
    target.name = "target_log_rv2"
    return target


def build_predictors(
    monthly_excess: pd.Series,
    log_rv2: pd.Series,
    mean_return: float | None = None,
    epsilon_squared_floor: float = EPSILON_SQUARED_FLOOR,
) -> pd.DataFrame:
    """Construct end-of-month predictors using only information through t."""
    r = pd.to_numeric(monthly_excess, errors="coerce").astype(float)
    log_variance = pd.to_numeric(log_rv2, errors="coerce").astype(float).reindex(r.index)
    mu = float(r.mean()) if mean_return is None else float(mean_return)
    epsilon = r - mu
    epsilon2 = epsilon.pow(2)
    momentum = r.rolling(12, min_periods=12).mean()
    return pd.DataFrame(
        {
            "log_rv2_lag": log_variance,
            "log_epsilon2": np.log(epsilon2.clip(lower=epsilon_squared_floor)),
            "downside_epsilon2": epsilon2.where(epsilon < 0.0, 0.0),
            "momentum": momentum,
            "momentum2": momentum.pow(2),
            "epsilon": epsilon,
            "mean_return": mu,
        },
        index=r.index,
    )


def _design_matrix(predictors: pd.DataFrame, model: str) -> np.ndarray:
    columns = MODEL_COLUMNS[model]
    x = predictors[columns].to_numpy(dtype=float)
    return np.column_stack([np.ones(len(x)), x])


def fit_in_sample_models(
    monthly_excess: pd.Series,
    log_rv2: pd.Series,
    hac_lags: int = HAC_LAGS,
    epsilon_squared_floor: float = EPSILON_SQUARED_FLOOR,
) -> tuple[pd.DataFrame, dict[str, object]]:
    """Fit the four in-sample OLS specifications with Newey-West HAC errors."""
    import statsmodels.api as sm

    predictors = build_predictors(
        monthly_excess, log_rv2, epsilon_squared_floor=epsilon_squared_floor
    )
    target = next_month_target(log_rv2)
    sample = predictors.join(target).dropna()
    results: dict[str, object] = {}
    rows = []
    for model, columns in MODEL_COLUMNS.items():
        fit = sm.OLS(
            sample["target_log_rv2"],
            sm.add_constant(sample[columns], has_constant="add"),
        ).fit(cov_type="HAC", cov_kwds={"maxlags": hac_lags})
        results[model] = fit
        row = {
            "model": model,
            "observations": int(fit.nobs),
            "r2": float(fit.rsquared),
            "adjusted_r2": float(fit.rsquared_adj),
            "rmse": float(np.sqrt(np.mean(np.square(fit.resid)))),
            "aic": float(fit.aic),
            "bic": float(fit.bic),
        }
        if model in ("MARV", "D-MARV"):
            test = fit.wald_test(
                np.eye(len(fit.params))[[1 + columns.index("momentum"), 1 + columns.index("momentum2")]],
                scalar=True,
            )
            row["momentum_wald"] = float(test.statistic)
            row["momentum_wald_pvalue"] = float(test.pvalue)
        rows.append(row)
    return pd.DataFrame(rows), results


def recursive_oos_forecasts(
    monthly_excess: pd.Series,
    log_rv2: pd.Series,
    initial_observations: int = INITIAL_OOS_OBSERVATIONS,
    epsilon_squared_floor: float = EPSILON_SQUARED_FLOOR,
) -> pd.DataFrame:
    """Recursive expanding-window forecasts with origin-specific mean returns.

    At origin t, mu is estimated using monthly excess returns through t. All
    historical innovations are reconstructed using that mu. Training targets
    are only realized through t; the current t predictors forecast t+1.
    """
    r = pd.to_numeric(monthly_excess, errors="coerce").astype(float)
    rv = pd.to_numeric(log_rv2, errors="coerce").reindex(r.index).astype(float)
    periods = r.index.to_period("M")
    predictor_periods = pd.Series(periods, index=r.index)
    target_periods = pd.Series(periods + 1, index=r.index)
    records = []

    for origin_pos in range(len(r) - 1):
        origin_date = r.index[origin_pos]
        mu = float(r.iloc[: origin_pos + 1].mean())
        predictors = build_predictors(
            r,
            rv,
            mean_return=mu,
            epsilon_squared_floor=epsilon_squared_floor,
        )
        target = next_month_target(rv)
        train_mask = (predictor_periods < periods[origin_pos]) & (target_periods <= periods[origin_pos]) & target.notna()
        train = predictors.loc[train_mask].join(target.rename("target")).dropna()
        current = predictors.loc[[origin_date]]
        if len(train) < initial_observations or current.isna().any(axis=None):
            continue
        actual = target.loc[origin_date]
        if not np.isfinite(actual):
            continue

        for model, columns in MODEL_COLUMNS.items():
            x_train = np.column_stack([np.ones(len(train)), train[columns].to_numpy(dtype=float)])
            y_train = train["target"].to_numpy(dtype=float)
            beta, *_ = np.linalg.lstsq(x_train, y_train, rcond=None)
            x_current = np.concatenate([[1.0], current[columns].to_numpy(dtype=float).ravel()])
            forecast = float(x_current @ beta)
            records.append(
                {
                    "origin": origin_date,
                    "target_date": (periods[origin_pos] + 1).to_timestamp("M"),
                    "model": model,
                    "forecast": forecast,
                    "actual": float(actual),
                    "mean_return_at_origin": mu,
                    "training_observations": len(train),
                }
            )
    return pd.DataFrame(records)


def score_oos_forecasts(forecasts: pd.DataFrame) -> pd.DataFrame:
    """Compute MSFE and MAFE over each model's common forecast observations."""
    if forecasts.empty:
        return pd.DataFrame(columns=["model", "observations", "msfe", "mafe"])
    rows = []
    for model, group in forecasts.groupby("model"):
        error = group["actual"].to_numpy() - group["forecast"].to_numpy()
        rows.append(
            {
                "model": model,
                "observations": len(group),
                "msfe": float(np.mean(error**2)),
                "mafe": float(np.mean(np.abs(error))),
            }
        )
    return pd.DataFrame(rows).sort_values("model").reset_index(drop=True)


def load_all_series() -> dict[str, pd.DataFrame]:
    """Load the 21 daily French series and build monthly excess/RV panels."""
    from data.ensure_cache import ensure_cache

    required = [
        "french_7116239_size_vw_daily.parquet",
        "french_7116239_beme_vw_daily.parquet",
        "french_7116239_industry_vw_daily.parquet",
        "french_mkt_rf_daily.parquet",
        "french_rf_daily.parquet",
    ]
    for name in required:
        ensure_cache(name)

    size = pd.read_parquet(DATA_DIR / required[0]).replace([-99.99, -999.0, -99.9], np.nan)
    value = pd.read_parquet(DATA_DIR / required[1]).replace([-99.99, -999.0, -99.9], np.nan)
    industry = pd.read_parquet(DATA_DIR / required[2]).replace([-99.99, -999.0, -99.9], np.nan)
    market = pd.read_parquet(DATA_DIR / required[3])["Mkt-RF"].replace([-99.99, -999.0, -99.9], np.nan)
    rf = pd.read_parquet(DATA_DIR / required[4])["RF"].replace([-99.99, -999.0, -99.9], np.nan)

    # French caches store percentage returns. build_monthly_series converts
    # them to decimals, matching the paper's regression coefficient units.
    series: dict[str, pd.DataFrame] = {}
    series["Market"] = build_monthly_series(None, market, rf, is_market=True)
    for label, column in zip(
        ["Size Lo20", "Size Qnt2", "Size Qnt3", "Size Qnt4", "Size Hi20"],
        ["Lo 20", "Qnt 2", "Qnt 3", "Qnt 4", "Hi 20"],
        strict=True,
    ):
        series[label] = build_monthly_series(size[column], market, rf)
    for label, column in zip(
        ["Value Lo20", "Value Qnt2", "Value Qnt3", "Value Qnt4", "Value Hi20"],
        ["Lo 20", "Qnt 2", "Qnt 3", "Qnt 4", "Hi 20"],
        strict=True,
    ):
        series[label] = build_monthly_series(value[column], market, rf)
    for column in industry.columns:
        series[f"Industry {column}"] = build_monthly_series(industry[column], market, rf)
    if len(series) != 21:
        raise ValueError(f"Expected 21 paper series, loaded {len(series)}.")
    return series


def run_full_validation() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Run in-sample HAC fits and recursive OOS forecasts for all 21 series."""
    in_sample_rows = []
    oos_rows = []
    all_series = load_all_series()
    for name, panel in all_series.items():
        insample, _ = fit_in_sample_models(panel["excess_return"], panel["log_rv2"])
        insample.insert(0, "series", name)
        in_sample_rows.append(insample)
        forecasts = recursive_oos_forecasts(panel["excess_return"], panel["log_rv2"])
        if forecasts.empty:
            raise ValueError(f"{name}: recursive OOS produced no forecasts.")
        forecasts.insert(0, "series", name)
        scores = score_oos_forecasts(forecasts)
        scores.insert(0, "series", name)
        oos_rows.append(scores)
        print(f"{name}: OOS forecasts={len(forecasts) // 4}")
    return (
        pd.concat(in_sample_rows, ignore_index=True),
        pd.concat(oos_rows, ignore_index=True),
        pd.concat(
            [
                recursive_oos_forecasts(panel["excess_return"], panel["log_rv2"]).assign(series=name)
                for name, panel in load_all_series().items()
            ],
            ignore_index=True,
        ),
    )


def main() -> None:
    """Run the full 21-series replication and write transparent CSV outputs."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    in_sample_rows = []
    coefficient_rows = []
    oos_score_rows = []
    oos_forecast_rows = []
    all_series = load_all_series()
    for name, panel in all_series.items():
        in_sample, fitted_models = fit_in_sample_models(panel["excess_return"], panel["log_rv2"])
        in_sample.insert(0, "series", name)
        in_sample_rows.append(in_sample)
        for model_name, fitted in fitted_models.items():
            for term, coefficient in fitted.params.items():
                coefficient_rows.append(
                    {
                        "series": name,
                        "model": model_name,
                        "term": term,
                        "coefficient": float(coefficient),
                        "hac_standard_error": float(fitted.bse[term]),
                        "pvalue": float(fitted.pvalues[term]),
                    }
                )

        forecasts = recursive_oos_forecasts(panel["excess_return"], panel["log_rv2"])
        if forecasts.empty:
            raise ValueError(f"{name}: no recursive OOS forecasts.")
        scores = score_oos_forecasts(forecasts)
        scores.insert(0, "series", name)
        oos_score_rows.append(scores)
        forecasts.insert(0, "series", name)
        oos_forecast_rows.append(forecasts)
        print(f"{name}: {len(forecasts) // 4} OOS origins")

    in_sample_all = pd.concat(in_sample_rows, ignore_index=True)
    floor_sensitivity_rows = []
    market_panel = all_series["Market"]
    for floor in (1e-10, 1e-8, 1e-6):
        _, market_fits = fit_in_sample_models(
            market_panel["excess_return"],
            market_panel["log_rv2"],
            epsilon_squared_floor=floor,
        )
        fitted = market_fits["D-MARV"]
        eta1 = float(fitted.params["momentum"])
        eta2 = float(fitted.params["momentum2"])
        floor_sensitivity_rows.append(
            {
                "epsilon_squared_floor": floor,
                "observations": int(fitted.nobs),
                "adjusted_r2": float(fitted.rsquared_adj),
                "rmse": float(np.sqrt(np.mean(np.square(fitted.resid)))),
                "log_epsilon2_coefficient": float(fitted.params["log_epsilon2"]),
                "momentum_coefficient": eta1,
                "momentum2_coefficient": eta2,
                "momentum_turning_point_pct": -eta1 / (2.0 * eta2) * 100.0 if eta2 != 0.0 else np.nan,
            }
        )
    oos_scores_all = pd.concat(oos_score_rows, ignore_index=True)
    oos_forecasts_all = pd.concat(oos_forecast_rows, ignore_index=True)
    in_sample_all.to_csv(RESULTS_DIR / "zakamulin_7116239_insample.csv", index=False)
    pd.DataFrame(floor_sensitivity_rows).to_csv(
        RESULTS_DIR / "zakamulin_7116239_floor_sensitivity.csv", index=False
    )
    pd.DataFrame(coefficient_rows).to_csv(RESULTS_DIR / "zakamulin_7116239_coefficients.csv", index=False)
    oos_scores_all.to_csv(RESULTS_DIR / "zakamulin_7116239_oos_scores.csv", index=False)
    oos_forecasts_all.to_csv(RESULTS_DIR / "zakamulin_7116239_oos_forecasts.csv", index=False)

    summary = oos_scores_all.groupby("model").agg(
        series=("series", "nunique"),
        mean_msfe=("msfe", "mean"),
        mean_mafe=("mafe", "mean"),
    )
    print("\n21-SERIES OOS ARITHMETIC AVERAGES")
    print(summary.to_string(float_format=lambda value: f"{value:.6f}"))
    for loss in ("msfe", "mafe"):
        winners = oos_scores_all.loc[oos_scores_all.groupby("series")[loss].idxmin(), ["series", "model"]]
        print(f"\n{loss.upper()} wins:\n{winners['model'].value_counts().to_string()}")
    print(f"Saved results to {RESULTS_DIR}")


if __name__ == "__main__":
    main()
