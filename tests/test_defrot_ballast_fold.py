#!/usr/bin/env python3
"""Folded BestFolio ballast modes match the sandbox; defrot_default does not move.

Run: python3 tests/test_defrot_ballast_fold.py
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

import strategy_defensiverotation as m  # noqa: E402

EXPECTED = {
    "defrot_default",
    "defrot_top2_6040",
    "defrot_ief_or_bills_12m",
    "defrot_haa_riskoff",
    "defrot_ballast_701515",
    "defrot_trend7",
}


def main() -> int:
    # The six sandbox-folded modes must still be present (a seventh mode,
    # defrot_defensefirst_riskoff, was added 2026-11-14 for issue #69; it
    # was never in the sandbox, so it has no sandbox golden and is NOT
    # checked here — it is covered by the runner trial, not this fold test).
    assert EXPECTED <= set(m.DEFROT_MODE_REGISTRY)
    panel = load_panel()
    for mode in sorted(EXPECTED):
        m.DefensiveRotation.from_registry(mode)
        result = m.DefensiveRotation.from_registry(mode).run_daily_direct(panel)
        assert_close(f"defrot__{mode}", result)
        print(f"{mode}: 1e-9 OK")
    print("ALL DEFROT FOLD TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
