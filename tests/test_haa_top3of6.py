import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from strategy_haa_top3of6 import HAATop3of6


def test_top3_registry_modes():
    base = HAATop3of6.from_registry("haa_top3_of6")
    levered = HAATop3of6.from_registry("haa_top3_of6_2x")
    assert base.top_offensive == 3
    assert len(base.offensive_assets) == 6
    assert "GLD" in base.investable
    assert "UGL" in levered.investable
    assert "DBC" in levered.investable
    assert "BIL" in levered.investable


if __name__ == "__main__":
    test_top3_registry_modes()
    print("HAA Top 3 of 6 tests passed")
