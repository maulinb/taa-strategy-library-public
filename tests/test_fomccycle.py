#!/usr/bin/env python3
"""CI test for strategy_fomccycle.py (Cieslak, Morse, Vissing-Jorgensen 2019).

Every mode matches the sandbox capture on the frozen Nov 9 panel to 1e-9.
The 2017-2022 reversal is asserted on the even-week leg: even Sharpe is
below odd Sharpe on that slice.

Run: python3 tests/test_fomccycle.py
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

from litscan_common import perf, runner_simple_returns  # noqa: E402
from promote_nov9_panel import assert_close, load_panel  # noqa: E402

import strategy_fomccycle as m  # noqa: E402


def main() -> int:
    modes = list(m.FOMCCYCLE_MODE_REGISTRY)
    assert set(modes) == {"even_spy", "odd_spy"}
    for mode in modes:
        m.FomcCycle.from_registry(mode)
        print(f"{mode}: constructed OK")

    assert "SPY" in m.DATA_SOURCES["yahoo"]
    assert "DTB3" in m.DATA_SOURCES["fred"]
    assert m.FomcCycle.SELF_LOADING is True
    doc = m.__doc__ or ""
    assert "2017-2022 reverses" in doc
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
    returns = {}
    for mode in modes:
        result = m.FomcCycle.from_registry(mode).run_daily_direct(panel)
        assert_close(f"fomccycle__{mode}", result)
        returns[mode] = runner_simple_returns(result).dropna()

    even = perf(returns["even_spy"].loc["2017-01-01":"2022-12-31"])
    odd = perf(returns["odd_spy"].loc["2017-01-01":"2022-12-31"])
    assert even["sharpe"] < odd["sharpe"], (even["sharpe"], odd["sharpe"])
    print(
        f"2017-2022 reversal: even Sharpe {even['sharpe']:.3f} "
        f"CAGR {even['cagr']:.2%} < odd Sharpe {odd['sharpe']:.3f} "
        f"CAGR {odd['cagr']:.2%}"
    )
    print("ALL FOMCCYCLE TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
