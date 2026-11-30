#!/usr/bin/env python3
"""Focused unit tests for the live-ETF HAA Quartet implementation."""

import numpy as np  # noqa: I001
import pandas as pd

from strategy_haa_quartet import (
    HAAQuartet,
    MODE_REGISTRY,
)


def _panel():
    idx = pd.bdate_range("2020-01-01", periods=900)
    t = np.arange(len(idx), dtype=float)
    # TIP rises for 15 months, then falls long enough to produce a
    # negative 12-month return. Holdings have independent positive paths.
    tip = np.where(t < 420, 100.0 + 0.04 * t, 116.8 - 0.08 * (t - 420))
    data = {
        "TIP": tip,
        "BIL": 100.0 + 0.002 * t,
        "NTSX": 100.0 + 0.03 * t,
        "GDE": 100.0 + 0.025 * t,
        "RSST": 100.0 + 0.035 * t,
        "ZROZ": 100.0 + 0.01 * t,
    }
    return pd.DataFrame(data, index=idx)


def test_registry_and_weights():
    assert list(MODE_REGISTRY) == ["haa_quartet"]
    algo = HAAQuartet.from_registry("haa_quartet")
    weights = algo._compute_monthly_weights(_panel()).dropna(how="all")
    assert np.allclose(weights.sum(axis=1), 1.0)
    risk_on = weights[(weights["NTSX"] > 0) | (weights["GDE"] > 0)]
    assert not risk_on.empty
    assert np.allclose(risk_on[["NTSX", "GDE", "RSST", "ZROZ"]].iloc[0].to_numpy(),
                       [0.20, 0.20, 0.30, 0.30])
    risk_off = weights[weights["BIL"] > 0]
    assert not risk_off.empty
    assert np.allclose(risk_off["BIL"], 1.0)


def test_run_contract_and_no_double_shift():
    algo = HAAQuartet.from_registry("haa_quartet")
    result = algo.run(_panel())
    assert result.B.index.equals(result.X.index)
    assert list(result.B.columns) == algo.investable
    assert np.allclose(result.B.sum(axis=1), 1.0)
    # Fees are optional and default to zero.
    assert isinstance(result.fee, pd.Series)
    assert np.allclose(result.fee.to_numpy(dtype=float), 0.0)

    # A caller can opt into the documented 10 bps one-way assumption.
    fee_result = HAAQuartet.from_registry("haa_quartet", fee=0.001).run(_panel())
    assert np.allclose(fee_result.fee.to_numpy(dtype=float), 0.001)
    # The signal-date weights are retained as decisions; the framework
    # performs the single execution shift. The first valid B row is not
    # shifted a second time inside the strategy.
    monthly = algo._compute_monthly_weights(_panel()).dropna(how="all")
    first_signal = monthly.index.min()
    assert np.isclose(result.B.loc[first_signal, "NTSX"], 0.20)
