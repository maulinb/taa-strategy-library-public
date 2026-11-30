"""Han, Lu & Zhou (2026): expanding linear macro-trend forecast combination.

Forecasting module only, not an investable strategy. At month t, trailing
predictor levels/moving averages forecast market excess return at t+1.
"""
import numpy as np
import pandas as pd

PAPER_PREDICTORS = ("DP","DY","EP","DE","BM","NTIS","TBL","LTY","LTR","TMS","DFY","DFR","INFL","SVAR")
PAPER_FIRST_OOS_ORIGIN_INDEX = 456
# Backwards-compatible alias; this is the signal/origin row, not target row.
PAPER_FIRST_OOS_INDEX = PAPER_FIRST_OOS_ORIGIN_INDEX


def validate_panel(panel, predictors=PAPER_PREDICTORS, target="y"):
    required = list(predictors) + [target]
    missing = [c for c in required if c not in panel.columns]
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
        blocks.append(x.rolling(lag, min_periods=lag).mean().add_suffix("__MA%d" % lag))
    return pd.concat(blocks, axis=1)


def expanding_univariate_combination(features, target, first_oos_index=PAPER_FIRST_OOS_ORIGIN_INDEX):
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
    for t in range(first_oos_index, len(target)-1):
        train_y = y[1:t+1]
        train_x = x[:t]
        for j in range(x.shape[1]):
            valid = np.isfinite(train_x[:,j]) & np.isfinite(train_y)
            if valid.sum() < 2 or not np.isfinite(x[t,j]):
                continue
            design = np.column_stack([np.ones(valid.sum()), train_x[valid,j]])
            beta, *_ = np.linalg.lstsq(design, train_y[valid], rcond=None)
            pred[t+1,j] = beta[0] + beta[1]*x[t,j]
    individual = pd.DataFrame(pred, index=features.index, columns=features.columns)
    combined = individual.mean(axis=1, skipna=False).rename("forecast")
    return pd.concat([combined, individual.add_prefix("forecast__")], axis=1)


def historical_mean_forecast(target, first_oos_index=PAPER_FIRST_OOS_ORIGIN_INDEX):
    out = pd.Series(np.nan, index=target.index, name="historical_mean")
    for t in range(first_oos_index, len(target)-1):
        out.iloc[t+1] = target.iloc[:t+1].mean()
    return out


def out_of_sample_r2(actual, forecast, benchmark):
    frame = pd.concat([actual.rename("y"), forecast.rename("f"), benchmark.rename("b")], axis=1).dropna()
    if len(frame) < 2:
        raise ValueError("At least two common OOS observations are required.")
    denom = np.square(frame.y-frame.b).sum()
    if denom <= 0:
        raise ValueError("Benchmark errors have zero sum of squares.")
    return float(1.0 - np.square(frame.y-frame.f).sum()/denom)


def run_linear_trend_forecast(panel, max_lag=12, first_oos_index=PAPER_FIRST_OOS_ORIGIN_INDEX):
    data = validate_panel(panel)
    features = moving_average_features(data, max_lag=max_lag)
    forecasts = expanding_univariate_combination(features, data["y"], first_oos_index)
    benchmark = historical_mean_forecast(data["y"], first_oos_index)
    frame = pd.concat([data["y"].rename("actual"), forecasts["forecast"], benchmark], axis=1).dropna()
    return {"forecast_frame": frame, "individual_forecasts": forecasts,
            "r2_os": out_of_sample_r2(frame.actual, frame.forecast, frame.historical_mean),
            "n_oos": len(frame), "max_lag": max_lag, "first_oos_index": first_oos_index}
