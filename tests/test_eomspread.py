#!/usr/bin/env python3
"""CI test for strategy_eomspread.py (Quantpedia EOM IYR-SPY spread).

Validates:
  - All modes construct via from_registry()
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use compliance)
  - The strategy runs end-to-end on data/taa_prices.csv
  - Headline results are sane (positive CAGR, finite Sharpe, bounded drawdown)

Run: python3 tests/test_eomspread.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import strategy_eomspread as eom


def main():
    # 1. Registry + construction
    assert hasattr(eom, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    modes = list(eom.MODE_REGISTRY.keys())
    assert set(modes) == {"eom_iyrspx", "eom_iyrspx_qtr", "eom_iveivw"}, f"unexpected modes: {modes}"
    for mode in modes:
        algo = eom.EomspreadAlgo.from_registry(mode)
        assert algo.mode == mode, f"mode mismatch: {algo.mode} != {mode}"
        print(f"{mode}: constructed OK")

    # 2. Declare-then-use compliance
    assert hasattr(eom, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert eom.DATA_SOURCES.get("csv") == ["taa_prices.csv"], f"DATA_SOURCES csv entry unexpected: {eom.DATA_SOURCES}"
    assert sorted(eom.DATA_SOURCES.get("yahoo", [])) == [
        "IVE",
        "IVW",
        "IYR",
        "SPY",
    ], f"DATA_SOURCES yahoo entry unexpected: {eom.DATA_SOURCES}"
    assert getattr(eom.EomspreadAlgo, "SELF_LOADING", False) is True, (
        "SELF_LOADING must be True (self-loads data/taa_prices.csv)"
    )

    # 3. Data file present
    root = os.path.join(os.path.dirname(__file__), "..")
    p = os.path.join(root, "data", "taa_prices.csv")
    assert os.path.exists(p) and os.path.getsize(p) > 0, f"missing data file: {p}"
    print("data file: data/taa_prices.csv present")

    # 4. End-to-end run on the headline mode; sanity-check results
    # (SANE-BOUNDS only — never exact values, which drift with data vintage.)
    algo = eom.EomspreadAlgo.from_registry("eom_iyrspx")
    res = algo.run(None)
    eq = res.equity.dropna()
    assert len(eq) > 1000, f"equity too short: {len(eq)}"
    assert (eq > 0).all(), "equity must stay positive"
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (252 / len(eq)) - 1
    assert 0.0 < cagr < 0.15, f"CAGR out of sane range: {cagr:.2%}"
    rets = eq.pct_change().dropna()
    sharpe = rets.mean() / rets.std() * (252**0.5)
    assert 0.1 < sharpe < 2.0, f"Sharpe out of sane range: {sharpe:.2f}"
    maxdd = (eq / eq.cummax() - 1).min()
    assert -0.40 < maxdd < 0, f"MaxDD out of sane range: {maxdd:.2%}"
    print(f"eom_iyrspx run OK: CAGR={cagr:.2%} Sharpe={sharpe:.2f} MaxDD={maxdd:.2%}")

    print("ALL EOMSPREAD TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
