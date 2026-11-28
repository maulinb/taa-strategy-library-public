#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zhou, Zhu & Qiang (2012): causal constant-volatility GMA allocation.

Source: "Asset allocation: can technical analysis add value?",
International Journal of Portfolio Analysis and Management 1(1), 43-58.
DOI: 10.1504/IJPAM.2012.046908.

This is a point-in-time adaptation of the paper's constant-conditional-
variance closed form, not a replication of its GARCH(1,1) empirical tables.
At close t, expanding estimates use completed returns through t paired with
the MA signal known at t-1. The current close-t arithmetic-MA signal then
sets the unshifted decision weight for the next session. Algo.run applies
the library's single execution lag.

The paper's empirical equity constraint [0,1] is applied by default.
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
    panel: pd.DataFrame, asset_col: str = "SPY", price_col: str | None = None
) -> pd.DataFrame:
    """Validate return indices while allowing gaps in the separate price signal."""
    required = [asset_col, "RF"]
    if price_col and price_col not in required:
        required.append(price_col)
    missing = [c for c in required if c not in panel.columns]
    if missing:
        raise ValueError("Panel missing columns: %s" % missing)
    out = panel.loc[:, required].copy().sort_index()
    out.index = pd.to_datetime(out.index)
    if out.index.has_duplicates:
        raise ValueError("Panel dates must be unique.")
    for col in [asset_col, "RF"]:
        out[col] = pd.to_numeric(out[col], errors="coerce")
    out = out.dropna(subset=[asset_col, "RF"])
    if (out[[asset_col, "RF"]] <= 0).any().any():
        raise ValueError("Asset and RF total-return indices must be positive.")
    if price_col:
        out[price_col] = pd.to_numeric(out[price_col], errors="coerce")
        if (out[price_col].dropna() <= 0).any():
            raise ValueError("Non-missing ex-dividend prices must be positive.")
    return out


def arithmetic_ma_signal(prices: pd.Series, lookback: int = 200) -> pd.Series:
    """Binary close-t signal: ex-dividend close above its L-day arithmetic MA."""
    if not isinstance(lookback, int) or lookback < 2:
        raise ValueError("lookback must be an integer >= 2.")
    p = pd.to_numeric(prices, errors="coerce")
    ma = p.rolling(lookback, min_periods=lookback).mean()
    return (p > ma).astype(float).where(ma.notna()).rename("ma_signal")


def estimate_constant_vol_coefficients(
    excess_returns: pd.Series,
    signal: pd.Series,
    min_observations: int = 252,
    degeneracy_tolerance: float = 1e-6,
) -> pd.DataFrame:
    """Causal expanding estimates of the paper's constant-volatility GMA.

    Each completed excess return r[t] is paired with eta[t-1]. For p=E[eta],
    m1=E[r], m2=E[eta*r], and sigma2=Var(r), the paper's simplification is:
      xi_fix = (m1-m2)/(gamma*sigma2*(1-p))
      xi_mv  = (m2-p*m1)/(gamma*sigma2*p*(1-p))
    Here gamma is applied by the caller; this function returns unit-risk-
    aversion coefficients. Degenerate p falls back to the fixed rule m1/sigma2.
    """
    if min_observations < 2:
        raise ValueError("min_observations must be >= 2.")
    r = pd.to_numeric(excess_returns, errors="coerce")
    eta = pd.to_numeric(signal, errors="coerce").shift(1)
    pair = pd.concat({"excess": r, "lagged_signal": eta}, axis=1).dropna()
    m1 = pair["excess"].expanding(min_periods=min_observations).mean()
    m2 = (pair["excess"] * pair["lagged_signal"]).expanding(
        min_periods=min_observations
    ).mean()
    p = pair["lagged_signal"].expanding(min_periods=min_observations).mean()
    sigma2 = pair["excess"].expanding(min_periods=min_observations).var(ddof=1)

    valid = (
        m1.notna() & m2.notna() & p.notna() & sigma2.notna()
        & (sigma2 > 0.0)
        & (p > degeneracy_tolerance)
        & (p < 1.0 - degeneracy_tolerance)
    )
    xi_fix = pd.Series(np.nan, index=pair.index, dtype=float)
    xi_mv = pd.Series(np.nan, index=pair.index, dtype=float)
    xi_fix.loc[valid] = (
        (m1.loc[valid] - m2.loc[valid])
        / (sigma2.loc[valid] * (1.0 - p.loc[valid]))
    )
    xi_mv.loc[valid] = (
        (m2.loc[valid] - p.loc[valid] * m1.loc[valid])
        / (sigma2.loc[valid] * p.loc[valid] * (1.0 - p.loc[valid]))
    )

    fixed_only = m1.notna() & sigma2.notna() & (sigma2 > 0.0) & ~valid
    xi_fix.loc[fixed_only] = m1.loc[fixed_only] / sigma2.loc[fixed_only]
    xi_mv.loc[fixed_only] = 0.0
    return pd.DataFrame({
        "xi_fix": xi_fix, "xi_mv": xi_mv, "m1": m1, "m2": m2,
        "p": p, "variance": sigma2,
    })



def estimate_garch11_variance(
    excess_returns: pd.Series,
    min_observations: int = 252,
    window: int = 1260,
    refit_every: int = 21,
) -> pd.Series:
    """Point-in-time GARCH(1,1) one-step conditional variance forecasts.

    At date t, parameters are estimated only from observations strictly before
    t. Parameters are refreshed every refit_every observations and held fixed
    between refits. The rolling estimation window and refit cadence are
    explicit adaptation choices: the paper reports GARCH(1,1), but does not
    fully specify these implementation details.
    """
    from scipy.optimize import minimize

    r = pd.to_numeric(excess_returns, errors="coerce")
    out = pd.Series(np.nan, index=r.index, dtype=float, name="garch_variance")
    values = r.to_numpy(dtype=float)
    n = len(values)
    if min_observations < 30 or window < min_observations or refit_every < 1:
        raise ValueError("Require min_observations >= 30, window >= min_observations, refit_every >= 1.")

    params = None
    mu = np.nan
    h_prev = np.nan
    eps_prev = np.nan
    for t in range(n):
        if t < min_observations or not np.isfinite(values[t]):
            continue
        if params is None or (t - min_observations) % refit_every == 0:
            sample = values[max(0, t - window):t]
            sample = sample[np.isfinite(sample)]
            if len(sample) < min_observations:
                continue
            mu = float(np.mean(sample))
            eps = (sample - mu) * 100.0
            var = max(float(np.var(eps, ddof=1)), 1e-8)

            def objective(theta):
                omega, alpha, beta = theta
                h = np.empty(len(eps), dtype=float)
                h[0] = var
                for j in range(1, len(eps)):
                    h[j] = omega + alpha * eps[j - 1] ** 2 + beta * h[j - 1]
                h = np.maximum(h, 1e-10)
                return float(0.5 * np.sum(np.log(h) + eps ** 2 / h))

            start = [max(var * 0.05, 1e-8), 0.05, 0.90]
            fit = minimize(
                objective, start, method="SLSQP",
                bounds=[(1e-10, None), (1e-8, 0.999), (1e-8, 0.999)],
                constraints=[{"type": "ineq", "fun": lambda x: 0.999 - x[1] - x[2]}],
                options={"maxiter": 250, "ftol": 1e-9},
            )
            if fit.success and np.isfinite(fit.fun):
                params = fit.x
            else:
                alpha, beta = 0.05, 0.90
                params = np.array([var * (1.0 - alpha - beta), alpha, beta])
            omega, alpha, beta = params
            h_hist = np.empty(len(eps), dtype=float)
            h_hist[0] = var
            for j in range(1, len(eps)):
                h_hist[j] = omega + alpha * eps[j - 1] ** 2 + beta * h_hist[j - 1]
            h_prev = float(h_hist[-1])
            eps_prev = float(eps[-1])
        else:
            omega, alpha, beta = params
        h_t = omega + alpha * eps_prev ** 2 + beta * h_prev
        out.iloc[t] = max(h_t, 1e-10) / 10000.0
        h_prev = h_t
        eps_prev = (values[t] - mu) * 100.0
    return out


def estimate_garch_gma_coefficients(
    excess_returns: pd.Series,
    signal: pd.Series,
    conditional_variance: pd.Series,
    min_observations: int = 252,
    degeneracy_tolerance: float = 1e-6,
) -> pd.DataFrame:
    """Causal GMA coefficients from the paper's conditional-moment equations.

    For binary eta known at t, Var(eta*R | I_t) and
    Cov(R, eta*R | I_t) both equal eta*h_t. Thus v2=v12=E[eta*h_t],
    while v1=E[h_t]. All moments use completed (R_t, eta_{t-1}, h_t)
    observations, and the returned coefficients apply to the current signal.
    """
    if min_observations < 2:
        raise ValueError("min_observations must be >= 2.")
    paired = pd.concat({
        "r": pd.to_numeric(excess_returns, errors="coerce"),
        "eta": pd.to_numeric(signal, errors="coerce").shift(1),
        "h": pd.to_numeric(conditional_variance, errors="coerce"),
    }, axis=1).dropna()
    paired = paired.loc[np.isfinite(paired).all(axis=1)]
    r, eta, h = paired["r"], paired["eta"], paired["h"]
    m1 = r.expanding(min_periods=min_observations).mean()
    m2 = (r * eta).expanding(min_periods=min_observations).mean()
    v1 = h.expanding(min_periods=min_observations).mean()
    v2 = (eta * h).expanding(min_periods=min_observations).mean()
    v12 = v2
    det = v1 * v2 - v12 ** 2
    valid = (
        m1.notna() & m2.notna() & v1.notna() & v2.notna()
        & (v1 > 0) & (det > degeneracy_tolerance * np.maximum(v1 * v2, 1e-16))
    )
    xi_fix = pd.Series(np.nan, index=paired.index, dtype=float)
    xi_mv = pd.Series(np.nan, index=paired.index, dtype=float)
    xi_fix.loc[valid] = (m1[valid] * v2[valid] - m2[valid] * v12[valid]) / det[valid]
    xi_mv.loc[valid] = (m2[valid] * v1[valid] - m1[valid] * v12[valid]) / det[valid]
    return pd.DataFrame({
        "xi_fix": xi_fix, "xi_mv": xi_mv, "m1": m1, "m2": m2,
        "v1": v1, "v2": v2, "v12": v12,
    })



def gma_weights(
    panel: pd.DataFrame,
    asset_col: str = "SPY",
    lookback: int = 200,
    min_observations: int = 252,
    gamma: float = 4.0,
    constrain: bool = True,
    volatility_method: str = "constant",
    garch_window: int = 1260,
    garch_refit_every: int = 21,
    price_col: str | None = None,
) -> pd.DataFrame:
    """Return close-date risky/cash weights; no extra execution shift.

    volatility_method='garch11' selects the causal conditional-moment
    implementation. GARCH window/refit settings are documented adaptation
    assumptions because the paper does not pin them down fully.
    """
    if not np.isfinite(gamma) or gamma <= 0:
        raise ValueError("gamma must be positive and finite.")
    data = validate_panel(panel, asset_col, price_col)
    signal_prices = data[price_col] if price_col else data[asset_col]
    signal = arithmetic_ma_signal(signal_prices, lookback)
    asset_ret = data[asset_col].pct_change()
    rf_ret = data["RF"].pct_change()
    excess = (asset_ret - rf_ret).rename("excess")
    if volatility_method == "constant":
        coeff = estimate_constant_vol_coefficients(
            excess, signal, min_observations=min_observations
        ).reindex(data.index)
    elif volatility_method == "garch11":
        variance = estimate_garch11_variance(
            excess, min_observations=min_observations,
            window=garch_window, refit_every=garch_refit_every,
        )
        coeff = estimate_garch_gma_coefficients(
            excess, signal, variance, min_observations=min_observations
        ).reindex(data.index)
    else:
        raise ValueError("volatility_method must be 'constant' or 'garch11'.")
    risky = (coeff["xi_fix"] + coeff["xi_mv"] * signal) / gamma
    # Warm-up is explicitly invested in the risk-free asset.
    risky = risky.where(signal.notna() & coeff["xi_fix"].notna(), 0.0)
    if constrain:
        risky = risky.clip(0.0, 1.0)
    return pd.DataFrame({asset_col: risky, "RF": 1.0 - risky}, index=data.index)


def daily_strategy_returns(
    panel: pd.DataFrame,
    asset_col: str = "SPY",
    lookback: int = 200,
    min_observations: int = 252,
    gamma: float = 4.0,
    constrain: bool = True,
    volatility_method: str = "constant",
    garch_window: int = 1260,
    garch_refit_every: int = 21,
    price_col: str | None = None,
) -> pd.Series:
    """Daily returns with prior-close weights applied to the next session."""
    data = validate_panel(panel, asset_col, price_col)
    held = gma_weights(
        data, asset_col, lookback, min_observations, gamma, constrain,
        volatility_method, garch_window, garch_refit_every,
        price_col=price_col,
    ).shift(1)
    returns = data[[asset_col, "RF"]].pct_change()
    return (returns.mul(held).sum(axis=1, min_count=2)).rename("gma_return")


def performance(returns: pd.Series) -> dict[str, float]:
    r = pd.to_numeric(returns, errors="coerce").dropna()
    if r.empty:
        return {"cagr": np.nan, "vol_ann": np.nan, "sharpe": np.nan, "maxdd": np.nan}
    wealth = (1.0 + r).cumprod()
    years = len(r) / 252.0
    cagr = float(wealth.iloc[-1] ** (1.0 / years) - 1.0) if wealth.iloc[-1] > 0 else np.nan
    vol = float(r.std(ddof=1) * np.sqrt(252.0)) if len(r) > 1 else np.nan
    sharpe = float(r.mean() * 252.0 / vol) if np.isfinite(vol) and vol > 0 else np.nan
    dd = wealth / wealth.cummax().clip(lower=1.0) - 1.0
    return {"cagr": cagr, "vol_ann": vol, "sharpe": sharpe, "maxdd": float(dd.min())}


class ZhouZhuQiang2012GMA(Algo):
    """Sandbox causal GMA adaptation of Zhou, Zhu & Qiang (2012)."""

    PRICE_TYPE = "absolute"
    REPLACE_MISSING = False

    def __init__(
        self, asset_col: str = "SPY", lookback: int = 200,
        min_observations: int = 252, gamma: float = 4.0,
        constrain: bool = True, volatility_method: str = "constant",
        garch_window: int = 1260, garch_refit_every: int = 21,
        price_col: str | None = None,
    ):
        super().__init__()
        if lookback < 2 or min_observations < 2:
            raise ValueError("lookback and min_observations must be >= 2.")
        if not np.isfinite(gamma) or gamma <= 0:
            raise ValueError("gamma must be positive and finite.")
        self.asset_col = asset_col
        self.lookback = lookback
        self.min_observations = min_observations
        self.gamma = gamma
        self.constrain = constrain
        self.volatility_method = volatility_method
        self.garch_window = garch_window
        self.garch_refit_every = garch_refit_every
        self.price_col = price_col

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        return panel

    def run_daily_direct(self, prices: pd.DataFrame) -> AlgoResult:
        data = validate_panel(prices, self.asset_col, self.price_col)
        weights = gma_weights(
            data, self.asset_col, self.lookback, self.min_observations,
            self.gamma, self.constrain, self.volatility_method,
            self.garch_window, self.garch_refit_every,
            price_col=self.price_col,
        )
        result = AlgoResult(self._convert_prices(data, "ratio"), weights)
        self._last_result = result
        return result


def main() -> None:
    candidates = [
        os.path.join(ROOT, "research", "sandbox", "data", "zhou_zhu_qiang_2012_daily.csv"),
        os.path.join(ROOT, "data", "zhou_zhu_qiang_2012_daily.csv"),
    ]
    path = next((p for p in candidates if os.path.exists(p)), None)
    if path is None:
        print("Missing CSV: Date, ASSET_TR (total-return index), PRICE (ex-dividend index), RF (total-return index).")
        print("Run research/sandbox/prepare_zhou_zhu_qiang_2012_data.py first.")
        return
    panel = pd.read_csv(path, parse_dates=["Date"]).set_index("Date")
    ZhouZhuQiang2012GMA(
        asset_col="ASSET_TR", price_col="PRICE"
    ).run(panel, log_progress=False)
    stats = performance(daily_strategy_returns(
        panel, asset_col="ASSET_TR", price_col="PRICE"
    ))
    print("Loaded %s (%s rows)" % (path, len(panel)))
    print("CAGR={cagr:.2%} Sharpe={sharpe:.3f} MaxDD={maxdd:.2%} Vol={vol_ann:.2%}".format(**stats))


if __name__ == "__main__":
    main()
