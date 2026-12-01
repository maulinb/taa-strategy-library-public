#!/usr/bin/env python3
"""Zakamulin & Giner: bias-adjusted mean-variance versus sample-scaled 1/N."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from scipy.special import beta as beta_function
from scipy.special import betainc
from scipy.stats import norm

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

TRAIN_START = pd.Timestamp("1963-07-31")
OOS_START = pd.Timestamp("1973-07-31")
SAMPLE_END = pd.Timestamp("2025-05-31")
WINDOWS = (40, 50, 60, 90, 120)
MONTHS_PER_YEAR = 12


@dataclass(frozen=True)
class PortfolioWeights:
    weights: np.ndarray
    theta2_sample: float
    theta2_adjusted: float
    shrinkage_factor: float
    c3: float


def kan_zhou_adjusted_theta2(theta2_sample: float, n_assets: int, n_obs: int) -> float:
    """Kan–Zhou bias-adjusted squared maximum Sharpe estimator."""
    theta2, n, t = float(theta2_sample), int(n_assets), int(n_obs)
    if n < 1 or t <= n + 4:
        raise ValueError("Require n_assets >= 1 and n_obs > n_assets + 4.")
    if not np.isfinite(theta2) or theta2 < 0:
        raise ValueError("Sample squared Sharpe ratio must be finite and nonnegative.")
    if theta2 == 0:
        return 0.0
    a, b = n / 2.0, (t - n) / 2.0
    x = theta2 / (1.0 + theta2)
    incomplete_beta = float(beta_function(a, b) * betainc(a, b, x))
    if not np.isfinite(incomplete_beta) or incomplete_beta <= 0:
        raise FloatingPointError("Incomplete beta evaluation is invalid.")
    first = ((t - n - 2.0) * theta2 - n) / t
    second = 2.0 * theta2**a * (1.0 + theta2) ** (-(t - 2.0) / 2.0)
    second /= t * incomplete_beta
    adjusted = float(first + second)
    if adjusted < -1e-10 or not np.isfinite(adjusted):
        raise ArithmeticError(f"Invalid adjusted theta squared: {adjusted}")
    return max(0.0, adjusted)


def sample_mean_covariance(excess_returns: pd.DataFrame | np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    values = np.asarray(excess_returns, dtype=float)
    if values.ndim != 2 or values.shape[0] < 2 or values.shape[1] < 1:
        raise ValueError("Excess returns must be a nonempty 2D matrix.")
    if not np.isfinite(values).all():
        raise ValueError("Estimation-window returns must be finite.")
    return values.mean(axis=0), np.atleast_2d(np.cov(values, rowvar=False, ddof=1))


def mean_variance_weights(
    excess_returns: pd.DataFrame | np.ndarray,
    risk_aversion: float = 1.0,
) -> PortfolioWeights:
    """Paper's bias-adjusted, unconstrained mean–variance weights."""
    values = np.asarray(excess_returns, dtype=float)
    if values.ndim != 2:
        raise ValueError("Excess returns must be a 2D matrix.")
    t, n = values.shape
    if t <= n + 4:
        raise ValueError("The c3 correction requires T > N + 4.")
    if not np.isfinite(risk_aversion) or risk_aversion <= 0:
        raise ValueError("Risk aversion must be finite and positive.")
    mu, covariance = sample_mean_covariance(values)
    if covariance.shape != (n, n):
        raise ArithmeticError("Unexpected covariance shape.")
    try:
        inv_mu = np.linalg.solve(covariance, mu)
    except np.linalg.LinAlgError as exc:
        raise ValueError("Sample covariance is singular; no regularization is applied.") from exc
    theta2_sample = max(0.0, float(mu @ inv_mu))
    theta2_adjusted = kan_zhou_adjusted_theta2(theta2_sample, n, t)
    c3 = ((t - n - 1.0) * (t - n - 4.0)) / (t * (t - 2.0))
    shrinkage = theta2_adjusted / (theta2_adjusted + n / t)
    weights = (c3 / risk_aversion) * shrinkage * inv_mu
    if not np.isfinite(weights).all():
        raise FloatingPointError("Mean–variance weights are non-finite.")
    return PortfolioWeights(weights, theta2_sample, theta2_adjusted, shrinkage, c3)


def one_over_n_weights(
    excess_returns: pd.DataFrame | np.ndarray,
    risk_aversion: float = 1.0,
) -> np.ndarray:
    """Sample-scaled 1/N weights from the paper's c_1N coefficient."""
    values = np.asarray(excess_returns, dtype=float)
    mu, covariance = sample_mean_covariance(values)
    if not np.isfinite(risk_aversion) or risk_aversion <= 0:
        raise ValueError("Risk aversion must be finite and positive.")
    ones = np.ones(values.shape[1])
    denominator = float(ones @ covariance @ ones)
    if denominator <= 0 or not np.isfinite(denominator):
        raise ValueError("1/N covariance denominator must be positive.")
    c_1n = float(ones @ mu) / denominator
    weights = np.full(values.shape[1], c_1n / risk_aversion)
    if not np.isfinite(weights).all():
        raise FloatingPointError("1/N weights are non-finite.")
    return weights


def jobson_korkie_memmel_test(
    mv_excess: pd.Series | np.ndarray,
    one_n_excess: pd.Series | np.ndarray,
) -> dict[str, float]:
    """One-sided Jobson–Korkie Sharpe-difference test with Memmel correction.

    The test uses per-period (monthly) Sharpe ratios and the sample correlation
    of the two paired excess-return series.
    """
    a = np.asarray(mv_excess, dtype=float)
    b = np.asarray(one_n_excess, dtype=float)
    if a.ndim != 1 or b.ndim != 1 or len(a) != len(b) or len(a) < 3:
        raise ValueError("Paired excess-return series must have equal length >= 3.")
    if not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError("Paired excess returns must be finite.")
    sigma_a, sigma_b = float(a.std(ddof=1)), float(b.std(ddof=1))
    if sigma_a <= 0 or sigma_b <= 0:
        raise ValueError("Both return series must have positive volatility.")
    sr_a, sr_b = float(a.mean() / sigma_a), float(b.mean() / sigma_b)
    rho = float(np.corrcoef(a, b)[0, 1])
    variance = (
        2.0 - 2.0 * rho
        + 0.5 * (sr_a**2 + sr_b**2 - 2.0 * sr_a * sr_b * rho**2)
    ) / len(a)
    if variance <= 0 or not np.isfinite(variance):
        raise ArithmeticError("Memmel Sharpe-difference variance is invalid.")
    z_stat = (sr_a - sr_b) / np.sqrt(variance)
    return {
        "jk_memmel_z": float(z_stat),
        "jk_memmel_p_value": float(norm.sf(z_stat)),
        "jk_memmel_two_sided_p_value": float(2.0 * norm.sf(abs(z_stat))),
        "monthly_sharpe_mv": sr_a,
        "monthly_sharpe_1n": sr_b,
        "paired_excess_return_correlation": rho,
    }


def annualized_sharpe(excess_returns: pd.Series | np.ndarray) -> float:
    values = np.asarray(excess_returns, dtype=float)
    if values.ndim != 1 or len(values) < 2 or not np.isfinite(values).all():
        raise ValueError("Sharpe requires at least two finite monthly observations.")
    sigma = float(values.std(ddof=1))
    return float(values.mean() / sigma * np.sqrt(12.0)) if sigma > 0 else float("nan")


def run_rolling_oos(
    returns: pd.DataFrame,
    risk_free: pd.Series,
    window: int = 120,
    risk_aversion: float = 1.0,
    oos_start: str | pd.Timestamp = OOS_START,
    sample_end: str | pd.Timestamp = SAMPLE_END,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Use T observations ending at t-1 to allocate to month t."""
    panel = returns.astype(float).sort_index()
    rf = pd.Series(risk_free, dtype=float).reindex(panel.index)
    if not isinstance(panel.index, pd.DatetimeIndex) or panel.index.has_duplicates:
        raise ValueError("Returns need a unique DatetimeIndex.")
    if not panel.index.to_period("M").is_unique:
        raise ValueError("Returns must be monthly.")
    if not panel.index.equals(panel.index.to_period("M").to_timestamp("M")):
        raise ValueError("Returns must be labeled at month-end.")
    if not panel.index.equals(rf.index):
        raise ValueError("Risky and risk-free dates must match.")
    if not np.isfinite(panel.to_numpy()).all() or not np.isfinite(rf.to_numpy()).all():
        raise ValueError("Rolling OOS inputs must be complete.")
    if (panel.to_numpy() <= -1).any() or (rf.to_numpy() <= -1).any():
        raise ValueError("Simple returns must exceed -100%.")
    if not isinstance(window, int) or window < 1:
        raise ValueError("Window must be a positive integer.")

    dates = panel.index[(panel.index >= pd.Timestamp(oos_start)) & (panel.index <= pd.Timestamp(sample_end))]
    excess = panel.sub(rf, axis=0)
    rows, weight_rows = [], []
    for date in dates:
        pos = panel.index.get_loc(date)
        if pos < window:
            raise ValueError(f"Insufficient history before {date.date()} for T={window}.")
        train = excess.iloc[pos - window : pos]
        x_next = excess.iloc[pos].to_numpy()
        rf_next = float(rf.loc[date])
        mv = mean_variance_weights(train, risk_aversion)
        ew = one_over_n_weights(train, risk_aversion)
        mv_excess, ew_excess = float(mv.weights @ x_next), float(ew @ x_next)
        rows.append(
            {
                "Date": date,
                "MV_total": rf_next + mv_excess,
                "1N_total": rf_next + ew_excess,
                "RF": rf_next,
                "MV_excess": mv_excess,
                "1N_excess": ew_excess,
            }
        )
        weight_rows.append(
            {
                "Date": date,
                **{f"MV_{a}": w for a, w in zip(panel.columns, mv.weights)},
                **{f"1N_{a}": w for a, w in zip(panel.columns, ew)},
                "MV_cash": 1.0 - float(mv.weights.sum()),
                "1N_cash": 1.0 - float(ew.sum()),
                "theta2_sample": mv.theta2_sample,
                "theta2_adjusted": mv.theta2_adjusted,
                "shrinkage_factor": mv.shrinkage_factor,
                "c3": mv.c3,
            }
        )
    return (
        pd.DataFrame(rows).set_index("Date"),
        pd.DataFrame(weight_rows).set_index("Date"),
    )


def stationary_bootstrap_indices(
    n_obs: int, expected_block_length: float, rng: np.random.Generator
) -> np.ndarray:
    if n_obs < 2 or expected_block_length < 1:
        raise ValueError("Need n_obs >= 2 and expected block length >= 1.")
    restart = 1.0 / expected_block_length
    idx = np.empty(n_obs, dtype=int)
    idx[0] = int(rng.integers(n_obs))
    for i in range(1, n_obs):
        idx[i] = int(rng.integers(n_obs)) if rng.random() < restart else (idx[i - 1] + 1) % n_obs
    return idx


def global_median_sharpe_bootstrap(
    mv_excess: pd.DataFrame,
    one_n_excess: pd.DataFrame,
    n_bootstrap: int = 5000,
    expected_block_length: float | None = None,
    seed: int = 5527080,
    sample_mask: pd.Series | np.ndarray | None = None,
) -> dict[str, float | int]:
    """Synchronous stationary bootstrap and paper's recentered median test."""
    mv = mv_excess.astype(float)
    one_n = one_n_excess.reindex(index=mv.index, columns=mv.columns).astype(float)
    if mv.empty or mv.shape != one_n.shape or mv.columns.has_duplicates:
        raise ValueError("MV and 1/N panels must have identical nonempty shapes.")
    if not np.isfinite(mv.to_numpy()).all() or not np.isfinite(one_n.to_numpy()).all():
        raise ValueError("Bootstrap inputs must be complete and finite.")
    n_obs, n_data = mv.shape
    block = float(n_obs ** (1.0 / 3.0) if expected_block_length is None else expected_block_length)
    mask = np.ones(n_obs, dtype=bool) if sample_mask is None else np.asarray(sample_mask, dtype=bool)
    if mask.ndim != 1 or len(mask) != n_obs or int(mask.sum()) < 2:
        raise ValueError("Sample mask must select at least two aligned observations.")
    def column_sharpes(values: np.ndarray) -> np.ndarray:
        means = values.mean(axis=0)
        volatilities = values.std(axis=0, ddof=1)
        return np.divide(
            means * np.sqrt(MONTHS_PER_YEAR),
            volatilities,
            out=np.full_like(means, np.nan, dtype=float),
            where=volatilities > 0,
        )

    observed_mv = mv.to_numpy()[mask]
    observed_one_n = one_n.to_numpy()[mask]
    observed = column_sharpes(observed_mv) - column_sharpes(observed_one_n)
    observed_median = float(np.nanmedian(observed))
    stacked = np.column_stack([mv.to_numpy(), one_n.to_numpy()])
    rng = np.random.default_rng(seed)
    medians = np.empty(n_bootstrap)
    for b in range(n_bootstrap):
        idx = stationary_bootstrap_indices(n_obs, block, rng)
        sample = stacked[idx]
        sample_mask_b = mask[idx]
        if int(sample_mask_b.sum()) < 2:
            medians[b] = np.nan
            continue
        selected = sample[sample_mask_b]
        differences = column_sharpes(selected[:, :n_data]) - column_sharpes(selected[:, n_data:])
        medians[b] = float(np.nanmedian(differences))
    medians = medians[np.isfinite(medians)]
    if len(medians) == 0:
        raise ArithmeticError("All bootstrap samples had fewer than two selected observations.")
    p = float(np.mean((medians - observed_median) >= observed_median))
    return {
        "observations": n_obs,
        "selected_observations": int(mask.sum()),
        "datasets": n_data,
        "n_bootstrap": n_bootstrap,
        "valid_bootstrap_reps": int(len(medians)),
        "expected_block_length": block,
        "observed_median_sharpe_difference": observed_median,
        "one_sided_p_value": p,
    }


PAPER_DATASETS = {
    "01_size_beme_25": ("french_softmax_size_beme_25_vw_monthly.parquet", 25),
    "02_size_accruals_25": ("french_5527080_size_accruals_25_vw_monthly.parquet", 25),
    "03_size_market_beta_25": ("french_5527080_size_market_beta_25_vw_monthly.parquet", 25),
    "04_size_investment_25": ("french_5527080_size_investment_25_vw_monthly.parquet", 25),
    "05_size_net_share_issues_25": ("french_5527080_size_net_share_issues_25_vw_monthly.parquet", 25),
    "06_size_operating_profitability_25": ("french_5527080_size_operating_profitability_25_vw_monthly.parquet", 25),
    "07_size_short_reversal_25": ("french_softmax_size_strev_25_vw_monthly.parquet", 25),
    "08_size_momentum_25": ("french_5527080_size_momentum_25_vw_monthly.parquet", 25),
    "09_size_long_reversal_25": ("french_softmax_size_ltrev_25_vw_monthly.parquet", 25),
    "10_size_residual_variance_25": ("french_5527080_size_residual_variance_25_vw_monthly.parquet", 25),
    "11_size_variance_25": ("french_5527080_size_variance_25_vw_monthly.parquet", 25),
    "12_operating_profitability_investment_25": ("french_5527080_operating_profitability_investment_25_vw_monthly.parquet", 25),
    "13_beme_op_25": ("french_softmax_beme_op_25_vw_monthly.parquet", 25),
    "14_beme_inv_25": ("french_softmax_beme_inv_25_vw_monthly.parquet", 25),
    "15_industry_30": ("french_5527080_industry_30_vw_monthly.parquet", 30),
    "16_size_beme_investment_32": ("french_5527080_size_beme_investment_32_vw_monthly.parquet", 32),
    "17_size_beme_operating_profitability_32": ("french_5527080_size_beme_operating_profitability_32_vw_monthly.parquet", 32),
    "18_size_operating_profitability_investment_32": ("french_5527080_size_operating_profitability_investment_32_vw_monthly.parquet", 32),
}


def load_paper_data() -> tuple[dict[str, pd.DataFrame], pd.Series]:
    """Load all 18 French U.S. datasets and monthly RF for the paper sample."""
    from data.ensure_cache import ensure_cache

    expected = pd.date_range(TRAIN_START, SAMPLE_END, freq="ME")
    panels: dict[str, pd.DataFrame] = {}
    for name, (filename, n_assets) in PAPER_DATASETS.items():
        path = ensure_cache(filename)
        panel = pd.read_parquet(path).copy()
        panel.index = pd.DatetimeIndex(panel.index).to_period("M").to_timestamp("M")
        panel = panel.reindex(expected)
        if panel.shape[1] != n_assets or panel.columns.has_duplicates:
            raise ValueError(f"{name}: expected {n_assets} unique portfolios, got {panel.shape[1]}.")
        if not np.isfinite(panel.to_numpy(dtype=float)).all():
            missing = int(panel.isna().sum().sum())
            raise ValueError(f"{name}: {missing} missing values in July-1963 to May-2025 sample.")
        panels[name] = panel.astype(float)

    ff3_path = ensure_cache("french_ff3_monthly.parquet")
    ff3 = pd.read_parquet(ff3_path)
    if "RF" not in ff3.columns:
        raise ValueError("French FF3 monthly cache has no RF column.")
    rf = pd.to_numeric(ff3["RF"], errors="coerce") / 100.0
    rf.index = pd.DatetimeIndex(rf.index).to_period("M").to_timestamp("M")
    rf = rf.reindex(expected)
    if not np.isfinite(rf.to_numpy(dtype=float)).all():
        raise ValueError("French monthly RF is incomplete over the paper sample.")
    return panels, rf.astype(float)


def run_paper_replication(
    panels: dict[str, pd.DataFrame],
    risk_free: pd.Series,
    windows: tuple[int, ...] = WINDOWS,
    n_bootstrap: int = 5000,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Run the 18-dataset OOS replication and synchronous global tests."""
    dataset_rows = []
    bootstrap_rows = []
    block_sensitivity_rows = []
    oos_return_rows = []
    for window in windows:
        mv_series: dict[str, pd.Series] = {}
        one_n_series: dict[str, pd.Series] = {}
        for name, panel in panels.items():
            returns, weights = run_rolling_oos(panel, risk_free, window=window)
            mv_excess = returns["MV_excess"]
            one_n_excess = returns["1N_excess"]
            mv_series[name] = mv_excess
            one_n_series[name] = one_n_excess
            for date, row in returns.iterrows():
                oos_return_rows.append(
                    {
                        "Date": date,
                        "window_months": window,
                        "dataset": name,
                        "MV_excess": row["MV_excess"],
                        "1N_excess": row["1N_excess"],
                        "RF": row["RF"],
                    }
                )
            dataset_rows.append(
                {
                    "dataset": name,
                    "window_months": window,
                    "n_assets": panel.shape[1],
                    "observations": len(returns),
                    "mv_sharpe": annualized_sharpe(mv_excess),
                    "one_n_sharpe": annualized_sharpe(one_n_excess),
                    "sharpe_difference": annualized_sharpe(mv_excess) - annualized_sharpe(one_n_excess),
                    **jobson_korkie_memmel_test(mv_excess, one_n_excess),
                    "mv_annualized_mean_excess": float(mv_excess.mean() * MONTHS_PER_YEAR),
                    "one_n_annualized_mean_excess": float(one_n_excess.mean() * MONTHS_PER_YEAR),
                    "mv_cagr": float((1.0 + returns["MV_total"]).prod() ** (MONTHS_PER_YEAR / len(returns)) - 1.0)
                    if (1.0 + returns["MV_total"]).gt(0.0).all() else np.nan,
                    "one_n_cagr": float((1.0 + returns["1N_total"]).prod() ** (MONTHS_PER_YEAR / len(returns)) - 1.0)
                    if (1.0 + returns["1N_total"]).gt(0.0).all() else np.nan,
                }
            )
        mv_frame = pd.DataFrame(mv_series)
        one_n_frame = pd.DataFrame(one_n_series)
        test = global_median_sharpe_bootstrap(
            mv_frame,
            one_n_frame,
            n_bootstrap=n_bootstrap,
            expected_block_length=len(mv_frame) ** (1.0 / 3.0),
            seed=5527080 + window,
        )
        differences = [
            annualized_sharpe(mv_frame[name]) - annualized_sharpe(one_n_frame[name])
            for name in mv_frame.columns
        ]
        bootstrap_rows.append(
            {
                "window_months": window,
                "datasets": len(panels),
                "mv_median_sharpe": float(np.median([annualized_sharpe(mv_frame[name]) for name in mv_frame])),
                "one_n_median_sharpe": float(np.median([annualized_sharpe(one_n_frame[name]) for name in one_n_frame])),
                "median_sharpe_difference": float(np.median(differences)),
                "mv_wins": int(np.sum(np.asarray(differences) > 0.0)),
                "one_n_wins": int(np.sum(np.asarray(differences) < 0.0)),
                **test,
            }
        )
        if window == 120:
            for block_length in range(5, 21):
                block_test = global_median_sharpe_bootstrap(
                    mv_frame,
                    one_n_frame,
                    n_bootstrap=n_bootstrap,
                    expected_block_length=float(block_length),
                    seed=5527200 + block_length,
                )
                block_sensitivity_rows.append(
                    {
                        "window_months": window,
                        "block_length_months": block_length,
                        **block_test,
                    }
                )
    return (
        pd.DataFrame(dataset_rows),
        pd.DataFrame(bootstrap_rows),
        pd.DataFrame(block_sensitivity_rows),
        pd.DataFrame(oos_return_rows),
    )


def industry_hhi_from_firm_size(
    average_firm_size: pd.DataFrame,
    number_of_firms: pd.DataFrame,
) -> pd.Series:
    """Reconstruct 49-industry capitalization shares and monthly HHI."""
    size = average_firm_size.astype(float).sort_index()
    count = number_of_firms.astype(float).reindex(index=size.index, columns=size.columns)
    if size.shape[1] != 49 or size.columns.has_duplicates:
        raise ValueError("HHI reconstruction requires the 49 canonical French industries.")
    if not np.isfinite(size.to_numpy()).all() or not np.isfinite(count.to_numpy()).all():
        raise ValueError("Firm-size and firm-count panels must be complete.")
    if (size.to_numpy() <= 0).any() or (count.to_numpy() <= 0).any():
        raise ValueError("Firm size and firm counts must be positive.")
    capitalization = size * count
    weights = capitalization.div(capitalization.sum(axis=1), axis=0)
    hhi = weights.pow(2).sum(axis=1)
    hhi.name = "HHI"
    return hhi


def load_hhi_series() -> pd.DataFrame:
    """Load French 49-industry firm size/count and compute the OOS HHI."""
    from data.ensure_cache import ensure_cache

    size_path = ensure_cache("french_49_industry_avg_firm_size_monthly.parquet")
    count_path = ensure_cache("french_49_industry_n_firms_monthly.parquet")
    size = pd.read_parquet(size_path)
    count = pd.read_parquet(count_path)
    size.index = pd.DatetimeIndex(size.index).to_period("M").to_timestamp("M")
    count.index = pd.DatetimeIndex(count.index).to_period("M").to_timestamp("M")
    oos_mask = (size.index >= OOS_START) & (size.index <= SAMPLE_END)
    size = size.loc[oos_mask]
    count = count.reindex(size.index)
    hhi = industry_hhi_from_firm_size(size, count)
    if len(hhi) != 623:
        raise ValueError(f"Expected 623 OOS HHI observations, got {len(hhi)}.")
    threshold = float(hhi.median())
    result = pd.DataFrame(
        {
            "HHI": hhi,
            "effective_industries": 1.0 / hhi,
            "high_concentration": hhi > threshold,
            "median_hhi_threshold": threshold,
        }
    )
    return result


def run_concentration_regime_analysis(
    oos_returns: pd.DataFrame,
    hhi: pd.DataFrame,
    n_bootstrap: int = 5000,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Conditional SR and synchronous bootstrap by high/low HHI regime."""
    baseline = oos_returns.loc[oos_returns["window_months"] == 120].copy()
    mv = baseline.pivot(index="Date", columns="dataset", values="MV_excess").sort_index()
    one_n = baseline.pivot(index="Date", columns="dataset", values="1N_excess").sort_index()
    hhi_aligned = hhi.reindex(mv.index)
    if hhi_aligned["HHI"].isna().any():
        raise ValueError("HHI series does not align with the baseline OOS return dates.")
    dataset_rows, summary_rows = [], []
    for regime, mask in (
        ("low_concentration", ~hhi_aligned["high_concentration"].to_numpy(dtype=bool)),
        ("high_concentration", hhi_aligned["high_concentration"].to_numpy(dtype=bool)),
    ):
        if int(mask.sum()) < 2:
            raise ValueError(f"Insufficient observations in {regime}.")
        differences = []
        mv_srs, one_n_srs = [], []
        for name in mv.columns:
            sr_mv = annualized_sharpe(mv.loc[mask, name])
            sr_1n = annualized_sharpe(one_n.loc[mask, name])
            differences.append(sr_mv - sr_1n)
            mv_srs.append(sr_mv)
            one_n_srs.append(sr_1n)
            dataset_rows.append(
                {
                    "regime": regime,
                    "dataset": name,
                    "observations": int(mask.sum()),
                    "mv_sharpe": sr_mv,
                    "one_n_sharpe": sr_1n,
                    "sharpe_difference": sr_mv - sr_1n,
                }
            )
        test = global_median_sharpe_bootstrap(
            mv,
            one_n,
            n_bootstrap=n_bootstrap,
            expected_block_length=len(mv) ** (1.0 / 3.0),
            seed=5527300 + int(mask.sum()),
            sample_mask=mask,
        )
        summary_rows.append(
            {
                "regime": regime,
                "observations": int(mask.sum()),
                "median_hhi": float(hhi_aligned.loc[mask, "HHI"].median()),
                "median_mv_sharpe": float(np.median(mv_srs)),
                "median_one_n_sharpe": float(np.median(one_n_srs)),
                "median_sharpe_difference": float(np.median(differences)),
                "mv_wins": int(np.sum(np.asarray(differences) > 0)),
                "one_n_wins": int(np.sum(np.asarray(differences) < 0)),
                **test,
            }
        )
    return pd.DataFrame(dataset_rows), pd.DataFrame(summary_rows)


def main() -> None:
    panels, risk_free = load_paper_data()
    print(f"Loaded {len(panels)} French datasets; common sample {TRAIN_START.date()} to {SAMPLE_END.date()}.")
    for name, panel in panels.items():
        print(f"{name}: {panel.shape}")
    results, global_tests, block_sensitivity, oos_returns = run_paper_replication(panels, risk_free)
    hhi = load_hhi_series()
    concentration_datasets, concentration_summary = run_concentration_regime_analysis(
        oos_returns, hhi
    )
    out = ROOT / "research" / "sandbox" / "results"
    out.mkdir(parents=True, exist_ok=True)
    results.to_csv(out / "zakamulin_5527080_dataset_results.csv", index=False)
    global_tests.to_csv(out / "zakamulin_5527080_global_tests.csv", index=False)
    block_sensitivity.to_csv(out / "zakamulin_5527080_block_sensitivity.csv", index=False)
    oos_returns.to_csv(out / "zakamulin_5527080_oos_returns.csv", index=False)
    hhi.to_csv(out / "zakamulin_5527080_hhi_series.csv", index_label="Date")
    concentration_datasets.to_csv(out / "zakamulin_5527080_concentration_dataset_results.csv", index=False)
    concentration_summary.to_csv(out / "zakamulin_5527080_concentration_summary.csv", index=False)
    print("DATASET RESULTS")
    print(results.to_string(index=False, float_format=lambda value: f"{value:.4f}"))
    print("GLOBAL MEDIAN-SHARPE TEST")
    print(global_tests.to_string(index=False, float_format=lambda value: f"{value:.4f}"))


if __name__ == "__main__":
    main()
