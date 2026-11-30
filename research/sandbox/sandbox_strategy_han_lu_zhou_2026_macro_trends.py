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
    standardize=True,
):
    """Grouped PCR forecast combination (paper Table 4).

    At each origin, each predictor's MA1..MAL block is centered and
    standardized, then reduced by an SVD fitted only on the expanding
    training window. Its first n_components scores predict next-month
    excess return. The 14 predictor-specific forecasts are averaged equally.

    Standardization is performed within each expanding training window and
    applied to the current observation using those same training moments.
    Set standardize=False only for the centered-only diagnostic variant.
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
            scale = (
                centered.std(axis=0, ddof=0)
                if standardize
                else np.ones(centered.shape[1])
            )
            scale = np.where(scale > np.finfo(float).eps, scale, 1.0)
            centered = centered / scale
            current = (x[t] - mean) / scale
            eigenvalues, eigenvectors = np.linalg.eigh(centered.T @ centered)
            singular_values = np.sqrt(np.maximum(eigenvalues, 0.0))
            threshold = (
                np.finfo(float).eps
                * max(centered.shape)
                * (singular_values[-1] if len(singular_values) else 0.0)
            )
            rank = int(np.sum(singular_values > threshold))
            component_count = min(n_components, rank)
            if component_count == 0:
                continue
            components = eigenvectors[:, -component_count:][:, ::-1].T
            scores = centered @ components.T
            current_score = current @ components.T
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


def expanding_grouped_spcr_combination(
    features,
    target,
    max_lag=12,
    n_components=1,
    first_oos_index=PAPER_FIRST_OOS_ORIGIN_INDEX,
    predictors=PAPER_PREDICTORS,
):
    """Grouped scaled-PCR (S-PCR) forecast combination, labeled reconstruction.

    For each predictor-specific MA1..MAL group, estimate each signal's
    univariate predictive slope against next-month excess return using only
    the expanding training sample. Multiply each centered signal by that
    slope, extract the first J PCs from the scaled group, and estimate an
    OLS forecast on those scores. The 14 group forecasts are equally averaged.

    At origin t, estimate each signal's predictive slope from observed
    pairs (X_s, y_{s+1}) for s < t. Use the observed predictor panel through
    X_t to estimate the centered scaled-PCA basis, then regress the observed
    targets on historical factor scores only and forecast from the current
    factor score. Thus X_t enters factor extraction but y_{t+1} never enters
    estimation. The paper/appendix do not specify numeric J; J=1 is the default
    and the replication script reports J=1,2,3 sensitivity. This is a labeled
    reconstruction until its path is checked against archived FC_SPCA.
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
            if valid.sum() <= n_components or not np.isfinite(x[t]).all():
                continue
            sample = train_x_all[valid]
            response = train_y_all[valid]
            # Huang et al. (2022) sPCA convention: standardize each signal
            # over the predictor panel observable through origin t, estimate
            # its predictive slope against y[s+1] using rows s<t, then
            # winsorize absolute slopes at their within-group 90th percentile.
            available_x = x[: t + 1]
            available_valid = np.isfinite(available_x).all(axis=1)
            if not available_valid[-1]:
                continue
            observed_x = available_x[available_valid]
            x_mean = observed_x.mean(axis=0)
            # Match R stats::sd used by the MATLAB-faithful sPCA port (n-1).
            x_scale = observed_x.std(axis=0, ddof=1)
            x_scale = np.where(x_scale > np.finfo(float).eps, x_scale, 1.0)
            standardized = (observed_x - x_mean) / x_scale

            # Align the scaling regressions as X_s -> y_(s+1); the current
            # predictor row is used for scaling/PCA moments but has no known
            # next-month target and is excluded from slope estimation.
            row_positions = np.flatnonzero(available_valid)
            train_mask = row_positions < t
            train_positions = row_positions[train_mask]
            train_y = y[train_positions + 1]
            train_z = standardized[train_mask]
            if len(train_y) <= n_components:
                continue
            z_mean = train_z.mean(axis=0)
            centered_train = train_z - z_mean
            centered_y = train_y - train_y.mean()
            variance = np.einsum("ij,ij->j", centered_train, centered_train)
            covariance = centered_train.T @ centered_y
            slopes = np.divide(
                covariance,
                variance,
                out=np.zeros_like(covariance),
                where=variance > np.finfo(float).eps,
            )
            if not np.isfinite(slopes).all():
                raise FloatingPointError(
                    f"Non-finite predictive slopes at origin {t}, "
                    f"group {predictors[group_id]}"
                )
            # The MATLAB-faithful convention uses absolute predictive slopes
            # and winsorizes at the 90th percentile (R quantile type=1).
            slopes = np.abs(slopes)
            cap = float(np.quantile(slopes, 0.90, method="inverted_cdf"))
            slopes = np.minimum(slopes, cap)

            scaled_available = standardized * slopes
            if not np.isfinite(scaled_available).all():
                raise FloatingPointError(
                    f"Non-finite slope-scaled predictor block at origin {t}, "
                    f"group {predictors[group_id]}"
                )

            # Huang et al. extract factors from the T x T matrix
            # X_scaled X_scaled'. Its nonzero eigenvectors are the left
            # singular vectors of X_scaled. Compute the equivalent small
            # L x L eigensystem instead, then recover U = X_scaled V / s.
            # This is algebraically identical for nonzero components and
            # avoids repeated O(T^3) decompositions in the expanding loop.
            gram = scaled_available.T @ scaled_available
            eigenvalues, eigenvectors = np.linalg.eigh(gram)
            order = np.argsort(eigenvalues)[::-1]
            eigenvalues = np.maximum(eigenvalues[order], 0.0)
            singular_values = np.sqrt(eigenvalues)
            threshold = (
                np.finfo(float).eps
                * max(scaled_available.shape)
                * (singular_values[0] if len(singular_values) else 0.0)
            )
            rank = int(np.sum(singular_values > threshold))
            component_count = min(n_components, rank)
            if component_count == 0:
                continue
            right_vectors = eigenvectors[:, order[:component_count]]
            factors = (
                np.sqrt(len(standardized))
                * (scaled_available @ right_vectors)
                / singular_values[:component_count]
            )
            score_by_row = np.full((t + 1, component_count), np.nan)
            score_by_row[available_valid] = factors
            train_valid = valid & available_valid[:t]
            train_scores = score_by_row[:t][train_valid]
            response = train_y_all[train_valid]
            current_score = score_by_row[t]
            design = np.column_stack([np.ones(len(train_scores)), train_scores])
            beta, *_ = np.linalg.lstsq(design, response, rcond=None)
            forecasts[t + 1, group_id] = beta[0] + current_score @ beta[1:]

    individual = pd.DataFrame(
        forecasts,
        index=features.index,
        columns=[f"forecast__SPCR__{predictor}" for predictor in predictors],
    )
    combined = individual.mean(axis=1, skipna=False).rename("forecast")
    return pd.concat([combined, individual], axis=1)
