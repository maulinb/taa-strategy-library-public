"""Sandbox replication of Liu, Tang & Zhou (2019), JPM 46(1), 38-51.

This module deliberately exposes pure monthly functions. It does not register
a production Algo and does not silently substitute ETF returns for CRSP data.
All inputs are monthly decimal market excess returns and annualized realized
variance computed from daily excess returns in the *preceding* month.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

TRADING_DAYS = 252
MONTHS_PER_YEAR = 12


def _validate_inputs(excess: pd.Series, annualized_rv: pd.Series) -> tuple[pd.Series, pd.Series]:
    if not isinstance(excess, pd.Series) or not isinstance(annualized_rv, pd.Series):
        raise TypeError("excess and annualized_rv must be pandas Series")
    x = excess.astype(float).sort_index()
    rv = annualized_rv.astype(float).sort_index()
    if not x.index.equals(rv.index):
        raise ValueError("excess and annualized_rv must have identical monthly indexes")
    if x.index.has_duplicates:
        raise ValueError("monthly index must be unique")
    if not np.isfinite(x.dropna()).all():
        raise ValueError("excess returns must be finite where observed")
    if (rv.dropna() <= 0).any() or not np.isfinite(rv.dropna()).all():
        raise ValueError("annualized realized variance must be finite and positive")
    return x, rv


def monthly_realized_variance(daily_excess: pd.Series) -> pd.Series:
    """Annualized within-month realized variance from daily excess returns.

    Uses the sample variance of daily excess returns times 252, grouped by
    calendar month. A month's estimate is only usable for the next month.
    """
    if not isinstance(daily_excess.index, pd.DatetimeIndex):
        raise TypeError("daily_excess must have a DatetimeIndex")
    return daily_excess.astype(float).groupby(daily_excess.index.to_period("M")).var(ddof=1).mul(TRADING_DAYS)


def _lagged_rv(rv: pd.Series) -> pd.Series:
    return rv.shift(1)


def estimate_l(excess_train: pd.Series, rv_train: pd.Series) -> float:
    """Choose L so the scaled training return f/(RV lag) matches market vol.

    L = sd(f) / sd(f / RV_{t-1}); sample standard deviations (ddof=1).
    """
    x, rv = _validate_inputs(excess_train, rv_train)
    g = x.div(_lagged_rv(rv))
    valid = x.notna() & g.notna() & np.isfinite(g)
    if valid.sum() < 2:
        raise ValueError("at least two aligned observations are required to estimate L")
    denom = float(g.loc[valid].std(ddof=1))
    if not np.isfinite(denom) or denom <= 0:
        raise ValueError("scaled training returns have zero or invalid volatility")
    return float(x.loc[valid].std(ddof=1) / denom)


def rolling_l_weights(
    excess: pd.Series,
    annualized_rv: pd.Series,
    window_months: int = 120,
    leverage_cap: float | None = 2.0,
) -> pd.DataFrame:
    """Strict OOS M&M weight path using fixed or rolling training window.

    For holding month t, both L_t and RV_{t-1} are known before month t.
    The first live weight follows a complete window_months training sample.
    """
    x, rv = _validate_inputs(excess, annualized_rv)
    if window_months < 2:
        raise ValueError("window_months must be >= 2")
    if leverage_cap is not None and leverage_cap <= 0:
        raise ValueError("leverage_cap must be positive or None")
    lag_rv = _lagged_rv(rv)
    rows = []
    for i in range(len(x)):
        start = max(0, i - window_months)
        train_x = x.iloc[start:i]
        train_rv = rv.iloc[start:i]
        if len(train_x.dropna()) < window_months:
            rows.append((np.nan, np.nan))
            continue
        # Compute the training scaled returns against the globally lagged
        # RV series so the first return in a rolling window can use the
        # realized variance from the month immediately before that window.
        train_g = train_x.div(lag_rv.iloc[start:i])
        valid = train_x.notna() & train_g.notna() & np.isfinite(train_g)
        if valid.sum() < window_months:
            rows.append((np.nan, np.nan))
            continue
        denom = float(train_g.loc[valid].std(ddof=1))
        if not np.isfinite(denom) or denom <= 0:
            rows.append((np.nan, np.nan))
            continue
        L = float(train_x.loc[valid].std(ddof=1) / denom)
        sigma2 = float(lag_rv.iloc[i]) if pd.notna(lag_rv.iloc[i]) else np.nan
        w = L / sigma2 if np.isfinite(sigma2) and sigma2 > 0 else np.nan
        if leverage_cap is not None and np.isfinite(w):
            w = min(w, leverage_cap)
        rows.append((L, w))
    return pd.DataFrame(rows, index=x.index, columns=["L", "risky_weight"])


def volatility_target_weights(
    annualized_rv: pd.Series,
    target_vol: float = 0.12,
    leverage_cap: float | None = 2.0,
) -> pd.Series:
    """Barroso-Santa-Clara volatility target, using prior-month realized vol."""
    if target_vol <= 0:
        raise ValueError("target_vol must be positive")
    rv = annualized_rv.astype(float).sort_index()
    w = target_vol / np.sqrt(rv.shift(1))
    if leverage_cap is not None:
        if leverage_cap <= 0:
            raise ValueError("leverage_cap must be positive or None")
        w = w.clip(upper=leverage_cap)
    return w.rename("risky_weight")


def kan_zhou_estimation_risk_weights(
    excess: pd.Series,
    annualized_rv: pd.Series,
    window_months: int = 120,
    risk_aversion: float = 3.0,
    leverage_cap: float | None = 2.0,
) -> pd.Series:
    """Kan-Zhou (2007) estimation-risk allocation as reviewed by Liu et al.

    Uses rolling historical mean and variance, with c = theta^2 /
    (theta^2 + 1/T), theta^2 = mu_hat^2 / sigma_hat^2, and weight
    c * mu_hat / (A * sigma_hat^2). The variance and mean are monthly units.
    """
    x, rv = _validate_inputs(excess, annualized_rv)
    if window_months < 2 or risk_aversion <= 0:
        raise ValueError("window_months must be >=2 and risk_aversion positive")
    # Convert annualized variance estimate to monthly variance units.
    monthly_var = rv / MONTHS_PER_YEAR
    weights = []
    for i in range(len(x)):
        hist = x.iloc[max(0, i - window_months):i].dropna()
        if len(hist) < window_months or i == 0:
            weights.append(np.nan)
            continue
        mu = float(hist.mean())
        # Liu et al. assume volatility is known and equal to the most
        # recently observed realized variance, rather than estimating it
        # from the same 120-month mean-return window.
        sigma2 = float(monthly_var.iloc[i - 1])
        if sigma2 <= 0 or not np.isfinite(sigma2):
            weights.append(np.nan)
            continue
        theta2 = mu * mu / sigma2
        c = theta2 / (theta2 + 1.0 / window_months)
        w = c * mu / (risk_aversion * sigma2)
        if leverage_cap is not None:
            w = min(w, leverage_cap)
        weights.append(w)
    return pd.Series(weights, index=x.index, name="risky_weight")


def portfolio_excess_returns(excess: pd.Series, risky_weight: pd.Series) -> pd.Series:
    """Apply decision weights to the following holding-month excess return."""
    if not excess.index.equals(risky_weight.index):
        raise ValueError("excess and weights must share the same index")
    return (excess.astype(float) * risky_weight.astype(float)).rename("managed_excess")
