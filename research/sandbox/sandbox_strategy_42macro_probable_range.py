#!/usr/bin/env python3
"""Independent empirical Probable Range proxy and five-session event study.

Public 42 Macro sample reports show lower/upper probable-range boundaries and
mean five-day forward returns after price breaches either boundary. The
vendor's range formula and calibration parameters are not public. This module
uses a transparent, prior-only rolling empirical distribution of trailing five-session
returns; it is a diagnostic/event-study proxy, not a vendor replication.

At close t, boundaries use only historical five-session returns ending before
t. A breach is detected at t+1 against the boundaries published at t, and the
forward return is measured from the breach close over the next five sessions.
"""
import numpy as np
import pandas as pd


def build_probable_range(
    prices,
    lookback=252,
    horizon=5,
    lower_quantile=0.05,
    upper_quantile=0.95,
    min_periods=None,
):
    """Build prior-only price boundaries and next-session breach signals.

    Boundaries at t are price[t] multiplied by the lower/upper empirical
    quantiles of trailing horizon-day returns. The calibration window excludes
    the current horizon return. Signals at t compare price[t] with the
    boundaries available at t-1, avoiding same-close execution.
    """
    if int(lookback) < 20 or int(horizon) < 1:
        raise ValueError("lookback must be >= 20 and horizon must be positive")
    if not 0.0 < float(lower_quantile) < float(upper_quantile) < 1.0:
        raise ValueError("quantiles must satisfy 0 < lower < upper < 1")
    if min_periods is None:
        min_periods = max(20, int(lookback) // 2)
    if int(min_periods) < 2 or int(min_periods) > int(lookback):
        raise ValueError("min_periods must be between 2 and lookback")

    price_frame = pd.DataFrame(prices, dtype=float).sort_index().ffill()
    if price_frame.empty or (price_frame <= 0).any().any():
        raise ValueError("prices must be non-empty and strictly positive")
    daily_returns = price_frame.pct_change(fill_method=None)
    horizon_returns = (
        (1.0 + daily_returns)
        .rolling(int(horizon), min_periods=int(horizon))
        .apply(np.prod, raw=True)
        - 1.0
    )
    prior_horizon_returns = horizon_returns.shift(1)
    lower_returns = prior_horizon_returns.rolling(
        int(lookback), min_periods=int(min_periods)
    ).quantile(float(lower_quantile))
    upper_returns = prior_horizon_returns.rolling(
        int(lookback), min_periods=int(min_periods)
    ).quantile(float(upper_quantile))
    lower_boundary = price_frame * (1.0 + lower_returns)
    upper_boundary = price_frame * (1.0 + upper_returns)

    lower_breach = price_frame.lt(lower_boundary.shift(1)).fillna(False)
    upper_breach = price_frame.gt(upper_boundary.shift(1)).fillna(False)
    forward_returns = price_frame.shift(-int(horizon)).div(price_frame).sub(1.0)
    return {
        "lower_boundary": lower_boundary,
        "upper_boundary": upper_boundary,
        "lower_breach": lower_breach.astype(bool),
        "upper_breach": upper_breach.astype(bool),
        "forward_returns": forward_returns,
        "horizon_returns": horizon_returns,
    }


def _select_events(lower, upper, forward, horizon, nonoverlap):
    events = []
    next_allowed = 0
    for i, dt in enumerate(forward.index):
        if i < next_allowed:
            continue
        value = forward.iloc[i]
        if not np.isfinite(value):
            continue
        side = None
        if bool(lower.iloc[i]):
            side = "LOWER"
        elif bool(upper.iloc[i]):
            side = "UPPER"
        if side is None:
            continue
        events.append((dt, side, float(value)))
        if nonoverlap:
            next_allowed = i + int(horizon)
    return events


def summarize_probable_range_events(
    probable_range,
    horizon=5,
    nonoverlap=True,
):
    """Summarize breach-conditioned forward returns by asset and direction.

    LOWER breaches are counted as contrarian wins when the forward return is
    positive; UPPER breaches are wins when the forward return is negative.
    Non-overlap mode applies one shared cooldown across both breach directions
    for each asset, preventing overlapping forward-return windows.
    """
    lower = probable_range["lower_breach"]
    upper = probable_range["upper_breach"]
    forward = probable_range["forward_returns"]
    rows = []
    for ticker in forward.columns:
        events = _select_events(
            lower[ticker], upper[ticker], forward[ticker], horizon, nonoverlap
        )
        baseline = forward[ticker].dropna()
        baseline_mean = float(baseline.mean()) if len(baseline) else np.nan
        for side in ("LOWER", "UPPER"):
            selected = [event for event in events if event[1] == side]
            values = np.asarray([event[2] for event in selected], dtype=float)
            count = len(values)
            mean = float(values.mean()) if count else np.nan
            median = float(np.median(values)) if count else np.nan
            std = float(values.std(ddof=1)) if count > 1 else np.nan
            standard_error = std / np.sqrt(count) if count > 1 else np.nan
            t_stat = mean / standard_error if count > 1 and standard_error > 0 else np.nan
            hit_rate = (
                float(np.mean(values > 0.0))
                if side == "LOWER" and count
                else float(np.mean(values < 0.0))
                if side == "UPPER" and count
                else np.nan
            )
            rows.append(
                {
                    "ticker": ticker,
                    "side": side,
                    "n_events": count,
                    "mean_forward_return": mean,
                    "median_forward_return": median,
                    "contrarian_hit_rate": hit_rate,
                    "t_stat": t_stat,
                    "ci95_low": mean - 1.96 * standard_error if count > 1 else np.nan,
                    "ci95_high": mean + 1.96 * standard_error if count > 1 else np.nan,
                    "unconditional_mean_forward_return": baseline_mean,
                    "mean_excess_vs_unconditional": mean - baseline_mean
                    if count and np.isfinite(baseline_mean)
                    else np.nan,
                }
            )
    return pd.DataFrame(rows)


def run_probable_range_event_study(
    prices,
    tickers=None,
    lookback=252,
    horizon=5,
    lower_quantile=0.05,
    upper_quantile=0.95,
    min_periods=None,
    nonoverlap=True,
):
    """Convenience wrapper returning both the range panels and event summary."""
    selected_prices = pd.DataFrame(prices, dtype=float)
    if tickers is not None:
        missing = sorted(set(tickers) - set(selected_prices.columns))
        if missing:
            raise ValueError(f"Probable Range prices missing tickers: {missing}")
        selected_prices = selected_prices[list(tickers)]
    result = build_probable_range(
        selected_prices,
        lookback=lookback,
        horizon=horizon,
        lower_quantile=lower_quantile,
        upper_quantile=upper_quantile,
        min_periods=min_periods,
    )
    summary = summarize_probable_range_events(
        result, horizon=horizon, nonoverlap=nonoverlap
    )
    return result, summary
