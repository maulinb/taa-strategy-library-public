#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Han, Yang & Zhou (2013), SSRN 1656460: volatility-decile MA timing.

Rule reconstruction, not a numerical replication. The paper forms ten
NYSE/Amex volatility deciles annually from prior-year daily volatility,
equal-weights constituents, and applies 10/20/50/100/200-day moving averages.
This module consumes prepared decile total-return indices and a 30-day T-bill
total-return index. Optional PRICE_DECILE_n columns supply separate ex-dividend
signal prices; the total-return indices remain the performance series. It does
not fabricate CRSP deciles or claim replication.

At close t, hold the decile if P[t] exceeds the mean of the latest L closes;
otherwise hold RF. Returned weights are close-t decisions; AlgoResult applies
the repository's single next-session lag. The MAP is timing return minus
buy-and-hold decile return, a zero-cost difference, not an investable NAV.
"""

from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from algo import Algo  # noqa: E402
from result import AlgoResult  # noqa: E402

PAPER_LOOKBACKS = (10, 20, 50, 100, 200)
PAPER_DECILES = tuple("DECILE_%d" % i for i in range(1, 11))
RF_COLUMN = "RF"


def validate_price_panel(
    panel: pd.DataFrame,
    asset_col: str,
    price_col: str | None = None,
) -> pd.DataFrame:
    """Validate total-return indices, RF, and optional ex-dividend signal prices."""
    required = [asset_col, RF_COLUMN]
    if price_col and price_col != asset_col:
        required.append(price_col)
    missing = [column for column in required if column not in panel.columns]
    if missing:
        raise ValueError("Panel missing required columns: %s" % missing)
    out = panel.loc[:, required].copy().sort_index()
    out.index = pd.to_datetime(out.index)
    if out.index.has_duplicates:
        raise ValueError("Price panel index must not contain duplicate dates.")
    for column in required:
        out[column] = pd.to_numeric(out[column], errors="coerce")
    out = out.dropna()
    if (out <= 0).any().any():
        raise ValueError("Price indices must be positive.")
    return out

def moving_average_signal(prices: pd.Series, lookback: int = 10) -> pd.Series:
    """Close-t signal: 1 iff P[t] > mean of the latest L closes."""
    if not isinstance(lookback, int) or lookback < 2:
        raise ValueError("lookback must be an integer >= 2.")
    close = pd.to_numeric(prices, errors="coerce")
    ma = close.rolling(lookback, min_periods=lookback).mean()
    return (close > ma).astype(float).where(ma.notna()).rename("asset_signal")


def timing_weights(
    panel: pd.DataFrame,
    asset_col: str,
    lookback: int = 10,
    price_col: str | None = None,
) -> pd.DataFrame:
    data = validate_price_panel(panel, asset_col, price_col)
    signal_prices = data[price_col] if price_col else data[asset_col]
    signal = moving_average_signal(signal_prices, lookback).fillna(0.0)
    # Until the MA is defined, remain in the T-bill asset rather than emitting
    # NaN weights; this also keeps AlgoResult fully invested through warm-up.
    return pd.DataFrame({asset_col: signal, RF_COLUMN: 1.0 - signal}, index=data.index)


def timing_strategy_frame(
    panel: pd.DataFrame,
    asset_col: str,
    lookback: int = 10,
    one_way_cost: float = 0.0,
    price_col: str | None = None,
) -> pd.DataFrame:
    """Return prior-close MA timing, switch costs, and MAP spread components.

    The paper charges tau only when entering or exiting the risky decile;
    there are no Treasury-bill transaction costs.
    """
    if not np.isfinite(one_way_cost) or one_way_cost < 0.0 or one_way_cost >= 1.0:
        raise ValueError("one_way_cost must be in [0, 1).")
    data = validate_price_panel(panel, asset_col, price_col)
    signal_prices = data[price_col] if price_col else data[asset_col]
    signal = moving_average_signal(signal_prices, lookback)
    position = signal.shift(1).fillna(0.0)
    asset_returns = data[asset_col].pct_change()
    rf_returns = data[RF_COLUMN].pct_change()
    gross = position * asset_returns + (1.0 - position) * rf_returns
    switch = position.diff().abs().fillna(0.0)
    cost = one_way_cost * switch
    net = gross - cost
    return pd.DataFrame(
        {
            "signal": signal,
            "position": position,
            "asset_return": asset_returns,
            "rf_return": rf_returns,
            "gross_return": gross,
            "switch": switch,
            "cost": cost,
            "net_return": net,
            "map_gross": gross - asset_returns,
            "map_net": net - asset_returns,
        },
        index=data.index,
    )


def daily_strategy_returns(
    panel: pd.DataFrame,
    asset_col: str,
    lookback: int = 10,
    one_way_cost: float = 0.0,
    price_col: str | None = None,
) -> pd.Series:
    """Daily returns using prior-close decisions and transition-only costs."""
    return timing_strategy_frame(
        panel, asset_col, lookback, one_way_cost=one_way_cost, price_col=price_col
    )["net_return"].rename("timing_return")


def holding_diagnostics(signal: pd.Series) -> dict[str, float]:
    """Average in-market spell length and daily fraction of entry/exit switches."""
    state = pd.to_numeric(signal, errors="coerce").dropna().astype(int)
    if state.empty:
        return {"average_holding_days": np.nan, "trading_frequency": np.nan, "switches": 0.0}
    groups = state.ne(state.shift()).cumsum()
    in_market_lengths = state.loc[state.eq(1)].groupby(groups.loc[state.eq(1)]).size()
    switches = (
        float(state.ne(state.shift()).sum() - 1 + state.iloc[0])
        if len(state) else 0.0
    )
    return {
        "average_holding_days": float(in_market_lengths.mean()) if not in_market_lengths.empty else np.nan,
        "trading_frequency": switches / len(signal),
        "switches": switches,
    }


def hac_alpha(
    dependent: pd.Series,
    factors: pd.DataFrame,
    maxlags: int = 5,
) -> dict[str, float]:
    """Daily OLS alpha with Newey-West HAC standard errors."""
    import statsmodels.api as sm

    if not isinstance(maxlags, int) or maxlags < 0:
        raise ValueError("maxlags must be a nonnegative integer.")
    aligned = pd.concat(
        [pd.to_numeric(dependent, errors="coerce").rename("y"), factors],
        axis=1,
    ).replace([np.inf, -np.inf], np.nan).dropna()
    if len(aligned) <= len(factors.columns) + 5:
        raise ValueError("Insufficient observations for factor regression.")
    x = sm.add_constant(aligned.loc[:, factors.columns], has_constant="add")
    fit = sm.OLS(aligned["y"], x).fit(
        cov_type="HAC", cov_kwds={"maxlags": maxlags}
    )
    result = {
        "alpha_ann": float(fit.params["const"] * 252.0),
        "alpha_t": float(fit.tvalues["const"]),
        "nobs": float(fit.nobs),
        "adj_r2": float(fit.rsquared_adj),
    }
    for name in factors.columns:
        result[f"{name}_beta"] = float(fit.params[name])
        result[f"{name}_t"] = float(fit.tvalues[name])
    return result


def align_monthly_conditioning_to_daily(
    monthly: pd.Series | pd.DataFrame,
    daily_index: pd.Index,
    lag_months: int = 1,
) -> pd.Series | pd.DataFrame:
    """Make monthly predictors available only from a later calendar month.

    Each monthly observation is assigned to the first calendar day of the
    month after its observation month (or later, per lag_months), then
    forward-filled onto the daily trading calendar. This conservative
    availability mapping avoids using a month-end value during that same
    month. The conditional regression helper subsequently applies its
    additional one-trading-observation Z_(t-1) lag.
    """
    if not isinstance(lag_months, int) or lag_months < 1:
        raise ValueError("lag_months must be an integer >= 1.")
    values = monthly.copy()
    values.index = pd.to_datetime(values.index)
    if values.index.has_duplicates:
        raise ValueError("Monthly conditioning index must not contain duplicates.")
    if not values.index.is_monotonic_increasing:
        values = values.sort_index()
    available = values.index.to_period("M").to_timestamp(how="start")
    available = available + pd.offsets.MonthBegin(lag_months)
    values.index = available
    values = values[~values.index.duplicated(keep="last")]
    target = pd.DatetimeIndex(pd.to_datetime(daily_index))
    if target.has_duplicates:
        raise ValueError("Daily conditioning target index must not contain duplicates.")
    target = target.sort_values()
    aligned = values.reindex(target.union(values.index)).sort_index().ffill()
    return aligned.reindex(target)


def conditional_ff3_hac(
    dependent: pd.Series,
    ff3_factors: pd.DataFrame,
    conditioning: pd.DataFrame,
    maxlags: int = 5,
) -> dict[str, float]:
    """Estimate the paper's conditional FF3 model with strictly lagged Z.

    MAP_t = alpha + beta' FF3_t + delta' Z_(t-1)
            + gamma' (Z_(t-1) * Mkt-RF_t) + error_t.

    The caller supplies conditioning series (e.g. monthly sentiment change,
    default spread, liquidity factor, recession dummy) already mapped to the
    daily return calendar using their true availability dates. They are shifted
    one trading observation here so same-day information cannot leak into the
    regression; monthly inputs must be released/as-of aligned before forward-fill.
    """
    required_factors = ["Mkt-RF", "SMB", "HML"]
    missing = [name for name in required_factors if name not in ff3_factors]
    if missing:
        raise ValueError(f"Conditional FF3 missing factors: {missing}")
    if conditioning.empty or conditioning.columns.has_duplicates:
        raise ValueError("Conditioning data must have unique, nonempty columns.")
    z = conditioning.apply(pd.to_numeric, errors="coerce").shift(1)
    factors = ff3_factors.loc[:, required_factors].apply(
        pd.to_numeric, errors="coerce"
    )
    design = factors.copy()
    for name in z.columns:
        if name in design.columns:
            raise ValueError(f"Conditioning variable duplicates factor name: {name}")
        design[f"Z:{name}"] = z[name]
        design[f"ZxMkt:{name}"] = z[name] * factors["Mkt-RF"]
    aligned = pd.concat(
        [pd.to_numeric(dependent, errors="coerce").rename("dependent"), design],
        axis=1,
    ).dropna()
    result = hac_alpha(
        aligned["dependent"], aligned.drop(columns="dependent"), maxlags=maxlags
    )
    dependent_variance = float(aligned["dependent"].var(ddof=1))
    result["dependent_variance"] = dependent_variance
    result["adj_r2_defined"] = bool(
        np.isfinite(dependent_variance) and dependent_variance > 0.0
    )
    result["conditioning_lag_observations"] = 1.0
    result["alpha_ann_pct"] = result["alpha_ann"] * 100.0
    result["adj_r2_pct"] = result["adj_r2"] * 100.0
    # Table XI scales the conditioning-variable coefficients by 100.
    for name in conditioning.columns:
        result[f"Z:{name}_beta_x100"] = result[f"Z:{name}_beta"] * 100.0
        result[f"ZxMkt:{name}_beta_x100"] = (
            result[f"ZxMkt:{name}_beta"] * 100.0
        )
    return result


def lagged_up_market_dummy(
    market_returns: pd.Series,
    lookback: int = 252,
) -> pd.Series:
    """Paper Table X up-market state: prior-year market total return > 0."""
    if not isinstance(lookback, int) or lookback < 1:
        raise ValueError("lookback must be a positive integer.")
    market = pd.to_numeric(market_returns, errors="coerce")
    prior_window = market.shift(1).rolling(lookback, min_periods=lookback)
    prior_year_return = prior_window.apply(
        lambda values: float(np.prod(1.0 + values) - 1.0), raw=True
    )
    return prior_year_return.gt(0.0).astype(float).where(prior_year_return.notna())


def state_dependent_ff3_hac(
    dependent: pd.Series,
    ff3_factors: pd.DataFrame,
    state_dummy: pd.Series,
    maxlags: int = 5,
) -> dict[str, float]:
    """Estimate FF3 plus a supplied state dummy as in paper Table X.

    For the NBER recession regression, supply the retrospective NBER state
    series (this is an explanatory regime label, not a real-time trading
    signal). For the up-market regression, use lagged_up_market_dummy().
    """
    required = ["Mkt-RF", "SMB", "HML"]
    missing = [name for name in required if name not in ff3_factors]
    if missing:
        raise ValueError(f"State FF3 missing factors: {missing}")
    state = pd.to_numeric(state_dummy, errors="coerce").rename("StateDummy")
    design = ff3_factors.loc[:, required].copy()
    design["StateDummy"] = state
    result = hac_alpha(dependent, design, maxlags=maxlags)
    # Table X reports dummy coefficients annualized, like the intercept.
    result["StateDummy_beta_ann"] = result["StateDummy_beta"] * 252.0
    result["alpha_ann_pct"] = result["alpha_ann"] * 100.0
    result["StateDummy_beta_ann_pct"] = (
        result["StateDummy_beta_ann"] * 100.0
    )
    result["adj_r2_pct"] = result["adj_r2"] * 100.0
    return result


def run_state_factor_sensitivity(
    panel: pd.DataFrame,
    state_columns: list[str],
    asset_col: str = "DECILE_10",
    one_way_cost: float = 0.0,
    hac_maxlags: int = 5,
    price_col: str | None = None,
) -> pd.DataFrame:
    """Run FF3 plus supplied recession/up-market states for all MA horizons."""
    if not state_columns:
        raise ValueError("At least one state column is required.")
    missing = [
        name for name in ["Mkt-RF", "SMB", "HML", *state_columns]
        if name not in panel.columns
    ]
    if missing:
        raise ValueError(f"Panel missing state-regression inputs: {missing}")
    rows = []
    for lookback in PAPER_LOOKBACKS:
        frame = timing_strategy_frame(
            panel, asset_col, lookback, one_way_cost, price_col=price_col
        )
        row = {"asset": asset_col, "lookback": lookback}
        for name in state_columns:
            result = state_dependent_ff3_hac(
                frame["map_net"], panel.loc[:, ["Mkt-RF", "SMB", "HML"]],
                panel[name], maxlags=hac_maxlags
            )
            row[f"{name}_alpha_ann"] = result["alpha_ann"]
            row[f"{name}_alpha_ann_pct"] = result["alpha_ann_pct"]
            row[f"{name}_alpha_t"] = result["alpha_t"]
            row[f"{name}_state_beta"] = result["StateDummy_beta"]
            row[f"{name}_state_beta_ann"] = result["StateDummy_beta_ann"]
            row[f"{name}_state_beta_ann_pct"] = (
                result["StateDummy_beta_ann_pct"]
            )
            row[f"{name}_state_t"] = result["StateDummy_t"]
            row[f"{name}_adj_r2"] = result["adj_r2"]
            row[f"{name}_adj_r2_pct"] = result["adj_r2_pct"]
        rows.append(row)
    return pd.DataFrame(rows).set_index(["asset", "lookback"])


def run_conditional_factor_sensitivity(
    panel: pd.DataFrame,
    conditioning_columns: list[str],
    asset_col: str = "DECILE_10",
    one_way_cost: float = 0.0,
    hac_maxlags: int = 5,
    price_col: str | None = None,
    sample_start: str | None = None,
    sample_end: str | None = None,
) -> pd.DataFrame:
    """Run conditional FF3 regressions for all paper MA horizons.

    Conditioning series must be present in the panel, already transformed as
    specified by their source (e.g. daily change in sentiment). This routine
    only applies the one-observation information lag and market interaction.
    """
    if not conditioning_columns:
        raise ValueError("At least one conditioning column is required.")
    missing = [
        name for name in ["Mkt-RF", "SMB", "HML", *conditioning_columns]
        if name not in panel.columns
    ]
    if missing:
        raise ValueError(f"Panel missing conditional FF3 inputs: {missing}")
    rows = []
    for lookback in PAPER_LOOKBACKS:
        frame = timing_strategy_frame(
            panel, asset_col, lookback, one_way_cost, price_col=price_col
        )
        if sample_start is not None:
            frame = frame.loc[sample_start:]
        if sample_end is not None:
            frame = frame.loc[:sample_end]
        if frame.empty:
            raise ValueError("No observations remain in conditional FF3 sample window.")
        sample_panel = panel.reindex(frame.index)
        result = conditional_ff3_hac(
            frame["map_net"],
            sample_panel.loc[:, ["Mkt-RF", "SMB", "HML"]],
            sample_panel.loc[:, conditioning_columns],
            maxlags=hac_maxlags,
        )
        row = {
            "asset": asset_col,
            "lookback": lookback,
            "sample_start": str(frame.index[0].date()),
            "sample_end": str(frame.index[-1].date()),
            "alpha_ann": result["alpha_ann"],
            "alpha_ann_pct": result["alpha_ann_pct"],
            "alpha_t": result["alpha_t"],
            "adj_r2": result["adj_r2"],
            "adj_r2_pct": result["adj_r2_pct"],
            "adj_r2_defined": result["adj_r2_defined"],
            "dependent_variance": result["dependent_variance"],
            "nobs": result["nobs"],
        }
        for name in conditioning_columns:
            row[f"z_{name}_beta"] = result[f"Z:{name}_beta"]
            row[f"z_{name}_beta_x100"] = result[f"Z:{name}_beta_x100"]
            row[f"z_{name}_t"] = result[f"Z:{name}_t"]
            row[f"z_mkt_{name}_gamma"] = result[f"ZxMkt:{name}_beta"]
            row[f"z_mkt_{name}_gamma_x100"] = (
                result[f"ZxMkt:{name}_beta_x100"]
            )
            row[f"z_mkt_{name}_t"] = result[f"ZxMkt:{name}_t"]
        rows.append(row)
    return pd.DataFrame(rows).set_index(["asset", "lookback"])


def run_factor_sensitivity(
    panel: pd.DataFrame,
    asset_col: str = "DECILE_10",
    one_way_cost: float = 0.0,
    hac_maxlags: int = 5,
    price_col: str | None = None,
) -> pd.DataFrame:
    """Paper-style MAP, CAPM, FF3 and FF3+UMD results for all five horizons."""
    factor_sets = {
        "capm": ["Mkt-RF"],
        "ff3": ["Mkt-RF", "SMB", "HML"],
        "ff4_umd": ["Mkt-RF", "SMB", "HML", "Mom"],
    }
    missing = sorted({name for cols in factor_sets.values() for name in cols if name not in panel.columns})
    if missing:
        raise ValueError(f"Panel missing factor columns required for MAP regressions: {missing}")
    rows = []
    for lookback in PAPER_LOOKBACKS:
        frame = timing_strategy_frame(
            panel, asset_col, lookback, one_way_cost, price_col=price_col
        )
        stats = performance(
            frame["net_return"], risk_free_returns=frame["rf_return"]
        )
        # Diagnostics must use the executed prior-close position, not the close-t signal.
        # This also counts the initial cash warm-up in the holding-period denominator.
        diag = holding_diagnostics(frame["position"])
        row = {
            "asset": asset_col,
            "lookback": lookback,
            "timing_cagr": stats["cagr"],
            "timing_vol_ann": stats["vol_ann"],
            "timing_sharpe": stats["sharpe"],
            "map_mean_ann": float(frame["map_net"].mean() * 252.0),
            "map_vol_ann": float(frame["map_net"].std(ddof=1) * np.sqrt(252.0)),
            "map_skew": float(frame["map_net"].skew()),
            "success_rate": float(
                (
                    ((frame["position"] == 1.0) & (frame["asset_return"] > frame["rf_return"]))
                    | ((frame["position"] == 0.0) & (frame["asset_return"] < frame["rf_return"]))
                ).loc[frame["asset_return"].notna() & frame["rf_return"].notna()].mean()
            ),
            "average_holding_days": diag["average_holding_days"],
            "trading_frequency": diag["trading_frequency"],
            "switches": diag["switches"],
            "cost_per_switch_bps": one_way_cost * 10000.0,
            "break_even_cost_bps_simple": (
                float(frame["map_gross"].mean() / frame["switch"].mean() * 10000.0)
                if frame["switch"].mean() > 0.0 else np.nan
            ),
        }
        for label, columns in factor_sets.items():
            alpha = hac_alpha(
                frame["map_net"],
                panel.loc[:, columns],
                maxlags=hac_maxlags,
            )
            row[f"{label}_alpha_ann"] = alpha["alpha_ann"]
            row[f"{label}_alpha_t"] = alpha["alpha_t"]
            row[f"{label}_adj_r2"] = alpha["adj_r2"]
            row[f"{label}_nobs"] = alpha["nobs"]

        # Paper Section V.A, Eqs. (7)-(8): market-timing diagnostics.
        # The quadratic and option-like terms are estimated separately.
        market = pd.to_numeric(panel["Mkt-RF"], errors="coerce")
        tm_factors = pd.DataFrame(
            {"Mkt-RF": market, "Mkt-RF-Squared": market.pow(2)},
            index=panel.index,
        )
        hm_factors = pd.DataFrame(
            {
                "Mkt-RF": market,
                "Mkt-Up-Interaction": market * market.gt(0.0),
            },
            index=panel.index,
        )
        tm = hac_alpha(frame["map_net"], tm_factors, maxlags=hac_maxlags)
        hm = hac_alpha(frame["map_net"], hm_factors, maxlags=hac_maxlags)
        row["tm_alpha_ann"] = tm["alpha_ann"]
        row["tm_alpha_t"] = tm["alpha_t"]
        row["tm_beta_mkt"] = tm["Mkt-RF_beta"]
        row["tm_beta_mkt_t"] = tm["Mkt-RF_t"]
        row["tm_beta_mkt2"] = tm["Mkt-RF-Squared_beta"]
        row["tm_beta_mkt2_t"] = tm["Mkt-RF-Squared_t"]
        row["tm_adj_r2"] = tm["adj_r2"]
        row["hm_alpha_ann"] = hm["alpha_ann"]
        row["hm_alpha_t"] = hm["alpha_t"]
        row["hm_beta_mkt"] = hm["Mkt-RF_beta"]
        row["hm_beta_mkt_t"] = hm["Mkt-RF_t"]
        row["hm_gamma_mkt"] = hm["Mkt-Up-Interaction_beta"]
        row["hm_gamma_mkt_t"] = hm["Mkt-Up-Interaction_t"]
        row["hm_adj_r2"] = hm["adj_r2"]
        rows.append(row)
    return pd.DataFrame(rows).set_index(["asset", "lookback"])


def run_subperiod_sensitivity(
    panel: pd.DataFrame,
    asset_col: str = "DECILE_10",
    lookback: int = 10,
    one_way_cost: float = 0.0,
    hac_maxlags: int = 5,
    price_col: str | None = None,
) -> pd.DataFrame:
    """Run the paper's equal-length and recent-period MAP diagnostics.

    Signals are built once from the full available price history, then returns
    are restricted to each evaluation window. This preserves the MA warm-up
    and prior-close information at the 1986 and 2004 subperiod boundaries.
    """
    periods = {
        "full": ("1963-07-01", "2009-12-31"),
        "first": ("1963-07-01", "1986-09-30"),
        "second": ("1986-10-01", "2009-12-31"),
        "recent": ("2004-01-02", "2009-12-31"),
    }
    required = ["Mkt-RF", "SMB", "HML", "Mom"]
    missing = [name for name in required if name not in panel.columns]
    if missing:
        raise ValueError(f"Panel missing subperiod factor columns: {missing}")

    data = validate_price_panel(panel, asset_col, price_col)
    full_frame = timing_strategy_frame(
        data, asset_col, lookback, one_way_cost, price_col=price_col
    )
    rows = []
    for label, (start, end) in periods.items():
        sample = full_frame.loc[start:end].copy()
        sample = sample.dropna(subset=["map_net", "rf_return", "asset_return"])
        if sample.empty:
            raise ValueError(f"No observations available for subperiod {label}.")
        factors = panel.reindex(sample.index)
        row = {
            "period": label,
            "start": str(sample.index[0].date()),
            "end": str(sample.index[-1].date()),
            "nobs": float(len(sample)),
            "map_mean_ann": float(sample["map_net"].mean() * 252.0),
            "map_vol_ann": float(sample["map_net"].std(ddof=1) * np.sqrt(252.0)),
            "map_skew": float(sample["map_net"].skew()),
            "success_rate": float(
                (
                    ((sample["position"] == 1.0) & (sample["asset_return"] > sample["rf_return"]))
                    | ((sample["position"] == 0.0) & (sample["asset_return"] < sample["rf_return"]))
                ).mean()
            ),
            "switches": float(sample["switch"].sum()),
        }
        regressions = {
            "capm": ["Mkt-RF"],
            "ff3": ["Mkt-RF", "SMB", "HML"],
            "ff4_umd": ["Mkt-RF", "SMB", "HML", "Mom"],
        }
        for name, columns in regressions.items():
            result = hac_alpha(
                sample["map_net"], factors.loc[:, columns], maxlags=hac_maxlags
            )
            row[f"{name}_alpha_ann"] = result["alpha_ann"]
            row[f"{name}_alpha_t"] = result["alpha_t"]
            row[f"{name}_adj_r2"] = result["adj_r2"]

        market = pd.to_numeric(factors["Mkt-RF"], errors="coerce")
        tm = hac_alpha(
            sample["map_net"],
            pd.DataFrame(
                {"Mkt-RF": market, "Mkt-RF-Squared": market.pow(2)},
                index=sample.index,
            ),
            maxlags=hac_maxlags,
        )
        hm = hac_alpha(
            sample["map_net"],
            pd.DataFrame(
                {
                    "Mkt-RF": market,
                    "Mkt-Up-Interaction": market * market.gt(0.0),
                },
                index=sample.index,
            ),
            maxlags=hac_maxlags,
        )
        row["tm_beta_mkt2"] = tm["Mkt-RF-Squared_beta"]
        row["tm_beta_mkt2_t"] = tm["Mkt-RF-Squared_t"]
        row["hm_gamma_mkt"] = hm["Mkt-Up-Interaction_beta"]
        row["hm_gamma_mkt_t"] = hm["Mkt-Up-Interaction_t"]
        rows.append(row)
    return pd.DataFrame(rows).set_index("period")


def performance(
    returns: pd.Series,
    risk_free_returns: pd.Series | None = None,
) -> dict[str, float]:
    r = pd.to_numeric(returns, errors="coerce")
    if risk_free_returns is None:
        excess = r
    else:
        rf = pd.to_numeric(risk_free_returns, errors="coerce").reindex(r.index)
        excess = r - rf
    valid = pd.concat(
        [r.rename("return"), excess.rename("excess")], axis=1
    ).dropna()
    r = valid["return"]
    excess = valid["excess"]
    if r.empty:
        return {"cagr": np.nan, "vol_ann": np.nan, "sharpe": np.nan, "maxdd": np.nan}
    wealth = (1.0 + r).cumprod()
    years = len(r) / 252.0
    cagr = float(wealth.iloc[-1] ** (1.0 / years) - 1.0) if wealth.iloc[-1] > 0 else np.nan
    vol = float(r.std(ddof=1) * np.sqrt(252.0)) if len(r) > 1 else np.nan
    sharpe = float(excess.mean() * 252.0 / vol) if vol > 0 else np.nan
    dd = wealth / wealth.cummax().clip(lower=1.0) - 1.0
    return {"cagr": cagr, "vol_ann": vol, "sharpe": sharpe, "maxdd": float(dd.min())}

class VolatilityDecileMATiming(Algo):
    """One selected paper-style volatility decile versus the T-bill index."""

    PRICE_TYPE = "absolute"
    REPLACE_MISSING = False

    def __init__(
        self,
        asset_col: str = "DECILE_10",
        lookback: int = 10,
        price_col: str | None = None,
    ):
        super().__init__()
        if asset_col not in PAPER_DECILES:
            raise ValueError("asset_col must be a volatility decile column.")
        if lookback not in PAPER_LOOKBACKS:
            raise ValueError("lookback must be one of %s" % (PAPER_LOOKBACKS,))
        self.asset_col = asset_col
        self.lookback = lookback
        self.price_col = price_col

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        return panel

    def run_daily_direct(self, prices: pd.DataFrame) -> AlgoResult:
        data = validate_price_panel(prices, self.asset_col, self.price_col)
        weights = timing_weights(
            data, self.asset_col, self.lookback, price_col=self.price_col
        )
        result = AlgoResult(
            self._convert_prices(data[[self.asset_col, RF_COLUMN]], "ratio"),
            weights,
        )
        self._last_result = result
        return result


def run_sensitivity(
    panel: pd.DataFrame,
    asset_col: str = "DECILE_10",
    price_col: str | None = None,
) -> pd.DataFrame:
    data = validate_price_panel(panel, asset_col, price_col)
    bh = data[asset_col].pct_change()
    rows = []
    for lookback in PAPER_LOOKBACKS:
        timing = daily_strategy_returns(data, asset_col, lookback, price_col=price_col)
        idx = timing.dropna().index
        map_returns = timing.loc[idx] - bh.loc[idx]
        t = performance(timing, risk_free_returns=data[RF_COLUMN].pct_change())
        rows.append({
            "asset": asset_col, "lookback": lookback,
            "timing_cagr": t["cagr"], "timing_maxdd": t["maxdd"],
            "timing_sharpe": t["sharpe"],
            "map_mean_ann": float(map_returns.mean() * 252.0),
            "map_vol_ann": float(map_returns.std(ddof=1) * np.sqrt(252.0)),
            "map_sharpe": float(map_returns.mean() * 252.0 / (map_returns.std(ddof=1) * np.sqrt(252.0))) if map_returns.std(ddof=1) > 0 else np.nan,
        })
    return pd.DataFrame(rows).set_index(["asset", "lookback"])


def merge_conditional_predictors(
    panel: pd.DataFrame,
    predictors: pd.DataFrame,
) -> pd.DataFrame:
    """Left-join daily macro predictors without overwriting existing columns."""
    if panel.index.has_duplicates or predictors.index.has_duplicates:
        raise ValueError("Daily panels must have unique date indexes.")
    left = panel.copy()
    right = predictors.copy()
    left.index = pd.to_datetime(left.index)
    right.index = pd.to_datetime(right.index)
    overlap = sorted(set(left.columns).intersection(right.columns))
    if overlap:
        raise ValueError(
            f"Conditional predictor columns would overwrite panel columns: {overlap}"
        )
    return left.join(right, how="left").sort_index()


def main() -> None:
    crsp_candidates = [
        os.path.join(ROOT, "data", "zhou_1656460_crsp_volatility_deciles.csv"),
        os.path.join(
            ROOT, "research", "sandbox", "data",
            "zhou_1656460_crsp_volatility_deciles.csv",
        ),
    ]
    supplied_candidates = [
        os.path.join(ROOT, "research", "sandbox", "data", "ssrn_1656460_daily.csv"),
        os.path.join(ROOT, "data", "ssrn_1656460_daily.csv"),
    ]
    crsp_path = next((p for p in crsp_candidates if os.path.exists(p)), None)
    supplied_path = next(
        (p for p in supplied_candidates if os.path.exists(p)), None
    )
    proxy_path = os.path.join(
        ROOT, "research", "sandbox", "data", "ssrn_1656460_size_proxy.csv"
    )
    if crsp_path is not None:
        path = crsp_path
        source_label = (
            "CRSP equal-weighted NYSE/Amex volatility deciles; "
            "licensed user-supplied stock extract"
        )
    elif supplied_path is not None:
        path = supplied_path
        source_label = "User-supplied primary volatility-decile panel"
    else:
        if not os.path.exists(proxy_path):
            from research.sandbox.prepare_zhou_ssrn1656460_size_proxy import main as build_proxy
            build_proxy()
        path = proxy_path
        source_label = (
            "Ken French value-weighted size-decile robustness proxy "
            "(not primary volatility deciles)"
        )
    panel = pd.read_csv(path, parse_dates=["Date"]).set_index("Date")
    predictor_path = os.path.join(
        ROOT,
        "research",
        "sandbox",
        "data",
        "zhou_1656460_conditional_predictors.csv",
    )
    if os.path.exists(predictor_path):
        predictors = pd.read_csv(
            predictor_path, parse_dates=["Date"]
        ).set_index("Date")
        panel = merge_conditional_predictors(panel, predictors)
        print(
            "Loaded conditional predictors from %s; nonmissing counts:\n%s"
            % (predictor_path, predictors.notna().sum().to_string())
        )
    else:
        print(
            "Conditional predictor panel not found at %s; run "
            "prepare_zhou_ssrn1656460_conditional_factors.py to enable "
            "Tables X–XI macro regressions." % predictor_path
        )
    print("Loaded %s (%s rows)" % (path, len(panel)))
    print("SOURCE CLASSIFICATION: %s" % source_label)
    for decile in PAPER_DECILES:
        crsp_price_col = f"{decile}_PRICE"
        supplied_price_col = f"PRICE_{decile}"
        signal_price_col = (
            crsp_price_col
            if crsp_price_col in panel.columns
            else supplied_price_col
            if supplied_price_col in panel.columns
            else decile
        )
        print(
            "\n%s\n%s"
            % (
                decile,
                run_sensitivity(
                    panel, decile, price_col=signal_price_col
                ).round(4).to_string(),
            )
        )
        if all(column in panel.columns for column in ["Mkt-RF", "SMB", "HML", "Mom"]):
            print("\nFACTOR / HAC / COST DIAGNOSTICS: %s" % decile)
            print(
                run_factor_sensitivity(
                    panel, decile, price_col=signal_price_col
                ).round(4).to_string()
            )
            print("\nSUBPERIOD DIAGNOSTICS (10-day MAP): %s" % decile)
            print(
                run_subperiod_sensitivity(
                    panel, decile, price_col=signal_price_col
                ).round(4).to_string()
            )
            conditional_sets = {
                "sentiment": (
                    ["SentimentChange"], "1965-07-01", "2007-12-31"
                ),
                "sentiment_orthogonalized": (
                    ["SentimentChangeOrthogonalized"],
                    "1965-07-01",
                    "2007-12-31",
                ),
                "default": (
                    ["DefaultSpread"], "1963-07-01", "2009-12-31"
                ),
                "liquidity_traded_proxy": (
                    ["Liquidity"], "1968-07-01", "2009-12-31"
                ),
                "liquidity_aggregate": (
                    ["LiquidityAggregate"], "1968-07-01", "2009-12-31"
                ),
                "combined_traded_proxy": (
                    [
                        "SentimentChange",
                        "DefaultSpread",
                        "Liquidity",
                        "NBER_Recession",
                    ],
                    "1968-07-01",
                    "2007-12-31",
                ),
                "combined_aggregate": (
                    [
                        "SentimentChange",
                        "DefaultSpread",
                        "LiquidityAggregate",
                        "NBER_Recession",
                    ],
                    "1968-07-01",
                    "2007-12-31",
                ),
            }
            for label, (columns, sample_start, sample_end) in conditional_sets.items():
                if all(column in panel.columns for column in columns):
                    print("\nCONDITIONAL FF3 %s: %s" % (label, decile))
                    print(
                        run_conditional_factor_sensitivity(
                            panel,
                            columns,
                            decile,
                            price_col=signal_price_col,
                            sample_start=sample_start,
                            sample_end=sample_end,
                        ).round(4).to_string()
                    )
            state_columns = [
                column for column in ["NBER_Recession", "UpMarket"]
                if column in panel.columns
            ]
            if "UpMarket" not in state_columns:
                panel["UpMarket"] = lagged_up_market_dummy(panel["Mkt-RF"])
                state_columns.append("UpMarket")
            print("\nSTATE-DEPENDENT FF3 (TABLE X): %s" % decile)
            print(
                run_state_factor_sensitivity(
                    panel,
                    state_columns,
                    decile,
                    price_col=signal_price_col,
                ).round(4).to_string()
            )
            for state_name in state_columns:
                umd_result = state_dependent_ff3_hac(
                    panel["Mom"],
                    panel.loc[:, ["Mkt-RF", "SMB", "HML"]],
                    panel[state_name],
                )
                print(
                    "UMD dependent on FF3 + %s: %s"
                    % (state_name, umd_result)
                )


if __name__ == "__main__":
    main()
