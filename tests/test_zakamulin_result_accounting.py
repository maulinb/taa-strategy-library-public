"""Regression tests for Zakamulin B/X, cash-leg, and fee accounting."""

import numpy as np
import pandas as pd

from strategy_zakamulin_indrot import ZakamulinIndustryRotation
from strategy_zakamulin_opt import ZakamulinOptimalRegime


def _indrot_inputs():
    rng = np.random.default_rng(1801)
    dates = pd.date_range("1970-01-31", periods=620, freq="ME")
    industries = pd.DataFrame(
        rng.normal(0.007, 0.045, size=(len(dates), 6)),
        index=dates,
        columns=[f"IND{i}" for i in range(6)],
    )
    market = pd.Series(
        rng.normal(0.006, 0.04, len(dates)), index=dates, name="Mkt-RF"
    )
    rf_index = dates.to_period("M")
    rf = pd.Series(0.001, index=rf_index, name="RF")
    return industries, market, rf


def _opt_inputs():
    rng = np.random.default_rng(1802)
    dates = pd.date_range("1990-01-31", periods=300, freq="ME")
    returns = pd.DataFrame(
        {"SPY": rng.normal(0.007, 0.04, len(dates))}, index=dates
    )
    rf = pd.Series(0.001, index=dates.to_period("M"), name="RF")
    return returns, rf


def _assert_result_accounting(result):
    pd.testing.assert_series_equal(
        result._port_net,
        result.r - 1.0,
        check_names=False,
    )
    pd.testing.assert_series_equal(
        result._equity,
        result.equity,
        check_names=False,
    )


def test_industry_rotation_algoresult_matches_direct_accounting_and_fees():
    industries, market, rf = _indrot_inputs()

    def run(cost_bps):
        algo = ZakamulinIndustryRotation.from_registry(
            "zakamulin_indrot_longonly", cost_bps=cost_bps
        )
        algo._load = lambda prices_daily=None: (industries, market, rf)
        return algo.run_monthly_direct()

    gross = run(0.0)
    costed = run(10.0)
    _assert_result_accounting(gross)
    _assert_result_accounting(costed)
    assert (costed.r <= gross.r + 1e-12).all()
    assert (costed.r < gross.r - 1e-12).any()


def test_optimal_regime_algoresult_matches_direct_accounting_and_fees():
    returns, rf = _opt_inputs()

    def run(cost_bps):
        algo = ZakamulinOptimalRegime.from_registry(
            "zakamulin_opt_2regime_longonly", cost_bps=cost_bps
        )
        algo._load = lambda prices_daily=None: (returns, rf)
        return algo.run_monthly_direct()

    gross = run(0.0)
    costed = run(10.0)
    _assert_result_accounting(gross)
    _assert_result_accounting(costed)
    assert (costed.r <= gross.r + 1e-12).all()
    assert (costed.r < gross.r - 1e-12).any()
