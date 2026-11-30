#!/usr/bin/env python3
"""Independent public-data Four Horsemen of Economic Risk dashboard.

The public 42 Macro slide deck identifies four cross-country diagnostics:
demographics, private-sector leverage, politics, and balance of payments.
This module recreates those observable axes with UN, BIS, ILO, and World Bank
data. It does not claim to reproduce Bloomberg data or proprietary scoring.
"""
import numpy as np
import pandas as pd

PILLARS = ("demographics", "leverage", "politics", "balance_of_payments")
WORLD_BANK_INDICATORS = {
    "SI.POV.GINI": "gini",
    "BN.CAB.XOKA.GD.ZS": "current_account_pct_gdp",
    "GC.NLD.TOTL.GD.ZS": "fiscal_balance_pct_gdp",
}


def _require_columns(frame, columns, label):
    missing = sorted(set(columns) - set(frame.columns))
    if missing:
        raise ValueError(f"{label} is missing required columns: {missing}")


def build_demographics(wpp, base_year=2026, forecast_years=5):
    """Calculate five-year-forward old-age dependency and working-age CAGR.

    WPP population is grouped by five-year age band. Age 15-64 is working age;
    65+ is older population. Both target years are UN medium-variant projections
    in the current WPP 2024 vintage, not observed future population.
    """
    _require_columns(
        wpp,
        ["iso3", "country", "year", "age_start", "population"],
        "WPP population",
    )
    data = wpp.copy()
    data["year"] = pd.to_numeric(data["year"], errors="coerce")
    data["age_start"] = pd.to_numeric(data["age_start"], errors="coerce")
    data["population"] = pd.to_numeric(data["population"], errors="coerce")
    data = data.dropna(subset=["iso3", "year", "age_start", "population"])
    data = data[data["year"].isin([base_year, base_year + forecast_years])]
    data["population_group"] = np.select(
        [
            data["age_start"].between(15, 60),
            data["age_start"].ge(65),
        ],
        ["working_age", "older"],
        default="other",
    )
    grouped = (
        data[data["population_group"] != "other"]
        .groupby(["iso3", "country", "year", "population_group"])["population"]
        .sum()
        .unstack("population_group")
        .reindex(columns=["working_age", "older"])
        .reset_index()
    )
    base = grouped[grouped["year"] == base_year].drop(columns="year").rename(
        columns={
            "working_age": "working_age_population_base",
            "older": "older_population_base",
        }
    )
    future = grouped[grouped["year"] == base_year + forecast_years].drop(
        columns="year"
    ).rename(
        columns={
            "working_age": "working_age_population_forward",
            "older": "older_population_forward",
        }
    )
    merged = base.merge(future, on=["iso3", "country"], how="inner")
    merged["old_age_dependency_ratio_forward"] = (
        100.0
        * merged["older_population_forward"]
        / merged["working_age_population_forward"]
    )
    merged["working_age_population_cagr_5y"] = (
        merged["working_age_population_forward"]
        / merged["working_age_population_base"]
    ) ** (1.0 / forecast_years) - 1.0
    merged["demographics_base_year"] = int(base_year)
    merged["demographics_forward_year"] = int(base_year + forecast_years)
    return merged


def _latest_bis_zscore(frame, value_name, output_prefix, window_quarters=20):
    _require_columns(frame, ["iso3", "period", "value"], output_prefix)
    rows = []
    data = frame.copy()
    data["value"] = pd.to_numeric(data["value"], errors="coerce")
    data = data.dropna(subset=["iso3", "period", "value"])
    for iso3, group in data.groupby("iso3"):
        group = group.sort_values("period")
        values = group["value"].astype(float)
        latest = float(values.iloc[-1])
        history = values.iloc[-window_quarters - 1 : -1]
        zscore = np.nan
        if len(history) == window_quarters:
            std = float(history.std(ddof=1))
            if np.isfinite(std) and std > 0:
                zscore = (latest - float(history.mean())) / std
        rows.append(
            {
                "iso3": iso3,
                value_name: latest,
                f"{output_prefix}_z5y": zscore,
                f"{output_prefix}_period": str(group["period"].iloc[-1]),
                f"{output_prefix}_history_quarters": len(history),
            }
        )
    return pd.DataFrame(rows)


def build_leverage(credit, dsr, window_quarters=20):
    """Build five-year z-scores for private credit/GDP and private-sector DSR."""
    credit_latest = _latest_bis_zscore(
        credit, "credit_gdp_ratio", "credit_gdp", window_quarters
    )
    dsr_latest = _latest_bis_zscore(
        dsr, "debt_service_ratio", "debt_service", window_quarters
    )
    return credit_latest.merge(dsr_latest, on="iso3", how="outer")


def _latest_world_bank(world_bank, indicator, value_name, current_year, max_age):
    selected = world_bank[world_bank["indicator"] == indicator].copy()
    selected["year"] = pd.to_numeric(selected["year"], errors="coerce")
    selected["value"] = pd.to_numeric(selected["value"], errors="coerce")
    selected = selected.dropna(subset=["iso3", "year", "value"])
    selected = selected[
        selected["year"].between(current_year - max_age, current_year)
    ]
    selected = selected.sort_values(["iso3", "year"])
    selected = selected.drop_duplicates("iso3", keep="last")
    return selected[["iso3", "year", "value"]].rename(
        columns={"year": f"{value_name}_year", "value": value_name}
    )


def build_politics(world_bank, ilo_epr, current_year=2026):
    """Build the Gini / prime-working-age employment-to-population axes."""
    _require_columns(
        world_bank, ["iso3", "indicator", "year", "value"], "World Bank data"
    )
    _require_columns(ilo_epr, ["iso3", "year", "value"], "ILOSTAT prime-age EPR")
    gini = _latest_world_bank(
        world_bank, "SI.POV.GINI", "gini", current_year, max_age=10
    )
    epr = ilo_epr.copy()
    epr["year"] = pd.to_numeric(epr["year"], errors="coerce")
    epr["value"] = pd.to_numeric(epr["value"], errors="coerce")
    epr = epr.dropna(subset=["iso3", "year", "value"])
    epr = epr[epr["year"].between(current_year - 5, current_year)]
    epr = epr.sort_values(["iso3", "year"]).drop_duplicates("iso3", keep="last")
    epr = epr[["iso3", "year", "value"]].rename(
        columns={"year": "prime_age_epr_year", "value": "prime_age_epr"}
    )
    return gini.merge(epr, on="iso3", how="outer")


def build_balance_of_payments(world_bank, current_year=2026):
    """Build current-account and general-government fiscal-balance axes."""
    _require_columns(
        world_bank, ["iso3", "indicator", "year", "value"], "World Bank data"
    )
    current_account = _latest_world_bank(
        world_bank,
        "BN.CAB.XOKA.GD.ZS",
        "current_account_pct_gdp",
        current_year,
        max_age=3,
    )
    fiscal = _latest_world_bank(
        world_bank,
        "GC.NLD.TOTL.GD.ZS",
        "fiscal_balance_pct_gdp",
        current_year,
        max_age=3,
    )
    return current_account.merge(fiscal, on="iso3", how="outer")


def _cross_sectional_percentile(values, high_is_risk=True):
    percentile = values.rank(method="average", pct=True)
    if not high_is_risk:
        percentile = 1.0 - percentile
    return percentile * 100.0


def build_four_horsemen_dashboard(
    wpp,
    credit,
    dsr,
    world_bank,
    ilo_epr,
    base_year=2026,
    forecast_years=5,
    current_year=2026,
):
    """Merge four public-data risk pillars and calculate relative risk percentiles.

    Each pillar score equally averages the percentile ranks of its two axes.
    The overall score is available only when all four pillars are populated.
    Scores are relative to the countries with available data, not default
    probabilities or absolute sovereign-risk ratings.
    """
    demographics = build_demographics(wpp, base_year, forecast_years)
    leverage = build_leverage(credit, dsr)
    politics = build_politics(world_bank, ilo_epr, current_year)
    bop = build_balance_of_payments(world_bank, current_year)
    dashboard = demographics.merge(leverage, on="iso3", how="outer")
    dashboard = dashboard.merge(politics, on="iso3", how="outer")
    dashboard = dashboard.merge(bop, on="iso3", how="outer")

    demographic_axes = pd.concat(
        [
            _cross_sectional_percentile(
                dashboard["old_age_dependency_ratio_forward"], high_is_risk=True
            ),
            _cross_sectional_percentile(
                dashboard["working_age_population_cagr_5y"], high_is_risk=False
            ),
        ],
        axis=1,
    )
    leverage_axes = pd.concat(
        [
            _cross_sectional_percentile(dashboard["credit_gdp_z5y"], True),
            _cross_sectional_percentile(dashboard["debt_service_z5y"], True),
        ],
        axis=1,
    )
    politics_axes = pd.concat(
        [
            _cross_sectional_percentile(dashboard["gini"], True),
            _cross_sectional_percentile(dashboard["prime_age_epr"], False),
        ],
        axis=1,
    )
    bop_axes = pd.concat(
        [
            _cross_sectional_percentile(
                dashboard["current_account_pct_gdp"], high_is_risk=False
            ),
            _cross_sectional_percentile(
                dashboard["fiscal_balance_pct_gdp"], high_is_risk=False
            ),
        ],
        axis=1,
    )
    for name, axes in (
        ("demographics", demographic_axes),
        ("leverage", leverage_axes),
        ("politics", politics_axes),
        ("balance_of_payments", bop_axes),
    ):
        score = axes.mean(axis=1).where(axes.notna().all(axis=1))
        dashboard[f"{name}_risk_score"] = score

    pillar_columns = [f"{pillar}_risk_score" for pillar in PILLARS]
    dashboard["pillar_coverage"] = dashboard[pillar_columns].notna().sum(axis=1)
    dashboard["overall_risk_score"] = dashboard[pillar_columns].mean(
        axis=1, skipna=False
    )
    dashboard["overall_risk_rank"] = dashboard["overall_risk_score"].rank(
        ascending=False, method="min"
    )
    for pillar in PILLARS:
        dashboard[f"{pillar}_risk_rank"] = dashboard[
            f"{pillar}_risk_score"
        ].rank(ascending=False, method="min")
    return dashboard.sort_values(
        ["overall_risk_score", "iso3"], ascending=[False, True], na_position="last"
    ).reset_index(drop=True)
