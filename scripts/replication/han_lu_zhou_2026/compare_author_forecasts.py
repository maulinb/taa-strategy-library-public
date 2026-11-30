"""Compare local forecast implementations with archived author forecast paths."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT))

import numpy as np
import pandas as pd
from scipy.io import loadmat

from research.sandbox.sandbox_strategy_han_lu_zhou_2026_macro_trends import (
    PAPER_FIRST_OOS_ORIGIN_INDEX,
    PAPER_PREDICTORS,
    expanding_grouped_pcr_combination,
    expanding_grouped_pls_combination,
    expanding_grouped_spcr_combination,
    expanding_univariate_combination,
    historical_mean_forecast,
    moving_average_features,
    out_of_sample_r2,
)


def matlab_string(value) -> str:
    if isinstance(value, bytes):
        return value.decode("utf-8").strip()
    if isinstance(value, np.ndarray):
        if value.size == 1:
            return matlab_string(value.item())
        if value.dtype.kind in {"U", "S"}:
            return "".join(str(part) for part in value.reshape(-1)).strip()
    return str(value).strip()


def load_author_data(data_dir: Path):
    root = data_dir / "extracted" / "Codes" / "Data"
    panel_mat = loadmat(root / "WGpredictors2022.mat", squeeze_me=True)
    trend_mat = loadmat(root / "Data_trend.mat", squeeze_me=True)
    names = [matlab_string(item) for item in np.asarray(panel_mat["varnames"]).reshape(-1)]
    predictors = np.asarray(panel_mat["ECON"], dtype=float)
    target = np.asarray(panel_mat["y"], dtype=float).reshape(-1)
    if predictors.shape != (1153, 14) or len(names) != 14 or target.shape != (1153,):
        raise ValueError(
            f"Unexpected author panel dimensions: ECON={predictors.shape}, "
            f"names={len(names)}, y={target.shape}"
        )
    if tuple(names) != tuple(PAPER_PREDICTORS):
        raise ValueError(f"Author predictor order differs: {names}")
    index = pd.date_range("1926-12-31", periods=1153, freq="ME")
    panel = pd.DataFrame(predictors, index=index, columns=names)
    panel["y"] = target
    return panel, trend_mat


def path_metrics(ours, theirs):
    ours = np.asarray(ours, dtype=float).reshape(-1)
    theirs = np.asarray(theirs, dtype=float).reshape(-1)
    if ours.shape != theirs.shape:
        raise ValueError(f"Forecast path shape mismatch: {ours.shape} vs {theirs.shape}")
    difference = ours - theirs
    return {
        "n": int(len(ours)),
        "max_abs_error": float(np.max(np.abs(difference))),
        "mean_abs_error": float(np.mean(np.abs(difference))),
        "rmse": float(np.sqrt(np.mean(np.square(difference)))),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data-dir", type=Path, default=Path("data/han_lu_zhou_2026")
    )
    args = parser.parse_args()
    panel, archive = load_author_data(args.data_dir)
    target_dates = panel.index[PAPER_FIRST_OOS_ORIGIN_INDEX + 1 :]
    results = {
        "comparison_schema_version": 2,
        "path_comparison": {
            "linear": {},
            "pcr_standardized": {},
            "pls": {},
            "spcr_slope_scaled_reconstruction": {},
            "spcr_sensitivity": {},
        },
        "oos_r2_vs_author_historical_average": {},
    }
    author_linear = np.asarray(archive["FC_Trend_Linear"], dtype=float)
    author_pcr = np.asarray(archive["FC_PCA"], dtype=float)
    author_pls = np.asarray(archive["FC_PLS"], dtype=float)
    author_spcr = np.asarray(archive["FC_SPCA"], dtype=float)
    author_actual = pd.Series(
        np.asarray(archive["actual"], dtype=float).reshape(-1), index=target_dates
    )
    author_benchmark = pd.Series(
        np.asarray(archive["FC_HA"], dtype=float).reshape(-1), index=target_dates
    )
    author_models = {
        "linear": np.asarray(archive["FC_Trend_Linear"], dtype=float),
        "pcr": np.asarray(archive["FC_PCA"], dtype=float),
        "pls": np.asarray(archive["FC_PLS"], dtype=float),
        "lasso": np.asarray(archive["FC_LASSO"], dtype=float),
        "elastic_net": np.asarray(archive["FC_ENET"], dtype=float),
        "sparse_pcr": np.asarray(archive["FC_SPCA"], dtype=float),
        **{
            f"neural_net_{i}": np.asarray(archive[f"FC_NN{i}"], dtype=float)
            for i in range(1, 6)
        },
    }

    for column, lag in enumerate((1, 6, 12, 24, 36)):
        features = moving_average_features(panel, max_lag=lag)
        linear = expanding_univariate_combination(
            features, panel["y"], PAPER_FIRST_OOS_ORIGIN_INDEX
        )
        pcr_standardized = expanding_grouped_pcr_combination(
            features,
            panel["y"],
            max_lag=lag,
            n_components=1,
            first_oos_index=PAPER_FIRST_OOS_ORIGIN_INDEX,
            standardize=True,
        )
        pls = expanding_grouped_pls_combination(
            features,
            panel["y"],
            max_lag=lag,
            first_oos_index=PAPER_FIRST_OOS_ORIGIN_INDEX,
        )
        spcr = expanding_grouped_spcr_combination(
            features,
            panel["y"],
            max_lag=lag,
            n_components=1,
            first_oos_index=PAPER_FIRST_OOS_ORIGIN_INDEX,
        )
        key = f"MA1_to_MA{lag}"
        results["path_comparison"]["linear"][key] = path_metrics(
            linear.loc[target_dates, "forecast"], author_linear[:, column]
        )
        results["path_comparison"]["pcr_standardized"][key] = path_metrics(
            pcr_standardized.loc[target_dates, "forecast"], author_pcr[:, column]
        )
        results["path_comparison"]["pls"][key] = path_metrics(
            pls.loc[target_dates, "forecast"], author_pls[:, column]
        )
        results["path_comparison"]["spcr_slope_scaled_reconstruction"][key] = path_metrics(
            spcr.loc[target_dates, "forecast"], author_spcr[:, column]
        )

        for components in (1, 2, 3):
            if components > lag:
                continue
            spcr_variant = expanding_grouped_spcr_combination(
                features,
                panel["y"],
                max_lag=lag,
                n_components=components,
                first_oos_index=PAPER_FIRST_OOS_ORIGIN_INDEX,
            )
            variant_key = f"J{components}"
            results["path_comparison"]["spcr_sensitivity"].setdefault(
                variant_key, {}
            )[key] = path_metrics(
                spcr_variant.loc[target_dates, "forecast"], author_spcr[:, column]
            )
            results["oos_r2_vs_author_historical_average"].setdefault(
                f"spcr_J{components}", {}
            )[key] = out_of_sample_r2(
                author_actual,
                spcr_variant.loc[target_dates, "forecast"],
                author_benchmark,
            )

        local_forecasts = {
            "linear": linear.loc[target_dates, "forecast"],
            "pcr": pcr_standardized.loc[target_dates, "forecast"],
            "pls": pls.loc[target_dates, "forecast"],
            "spcr_slope_scaled_reconstruction": spcr.loc[target_dates, "forecast"],
        }
        for name, forecast in local_forecasts.items():
            results["oos_r2_vs_author_historical_average"].setdefault(
                name, {}
            )[key] = out_of_sample_r2(author_actual, forecast, author_benchmark)
        for name, forecasts in author_models.items():
            author_forecast = pd.Series(forecasts[:, column], index=target_dates)
            results["oos_r2_vs_author_historical_average"].setdefault(
                f"author_{name}", {}
            )[key] = out_of_sample_r2(
                author_actual, author_forecast, author_benchmark
            )

    output = args.data_dir / "forecast_path_comparison.json"
    output.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))
    print(f"Comparison written to {output}")


if __name__ == "__main__":
    main()
