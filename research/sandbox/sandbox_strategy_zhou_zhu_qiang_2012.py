#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zhou, Zhu & Qiang (2012): causal GMA allocation and replication sandbox.

The portfolio return index, ex-dividend signal-price index, and RF total-return
index are separate inputs. This prevents dividends from contaminating the MA
signal. The point-in-time GARCH variant is a tradable adaptation; the local
historical data builder creates a documented proxy reconstruction, not a
CRSP-identical replication.

At close t, estimates use completed return/signal observations. The close-t
signal sets the unshifted next-session decision weight; Algo.run applies the
single execution lag. The empirical equity constraint [0,1] is the default. With a binary MA
signal, the conditional-moment identity v12=v2 makes the objective separable
in the two signal-state weights, so clipping each state weight is the exact
box-constrained solution. Backtest helpers also support one-way turnover
transaction costs; paper-style tables remain gross because the source ignores
trading costs.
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


def validate_panel(panel: pd.DataFrame, asset_col: str = "SPY", price_col: str | None = None) -> pd.DataFrame:
    """Validate return indices while allowing gaps in the separate price signal."""
    required = [asset_col, "RF"]
    if price_col and price_col not in required:
        required.append(price_col)
    if price_col and "PRICE_SEGMENT" in panel.columns:
        required.append("PRICE_SEGMENT")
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


def arithmetic_ma_signal(
    prices: pd.Series,
    lookback: int = 200,
    segment: pd.Series | None = None,
) -> pd.Series:
    """Binary close-t signal, optionally restarting its MA at source boundaries."""
    if not isinstance(lookback, int) or lookback < 2:
        raise ValueError("lookback must be an integer >= 2.")
    p = pd.to_numeric(prices, errors="coerce")
    if segment is None:
        ma = p.rolling(lookback, min_periods=lookback).mean()
    else:
        groups = pd.Series(segment, index=p.index).reindex(p.index)
        if groups.isna().any():
            raise ValueError("PRICE_SEGMENT must be non-missing wherever signal prices exist.")
        ma = p.groupby(groups, sort=False, group_keys=False).transform(
            lambda values: values.rolling(lookback, min_periods=lookback).mean()
        )
    return (p > ma).astype(float).where(ma.notna()).rename("ma_signal")


def log_excess_returns(asset_total_return_index: pd.Series, risk_free_total_return_index: pd.Series) -> pd.Series:
    """Paper convention: log risky total return less log risk-free return."""
    asset = pd.to_numeric(asset_total_return_index, errors="coerce").astype(float)
    rf = pd.to_numeric(risk_free_total_return_index, errors="coerce").reindex(asset.index).astype(float)
    if (asset.dropna() <= 0.0).any() or (rf.dropna() <= 0.0).any():
        raise ValueError("Total-return indices must be positive for log returns.")
    return (np.log(asset).diff() - np.log(rf).diff()).rename("log_excess_return")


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
    m2 = (pair["excess"] * pair["lagged_signal"]).expanding(min_periods=min_observations).mean()
    p = pair["lagged_signal"].expanding(min_periods=min_observations).mean()
    sigma2 = pair["excess"].expanding(min_periods=min_observations).var(ddof=1)

    valid = (
        m1.notna()
        & m2.notna()
        & p.notna()
        & sigma2.notna()
        & (sigma2 > 0.0)
        & (p > degeneracy_tolerance)
        & (p < 1.0 - degeneracy_tolerance)
    )
    xi_fix = pd.Series(np.nan, index=pair.index, dtype=float)
    xi_mv = pd.Series(np.nan, index=pair.index, dtype=float)
    xi_fix.loc[valid] = (m1.loc[valid] - m2.loc[valid]) / (sigma2.loc[valid] * (1.0 - p.loc[valid]))
    xi_mv.loc[valid] = (m2.loc[valid] - p.loc[valid] * m1.loc[valid]) / (
        sigma2.loc[valid] * p.loc[valid] * (1.0 - p.loc[valid])
    )

    fixed_only = m1.notna() & sigma2.notna() & (sigma2 > 0.0) & ~valid
    xi_fix.loc[fixed_only] = m1.loc[fixed_only] / sigma2.loc[fixed_only]
    xi_mv.loc[fixed_only] = 0.0
    return pd.DataFrame(
        {
            "xi_fix": xi_fix,
            "xi_mv": xi_mv,
            "m1": m1,
            "m2": m2,
            "p": p,
            "variance": sigma2,
        }
    )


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
            sample = values[max(0, t - window) : t]
            sample = sample[np.isfinite(sample)]
            if len(sample) < min_observations:
                continue
            mu = float(np.mean(sample))
            eps = (sample - mu) * 100.0
            var = max(float(np.var(eps, ddof=1)), 1e-8)

            def objective(theta, eps=eps, var=var):
                omega, alpha, beta = theta
                h = np.empty(len(eps), dtype=float)
                h[0] = var
                for j in range(1, len(eps)):
                    h[j] = omega + alpha * eps[j - 1] ** 2 + beta * h[j - 1]
                h = np.maximum(h, 1e-10)
                return float(0.5 * np.sum(np.log(h) + eps**2 / h))

            start = [max(var * 0.05, 1e-8), 0.05, 0.90]
            fit = minimize(
                objective,
                start,
                method="SLSQP",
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
        h_t = omega + alpha * eps_prev**2 + beta * h_prev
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
    paired = pd.concat(
        {
            "r": pd.to_numeric(excess_returns, errors="coerce"),
            "eta": pd.to_numeric(signal, errors="coerce").shift(1),
            "h": pd.to_numeric(conditional_variance, errors="coerce"),
        },
        axis=1,
    ).dropna()
    paired = paired.loc[np.isfinite(paired).all(axis=1)]
    r, eta, h = paired["r"], paired["eta"], paired["h"]
    m1 = r.expanding(min_periods=min_observations).mean()
    m2 = (r * eta).expanding(min_periods=min_observations).mean()
    v1 = h.expanding(min_periods=min_observations).mean()
    v2 = (eta * h).expanding(min_periods=min_observations).mean()
    v12 = v2
    det = v1 * v2 - v12**2
    valid = (
        m1.notna()
        & m2.notna()
        & v1.notna()
        & v2.notna()
        & (v1 > 0)
        & (det > degeneracy_tolerance * np.maximum(v1 * v2, 1e-16))
    )
    xi_fix = pd.Series(np.nan, index=paired.index, dtype=float)
    xi_mv = pd.Series(np.nan, index=paired.index, dtype=float)
    xi_fix.loc[valid] = (m1[valid] * v2[valid] - m2[valid] * v12[valid]) / det[valid]
    xi_mv.loc[valid] = (m2[valid] * v1[valid] - m1[valid] * v12[valid]) / det[valid]
    return pd.DataFrame(
        {
            "xi_fix": xi_fix,
            "xi_mv": xi_mv,
            "m1": m1,
            "m2": m2,
            "v1": v1,
            "v2": v2,
            "v12": v12,
        }
    )


def estimate_full_sample_gma_coefficients(
    excess_returns: pd.Series,
    signal: pd.Series,
    conditional_variance: pd.Series | None = None,
) -> dict[str, float]:
    """Estimate the paper's *full-sample* unconditional GMA moments.

    Zhou, Zhu & Qiang (2012) explicitly estimate long-term moments using the
    full 1926-2011 sample and use GARCH(1,1) for conditional variances. This
    retrospective estimator reproduces that research design; it is not
    point-in-time tradable. Each realized return r[t] is paired with the
    signal eta[t-1] known before that return.

    For time-varying variance, v1=E[h[t]], v2=v12=E[eta[t-1]h[t]]
    for a binary signal. m1 and v1 use every valid return/variance
    observation, including MA warm-up dates; only m2, p and v2 require a
    valid lagged signal. With constant variance, v2=v12=E[eta]*v1.
    """
    r = pd.to_numeric(excess_returns, errors="coerce").astype(float)
    eta = pd.to_numeric(signal, errors="coerce").shift(1).astype(float)
    valid_r = r.replace([np.inf, -np.inf], np.nan).dropna()
    if valid_r.empty:
        raise ValueError("No valid full-sample excess returns.")

    if conditional_variance is None:
        m1 = float(valid_r.mean())
        v1 = float(valid_r.var(ddof=1))
        paired = pd.DataFrame({"r": r, "eta": eta}).replace([np.inf, -np.inf], np.nan).dropna()
        p = float(paired["eta"].mean())
        m2 = float((paired["eta"] * paired["r"]).mean())
        v2 = p * v1
    else:
        h = pd.to_numeric(conditional_variance, errors="coerce").reindex(r.index).astype(float)
        valid_h = h.replace([np.inf, -np.inf], np.nan).dropna()
        if valid_h.empty or (valid_h <= 0.0).any():
            raise ValueError("Conditional variances must be positive.")
        common = pd.concat({"r": r, "h": h}, axis=1).replace([np.inf, -np.inf], np.nan).dropna()
        if common.empty:
            raise ValueError("No overlapping returns and conditional variances.")
        m1 = float(common["r"].mean())
        v1 = float(common["h"].mean())
        paired = pd.concat({"r": r, "eta": eta, "h": h}, axis=1).replace([np.inf, -np.inf], np.nan).dropna()
        if paired.empty:
            raise ValueError("No complete full-sample return/signal/variance observations.")
        if (paired["h"] <= 0.0).any():
            raise ValueError("Conditional variances must be positive.")
        p = float(paired["eta"].mean())
        m2 = float((paired["eta"] * paired["r"]).mean())
        v2 = float((paired["eta"] * paired["h"]).mean())

    if not paired["eta"].isin([0.0, 1.0]).all():
        raise ValueError("The paper's GMA signal must be binary (0 or 1).")
    v12 = v2
    determinant = v1 * v2 - v12**2
    if not np.isfinite(determinant) or determinant <= 1e-14:
        raise ValueError("GMA moment matrix is singular; inspect signal and variance data.")
    return {
        "m1": m1,
        "m2": m2,
        "p": p,
        "v1": v1,
        "v2": v2,
        "v12": v12,
        "determinant": determinant,
        "xi_fix_unit_gamma": (m1 * v2 - m2 * v12) / determinant,
        "xi_mv_unit_gamma": (m2 * v1 - m1 * v12) / determinant,
        "fixed_weight_unit_gamma": m1 / v1,
        "observations": float(len(paired)),
    }


def constrained_gma_allocation(
    moments: dict[str, float],
    gamma: float,
) -> dict[str, float]:
    """Maximize the paper's mean-variance objective subject to 0<=w(eta)<=1.

    Reparameterize the two signal states as x=[w_sell, w_buy], where
    xi_fix=w_sell and xi_mv=w_buy-w_sell. The constraints then form the
    unit box [0,1]^2. Because the objective is concave quadratic, its global
    constrained maximum is either the feasible unconstrained optimum or an
    optimum on one of the four box edges. We evaluate those candidates
    analytically, avoiding post-hoc clipping of the unconstrained solution.
    """
    if not np.isfinite(gamma) or gamma <= 0.0:
        raise ValueError("gamma must be positive and finite.")
    m1, m2 = float(moments["m1"]), float(moments["m2"])
    v1, v2, v12 = (
        float(moments["v1"]),
        float(moments["v2"]),
        float(moments["v12"]),
    )
    covariance = np.array([[v1, v12], [v12, v2]], dtype=float)
    if not np.isfinite(covariance).all() or not np.isfinite([m1, m2]).all():
        raise ValueError("GMA moments must be finite.")
    if v1 <= 0.0 or v2 <= 0.0 or np.linalg.det(covariance) <= 0.0:
        raise ValueError("GMA conditional-moment matrix must be positive definite.")

    transform = np.array([[1.0, 0.0], [-1.0, 1.0]])
    quadratic = transform.T @ covariance @ transform
    linear = transform.T @ np.array([m1, m2], dtype=float)

    def objective(x: np.ndarray) -> float:
        return float(linear @ x - 0.5 * gamma * (x @ quadratic @ x))

    candidates: list[np.ndarray] = []
    unconstrained = np.linalg.solve(gamma * quadratic, linear)
    if np.all(unconstrained >= 0.0) and np.all(unconstrained <= 1.0):
        candidates.append(unconstrained)

    # On each edge, the remaining one-dimensional concave quadratic has a
    # closed-form maximizer. Include all four edges (corners are included).
    for fixed_index in (0, 1):
        free_index = 1 - fixed_index
        for fixed_value in (0.0, 1.0):
            candidate = np.zeros(2, dtype=float)
            candidate[fixed_index] = fixed_value
            candidate[free_index] = np.clip(
                (linear[free_index] / gamma - quadratic[free_index, fixed_index] * fixed_value)
                / quadratic[free_index, free_index],
                0.0,
                1.0,
            )
            candidates.append(candidate)

    best = max(candidates, key=objective)
    sell_weight, buy_weight = map(float, best)
    return {
        "xi_fix": sell_weight,
        "xi_mv": buy_weight - sell_weight,
        "sell_weight": sell_weight,
        "buy_weight": buy_weight,
        "objective": objective(best),
    }


def full_sample_gma_weights(
    panel: pd.DataFrame,
    asset_col: str = "SPY",
    lookback: int = 200,
    gamma: float = 4.0,
    constrain: bool = True,
    conditional_variance: pd.Series | None = None,
    price_col: str | None = None,
) -> tuple[pd.DataFrame, dict[str, float]]:
    """Build the paper's retrospective fixed-coefficient GMA weight series.

    The full sample is used to estimate the coefficients, exactly as described
    in Section 3 of the paper. Do not use this function for live signals or
    out-of-sample performance claims; use gma_weights() for the causal variant.
    """
    if not np.isfinite(gamma) or gamma <= 0.0:
        raise ValueError("gamma must be positive and finite.")
    data = validate_panel(panel, asset_col, price_col)
    signal_prices = data[price_col] if price_col else data[asset_col]
    signal = arithmetic_ma_signal(
        signal_prices,
        lookback,
        segment=data["PRICE_SEGMENT"] if "PRICE_SEGMENT" in data.columns else None,
    )
    excess = log_excess_returns(data[asset_col], data["RF"])
    coeff = estimate_full_sample_gma_coefficients(excess, signal, conditional_variance=conditional_variance)
    if constrain:
        allocation = constrained_gma_allocation(coeff, gamma)
        risky = allocation["xi_fix"] + allocation["xi_mv"] * signal
    else:
        risky = (coeff["xi_fix_unit_gamma"] + coeff["xi_mv_unit_gamma"] * signal) / gamma
    risky = risky.where(signal.notna(), 0.0)
    weights = pd.DataFrame({asset_col: risky, "RF": 1.0 - risky}, index=data.index)
    return weights, coeff


def full_sample_paper_backtest(
    panel: pd.DataFrame,
    lookbacks: tuple[int, ...] = (20, 200, 250),
    gammas: tuple[float, ...] = (4.0, 7.0, 10.0),
    garch_window: int = 1260,
    garch_refit_every: int = 21,
) -> pd.DataFrame:
    """Reproduce Table 1's full-sample GMA / pure-MA / fixed-rule comparison.

    This is a retrospective paper-style replication, not an OOS test. GARCH
    uses a five-year rolling estimation window and 21-session refits because
    the paper specifies rolling GARCH(1,1) estimates but not these settings.
    """
    data = validate_panel(panel, "ASSET_TR", "PRICE")
    asset_ret = data["ASSET_TR"].pct_change()
    rf_ret = data["RF"].pct_change()
    excess = log_excess_returns(data["ASSET_TR"], data["RF"])
    h = estimate_garch11_variance(
        excess,
        min_observations=252,
        window=garch_window,
        refit_every=garch_refit_every,
    )
    rows: list[dict[str, float | str]] = []
    for lookback in lookbacks:
        signal = arithmetic_ma_signal(
            data["PRICE"],
            lookback,
            segment=data["PRICE_SEGMENT"] if "PRICE_SEGMENT" in data.columns else None,
        )
        coeff = estimate_full_sample_gma_coefficients(excess, signal, conditional_variance=h)
        for gamma in gammas:
            fixed_weight = float(np.clip(coeff["fixed_weight_unit_gamma"] / gamma, 0.0, 1.0))
            allocation = constrained_gma_allocation(coeff, gamma)
            fixed_returns = fixed_weight * asset_ret + (1.0 - fixed_weight) * rf_ret
            pure_ma_weight = signal.shift(1).fillna(0.0)
            pure_ma_returns = pure_ma_weight * asset_ret + (1.0 - pure_ma_weight) * rf_ret
            gma_weight = (allocation["xi_fix"] + allocation["xi_mv"] * signal).where(signal.notna(), 0.0).shift(1)
            gma_returns = gma_weight * asset_ret + (1.0 - gma_weight) * rf_ret
            strategy_rows = (
                (
                    "GMA",
                    gma_returns,
                    allocation["xi_fix"],
                    allocation["xi_mv"],
                    allocation["sell_weight"],
                    allocation["buy_weight"],
                ),
                ("Pure MA", pure_ma_returns, 0.0, 1.0, 0.0, 1.0),
                ("Fixed", fixed_returns, fixed_weight, 0.0, fixed_weight, fixed_weight),
            )
            for strategy, returns, row_xi_fix, row_xi_mv, sell_weight, buy_weight in strategy_rows:
                stats = performance(returns, risk_free_returns=rf_ret)
                valid = pd.concat([returns, rf_ret], axis=1).dropna()
                mean_ann = float(valid.iloc[:, 0].mean() * 252.0)
                variance_ann = float(valid.iloc[:, 0].var(ddof=1) * 252.0)
                ce_ann = mean_ann - 0.5 * gamma * variance_ann
                rows.append(
                    {
                        "lookback": float(lookback),
                        "gamma": float(gamma),
                        "strategy": strategy,
                        "mean_ann": mean_ann,
                        "std_ann": stats["vol_ann"],
                        "ce_ann": ce_ann,
                        "sharpe": stats["sharpe"],
                        "maxdd": stats["maxdd"],
                        "average_equity_weight": float(
                            (
                                gma_weight
                                if strategy == "GMA"
                                else pure_ma_weight
                                if strategy == "Pure MA"
                                else pd.Series(fixed_weight, index=data.index)
                            ).mean()
                        ),
                        "xi_fix": row_xi_fix,
                        "xi_mv": row_xi_mv,
                        "sell_state_weight": sell_weight,
                        "buy_state_weight": buy_weight,
                        "fixed_weight": fixed_weight,
                        "moment_observations": coeff["observations"],
                        "moment_m1": coeff["m1"],
                        "moment_m2": coeff["m2"],
                        "moment_v1": coeff["v1"],
                        "moment_v2": coeff["v2"],
                        "moment_v12": coeff["v12"],
                        "buy_signal_fraction": coeff["p"],
                        "unconstrained_xi_fix": coeff["xi_fix_unit_gamma"] / gamma,
                        "unconstrained_xi_mv": coeff["xi_mv_unit_gamma"] / gamma,
                    }
                )
    return pd.DataFrame(rows)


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
    signal = arithmetic_ma_signal(
        signal_prices,
        lookback,
        segment=data["PRICE_SEGMENT"] if "PRICE_SEGMENT" in data.columns else None,
    )
    excess = log_excess_returns(data[asset_col], data["RF"])
    if volatility_method == "constant":
        coeff = estimate_constant_vol_coefficients(excess, signal, min_observations=min_observations).reindex(
            data.index
        )
    elif volatility_method == "garch11":
        variance = estimate_garch11_variance(
            excess,
            min_observations=min_observations,
            window=garch_window,
            refit_every=garch_refit_every,
        )
        coeff = estimate_garch_gma_coefficients(excess, signal, variance, min_observations=min_observations).reindex(
            data.index
        )
    else:
        raise ValueError("volatility_method must be 'constant' or 'garch11'.")
    risky = (coeff["xi_fix"] + coeff["xi_mv"] * signal) / gamma
    # With a binary signal, v12=v2 and the mean-variance objective separates
    # into the two state weights. Clipping each state weight is therefore the
    # exact [0,1] constrained optimum for this paper's moment structure.
    risky = risky.where(signal.notna() & coeff["xi_fix"].notna(), 0.0)
    if constrain:
        risky = risky.clip(0.0, 1.0)
    return pd.DataFrame({asset_col: risky, "RF": 1.0 - risky}, index=data.index)


def portfolio_returns_from_weights(
    panel: pd.DataFrame,
    target_weights: pd.DataFrame,
    asset_col: str = "SPY",
    transaction_cost_bps: float = 0.0,
) -> pd.Series:
    """Apply close-date target weights once, charging one-way turnover costs."""
    if not np.isfinite(transaction_cost_bps) or transaction_cost_bps < 0.0:
        raise ValueError("transaction_cost_bps must be non-negative and finite.")
    data = validate_panel(panel, asset_col)
    missing = [column for column in (asset_col, "RF") if column not in target_weights]
    if missing:
        raise ValueError("Target weights missing columns: %s" % missing)
    targets = target_weights.reindex(data.index)[[asset_col, "RF"]]
    if targets.isna().any().any():
        raise ValueError("Target weights must cover every panel date and be finite.")
    if not np.isfinite(targets.to_numpy()).all():
        raise ValueError("Target weights must be finite.")
    if not np.allclose(targets.sum(axis=1).to_numpy(), 1.0, atol=1e-8):
        raise ValueError("Target risky and RF weights must sum to one.")

    held = targets.shift(1)
    relatives = data[[asset_col, "RF"]].pct_change(fill_method=None) + 1.0
    gross_relative = relatives.mul(held).sum(axis=1, min_count=2)
    gross = gross_relative - 1.0
    if transaction_cost_bps:
        # At close t, the prior-close holdings have drifted through X[t].
        # Rebalance from those drifted weights to today's target B[t].
        drifted = held.mul(relatives).div(gross_relative, axis=0)
        turnover = (targets - drifted).abs().sum(axis=1) / 2.0
        turnover = turnover.where(gross_relative.notna(), 0.0)
        gross = gross - turnover * (transaction_cost_bps / 10000.0)
    return gross.rename("gma_return")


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
    transaction_cost_bps: float = 0.0,
) -> pd.Series:
    """Daily net returns with prior-close weights and one-way turnover costs."""
    data = validate_panel(panel, asset_col, price_col)
    targets = gma_weights(
        data,
        asset_col,
        lookback,
        min_observations,
        gamma,
        constrain,
        volatility_method,
        garch_window,
        garch_refit_every,
        price_col=price_col,
    )
    return portfolio_returns_from_weights(data, targets, asset_col, transaction_cost_bps)


def performance(
    returns: pd.Series,
    risk_free_returns: pd.Series | None = None,
) -> dict[str, float]:
    """Total-return CAGR/drawdown; paper Sharpe is excess mean / total volatility."""
    total = pd.to_numeric(returns, errors="coerce").rename("total")
    if risk_free_returns is None:
        paired = pd.DataFrame({"total": total}).dropna()
        excess = paired["total"]
    else:
        rf = pd.to_numeric(risk_free_returns, errors="coerce").rename("rf")
        paired = pd.concat([total, rf], axis=1).dropna()
        excess = paired["total"] - paired["rf"]
    r = paired["total"]
    if r.empty:
        return {
            "cagr": np.nan,
            "vol_ann": np.nan,
            "vol_excess_ann": np.nan,
            "sharpe": np.nan,
            "maxdd": np.nan,
        }
    wealth = (1.0 + r).cumprod()
    years = len(r) / 252.0
    cagr = float(wealth.iloc[-1] ** (1.0 / years) - 1.0) if wealth.iloc[-1] > 0 else np.nan
    vol = float(r.std(ddof=1) * np.sqrt(252.0)) if len(r) > 1 else np.nan
    vol_excess = float(excess.std(ddof=1) * np.sqrt(252.0)) if len(excess) > 1 else np.nan
    sharpe = float(excess.mean() * 252.0 / vol) if np.isfinite(vol) and vol > 0 else np.nan
    dd = wealth / wealth.cummax().clip(lower=1.0) - 1.0
    return {
        "cagr": cagr,
        "vol_ann": vol,
        "vol_excess_ann": vol_excess,
        "sharpe": sharpe,
        "maxdd": float(dd.min()),
    }


class ZhouZhuQiang2012GMA(Algo):
    """Sandbox causal GMA adaptation of Zhou, Zhu & Qiang (2012)."""

    PRICE_TYPE = "absolute"
    REPLACE_MISSING = False

    def __init__(
        self,
        asset_col: str = "SPY",
        lookback: int = 200,
        min_observations: int = 252,
        gamma: float = 4.0,
        constrain: bool = True,
        volatility_method: str = "constant",
        garch_window: int = 1260,
        garch_refit_every: int = 21,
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
            data,
            self.asset_col,
            self.lookback,
            self.min_observations,
            self.gamma,
            self.constrain,
            self.volatility_method,
            self.garch_window,
            self.garch_refit_every,
            price_col=self.price_col,
        )
        result = AlgoResult(self._convert_prices(data[[self.asset_col, "RF"]], "ratio"), weights)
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
    result = ZhouZhuQiang2012GMA(asset_col="ASSET_TR", price_col="PRICE").run(panel, log_progress=False)
    total_returns = (result.r - 1.0).rename("gma_return")
    garch_result = ZhouZhuQiang2012GMA(
        asset_col="ASSET_TR",
        price_col="PRICE",
        volatility_method="garch11",
        garch_window=1260,
        garch_refit_every=21,
    ).run(panel, log_progress=False)
    garch_returns = (garch_result.r - 1.0).rename("gma_garch_return")
    rf_returns = panel["RF"].pct_change()
    asset_returns = panel["ASSET_TR"].pct_change()
    ma_signal = arithmetic_ma_signal(
        panel["PRICE"],
        lookback=200,
        segment=panel["PRICE_SEGMENT"] if "PRICE_SEGMENT" in panel.columns else None,
    ).shift(1).fillna(0.0)
    ma_returns = (ma_signal * asset_returns + (1.0 - ma_signal) * rf_returns).rename("ma200_return")
    comparisons = {
        "GMA constant-vol": performance(total_returns, risk_free_returns=rf_returns),
        "GMA GARCH(1,1)": performance(garch_returns, risk_free_returns=rf_returns),
        "200-day MA": performance(ma_returns, risk_free_returns=rf_returns),
        "Buy and hold": performance(asset_returns, risk_free_returns=rf_returns),
        "Risk-free": performance(rf_returns, risk_free_returns=rf_returns),
    }
    print("Loaded %s (%s rows)" % (path, len(panel)))
    print("CAUSAL POINT-IN-TIME ADAPTATION (not the paper's full-sample estimator)")
    print("Strategy,CAGR,Sharpe,MaxDD,Volatility")
    for name, stats in comparisons.items():
        print(
            "{},{:.2%},{:.3f},{:.2%},{:.2%}".format(
                name,
                stats["cagr"],
                stats["sharpe"],
                stats["maxdd"],
                stats["vol_ann"],
            )
        )

    print("\\nTRANSACTION-COST SENSITIVITY (causal weights, daily rebalancing)")
    print("method,cost_bps,CAGR,Sharpe,MaxDD,Volatility")
    for method, fitted_result in (
        ("constant", result),
        ("garch11", garch_result),
    ):
        for cost_bps in (0.0, 10.0, 25.0, 50.0):
            net = portfolio_returns_from_weights(
                panel,
                fitted_result.B,
                asset_col="ASSET_TR",
                transaction_cost_bps=cost_bps,
            )
            stats = performance(net, risk_free_returns=rf_returns)
            print(
                "{},{:.0f},{:.2%},{:.3f},{:.2%},{:.2%}".format(
                    method,
                    cost_bps,
                    stats["cagr"],
                    stats["sharpe"],
                    stats["maxdd"],
                    stats["vol_ann"],
                )
            )

    live_candidates = [
        os.path.join(ROOT, "research", "sandbox", "data", "zhou_zhu_qiang_2012_spy_live.csv"),
        os.path.join(ROOT, "data", "zhou_zhu_qiang_2012_spy_live.csv"),
    ]
    live_path = next((candidate for candidate in live_candidates if os.path.exists(candidate)), None)
    if live_path:
        live_panel = pd.read_csv(live_path, parse_dates=["Date"]).set_index("Date")
        live_rf = live_panel["RF"].pct_change(fill_method=None)
        live_asset = live_panel["ASSET_TR"].pct_change(fill_method=None)
        live_ma_signal = arithmetic_ma_signal(live_panel["PRICE"], lookback=200).shift(1).fillna(0.0)
        live_ma_returns = live_ma_signal * live_asset + (1.0 - live_ma_signal) * live_rf
        print(
            "\\nLIVE SPY BACKTEST (%s -> %s; cash-dividend total returns, raw-close MA signal)"
            % (live_panel.index.min().date(), live_panel.index.max().date())
        )
        print("strategy,cost_bps,CAGR,Sharpe,MaxDD,Volatility")
        for name, method in (("GMA constant-vol", "constant"), ("GMA GARCH(1,1)", "garch11")):
            live_result = ZhouZhuQiang2012GMA(
                asset_col="ASSET_TR",
                price_col="PRICE",
                lookback=200,
                min_observations=252,
                gamma=4.0,
                volatility_method=method,
                garch_window=1260,
                garch_refit_every=21,
            ).run(live_panel, log_progress=False)
            for cost_bps in (0.0, 10.0, 25.0, 50.0):
                net = portfolio_returns_from_weights(
                    live_panel,
                    live_result.B,
                    asset_col="ASSET_TR",
                    transaction_cost_bps=cost_bps,
                )
                stats = performance(net, risk_free_returns=live_rf)
                print(
                    "{},{:.0f},{:.2%},{:.3f},{:.2%},{:.2%}".format(
                        name,
                        cost_bps,
                        stats["cagr"],
                        stats["sharpe"],
                        stats["maxdd"],
                        stats["vol_ann"],
                    )
                )
        for name, returns in (
            ("200-day MA", live_ma_returns),
            ("Buy and hold", live_asset),
            ("Risk-free", live_rf),
        ):
            stats = performance(returns, risk_free_returns=live_rf)
            print(
                "{},0,{:.2%},{:.3f},{:.2%},{:.2%}".format(
                    name,
                    stats["cagr"],
                    stats["sharpe"],
                    stats["maxdd"],
                    stats["vol_ann"],
                )
            )
    else:
        print(
            "\\nNo live SPY panel found; run prepare_zhou_zhu_qiang_2012_data.py "
            "to build the adjusted-close/raw-close/RF input."
        )

    print("\\nPAPER-STYLE FULL-SAMPLE TABLE 1 RECONSTRUCTION")
    print("WARNING: coefficients use the full 1926-2011 sample, as in the paper; this is retrospective, not OOS.")
    paper_table = full_sample_paper_backtest(panel)
    print(paper_table.to_string(index=False, float_format=lambda value: f"{value:.4f}"))
    output = os.path.join(ROOT, "research", "sandbox", "results")
    os.makedirs(output, exist_ok=True)
    paper_table.to_csv(os.path.join(output, "zhou_2012_table1_full_sample.csv"), index=False)


if __name__ == "__main__":
    main()
