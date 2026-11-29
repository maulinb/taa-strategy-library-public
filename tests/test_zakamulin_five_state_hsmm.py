import numpy as np
import pandas as pd

from research.sandbox.zakamulin_five_state_hsmm import (
    _log_duration_pmf,
    _runs,
    build_decision_weights,
    filter_poisson_hsmm,
    fit_poisson_hsmm,
    map_five_state_roles,
    state_correct_decoding_pct,
)


def test_zero_truncated_poisson_duration_probabilities_are_finite():
    vals = np.array([_log_duration_pmf(d, 8.0) for d in range(1, 50)])
    assert np.isfinite(vals).all()
    assert np.isclose(np.exp(vals).sum(), 1.0, atol=1e-8)


def test_run_length_encoding_preserves_all_observations():
    path = np.array([0, 0, 1, 1, 1, 2, 0])
    runs = _runs(path)
    assert runs == [(0, 0, 1), (1, 2, 4), (2, 5, 5), (0, 6, 6)]
    assert sum(end - start + 1 for _, start, end in runs) == len(path)


def _synthetic_hsmm_sample(seed=7, n=600):
    rng = np.random.default_rng(seed)
    means = np.array([0.012, -0.003, 0.020, -0.035, 0.014])
    sigmas = np.array([0.012, 0.035, 0.025, 0.075, 0.045])
    durations = np.array([16, 16, 10, 3, 17])
    transition = np.array([
        [0, .84, .16, 0, 0],
        [.28, 0, .15, .56, 0],
        [0, 0, 0, 1, 0],
        [0, 0, .35, 0, .65],
        [.36, .64, 0, 0, 0],
    ], dtype=float)
    transition = transition / transition.sum(axis=1, keepdims=True)
    x = []
    state = 0
    while len(x) < n:
        duration = max(1, rng.poisson(durations[state]))
        x.extend(rng.normal(means[state], sigmas[state], duration))
        state = rng.choice(5, p=transition[state])
    return np.asarray(x[:n])


def test_hsmm_fit_and_forward_filter_are_probabilities_and_causal():
    x = _synthetic_hsmm_sample()
    model = fit_poisson_hsmm(x, n_states=5, max_iter=5, seed=11)
    probs = filter_poisson_hsmm(x, model)
    assert probs.shape == (len(x), 5)
    assert np.allclose(probs.sum(axis=1), 1.0)
    assert np.isfinite(probs).all()
    roles = map_five_state_roles(model)
    assert set(roles) == {
        "crash_correction", "regular_bear", "bubble",
        "low_vol_bull", "high_vol_bull",
    }
    assert len(set(roles.values())) == 5
    assert 0.0 <= state_correct_decoding_pct(x, model) <= 100.0
    assert np.allclose(np.diag(model["transition"]), 0.0)
    assert np.allclose(model["transition"].sum(axis=1), 1.0)


def test_forward_filter_does_not_change_past_when_future_changes():
    x = _synthetic_hsmm_sample(n=300)
    model = fit_poisson_hsmm(x[:250], n_states=5, max_iter=4, seed=19)
    original = filter_poisson_hsmm(x, model)
    altered_x = x.copy()
    altered_x[200:] += 0.15
    # Recompute on the altered series and confirm observations through t=199
    # have exactly the same filtered probabilities.
    assert np.allclose(original[:200], filter_poisson_hsmm(altered_x, model)[:200])


def test_allocation_variants_are_long_only_and_weights_sum_to_one():
    idx = pd.date_range("1980-01-31", periods=540, freq="ME")
    rng = np.random.default_rng(5)
    returns = pd.Series(rng.normal(0.006, 0.04, len(idx)), index=idx)
    for mode in (
        "zakamulin_3678004_bull_crash",
        "zakamulin_3678004_bull_only",
        "zakamulin_3678004_regular_bear_filter",
        "zakamulin_3678004_two_state",
    ):
        weights, _ = build_decision_weights(
            returns, mode, initial_train_end="1984-12-31", min_train_months=120
        )
        active = weights.dropna()
        assert (active.to_numpy() >= 0.0).all()
        assert (active.to_numpy() <= 1.0).all()
        assert np.allclose(active.sum(axis=1), 1.0)
