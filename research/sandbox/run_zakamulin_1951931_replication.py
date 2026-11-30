#!/usr/bin/env python3
"""Build the monthly predictor panel and reproduce SSRN 1951931 OOS strategy."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
from scipy.stats import t as student_t

from data.ensure_cache import ensure_cache
from research.sandbox.zakamulin_size_premium_forecast import (
    INITIAL_ESTIMATION_MONTHS,
    PAPER_PREDICTORS,
    active_size_decile_backtest,
    recursive_aic_forecasts,
)

DATA_DIR = ROOT / "data"
RESULTS_DIR = Path(__file__).resolve().parent / "results"
SAMPLE_START = "1927-01-31"
SAMPLE_END = "2010-12-31"
OOS_START = "1947-01-31"
ROUND_TRIP_COST_PCT = 0.5


def _month_end_index(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    result.index = pd.DatetimeIndex(result.index).to_period("M").to_timestamp("M")
    return result.sort_index()


def _monthly_fred_panel(frame: pd.DataFrame) -> pd.DataFrame:
    """Keep monthly BAA/AAA observations and collapse mixed-frequency FRED rows."""
    required = ["BAA", "AAA"]
    missing = [column for column in required if column not in frame.columns]
    if missing:
        raise ValueError(f"FRED panel is missing required series: {missing}")
    monthly = frame.loc[:, required].dropna(how="all").copy()
    monthly.index = pd.DatetimeIndex(monthly.index).to_period("M").to_timestamp("M")
    return monthly.groupby(level=0).last().sort_index()


def load_monthly_sources() -> tuple[pd.Series, pd.DataFrame, pd.DataFrame, pd.Series]:
    """Load exact French SMB/HML/MOM/size/MKT/YLD and Shiller/FRED predictors."""
    total_path = ensure_cache("french_1951931_size_total_monthly.parquet")
    exdiv_path = ensure_cache("french_1951931_size_exdiv_monthly.parquet")
    ff3_path = ensure_cache("french_ff3_monthly.parquet")
    mom_path = ensure_cache("french_mom_monthly.parquet")
    shiller_path = ensure_cache("shiller_sp500_price_monthly.csv")

    # French archive parser stores returns in decimals; this paper's macro
    # panel and SMB target are in percentage points.
    total = _month_end_index(pd.read_parquet(total_path)) * 100.0
    exdiv = _month_end_index(pd.read_parquet(exdiv_path)) * 100.0
    ff3 = _month_end_index(pd.read_parquet(ff3_path))
    mom = _month_end_index(pd.read_parquet(mom_path))
    shiller = pd.read_csv(shiller_path, parse_dates=["Date"]).set_index("Date").sort_index()

    if not {"MKT", *[f"S{i}" for i in range(1, 11)]}.issubset(total.columns):
        raise ValueError("French size total-return cache lacks Hi20 MKT or S1-S10 deciles.")
    if "MKT_exdiv" not in exdiv:
        raise ValueError("French size ex-dividend cache lacks the Hi20 series.")
    if not {"SMB", "HML", "RF"}.issubset(ff3.columns):
        raise ValueError("French FF3 monthly cache lacks SMB, HML, or RF.")
    mom_column = "Mom" if "Mom" in mom else "MOM" if "MOM" in mom else None
    if mom_column is None:
        raise ValueError("French momentum monthly cache has no Mom column.")
    if not {"CPI", "Rate"}.issubset(shiller.columns):
        raise ValueError("Shiller monthly cache must contain CPI and Rate columns.")

    # French portfolio/factor returns are percentage points, not decimals.
    # The source begins July 1926; permit a partial first-year sum so
    # the stated Jan-1927 initial estimation window remains 240 months.
    dividend_yield = (total["MKT"] - exdiv["MKT_exdiv"]).rolling(
        12, min_periods=1
    ).sum()
    fred_path = DATA_DIR / "fred_cache.csv"
    fred_raw = pd.read_csv(fred_path, index_col=0, parse_dates=True).sort_index()
    fred = _monthly_fred_panel(fred_raw)

    rf = ff3["RF"].replace([-99.99, -999.0, -99.0], np.nan)
    macro = pd.DataFrame(index=ff3.index)
    macro["MKT"] = total["MKT"]
    macro["YLD"] = dividend_yield
    macro["HML"] = ff3["HML"]
    macro["MOM"] = mom[mom_column]
    macro["MARKET_EXCESS"] = ff3["Mkt-RF"]
    macro["SMB_FACTOR"] = ff3["SMB"]
    macro["DEF"] = fred["BAA"] - fred["AAA"]
    macro["TBL"] = rf
    # Shiller's long-term government bond rate is used as the long-yield
    # proxy; the paper's Ibbotson 30-year series is not bundled in the repo.
    macro["TRM"] = shiller["Rate"] - rf
    macro["INF"] = shiller["CPI"].pct_change(fill_method=None) * 100.0

    smb = ff3["SMB"].replace([-99.99, -999.0, -99.0], np.nan).rename("SMB")
    macro = macro.replace([-99.99, -999.0, -99.0], np.nan)
    size_deciles = total.loc[:, [f"S{i}" for i in range(1, 11)]]
    return smb, macro, size_deciles, rf


def build_predictor_panel(
    smb: pd.Series,
    raw_predictors: pd.DataFrame,
) -> pd.DataFrame:
    """Lag every predictor one month; row t forecasts SMB in month t."""
    predictors = raw_predictors.reindex(smb.index).copy()
    predictors["SMB_LAG"] = smb
    predictors = predictors.loc[:, list(PAPER_PREDICTORS)].shift(1)
    return predictors.loc[SAMPLE_START:SAMPLE_END]


def _initial_training_observation_requirement(
    predictors: pd.DataFrame,
    target: pd.Series,
    initial_window: int,
) -> tuple[int, list[str], list[str]]:
    """Allow only the known first-month MOM boundary gap in the initial window."""
    initial = predictors.iloc[:initial_window]
    initial_target = target.reindex(initial.index)
    if len(initial) != initial_window:
        raise ValueError(
            f"Need {initial_window} calendar months for the initial estimation window."
        )
    complete = initial.notna().all(axis=1) & initial_target.notna()
    if complete.all():
        return initial_window, [], []

    missing_dates = initial.index[~complete]
    missing_predictors = initial.columns[initial.isna().any(axis=0)].tolist()
    is_known_mom_boundary_gap = (
        len(missing_dates) == 1
        and missing_dates[0] == initial.index[0]
        and initial.isna().sum().sum() == 1
        and missing_predictors == ["MOM"]
        and initial_target.notna().all()
    )
    if is_known_mom_boundary_gap:
        return initial_window - 1, [str(missing_dates[0].date())], missing_predictors

    raise ValueError(
        "Initial estimation window has unexpected missing data; refusing to "
        f"silently shorten it. Missing dates={list(missing_dates)}, "
        f"predictors={missing_predictors}."
    )


def forecast_diagnostics(forecasts: pd.DataFrame) -> pd.DataFrame:
    frame = forecasts.dropna(
        subset=["forecast_smb", "historical_mean_forecast", "actual_smb"]
    )
    error = frame["actual_smb"] - frame["forecast_smb"]
    historical_error = frame["actual_smb"] - frame["historical_mean_forecast"]
    msfe_predictive = float(np.mean(np.square(error)))
    msfe_historical = float(np.mean(np.square(historical_error)))
    variance = float(
        ((frame["actual_smb"] - frame["actual_smb"].mean()) ** 2).sum()
    )
    positive_actual = frame["actual_smb"] > 0.0
    negative_actual = ~positive_actual
    hm_statistic = (
        float((frame.loc[positive_actual, "forecast_smb"] > 0.0).mean())
        + float((frame.loc[negative_actual, "forecast_smb"] <= 0.0).mean())
        if positive_actual.any() and negative_actual.any()
        else np.nan
    )
    return pd.DataFrame(
        [
            {
                "forecast_start": str(frame.index[0].date()),
                "forecast_end": str(frame.index[-1].date()),
                "observations": int(len(frame)),
                "correlation": float(frame["forecast_smb"].corr(frame["actual_smb"])),
                "rmse": float(np.sqrt(msfe_predictive)),
                "mae": float(np.mean(np.abs(error))),
                "directional_accuracy": float(
                    np.mean(np.sign(frame["forecast_smb"]) == np.sign(frame["actual_smb"]))
                ),
                "henriksson_merton_hm_s": hm_statistic,
                "msfe_predictive": msfe_predictive,
                "msfe_historical_mean": msfe_historical,
                "msfe_ratio_restricted_to_unrestricted": (
                    msfe_historical / msfe_predictive
                    if msfe_predictive > 0.0
                    else float("inf")
                ),
                "oos_r_squared_vs_historical_mean": (
                    1.0 - msfe_predictive / msfe_historical
                    if msfe_historical > 0.0
                    else np.nan
                ),
                "r_squared_vs_sample_mean": (
                    1.0 - np.square(error).sum() / variance
                    if variance > 0.0
                    else np.nan
                ),
                "initial_estimation_months": INITIAL_ESTIMATION_MONTHS,
                "predictor_count": len(PAPER_PREDICTORS),
            }
        ]
    )


def _performance_row(
    returns_percent: pd.Series,
    risk_free_percent: pd.Series,
    name: str,
) -> dict[str, float | int | str]:
    returns = pd.to_numeric(returns_percent, errors="coerce").dropna() / 100.0
    rf = pd.to_numeric(risk_free_percent.reindex(returns.index), errors="coerce") / 100.0
    valid = pd.concat([returns.rename("return"), rf.rename("rf")], axis=1).dropna()
    returns = valid["return"]
    excess = valid["return"] - valid["rf"]
    wealth = (1.0 + returns).cumprod()
    years = len(returns) / 12.0
    volatility = float(returns.std(ddof=1) * np.sqrt(12.0))
    excess_volatility = float(excess.std(ddof=1) * np.sqrt(12.0))
    return {
        "strategy": name,
        "observations": int(len(returns)),
        "annualized_mean_return": float(returns.mean() * 12.0 * 100.0),
        "annualized_excess_return": float(excess.mean() * 12.0 * 100.0),
        "annualized_volatility": volatility * 100.0,
        "monthly_sharpe": (
            float(excess.mean() / excess.std(ddof=1))
            if excess.std(ddof=1) > 0.0
            else float("nan")
        ),
        "annualized_sharpe": (
            float(excess.mean() * np.sqrt(12.0) / excess.std(ddof=1))
            if excess.std(ddof=1) > 0.0
            else float("nan")
        ),
        "cagr": float((wealth.iloc[-1] ** (1.0 / years) - 1.0) * 100.0),
        "max_drawdown": float((wealth / wealth.cummax() - 1.0).min() * 100.0),
        "annualized_excess_volatility": excess_volatility * 100.0,
    }


def _ols_coefficient_metrics(
    target: pd.Series,
    features: pd.DataFrame | np.ndarray,
    coefficient_index: int,
) -> tuple[float, float, float]:
    """Return an OLS coefficient, conventional t-statistic, and two-sided p-value."""
    y = np.asarray(target, dtype=float)
    x = np.asarray(features, dtype=float)
    if x.ndim == 1:
        x = x.reshape(-1, 1)
    design = np.column_stack([np.ones(len(y)), x])
    if len(y) <= design.shape[1]:
        return np.nan, np.nan, np.nan
    coefficients, _, rank, _ = np.linalg.lstsq(design, y, rcond=None)
    if rank < design.shape[1]:
        return np.nan, np.nan, np.nan
    residuals = y - design @ coefficients
    degrees_freedom = len(y) - design.shape[1]
    variance = float(residuals @ residuals) / degrees_freedom
    covariance = variance * np.linalg.inv(design.T @ design)
    standard_error = float(np.sqrt(max(covariance[coefficient_index, coefficient_index], 0.0)))
    if standard_error <= 0.0:
        return float(coefficients[coefficient_index]), np.nan, np.nan
    statistic = float(coefficients[coefficient_index] / standard_error)
    p_value = float(2.0 * student_t.sf(abs(statistic), degrees_freedom))
    return float(coefficients[coefficient_index]), statistic, p_value


def _paper_performance_metrics(
    portfolio_returns: pd.Series,
    risk_free: pd.Series,
    market_excess: pd.Series,
    smb_factor: pd.Series,
    hml_factor: pd.Series,
    momentum_factor: pd.Series,
    *,
    portfolio: str,
    period: str,
    start: str,
) -> dict[str, float | int | str]:
    """Reproduce the paper's monthly Sharpe, CAPM/FF/FFC alpha, and TM gamma."""
    frame = pd.concat(
        [
            portfolio_returns.rename("portfolio"),
            risk_free.rename("rf"),
            market_excess.rename("market"),
            smb_factor.rename("smb"),
            hml_factor.rename("hml"),
            momentum_factor.rename("mom"),
        ],
        axis=1,
    ).loc[start:SAMPLE_END].dropna()
    excess = frame["portfolio"] - frame["rf"]
    market = frame["market"]
    capm_alpha, capm_t, capm_p = _ols_coefficient_metrics(
        excess, market, 0
    )
    ff_alpha, ff_t, ff_p = _ols_coefficient_metrics(
        excess, frame[["market", "smb", "hml"]], 0
    )
    ffc_alpha, ffc_t, ffc_p = _ols_coefficient_metrics(
        excess, frame[["market", "smb", "hml", "mom"]], 0
    )
    market_decimal = market.to_numpy() / 100.0
    tm_features = np.column_stack([market_decimal, np.square(market_decimal)])
    tm_gamma, tm_t, tm_p = _ols_coefficient_metrics(
        excess / 100.0, tm_features, 2
    )
    return {
        "period": period,
        "portfolio": portfolio,
        "observations": int(len(frame)),
        "monthly_sharpe": (
            float(excess.mean() / excess.std(ddof=1))
            if len(excess) > 1 and excess.std(ddof=1) > 0.0
            else np.nan
        ),
        "capm_alpha_pct_per_month": capm_alpha,
        "capm_t_stat": capm_t,
        "capm_p_value": capm_p,
        "ff_alpha_pct_per_month": ff_alpha,
        "ff_t_stat": ff_t,
        "ff_p_value": ff_p,
        "ffc_alpha_pct_per_month": ffc_alpha,
        "ffc_t_stat": ffc_t,
        "ffc_p_value": ffc_p,
        "tm_gamma": tm_gamma,
        "tm_t_stat": tm_t,
        "tm_p_value": tm_p,
    }


def run_replication() -> tuple[
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
    pd.DataFrame,
]:
    smb, raw_predictors, size_deciles, rf = load_monthly_sources()
    predictors = build_predictor_panel(smb, raw_predictors)
    target = smb.reindex(predictors.index)
    minimum_training, missing_dates, missing_predictors = (
        _initial_training_observation_requirement(
            predictors, target, INITIAL_ESTIMATION_MONTHS
        )
    )
    forecasts = recursive_aic_forecasts(
        predictors,
        target,
        initial_window=INITIAL_ESTIMATION_MONTHS,
        min_train_observations=minimum_training,
    )
    gross_active, net_active, switch_costs = active_size_decile_backtest(
        forecasts,
        size_deciles,
        round_trip_cost=ROUND_TRIP_COST_PCT,
    )
    gross_active = gross_active.loc[OOS_START:SAMPLE_END]
    net_active = net_active.loc[OOS_START:SAMPLE_END]
    switch_costs = switch_costs.loc[OOS_START:SAMPLE_END]

    performance = []
    for name in gross_active.columns:
        gross_row = _performance_row(gross_active[name], rf, f"{name}_gross")
        net_row = _performance_row(net_active[name], rf, f"{name}_net")
        switch_count = int((switch_costs[name] > 0.0).sum())
        gross_row["switch_count"] = switch_count
        net_row["switch_count"] = switch_count
        net_row["round_trip_cost_pct"] = ROUND_TRIP_COST_PCT
        performance.extend([gross_row, net_row])
    for name in [f"S{i}" for i in range(1, 6)] + ["S10"]:
        performance.append(
            _performance_row(
                size_deciles.loc[OOS_START:SAMPLE_END, name],
                rf,
                f"buy_hold_{name}",
            )
        )
    performance_frame = pd.DataFrame(performance)
    model_frequency = (
        forecasts["selected_predictors"]
        .value_counts(dropna=False)
        .rename_axis("selected_predictors")
        .reset_index(name="forecast_origins")
    )
    model_frequency["predictor_count"] = model_frequency["selected_predictors"].map(
        lambda value: 0 if not value else len(str(value).split(","))
    )
    paper_metrics = []
    market_excess = raw_predictors["MARKET_EXCESS"]
    smb_factor = raw_predictors["SMB_FACTOR"]
    hml_factor = raw_predictors["HML"]
    momentum_factor = raw_predictors["MOM"]
    periods = (("1947-2010", OOS_START), ("1976-2010", "1976-01-31"))
    for period, start in periods:
        for name in gross_active.columns:
            paper_metrics.append(
                _paper_performance_metrics(
                    gross_active[name],
                    rf,
                    market_excess,
                    smb_factor,
                    hml_factor,
                    momentum_factor,
                    portfolio=name.replace("_switch", "-S10"),
                    period=period,
                    start=start,
                )
            )
        for name in [f"S{i}" for i in range(1, 6)] + ["S10"]:
            paper_metrics.append(
                _paper_performance_metrics(
                    size_deciles[name],
                    rf,
                    market_excess,
                    smb_factor,
                    hml_factor,
                    momentum_factor,
                    portfolio=name,
                    period=period,
                    start=start,
                )
            )
    paper_metrics_frame = pd.DataFrame(paper_metrics)
    audit = pd.DataFrame(
        [
            {
                "sample_start": SAMPLE_START,
                "sample_end": SAMPLE_END,
                "initial_calendar_months": INITIAL_ESTIMATION_MONTHS,
                "initial_complete_observations": minimum_training,
                "initial_missing_dates": ";".join(missing_dates),
                "initial_missing_predictors": ";".join(missing_predictors),
                "first_oos_forecast": str(forecasts.index[0].date()),
                "last_oos_forecast": str(forecasts.index[-1].date()),
                "predictor_count": len(PAPER_PREDICTORS),
                "predictors": ",".join(PAPER_PREDICTORS),
                "model_selection": "expanding recursive AIC across all 2^9 subsets",
                "mkt_definition": "French value-weighted Hi 20 top market-cap quintile total return",
                "yld_definition": "12-month moving sum of Hi 20 total minus ex-dividend returns",
                "tbl_definition": "French FF3 one-month RF return proxy for Ibbotson T-bill return",
                "trm_definition": "Shiller long-term government bond Rate minus French RF; proxy for paper 30-year yield spread",
                "def_definition": "FRED monthly BAA minus AAA; mixed-frequency rows collapsed by month-end",
                "inf_definition": "Shiller CPI month-over-month percent change",
                "round_trip_cost_pct": ROUND_TRIP_COST_PCT,
                "cost_method": "0.5 percentage points on each full S_i-to-S10 or S10-to-S_i switch; no initial entry charge",
                "training_months": INITIAL_ESTIMATION_MONTHS,
                "oos_observations": len(forecasts),
            }
        ]
    )
    return (
        forecasts,
        gross_active,
        net_active,
        switch_costs,
        performance_frame,
        paper_metrics_frame,
        pd.concat(
            [
                audit.assign(record_type="source_audit"),
                forecast_diagnostics(forecasts).assign(record_type="forecast_metrics"),
            ],
            ignore_index=True,
        ),
    )



def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (
        forecasts,
        gross_active,
        net_active,
        switch_costs,
        performance,
        paper_metrics,
        audit,
    ) = run_replication()
    forecasts.to_csv(RESULTS_DIR / "zakamulin_1951931_smb_forecasts.csv")
    gross_active.to_csv(RESULTS_DIR / "zakamulin_1951931_active_returns.csv")
    net_active.to_csv(RESULTS_DIR / "zakamulin_1951931_active_returns_net.csv")
    switch_costs.to_csv(RESULTS_DIR / "zakamulin_1951931_active_switch_costs.csv")
    performance.to_csv(RESULTS_DIR / "zakamulin_1951931_active_performance.csv", index=False)
    paper_metrics.to_csv(
        RESULTS_DIR / "zakamulin_1951931_paper_table_5_6_metrics.csv",
        index=False,
    )
    audit.to_csv(RESULTS_DIR / "zakamulin_1951931_predictor_audit.csv", index=False)
    forecasts["selected_predictors"].value_counts().rename_axis(
        "selected_predictors"
    ).to_csv(RESULTS_DIR / "zakamulin_1951931_model_selection_frequency.csv")
    print("1951931 recursive monthly SMB forecast diagnostics")
    print(
        forecast_diagnostics(forecasts).to_string(
            index=False, float_format=lambda value: f"{value:.4f}"
        )
    )
    print("Gross and 0.5% round-trip-cost active size-decile portfolio results")
    print(performance.to_string(index=False, float_format=lambda value: f"{value:.4f}"))
    print("Paper Table 5/6 monthly regression metrics (gross, 1947-2010 and 1976-2010)")
    print(
        paper_metrics.to_string(
            index=False, float_format=lambda value: f"{value:.4f}"
        )
    )


if __name__ == "__main__":
    main()
