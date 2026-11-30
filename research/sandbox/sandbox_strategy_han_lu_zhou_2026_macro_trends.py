"""Han, Lu & Zhou (2026): expanding linear, grouped-PCR, and grouped-PLS macro-trend forecasts.

Forecasting module only, not an investable strategy. At month t, trailing
predictor levels/moving averages forecast market excess return at t+1.
"""

import numpy as np
import pandas as pd

PAPER_PREDICTORS = (
    "DP",
    "DY",
    "EP",
    "DE",
    "BM",
    "NTIS",
    "TBL",
    "LTY",
    "LTR",
    "TMS",
    "DFY",
    "DFR",
    "INFL",
    "SVAR",
)
PAPER_FIRST_OOS_ORIGIN_INDEX = 456
# Backwards-compatible alias; this is the signal/origin row, not target row.
PAPER_FIRST_OOS_INDEX = PAPER_FIRST_OOS_ORIGIN_INDEX


def validate_panel(panel, predictors=PAPER_PREDICTORS, target="y"):
    required = list(predictors) + [target]
    missing = [column for column in required if column not in panel.columns]
    if missing:
        raise ValueError("Missing required columns: %s" % missing)
    out = panel.loc[:, required].copy()
    out.index = pd.to_datetime(out.index)
    out = out.sort_index()
    if out.index.has_duplicates:
        raise ValueError("Duplicate monthly dates.")
    if out.isna().any().any() or not np.isfinite(out.to_numpy(dtype=float)).all():
        raise ValueError("Missing or non-finite panel values; resolve explicitly.")
    return out.astype(float)


def moving_average_features(panel, max_lag=12, predictors=PAPER_PREDICTORS):
    if not isinstance(max_lag, int) or max_lag < 1:
        raise ValueError("max_lag must be a positive integer.")
    x = panel.loc[:, list(predictors)].astype(float)
    blocks = [x.add_suffix("__MA1")]
    for lag in range(2, max_lag + 1):
        blocks.append(
            x.rolling(lag, min_periods=lag).mean().add_suffix("__MA%d" % lag)
        )
    return pd.concat(blocks, axis=1)


def expanding_univariate_combination(
    features, target, first_oos_index=PAPER_FIRST_OOS_ORIGIN_INDEX
):
    """At origin t, train on (x_s,y_s+1), s<t; predict y_t+1.

    first_oos_index is the origin row. For January 1965, the origin is
    December 1964 (row 456), and the target is row 457.
    """
    if not features.index.equals(target.index):
        raise ValueError("Feature and target indices must match.")
    if first_oos_index < 2 or first_oos_index >= len(target):
        raise ValueError("Invalid first_oos_index.")
    x, y = features.to_numpy(float), target.to_numpy(float)
    pred = np.full((len(target), x.shape[1]), np.nan)
    for t in range(first_oos_index, len(target) - 1):
        train_y = y[1 : t + 1]
        train_x = x[:t]
        for j in range(x.shape[1]):
            valid = np.isfinite(train_x[:, j]) & np.isfinite(train_y)
            if valid.sum() < 2 or not np.isfinite(x[t, j]):
                continue
            design = np.column_stack([np.ones(valid.sum()), train_x[valid, j]])
            beta, *_ = np.linalg.lstsq(design, train_y[valid], rcond=None)
            pred[t + 1, j] = beta[0] + beta[1] * x[t, j]
    individual = pd.DataFrame(
        pred, index=features.index, columns=features.columns
    )
    combined = individual.mean(axis=1, skipna=False).rename("forecast")
    return pd.concat([combined, individual.add_prefix("forecast__")], axis=1)


def expanding_grouped_pcr_combination(
    features,
    target,
    max_lag=12,
    n_components=1,
    first_oos_index=PAPER_FIRST_OOS_ORIGIN_INDEX,
    predictors=PAPER_PREDICTORS,
):
    """Grouped PCR forecast combination (paper Table 4).

    At each origin, each predictor's MA1..MAL block is centered and reduced
    by an SVD fitted only on the expanding training window. Its first
    n_components scores predict next-month excess return. The 14
    predictor-specific forecasts are averaged equally.
    """
    if not features.index.equals(target.index):
        raise ValueError("Feature and target indices must match.")
    if not isinstance(max_lag, int) or max_lag < 1:
        raise ValueError("max_lag must be a positive integer.")
    if (
        not isinstance(n_components, int)
        or n_components < 1
        or n_components > max_lag
    ):
        raise ValueError("n_components must be between 1 and max_lag.")
    if first_oos_index < 2 or first_oos_index >= len(target):
        raise ValueError("Invalid first_oos_index.")
    groups = []
    for predictor in predictors:
        columns = [
            f"{predictor}__MA{lag}" for lag in range(1, max_lag + 1)
        ]
        missing = [column for column in columns if column not in features]
        if missing:
            raise ValueError(
                f"Missing grouped trend columns for {predictor}: {missing}"
            )
        groups.append(features.loc[:, columns].to_numpy(dtype=float))

    y = target.to_numpy(dtype=float)
    forecasts = np.full((len(target), len(groups)), np.nan)
    for t in range(first_oos_index, len(target) - 1):
        train_y = y[1 : t + 1]
        for group_id, x in enumerate(groups):
            train_x = x[:t]
            valid = np.isfinite(train_y) & np.isfinite(train_x).all(axis=1)
            if valid.sum() <= n_components or not np.isfinite(x[t]).all():
                continue
            sample = train_x[valid]
            mean = sample.mean(axis=0)
            centered = sample - mean
            _, singular_values, vt = np.linalg.svd(
                centered, full_matrices=False
            )
            threshold = (
                np.finfo(float).eps
                * max(centered.shape)
                * (
                    singular_values[0]
                    if len(singular_values)
                    else 0.0
                )
            )
            rank = int(np.sum(singular_values > threshold))
            components = vt[: min(n_components, rank)]
            if components.shape[0] == 0:
                continue
            scores = centered @ components.T
            current_score = (x[t] - mean) @ components.T
            design = np.column_stack([np.ones(len(scores)), scores])
            beta, *_ = np.linalg.lstsq(design, train_y[valid], rcond=None)
            forecasts[t + 1, group_id] = (
                beta[0] + current_score @ beta[1:]
            )

    individual = pd.DataFrame(
        forecasts,
        index=features.index,
        columns=[f"forecast__PCR__{predictor}" for predictor in predictors],
    )
    combined = individual.mean(axis=1, skipna=False).rename("forecast")
    return pd.concat([combined, individual], axis=1)



def expanding_grouped_pls_combination(
    features,
    target,
    max_lag=12,
    first_oos_index=PAPER_FIRST_OOS_ORIGIN_INDEX,
    predictors=PAPER_PREDICTORS,
):
    """Grouped one-factor PLS using the appendix's two-step OLS construction.

    For each predictor's MA ladder, first estimate univariate predictive OLS
    slopes for every column. Use those slopes as weights for a single
    predictor-specific latent score, then regress next-month returns on that
    score. Average the 14 forecasts. All steps are re-estimated at each
    expanding origin using only information then available.
    """
    if not features.index.equals(target.index):
        raise ValueError("Feature and target indices must match.")
    if not isinstance(max_lag, int) or max_lag < 1:
        raise ValueError("max_lag must be a positive integer.")
    if first_oos_index < 2 or first_oos_index >= len(target):
        raise ValueError("Invalid first_oos_index.")
    groups = []
    for predictor in predictors:
        columns = [
            f"{predictor}__MA{lag}" for lag in range(1, max_lag + 1)
        ]
        missing = [column for column in columns if column not in features]
        if missing:
            raise ValueError(
                f"Missing grouped trend columns for {predictor}: {missing}"
            )
        groups.append(features.loc[:, columns].to_numpy(dtype=float))

    y = target.to_numpy(dtype=float)
    forecasts = np.full((len(target), len(groups)), np.nan)
    for t in range(first_oos_index, len(target) - 1):
        train_y = y[1 : t + 1]
        for group_id, x in enumerate(groups):
            train_x = x[:t]
            valid = np.isfinite(train_y) & np.isfinite(train_x).all(axis=1)
            if valid.sum() < 2 or not np.isfinite(x[t]).all():
                continue
            x_train = train_x[valid]
            y_train = train_y[valid]
            centered_x = x_train - x_train.mean(axis=0)
            centered_y = y_train - y_train.mean()
            variances = np.square(centered_x).sum(axis=0)
            slopes = np.divide(
                centered_x.T @ centered_y,
                variances,
                out=np.zeros(x_train.shape[1], dtype=float),
                where=variances > np.finfo(float).eps,
            )
            train_score = x_train @ slopes
            current_score = float(x[t] @ slopes)
            score_design = np.column_stack(
                [np.ones(len(train_score)), train_score]
            )
            beta, *_ = np.linalg.lstsq(score_design, y_train, rcond=None)
            forecasts[t + 1, group_id] = beta[0] + beta[1] * current_score

    individual = pd.DataFrame(
        forecasts,
        index=features.index,
        columns=[f"forecast__PLS__{predictor}" for predictor in predictors],
    )
    combined = individual.mean(axis=1, skipna=False).rename("forecast")
    return pd.concat([combined, individual], axis=1)



def expanding_grouped_pls_combination(
    features,
    target,
    max_lag=12,
    first_oos_index=PAPER_FIRST_OOS_ORIGIN_INDEX,
    predictors=PAPER_PREDICTORS,
):
    """Grouped one-factor PLS forecast combination (paper Table 4).

    For each predictor, the MA1..MAL block is centered on the expanding
    training window. The first PLS direction is proportional to X' y, the
    single-response PLS1 direction. Its scores enter a second-stage OLS
    regression with an intercept. The 14 predictor-specific forecasts are
    averaged equally. All centering and weights are estimated at origin t
    using only target observations through t.
    """
    if not features.index.equals(target.index):
        raise ValueError("Feature and target indices must match.")
    if not isinstance(max_lag, int) or max_lag < 1:
        raise ValueError("max_lag must be a positive integer.")
    if first_oos_index < 2 or first_oos_index >= len(target):
        raise ValueError("Invalid first_oos_index.")

    groups = []
    for predictor in predictors:
        columns = [f"{predictor}__MA{lag}" for lag in range(1, max_lag + 1)]
        missing = [column for column in columns if column not in features]
        if missing:
            raise ValueError(
                f"Missing grouped trend columns for {predictor}: {missing}"
            )
        groups.append(features.loc[:, columns].to_numpy(dtype=float))

    y = target.to_numpy(dtype=float)
    forecasts = np.full((len(target), len(groups)), np.nan)
    for t in range(first_oos_index, len(target) - 1):
        train_y_all = y[1 : t + 1]
        for group_id, x in enumerate(groups):
            train_x_all = x[:t]
            valid = np.isfinite(train_y_all) & np.isfinite(train_x_all).all(axis=1)
            if valid.sum() < 2 or not np.isfinite(x[t]).all():
                continue
            sample = train_x_all[valid]
            response = train_y_all[valid]
            x_mean = sample.mean(axis=0)
            y_mean = float(response.mean())
            centered_x = sample - x_mean
            centered_y = response - y_mean
            direction = centered_x.T @ centered_y
            norm = float(np.linalg.norm(direction))
            if not np.isfinite(norm) or norm <= np.finfo(float).eps:
                continue
            direction = direction / norm
            scores = centered_x @ direction
            current_score = float((x[t] - x_mean) @ direction)
            design = np.column_stack([np.ones(len(scores)), scores])
            beta, *_ = np.linalg.lstsq(design, response, rcond=None)
            forecasts[t + 1, group_id] = beta[0] + beta[1] * current_score

    individual = pd.DataFrame(
        forecasts,
        index=features.index,
        columns=[f"forecast__PLS__{predictor}" for predictor in predictors],
    )
    combined = individual.mean(axis=1, skipna=False).rename("forecast")
    return pd.concat([combined, individual], axis=1)


def historical_mean_forecast(
    target, first_oos_index=PAPER_FIRST_OOS_ORIGIN_INDEX
):
    out = pd.Series(np.nan, index=target.index, name="historical_mean")
    for t in range(first_oos_index, len(target) - 1):
        out.iloc[t + 1] = target.iloc[: t + 1].mean()
    return out


def out_of_sample_r2(actual, forecast, benchmark):
    frame = pd.concat(
        [
            actual.rename("y"),
            forecast.rename("f"),
            benchmark.rename("b"),
        ],
        axis=1,
    ).dropna()
    if len(frame) < 2:
        raise ValueError("At least two common OOS observations are required.")
    denom = np.square(frame.y - frame.b).sum()
    if denom <= 0:
        raise ValueError("Benchmark errors have zero sum of squares.")
    return float(1.0 - np.square(frame.y - frame.f).sum() / denom)


def run_linear_trend_forecast(
    panel, max_lag=12, first_oos_index=PAPER_FIRST_OOS_ORIGIN_INDEX
):
    data = validate_panel(panel)
    features = moving_average_features(data, max_lag=max_lag)
    forecasts = expanding_univariate_combination(
        features, data["y"], first_oos_index
    )
    benchmark = historical_mean_forecast(data["y"], first_oos_index)
    frame = pd.concat(
        [data["y"].rename("actual"), forecasts["forecast"], benchmark], axis=1
    ).dropna()
    return {
        "forecast_frame": frame,
        "individual_forecasts": forecasts,
        "r2_os": out_of_sample_r2(
            frame.actual, frame.forecast, frame.historical_mean
        ),
        "n_oos": len(frame),
        "max_lag": max_lag,
        "first_oos_index": first_oos_index,
    }
