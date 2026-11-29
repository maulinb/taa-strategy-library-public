#!/usr/bin/env python3
"""Zakamulin (2025), SSRN 5539560: entropy-regularized softmax Sharpe allocation.

The paper uses trailing 120-month annualized individual Sharpe ratios, an
equal-weight prior, monthly rebalancing, and theta=25. Decision-date weights
at t are applied to t+1. Inputs are monthly asset excess returns in decimals.
"""
from __future__ import annotations
import numpy as np
import pandas as pd

ROLLING_WINDOW_MONTHS = 120
ANNUALIZATION = 12.0
PAPER_THETA = 25.0
OOS_START = "1973-07-01"
OOS_END = "2024-12-31"
CALIBRATION_END = "1963-06-30"


def _validated_monthly_panel(excess_returns: pd.DataFrame) -> pd.DataFrame:
    """Validate one observation per asset and calendar month; return date-sorted data."""
    if not isinstance(excess_returns.index, pd.DatetimeIndex):
        raise ValueError("monthly returns must use a DatetimeIndex")
    if excess_returns.empty or len(excess_returns.columns) == 0:
        raise ValueError("monthly return panel must be non-empty")
    if excess_returns.index.has_duplicates or excess_returns.index.to_period("M").has_duplicates:
        raise ValueError("monthly return panel must contain exactly one row per calendar month")
    if excess_returns.columns.has_duplicates:
        raise ValueError("monthly return panel must have unique asset columns")
    return excess_returns.astype(float).sort_index()


def annualized_rolling_sharpe(excess_returns: pd.DataFrame, window: int = ROLLING_WINDOW_MONTHS) -> pd.DataFrame:
    """Annualized Sharpe estimates from a complete trailing window."""
    if window < 2:
        raise ValueError("window must be at least 2 months")
    r = _validated_monthly_panel(excess_returns)
    mean = r.rolling(window=window, min_periods=window).mean()
    std = r.rolling(window=window, min_periods=window).std(ddof=1)
    return mean.div(std.replace(0.0, np.nan)) * np.sqrt(ANNUALIZATION)


def softmax_sharpe_weights(sharpe_ratios: pd.Series, theta: float = PAPER_THETA,
                           prior_weights: pd.Series | None = None) -> pd.Series:
    """Closed-form KL-regularized weights: prior_i*exp(theta*SR_i), normalized."""
    if not np.isfinite(theta) or theta <= 0.0:
        raise ValueError("theta must be finite and strictly positive")
    sr = sharpe_ratios.astype(float)
    if sr.empty or not np.isfinite(sr.to_numpy()).all():
        raise ValueError("Sharpe ratios must be non-empty and finite")
    if prior_weights is None:
        prior = pd.Series(1.0 / len(sr), index=sr.index, dtype=float)
    else:
        prior = prior_weights.reindex(sr.index).astype(float)
        if prior.isna().any() or (prior <= 0.0).any() or not np.isfinite(prior).all():
            raise ValueError("prior weights must be finite and strictly positive")
        prior = prior / float(prior.sum())
    logw = np.log(prior) + float(theta) * sr
    logw -= float(logw.max())
    raw = np.exp(logw)
    return pd.Series(raw / raw.sum(), index=sr.index, name="weight")


def build_decision_weights(excess_returns: pd.DataFrame, window: int = ROLLING_WINDOW_MONTHS,
                           theta: float = PAPER_THETA,
                           prior_weights: pd.Series | None = None) -> pd.DataFrame:
    """Build t-dated weights using returns through t; execute on t+1."""
    r = _validated_monthly_panel(excess_returns)
    sharpe = annualized_rolling_sharpe(r, window=window)
    weights = pd.DataFrame(np.nan, index=r.index, columns=r.columns, dtype=float)
    for date, row in sharpe.iterrows():
        if row.notna().all():
            weights.loc[date] = softmax_sharpe_weights(row, theta, prior_weights)
    weights.index.name = r.index.name
    return weights


def apply_decision_weights_next_month(decision_weights: pd.DataFrame,
                                      next_month_excess_returns: pd.DataFrame) -> pd.Series:
    """Apply each t decision to t+1 return; useful for standalone parity tests."""
    w = _validated_monthly_panel(decision_weights)
    r = _validated_monthly_panel(next_month_excess_returns)
    if list(w.columns) != list(r.columns):
        raise ValueError("weight and return columns must match in the same order")
    if not w.index.equals(r.index):
        raise ValueError("weight and return indexes must match")
    return (w.shift(1) * r).sum(axis=1, min_count=len(r.columns)).rename("portfolio_excess")


if __name__ == "__main__":
    raise SystemExit("Pure allocator: provide one monthly excess-return dataset to build_decision_weights().")
