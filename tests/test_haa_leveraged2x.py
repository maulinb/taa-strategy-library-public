import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import numpy as np
import pandas as pd
from strategy_haa_leveraged2x import (
    HAALeveraged2x, _execute_2x
)


def test_2x_execution_substitutions():
    out = _execute_2x({"SPY": 0.25, "IEF": 0.50, "DBC": 0.25})
    assert np.isclose(out["SSO"], 0.25)
    assert np.isclose(out["UST"], 0.50)
    assert np.isclose(out["DBC"], 0.25)
    assert np.isclose(sum(out.values()), 1.0)
    exposure = 2 * out["SSO"] + 2 * out["UST"] + out["DBC"]
    assert np.isclose(exposure, 1.75)


def test_cash_is_not_levered():
    assert _execute_2x({"BIL": 1.0}) == {"BIL": 1.0}


def test_registry_constructs():
    algo = HAALeveraged2x.from_registry()
    assert algo.top_offensive == 4
    assert "QQQ" in algo.offensive_assets
    assert "SSO" in algo.investable and "BIL" in algo.investable


if __name__ == "__main__":
    test_2x_execution_substitutions()
    test_cash_is_not_levered()
    test_registry_constructs()
    print("HAA Leveraged 2x tests passed")


def test_missing_optional_execution_ticker_falls_back_to_underlying():
    algo = HAALeveraged2x.from_registry()
    required = sorted(set(algo.base_offensive + algo.base_defensive + ["TIP"]))
    dates = pd.bdate_range("2020-01-01", periods=20)
    prices = pd.DataFrame(100.0, index=dates, columns=required)
    # Exercise run()'s panel normalization without invoking the full engine.
    algo.run_daily_direct = lambda panel: panel
    normalized = algo.run(prices)
    assert "SSO" in normalized.columns
    assert normalized["SSO"].isna().all()
