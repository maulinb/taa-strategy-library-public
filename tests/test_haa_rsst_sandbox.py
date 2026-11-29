"""Synthetic tests for the HAA + return-stacking sandbox implementation."""

import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal

from data.pull_taa_prices import collect_tickers
from research.sandbox.sandbox_strategy_haa_rsst import (
    HAAReturnStacking,
    HAA_RSST_MODE_REGISTRY,
)
from strategy_haa_simple2x import HAASimple2x, HAA_SIMPLE2X_MODE_REGISTRY


def _synthetic_panel():
    # 30 months of business-day prices. Smooth compounding gives robust,
    # unambiguous positive 13612U momentum for all signals and defenses.
    idx = pd.bdate_range("2020-01-01", "2022-06-30")
    n = len(idx)
    t = np.arange(n, dtype=float)
    panel = pd.DataFrame(
        {
            "SPY": 100 * (1.0015 ** t),
            "TIP": 100 * (1.0008 ** t),
            "IEF": 100 * (1.0002 ** t),
            "BIL": 100 * (1.00005 ** t),
            "RSST": 100 * (1.0018 ** t),
            "XS2D.L": 100 * (1.0020 ** t),
            "DBMF.L": 100 * (1.0007 ** t),
        },
        index=idx,
    )
    return panel


def test_registry_modes_and_risk_on_weights():
    assert set(HAA_RSST_MODE_REGISTRY) == {"haa_rsst_us", "haa_rsst_ucits"}
    panel = _synthetic_panel()

    us = HAAReturnStacking.from_registry("haa_rsst_us")
    us_w = us._compute_monthly_weights(panel).dropna(how="all")
    assert np.allclose(us_w["RSST"], 1.0)
    assert np.allclose(us_w[["IEF", "BIL"]].fillna(0).sum(axis=1), 0.0)

    eu = HAAReturnStacking.from_registry("haa_rsst_ucits")
    eu_w = eu._compute_monthly_weights(panel).dropna(how="all")
    assert np.allclose(eu_w["XS2D.L"], 0.5)
    assert np.allclose(eu_w["DBMF.L"], 0.5)


def test_canary_flip_moves_to_best_defensive_asset():
    panel = _synthetic_panel()
    # Make TIP momentum negative for several months while IEF remains
    # stronger than BIL; the defensive decision must select IEF.
    flip_date = pd.Timestamp("2021-10-29")
    panel.loc[panel.index >= flip_date, "TIP"] = (
        panel.loc[panel.index >= flip_date, "TIP"].iloc[0]
        * (0.995 ** np.arange((panel.index >= flip_date).sum()))
    )
    algo = HAAReturnStacking.from_registry("haa_rsst_us")
    weights = algo._compute_monthly_weights(panel).dropna(how="all")
    defensive_rows = weights.loc[weights["RSST"].fillna(0.0) == 0.0]
    assert len(defensive_rows) > 0
    assert (defensive_rows["IEF"].fillna(0) == 1.0).all()


def test_daily_result_uses_decision_date_weights_and_turnover_fee():
    panel = _synthetic_panel()
    algo = HAAReturnStacking.from_registry("haa_rsst_us")
    result = algo.run_daily_direct(panel)
    assert result.B.index.equals(result.X.index)
    assert not result.B.isna().any().any()
    assert np.allclose(result.B.sum(axis=1), 1.0)
    assert np.isclose(float(result.fee.iloc[0]), 0.001)
    # First available allocation is the first valid month-end signal date;
    # the framework, not this strategy, applies the T+1 execution lag.
    first_signal = algo._compute_monthly_weights(panel).dropna(how="all").index[0]
    assert result.B.index[0] == first_signal


def test_us_mode_matches_repository_haa_simple_signal_engine():
    panel = _synthetic_panel()
    config = {
        **HAA_SIMPLE2X_MODE_REGISTRY["haa_simple_2x_qld"],
        "tickers": dict(HAA_SIMPLE2X_MODE_REGISTRY["haa_simple_2x_qld"]["tickers"]),
    }
    config["tickers"]["hold"] = "RSST"
    baseline = HAASimple2x(mode="haa_rsst_us", config=config)

    us_algo = HAAReturnStacking.from_registry("haa_rsst_us")
    actual = us_algo._compute_monthly_weights(panel)
    actual = actual.dropna(how="all")
    expected = baseline._compute_monthly_weights_haa(panel).loc[actual.index]
    assert_frame_equal(actual[expected.columns], expected, check_freq=False)


def test_ucits_risk_on_split_preserves_haa_simple_signal_and_defense():
    panel = _synthetic_panel()
    config = {
        **HAA_SIMPLE2X_MODE_REGISTRY["haa_simple_2x_qld"],
        "tickers": dict(HAA_SIMPLE2X_MODE_REGISTRY["haa_simple_2x_qld"]["tickers"]),
    }
    config["tickers"]["hold"] = "XS2D.L"
    baseline = HAASimple2x(mode="haa_rsst_ucits", config=config)

    ucits_algo = HAAReturnStacking.from_registry("haa_rsst_ucits")
    actual = ucits_algo._compute_monthly_weights(panel)
    actual = actual.dropna(how="all")
    expected = baseline._compute_monthly_weights_haa(panel).loc[actual.index]

    assert np.allclose(actual["XS2D.L"], expected["XS2D.L"] * 0.5)
    assert np.allclose(actual["DBMF.L"], expected["XS2D.L"] * 0.5)
    assert np.allclose(actual["IEF"], expected["IEF"])
    assert np.allclose(actual["BIL"], expected["BIL"])


def test_negative_defensive_momentum_falls_back_to_bil():
    panel = _synthetic_panel()
    n = len(panel)
    panel["IEF"] = 100 * (0.9998 ** np.arange(n, dtype=float))
    panel["BIL"] = 100 * (0.99995 ** np.arange(n, dtype=float))
    flip_date = pd.Timestamp("2021-10-29")
    mask = panel.index >= flip_date
    panel.loc[mask, "TIP"] = (
        panel.loc[mask, "TIP"].iloc[0] * (0.995 ** np.arange(mask.sum()))
    )

    algo = HAAReturnStacking.from_registry("haa_rsst_us")
    weights = algo._compute_monthly_weights(panel)
    defensive = weights.dropna(how="all").loc[lambda x: x["RSST"].fillna(0.0) == 0.0]

    assert len(defensive) > 0
    assert (defensive["BIL"] == 1.0).all()
    assert (defensive["IEF"].fillna(0.0) == 0.0).all()


def test_live_holdings_inception_controls_common_warmup_window():
    panel = _synthetic_panel()
    inception = pd.Timestamp("2021-01-04")
    panel.loc[panel.index < inception, "RSST"] = np.nan

    algo = HAAReturnStacking.from_registry("haa_rsst_us")
    prepared = algo._required_panel(panel)
    weights = algo._compute_monthly_weights(prepared).dropna(how="all")

    assert prepared.index[0] == inception
    # Require 13 month-end observations for the 12-month momentum score.
    assert weights.index[0] >= pd.Timestamp("2022-01-01")


def test_shared_price_cache_builder_includes_return_stacking_etfs():
    assert {"RSST", "XS2D.L", "DBMF.L"}.issubset(set(collect_tickers()))


def test_ucits_daily_result_has_complete_weights_and_turnover_fee():
    panel = _synthetic_panel()
    algo = HAAReturnStacking.from_registry("haa_rsst_ucits")
    result = algo.run_daily_direct(panel)

    assert result.B.index.equals(result.X.index)
    assert not result.B.isna().any().any()
    assert np.allclose(result.B.sum(axis=1), 1.0)
    assert np.isclose(float(result.fee.iloc[0]), 0.001)
