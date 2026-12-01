"""Zakamulin (2026), SSRN 5618712: AR(12) trend-following and OCA strategies.

The classes override only Algo.weights and deliberately rely on Algo.run and
AlgoResult for the standard price-relative/result contract. B[t] is the
decision made at month-end t; AlgoResult applies its single B.shift(1) lag
to the next month's return.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from algo import Algo

AR_ORDER = 12
TRAIN_START = pd.Timestamp("1926-07-31")
INITIAL_TRAIN_END = pd.Timestamp("1959-12-31")
OOS_START = pd.Timestamp("1960-01-31")
SAMPLE_END = pd.Timestamp("2024-12-31")
CASH_COLUMN = "CASH"
MONTHS_PER_YEAR = 12


@dataclass(frozen=True)
class ARForecastFit:
    """Training-window OLS fit and the five empirical OCA moments."""

    intercept: float
    coefficients: np.ndarray
    mu_delta: float
    sigma_r: float
    rho: float
    mu_hat: float
    sigma_hat: float
    rf_mean: float
    observations: int
    train_start: pd.Timestamp
    train_end: pd.Timestamp


def fit_ar_ols(
    risky_returns: pd.Series,
    risk_free_returns: pd.Series,
    order: int = AR_ORDER,
    sigma_r_method: str = "total",
    forecast_moment_mode: str = "in_sample",
    rho_target_mode: str = "total",
) -> ARForecastFit:
    """Fit an AR(order) with an intercept by OLS and estimate in-sample moments.

    Lag columns are ordered [r(t-1), ..., r(t-order)]. By default, OCA forecast
    moments use in-sample fitted values paired with realized targets. The
    expanding_oos_annual sensitivity instead uses historical pseudo-OOS
    forecasts from annual expanding refits. All inputs are decimal monthly
    total returns, except that RF forms the excess-return mean.
    """
    if not isinstance(order, int) or order < 1:
        raise ValueError("AR order must be a positive integer.")
    if sigma_r_method not in ("total", "excess"):
        raise ValueError("sigma_r_method must be 'total' or 'excess'.")
    if forecast_moment_mode not in ("in_sample", "expanding_oos_annual"):
        raise ValueError("forecast_moment_mode must be 'in_sample' or 'expanding_oos_annual'.")
    if rho_target_mode not in ("total", "excess"):
        raise ValueError("Invalid rho_target_mode.")
    r = pd.Series(risky_returns, dtype=float).sort_index()
    rf = pd.Series(risk_free_returns, dtype=float).reindex(r.index)
    if not r.index.equals(rf.index):
        raise ValueError("Risky and risk-free return indexes must match.")
    if len(r) <= order + 2:
        raise ValueError("Insufficient observations for the requested AR order.")
    if not np.isfinite(r.to_numpy()).all() or not np.isfinite(rf.to_numpy()).all():
        raise ValueError("AR estimation requires complete finite risky and RF returns.")

    values = r.to_numpy(dtype=float)
    target = values[order:]
    lagged = np.column_stack(
        [values[order - lag : len(values) - lag] for lag in range(1, order + 1)]
    )
    design = np.column_stack([np.ones(len(target), dtype=float), lagged])
    beta, _, rank, _ = np.linalg.lstsq(design, target, rcond=None)
    if rank < design.shape[1]:
        raise ValueError("AR OLS design is rank deficient.")
    fitted = design @ beta
    target_rf = rf.to_numpy(dtype=float)[order:]
    sigma_source = target if sigma_r_method == "total" else target - target_rf
    sigma_r = float(np.std(sigma_source, ddof=1))

    # Non-baseline sensitivity: estimate forecast moments from historical
    # pseudo-OOS forecasts using annual expanding refits. Each block uses only
    # information available at its start; realized block returns enter as lags.
    if forecast_moment_mode == "expanding_oos_annual":
        values_all = r.to_numpy(dtype=float)
        pseudo_forecasts = []
        pseudo_targets = []
        rf_values_all = rf.to_numpy(dtype=float)
        block_start = max(60, order + 3)
        while block_start < len(values_all):
            train = values_all[:block_start]
            train_target = train[order:]
            train_lags = np.column_stack(
                [train[order - lag : len(train) - lag] for lag in range(1, order + 1)]
            )
            train_design = np.column_stack([np.ones(len(train_target)), train_lags])
            train_beta, _, train_rank, _ = np.linalg.lstsq(train_design, train_target, rcond=None)
            if train_rank < train_design.shape[1]:
                raise ValueError("Cross-fitted AR OLS design is rank deficient.")
            block_end = min(block_start + 12, len(values_all))
            for t in range(block_start, block_end):
                lag_values = values_all[t - order : t][::-1]
                pseudo_forecasts.append(float(train_beta[0] + train_beta[1:] @ lag_values))
                pseudo_targets.append(float(values_all[t] - rf_values_all[t]) if rho_target_mode == "excess" else float(values_all[t]))
            block_start = block_end
        fitted_for_moments = np.asarray(pseudo_forecasts, dtype=float)
        targets_for_moments = np.asarray(pseudo_targets, dtype=float)
    else:
        fitted_for_moments = fitted
        targets_for_moments = target - target_rf if rho_target_mode == "excess" else target

    sigma_hat = float(np.std(fitted_for_moments, ddof=1))
    if sigma_r <= 0.0 or sigma_hat <= 0.0:
        raise ValueError("AR training returns and fitted forecasts must have positive variance.")
    rho = float(np.corrcoef(targets_for_moments, fitted_for_moments)[0, 1])
    if not np.isfinite(rho) or abs(rho) >= 1.0:
        raise ValueError("Estimated forecast-return correlation must be finite and strictly inside (-1, 1).")

    return ARForecastFit(
        intercept=float(beta[0]),
        coefficients=np.asarray(beta[1:], dtype=float),
        mu_delta=float(np.mean(target - target_rf)),
        sigma_r=sigma_r,
        rho=rho,
        mu_hat=float(np.mean(fitted_for_moments)),
        sigma_hat=sigma_hat,
        rf_mean=float(np.mean(target_rf)),
        observations=int(len(target)),
        train_start=pd.Timestamp(r.index[0]),
        train_end=pd.Timestamp(r.index[-1]),
    )


def forecast_next_return(
    fit: ARForecastFit,
    trailing_returns: pd.Series | np.ndarray,
) -> float:
    """Forecast next-month total return from the latest AR lags."""
    values = np.asarray(trailing_returns, dtype=float)
    if values.ndim != 1 or len(values) < len(fit.coefficients):
        raise ValueError("The forecast requires a complete trailing AR lag window.")
    recent_first = values[-len(fit.coefficients) :][::-1]
    if not np.isfinite(recent_first).all():
        raise ValueError("The forecast lag window contains missing or non-finite returns.")
    return float(fit.intercept + fit.coefficients @ recent_first)


def trend_following_weight(forecast: float, rf_mean: float) -> float:
    """Paper Eq. (2.9): 100% risky iff forecast total return exceeds RF."""
    if not np.isfinite(forecast) or not np.isfinite(rf_mean):
        raise ValueError("Forecast and risk-free threshold must be finite.")
    return 1.0 if forecast > rf_mean else 0.0


def optimal_capital_weight(
    forecast: float,
    fit: ARForecastFit,
    theta: float = 1.0,
) -> float:
    """Paper Eq. (2.15); intentionally permits shorting and leverage."""
    if not np.isfinite(theta) or theta <= 0.0:
        raise ValueError("Risk aversion theta must be finite and positive.")
    denominator = theta * fit.sigma_r**2 * (1.0 - fit.rho**2)
    if not np.isfinite(denominator) or denominator <= 0.0:
        raise ValueError("OCA denominator must be finite and positive.")
    conditional_excess = (
        fit.mu_delta
        + fit.rho * fit.sigma_r / fit.sigma_hat * (float(forecast) - fit.mu_hat)
    )
    weight = conditional_excess / denominator
    if not np.isfinite(weight):
        raise ValueError("OCA risky weight is non-finite.")
    return float(weight)


class _ZakamulinAR12Base(Algo):
    """Shared annual-expanding AR(12) estimator and monthly decision schedule."""

    PRICE_TYPE = "ratio"

    def __init__(
        self,
        order: int = AR_ORDER,
        first_train_end: str | pd.Timestamp = INITIAL_TRAIN_END,
        rf_threshold_mode: str = "training_mean",
        sigma_r_method: str = "total",
        forecast_moment_mode: str = "in_sample",
        rho_target_mode: str = "total",
        **kwargs,
    ):
        if not isinstance(order, int) or order < 1:
            raise ValueError("AR order must be a positive integer.")
        if rf_threshold_mode not in ("training_mean", "current"):
            raise ValueError("rf_threshold_mode must be 'training_mean' or 'current'.")
        if sigma_r_method not in ("total", "excess"):
            raise ValueError("sigma_r_method must be 'total' or 'excess'.")
        if forecast_moment_mode not in ("in_sample", "expanding_oos_annual"):
            raise ValueError("forecast_moment_mode must be 'in_sample' or 'expanding_oos_annual'.")
        if rho_target_mode not in ("total", "excess"):
            raise ValueError("Invalid rho_target_mode.")
        self.rho_target_mode = rho_target_mode
        self.forecast_moment_mode = forecast_moment_mode
        self.order = order
        self.first_train_end = pd.Timestamp(first_train_end)
        self.rf_threshold_mode = rf_threshold_mode
        self.sigma_r_method = sigma_r_method
        self.fit_by_year: dict[int, ARForecastFit] = {}
        super().__init__(**kwargs)

    def risky_weight(
        self, forecast: float, fit: ARForecastFit, rf_threshold: float | None = None
    ) -> float:
        raise NotImplementedError

    def weights(self, X: pd.DataFrame, min_history=None, log_progress=True) -> pd.DataFrame:
        """Create month-end decision weights, leaving execution lag to AlgoResult."""
        if not isinstance(X, pd.DataFrame) or X.empty:
            raise ValueError("AR strategies require a nonempty monthly price-relative DataFrame.")
        if CASH_COLUMN not in X.columns or len(X.columns) != 2:
            raise ValueError("Supply exactly one risky asset column and a CASH column.")
        if not isinstance(X.index, pd.DatetimeIndex) or X.index.has_duplicates:
            raise ValueError("AR strategy input must have a unique DatetimeIndex.")
        if not X.index.to_period("M").is_unique:
            raise ValueError("AR strategy input must contain at most one observation per month.")
        if not np.isfinite(X.to_numpy(dtype=float)).all():
            raise ValueError("AR strategy price relatives must be complete and finite.")
        if (X.to_numpy(dtype=float) <= 0.0).any():
            raise ValueError("AR strategy price relatives must be strictly positive.")

        asset = next(column for column in X.columns if column != CASH_COLUMN)
        risky = X[asset].astype(float) - 1.0
        rf = X[CASH_COLUMN].astype(float) - 1.0
        B = pd.DataFrame(0.0, index=X.index, columns=X.columns, dtype=float)
        B[CASH_COLUMN] = 1.0
        self.fit_by_year = {}
        current_fit: ARForecastFit | None = None

        # X's first row is the initial price anchor (relative 1.0), not a return.
        for position in range(1, len(X)):
            date = pd.Timestamp(X.index[position])
            history_r = risky.iloc[1 : position + 1]
            history_rf = rf.iloc[1 : position + 1]

            if date >= self.first_train_end and date.month == 12:
                current_fit = fit_ar_ols(
                    history_r,
                    history_rf,
                    order=self.order,
                    sigma_r_method=self.sigma_r_method,
                    forecast_moment_mode=self.forecast_moment_mode,
                    rho_target_mode=self.rho_target_mode,
                )
                self.fit_by_year[date.year] = current_fit

            if current_fit is None:
                continue
            forecast = forecast_next_return(current_fit, history_r)
            rf_threshold = (
                float(history_rf.iloc[-1])
                if self.rf_threshold_mode == "current"
                else current_fit.rf_mean
            )
            weight = self.risky_weight(forecast, current_fit, rf_threshold=rf_threshold)
            B.loc[date, asset] = weight
            B.loc[date, CASH_COLUMN] = 1.0 - weight

        return B


class ZakamulinAR12TrendFollowing(_ZakamulinAR12Base):
    """Paper's long-only binary AR(12) trend-following strategy."""

    def risky_weight(
        self, forecast: float, fit: ARForecastFit, rf_threshold: float | None = None
    ) -> float:
        threshold = fit.rf_mean if rf_threshold is None else rf_threshold
        return trend_following_weight(forecast, threshold)


class ZakamulinAR12OptimalCapitalAllocation(_ZakamulinAR12Base):
    """Paper's unconstrained AR(12) mean-variance optimal capital allocation."""

    def __init__(self, theta: float = 1.0, **kwargs):
        if not np.isfinite(theta) or theta <= 0.0:
            raise ValueError("Risk aversion theta must be finite and positive.")
        self.theta = float(theta)
        super().__init__(**kwargs)

    def risky_weight(
        self, forecast: float, fit: ARForecastFit, rf_threshold: float | None = None
    ) -> float:
        return optimal_capital_weight(forecast, fit, theta=self.theta)


def monthly_returns_to_prices(
    risky_returns: pd.Series,
    risk_free_returns: pd.Series,
    asset_name: str,
) -> pd.DataFrame:
    """Convert monthly simple returns to a price panel with a prior-month anchor."""
    risky = pd.Series(risky_returns, dtype=float).sort_index()
    rf = pd.Series(risk_free_returns, dtype=float).reindex(risky.index)
    if risky.empty or not risky.index.equals(rf.index):
        raise ValueError("Risky and RF returns must share a nonempty monthly index.")
    if not isinstance(risky.index, pd.DatetimeIndex) or risky.index.has_duplicates:
        raise ValueError("Monthly return indexes must be unique datetimes.")
    if not risky.index.to_period("M").is_unique:
        raise ValueError("Monthly return indexes must contain one row per month.")
    month_ends = risky.index.to_period("M").to_timestamp("M")
    if not risky.index.equals(month_ends):
        raise ValueError("Monthly returns must be labeled at calendar month-end.")
    if not np.isfinite(risky.to_numpy()).all() or not np.isfinite(rf.to_numpy()).all():
        raise ValueError("Monthly risky and RF returns must be complete and finite.")
    if (risky.to_numpy() <= -1.0).any() or (rf.to_numpy() <= -1.0).any():
        raise ValueError("Monthly simple returns must be greater than -100%.")
    anchor = risky.index[0] - pd.offsets.MonthEnd(1)
    index = pd.DatetimeIndex([anchor]).append(risky.index)
    prices = pd.DataFrame(index=index, columns=[asset_name, CASH_COLUMN], dtype=float)
    prices.iloc[0] = 1.0
    prices.loc[risky.index, asset_name] = (1.0 + risky).cumprod().to_numpy()
    prices.loc[risky.index, CASH_COLUMN] = (1.0 + rf).cumprod().to_numpy()
    return prices


def load_paper_data() -> tuple[pd.DataFrame, pd.DataFrame, pd.Series]:
    """Load exact monthly French 12-industry, 10-size-decile, and RF data."""
    from data.ensure_cache import ensure_cache

    industry_path = ensure_cache("french_5618712_industry_12_vw_monthly.parquet")
    size_path = ensure_cache("french_1951931_size_total_monthly.parquet")
    ff3_path = ensure_cache("french_ff3_monthly.parquet")
    industry = pd.read_parquet(industry_path)
    size = pd.read_parquet(size_path)
    ff3 = pd.read_parquet(ff3_path)
    if "RF" not in ff3.columns:
        raise ValueError("French FF3 cache has no RF column.")
    rf = pd.to_numeric(ff3["RF"], errors="coerce") / 100.0
    rf.index = pd.DatetimeIndex(rf.index).to_period("M").to_timestamp("M")
    size_columns = [f"S{i}" for i in range(1, 11)]
    missing_size = [column for column in size_columns if column not in size.columns]
    if missing_size:
        raise ValueError(f"French size cache is missing deciles: {missing_size!r}")

    expected = pd.date_range(TRAIN_START, SAMPLE_END, freq="ME")
    industry = industry.reindex(expected)
    size = size.reindex(expected)[size_columns]
    rf = rf.reindex(expected)
    if industry.shape[1] != 12 or industry.columns.has_duplicates:
        raise ValueError("French industry cache must contain the exact 12 unique industry portfolios.")
    if len(expected) != 1182:
        raise ArithmeticError("Unexpected paper sample month count.")
    if not np.isfinite(industry.to_numpy(dtype=float)).all():
        raise ValueError("French 12-industry panel has missing values in the paper sample.")
    if not np.isfinite(size.to_numpy(dtype=float)).all():
        raise ValueError("French 10-size-decile panel has missing values in the paper sample.")
    if not np.isfinite(rf.to_numpy(dtype=float)).all():
        raise ValueError("French RF panel has missing values in the paper sample.")
    return industry.astype(float), size.astype(float), rf.astype(float)


def _strategy_metrics(
    total_returns: pd.Series,
    risk_free_returns: pd.Series,
    risky_weights: pd.Series,
) -> dict[str, float | int]:
    total = pd.Series(total_returns, dtype=float)
    rf = pd.Series(risk_free_returns, dtype=float).reindex(total.index)
    weights = pd.Series(risky_weights, dtype=float).reindex(total.index)
    if total.empty or not np.isfinite(total.to_numpy()).all() or not np.isfinite(rf.to_numpy()).all():
        raise ValueError("OOS strategy and RF returns must be complete and finite.")
    excess = total - rf
    total_vol = float(total.std(ddof=1))
    excess_vol = float(excess.std(ddof=1))
    # Conventional Sharpe uses volatility of excess returns, not total returns.
    sharpe = (
        float(excess.mean() * np.sqrt(MONTHS_PER_YEAR) / excess_vol)
        if excess_vol > 0
        else float("nan")
    )
    total_vol_denom_sharpe = (
        float(excess.mean() * np.sqrt(MONTHS_PER_YEAR) / total_vol)
        if total_vol > 0
        else float("nan")
    )
    solvent = bool((1.0 + total > 0.0).all())
    if solvent:
        wealth = (1.0 + total).cumprod()
        cagr = float(wealth.iloc[-1] ** (MONTHS_PER_YEAR / len(total)) - 1.0)
        max_dd = float((wealth / wealth.cummax() - 1.0).min())
    else:
        cagr = float("nan")
        max_dd = float("nan")
    return {
        "observations": int(len(total)),
        "annualized_sharpe": sharpe,
        "annualized_mean_excess": float(excess.mean() * MONTHS_PER_YEAR),
        "annualized_total_volatility": float(total_vol * np.sqrt(MONTHS_PER_YEAR)),
        "annualized_excess_volatility": float(excess_vol * np.sqrt(MONTHS_PER_YEAR)),
        "sharpe_total_volatility_denominator_diagnostic": total_vol_denom_sharpe,
        "cagr_theta_1": cagr,
        "max_drawdown_theta_1": max_dd,
        "solvent_theta_1": int(solvent),
        "mean_risky_weight_theta_1": float(weights.mean()),
        "median_risky_weight_theta_1": float(weights.median()),
        "min_risky_weight_theta_1": float(weights.min()),
        "max_risky_weight_theta_1": float(weights.max()),
        "short_month_fraction_theta_1": float((weights < 0.0).mean()),
        "leveraged_month_fraction_theta_1": float((weights > 1.0).mean()),
    }


def run_asset_backtest(
    returns: pd.Series,
    risk_free: pd.Series,
    asset_name: str,
    strategy: str,
) -> dict[str, object]:
    """Run one portfolio through the base Algo.run path and score its OOS stream."""
    prices = monthly_returns_to_prices(returns, risk_free, asset_name)
    if strategy == "B&H":
        weights = pd.DataFrame(0.0, index=prices.index, columns=[asset_name, CASH_COLUMN])
        weights[asset_name] = 1.0
        result = None
    elif strategy in ("TF", "TF_current_rf"):
        mode = "current" if strategy == "TF_current_rf" else "training_mean"
        result = ZakamulinAR12TrendFollowing(
            rf_threshold_mode=mode
        ).run(prices, log_progress=False)
        weights = result.B
    elif strategy in ("OCA", "OCA_excess_sigma", "OCA_expanding_oos_moments", "OCA_excess_target"):
        sigma_method = "excess" if strategy in ("OCA_excess_sigma", "OCA_excess_target") else "total"
        rho_target_mode = "excess" if strategy == "OCA_excess_target" else "total"
        moment_mode = "expanding_oos_annual" if strategy == "OCA_expanding_oos_moments" else "in_sample"
        result = ZakamulinAR12OptimalCapitalAllocation(
            theta=1.0,
            sigma_r_method=sigma_method,
            forecast_moment_mode=moment_mode,
            rho_target_mode=rho_target_mode,
        ).run(prices, log_progress=False)
        weights = result.B
    else:
        raise ValueError("strategy must be one of B&H, TF, or OCA.")

    if strategy == "B&H":
        held = weights
        relatives = prices.div(prices.shift(1))
        relatives.iloc[0] = 1.0
    else:
        held = weights.shift(1)
        relatives = result.X

    total = (
        held[asset_name] * (relatives[asset_name] - 1.0)
        + held[CASH_COLUMN] * (relatives[CASH_COLUMN] - 1.0)
    )
    total = total.loc[OOS_START:SAMPLE_END]
    rf_oos = risk_free.reindex(total.index)
    risky_weights = held[asset_name].reindex(total.index)
    metrics = _strategy_metrics(total, rf_oos, risky_weights)
    if strategy != "B&H":
        engine_total = (result.r - 1.0).reindex(total.index)
        metrics["algo_result_matches_raw"] = int(
            np.allclose(engine_total.to_numpy(), total.to_numpy(), rtol=1e-10, atol=1e-12)
        )
        metrics["algo_result_ruin_clipped_months"] = int(
            np.sum((total.to_numpy() <= -1.0) & np.isfinite(total.to_numpy()))
        )
    return {
        "asset": asset_name,
        "strategy": strategy,
        **metrics,
    }


def run_paper_replication(
    industry: pd.DataFrame,
    size: pd.DataFrame,
    risk_free: pd.Series,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run B&H, TF and OCA separately on all 22 paper portfolios."""
    expected = pd.date_range(TRAIN_START, SAMPLE_END, freq="ME")
    for name, panel in (("industry", industry), ("size", size)):
        if not panel.index.equals(expected):
            raise ValueError(f"{name} panel does not match July 1926–December 2024.")
        if not np.isfinite(panel.to_numpy(dtype=float)).all():
            raise ValueError(f"{name} panel contains missing values.")
    rf = pd.Series(risk_free, dtype=float).reindex(expected)
    if not np.isfinite(rf.to_numpy()).all():
        raise ValueError("RF panel does not match the complete paper sample.")

    rows: list[dict[str, object]] = []
    for universe, panel in (("industry_12", industry), ("size_10", size)):
        for asset in panel.columns:
            for strategy in ("B&H", "TF", "OCA"):
                rows.append(
                    {
                        "universe": universe,
                        **run_asset_backtest(panel[asset], rf, str(asset), strategy),
                    }
                )
    results = pd.DataFrame(rows)
    summary = (
        results.groupby(["universe", "strategy"], sort=False)
        .agg(
            mean_sharpe=("annualized_sharpe", "mean"),
            median_sharpe=("annualized_sharpe", "median"),
            mean_annualized_excess=("annualized_mean_excess", "mean"),
            mean_annualized_volatility=("annualized_total_volatility", "mean"),
            mean_cagr_theta_1=("cagr_theta_1", "mean"),
            mean_max_drawdown_theta_1=("max_drawdown_theta_1", "mean"),
            solvent_asset_count=("solvent_theta_1", "sum"),
            asset_count=("asset", "count"),
        )
        .reset_index()
    )
    paper = {
        ("industry_12", "B&H"): 0.413,
        ("industry_12", "TF"): 0.465,
        ("industry_12", "OCA"): 0.407,
        ("size_10", "B&H"): 0.445,
        ("size_10", "TF"): 0.543,
        ("size_10", "OCA"): 0.505,
    }
    summary["paper_sharpe"] = [
        paper[(row.universe, row.strategy)] for row in summary.itertuples()
    ]
    summary["sharpe_error"] = summary["mean_sharpe"] - summary["paper_sharpe"]
    return results, summary


def run_estimator_sensitivity(
    industry: pd.DataFrame,
    size: pd.DataFrame,
    risk_free: pd.Series,
) -> pd.DataFrame:
    """Run explicitly labeled RF-threshold and OCA sigma estimator sensitivities."""
    rows: list[dict[str, object]] = []
    for universe, panel in (("industry_12", industry), ("size_10", size)):
        for asset in panel.columns:
            for strategy in ("TF_current_rf", "OCA_excess_sigma", "OCA_expanding_oos_moments", "OCA_excess_target"):
                rows.append(
                    {
                        "universe": universe,
                        **run_asset_backtest(panel[asset], risk_free, str(asset), strategy),
                    }
                )
    return pd.DataFrame(rows)


def main() -> None:
    industry, size, rf = load_paper_data()
    results, summary = run_paper_replication(industry, size, rf)
    sensitivity = run_estimator_sensitivity(industry, size, rf)
    out = ROOT / "research" / "sandbox" / "results"
    out.mkdir(parents=True, exist_ok=True)
    result_path = out / "zakamulin_5618712_asset_results.csv"
    summary_path = out / "zakamulin_5618712_summary.csv"
    sensitivity_path = out / "zakamulin_5618712_estimator_sensitivity.csv"
    results.to_csv(result_path, index=False)
    summary.to_csv(summary_path, index=False)
    sensitivity.to_csv(sensitivity_path, index=False)
    print(summary.to_string(index=False, float_format=lambda value: f"{value:.4f}"))
    print("ESTIMATOR SENSITIVITY (not paper baseline)")
    print(
        sensitivity.groupby(["universe", "strategy"])["annualized_sharpe"]
        .agg(["mean", "median"])
        .to_string(float_format=lambda value: f"{value:.4f}")
    )
    print(f"Saved asset results to {result_path}")
    print(f"Saved summary to {summary_path}")


if __name__ == "__main__":
    main()
