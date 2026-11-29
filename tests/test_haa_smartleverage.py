import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import numpy as np
from strategy_haa_smartleverage import (
    HAASmartLeverage, _capital_weights
)


def test_smartleverage_15x_example():
    # BestFolio methodology example: 60/40 SPY/IEF at 1.5x.
    weights, dial = _capital_weights({"SPY": 0.6, "IEF": 0.4}, 1.5)
    assert np.isclose(dial, 1.5)
    assert np.isclose(sum(weights.values()), 1.0)
    assert np.isclose(weights.get("SSO", 0), 0.45)
    assert np.isclose(weights.get("IEF", 0), 0.50)
    assert np.isclose(weights.get("UST", 0), 0.05)
    exposure = sum(
        w * (2 if t in {"SSO", "UST"} else 1)
        for t, w in weights.items()
    )
    assert np.isclose(exposure, 1.5)


def test_cash_only_caps_at_one_x():
    weights, dial = _capital_weights({"BIL": 1.0}, 1.5)
    assert np.isclose(dial, 1.0)
    assert weights == {"BIL": 1.0}


def test_unleverable_weight_caps_dial():
    weights, dial = _capital_weights({"BIL": 0.5, "DBC": 0.5}, 1.5)
    assert dial < 1.5
    assert np.isclose(sum(weights.values()), 1.0)


def test_registry_constructs():
    algo = HAASmartLeverage.from_registry()
    assert algo.leverage == 1.5
    assert algo.top_offensive == 4
    assert "QQQ" in algo.offensive_assets


if __name__ == "__main__":
    test_smartleverage_15x_example()
    test_cash_only_caps_at_one_x()
    test_unleverable_weight_caps_dial()
    test_registry_constructs()
    print("HAA SmartLeverage tests passed")
