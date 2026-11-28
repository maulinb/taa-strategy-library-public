#!/usr/bin/env python3
"""CI test for strategy_eomtreas.py (Hartley & Schwarz 2019, EOM Treasury).

Validates:
  - All 6 modes construct via from_registry()
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use compliance)
  - The strategy runs end-to-end on data/taa_prices.csv
  - Headline results are sane (positive CAGR, finite Sharpe, bounded drawdown)

Run: python3 tests/test_eomtreas.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import strategy_eomtreas as et


def main():
    # 1. Registry + construction
    assert hasattr(et, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    modes = list(et.MODE_REGISTRY.keys())
    assert set(modes) == {
        "eom_ief3",
        "eom_ief2",
        "eom_ief5",
        "eom_tlt2",
        "eom_tlt3",
        "eom_shy3",
    }, f"unexpected modes: {modes}"
    for mode in modes:
        algo = et.EomtreasAlgo.from_registry(mode)
        print(f"{mode}: constructed OK")

    # 2. Declare-then-use compliance
    assert hasattr(et, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert set(et.DATA_SOURCES.get("yahoo", ())) == {"IEF", "TLT", "SHY", "BIL"}, (
        f"unexpected DATA_SOURCES: {et.DATA_SOURCES}"
    )
    assert getattr(et.EomtreasAlgo, "SELF_LOADING", False) is True, (
        "SELF_LOADING must be True (self-loads data/taa_prices.csv)"
    )

    # 3. Data file present (ensure_cache is a no-op when it exists)
    assert os.path.exists("data/taa_prices.csv"), "missing data file: data/taa_prices.csv"
    print("data file: data/taa_prices.csv present")

    # 4. End-to-end run on the headline mode; sanity-check results
    algo = et.EomtreasAlgo.from_registry("eom_ief3")
    res = algo.run(None)
    eq = res.equity.dropna()
    assert len(eq) > 1000, f"equity too short: {len(eq)}"
    assert (eq > 0).all(), "equity must stay positive"
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (252 / len(eq)) - 1
    assert 0.005 < cagr < 0.10, f"CAGR out of sane range: {cagr:.2%}"
    rets = eq.pct_change().dropna()
    sharpe = rets.mean() / rets.std() * (252**0.5)
    assert 0.3 < sharpe < 2.5, f"Sharpe out of sane range: {sharpe:.2f}"
    maxdd = (eq / eq.cummax() - 1).min()
    assert -0.6 < maxdd < 0, f"MaxDD out of sane range: {maxdd:.2%}"
    print(f"eom_ief3 run OK: CAGR={cagr:.2%} Sharpe={sharpe:.2f} MaxDD={maxdd:.2%}")

    print("ALL EOMTREAS TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
