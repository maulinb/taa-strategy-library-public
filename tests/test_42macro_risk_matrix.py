#!/usr/bin/env python3
"""Synthetic validation for the independent Global Macro Risk Matrix proxy."""

import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from research.sandbox.sandbox_strategy_42macro_risk_matrix import (
    GlobalMacroRiskMatrixProxy,
    bayesian_regime_probabilities,
    update_confirmed_state,
)


def test_bayesian_regime_posterior_favors_matching_market_signals():
    states = {
        "VT": "BULLISH",
        "HYG": "BULLISH",
        "DBC": "BEARISH",
        "GLDM": "BULLISH",
        "TLT": "BULLISH",
        "UUP": "BEARISH",
        "BTC-USD": "BULLISH",
        "VIXY": "BEARISH",
    }
    posterior = bayesian_regime_probabilities(states)
    assert max(posterior, key=posterior.get) == "GOLDILOCKS"
    assert abs(sum(posterior.values()) - 1.0) < 1e-12
    assert posterior["GOLDILOCKS"] > posterior["REFLATION"]


def test_bayesian_regime_prior_is_uniform_without_usable_signals():
    posterior = bayesian_regime_probabilities({"VT": None, "HYG": "NEUTRAL"})
    assert all(abs(p - 0.25) < 1e-12 for p in posterior.values())


def test_bayesian_match_probability_is_validated():
    try:
        bayesian_regime_probabilities({"VT": "BULLISH"}, match_probability=0.5)
    except ValueError as exc:
        assert "between 0.5 and 1.0" in str(exc)
    else:
        raise AssertionError("Expected invalid likelihood to be rejected")


def test_risk_matrix_algo_outputs_fully_invested_weights_without_lookahead():
    index = pd.bdate_range("2023-01-02", periods=320)
    t = np.arange(len(index), dtype=float)

    def path(slope, phase=0.0):
        return 100.0 * np.exp(slope * t + 0.02 * np.sin(t / 7.0 + phase))

    prices = pd.DataFrame(
        {
            "VT": path(0.0005),
            "GLDM": path(0.0004, 1),
            "BTC-USD": path(0.0010, 2),
            "USFR": path(0.00003),
            "HYG": path(0.0004, 3),
            "DBC": path(-0.0003, 4),
            "TLT": path(0.0003, 5),
            "UUP": path(-0.0002, 6),
            "VIXY": path(-0.0004, 7),
        },
        index=index,
    )
    algo = GlobalMacroRiskMatrixProxy.from_registry(
        momentum_days=63, trend_days=100, volatility_days=63
    )
    result = algo.run(prices)
    assert result.B.index.equals(result.X.index)
    assert np.allclose(result.B.sum(axis=1), 1.0, atol=1e-10)
    assert (result.B.to_numpy() >= -1e-12).all()
    assert result.B.iloc[0]["USFR"] == 1.0
    assert result.B[["VT", "GLDM", "BTC-USD"]].sum(axis=1).max() > 0.0


def test_risk_matrix_past_weights_are_invariant_to_future_price_changes():
    index = pd.bdate_range("2023-01-02", periods=360)
    t = np.arange(len(index), dtype=float)

    def path(slope, phase=0.0):
        return 100.0 * np.exp(slope * t + 0.02 * np.sin(t / 7.0 + phase))

    prices = pd.DataFrame(
        {
            "VT": path(0.0005),
            "GLDM": path(0.0004, 1),
            "BTC-USD": path(0.0010, 2),
            "USFR": path(0.00003),
            "HYG": path(0.0004, 3),
            "DBC": path(-0.0003, 4),
            "TLT": path(0.0003, 5),
            "UUP": path(-0.0002, 6),
            "VIXY": path(-0.0004, 7),
        },
        index=index,
    )
    cutoff = index[280]
    altered = prices.copy()
    future = altered.index > cutoff
    altered.loc[future, :] *= np.array(
        [0.7, 1.3, 0.5, 1.0, 0.8, 1.2, 0.9, 1.1, 1.4]
    )
    kwargs = {"momentum_days": 63, "trend_days": 100, "volatility_days": 63}
    original_weights = GlobalMacroRiskMatrixProxy.from_registry(**kwargs).run(
        prices
    ).B
    altered_weights = GlobalMacroRiskMatrixProxy.from_registry(**kwargs).run(
        altered
    ).B
    pd.testing.assert_frame_equal(
        original_weights.loc[:cutoff], altered_weights.loc[:cutoff]
    )


def test_state_confirmation_requires_consecutive_identical_states():
    candidates, counts, confirmed = {}, {}, {}
    sequence = ["BULLISH", "BEARISH", "BULLISH", "BULLISH", "BULLISH"]
    outputs = [
        update_confirmed_state(
            "VT", state, candidates, counts, confirmed, confirmation_days=3
        )
        for state in sequence
    ]
    assert outputs == [None, None, None, None, "BULLISH"]


def test_state_confirmation_holds_last_confirmed_state_through_missing_signal():
    candidates, counts, confirmed = {}, {}, {}
    for state in ["BULLISH", "BULLISH"]:
        update_confirmed_state(
            "VT", state, candidates, counts, confirmed, confirmation_days=2
        )
    assert (
        update_confirmed_state(
            "VT", None, candidates, counts, confirmed, confirmation_days=2
        )
        == "BULLISH"
    )
    assert (
        update_confirmed_state(
            "VT", "BEARISH", candidates, counts, confirmed, confirmation_days=2
        )
        == "BULLISH"
    )
    assert (
        update_confirmed_state(
            "VT", "BEARISH", candidates, counts, confirmed, confirmation_days=2
        )
        == "BEARISH"
    )


def test_state_confirmation_rejects_zero_days():
    try:
        update_confirmed_state("VT", "BULLISH", {}, {}, {}, confirmation_days=0)
    except ValueError as exc:
        assert "at least 1" in str(exc)
    else:
        raise AssertionError("Expected invalid confirmation period to be rejected")


def test_missing_observation_breaks_pending_confirmation_streak():
    candidates, counts, confirmed = {}, {}, {}
    update_confirmed_state(
        "VT", "BULLISH", candidates, counts, confirmed, confirmation_days=2
    )
    update_confirmed_state(
        "VT", None, candidates, counts, confirmed, confirmation_days=2
    )
    assert (
        update_confirmed_state(
            "VT", "BULLISH", candidates, counts, confirmed, confirmation_days=2
        )
        is None
    )
    assert (
        update_confirmed_state(
            "VT", "BULLISH", candidates, counts, confirmed, confirmation_days=2
        )
        == "BULLISH"
    )
