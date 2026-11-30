"""Recursive AIC model selection and size-premium timing for SSRN 1951931.

The input predictor panel must already be aligned to the SMB target month:
row t contains predictors observed at the end of month t-1 and predicts SMB_t.
This explicit alignment makes the one-month forecast/holding timing auditable.
"""
from __future__ import annotations

from itertools import combinations

import numpy as np
import pandas as pd

PAPER_PREDICTORS = ("SMB_LAG", "MKT", "YLD", "HML", "MOM", "DEF", "TBL", "TRM", "INF")
INITIAL_ESTIMATION_MONTHS = 240


def select_aic_model(
    predictors: pd.DataFrame,
    target: pd.Series,
) -> dict[str, object]:
    """Select the minimum-AIC OLS subset, including the intercept-only model."""
    x = predictors.astype(float)
    y = target.astype(float).reindex(x.index)
    if x.empty or x.columns.has_duplicates:
        raise ValueError("Predictors must be nonempty and have unique column names.")
    if not x.index.equals(y.index):
        raise ValueError("Predictor and target indexes must match.")
    if not np.isfinite(x.to_numpy()).all() or not np.isfinite(y.to_numpy()).all():
        raise ValueError("AIC selection requires a complete finite training sample.")

    nobs, n_predictors = x.shape
    best: dict[str, object] | None = None
    names = tuple(str(name) for name in x.columns)
    for subset_size in range(n_predictors + 1):
        for subset in combinations(names, subset_size):
            design = (
                np.column_stack([np.ones(nobs), x.loc[:, list(subset)].to_numpy()])
                if subset
                else np.ones((nobs, 1))
            )
            if nobs <= design.shape[1] + 1:
                continue
            coefficients, _, rank, _ = np.linalg.lstsq(design, y.to_numpy(), rcond=None)
            if rank < design.shape[1]:
                continue
            residuals = y.to_numpy() - design @ coefficients
            rss = max(float(residuals @ residuals), np.finfo(float).tiny)
            parameter_count = design.shape[1] + 1  # regression coefficients + variance
            aic = float(nobs * np.log(rss / nobs) + 2.0 * parameter_count)
            candidate = {
                "predictors": tuple(subset),
                "intercept": float(coefficients[0]),
                "coefficients": tuple(float(value) for value in coefficients[1:]),
                "aic": aic,
                "n_train": int(nobs),
            }
            if best is None or aic < float(best["aic"]) - 1e-10:
                best = candidate
            elif abs(aic - float(best["aic"])) <= 1e-10:
                # Deterministic tie-break: fewer predictors, then lexicographic order.
                old_subset = tuple(best["predictors"])
                if (len(subset), subset) < (len(old_subset), old_subset):
                    best = candidate
    if best is None:
        raise ValueError("No full-rank candidate model could be estimated.")
    return best


def predict_from_aic_model(
    model: dict[str, object],
    predictor_row: pd.Series,
) -> float:
    """Apply a selected model to one point-in-time predictor row."""
    names = tuple(model["predictors"])
    values = predictor_row.reindex(names).to_numpy(dtype=float)
    if not np.isfinite(values).all():
        raise ValueError("Current predictor row contains missing or non-finite values.")
    coefficients = np.asarray(model["coefficients"], dtype=float)
    return float(model["intercept"] + values @ coefficients)


def recursive_aic_forecasts(
    predictors: pd.DataFrame,
    smb: pd.Series,
    initial_window: int = INITIAL_ESTIMATION_MONTHS,
    min_train_observations: int | None = None,
) -> pd.DataFrame:
    """Expanding-window, one-month-ahead SMB forecasts with recursive AIC selection.

    Predictors must be lag-aligned to the target month: X[t] contains only
    information observed by the end of t-1. At forecast date t, training targets
    and their lagged predictors are used only through t-1.

    initial_window fixes the first calendar-month forecast origin.
    min_train_observations optionally permits a documented number of complete
    cases below that calendar-window length when a source series has a known
    boundary gap. It never changes the forecast origin or fills data.
    """
    x = predictors.astype(float).sort_index()
    y = smb.astype(float).reindex(x.index)
    if initial_window < 10:
        raise ValueError("initial_window must be at least 10 observations.")
    minimum = (
        initial_window
        if min_train_observations is None
        else int(min_train_observations)
    )
    if not 1 <= minimum <= initial_window:
        raise ValueError("min_train_observations must be between 1 and initial_window.")
    if x.columns.has_duplicates:
        raise ValueError("Predictor column names must be unique.")

    rows = []
    for forecast_position in range(initial_window, len(x)):
        train_x = x.iloc[:forecast_position]
        train_y = y.iloc[:forecast_position]
        complete = train_x.notna().all(axis=1) & train_y.notna()
        train_x = train_x.loc[complete]
        train_y = train_y.loc[complete]
        current_x = x.iloc[forecast_position]
        if len(train_y) < minimum or not current_x.notna().all():
            continue
        if not np.isfinite(train_x.to_numpy()).all() or not np.isfinite(train_y.to_numpy()).all():
            continue
        model = select_aic_model(train_x, train_y)
        forecast = predict_from_aic_model(model, current_x)
        rows.append(
            {
                "date": x.index[forecast_position],
                "forecast_smb": forecast,
                "historical_mean_forecast": float(train_y.mean()),
                "actual_smb": y.iloc[forecast_position],
                "selected_predictors": ",".join(model["predictors"]),
                "aic": model["aic"],
                "n_train": model["n_train"],
            }
        )
    if not rows:
        return pd.DataFrame(
            columns=[
                "forecast_smb",
                "actual_smb",
                "selected_predictors",
                "aic",
                "n_train",
            ],
            index=pd.DatetimeIndex([], name=x.index.name),
        )
    return pd.DataFrame(rows).set_index("date").sort_index()


def active_size_decile_returns(
    forecasts: pd.DataFrame,
    size_decile_returns: pd.DataFrame,
    small_deciles: tuple[str, ...] = ("S1", "S2", "S3", "S4", "S5"),
    large_decile: str = "S10",
) -> pd.DataFrame:
    """Create five long-only S_i/S10 switches using the forecast for that month."""
    if large_decile not in size_decile_returns:
        raise KeyError(f"Missing large-stock decile {large_decile}.")
    missing = [name for name in small_deciles if name not in size_decile_returns]
    if missing:
        raise KeyError(f"Missing small-stock deciles: {missing}")
    forecast = forecasts["forecast_smb"].reindex(size_decile_returns.index)
    active = {}
    forecast_available = forecast.notna()
    for decile in small_deciles:
        switched = size_decile_returns[decile].where(forecast > 0.0, size_decile_returns[large_decile])
        active[f"{decile}_switch"] = switched.where(forecast_available)
    return pd.DataFrame(active, index=size_decile_returns.index)


def active_size_decile_backtest(
    forecasts: pd.DataFrame,
    size_decile_returns: pd.DataFrame,
    small_deciles: tuple[str, ...] = ("S1", "S2", "S3", "S4", "S5"),
    large_decile: str = "S10",
    round_trip_cost: float = 0.5,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return gross/net S_i-vs-S10 returns and per-switch costs.

    Returns and round_trip_cost use the same units. The paper assumes a 0.5%
    round-trip cost; because this runner's French returns are percentage
    points, its default is 0.5. A switch trades out of one 100% sleeve and
    into the other, so the full round-trip cost is charged once on a signal
    change. The first forecasted position is the initial portfolio state and
    is not charged an artificial entry cost.
    """
    if not np.isfinite(round_trip_cost) or not 0.0 <= round_trip_cost < 100.0:
        raise ValueError("round_trip_cost must be finite and lie in [0, 100).")
    gross = active_size_decile_returns(
        forecasts,
        size_decile_returns,
        small_deciles=small_deciles,
        large_decile=large_decile,
    )
    forecast = forecasts["forecast_smb"].reindex(size_decile_returns.index)
    target_small = forecast.gt(0.0).where(forecast.notna())
    previous_target = target_small.shift(1)
    switched = target_small.ne(previous_target) & target_small.notna() & previous_target.notna()
    costs = pd.DataFrame(index=size_decile_returns.index)
    net = pd.DataFrame(index=size_decile_returns.index)
    for decile in small_deciles:
        name = f"{decile}_switch"
        costs[name] = switched.astype(float) * float(round_trip_cost)
        net[name] = gross[name] - costs[name]
    return gross, net, costs
