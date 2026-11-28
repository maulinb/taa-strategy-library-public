#!/usr/bin/env python3
"""CI test for strategy_corraccel.py (Mesicek / Quantpedia correlation acceleration).

Validates construction, DATA_SOURCES, and that every mode matches the
sandbox capture on the frozen Nov 9 panel to 1e-9 (weights and equity).

Run: python3 tests/test_corraccel.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

os.environ.setdefault("TAA_OFFLINE", "1")
os.environ.setdefault("SKIP_PLOTS", "1")
os.environ.setdefault("TAA_SKIP_FRESHNESS", "1")

from promote_nov9_panel import assert_close, load_panel  # noqa: E402

import strategy_corraccel as m  # noqa: E402


def main() -> int:
    modes = list(m.CORRACCEL_MODE_REGISTRY)
    assert set(modes) == {"overlay_x115", "overlay_x112", "standalone_x115", "overlay_x115_bil"}
    assert m.HEADLINE_X == 1.15
    for mode in modes:
        algo = m.CorrAccel.from_registry(mode)
        assert algo.params["x"] == m.CORRACCEL_MODE_REGISTRY[mode]["params"]["x"]
        print(f"{mode}: constructed OK")

    assert hasattr(m, "DATA_SOURCES")
    assert "SPY" in m.DATA_SOURCES["yahoo"]
    assert "XLB" in m.DATA_SOURCES["yahoo"]
    assert m.CorrAccel.SELF_LOADING is True

    doc = m.__doc__ or ""
    for section in (
        "SOURCE",
        "ALGORITHM INTUITION",
        "WHEN IT WORKS",
        "PAPER-UNIQUE ITEMS",
        "DRAWDOWN ANATOMY",
        "WHERE TO FIND RESULTS",
        "MAINTENANCE NOTE",
    ):
        assert section in doc, section

    panel = load_panel()
    for mode in modes:
        result = m.CorrAccel.from_registry(mode).run_daily_direct(panel)
        assert_close(f"corraccel__{mode}", result)

    print("ALL CORRACCEL TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
