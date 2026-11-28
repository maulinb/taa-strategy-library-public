#!/usr/bin/env python3
"""CI test for the PROMOTED root file strategy_asymstickynco.py.

The root file carries only the two Table I modes (paper_author,
plain_nco_paper). The other five grid cells stay in
research/sandbox/sandbox_strategy_asymstickynco.py (tested by
tests/test_asymstickynco.py).

Checks:
  - Both modes construct via from_registry without aliasing
  - DATA_SOURCES and SELF_LOADING declared
  - paper_author headline reproduces Table I on the pinned panel
    (13.3124% / 0.628 / -14.2223%, 4 switches) within 1e-8
    (cross-machine BLAS residue; see tests/test_asymstickynco.py)
  - run() returns an AlgoResult with .B/.X and the B/X rebuild
    matches the mode's own returns exactly

Run: python3 tests/test_asymstickynco_promoted.py
"""

from __future__ import annotations

import os
import sys

# Before NumPy: same BLAS pin the strategy applies.
for _thr_key in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "RAYON_NUM_THREADS",
):
    os.environ[_thr_key] = "1"

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "research", "sandbox"))

os.environ.setdefault("TAA_OFFLINE", "1")
os.environ.setdefault("SKIP_PLOTS", "1")
os.environ.setdefault("TAA_SKIP_FRESHNESS", "1")

from litscan_common import runner_simple_returns  # noqa: E402

import strategy_asymstickynco as m  # noqa: E402

# Pinned-panel headline, 2026-11-10 (paper_author). plain_nco_paper is
# 10.5080% / 0.571 / -14.4819% on the same panel.
PAPER_CAGR = 0.13312393413093004
PAPER_SHARPE = 0.624470022880899
PAPER_MAXDD = -0.1422227228404912


def main() -> int:
    assert set(m.ASYMSTICKYNCO_MODE_REGISTRY) == {"paper_author", "plain_nco_paper"}, sorted(
        m.ASYMSTICKYNCO_MODE_REGISTRY
    )
    for mode in ("paper_author", "plain_nco_paper"):
        algo = m.AsymStickyNCO.from_registry(mode)
        assert algo.config is not m.ASYMSTICKYNCO_MODE_REGISTRY[mode]
        assert algo.config["tickers"] is not m.ASYMSTICKYNCO_MODE_REGISTRY[mode]["tickers"]
        print(f"{mode}: constructed OK")
    assert m.DATA_SOURCES.get("csv") == ["taa_prices.csv", "asymstickynco_monthly.csv"]
    assert m.AsymStickyNCO.SELF_LOADING is True

    for mode in ("paper_author", "plain_nco_paper"):
        res = m.AsymStickyNCO.from_registry(mode).run()
        assert type(res).__name__ == "AlgoResult", (mode, type(res).__name__)
        assert hasattr(res, "B") and hasattr(res, "X"), mode
        rebuilt = (res.B.shift(1) * (res.X - 1.0)).sum(axis=1, min_count=1).dropna()
        own = runner_simple_returns(res).dropna()
        assert float((rebuilt - own).abs().max()) == 0.0, mode
        print(f"{mode}: run() returns AlgoResult, B/X rebuild exact, switches={res.n_switches}")

    res = m.AsymStickyNCO.from_registry("paper_author").run()
    assert len(res.port_ret) == 65
    assert res.n_switches == 4
    eq = (1.0 + res.port_ret).cumprod()
    cagr = float(eq.iloc[-1] ** (12.0 / len(res.port_ret)) - 1.0)
    _, _, rf = m._load_monthly()
    exc = res.port_ret - rf.reindex(res.port_ret.index)
    sharpe = float(exc.mean() / exc.std() * (12.0**0.5))
    maxdd = float((eq / eq.cummax() - 1.0).min())
    assert abs(cagr - PAPER_CAGR) < 1e-8, cagr
    assert abs(sharpe - PAPER_SHARPE) < 1e-8, sharpe
    assert abs(maxdd - PAPER_MAXDD) < 1e-8, maxdd
    print(
        f"paper_author pinned: CAGR={cagr:.4%} Sharpe={sharpe:.3f} "
        f"MaxDD={maxdd:.2%} switches=4 (Table I 13.41%/0.63/-14.22%)"
    )
    print("ALL PROMOTED ASYM TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
