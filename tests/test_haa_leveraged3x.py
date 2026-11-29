import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import numpy as np
import pandas as pd
from strategy_haa_leveraged3x import HAALeveraged3x, _execute_3x


def test_3x_execution_mappings():
    out = _execute_3x({"SPY": 0.25, "QQQ": 0.25, "TLT": 0.25, "DBC": 0.25})
    assert np.isclose(out["UPRO"], 0.25)
    assert np.isclose(out["TQQQ"], 0.25)
    assert np.isclose(out["TMF"], 0.25)
    assert np.isclose(out["DBC"], 0.25)
    assert np.isclose(sum(out.values()), 1.0)


def test_defensive_assets_stay_unlevered():
    assert _execute_3x({"BIL": 0.6, "IEF": 0.4}) == {"BIL": 0.6, "IEF": 0.4}


def test_registry_constructs():
    algo = HAALeveraged3x.from_registry()
    assert algo.top_offensive == 4
    assert "UPRO" in algo.investable and "BIL" in algo.investable


if __name__ == "__main__":
    test_3x_execution_mappings()
    test_defensive_assets_stay_unlevered()
    test_registry_constructs()
    print("HAA Leveraged 3x tests passed")


def test_missing_optional_execution_ticker_falls_back_to_underlying():
    algo = HAALeveraged3x.from_registry()
    required = sorted(set(algo.base_offensive + algo.base_defensive + ["TIP"]))
    dates = pd.bdate_range("2020-01-01", periods=20)
    prices = pd.DataFrame(100.0, index=dates, columns=required)
    # Exercise run()'s panel normalization without invoking the full engine.
    algo.run_daily_direct = lambda panel: panel
    normalized = algo.run(prices)
    assert "UPRO" in normalized.columns
    assert normalized["UPRO"].isna().all()
