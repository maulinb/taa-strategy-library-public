#!/usr/bin/env python3
"""CI test for strategy_aipullback.py (Quantpedia AI-assisted pullback, 2026).

Validates:
  - All modes construct via from_registry()
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use compliance)
  - The headline mode runs end-to-end on data/taa_prices.csv
  - Headline results are sane (SANE-BOUNDS checks only -- never exact
    values, which drift as data updates)

Run: python3 tests/test_aipullback.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import strategy_aipullback as ap


def main():
    # 1. Registry + construction
    assert hasattr(ap, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    modes = list(ap.MODE_REGISTRY.keys())
    assert set(modes) == {
        "dyn_ew_2d",
        "dyn_ew_3d",
        "voltarget_2d",
        "voltarget_3d",
        "ew_bh",
    }, f"unexpected modes: {modes}"
    for mode in modes:
        algo = ap.AipullbackAlgo.from_registry(mode)
        print(f"{mode}: constructed OK")

    # 2. Declare-then-use compliance
    assert hasattr(ap, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert set(ap.DATA_SOURCES["yahoo"]) == {
        "SPY",
        "EEM",
        "IEF",
        "FXE",
        "GLD",
        "DBC",
    }, f"unexpected yahoo tickers: {ap.DATA_SOURCES['yahoo']}"
    assert "taa_prices.csv" in ap.DATA_SOURCES["csv"], (
        f"taa_prices.csv missing from DATA_SOURCES csv: {ap.DATA_SOURCES['csv']}"
    )
    assert getattr(ap.AipullbackAlgo, "SELF_LOADING", False) is True, (
        "SELF_LOADING must be True (self-loads data/taa_prices.csv)"
    )

    # 3. End-to-end run on the headline mode; sanity-check results only
    algo = ap.AipullbackAlgo.from_registry("dyn_ew_2d")
    res = algo.run(None)
    eq = res.equity.dropna()
    assert len(eq) > 1000, f"equity too short: {len(eq)}"
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (252 / len(eq)) - 1
    assert 0.0 < cagr < 0.25, f"CAGR out of sane range: {cagr:.2%}"
    rets = eq.pct_change().dropna()
    sharpe = rets.mean() / rets.std() * (252**0.5)
    assert 0.3 < sharpe < 2.0, f"Sharpe out of sane range: {sharpe:.2f}"
    maxdd = (eq / eq.cummax() - 1).min()
    assert -0.6 < maxdd < 0, f"MaxDD out of sane range: {maxdd:.2%}"
    assert 0.2 < res.invested_ratio < 0.7, f"invested ratio out of sane range: {res.invested_ratio:.3f}"
    print(f"dyn_ew_2d run OK: CAGR={cagr:.2%} Sharpe={sharpe:.2f} MaxDD={maxdd:.2%} invested={res.invested_ratio:.1%}")

    print("ALL AIPULLBACK TESTS PASSED")
    print("ALL TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
