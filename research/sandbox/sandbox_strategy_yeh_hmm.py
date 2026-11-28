#!/usr/bin/env python3
# ruff: noqa: I001  # sys.path bootstrap intentionally separates local imports
# -*- coding: utf-8 -*-
"""
YEH REGIME-SWITCHING TACTICAL ASSET ALLOCATION (2026)
=====================================================

1. SOURCE
   Paper: Chia-Jui Yeh, "Regime-Switching Tactical Asset Allocation with
   Hidden Markov Models: A Look-Ahead-Free Out-of-Sample Study" (June 2026).
   Code/data: https://github.com/cookfishbro/regime-switching-allocation
   Paper: https://github.com/cookfishbro/regime-switching-allocation/blob/master/paper/paper.tex
   Dataset: authors' committed data/prices.csv and data/macro.csv
   Replication status: implementation port based on the authors' published
   source code and paper. Uses the authors' hmmlearn GaussianHMM fit and numerically equivalent
   forward/backward inference routines. All source differences are explicit.
   Paper headline configuration: K=3, 36-month initial window, annual
   expanding-window refits, mean-variance gamma=6, asset cap=.70,
   10% annual volatility target, 3-month EW smoothing, 10bp turnover cost.
   Inputs: SPY/TLT/GLD adjusted prices and Yahoo ^VIX/^TNX/^IRX.
   This strategy expects those six series in S. The normal runner obtains
   them through DATA_SOURCES (Yahoo Finance); no network access occurs here.

2. ALGORITHM INTUITION
   Four monthly observations describe the market: SPY log return, SPY
   annualised realised volatility, month-end VIX, and the 10y-3m term
   spread. A three-state Gaussian HMM learns recurring regimes. The live
   state distribution is the causal forward-filtered posterior, never a
   full-sample smoothed or Viterbi label. Each state has a soft-assignment
   mean/covariance for SPY, TLT and GLD. Filtered probabilities blend those
   moments; a long-only mean-variance optimizer selects risky weights,
   then scales exposure to a 10% volatility target and holds the balance
   in synthetic cash.

3. WHEN IT WORKS / WHEN IT DOESN'T
   Expected to help when volatility, equity returns and the yield curve
   jointly identify persistent risk regimes and bonds/gold diversify
   equity stress. It can fail when regimes change abruptly between monthly
   observations, the HMM fit lands in a different local optimum, or
   SPY/TLT/GLD correlations shift (notably inflationary bond selloffs).
   Three assets and a short post-2007 OOS sample limit statistical power.

4. PAPER-UNIQUE ITEMS
   Feature vector: monthly SPY log return; within-month daily SPY log-return
   standard deviation times sqrt(252); month-end VIX; month-end TNX minus
   IRX. K=3 full-covariance Gaussian HMM. State ordering is ascending mean
   SPY-return feature. Smoothed training probabilities estimate regime
   asset moments; forward-filtered probabilities blend moments at each
   decision. Gaussian-mixture covariance includes between-regime mean
   dispersion. Mean-variance weights satisfy sum=1, 0<=w<=.70; risky
   allocation is scaled to 10% annual vol, remainder cash. Monthly targets
   are smoothed with span 3. Costs are 10bp on turnover.
   Deviations: hmmlearn fitting and Gaussian inference match the reference;
   source code's
   resample("ME") calendar labels are
   replaced by true last-trading-day labels; missing daily macro rows are
   preserved separately from prices; smoothed probabilities are recomputed
   from final HMM parameters; synthetic daily cash returns are derived from
   prior-close IRX; the library applies one execution lag to decision-date B.

5. DRAWDOWN ANATOMY
   On the 223-month author snapshot, the final port's monthly diagnostic
   returned 8.13% annual return, 9.92% volatility, 0.704 Sharpe, 1.189
   Sortino, -18.61% max drawdown and 0.437 Calmar. The original pipeline
   returned 8.14%, 9.92%, 0.704, 1.190, -18.62% and 0.437. Target weights
   match within 2.1e-5 and monthly returns within 2.0e-4. Daily max drawdown
   is deeper (-20.55%) because it includes intra-month lows; compare the
   monthly statistic with the paper.

6. WHERE TO FIND RESULTS
   Sandbox implementation: research/sandbox/sandbox_strategy_yeh_hmm.py
   Paper-to-code audit: research/sandbox/YEH_HMM_PORT_NOTES.md
   The sandbox is intentionally excluded from the production registry,
   runner and dashboard until reviewed and promoted.

7. MAINTENANCE NOTE FOR AI AGENTS
   Keep all live inference causal. Never replace _yeh_forward_filter with
   smoothed probabilities or Viterbi for decisions. Do not add a shift to B:
   AlgoResult/framework applies the one-day execution lag. Use actual
   last-trading-day month ends. Do not silently fall back when the HMM or
   optimizer fails. Update this docstring and port notes for every
   methodological deviation or validation result.
"""

import sys
from pathlib import Path

# isort: split
# Allow direct execution from the repository root or from another working directory.
_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import logsumexp
from scipy.stats import multivariate_normal

from algo import Algo
from result import AlgoResult


DATA_SOURCES = {
    "yahoo": ["SPY", "TLT", "GLD", "^VIX", "^TNX", "^IRX"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

MODE_REGISTRY = {
    "yeh_hmm_mv": {
        "tickers": {
            "spy": "SPY", "tlt": "TLT", "gld": "GLD",
            "vix": "^VIX", "tnx": "^TNX", "irx": "^IRX",
        },
        "params": {
            "n_states": 3, "init_window": 36, "refit_freq": 12,
            "risk_aversion": 6.0, "w_cap": 0.70,
            "target_vol": 0.10, "smooth_span": 3,
            "cov_shrink": 0.15, "cost_bps": 10.0, "seed": 0,
        },
    },
}


def _last_trading_month_ends(index):
    """Return actual last observed trading date in each calendar month."""
    idx = pd.DatetimeIndex(index)
    periods = idx.to_period("M")
    return idx[np.r_[periods[1:] != periods[:-1], True]]


def _monthly_inputs(prices, macro):
    """Create last-trading-day monthly returns/features/cash yields.

    All returned indices are actual observed trading dates, not calendar
    month-end labels. First monthly return is dropped because it has no
    preceding month-end price.
    """
    month_ends = _last_trading_month_ends(prices.index)
    px = prices.reindex(month_ends)
    monthly_returns = px.pct_change(fill_method=None).dropna(how="any")

    spy_logret = np.log(prices["SPY"]).diff()
    period = prices.index.to_period("M")
    grouped = spy_logret.groupby(period)
    monthly_logret = grouped.sum(min_count=1)
    monthly_rvol = grouped.std() * np.sqrt(252.0)

    macro_period = macro.index.to_period("M")
    vix = macro["^VIX"].groupby(macro_period).last()
    tnx = macro["^TNX"].groupby(macro_period).last()
    irx = macro["^IRX"].groupby(macro_period).last()

    # Map period aggregates onto the actual last trading date of each month.
    month_periods = month_ends.to_period("M")
    features = pd.DataFrame({
        "ret": monthly_logret.reindex(month_periods).to_numpy(),
        "rvol": monthly_rvol.reindex(month_periods).to_numpy(),
        "vix": vix.reindex(month_periods).to_numpy(),
        "term": (tnx - irx).reindex(month_periods).to_numpy(),
    }, index=month_ends).dropna()

    common = monthly_returns.index.intersection(features.index)
    return monthly_returns.loc[common], features.loc[common], month_ends


_LOG_FLOOR = 1e-300


def _yeh_log_emissions(X, pi, transition, means, covs):
    """Exact Gaussian log-emissions used by the authors' reference code."""
    log_emissions = np.empty((len(X), len(pi)))
    for state in range(len(pi)):
        log_emissions[:, state] = multivariate_normal.logpdf(
            X,
            mean=means[state],
            cov=covs[state],
            allow_singular=True,
        )
    return log_emissions


def _yeh_forward_filter(X, pi, transition, means, covs):
    """Reference-equivalent causal P(state_t | observations through t)."""
    log_a = np.log(transition + _LOG_FLOOR)
    log_b = _yeh_log_emissions(X, pi, transition, means, covs)
    log_alpha = np.empty_like(log_b)
    log_alpha[0] = np.log(pi + _LOG_FLOOR) + log_b[0]
    for t in range(1, len(X)):
        for state in range(len(pi)):
            log_alpha[t, state] = (
                logsumexp(log_alpha[t - 1] + log_a[:, state])
                + log_b[t, state]
            )
    return np.exp(log_alpha - logsumexp(log_alpha, axis=1, keepdims=True))


def _yeh_smoothed_probs(X, pi, transition, means, covs):
    """Exact reference forward-backward posterior for in-sample moments."""
    log_a = np.log(transition + _LOG_FLOOR)
    log_b = _yeh_log_emissions(X, pi, transition, means, covs)
    log_alpha = np.empty_like(log_b)
    log_alpha[0] = np.log(pi + _LOG_FLOOR) + log_b[0]
    for t in range(1, len(X)):
        for state in range(len(pi)):
            log_alpha[t, state] = (
                logsumexp(log_alpha[t - 1] + log_a[:, state])
                + log_b[t, state]
            )
    log_beta = np.zeros_like(log_b)
    for t in range(len(X) - 2, -1, -1):
        for state in range(len(pi)):
            log_beta[t, state] = logsumexp(
                log_a[state, :] + log_b[t + 1] + log_beta[t + 1]
            )
    log_gamma = log_alpha + log_beta
    return np.exp(
        log_gamma - logsumexp(log_gamma, axis=1, keepdims=True)
    )


def _weighted_regime_moments(asset_returns, probs, shrink=0.15):
    """Soft-assignment regime means and diagonally shrunk covariances."""
    n_states = probs.shape[1]
    n_assets = asset_returns.shape[1]
    means = np.empty((n_states, n_assets))
    covs = np.empty((n_states, n_assets, n_assets))
    for k in range(n_states):
        wk = probs[:, k]
        mass = float(wk.sum())
        if not np.isfinite(mass) or mass < 1e-8:
            raise RuntimeError(f"HMM regime {k} has insufficient posterior mass.")
        mu = (asset_returns * wk[:, None]).sum(axis=0) / mass
        diff = asset_returns - mu
        cov = (diff * wk[:, None]).T @ diff / mass
        cov = (1.0 - shrink) * cov + shrink * np.diag(np.diag(cov))
        means[k] = mu
        covs[k] = cov
    return means, covs


def _blend_regime_moments(means, covs, probabilities):
    """First two moments of the Gaussian mixture over latent regimes."""
    mu = np.einsum("k,kn->n", probabilities, means)
    second = np.einsum("k,kij->ij", probabilities,
                       covs + means[:, :, None] * means[:, None, :])
    cov = second - np.outer(mu, mu)
    cov = 0.5 * (cov + cov.T)
    return mu, cov


def _mean_variance_weights(mu, cov, risk_aversion=6.0, w_cap=0.70):
    """Solve the paper's long-only, fully-invested, capped MV problem."""
    n = len(mu)
    if n * w_cap < 1.0 - 1e-12:
        raise ValueError("w_cap is infeasible for the number of risky assets.")
    cov = 0.5 * (cov + cov.T) + 1e-8 * np.eye(n)

    def objective(w):
        return -(float(w @ mu) - 0.5 * risk_aversion * float(w @ cov @ w))

    result = minimize(
        objective, np.full(n, 1.0 / n), method="SLSQP",
        bounds=[(0.0, w_cap)] * n,
        constraints=[{"type": "eq", "fun": lambda w: float(w.sum() - 1.0)}],
        options={"maxiter": 300, "ftol": 1e-11},
    )
    if not result.success or not np.all(np.isfinite(result.x)):
        raise RuntimeError(f"Mean-variance optimizer failed: {result.message}")
    w = np.asarray(result.x, dtype=float)
    if abs(w.sum() - 1.0) > 1e-6 or w.min() < -1e-7 or w.max() > w_cap + 1e-6:
        raise RuntimeError("Mean-variance optimizer returned infeasible weights.")
    return np.clip(w, 0.0, w_cap)


def _fit_and_signal(train_features, train_returns, params):
    """Fit one HMM on training data and return causal current-state moments."""
    n_states = params["n_states"]
    mean = train_features.mean(axis=0)
    std = train_features.std(axis=0, ddof=0)
    if not np.all(np.isfinite(std)) or np.any(std <= 1e-12):
        raise RuntimeError("Invalid feature scale in HMM training window.")
    z = (train_features - mean) / std

    # The reference implementation fits hmmlearn.GaussianHMM directly:
    # one full-covariance EM fit, n_iter=300, tol=1e-4, random_state=seed.
    # The shared library EM uses different initialization/restarts and update
    # details; on this paper's data that changes the inferred regimes materially.
    # Keep this dependency local to the research sandbox rather than changing
    # the production HMM engine used by other strategies.
    try:
        from hmmlearn.hmm import GaussianHMM
    except ImportError as exc:
        raise ImportError(
            "Exact Yeh-paper reproduction requires hmmlearn; install it with "
            "'pip install hmmlearn'. This sandbox intentionally uses the "
            "authors' estimator rather than the shared EM fitter."
        ) from exc

    model = GaussianHMM(
        n_components=n_states,
        covariance_type="full",
        n_iter=300,
        tol=1e-4,
        random_state=int(params["seed"]),
    )
    model.fit(z)
    # Match the author's stable state ordering exactly.
    order = np.argsort(model.means_[:, 0])
    pi = model.startprob_[order].copy()
    trans = model.transmat_[np.ix_(order, order)].copy()
    hmm_means = model.means_[order].copy()
    hmm_covs = model.covars_[order].copy()
    smoothed = _yeh_smoothed_probs(z, pi, trans, hmm_means, hmm_covs)
    hmm_params = {"pi": pi, "A": trans, "means": hmm_means, "covs": hmm_covs}

    regime_means, regime_covs = _weighted_regime_moments(
        train_returns, smoothed, shrink=params["cov_shrink"]
    )
    filtered = _yeh_forward_filter(z, pi, trans, hmm_means, hmm_covs)
    current_p = filtered[-1]
    mu, cov = _blend_regime_moments(regime_means, regime_covs, current_p)
    return mu, cov, current_p, hmm_params, (mean, std), regime_means, regime_covs


def _build_daily_execution(prices, macro, monthly_targets, cost_bps=10.0):
    """Expand monthly targets into buy-and-hold daily weights and rebalance fees.

    B[t] is the close-t allocation. Between monthly signals, weights drift
    with realized daily relatives rather than being reset to constant targets.
    Fees are charged on the first return interval after each rebalance, matching
    the author's monthly turnover-cost timing.
    """
    cols = ["SPY", "TLT", "GLD", "_CASH"]
    daily_index = prices.index[prices.index >= monthly_targets.index[0]]
    if len(daily_index) < 2:
        raise ValueError("Need at least two daily observations after first signal.")

    asset_x = prices[["SPY", "TLT", "GLD"]].pct_change(fill_method=None).add(1.0)
    annual_cash_yield = (
        macro["^IRX"].reindex(prices.index).ffill().shift(1) / 100.0
    )
    cash_x = (1.0 + annual_cash_yield).clip(lower=0.0) ** (1.0 / 252.0)
    cash_x.iloc[0] = 1.0
    cash_x = cash_x.fillna(1.0)

    X = asset_x.copy()
    X["_CASH"] = cash_x
    X = X.reindex(daily_index).replace([np.inf, -np.inf], np.nan)
    X.iloc[0] = 1.0
    X = X[cols]
    if X.isna().any().any():
        raise RuntimeError("Non-finite price relatives in Yeh HMM execution panel.")

    targets = monthly_targets.reindex(columns=cols)
    B = pd.DataFrame(index=daily_index, columns=cols, dtype=float)
    fees = pd.DataFrame(0.0, index=daily_index, columns=cols)
    B.iloc[0] = targets.iloc[0].to_numpy(dtype=float)

    # Initial deployment from cash: turnover is sum(abs(target)) == 1.
    fees.iloc[1] = B.iloc[0].abs() * (float(cost_bps) / 10000.0)

    for i in range(1, len(daily_index)):
        date = daily_index[i]
        previous = B.iloc[i - 1].to_numpy(dtype=float)
        relatives = X.iloc[i].to_numpy(dtype=float)
        grown = previous * relatives
        total = float(grown.sum())
        if not np.isfinite(total) or total <= 0.0:
            raise RuntimeError(f"Invalid portfolio value while drifting weights on {date}.")
        drifted = grown / total

        if date in targets.index:
            desired = targets.loc[date].to_numpy(dtype=float)
            turnover_by_asset = np.abs(desired - drifted)
            B.iloc[i] = desired
            # Trade at today's close; charge the cost on the next held interval.
            if i + 1 < len(daily_index):
                fees.iloc[i + 1] += turnover_by_asset * (float(cost_bps) / 10000.0)
        else:
            B.iloc[i] = drifted

    if not np.allclose(B.sum(axis=1).to_numpy(dtype=float), 1.0, atol=1e-8):
        raise RuntimeError("Daily drifted portfolio weights do not sum to one.")
    return X, B, fees


class YehHMMTactical(Algo):
    """Monthly HMM-regime conditional mean-variance allocation (Yeh 2026)."""

    PRICE_TYPE = "absolute"

    @classmethod
    def from_registry(cls, mode="yeh_hmm_mv", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown YehHMMTactical mode: {mode}")
        cfg = MODE_REGISTRY[mode].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        cfg["params"] = cfg["params"].copy()
        cfg.update(kwargs)
        if "params" in kwargs:
            cfg["params"] = {**MODE_REGISTRY[mode]["params"], **kwargs["params"]}
        return cls(mode=mode, config=cfg, **cfg)

    def __init__(self, mode="yeh_hmm_mv", tickers=None, params=None,
                 config=None, **kwargs):
        super().__init__(**kwargs)
        cfg = dict(config or {})
        self.mode = mode
        self.tickers = dict(tickers or cfg.get("tickers", {}))
        self.params = dict(params or cfg.get("params", {}))
        if not self.tickers or not self.params:
            raise ValueError("YehHMMTactical requires registry tickers and params.")
        self.assets = [self.tickers[k] for k in ("spy", "tlt", "gld")]
        self.macro = [self.tickers[k] for k in ("vix", "tnx", "irx")]

    def run(self, S, n_jobs=1, **kwargs):
        required = self.assets + self.macro
        missing = [c for c in required if c not in S.columns]
        if missing:
            raise ValueError(f"Yeh HMM input panel is missing columns: {missing}")

        panel = S[required].copy().sort_index()
        panel = panel[~panel.index.duplicated(keep="last")]
        if not isinstance(panel.index, pd.DatetimeIndex):
            raise TypeError("Yeh HMM requires a DatetimeIndex.")
        panel = panel.apply(pd.to_numeric, errors="coerce")

        # Keep the price and macro panels separate. The author's snapshot has
        # six missing ^TNX/^IRX observations; dropping complete rows would
        # incorrectly delete otherwise valid SPY observations and alter
        # within-month realised volatility. Monthly macro aggregation uses
        # the last available observation in each month (as pandas last()
        # does in the reference implementation).
        prices = panel[self.assets].dropna(how="any").rename(columns={
            self.tickers["spy"]: "SPY",
            self.tickers["tlt"]: "TLT",
            self.tickers["gld"]: "GLD",
        })
        macro = panel[self.macro].rename(columns={
            self.tickers["vix"]: "^VIX",
            self.tickers["tnx"]: "^TNX",
            self.tickers["irx"]: "^IRX",
        })
        if len(prices) < 252:
            raise ValueError(f"Yeh HMM needs at least 252 complete asset-price rows; got {len(prices)}.")
        if (prices <= 0).any().any():
            raise ValueError("Asset prices must be strictly positive.")

        monthly_returns, features, _ = _monthly_inputs(prices, macro)
        init_window = int(self.params["init_window"])
        refit_freq = int(self.params["refit_freq"])
        if len(features) <= init_window:
            raise ValueError(
                f"Yeh HMM needs more than {init_window} monthly observations; got {len(features)}."
            )

        monthly_targets = []
        signal_dates = []
        fit_cache = None
        for h in range(init_window, len(features)):
            if fit_cache is None or (h - init_window) % refit_freq == 0:
                mu, cov, p, hmm_params, scaler, regime_means, regime_covs = _fit_and_signal(
                    features.iloc[:h].to_numpy(dtype=float),
                    monthly_returns.iloc[:h].to_numpy(dtype=float),
                    self.params,
                )
                fit_cache = (hmm_params, scaler, regime_means, regime_covs)
            else:
                hmm_params, (fmean, fstd), regime_means, regime_covs = fit_cache
                z_train = (features.iloc[:h].to_numpy(dtype=float) - fmean) / fstd
                p = _yeh_forward_filter(
                    z_train, hmm_params["pi"], hmm_params["A"],
                    hmm_params["means"], hmm_params["covs"],
                )[-1]
                mu, cov = _blend_regime_moments(regime_means, regime_covs, p)
            risky = _mean_variance_weights(
                mu, cov,
                risk_aversion=float(self.params["risk_aversion"]),
                w_cap=float(self.params["w_cap"]),
            )
            port_var = max(float(risky @ cov @ risky), 0.0)
            port_vol = np.sqrt(12.0 * port_var)
            scale = 1.0 if port_vol <= 1e-12 else min(
                1.0, float(self.params["target_vol"]) / port_vol
            )
            weights = np.r_[scale * risky, 1.0 - scale]
            monthly_targets.append(weights)
            signal_dates.append(features.index[h - 1])

        target = pd.DataFrame(
            monthly_targets, index=pd.DatetimeIndex(signal_dates),
            columns=["SPY", "TLT", "GLD", "_CASH"],
        )
        span = int(self.params["smooth_span"])
        if span > 1:
            target = target.ewm(span=span, adjust=True).mean()
            target = target.div(target.sum(axis=1), axis=0)

        self._last_monthly_targets = target.copy()
        X, B, manual_fees = _build_daily_execution(
            prices, macro, target, cost_bps=float(self.params["cost_bps"])
        )

        # The framework's scalar fee would charge daily turnover because B
        # contains daily drifted weights. Disable that generic fee and apply
        # explicit 10bp costs only on actual monthly target changes.
        result = AlgoResult(X, B, initial_wealth=1.0)
        result.fee = 0.0
        result.fees = manual_fees
        result.asset_r = result.asset_r - manual_fees
        result.r = np.maximum(result.r - manual_fees.sum(axis=1), 1e-10)
        result.r_log = np.log(result.r)
        self._last_result = result
        return result



def _download_yahoo_panel(start="2004-11-18", end=None):
    """Download the six required Yahoo series for a standalone run."""
    try:
        import yfinance as yf
    except ImportError as exc:
        raise ImportError(
            "Standalone mode requires yfinance. Install it with: pip install yfinance"
        ) from exc

    tickers = ["SPY", "TLT", "GLD", "^VIX", "^TNX", "^IRX"]
    raw = yf.download(
        tickers, start=start, end=end, auto_adjust=True,
        progress=False, group_by="column", threads=True,
    )
    if raw.empty:
        raise RuntimeError("Yahoo Finance returned no data for the requested dates.")

    if isinstance(raw.columns, pd.MultiIndex):
        if "Close" in raw.columns.get_level_values(0):
            panel = raw["Close"].copy()
        elif "Close" in raw.columns.get_level_values(1):
            panel = raw.xs("Close", axis=1, level=1).copy()
        else:
            raise RuntimeError("Yahoo response has no Close price field.")
    else:
        panel = raw[["Close"]].rename(columns={"Close": tickers[0]})

    missing = [ticker for ticker in tickers if ticker not in panel.columns]
    if missing:
        raise RuntimeError(
            f"Yahoo Finance did not return required series {missing}. "
            "Check ticker availability or download the author CSV files manually."
        )
    return panel[tickers].sort_index().dropna(how="any")



def _load_author_snapshot():
    """Load the exact upstream CSV snapshots pinned to the author's commit."""
    base = (
        "https://raw.githubusercontent.com/cookfishbro/"
        "regime-switching-allocation/eef9180c96705df65bfc1bf2dcef255eeb577317/data"
    )
    prices = pd.read_csv(f"{base}/prices.csv", parse_dates=["Date"], index_col="Date")
    macro = pd.read_csv(f"{base}/macro.csv", parse_dates=["Date"], index_col="Date")
    return prices, macro


def _monthly_performance(daily_returns, monthly_rf):
    """Paper-style monthly statistics from compounded daily strategy returns."""
    # AlgoResult keeps a synthetic flat row on the first signal date; the
    # first investable return is the following trading day (the next month).
    daily_returns = daily_returns.iloc[1:]
    monthly = (1.0 + daily_returns).resample("ME").prod() - 1.0
    idx = monthly.index.intersection(monthly_rf.dropna().index)
    monthly, rf = monthly.loc[idx], monthly_rf.loc[idx]
    excess = monthly - rf
    wealth = (1.0 + monthly).cumprod()
    dd = wealth / wealth.cummax() - 1.0
    downside = excess[excess < 0.0]
    ann_return = float((1.0 + monthly).prod() ** (12.0 / len(monthly)) - 1.0)
    return {
        "months": int(len(monthly)),
        "annual_return": ann_return,
        "annual_vol": float(monthly.std(ddof=1) * np.sqrt(12.0)),
        "sharpe": float(np.sqrt(12.0) * excess.mean() / excess.std(ddof=1)),
        "sortino": float(np.sqrt(12.0) * excess.mean() / downside.std(ddof=1)),
        "max_drawdown": float(dd.min()),
        "calmar": float(ann_return / abs(dd.min())),
    }


def main():
    """Run a standalone backtest; edit the constants below to change settings.

    No command-line arguments or interactive prompts are required.
    """
    # Reproducibility settings. Default to the author's exact committed
    # snapshot, not refreshed Yahoo data. Set DATA_SOURCE="yahoo" only when
    # intentionally testing refreshed prices and macro series.
    DATA_SOURCE = "author_snapshot"  # "author_snapshot" or "yahoo"
    START_DATE = "2004-11-18"
    END_DATE = None
    OUTPUT_CSV = None  # e.g. "results/yeh_hmm_author_snapshot.csv"

    if DATA_SOURCE == "author_snapshot":
        prices, macro = _load_author_snapshot()
        panel = prices.join(macro, how="outer").sort_index()
    elif DATA_SOURCE == "yahoo":
        panel = _download_yahoo_panel(start=START_DATE, end=END_DATE)
        macro = panel[["^VIX", "^TNX", "^IRX"]]
    else:
        raise ValueError("DATA_SOURCE must be 'author_snapshot' or 'yahoo'.")

    strategy = YehHMMTactical.from_registry("yeh_hmm_mv")
    result = strategy.run(panel)

    daily_returns = result.r.dropna() - 1.0  # gross wealth relatives -> simple returns
    if daily_returns.empty:
        raise RuntimeError("Backtest produced no daily returns.")

    equity = result.r.cumprod() * result.initial_wealth
    equity = equity.replace([np.inf, -np.inf], np.nan).dropna()
    years = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = (equity.iloc[-1] / result.initial_wealth) ** (1.0 / years) - 1.0 if years > 0 else np.nan
    annual_vol = daily_returns.std(ddof=1) * np.sqrt(252.0)
    sharpe = (
        daily_returns.mean() / daily_returns.std(ddof=1) * np.sqrt(252.0)
        if daily_returns.std(ddof=1) > 0 else np.nan
    )
    drawdown = equity / equity.cummax() - 1.0

    print("\\nYeh HMM Tactical Allocation — standalone run")
    print(f"Data:          {panel.index[0].date()} to {panel.index[-1].date()}")
    print(f"Observations:  {len(panel):,} daily rows")
    print(f"Final wealth:  {equity.iloc[-1]:.4f}x")
    print(f"CAGR:          {cagr:.2%}")
    print(f"Annual vol:    {annual_vol:.2%}")
    print(f"Sharpe:        {sharpe:.3f}")
    print(f"Max drawdown:  {drawdown.min():.2%}")
    print(f"Monthly target dates: {len(strategy._last_monthly_targets):,}")

    # Same monthly frequency and risk-free convention as the paper. This
    # compounds our framework's daily returns; its HMM engine and fee timing
    # still differ from the author's original monthly/hmmlearn implementation.
    monthly_rf = macro["^IRX"].resample("ME").last() / 100.0 / 12.0
    paper_style = _monthly_performance(daily_returns, monthly_rf)
    print("\\nMonthly-frequency comparison (our daily run aggregated to months):")
    for key, value in paper_style.items():
        print(f"  {key:16s} {value:.4f}" if isinstance(value, float)
              else f"  {key:16s} {value}")

    print("\\nAuthor's published monthly OOS reference (Dec 2007-Jun 2026, 223 months):")
    print("  Regime-HMM: 7.9% return | 10.0% vol | 0.68 Sharpe | "
          "1.11 Sortino | -18.6% MDD | 0.42 Calmar")
    print("  60/40: 8.2% | 10.6% | 0.66 | 0.84 | -27.7% | 0.29")
    print("  Equal-weight: 8.2% | 10.0% | 0.71 | 1.04 | -21.2% | 0.39")
    print("  Risk parity: 8.9% | 9.8% | 0.78 | 1.22 | -23.1% | 0.39")
    print("  SPY buy/hold: 11.0% | 15.7% | 0.66 | 0.91 | -48.2% | 0.23")

    if OUTPUT_CSV:
        output = pd.DataFrame({
            "equity": equity,
            "daily_return": result.r.reindex(equity.index) - 1.0,
        }).join(result.B.add_prefix("weight_"))
        output.to_csv(OUTPUT_CSV, index_label="Date")
        print(f"Saved daily equity/weights to: {OUTPUT_CSV}")

    return result

if __name__ == "__main__":
    main()
