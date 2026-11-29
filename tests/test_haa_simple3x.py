import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from strategy_haa_simple3x import HAASimple3x


def test_registry_constructs():
    algo = HAASimple3x.from_registry()
    assert algo.signal_asset == "SPY"
    assert algo.hold_asset == "UPRO"
    assert "UPRO" in algo.investable
    assert "SPY" not in algo.investable
    assert "TIP" in algo.full_universe


if __name__ == "__main__":
    test_registry_constructs()
    print("HAA-Simple 3x tests passed")
