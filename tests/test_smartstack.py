"""Unit tests for SmartStack's allocation ladder and monthly base signals.

These tests do not load the shared historical price cache. They exercise
pure portfolio-construction functions with deterministic synthetic panels.
"""

import numpy as np
import pandas as pd
import pytest

from strategy_smartstack import (
    SMARTSTACK_MODE_REGISTRY,
    _base_haa_g9,
    _base_vaa_g4,
    apply_smartstack_ladder,
    _valid_return_mask,
)


def test_smartstack_registry_modes_are_discoverable():
    assert set(SMARTSTACK_MODE_REGISTRY) == {
        "smartstack_haa",
        "smartstack_vaag4",
        "smartstack_adm",
        "smartstack_compmom",
        "smartstack_haa_ext",
    }


def test_ladder_uses_priority_order_and_funds_freed_capital():
    stacked = apply_smartstack_ladder(
        {"SPY": 0.30, "VNQ": 0.20, "LQD": 0.10, "BIL": 0.10, "DBC": 0.30}
    )
    # 3x replacement wins first: SPY -> UPRO at one-third weight.
    assert stacked["UPRO"] == pytest.approx(0.10)
    # 2x replacement: VNQ -> URE at half weight.
    assert stacked["URE"] == pytest.approx(0.10)
    # Return-stacked bond ETF keeps the same capital weight.
    assert stacked["RSBT"] == pytest.approx(0.10)
    # Cash passes through; unlevered asset is retained and receives MF overlay.
    assert stacked["BIL"] == pytest.approx(0.10)
    assert stacked["DBC"] == pytest.approx(0.30)
    assert stacked["MF"] == pytest.approx(0.30 + 0.10 / 2.0 + 0.10)
    assert stacked["GOLD"] == pytest.approx(0.10 + 0.05)
    assert sum(stacked.values()) > 1.0


def test_full_spy_ladder_allocates_one_third_to_each_leg():
    stacked = apply_smartstack_ladder({"SPY": 1.0})
    assert stacked == {"UPRO": pytest.approx(1 / 3), "GOLD": pytest.approx(1 / 3), "MF": pytest.approx(1 / 3)}


def _monthly_panel(n=30):
    dates = pd.date_range("2018-01-31", periods=n, freq="ME")
    t = np.arange(n, dtype=float)
    data = {
        "SPY": 100 * 1.02**t,
        "QQQ": 100 * 1.03**t,
        "IWM": 100 * 1.015**t,
        "VEA": 100 * 1.01**t,
        "VWO": 100 * 1.005**t,
        "VNQ": 100 * 1.012**t,
        "DBC": 100 * 1.008**t,
        "IEF": 100 * 1.004**t,
        "TLT": 100 * 1.006**t,
        "TIP": 100 * 1.01**t,
        "BIL": 100 * 1.001**t,
        "SHY": 100 * 1.002**t,
        "LQD": 100 * 1.003**t,
        "AGG": 100 * 1.0025**t,
    }
    return pd.DataFrame(data, index=dates)


def test_haa_reconstruction_is_monthly_top_four_when_canary_positive():
    px = _monthly_panel()
    cfg = SMARTSTACK_MODE_REGISTRY["smartstack_haa"]["tickers"]
    cfg = dict(SMARTSTACK_MODE_REGISTRY["smartstack_haa"], tickers=cfg)
    weights = _base_haa_g9(px, cfg)
    active = weights.iloc[-1]
    held = active[active > 0]
    assert len(held) == 4
    assert np.allclose(held.to_numpy(), 0.25)
    assert held.index.tolist() == ["QQQ", "SPY", "IWM", "VNQ"]


def test_haa_reconstruction_switches_to_best_defensive_on_bad_canary():
    px = _monthly_panel()
    # A sustained TIP decline makes its 13612U canary negative.
    px["TIP"] = np.linspace(150.0, 90.0, len(px))
    cfg = dict(SMARTSTACK_MODE_REGISTRY["smartstack_haa"])
    weights = _base_haa_g9(px, cfg)
    held = weights.iloc[-1][weights.iloc[-1] > 0]
    assert held.to_dict() == {"IEF": pytest.approx(1.0)}


def test_vaa_g4_reconstruction_uses_breadth_four_rule():
    px = _monthly_panel()
    # All four offensive assets have negative 13612W momentum.
    for ticker in ("SPY", "VEA", "VWO", "AGG"):
        px[ticker] = np.linspace(200.0, 100.0, len(px))
    cfg = dict(SMARTSTACK_MODE_REGISTRY["smartstack_vaag4"])
    weights = _base_vaa_g4(px, cfg)
    held = weights.iloc[-1][weights.iloc[-1] > 0]
    assert len(held) == 1
    assert held.iloc[0] == pytest.approx(1.0)
    assert held.index[0] in {"SHY", "IEF", "LQD"}



def test_valid_return_gate_uses_previous_month_signal():
    dates = pd.date_range("2025-01-31", periods=4, freq="ME")
    base = pd.DataFrame({"SPY": [1.0, 0.0, 0.0, 1.0]}, index=dates)
    chains = pd.DataFrame(
        {
            "GOLD": [np.nan, 0.01, 0.02, 0.03],
            "MF": [np.nan, 0.02, 0.01, 0.04],
        },
        index=dates,
    )
    valid = _valid_return_mask(base, chains)
    assert valid.tolist() == [False, True, False, False]
