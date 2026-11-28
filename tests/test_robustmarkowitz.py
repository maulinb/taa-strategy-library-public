#!/usr/bin/env python3
"""CI test for strategy_robustmarkowitz.py (Victoria-Feser 2000,
"Robust Portfolio Selection").

Validates:
  - All three modes construct via from_registry()
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use compliance)
  - The pinned daily panel is present
  - The headline mode (robustmv) runs end-to-end and its results are sane
    (bounds, not exact values — numbers drift as data updates)
  - The runner B/X contract: returns rebuilt from the result's B/X
    (B.shift(1), Convention A) match the mode's own monthly returns

Run: python3 tests/test_robustmarkowitz.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np

import strategy_robustmarkowitz as rm


def main():
    # 1. Registry + construction
    assert hasattr(rm, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    modes = list(rm.MODE_REGISTRY.keys())
    assert set(modes) == {"robustmv", "classicalmv", "robustmv_lowrisk"}, f"unexpected modes: {modes}"
    for mode in modes:
        algo = rm.RobustMarkowitz.from_registry(mode)
        print(f"{mode}: constructed OK")

    # 2. Declare-then-use compliance
    assert hasattr(rm, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert rm.DATA_SOURCES["csv"] == ["robustmarkowitz_daily.csv"], f"unexpected DATA_SOURCES: {rm.DATA_SOURCES}"
    assert getattr(rm.RobustMarkowitz, "SELF_LOADING", False) is True, (
        "SELF_LOADING must be True (self-loads the pinned daily panel)"
    )

    # 3. Data file present
    assert os.path.exists(rm.DAILY_CACHE), f"missing pinned panel: {rm.DAILY_CACHE}"
    print(f"pinned panel present: {rm.DAILY_CACHE}")

    # 4. End-to-end run on the headline mode; sanity-check results
    algo = rm.RobustMarkowitz.from_registry("robustmv")
    res = algo.run(None)
    port_ret = res.port_ret.dropna()
    assert len(port_ret) > 150, f"monthly return series too short: {len(port_ret)}"
    eq = (1.0 + port_ret).cumprod()
    cagr = float(eq.iloc[-1] ** (12.0 / len(port_ret)) - 1.0)
    assert 0.0 < cagr < 0.35, f"CAGR out of sane range: {cagr:.2%}"
    sharpe = float(port_ret.mean() / port_ret.std() * np.sqrt(12.0))
    assert 0.0 < sharpe < 2.5, f"Sharpe out of sane range: {sharpe:.2f}"
    maxdd = float((eq / eq.cummax() - 1.0).min())
    assert -0.6 < maxdd < 0, f"MaxDD out of sane range: {maxdd:.2%}"
    print(f"robustmv run OK: CAGR={cagr:.2%} Sharpe={sharpe:.2f} MaxDD={maxdd:.2%} (n={len(port_ret)}m)")

    # 5. Runner B/X contract: rebuild returns from B/X exactly as the
    # runner does and compare with the mode's own returns.
    recon = ((res.X - 1.0) * res.B.shift(1)).sum(axis=1).dropna()
    common = recon.index.intersection(port_ret.index)
    diff = float((recon.loc[common] - port_ret.loc[common]).abs().max())
    assert len(common) == len(port_ret), f"B/X rebuild covers {len(common)} of {len(port_ret)} months"
    assert diff < 1e-9, f"B/X rebuild mismatch: max diff {diff:.2e}"
    print(f"B/X rebuild OK: max |recon - port_ret| = {diff:.2e} over {len(common)} months")

    print("ALL ROBUSTMARKOWITZ TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
