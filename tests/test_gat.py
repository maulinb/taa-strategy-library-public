#!/usr/bin/env python3
"""CI test for strategy_gat.py (Garcia Martin, Mases Campos & Prior Sanz,
"Momentum, Breadth, and Correlation in Tactical Asset Allocation" —
verified replication; GENUINELY WORKS).

Validates:
  - All 4 modes construct via from_registry(), with .copy() semantics
    (mutating an instance's config never leaks into the registry)
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use
    compliance); the vendored dataset resolves via ensure_cache
    (data/gat_dataset_extended.csv, builder data/pull_gat_inputs.py)
  - Headline mode runs end-to-end and reproduces the published
    numbers (FULL 11.00% CAGR / -11.86% MaxDD; TEST 11.42% / -7.06%)
    within tight tolerance — this is a verified replication, so the
    bounds are exact, not just sane
  - Runner accounting: (B.shift(1) * (X - 1)) reproduces the
    standalone equity exactly (the tail signal row exists so the
    runner's shift can evaluate the final holding month)
  - Weight invariants: every B row sums to 1.0, weights in [0, 1]

Run: python3 tests/test_gat.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import strategy_gat as gat  # noqa: E402
from strategy_gat import Gat  # noqa: E402

MODES = {"gat_main", "gat_topk", "gat_k5", "gat_theta0"}


def _stats(eq: pd.Series):
    """Monthly-return stats on an equity curve (CAGR / plain Sharpe /
    MaxDD) — same convention as the strategy's standalone validation:
    CAGR from the raw cumprod (starting wealth 1.0 before the first
    month), NOT from an equity re-based to its first value (that
    would drop the first month's return)."""
    eq = eq.dropna()
    yrs = len(eq) / 12.0
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0) if yrs > 0 else 0.0
    r = eq.pct_change().dropna()
    sharpe = float(r.mean() / r.std() * np.sqrt(12)) if r.std() > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return cagr, sharpe, maxdd


def main():
    # 1. Registry + construction + copy semantics
    assert hasattr(gat, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    assert set(gat.MODE_REGISTRY.keys()) == MODES, f"unexpected modes: {sorted(gat.MODE_REGISTRY.keys())}"
    for mode in sorted(MODES):
        algo = Gat.from_registry(mode)
        assert algo.mode == mode
        assert len(algo.tickers) == 16, f"{mode}: expected 16 ticker roles, got {len(algo.tickers)}"
        assert len(algo.risky) == 15 and algo.cash == "BIL", f"{mode}: universe must be 15 risky + BIL cash"
        algo.config["tickers"]["_probe"] = "X"
        assert "_probe" not in gat.MODE_REGISTRY[mode]["tickers"], f"{mode}: registry alias leak via from_registry"
        print(f"{mode}: constructed OK")

    # 2. Declare-then-use compliance
    assert hasattr(gat, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert "gat_dataset_extended.csv" in gat.DATA_SOURCES["csv"], f"unexpected DATA_SOURCES: {gat.DATA_SOURCES}"
    assert getattr(Gat, "SELF_LOADING", False) is True, "SELF_LOADING must be True (self-loads vendored dataset)"
    print("declare-then-use OK")

    # 3. Headline mode end-to-end; verified-replication bounds
    algo = Gat.from_registry("gat_main")
    res = algo.run()
    eq = res.equity.dropna()
    assert len(eq) == 263, f"equity must cover 263 holding months, got {len(eq)}"
    assert str(eq.index[0].date()) == "2004-02-29", f"first holding month must be 2004-02-29, got {eq.index[0].date()}"
    assert str(eq.index[-1].date()) == "2025-12-31", f"last holding month must be 2025-12-31, got {eq.index[-1].date()}"
    cagr, sharpe, maxdd = _stats(eq)
    assert abs(cagr - 0.1100) < 0.002, f"FULL CAGR must reproduce published 11.00%, got {cagr:.2%}"
    assert abs(maxdd - (-0.1186)) < 0.002, f"FULL MaxDD must reproduce published -11.86%, got {maxdd:.2%}"
    assert len(res.defensive_months) == 17, (
        f"gat_main must fire the defensive branch 17 months, got {len(res.defensive_months)}"
    )
    print(
        f"gat_main run OK: FULL CAGR={cagr:.2%} Sharpe={sharpe:.2f} "
        f"MaxDD={maxdd:.2%} defensive={len(res.defensive_months)}m"
    )
    # TEST window (locked, primary claim): 11.42% / -7.06%.
    r_test = res.port_ret.loc["2021-01-01":"2025-12-31"]
    eq_test = (1.0 + r_test).cumprod()
    cagr_t, _, maxdd_t = _stats(eq_test)
    assert abs(cagr_t - 0.1142) < 0.002, f"TEST CAGR must reproduce published 11.42%, got {cagr_t:.2%}"
    assert abs(maxdd_t - (-0.0706)) < 0.002, f"TEST MaxDD must reproduce published -7.06%, got {maxdd_t:.2%}"
    print(f"gat_main TEST OK: CAGR={cagr_t:.2%} MaxDD={maxdd_t:.2%}")

    # 4. Runner accounting: (B.shift(1) * (X - 1)) reproduces the
    # standalone equity exactly on the shared index (no slippage, no
    # cost model — the runner recomputes from B/X only, so equality
    # must hold to numerical precision).
    B, X = res.B, res.X
    port = (B.shift(1) * (X - 1)).sum(axis=1).dropna()
    eq2 = (1 + port).cumprod()
    common = eq.index.intersection(eq2.index)
    assert len(common) == 263, f"runner accounting must cover all 263 holding months, got {len(common)}"
    diff = ((eq2.loc[common] / eq2.loc[common].iloc[0]) - (eq.loc[common] / eq.loc[common].iloc[0])).abs().max()
    assert diff < 1e-9, f"runner accounting diverges from standalone: {diff:.3e}"
    print(f"runner accounting OK (max diff {diff:.3e})")

    # 5. Weight invariants: every B row sums to 1.0 (triplet 1/3 each,
    # defensive 0.5/0.5, cash 1.0 — including the 2025-12 tail signal
    # row, whose holding month is out of sample).
    assert len(B) == 264, f"B must carry 264 signal rows (263 + tail), got {len(B)}"
    rowsum = B.sum(axis=1)
    assert float((rowsum - 1.0).abs().max()) < 1e-9, (
        f"rows do not sum to 1: max dev {float((rowsum - 1.0).abs().max())}"
    )
    assert float(B.min().min()) >= -1e-9 and float(B.max().max()) <= 1.0 + 1e-9, (
        f"weights outside [0, 1]: min {float(B.min().min())} max {float(B.max().max())}"
    )
    print("weight invariants OK (264 rows, all sum to 1.0, weights in [0, 1])")

    print("ALL GAT TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
