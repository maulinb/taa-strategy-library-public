#!/usr/bin/env python3
"""CI test for strategy_movegatedtlt.py (Kryptera "MOVE-Gated TLT",
risk sleeve only).

Validates:
  - All 4 modes construct via from_registry()
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use compliance)
  - fixed_mean86_cash is labeled a CONTROL only (hindsight rule the
    article rejects), never a tradable sleeve
  - The strategy runs end-to-end on data/vxtlt_overlay_cache.csv
  - Headline results match the validation table (window 2002-11-12 to
    2026-10-22, 5,921 days) within mode-appropriate bounds. NOTE: do
    NOT apply a Sharpe > 0.3 floor to all modes — the fixed control
    is 0.242, so the Sharpe floor here is 0.2.

Run: python3 tests/test_movegatedtlt.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import strategy_movegatedtlt as mg
from utils_plotting import compute_stats


def main():
    # 1. Registry + construction
    assert hasattr(mg, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    modes = list(mg.MODE_REGISTRY.keys())
    assert set(modes) == {
        "expanding_mean_cash",
        "expanding_mean_tbill",
        "fixed_mean86_cash",
        "fixed_mean86_tbill",
    }, f"unexpected modes: {modes}"
    for mode in modes:
        algo = mg.MovegatedtltAlgo.from_registry(mode)
        print(f"{mode}: constructed OK")

    # 2. Declare-then-use compliance
    assert hasattr(mg, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert mg.DATA_SOURCES.get("csv") == ["vxtlt_overlay_cache.csv"], f"DATA_SOURCES csv unexpected: {mg.DATA_SOURCES}"
    assert getattr(mg.MovegatedtltAlgo, "SELF_LOADING", False) is True, (
        "SELF_LOADING must be True (self-loads vxtlt_overlay_cache.csv)"
    )

    # 3. fixed_mean86_cash stays explicitly labeled a control only
    label = mg.MODE_REGISTRY["fixed_mean86_cash"]["label"]
    assert "CONTROL" in label, f"fixed control label lost CONTROL: {label}"
    print(f"fixed_mean86_cash label OK: {label}")
    # 3b. fixed_mean86_tbill is the same control gate with T-bill cash
    label = mg.MODE_REGISTRY["fixed_mean86_tbill"]["label"]
    assert "CONTROL" in label, f"fixed tbill label lost CONTROL: {label}"
    assert mg.MODE_REGISTRY["fixed_mean86_tbill"]["gate"] == "fixed86"
    assert mg.MODE_REGISTRY["fixed_mean86_tbill"]["cash"] == "tbill"
    print(f"fixed_mean86_tbill label OK: {label}")

    # 4. End-to-end run on all modes; sanity-check against validation table
    expected = {
        "expanding_mean_cash": {"invested": 0.696, "switches": 170},
        "expanding_mean_tbill": {"invested": 0.696, "switches": 170},
        "fixed_mean86_cash": {"invested": 0.569, "switches": 178},
        "fixed_mean86_tbill": {"invested": 0.569, "switches": 178},
    }
    for mode in modes:
        algo = mg.MovegatedtltAlgo.from_registry(mode)
        res = algo.run(None)
        eq = res.equity.dropna()
        assert len(eq) == 5945, f"{mode}: equity length {len(eq)} != 5945"
        assert (eq > 0).all(), f"{mode}: non-positive equity"
        st = compute_stats(eq)
        assert 0.02 < st["CAGR"] < 0.06, f"{mode}: CAGR out of range: {st['CAGR']:.2%}"
        assert 0.2 < st["Sharpe"] < 0.6, f"{mode}: Sharpe out of range: {st['Sharpe']:.3f}"
        assert -0.35 < st["MaxDD"] < 0, f"{mode}: MaxDD out of range: {st['MaxDD']:.2%}"
        d = res.diag
        assert d["n_days"] == 5945, f"{mode}: n_days {d['n_days']} != 5945"
        assert abs(d["invested"] - expected[mode]["invested"]) < 0.005, (
            f"{mode}: invested {d['invested']:.3f} != {expected[mode]['invested']}"
        )
        assert d["switches"] == expected[mode]["switches"], (
            f"{mode}: switches {d['switches']} != {expected[mode]['switches']}"
        )
        print(
            f"{mode} run OK: CAGR={st['CAGR']:.2%} Vol={st['Vol']:.2%} "
            f"Sharpe={st['Sharpe']:.3f} MaxDD={st['MaxDD']:.2%} "
            f"invested={d['invested'] * 100:.1f}% switches={d['switches']}"
        )

    print("ALL MOVEGATEDTLT TESTS PASSED")
    print("ALL TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
