#!/usr/bin/env python3
"""CI test for strategy_growthdef.py (Xiong 2026, arXiv:2605.20636,
"Continuous Timing Signals for Growth-Defensive Style Allocation").

Validates:
  - All three modes construct via from_registry()
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use compliance)
  - The strategy runs end-to-end (G/D ETFs from repo panel, TNX via ensure_cache)
  - Headline results are sane (positive CAGR, finite Sharpe, bounded drawdown)

Run: python3 tests/test_growthdef.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import strategy_growthdef as gd


def main():
    # 1. Registry + construction
    assert hasattr(gd, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    modes = list(gd.MODE_REGISTRY.keys())
    assert set(modes) == {"growthdef_smooth", "growthdef_5050", "growthdef_100G"}, f"unexpected modes: {modes}"
    for mode in modes:
        algo = gd.GrowthDef.from_registry(mode)
        print(f"{mode}: constructed OK")

    # 2. Declare-then-use compliance
    assert hasattr(gd, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert getattr(gd.GrowthDef, "SELF_LOADING", False) is True, "SELF_LOADING must be True (self-loads daily data)"

    # 3. Data files present (TNX auto-built via ensure_cache if missing)
    from data.ensure_cache import ensure_cache

    p = ensure_cache("tnx_daily.csv")
    assert os.path.exists(p), f"missing data file: {p}"
    print("data files: tnx_daily.csv present")

    # 4. End-to-end run on the headline mode; sanity-check results
    algo = gd.GrowthDef.from_registry("growthdef_smooth")
    res = algo.run()
    eq = res._equity.dropna()
    assert len(eq) > 500, f"equity too short: {len(eq)}"
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (252 / len(eq)) - 1
    assert 0.05 < cagr < 0.35, f"CAGR out of sane range: {cagr:.2%}"
    rets = eq.pct_change().dropna()
    sharpe = rets.mean() / rets.std() * (252**0.5)
    assert 0.3 < sharpe < 2.5, f"Sharpe out of sane range: {sharpe:.2f}"
    maxdd = (eq / eq.cummax() - 1).min()
    assert -0.6 < maxdd < 0, f"MaxDD out of sane range: {maxdd:.2%}"
    print(f"growthdef_smooth run OK: CAGR={cagr:.2%} Sharpe={sharpe:.2f} MaxDD={maxdd:.2%}")

    print("ALL GROWTHDEF TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
