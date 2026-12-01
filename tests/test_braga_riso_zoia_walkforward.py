import numpy as np
import pandas as pd
import pytest

import research.sandbox.sandbox_strategy_kurtosisallocation as brz
from research.sandbox.sandbox_strategy_kurtosisallocation import BragaRisoZoiaAllocation


def test_monthly_walk_forward_uses_trailing_60_and_rebalances_every_three():
    idx = pd.date_range("2000-01-31", periods=70, freq="ME")
    returns = pd.DataFrame({"a": np.arange(70) / 10000 + 0.001,
                            "b": np.arange(70)[::-1] / 12000 + 0.002},
                           index=idx)
    seen = []

    def fake_optimizer(window, method, lam):
        seen.append(window.copy())
        return np.array([0.7, 0.3])

    original = brz._optimize
    brz._optimize = fake_optimizer
    try:
        weights = brz.walk_forward_weights(returns, frequency="monthly",
                                           method="mixed_rp")
    finally:
        brz._optimize = original

    # First decision after exactly 60 completed monthly returns; then every 3.
    assert len(seen) == 4
    np.testing.assert_allclose(seen[0], returns.iloc[:60].to_numpy())
    np.testing.assert_allclose(seen[1], returns.iloc[3:63].to_numpy())
    assert (weights.iloc[:59].to_numpy() == 0).all()
    np.testing.assert_allclose(weights.iloc[59:].to_numpy(), np.tile([0.7, 0.3], (11, 1)))


def test_weekly_walk_forward_uses_52_weeks_and_four_week_step():
    idx = pd.date_range("2020-01-03", periods=65, freq="W-FRI")
    returns = pd.DataFrame({"a": np.linspace(-0.01, 0.02, 65),
                            "b": np.linspace(0.02, -0.01, 65)}, index=idx)
    seen = []
    original = brz._optimize
    brz._optimize = lambda x, method, lam: (seen.append(x.copy()) or
                                             np.array([0.4, 0.6]))
    try:
        weights = brz.walk_forward_weights(returns, frequency="weekly",
                                           method="kurtosis_rp")
    finally:
        brz._optimize = original
    assert len(seen) == 4
    np.testing.assert_allclose(seen[0], returns.iloc[:52].to_numpy())
    np.testing.assert_allclose(seen[1], returns.iloc[4:56].to_numpy())
    np.testing.assert_allclose(weights.iloc[51:].to_numpy(), np.tile([0.4, 0.6], (14, 1)))


def test_walk_forward_rejects_missing_or_invalid_panels():
    bad = pd.DataFrame({"a": [0.01] * 10, "b": [0.02] * 9 + [np.nan]})
    try:
        brz.walk_forward_weights(bad)
    except ValueError:
        pass
    else:
        raise AssertionError("missing returns should be rejected")


def test_algoresult_applies_close_signal_to_next_month_and_defaults_to_zero_fee(monkeypatch):
    dates = pd.date_range('2000-01-31', periods=62, freq='ME')
    monthly_returns = np.tile([0.01, 0.02], (61, 1))
    prices = pd.DataFrame(
        100.0 * np.vstack([np.ones(2), np.cumprod(1.0 + monthly_returns, axis=0)]),
        index=dates, columns=['a', 'b'],
    )
    monkeypatch.setattr(brz, '_optimize', lambda window, method, lam: np.array([0.7, 0.3]))
    result = BragaRisoZoiaAllocation(method='mixed_rp').run(prices)
    assert result.B.iloc[59].to_numpy() == pytest.approx([0.7, 0.3])
    assert result.r.iloc[60] == pytest.approx(0.7 * 1.01 + 0.3 * 1.02)
    assert result.fee.eq(0.0).all()


def test_algo_adapter_supports_explicit_fee_sensitivity(monkeypatch):
    dates = pd.date_range('2000-01-31', periods=62, freq='ME')
    monthly_returns = np.tile([0.01, 0.02], (61, 1))
    prices = pd.DataFrame(
        100.0 * np.vstack([np.ones(2), np.cumprod(1.0 + monthly_returns, axis=0)]),
        index=dates, columns=['a', 'b'],
    )
    monkeypatch.setattr(brz, '_optimize', lambda window, method, lam: np.array([0.7, 0.3]))
    result = BragaRisoZoiaAllocation(method='mixed_rp', cost_bps=10.0).run(prices)
    assert result.fee.eq(0.001).all()