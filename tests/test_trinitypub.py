#!/usr/bin/env python3
"""CI test for strategy_trinitypub.py (Faber Trinity As Published,
dynamic-only mode, via BestFolio — labeled reconstruction, PARTIAL).

Validates:
  - Only the promoted mode exists: trinity_dynamic (the 50/50 blend
    trinity_pub was measured at 7.72%/0.970/-14.22% but NOT promoted)
  - Mode constructs via from_registry(), with .copy() semantics
    (mutating an instance's config never leaks into the registry)
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use
    compliance); the scoutd daily panel resolves via ensure_cache
    (data/scoutd_oct2026_daily.parquet)
  - Dynamic mode runs end-to-end and reproduces the standalone
    numbers (8.45% CAGR / -9.90% MaxDD, 217 months) within tight
    tolerance — the parquet is frozen, so the bounds are exact,
    not just sane
  - Runner accounting: the synthetic single-column B/X
    (B = 1.0 on "TRINITYPUB", X = 1 + net monthly return; etfrot
    precedent) reproduces the standalone net equity exactly
  - Weight invariants on the REAL decision weights (res.weights):
    every row sums to 1.0, weights in [0, 1], sleeves are 0/0.2

Run: python3 tests/test_trinitypub.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import strategy_trinitypub as tp  # noqa: E402
from strategy_trinitypub import TrinityPubAlgo  # noqa: E402

MODES = {"trinity_dynamic"}


def _stats(eq: pd.Series):
    """Monthly-return stats on an equity curve (CAGR / plain Sharpe /
    MaxDD) — same convention as the strategy's standalone validation:
    CAGR from the raw cumprod over n/12 years."""
    eq = eq.dropna()
    yrs = len(eq) / 12.0
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0) if yrs > 0 else 0.0
    r = eq.pct_change().dropna()
    sharpe = float(r.mean() / r.std() * np.sqrt(12)) if r.std() > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return cagr, sharpe, maxdd


def main():
    # 1. Registry: dynamic-only — the blend must NOT be present.
    assert hasattr(tp, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    assert set(tp.MODE_REGISTRY.keys()) == MODES, f"unexpected modes: {sorted(tp.MODE_REGISTRY.keys())}"
    assert "trinity_pub" not in tp.MODE_REGISTRY, "trinity_pub (50/50 blend) must not be promoted"
    for mode in sorted(MODES):
        algo = TrinityPubAlgo.from_registry(mode)
        assert algo.mode == mode
        assert len(algo.config["tickers"]) == 11, f"{mode}: expected 11 ticker roles, got {len(algo.config['tickers'])}"
        assert algo.config["tickers"]["cash"] == "BIL", f"{mode}: cash role must be BIL"
        algo.config["tickers"]["_probe"] = "X"
        assert "_probe" not in tp.MODE_REGISTRY[mode]["tickers"], f"{mode}: registry alias leak via from_registry"
        print(f"{mode}: constructed OK")
    try:
        TrinityPubAlgo.from_registry("trinity_pub")
        raise AssertionError("from_registry('trinity_pub') must raise")
    except ValueError:
        print("trinity_pub correctly rejected")

    # 2. Declare-then-use compliance
    assert hasattr(tp, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert "scoutd_oct2026_daily.parquet" in tp.DATA_SOURCES["parquet"], f"unexpected DATA_SOURCES: {tp.DATA_SOURCES}"
    assert getattr(TrinityPubAlgo, "SELF_LOADING", False) is True, "SELF_LOADING must be True (self-loads scoutd panel)"
    print("declare-then-use OK")

    # 3. Headline mode end-to-end; standalone numbers reproduced.
    algo = TrinityPubAlgo.from_registry("trinity_dynamic")
    res = algo.run()
    eq = res.equity.dropna()
    assert len(eq) == 217, f"equity must cover 217 holding months, got {len(eq)}"
    assert str(eq.index[0].date()) == "2008-10-31", f"first holding month must be 2008-10-31, got {eq.index[0].date()}"
    cagr, sharpe, maxdd = _stats(eq)
    assert abs(cagr - 0.0845) < 0.002, f"CAGR must reproduce standalone 8.45%, got {cagr:.2%}"
    assert abs(sharpe - 1.035) < 0.01, f"Sharpe must reproduce standalone 1.035, got {sharpe:.3f}"
    assert abs(maxdd - (-0.0990)) < 0.002, f"MaxDD must reproduce standalone -9.90%, got {maxdd:.2%}"
    assert abs(res.cash_frac - 0.295) < 0.005, f"cash-sleeve fraction must be 29.5%, got {res.cash_frac:.1%}"
    print(f"trinity_dynamic run OK: CAGR={cagr:.2%} Sharpe={sharpe:.3f} MaxDD={maxdd:.2%} cash={res.cash_frac:.1%}")

    # 4. Runner accounting: synthetic (B.shift(1) * (X - 1)) reproduces
    # the standalone net equity exactly (first row's standalone return
    # is 0, so the shift dropping it is a no-op after rebasing).
    B, X = res.B, res.X
    assert list(B.columns) == ["TRINITYPUB"] and list(X.columns) == ["TRINITYPUB"], (
        f"synthetic B/X must be single-column TRINITYPUB, got {list(B.columns)} / {list(X.columns)}"
    )
    assert float((B - 1.0).abs().max().max()) == 0.0, "synthetic B must be constant 1.0"
    port = (B.shift(1) * (X - 1)).sum(axis=1).dropna()
    eq2 = (1 + port).cumprod()
    common = eq.index.intersection(eq2.index)
    # 217: the shifted first row sums to 0.0 (all-NaN row -> 0 via
    # skipna), matching the standalone's 0 first-month return.
    assert len(common) == 217, f"runner accounting must cover all 217 months, got {len(common)}"
    diff = ((eq2.loc[common] / eq2.loc[common].iloc[0]) - (eq.loc[common] / eq.loc[common].iloc[0])).abs().max()
    assert diff < 1e-9, f"runner accounting diverges from standalone: {diff:.3e}"
    print(f"runner accounting OK (max diff {diff:.3e})")

    # 5. Weight invariants on the REAL decision weights: every row sums
    # to 1.0 (216 decision rows: one per holding month after the first),
    # weights in [0, 1], sleeves are 0 or 0.2.
    W = res.weights
    assert len(W) == 216, f"weights must carry 216 decision rows, got {len(W)}"
    rowsum = W.sum(axis=1)
    assert float((rowsum - 1.0).abs().max()) < 1e-9, (
        f"rows do not sum to 1: max dev {float((rowsum - 1.0).abs().max())}"
    )
    assert float(W.min().min()) >= -1e-9 and float(W.max().max()) <= 1.0 + 1e-9, (
        f"weights outside [0, 1]: min {float(W.min().min())} max {float(W.max().max())}"
    )
    vals = np.unique(np.round(W.values, 9))
    assert set(vals.tolist()) <= {0.0, 0.2, 0.4, 0.6, 0.8, 1.0}, (
        f"sleeves must be 0/0.2 multiples (BIL sums failed sleeves), got {vals}"
    )
    print("weight invariants OK (216 rows, all sum to 1.0, sleeves 0/0.2 multiples)")

    print("ALL TRINITYPUB TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
