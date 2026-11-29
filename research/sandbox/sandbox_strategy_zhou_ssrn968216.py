#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zhu & Zhou (2009), SSRN 968216: estimated generalized-MA allocation.

Rule reconstruction of Section 6, equations (55)-(59), not a numerical
replication of the paper's continuous-time calibrated-model utility tables.
The GMA combines a fixed risky-asset allocation and an incremental allocation
when the close is above its geometric moving average. Coefficients are
estimated from expanding sample moments without specifying the true return
predictability model.

The close-t signal is applied to the next return. Moment estimates through t
use the lagged signal paired with return t, so every signal/return pair is
observable at close t. The base AlgoResult convention applies B[t-1] over
return t; this module returns unshifted close-t weights.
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


def validate_panel(
    panel: pd.DataFrame, asset_col: str, price_col: str | None = None
) -> pd.DataFrame:
    required = [asset_col, "RF"]
    if price_col is not None and price_col not in required:
        required.append(price_col)
    missing = [column for column in required if column not in panel.columns]
    if missing:
        raise ValueError("Panel missing columns: %s" % missing)
    out = panel.loc[:, required].copy()
    out.index = pd.to_datetime(out.index)
    if out.index.has_duplicates:
        raise ValueError("Panel dates must be unique.")
    out = out.sort_index()
    for column in required:
        out[column] = pd.to_numeric(out[column], errors="coerce")
    out = out.dropna(subset=[asset_col, "RF"])
    if (out[[asset_col, "RF"]] <= 0.0).any().any():
        raise ValueError("Asset and RF total-return indices must be positive.")
    if price_col is not None and (out[price_col].dropna() <= 0.0).any():
        raise ValueError("Signal-price index must be positive where observed.")
    return out


def geometric_ma_signal(prices: pd.Series, lookback: int = 200) -> pd.Series:
    """Binary close-t signal using geometric mean of the latest L closes."""
    if not isinstance(lookback, int) or lookback < 2:
        raise ValueError("lookback must be an integer >= 2.")
    p = pd.to_numeric(prices, errors="coerce")
    gma = np.exp(np.log(p).rolling(lookback, min_periods=lookback).mean())
    return (p > gma).astype(float).where(gma.notna()).rename("ma_signal")


def estimate_gma_coefficients(
    excess_returns: pd.Series,
    signal: pd.Series,
    min_observations: int = 252,
    degeneracy_tolerance: float = 1e-6,
) -> pd.DataFrame:
    """Expanding, causal sample-moment estimates of xi_fix and xi_mv.

    b0 = E[excess return]
    b1 = E[lagged MA signal * excess return]
    b2 = E[lagged MA signal]
    xi_mv = (b1 / b2 - b0) / (variance * (1 - b2))
    xi_fix = b0 / variance - b2 * xi_mv

    Signal is lagged for the return pairing: the signal known at the prior
    close is paired with the current completed return.
    """
    if min_observations < 2:
        raise ValueError("min_observations must be >= 2.")
    r = pd.to_numeric(excess_returns, errors="coerce")
    eta = pd.to_numeric(signal, errors="coerce").shift(1)
    pair = pd.concat({"excess": r, "lagged_signal": eta}, axis=1).dropna()
    b0 = pair["excess"].expanding(min_periods=min_observations).mean()
    b1 = (pair["excess"] * pair["lagged_signal"]).expanding(min_periods=min_observations).mean()
    b2 = pair["lagged_signal"].expanding(min_periods=min_observations).mean()
    variance = pair["excess"].expanding(min_periods=min_observations).var(ddof=1)

    valid = (
        b0.notna() & b1.notna() & b2.notna() & variance.notna()
        & (variance > 0.0)
        & (b2 > degeneracy_tolerance)
        & (b2 < 1.0 - degeneracy_tolerance)
    )
    xi_mv = pd.Series(np.nan, index=pair.index, dtype=float)
    xi_fix = pd.Series(np.nan, index=pair.index, dtype=float)
    xi_mv.loc[valid] = (
        (b1.loc[valid] / b2.loc[valid] - b0.loc[valid])
        / (variance.loc[valid] * (1.0 - b2.loc[valid]))
    )
    xi_fix.loc[valid] = b0.loc[valid] / variance.loc[valid] - b2.loc[valid] * xi_mv.loc[valid]

    # Degenerate MA state: fall back to the estimated fixed mean/variance rule.
    fixed_only = (
        b0.notna() & variance.notna() & (variance > 0.0) & ~valid
    )
    xi_fix.loc[fixed_only] = b0.loc[fixed_only] / variance.loc[fixed_only]
    xi_mv.loc[fixed_only] = 0.0
    return pd.DataFrame({"xi_fix": xi_fix, "xi_mv": xi_mv, "b0": b0, "b1": b1, "b2": b2, "variance": variance})


def _validate_weight_bounds(
    weight_bounds: tuple[float, float] | None,
) -> tuple[float, float] | None:
    if weight_bounds is None:
        return None
    if len(weight_bounds) != 2:
        raise ValueError("weight_bounds must be a (lower, upper) pair.")
    lower, upper = map(float, weight_bounds)
    if not np.isfinite(lower) or not np.isfinite(upper) or lower > upper:
        raise ValueError("weight_bounds must be finite and ordered.")
    return lower, upper


def gma_weights(
    panel: pd.DataFrame,
    asset_col: str = "SPY",
    lookback: int = 200,
    min_observations: int = 252,
    price_col: str | None = None,
    weight_bounds: tuple[float, float] | None = None,
) -> pd.DataFrame:
    """Return close-date GMA weights; optional bounds are a trading overlay."""
    data = validate_panel(panel, asset_col, price_col)
    signal_prices = data[price_col] if price_col is not None else data[asset_col]
    signal = geometric_ma_signal(signal_prices, lookback)
    asset_returns = data[asset_col].pct_change(fill_method=None)
    rf_returns = data["RF"].pct_change(fill_method=None)
    excess = (asset_returns - rf_returns).rename("excess")
    coeff = estimate_gma_coefficients(excess, signal, min_observations=min_observations)
    coeff = coeff.reindex(data.index)
    risky = coeff["xi_fix"] + coeff["xi_mv"] * signal
    risky = risky.where(signal.notna() & coeff["xi_fix"].notna(), 0.0)
    bounds = _validate_weight_bounds(weight_bounds)
    if bounds is not None:
        risky = risky.clip(lower=bounds[0], upper=bounds[1])
    return pd.DataFrame({asset_col: risky, "RF": 1.0 - risky}, index=data.index)


def apply_limited_liability(returns: pd.Series) -> pd.Series:
    """Stop a leveraged backtest at -100% equity; no post-ruin recovery."""
    result = pd.to_numeric(returns, errors="coerce").copy()
    values = result.to_numpy(dtype=float)
    ruin = np.flatnonzero(np.isfinite(values) & (values <= -1.0))
    if len(ruin):
        first = int(ruin[0])
        result.iloc[first] = -1.0
        result.iloc[first + 1 :] = 0.0
    return result


def daily_strategy_returns(
    panel: pd.DataFrame,
    asset_col: str = "SPY",
    lookback: int = 200,
    min_observations: int = 252,
    price_col: str | None = None,
    weight_bounds: tuple[float, float] | None = None,
    transaction_cost_bps: float = 0.0,
) -> pd.Series:
    """Daily portfolio returns using prior-close weights and drift-aware costs."""
    if not np.isfinite(transaction_cost_bps) or transaction_cost_bps < 0.0:
        raise ValueError("transaction_cost_bps must be non-negative and finite.")
    data = validate_panel(panel, asset_col, price_col)
    targets = gma_weights(
        data,
        asset_col,
        lookback,
        min_observations,
        price_col,
        weight_bounds,
    )
    held = targets.shift(1)
    relatives = data[[asset_col, "RF"]].pct_change(fill_method=None) + 1.0
    gross_relative = relatives.mul(held).sum(axis=1, min_count=2)
    gross = gross_relative - 1.0
    if transaction_cost_bps:
        positive_wealth = gross_relative.gt(0.0)
        drifted = held.mul(relatives).div(
            gross_relative.where(positive_wealth), axis=0
        )
        turnover = (targets - drifted).abs().sum(axis=1) / 2.0
        turnover = turnover.where(positive_wealth, 0.0)
        gross = gross - turnover * (transaction_cost_bps / 10000.0)
    return apply_limited_liability(gross).rename("gma_return")


def performance(
    returns: pd.Series, risk_free_returns: pd.Series | None = None
) -> dict[str, float]:
    """CAGR, volatility, excess-return Sharpe, and initial-wealth drawdown."""
    r = apply_limited_liability(
        pd.to_numeric(returns, errors="coerce").dropna()
    )
    if r.empty:
        return {"cagr": np.nan, "vol_ann": np.nan, "sharpe": np.nan, "maxdd": np.nan}
    wealth = (1.0 + r).cumprod()
    years = len(r) / 252.0
    cagr = float(wealth.iloc[-1] ** (1.0 / years) - 1.0) if years > 0 and wealth.iloc[-1] > 0 else np.nan
    vol = float(r.std(ddof=1) * np.sqrt(252.0)) if len(r) > 1 else np.nan
    if risk_free_returns is None:
        excess = r
    else:
        excess = r - pd.to_numeric(risk_free_returns, errors="coerce").reindex(r.index)
        excess = excess.dropna()
    excess_vol = float(excess.std(ddof=1) * np.sqrt(252.0)) if len(excess) > 1 else np.nan
    sharpe = (
        float(excess.mean() * 252.0 / excess_vol)
        if excess_vol and np.isfinite(excess_vol) and excess_vol > 0
        else np.nan
    )
    drawdown = wealth / wealth.cummax().clip(lower=1.0) - 1.0
    return {"cagr": cagr, "vol_ann": vol, "sharpe": sharpe, "maxdd": float(drawdown.min())}


class EstimatedGeneralizedMATiming(Algo):
    """Rolling estimated GMA; optional bounds are a separate trading overlay."""

    PRICE_TYPE = "absolute"
    REPLACE_MISSING = False

    def __init__(
        self,
        asset_col: str = "SPY",
        lookback: int = 200,
        min_observations: int = 252,
        price_col: str | None = None,
        weight_bounds: tuple[float, float] | None = None,
    ):
        super().__init__()
        self.asset_col = asset_col
        self.lookback = lookback
        self.min_observations = min_observations
        self.price_col = price_col
        self.weight_bounds = _validate_weight_bounds(weight_bounds)
        if lookback < 2 or min_observations < 2:
            raise ValueError("lookback and min_observations must be >= 2.")

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        return panel

    def run_daily_direct(self, prices: pd.DataFrame) -> AlgoResult:
        data = validate_panel(prices, self.asset_col, self.price_col)
        weights = gma_weights(
            data,
            self.asset_col,
            self.lookback,
            self.min_observations,
            self.price_col,
            self.weight_bounds,
        )
        result = AlgoResult(
            self._convert_prices(data[[self.asset_col, "RF"]], "ratio"),
            weights,
        )
        self._last_result = result
        return result


def main() -> None:
    live_candidates = [
        os.path.join(ROOT, "research", "sandbox", "data", "zhou_zhu_qiang_2012_spy_live.csv"),
        os.path.join(ROOT, "data", "zhou_zhu_qiang_2012_spy_live.csv"),
    ]
    historical_candidates = [
        os.path.join(ROOT, "research", "sandbox", "data", "ssrn_968216_daily.csv"),
        os.path.join(ROOT, "data", "ssrn_968216_daily.csv"),
    ]
    path = next((p for p in live_candidates if os.path.exists(p)), None)
    if path is None:
        path = next((p for p in historical_candidates if os.path.exists(p)), None)
    if path is None:
        print("Missing input: live SPY panel or CSV with Date, SPY and RF total-return indices.")
        print("See docs/research/ssrn_968216_rule_sheet.md.")
        return

    panel = pd.read_csv(path, parse_dates=["Date"]).set_index("Date")
    asset_col = "ASSET_TR" if "ASSET_TR" in panel.columns else "SPY"
    price_col = "PRICE" if "PRICE" in panel.columns else None
    rf_returns = panel["RF"].pct_change(fill_method=None)
    start_date, end_date = panel.index.min().date(), panel.index.max().date()
    print("Loaded %s (%s rows; %s -> %s)" % (path, len(panel), start_date, end_date))

    print("strategy,bounds,cost_bps,CAGR,Sharpe,MaxDD,Volatility")
    for label, bounds in (
        ("paper-unconstrained", None),
        ("long-only-overlay", (0.0, 1.0)),
    ):
        EstimatedGeneralizedMATiming(
            asset_col=asset_col,
            lookback=200,
            min_observations=252,
            price_col=price_col,
            weight_bounds=bounds,
        ).run(panel, log_progress=False)
        for cost_bps in (0.0, 10.0, 25.0, 50.0):
            returns = daily_strategy_returns(
                panel,
                asset_col=asset_col,
                lookback=200,
                min_observations=252,
                price_col=price_col,
                weight_bounds=bounds,
                transaction_cost_bps=cost_bps,
            )
            stats = performance(returns, risk_free_returns=rf_returns)
            print(
                "{},{},{:.0f},{:.2%},{:.3f},{:.2%},{:.2%}".format(
                    label,
                    "unbounded" if bounds is None else "0..1",
                    cost_bps,
                    stats["cagr"],
                    stats["sharpe"],
                    stats["maxdd"],
                    stats["vol_ann"],
                )
            )

    signal_prices = panel[price_col] if price_col is not None else panel[asset_col]
    asset_returns = panel[asset_col].pct_change(fill_method=None)
    ma_signal = geometric_ma_signal(signal_prices, 200).shift(1).fillna(0.0)
    ma_returns = ma_signal * asset_returns + (1.0 - ma_signal) * rf_returns
    for label, returns in (
        ("200-day geometric MA", ma_returns),
        ("Buy and hold", asset_returns),
        ("Risk-free", rf_returns),
    ):
        stats = performance(returns, risk_free_returns=rf_returns)
        print(
            "{},baseline,0,{:.2%},{:.3f},{:.2%},{:.2%}".format(
                label,
                stats["cagr"],
                stats["sharpe"],
                stats["maxdd"],
                stats["vol_ann"],
            )
        )


if __name__ == "__main__":
    main()
