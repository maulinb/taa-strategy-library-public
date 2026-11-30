#!/usr/bin/env python3
"""Reproduce the 18-French-portfolio experiment in Zakamulin (2026), SSRN 6376479.

The portfolio implementation follows Section 9: regimes are detected
separately for each constituent portfolio, signals are lagged one month,
and diversified returns are equal-weighted across constituent portfolios.
"""

from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
# Direct execution (python research/sandbox/...) puts only this script's
# directory at sys.path[0]. Prepend the repository root before importing the
# local data package so an unrelated installed package named "data" cannot
# shadow data/ensure_cache.py. This keeps the script Spyder/direct-run friendly.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from data.ensure_cache import ensure_cache
from data.pull_french_6376479_monthly import DATASETS as FRENCH_DATASETS

DATA_DIR = ROOT / "data"
RESULTS_DIR = Path(__file__).resolve().parent / "results"

TRAIN_START = "1963-07-31"
TRAIN_END = "1997-12-31"
OOS_START = "1998-01-31"
OOS_END = "2025-12-31"

STRATEGIES = ("TSM_2state", "OPT_2state", "DSM_4state", "OPT_4state")

# Table 8 values in the same dataset order as Table 1 and DATASETS above:
# TSM(2-state), OPT(2-state), OPT-TSM, DSM(4-state), OPT(4-state), OPT-DSM.
PAPER_TABLE8 = {
    "size_beme": (0.157, 0.480, 0.324, 0.449, 0.579, 0.130),
    "size_accruals": (0.202, 0.489, 0.287, 0.518, 0.575, 0.057),
    "size_beta": (0.181, 0.526, 0.344, 0.458, 0.590, 0.133),
    "size_investment": (0.152, 0.498, 0.347, 0.474, 0.621, 0.146),
    "size_net_share_issues": (0.193, 0.513, 0.320, 0.516, 0.620, 0.105),
    "size_op": (0.182, 0.480, 0.297, 0.518, 0.624, 0.106),
    "size_short_reversal": (0.113, 0.443, 0.330, 0.458, 0.642, 0.184),
    "size_momentum": (0.175, 0.494, 0.319, 0.487, 0.638, 0.151),
    "size_long_reversal": (0.122, 0.509, 0.387, 0.443, 0.612, 0.168),
    "size_residual_variance": (0.198, 0.412, 0.214, 0.550, 0.708, 0.158),
    "size_variance": (0.190, 0.536, 0.346, 0.523, 0.688, 0.166),
    "op_investment": (0.346, 0.576, 0.230, 0.501, 0.605, 0.104),
    "beme_op": (0.331, 0.384, 0.053, 0.490, 0.592, 0.102),
    "beme_investment": (0.267, 0.570, 0.304, 0.531, 0.639, 0.108),
    "industry": (0.283, 0.558, 0.275, 0.497, 0.660, 0.163),
    "size_beme_investment": (0.164, 0.519, 0.355, 0.484, 0.607, 0.123),
    "size_beme_op": (0.229, 0.563, 0.335, 0.487, 0.665, 0.178),
    "size_op_investment": (0.253, 0.563, 0.309, 0.540, 0.635, 0.095),
}
PAPER_AVERAGE = {
    "TSM_2state": 0.208,
    "OPT_2state": 0.506,
    "DIF_2state": 0.299,
    "DSM_4state": 0.496,
    "OPT_4state": 0.628,
    "DIF_4state": 0.132,
}


def load_monthly_inputs() -> tuple[dict[str, pd.DataFrame], pd.Series]:
    """Load 18 value-weighted French panels and the French monthly RF series."""
    panels: dict[str, pd.DataFrame] = {}
    for key, (filename, _, _, _) in FRENCH_DATASETS.items():
        path = ensure_cache(filename)
        panel = pd.read_parquet(path).sort_index()
        # Preserve pre-training history for the trailing 12-month signal.
        # Training/holdout masks are applied only after signals are constructed.
        panel = panel.loc[:OOS_END].astype(float)
        if panel.empty:
            raise ValueError(f"{key}: no data in the July-1963 to December-2025 sample.")
        expected_columns = FRENCH_DATASETS[key][2]
        if panel.shape[1] != expected_columns:
            raise ValueError(
                f"{key}: expected {expected_columns} portfolios, found {panel.shape[1]}."
            )
        panels[key] = panel

    rf_path = ensure_cache("french_ff3_monthly.parquet")
    ff3 = pd.read_parquet(rf_path).sort_index()
    if "RF" not in ff3:
        raise ValueError("French FF3 monthly file has no RF column.")
    risk_free = pd.to_numeric(ff3["RF"], errors="coerce").copy()
    risk_free = risk_free.replace([-99.99, -999.0, -99.0], np.nan) / 100.0
    # FF3 dates are month-start; French portfolio archives are month-end.
    risk_free.index = risk_free.index.to_period("M").to_timestamp("M")
    risk_free = risk_free.loc[:OOS_END]
    return panels, risk_free


def classify_asset_regimes(
    asset_excess_returns: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Create per-asset slow/fast signals and 2-/4-state labels at month t."""
    excess = asset_excess_returns.astype(float).sort_index()
    # Table 2/5 parity audit confirms the paper's 12-month cumulative
    # excess-return signal is the arithmetic sum, not compounded returns.
    slow_cumulative = excess.rolling(12, min_periods=12).sum()
    slow_signal = pd.DataFrame(
        np.where(slow_cumulative > 0.0, 1.0, -1.0),
        index=excess.index,
        columns=excess.columns,
    ).where(slow_cumulative.notna())
    fast_signal = pd.DataFrame(
        np.where(excess > 0.0, 1.0, -1.0),
        index=excess.index,
        columns=excess.columns,
    ).where(excess.notna())

    regimes2 = pd.DataFrame(
        np.where(slow_cumulative > 0.0, 0.0, 1.0),
        index=excess.index,
        columns=excess.columns,
    ).where(slow_cumulative.notna())
    conditions = [
        (slow_signal > 0.0) & (fast_signal > 0.0),
        (slow_signal > 0.0) & (fast_signal < 0.0),
        (slow_signal < 0.0) & (fast_signal < 0.0),
        (slow_signal < 0.0) & (fast_signal > 0.0),
    ]
    regimes4 = pd.DataFrame(
        np.select(conditions, [0.0, 1.0, 2.0, 3.0], default=np.nan),
        index=excess.index,
        columns=excess.columns,
    )
    return slow_signal, fast_signal, regimes2, regimes4


def estimate_optimal_exposures(
    asset_excess_returns: pd.DataFrame,
    prior_regimes: pd.DataFrame,
    n_states: int,
    train_start: str = TRAIN_START,
    train_end: str = TRAIN_END,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Estimate per-asset/state m_s/q_s exposures and normalize by max positive."""
    returns = asset_excess_returns.astype(float)
    prior = prior_regimes.reindex_like(returns)
    train_mask = (returns.index >= train_start) & (returns.index <= train_end)
    weights = pd.DataFrame(
        0.0, index=returns.columns, columns=range(n_states), dtype=float
    )
    counts = pd.DataFrame(
        0, index=returns.columns, columns=range(n_states), dtype=int
    )
    for asset in returns.columns:
        scores = np.full(n_states, np.nan, dtype=float)
        for state in range(n_states):
            mask = train_mask & prior[asset].eq(state).to_numpy() & returns[asset].notna().to_numpy()
            sample = returns.loc[mask, asset].to_numpy(dtype=float)
            counts.loc[asset, state] = len(sample)
            if len(sample) < 2:
                continue
            second_moment = float(np.mean(np.square(sample)))
            if second_moment > 0.0:
                scores[state] = float(np.mean(sample)) / second_moment
        positive = scores[np.isfinite(scores) & (scores > 0.0)]
        if len(positive):
            normalized = scores / float(positive.max())
            weights.loc[asset] = np.clip(
                np.nan_to_num(normalized, nan=0.0, posinf=0.0, neginf=0.0),
                -1.0,
                1.0,
            )
    return weights, counts


def estimate_dsm_mixing_coefficients(
    asset_excess_returns: pd.DataFrame,
    prior_regimes4: pd.DataFrame,
    prior_slow_signal: pd.DataFrame,
    prior_fast_signal: pd.DataFrame,
    train_start: str = TRAIN_START,
    train_end: str = TRAIN_END,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Estimate asset-specific correction/rebound mix coefficients in [0,1].

    For each asset, choose the two coefficients jointly to maximize that
    asset's unconditional in-sample Sharpe. In bull/bear states slow and fast
    signals agree, so the coefficient is immaterial and is set to 0.5.
    """
    returns = asset_excess_returns.astype(float)
    regimes = prior_regimes4.reindex_like(returns)
    slow = prior_slow_signal.reindex_like(returns)
    fast = prior_fast_signal.reindex_like(returns)
    train_mask = (returns.index >= train_start) & (returns.index <= train_end)
    coefficients = pd.DataFrame(
        0.5, index=returns.columns, columns=range(4), dtype=float
    )
    state_counts = pd.DataFrame(
        0, index=returns.columns, columns=range(4), dtype=int
    )

    for asset in returns.columns:
        mask = (
            train_mask
            & regimes[asset].notna().to_numpy()
            & returns[asset].notna().to_numpy()
            & slow[asset].notna().to_numpy()
            & fast[asset].notna().to_numpy()
        )
        state = regimes.loc[mask, asset].astype(int).to_numpy()
        r = returns.loc[mask, asset].to_numpy(dtype=float)
        s = slow.loc[mask, asset].to_numpy(dtype=float)
        f = fast.loc[mask, asset].to_numpy(dtype=float)
        for state_id in range(4):
            state_counts.loc[asset, state_id] = int(np.sum(state == state_id))
        if not len(r) or state_counts.loc[asset, 1] == 0 or state_counts.loc[asset, 3] == 0:
            continue

        def negative_sharpe(alpha: np.ndarray) -> float:
            alpha_by_state = np.full(len(r), 0.5, dtype=float)
            alpha_by_state[state == 1] = alpha[0]
            alpha_by_state[state == 3] = alpha[1]
            position = (1.0 - alpha_by_state) * s + alpha_by_state * f
            strategy = position * r
            volatility = float(np.std(strategy, ddof=1))
            if volatility <= 1e-12:
                return 1e6
            return -float(np.mean(strategy) / volatility)

        candidates = []
        for initial in (np.array([0.5, 0.5]), np.array([0.0, 0.0]), np.array([1.0, 1.0])):
            fit = minimize(
                negative_sharpe,
                initial,
                method="SLSQP",
                bounds=((0.0, 1.0), (0.0, 1.0)),
                options={"maxiter": 300, "ftol": 1e-12},
            )
            if np.isfinite(fit.fun):
                candidates.append(fit)
        if candidates:
            best = min(candidates, key=lambda result: result.fun)
            coefficients.loc[asset, 1] = float(best.x[0])
            coefficients.loc[asset, 3] = float(best.x[1])
    return coefficients, state_counts


def positions_from_state_weights(
    regimes: pd.DataFrame,
    weights: pd.DataFrame,
) -> pd.DataFrame:
    """Map each asset's current regime to its frozen regime-specific exposure."""
    positions = pd.DataFrame(np.nan, index=regimes.index, columns=regimes.columns)
    for asset in regimes.columns:
        positions[asset] = regimes[asset].map(weights.loc[asset].to_dict())
    return positions


def positions_from_dsm_coefficients(
    slow_signal: pd.DataFrame,
    fast_signal: pd.DataFrame,
    regimes4: pd.DataFrame,
    coefficients: pd.DataFrame,
) -> pd.DataFrame:
    positions = pd.DataFrame(np.nan, index=regimes4.index, columns=regimes4.columns)
    for asset in regimes4.columns:
        alpha_by_state = regimes4[asset].map(coefficients.loc[asset].to_dict())
        positions[asset] = (
            (1.0 - alpha_by_state) * slow_signal[asset]
            + alpha_by_state * fast_signal[asset]
        )
    return positions


def equal_weighted_excess_return(
    decision_positions: pd.DataFrame,
    asset_excess_returns: pd.DataFrame,
) -> pd.Series:
    """Apply close-t positions to month t+1 returns and equal-weight assets."""
    held = decision_positions.shift(1)
    contribution = held * asset_excess_returns
    return contribution.mean(axis=1).rename("portfolio_excess_return")


def annualized_sharpe(
    excess_returns: pd.Series,
    total_returns: pd.Series | None = None,
) -> float:
    """Annualized Sharpe: mean excess return / volatility of total return."""
    excess = pd.to_numeric(excess_returns, errors="coerce")
    denominator = excess if total_returns is None else pd.to_numeric(total_returns, errors="coerce")
    aligned = pd.concat([excess.rename("excess"), denominator.rename("total")], axis=1).dropna()
    if len(aligned) < 2:
        return float("nan")
    volatility = float(aligned["total"].std(ddof=1))
    return (
        float(aligned["excess"].mean() * np.sqrt(12.0) / volatility)
        if volatility > 0.0 else float("nan")
    )


def per_asset_sharpe_ratios(
    positions: dict[str, pd.DataFrame],
    asset_excess_returns: pd.DataFrame,
    risk_free: pd.Series,
    oos_start: str = OOS_START,
    oos_end: str = OOS_END,
) -> pd.DataFrame:
    """Diagnostic: compute each constituent asset's strategy Sharpe separately."""
    rf = risk_free.reindex(asset_excess_returns.index)
    rows = {}
    for name, decision_positions in positions.items():
        asset_excess = decision_positions.shift(1) * asset_excess_returns
        asset_excess = asset_excess.loc[oos_start:oos_end]
        rows[name] = {
            asset: annualized_sharpe(asset_excess[asset])
            for asset in asset_excess.columns
        }
    return pd.DataFrame(rows).rename_axis("asset")


def backtest_dataset(
    dataset: str,
    total_returns: pd.DataFrame,
    risk_free: pd.Series,
) -> tuple[dict[str, float | int | str], dict[str, pd.DataFrame], pd.DataFrame]:
    """Run the paper's four diversified strategies for one French dataset."""
    panel = total_returns.loc[:OOS_END].astype(float)
    rf = risk_free.reindex(panel.index)
    excess = panel.sub(rf, axis=0)
    slow, fast, regimes2, regimes4 = classify_asset_regimes(excess)

    # Regime labels at t are paired with the return at t+1 in the training fit.
    weights2, counts2 = estimate_optimal_exposures(
        excess, regimes2.shift(1), n_states=2
    )
    weights4, counts4 = estimate_optimal_exposures(
        excess, regimes4.shift(1), n_states=4
    )
    dsm_alpha, dsm_counts = estimate_dsm_mixing_coefficients(
        excess,
        regimes4.shift(1),
        slow.shift(1),
        fast.shift(1),
    )

    positions = {
        "TSM_2state": slow,
        "OPT_2state": positions_from_state_weights(regimes2, weights2),
        "DSM_4state": positions_from_dsm_coefficients(
            slow, fast, regimes4, dsm_alpha
        ),
        "OPT_4state": positions_from_state_weights(regimes4, weights4),
    }
    strategy_returns = pd.DataFrame(
        {
            name: equal_weighted_excess_return(position, excess)
            for name, position in positions.items()
        }
    ).loc[OOS_START:OOS_END]
    strategy_total_returns = strategy_returns.add(rf.reindex(strategy_returns.index), axis=0)
    # Table 8 reports Sharpe of the strategy's weighted excess-return stream;
    # total-return volatility is retained as a separate sensitivity only.
    metrics = {
        name: annualized_sharpe(strategy_returns[name])
        for name in STRATEGIES
    }
    total_vol_metrics = {
        name: annualized_sharpe(strategy_returns[name], strategy_total_returns[name])
        for name in STRATEGIES
    }
    asset_sharpes = per_asset_sharpe_ratios(positions, excess, rf)
    asset_average_sharpes = asset_sharpes.mean(axis=0)
    paper = PAPER_TABLE8[dataset]
    result: dict[str, float | int | str] = {
        "dataset": dataset,
        "assets": int(panel.shape[1]),
        "oos_observations": int(strategy_returns["TSM_2state"].notna().sum()),
        "TSM_2state_sharpe": metrics["TSM_2state"],
        "OPT_2state_sharpe": metrics["OPT_2state"],
        "DIF_2state_sharpe": metrics["OPT_2state"] - metrics["TSM_2state"],
        "DSM_4state_sharpe": metrics["DSM_4state"],
        "OPT_4state_sharpe": metrics["OPT_4state"],
        "DIF_4state_sharpe": metrics["OPT_4state"] - metrics["DSM_4state"],
        "paper_TSM_2state_sharpe": paper[0],
        "paper_OPT_2state_sharpe": paper[1],
        "paper_DIF_2state_sharpe": paper[2],
        "paper_DSM_4state_sharpe": paper[3],
        "paper_OPT_4state_sharpe": paper[4],
        "paper_DIF_4state_sharpe": paper[5],
        "asset_average_TSM_2state_sharpe": float(asset_average_sharpes["TSM_2state"]),
        "asset_average_OPT_2state_sharpe": float(asset_average_sharpes["OPT_2state"]),
        "asset_average_DSM_4state_sharpe": float(asset_average_sharpes["DSM_4state"]),
        "asset_average_OPT_4state_sharpe": float(asset_average_sharpes["OPT_4state"]),
        "TSM_2state_totalvol_sharpe": total_vol_metrics["TSM_2state"],
        "OPT_2state_totalvol_sharpe": total_vol_metrics["OPT_2state"],
        "DSM_4state_totalvol_sharpe": total_vol_metrics["DSM_4state"],
        "OPT_4state_totalvol_sharpe": total_vol_metrics["OPT_4state"],
    }
    for metric in (
        "TSM_2state",
        "OPT_2state",
        "DIF_2state",
        "DSM_4state",
        "OPT_4state",
        "DIF_4state",
    ):
        result[f"replication_error_{metric}"] = (
            float(result[f"{metric}_sharpe"]) - float(result[f"paper_{metric}_sharpe"])
        )
    diagnostics = {
        "opt_2state_weights": weights2,
        "opt_2state_counts": counts2,
        "opt_4state_weights": weights4,
        "opt_4state_counts": counts4,
        "dsm_coefficients": dsm_alpha,
        "dsm_state_counts": dsm_counts,
        "individual_asset_sharpes": asset_sharpes,
    }
    return result, diagnostics, strategy_returns


def run_all_datasets() -> tuple[
    pd.DataFrame, pd.DataFrame, dict[str, pd.DataFrame], dict[str, pd.DataFrame]
]:
    panels, risk_free = load_monthly_inputs()
    rows = []
    diagnostics: dict[str, pd.DataFrame] = {}
    returns: dict[str, pd.DataFrame] = {}
    for key, panel in panels.items():
        result, diag, strategy_returns = backtest_dataset(key, panel, risk_free)
        rows.append(result)
        returns[key] = strategy_returns
        for name, frame in diag.items():
            diagnostics[f"{key}_{name}"] = frame
        print(f"completed {key}: {panel.shape}", flush=True)
    dataset_results = pd.DataFrame(rows)
    average = {
        "dataset": "AVERAGE",
        "assets": int(sum(row["assets"] for row in rows)),
    }
    metric_pairs = (
        ("TSM_2state_sharpe", "paper_TSM_2state_sharpe"),
        ("OPT_2state_sharpe", "paper_OPT_2state_sharpe"),
        ("DIF_2state_sharpe", "paper_DIF_2state_sharpe"),
        ("DSM_4state_sharpe", "paper_DSM_4state_sharpe"),
        ("OPT_4state_sharpe", "paper_OPT_4state_sharpe"),
        ("DIF_4state_sharpe", "paper_DIF_4state_sharpe"),
    )
    for actual, published in metric_pairs:
        average[actual] = float(dataset_results[actual].mean())
        average[published] = PAPER_AVERAGE[actual.replace("_sharpe", "")]
    for metric in ("TSM_2state", "OPT_2state", "DSM_4state", "OPT_4state"):
        column = f"asset_average_{metric}_sharpe"
        average[column] = float(dataset_results[column].mean())
        totalvol_column = f"{metric}_totalvol_sharpe"
        average[totalvol_column] = float(dataset_results[totalvol_column].mean())
    summary = pd.DataFrame([average])
    return dataset_results, summary, diagnostics, returns


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    results, summary, diagnostics, returns = run_all_datasets()
    results.to_csv(RESULTS_DIR / "zakamulin_6376479_18_dataset_results.csv", index=False)
    summary.to_csv(RESULTS_DIR / "zakamulin_6376479_18_dataset_average.csv", index=False)
    for key, frame in diagnostics.items():
        frame.to_csv(RESULTS_DIR / f"zakamulin_6376479_{key}.csv")
    for key, frame in returns.items():
        frame.to_csv(RESULTS_DIR / f"zakamulin_6376479_{key}_oos_returns.csv")
    print(results.to_string(index=False, float_format=lambda value: f"{value:.4f}"))
    print(summary.to_string(index=False, float_format=lambda value: f"{value:.4f}"))


if __name__ == "__main__":
    main()
