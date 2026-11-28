#!/usr/bin/env python3
"""CI test for strategy_carter12_2026.py (Carter "The 12% Solution" 2026 update).

Validates:
  - The single mode constructs via from_registry()
  - DATA_SOURCES is declared and covers the mode's universe
  - The strategy runs end-to-end and exposes the runner contract (.B, .X)
  - Weights sum to 1.0 when active, and headline results are sane
    (loose bounds, not exact values, which drift as data updates)

Run: python3 tests/test_carter12_2026.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np

import strategy_carter12_2026 as c12


def main():
    # 1. Registry + construction
    assert hasattr(c12, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    modes = list(c12.MODE_REGISTRY.keys())
    assert modes == ["carter12_2026"], f"unexpected modes: {modes}"
    algo = c12.Carter122026.from_registry("carter12_2026")
    print("carter12_2026: constructed OK")

    # 2. Declare-then-use compliance
    assert hasattr(c12, "DATA_SOURCES"), "DATA_SOURCES missing"
    declared = set()
    for vals in c12.DATA_SOURCES.values():
        declared.update(vals)
    for t in algo.required_tickers():
        assert t in declared, f"ticker {t} not in DATA_SOURCES"
    print(f"DATA_SOURCES: covers all {len(algo.required_tickers())} tickers")

    # 3. End-to-end run; runner contract (.B and .X)
    res = algo.run(None)
    assert hasattr(res, "B") and hasattr(res, "X"), "result lacks .B/.X"
    assert res.B is not None and res.X is not None, ".B/.X is None"
    active = res.B.sum(axis=1) > 1e-12
    assert active.any(), "no active weights"
    sums = res.B.loc[active].sum(axis=1)
    assert np.allclose(sums.values, 1.0, atol=1e-9), "weights do not sum to 1.0"
    print(f"runner contract OK: .B {res.B.shape}, .X {res.X.shape}")

    # 4. Headline results are sane (loose bounds)
    port = res.port_rets_.dropna()
    eq = (1.0 + port).cumprod()
    assert len(eq) > 1000, f"equity too short: {len(eq)}"
    n_years = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] / eq.iloc[0]) ** (1.0 / n_years) - 1.0
    rets = eq.pct_change(fill_method=None).dropna()
    sharpe = float(rets.mean() / rets.std() * np.sqrt(252))
    maxdd = float((eq / eq.cummax() - 1.0).min())
    assert 0.0 < cagr < 0.20, f"CAGR out of sane range: {cagr:.2%}"
    assert 0.0 < sharpe < 2.5, f"Sharpe out of sane range: {sharpe:.2f}"
    assert -0.40 < maxdd < 0, f"MaxDD out of sane range: {maxdd:.2%}"
    print(f"carter12_2026 run OK: CAGR={cagr:.2%} Sharpe={sharpe:.2f} MaxDD={maxdd:.2%}")

    print("ALL CARTER12_2026 TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
