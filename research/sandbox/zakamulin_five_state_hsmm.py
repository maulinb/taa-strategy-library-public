#!/usr/bin/env python3
"""Zakamulin (2020/2023), SSRN 3678004: five-state Poisson HSMM timing.

The accessible 2020 preprint presents qualitative allocation implications.
The 2023 published abstract confirms an OOS five-state asset-allocation
strategy benchmarked against a two-state model and buy-and-hold, but the exact
2023 portfolio weights are not visible in the accessible preprint or publisher
preview. This module builds a causal allocation adaptation, not an exact
reproduction of that published rule. It uses a five-state Gaussian explicit-
duration HSMM with Poisson dwell times, expanding annual refits, and forward-
filtered probabilities. It never uses a smoothed/Viterbi state at the trading date.

Research reconstruction, not an exact replication:
- The paper estimates by maximum likelihood using R package hsmm. Here a
  deterministic Gaussian-mixture initialization plus segmental hard-EM is
  used because the R package is not part of this Python repository.
- The paper's regime sample is Jan-1957 to May-2020. Shiller monthly S&P
  price/dividend data are used as a transparent proxy; price returns drive
  the HSMM and dividend-inclusive total returns drive market accounting.
  Cash is a zero-return placeholder because Shiller's Rate is not a T-bill.
- The paper's full-sample state parameters are not reused. Parameters are
  re-estimated on expanding history once per year; filtered probabilities
  are updated each month.
- The allocation modes below are explicitly labeled adaptations pending
  access to the exact 2023 published allocation details.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import gammaln
from scipy.stats import poisson
from sklearn.mixture import GaussianMixture

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult

ROOT = Path(__file__).resolve().parents[2]
DATA_PATH = ROOT / "data" / "shiller_sp500_price_monthly.csv"
TRAIN_START = "1957-01-01"
OOS_START = "1985-01-31"
OOS_END = "2026-12-31"
N_STATES = 5
MAX_DURATION = 48
MIN_TRAIN_MONTHS = 240
REFIT_MONTH = 1

# Paper state economics are useful as qualitative labels, not fixed model
# parameters: annualized mean/std/duration (percent, percent, months).
PAPER_STATE_BENCHMARKS = {
    "low_vol_bull": (16.05, 6.62, 16.53),
    "regular_bear": (-3.19, 12.88, 16.39),
    "bubble": (26.05, 12.38, 9.82),
    "crash_correction": (-25.18, 25.29, 3.37),
    "high_vol_bull": (18.45, 13.34, 17.24),
}

MODE_REGISTRY = {
    "zakamulin_3678004_bull_crash": "Bull states plus crash/correction dip-buy exposure",
    "zakamulin_3678004_bull_only": "Bull-state posterior exposure; cash in both bear states",
    "zakamulin_3678004_regular_bear_filter": "Cash only in regular bear state; buy crash/correction",
    "zakamulin_3678004_two_state": "Two-state Poisson HSMM bull-probability benchmark",
    "zakamulin_3678004_buy_hold": "Buy and hold",
}


def _log_duration_pmf(duration: int, lam: float) -> float:
    """Zero-truncated Poisson log probability for positive duration."""
    if duration < 1:
        return -np.inf
    return (
        duration * np.log(lam)
        - lam
        - gammaln(duration + 1.0)
        - np.log1p(-np.exp(-lam))
    )


def _segmental_viterbi(
    x: np.ndarray,
    means: np.ndarray,
    sigmas: np.ndarray,
    lambdas: np.ndarray,
    transition: np.ndarray,
    max_duration: int = MAX_DURATION,
) -> np.ndarray:
    """Most likely explicit-duration state path, with no self transitions."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    k = len(means)
    if n == 0:
        return np.empty(0, dtype=int)
    sigmas = np.maximum(sigmas, 1e-4)
    log_emission = (
        -0.5 * np.log(2.0 * np.pi)
        - np.log(sigmas)[None, :]
        - 0.5 * ((x[:, None] - means[None, :]) / sigmas[None, :]) ** 2
    )
    prefix = np.vstack([np.zeros(k), np.cumsum(log_emission, axis=0)])
    dp = np.full((n, k), -np.inf)
    back_state = np.full((n, k), -1, dtype=int)
    back_duration = np.ones((n, k), dtype=int)
    log_transition = np.where(transition > 0.0, np.log(np.maximum(transition, 1e-300)), -np.inf)
    initial = np.full(k, -np.log(k))

    for end in range(n):
        max_d = min(max_duration, end + 1)
        for state in range(k):
            best_score = -np.inf
            best_prev = -1
            best_d = 1
            for duration in range(1, max_d + 1):
                start = end - duration + 1
                emission_score = prefix[end + 1, state] - prefix[start, state]
                duration_score = _log_duration_pmf(duration, lambdas[state])
                if start == 0:
                    score = initial[state] + duration_score + emission_score
                    prev_state = -1
                else:
                    prev_scores = dp[start - 1] + log_transition[:, state]
                    prev_state = int(np.argmax(prev_scores))
                    score = (
                        prev_scores[prev_state]
                        + duration_score
                        + emission_score
                    )
                if score > best_score:
                    best_score = score
                    best_prev = prev_state
                    best_d = duration
            dp[end, state] = best_score
            back_state[end, state] = best_prev
            back_duration[end, state] = best_d

    state = int(np.argmax(dp[-1]))
    path = np.empty(n, dtype=int)
    end = n - 1
    while end >= 0:
        duration = int(back_duration[end, state])
        start = end - duration + 1
        path[start : end + 1] = state
        prev_state = int(back_state[end, state])
        end = start - 1
        if end >= 0:
            if prev_state < 0:
                raise RuntimeError("Invalid HSMM backpointer before sample start.")
            state = prev_state
    return path


def _runs(path: np.ndarray) -> list[tuple[int, int, int]]:
    """Return (state, start, inclusive_end) contiguous segments."""
    if len(path) == 0:
        return []
    starts = np.r_[0, np.flatnonzero(path[1:] != path[:-1]) + 1]
    ends = np.r_[starts[1:] - 1, len(path) - 1]
    return [(int(path[s]), int(s), int(e)) for s, e in zip(starts, ends, strict=True)]


def _initialize_gaussian_mixture(x: np.ndarray, n_states: int, seed: int):
    model = GaussianMixture(
        n_components=n_states,
        covariance_type="diag",
        n_init=4,
        max_iter=300,
        reg_covar=1e-7,
        random_state=seed,
    )
    model.fit(x.reshape(-1, 1))
    means = model.means_.ravel()
    sigmas = np.sqrt(np.maximum(model.covariances_.ravel(), 1e-7))
    order = np.argsort(means)
    means, sigmas = means[order], sigmas[order]
    # Convert original mixture component IDs to the sorted-mean state IDs.
    inverse_order = np.argsort(order)
    labels = inverse_order[model.predict(x.reshape(-1, 1))]
    return labels, means, sigmas


def fit_poisson_hsmm(
    returns: pd.Series | np.ndarray,
    n_states: int = N_STATES,
    max_iter: int = 12,
    max_duration: int = MAX_DURATION,
    seed: int = 3678004,
) -> dict:
    """Fit Gaussian emissions and Poisson durations by deterministic hard-EM.

    The transition matrix has a zero diagonal, as required by an HSMM.
    State-duration parameters are means of decoded run lengths.
    """
    x = np.asarray(returns, dtype=float)
    x = x[np.isfinite(x)]
    if len(x) < max(60, n_states * 12):
        raise ValueError("Insufficient observations for the requested HSMM.")
    labels, means, sigmas = _initialize_gaussian_mixture(x, n_states, seed)
    runs = _runs(labels)
    lambdas = np.full(n_states, 12.0)
    transition = np.ones((n_states, n_states), dtype=float)
    np.fill_diagonal(transition, 0.0)
    for state in range(n_states):
        durations = [e - s + 1 for st, s, e in runs if st == state]
        if durations:
            lambdas[state] = float(np.mean(durations))
    for (left, _, _), (right, _, _) in zip(runs[:-1], runs[1:], strict=True):
        transition[left, right] += 1.0
    transition /= transition.sum(axis=1, keepdims=True)

    previous_path = None
    for _ in range(max_iter):
        path = _segmental_viterbi(
            x, means, sigmas, lambdas, transition, max_duration=max_duration
        )
        runs = _runs(path)
        for state in range(n_states):
            sample = x[path == state]
            if len(sample) >= 3:
                means[state] = float(sample.mean())
                sigmas[state] = max(float(sample.std(ddof=0)), 0.002)
            durations = [e - s + 1 for st, s, e in runs if st == state]
            if durations:
                lambdas[state] = float(np.clip(np.mean(durations), 2.0, 36.0))
        counts = np.ones((n_states, n_states), dtype=float)
        np.fill_diagonal(counts, 0.0)
        for (left, _, _), (right, _, _) in zip(runs[:-1], runs[1:], strict=True):
            counts[left, right] += 1.0
        transition = counts / counts.sum(axis=1, keepdims=True)
        if previous_path is not None and np.array_equal(path, previous_path):
            break
        previous_path = path.copy()

    path = _segmental_viterbi(
        x, means, sigmas, lambdas, transition, max_duration=max_duration
    )
    return {
        "means": means.copy(),
        "sigmas": sigmas.copy(),
        "lambdas": lambdas.copy(),
        "transition": transition.copy(),
        "path": path,
        "runs": _runs(path),
        "loglik_viterbi": _segmental_viterbi_score(
            x, means, sigmas, lambdas, transition, max_duration
        ),
    }


def _segmental_viterbi_score(x, means, sigmas, lambdas, transition, max_duration):
    """Return best terminal segment score (diagnostic, not marginal likelihood)."""
    n, k = len(x), len(means)
    loge = -0.5 * np.log(2 * np.pi) - np.log(sigmas)[None, :] - 0.5 * (
        (x[:, None] - means[None, :]) / sigmas[None, :]
    ) ** 2
    prefix = np.vstack([np.zeros(k), np.cumsum(loge, axis=0)])
    dp = np.full((n, k), -np.inf)
    lt = np.where(transition > 0.0, np.log(np.maximum(transition, 1e-300)), -np.inf)
    for end in range(n):
        for state in range(k):
            for d in range(1, min(max_duration, end + 1) + 1):
                start = end - d + 1
                emission = prefix[end + 1, state] - prefix[start, state]
                dur = _log_duration_pmf(d, lambdas[state])
                if start == 0:
                    candidate = -np.log(k) + dur + emission
                else:
                    candidate = np.max(dp[start - 1] + lt[:, state]) + dur + emission
                dp[end, state] = max(dp[end, state], candidate)
    return float(np.max(dp[-1]))


def filter_poisson_hsmm(x: np.ndarray, model: dict, max_duration: int = MAX_DURATION) -> np.ndarray:
    """Causal filtered probabilities P(state_t | observations through t).

    State-age expansion uses the Poisson duration hazard. No backward
    smoothing, future observations, or Viterbi decoding is used.
    """
    values = np.asarray(x, dtype=float)
    means = np.asarray(model["means"], dtype=float)
    sigmas = np.maximum(np.asarray(model["sigmas"], dtype=float), 1e-4)
    lambdas = np.asarray(model["lambdas"], dtype=float)
    transition = np.asarray(model["transition"], dtype=float)
    k = len(means)
    age_prob = np.zeros((k, max_duration), dtype=float)
    emission = np.exp(
        -0.5 * ((values[0] - means) / sigmas) ** 2
    ) / (np.sqrt(2 * np.pi) * sigmas)
    age_prob[:, 0] = emission / k
    age_prob /= age_prob.sum()
    out = np.zeros((len(values), k), dtype=float)
    out[0] = age_prob.sum(axis=1)

    for t in range(1, len(values)):
        nxt = np.zeros_like(age_prob)
        for state in range(k):
            for age0 in range(max_duration):
                mass = age_prob[state, age0]
                if mass <= 0.0:
                    continue
                age = age0 + 1
                survival = max(float(poisson.sf(age - 1, lambdas[state])), 1e-300)
                hazard = float(poisson.pmf(age, lambdas[state]) / survival)
                if age >= max_duration:
                    hazard = 1.0
                hazard = float(np.clip(hazard, 0.0, 1.0))
                nxt[state, min(age, max_duration - 1)] += mass * (1.0 - hazard)
                if hazard > 0.0:
                    nxt[:, 0] += mass * hazard * transition[state]
        emission = np.exp(
            -0.5 * ((values[t] - means) / sigmas) ** 2
        ) / (np.sqrt(2 * np.pi) * sigmas)
        nxt *= emission[:, None]
        total = float(nxt.sum())
        if not np.isfinite(total) or total <= 0.0:
            nxt[:] = 0.0
            nxt[:, 0] = 1.0 / k
        else:
            nxt /= total
        age_prob = nxt
        out[t] = age_prob.sum(axis=1)
    return out


def map_five_state_roles(model: dict) -> dict[str, int]:
    """Map fitted latent labels to the paper's five economic state roles."""
    means = np.asarray(model["means"])
    sigmas = np.asarray(model["sigmas"])
    order = list(np.argsort(means))
    crash = order[0]
    bear = order[1]
    bubble = order[-1]
    bull_remaining = [s for s in order if s not in {crash, bear, bubble}]
    bull_remaining.sort(key=lambda s: sigmas[s])
    if len(bull_remaining) != 2:
        raise ValueError("Five-state role mapping requires exactly five latent states.")
    return {
        "crash_correction": int(crash),
        "regular_bear": int(bear),
        "bubble": int(bubble),
        "low_vol_bull": int(bull_remaining[0]),
        "high_vol_bull": int(bull_remaining[1]),
    }



def map_two_state_roles(model: dict) -> dict[str, int]:
    """Map two latent states to bear (lower mean) and bull (higher mean)."""
    order = np.argsort(np.asarray(model["means"]))
    return {"regular_bear": int(order[0]), "bull": int(order[-1])}


def state_correct_decoding_pct(returns: np.ndarray, model: dict) -> float:
    """Paper's in-sample segment-sign diagnostic; never used as a live signal."""
    x = np.asarray(returns, dtype=float)
    runs = model["runs"]
    if not runs:
        return float("nan")
    correct = 0
    for state, start, end in runs:
        segment_sign = np.sign(np.sum(x[start : end + 1]))
        state_sign = np.sign(model["means"][state])
        correct += int(segment_sign == state_sign)
    return 100.0 * correct / len(runs)


def build_decision_weights(
    returns: pd.Series,
    mode: str,
    initial_train_end: str = "1984-12-31",
    min_train_months: int = MIN_TRAIN_MONTHS,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Annual expanding refit, monthly causal HSMM filtering, next-month weights."""
    if mode not in MODE_REGISTRY:
        raise ValueError(f"Unknown mode: {mode}")
    r = pd.to_numeric(returns, errors="coerce").dropna().sort_index()
    weights = pd.DataFrame(index=r.index, columns=["MARKET", "CASH"], dtype=float)
    diagnostics = pd.DataFrame(
        index=r.index,
        columns=[
            "p_low_vol_bull", "p_regular_bear", "p_bubble",
            "p_crash_correction", "p_high_vol_bull",
            "selected_market_exposure", "training_end", "correct_decoding_pct",
        ],
    )
    if mode == "zakamulin_3678004_buy_hold":
        weights["MARKET"] = 1.0
        weights["CASH"] = 0.0
        return weights, diagnostics

    years = sorted(set(r.loc[r.index > pd.Timestamp(initial_train_end)].index.year))
    for year in years:
        train_end = pd.Timestamp(year=year - 1, month=12, day=31)
        train = r.loc[pd.Timestamp(TRAIN_START) : train_end]
        if len(train) < min_train_months:
            continue
        n_states = 2 if mode == "zakamulin_3678004_two_state" else N_STATES
        model = fit_poisson_hsmm(train.to_numpy(), n_states=n_states, seed=3678004 + year)
        roles = map_two_state_roles(model) if n_states == 2 else map_five_state_roles(model)
        history = r.loc[pd.Timestamp(TRAIN_START) : r.index[r.index.year == year][-1]]
        probs = filter_poisson_hsmm(history.to_numpy(), model)
        current_dates = history.index[history.index.year == year]
        p = probs[-len(current_dates) :]
        if n_states == 2:
            p_bear = p[:, roles["regular_bear"]]
            p_bull = p[:, roles["bull"]]
            p_bubble = np.zeros(len(p))
            p_crash = np.zeros(len(p))
            p_low_bull = p_bull
            p_high_bull = np.zeros(len(p))
        else:
            role_probs = {name: p[:, state] for name, state in roles.items()}
            p_bull = role_probs["low_vol_bull"] + role_probs["high_vol_bull"]
            p_bear = role_probs["regular_bear"]
            p_bubble = role_probs["bubble"]
            p_crash = role_probs["crash_correction"]
            p_low_bull = role_probs["low_vol_bull"]
            p_high_bull = role_probs["high_vol_bull"]

        if mode == "zakamulin_3678004_two_state":
            exposure = p_bull
        elif mode == "zakamulin_3678004_bull_only":
            exposure = p_bull + p_bubble
        elif mode == "zakamulin_3678004_regular_bear_filter":
            exposure = 1.0 - p_bear
        else:
            # Explicit adaptation: avoid ordinary bears, retain the paper's
            # "buy the dip" implication for short-lived crash/correction states.
            exposure = p_bull + 0.5 * p_bubble + p_crash
        exposure = np.clip(exposure, 0.0, 1.0)
        weights.loc[current_dates, "MARKET"] = exposure
        weights.loc[current_dates, "CASH"] = 1.0 - exposure
        diagnostics.loc[current_dates, "p_low_vol_bull"] = p_low_bull
        diagnostics.loc[current_dates, "p_regular_bear"] = p_bear
        diagnostics.loc[current_dates, "p_bubble"] = p_bubble
        diagnostics.loc[current_dates, "p_crash_correction"] = p_crash
        diagnostics.loc[current_dates, "p_high_vol_bull"] = p_high_bull
        diagnostics.loc[current_dates, "selected_market_exposure"] = exposure
        diagnostics.loc[current_dates, "training_end"] = train_end
        diagnostics.loc[current_dates, "correct_decoding_pct"] = state_correct_decoding_pct(
            train.to_numpy(), model
        )
    return weights, diagnostics


class ZakamulinFiveStateHSMM(Algo):
    """Causal monthly market-timing adaptation of Zakamulin SSRN 3678004."""

    SELF_LOADING = True
    PRICE_TYPE = "absolute"

    def __init__(self, mode: str = "zakamulin_3678004_bull_crash", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown mode: {mode}")
        self.mode = mode

    @staticmethod
    def load_monthly_inputs() -> tuple[pd.Series, pd.Series, pd.Series]:
        ensure_cache("shiller_sp500_price_monthly.csv")
        frame = pd.read_csv(DATA_PATH, parse_dates=["Date"]).set_index("Date").sort_index()
        if not {"P", "D"}.issubset(frame.columns):
            raise ValueError("Shiller monthly cache must contain P and D columns.")
        prices = pd.to_numeric(frame["P"], errors="coerce")
        dividends = pd.to_numeric(frame["D"], errors="coerce")
        log_returns = np.log(prices).diff()
        market_total = (prices + dividends / 12.0).div(prices.shift(1)) - 1.0
        # Use a zero-return cash proxy rather than mislabel Shiller's long-rate
        # column as a Treasury-bill return. Add a matched monthly T-bill series
        # before interpreting cash-relative performance.
        rf = pd.Series(0.0, index=frame.index, name="RF")
        common = log_returns.dropna().index.intersection(market_total.dropna().index)
        common = common[(common >= pd.Timestamp(TRAIN_START)) & (common <= pd.Timestamp(OOS_END))]
        log_returns = log_returns.loc[common].rename("SP500_price_log_return")
        market_total = market_total.loc[common].rename("SP500_total_return_proxy")
        rf = rf.reindex(common).rename("RF")
        return log_returns, market_total, rf

    def run_daily_direct(self, prices_daily=None):
        log_returns, market_total, rf = self.load_monthly_inputs()
        weights, diagnostics = build_decision_weights(log_returns, self.mode)
        relatives = pd.DataFrame(
            {"MARKET": 1.0 + market_total, "CASH": 1.0 + rf},
            index=log_returns.index,
        )
        result = AlgoResult(relatives, weights.reindex(relatives.index))
        result.mode = self.mode
        result.hsmm_diagnostics = diagnostics
        return result


def main():
    """Spyder-friendly runner for HSMM allocation adaptations and benchmarks."""
    from taa_common.metrics import monthly_stats_v2

    print("Zakamulin SSRN 3678004 — five-state Poisson HSMM, causal annual refits.")
    for mode, label in MODE_REGISTRY.items():
        algo = ZakamulinFiveStateHSMM(mode=mode)
        result = algo.run(pd.DataFrame(), log_progress=False)
        equity = result.equity.loc[result.equity.index >= pd.Timestamp(OOS_START)]
        stats = monthly_stats_v2(equity)
        held = result.B["MARKET"].shift(1).reindex(equity.index)
        diag = result.hsmm_diagnostics.reindex(equity.index)
        print(
            f"{label:58s} CAGR={stats['CAGR']:.2%} "
            f"Sharpe={stats['Sharpe']:.3f} MaxDD={stats['MaxDD']:.2%} "
            f"mean_exposure={held.mean():.1%} "
            f"mean_crash_prob={pd.to_numeric(diag['p_crash_correction']).mean():.1%}"
        )


if __name__ == "__main__":
    main()
