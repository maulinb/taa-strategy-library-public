#!/usr/bin/env python3
"""Regression tests for the sandbox TRAF implementation.

Run from the repository root:
    python -m pytest tests/test_richmanternary.py -q

These tests deliberately exercise the decision/execution boundary with a
controlled monthly panel; they do not claim that the paper's published
performance statistics have been replicated.
"""
import numpy as np
import pandas as pd

from research.sandbox import sandbox_strategy_richmanternary as traf


def test_registry_exposes_paper_base_and_sensitivity_modes():
    assert set(traf.MODE_REGISTRY) == {
        "ternary_ema11",
        "ternary_ema13",
        "ternary_ema15",
    }
    assert [traf.MODE_REGISTRY[k]["ema_len"] for k in
            ("ternary_ema11", "ternary_ema13", "ternary_ema15")] == [11, 13, 15]
    for cfg in traf.MODE_REGISTRY.values():
        assert (cfg["macd_fast"], cfg["macd_slow"], cfg["macd_signal"]) == (12, 26, 9)


def test_ema_and_macd_histogram_slopes_define_three_regimes():
    # A deterministic path with accelerating advance, decelerating advance,
    # and a sustained decline produces the three possible slope states.
    rates = np.r_[
        np.linspace(0.001, 0.025, 60),
        np.linspace(0.025, -0.025, 80),
        np.linspace(-0.025, -0.001, 60),
        np.linspace(-0.001, 0.018, 60),
    ]
    close = pd.Series(100.0 * np.cumprod(1.0 + rates),
                      index=pd.date_range("1970-01-31", periods=len(rates), freq="ME"))
    actual = traf._elder_regimes(close, ema_len=13)

    ema = close.ewm(span=13, adjust=False).mean()
    macd = (close.ewm(span=12, adjust=False).mean()
            - close.ewm(span=26, adjust=False).mean())
    hist = macd - macd.ewm(span=9, adjust=False).mean()
    ema_up, ema_down = ema > ema.shift(1), ema < ema.shift(1)
    hist_up, hist_down = hist > hist.shift(1), hist < hist.shift(1)
    expected = pd.Series("Blue", index=close.index)
    expected[ema_up & hist_up] = "Green"
    expected[ema_down & hist_down] = "Red"

    pd.testing.assert_series_equal(actual, expected)
    assert {"Green", "Red", "Blue"}.issubset(set(actual))


def test_blue_is_sticky_and_signals_execute_next_month(monkeypatch):
    dates = pd.date_range("1976-12-31", "1977-05-31", freq="ME")
    panel = pd.DataFrame(
        {
            "gspc_close": np.arange(100.0, 100.0 + len(dates)),
            "eq_tr": [0.01, 0.02, -0.10, 0.03, 0.04, 0.05],
            "tbill_ret": [0.001] * len(dates),
        },
        index=dates,
    )
    regimes = pd.Series(
        ["Green", "Blue", "Red", "Blue", "Green", "Red"],
        index=dates,
        name="regime",
    )
    monkeypatch.setattr(traf, "_load_monthly", lambda: panel)
    monkeypatch.setattr(traf, "_elder_regimes", lambda *args, **kwargs: regimes)
    monkeypatch.setattr(traf, "STRATEGY_START", "1977-01-31")

    result = traf.RichmanTernary("ternary_ema13").run()

    # January's return uses December's Green signal; February uses January's
    # Blue (hold equity); March uses February's Red; April's Blue holds cash;
    # May uses April's Green to re-enter. No same-month signal leakage.
    expected_weights = pd.Series(
        [1.0, 1.0, 0.0, 0.0, 1.0],
        index=dates[:-1],
        name="eq_w",
    )
    pd.testing.assert_series_equal(result.allocations, expected_weights, check_freq=False)
    expected_returns = pd.Series(
        [
            0.02,
            -0.10,
            0.001,
            0.001,
            0.05,
        ],
        index=dates[1:],
        name="ret",
    )
    pd.testing.assert_series_equal(result.port_ret, expected_returns, check_freq=False)
    assert result.n_switches == 2
