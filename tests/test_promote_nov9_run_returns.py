#!/usr/bin/env python3
"""Runner-contract regression test for the Nov 9 promotions.

run() must return the AlgoResult (with .B/.X) the runner reads at
run_all_strategies.py:1614-1615. On 2026-11-09 the three promoted
root files wrapped the result in bare objects with .returns/.stats but
no .B/.X, which would have made the runner skip every mode (the Nov 1
defect class). This test pins the fix on the frozen Nov 9 panel.

Run: python3 tests/test_promote_nov9_run_returns.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "research", "sandbox"))

os.environ.setdefault("TAA_OFFLINE", "1")
os.environ.setdefault("SKIP_PLOTS", "1")
os.environ.setdefault("TAA_SKIP_FRESHNESS", "1")

from litscan_common import runner_simple_returns  # noqa: E402
from promote_nov9_panel import load_panel, place_self_loader_caches  # noqa: E402

import strategy_adaptlevvol as alv  # noqa: E402
import strategy_corraccel as cac  # noqa: E402
import strategy_fomccycle as fmc  # noqa: E402


def main() -> int:
    place_self_loader_caches()
    panel = load_panel()
    checked = 0
    for fname, cls, registry in [
        ("strategy_corraccel", cac.CorrAccel, cac.CORRACCEL_MODE_REGISTRY),
        ("strategy_fomccycle", fmc.FomcCycle, fmc.FOMCCYCLE_MODE_REGISTRY),
        ("strategy_adaptlevvol", alv.AdaptLevVol, alv.ADAPTLEVVOL_MODE_REGISTRY),
    ]:
        for mode in registry:
            res = cls.from_registry(mode).run(panel)
            assert type(res).__name__ == "AlgoResult", (fname, mode, type(res).__name__)
            assert hasattr(res, "B") and hasattr(res, "X"), (fname, mode)
            direct = cls.from_registry(mode).run_daily_direct(panel)
            rebuilt = (res.B.shift(1) * (res.X - 1.0)).sum(axis=1, min_count=1).dropna()
            own = runner_simple_returns(res).dropna()
            diff = float((rebuilt - own).abs().max())
            assert diff == 0.0, (fname, mode, diff)
            b_diff = float((res.B.astype(float) - direct.B.astype(float)).abs().max().max())
            assert b_diff == 0.0, (fname, mode, b_diff)
            checked += 1
            print(f"{fname}::{mode}: run() returns AlgoResult, B/X rebuild exact")
    print(f"ALL RUN-RETURNS TESTS PASSED ({checked} modes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
