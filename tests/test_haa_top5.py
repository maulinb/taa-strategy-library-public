import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from strategy_haa_top5 import HAATop5of10


def test_top5_registry():
    algo = HAATop5of10.from_registry()
    assert algo.top_offensive == 5
    assert len(algo.offensive_assets) == 10
    assert "QQQ" in algo.offensive_assets and "GLDM" in algo.offensive_assets


if __name__ == "__main__":
    test_top5_registry()
    print("HAA Top 5 of 10 tests passed")
