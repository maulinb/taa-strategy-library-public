#!/usr/bin/env python3
"""Unit tests for the 42 Macro KISS independent public-rule proxy."""

import importlib.util
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

MODULE_PATH = os.path.join(ROOT, "research", "sandbox", "sandbox_strategy_42macro_kiss.py")
SPEC = importlib.util.spec_from_file_location("sandbox_strategy_42macro_kiss", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_public_regime_weight_map_and_vams_scaling():
    bullish = {"VT": "BULLISH", "GLDM": "BULLISH", "FBTC": "BULLISH"}
    assert MODULE.target_allocations("GOLDILOCKS", bullish) == {"VT": 0.60, "GLDM": 0.30, "FBTC": 0.10, "USFR": 0.0}
    assert MODULE.target_allocations("INFLATION", bullish) == {"VT": 0.30, "GLDM": 0.15, "FBTC": 0.05, "USFR": 0.50}
    assert MODULE.target_allocations("DEFLATION", bullish) == {"VT": 0.30, "GLDM": 0.30, "FBTC": 0.05, "USFR": 0.35}
    neutral = {asset: "NEUTRAL" for asset in MODULE.ASSETS}
    half = MODULE.target_allocations("REFLATION", neutral)
    assert half == {"VT": 0.30, "GLDM": 0.15, "FBTC": 0.05, "USFR": 0.50}
    bearish = {asset: "BEARISH" for asset in MODULE.ASSETS}
    assert MODULE.target_allocations("REFLATION", bearish) == {"VT": 0.0, "GLDM": 0.0, "FBTC": 0.0, "USFR": 1.0}


def test_macro_quadrant_mapping():
    assert MODULE.classify_macro_regime(1.0, -0.2) == "GOLDILOCKS"
    assert MODULE.classify_macro_regime(1.0, 0.2) == "REFLATION"
    assert MODULE.classify_macro_regime(-1.0, 0.2) == "INFLATION"
    assert MODULE.classify_macro_regime(-1.0, -0.2) == "DEFLATION"
    assert MODULE.classify_macro_regime(np.nan, 0.2) is None


def test_run_returns_fully_invested_decision_weights_without_lookahead():
    index = pd.bdate_range("2023-01-02", periods=420)
    n = len(index)
    prices = pd.DataFrame(
        {
            "VT": 100.0 * np.exp(np.arange(n) * 0.0005),
            "GLDM": 100.0 * np.exp(np.arange(n) * 0.0003),
            "FBTC": 30.0 * np.exp(np.arange(n) * 0.0010),
            "USFR": 50.0 * np.exp(np.arange(n) * 0.00005),
        },
        index=index,
    )
    macro_index = pd.date_range(index[0], index[-1], freq="ME")
    macro = pd.DataFrame({"regime": "REFLATION"}, index=macro_index)
    algo = MODULE.KISSIndependentProxy(macro_data=macro)
    result = algo.run(prices)

    assert result.B.index.equals(result.X.index)
    assert np.allclose(result.B.sum(axis=1).to_numpy(), 1.0, atol=1e-10)
    assert (result.B.to_numpy() >= -1e-12).all()
    # The first decision row cannot use an incomplete 10-month VAMS history.
    assert result.B.iloc[0]["USFR"] == 1.0
    # After sufficient history, the monotonically rising risk assets receive
    # positive exposure; this is a signal-date assertion, not a return claim.
    assert result.B[["VT", "GLDM", "FBTC"]].sum(axis=1).max() > 0.0

def test_btc_spot_registry_and_target_mapping():
    algo = MODULE.KISSIndependentProxy.from_registry(
        "kiss_btc_proxy", macro_data=pd.DataFrame()
    )
    assert algo.universe == ["VT", "GLDM", "BTC-USD", "USFR"]
    weights = MODULE.target_allocations(
        "GOLDILOCKS",
        {"VT": "BULLISH", "GLDM": "NEUTRAL", "FBTC": "BULLISH"},
        bitcoin_ticker="BTC-USD",
    )
    assert weights.keys() == {"VT", "GLDM", "BTC-USD", "USFR"}
    assert np.allclose(
        [weights[k] for k in ("VT", "GLDM", "BTC-USD", "USFR")],
        [0.60, 0.15, 0.10, 0.15],
        atol=1e-12,
    )

def test_btc_spot_mode_runs_with_spot_price_column():
    index = pd.bdate_range("2022-01-03", periods=420)
    n = len(index)
    prices = pd.DataFrame(
        {
            "VT": 100.0 * np.exp(np.arange(n) * 0.0004),
            "GLDM": 100.0 * np.exp(np.arange(n) * 0.0002),
            "BTC-USD": 20000.0 * np.exp(np.arange(n) * 0.0012),
            "USFR": 50.0 * np.exp(np.arange(n) * 0.00005),
        },
        index=index,
    )
    macro = pd.DataFrame(
        {"regime": "GOLDILOCKS"},
        index=pd.date_range(index[0], index[-1], freq="ME"),
    )
    algo = MODULE.KISSIndependentProxy.from_registry("kiss_btc_proxy", macro_data=macro)
    result = algo.run(prices)
    assert list(result.B.columns) == ["VT", "GLDM", "BTC-USD", "USFR"]
    assert np.allclose(result.B.sum(axis=1), 1.0, atol=1e-10)
    assert result.B["BTC-USD"].max() > 0.0


DATA_MODULE_PATH = os.path.join(ROOT, "data", "pull_42macro_kiss_macro.py")
DATA_SPEC = importlib.util.spec_from_file_location("pull_42macro_kiss_macro", DATA_MODULE_PATH)
DATA_MODULE = importlib.util.module_from_spec(DATA_SPEC)
DATA_SPEC.loader.exec_module(DATA_MODULE)


def test_parse_bea_dbnomics_quarterly_real_gdp():
    payload = {
        "series": {
            "docs": [
                {
                    "series_code": "A191RX-Q",
                    "period": ["2020-Q1", "2020-Q2", "2020-Q3"],
                    "value": [2182681.0, 2150000.0, 2200000.0],
                }
            ]
        }
    }
    result = DATA_MODULE.parse_dbnomics_gdp(__import__("json").dumps(payload))
    assert list(result.index) == [
        pd.Timestamp("2020-03-31"),
        pd.Timestamp("2020-06-30"),
        pd.Timestamp("2020-09-30"),
    ]
    assert result.iloc[0] == 2182681.0


def test_parse_bls_seasonally_adjusted_cpi_flat_file():
    payload = (
        "series_id year period value footnote_codes\n"
        "CUSR0000SA0 2024 M01 308.417\n"
        "CUSR0000SA0 2024 M02 309.685\n"
        "CUUR0000SA0 2024 M01 308.417\n"
        "CUSR0000SA0 2024 M03 310.326\n"
    )
    result = DATA_MODULE.parse_bls_cpi(payload)
    assert list(result.index) == [
        pd.Timestamp("2024-01-01"),
        pd.Timestamp("2024-02-01"),
        pd.Timestamp("2024-03-01"),
    ]
    assert np.allclose(result.to_numpy(), [308.417, 309.685, 310.326])


def test_bundled_macro_inputs_are_available_without_network():
    activity, cpi = DATA_MODULE.load_bundled_fred_macro()
    assert activity.name == "industrial_production"
    assert cpi.name == "headline_cpi"
    assert activity.index.is_monotonic_increasing
    assert cpi.index.is_monotonic_increasing
    assert activity.index.max() >= pd.Timestamp("2025-01-01")
    assert cpi.index.max() >= pd.Timestamp("2025-01-01")
    assert activity.notna().all() and cpi.notna().all()


RUNNER_PATH = os.path.join(ROOT, "research", "sandbox", "run_42macro_kiss_backtest.py")
RUNNER_SPEC = importlib.util.spec_from_file_location("run_42macro_kiss_backtest", RUNNER_PATH)
RUNNER = importlib.util.module_from_spec(RUNNER_SPEC)
RUNNER_SPEC.loader.exec_module(RUNNER)


def test_extract_close_series_from_single_ticker_response():
    idx = pd.date_range("2024-01-02", periods=3, freq="B")
    raw = pd.DataFrame({"Close": [10.0, 11.0, 12.0]}, index=idx)
    result = RUNNER.extract_close_series(raw, "VT")
    assert result.tolist() == [10.0, 11.0, 12.0]


def test_extract_close_series_from_both_multiindex_layouts():
    idx = pd.date_range("2024-01-02", periods=3, freq="B")
    for columns in [
        pd.MultiIndex.from_product([["Close"], ["GLDM"]]),
        pd.MultiIndex.from_product([["GLDM"], ["Close"]]),
    ]:
        raw = pd.DataFrame([10.0, 11.0, 12.0], index=idx, columns=columns)
        result = RUNNER.extract_close_series(raw, "GLDM")
        assert result.tolist() == [10.0, 11.0, 12.0]


def test_kiss_vams_proxy_uses_volatility_adjusted_threshold():
    assert MODULE.classify_vams_proxy(0.10, 0.10, True) == "BULLISH"
    assert MODULE.classify_vams_proxy(0.10, 0.40, True) == "NEUTRAL"
    assert MODULE.classify_vams_proxy(-0.10, 0.10, False) == "BEARISH"
    assert MODULE.classify_vams_proxy(0.10, 0.10, False) == "NEUTRAL"


def test_kiss_rejects_invalid_vams_threshold():
    try:
        MODULE.KISSIndependentProxy(
            macro_data=pd.DataFrame({"regime": ["REFLATION"]}),
            risk_adjusted_momentum_threshold=0.0,
        )
    except ValueError as exc:
        assert "threshold must be positive" in str(exc)
    else:
        raise AssertionError("Expected invalid KISS VAMS threshold to be rejected")


def test_kiss_past_weights_are_invariant_to_future_prices_and_macro_regimes():
    index = pd.bdate_range("2022-01-03", periods=520)
    t = np.arange(len(index), dtype=float)
    prices = pd.DataFrame(
        {
            "VT": 100.0 * np.exp(t * 0.0005),
            "GLDM": 100.0 * np.exp(t * 0.0003),
            "BTC-USD": 20000.0 * np.exp(t * 0.0010),
            "USFR": 50.0 * np.exp(t * 0.00005),
        },
        index=index,
    )
    macro_index = pd.date_range(index[0], index[-1], freq="ME")
    macro = pd.DataFrame({"regime": "REFLATION"}, index=macro_index)
    cutoff = index[400]
    altered_prices = prices.copy()
    altered_prices.loc[altered_prices.index > cutoff, :] *= np.array(
        [0.7, 1.3, 0.5, 1.0]
    )
    altered_macro = macro.copy()
    altered_macro.loc[altered_macro.index > cutoff, "regime"] = "DEFLATION"
    original = MODULE.KISSIndependentProxy.from_registry(
        "kiss_btc_proxy", macro_data=macro
    ).run(prices).B
    changed = MODULE.KISSIndependentProxy.from_registry(
        "kiss_btc_proxy", macro_data=altered_macro
    ).run(altered_prices).B
    pd.testing.assert_frame_equal(original.loc[:cutoff], changed.loc[:cutoff])
