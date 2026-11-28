#!/usr/bin/env python3
"""CI test for strategy_sadekoom.py (BestFolio "SPY Band Timer +
Out-of-Market (Sadek)", Bill Sadek's 200-day band timer).

Validates:
  - Both modes construct via from_registry()
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use compliance)
  - from_registry() copies the registry entry (no aliasing)
  - The headline mode runs end-to-end on its self-loaded daily data
  - Headline results are sane (positive CAGR, finite Sharpe, bounded
    drawdown) — SANE-BOUNDS checks only, never exact values, which
    drift as data updates

Run: python3 tests/test_sadekoom.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import strategy_sadekoom as sad


def main():
    # 1. Registry + construction
    assert hasattr(sad, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    modes = list(sad.MODE_REGISTRY.keys())
    assert set(modes) == {"sadekoom", "sadektimer"}, f"unexpected modes: {modes}"
    for mode in modes:
        algo = sad.SadekOomAlgo.from_registry(mode)
        print(f"{mode}: constructed OK")

    # 2. Declare-then-use compliance
    assert hasattr(sad, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert sad.DATA_SOURCES.get("csv"), "DATA_SOURCES csv list empty"
    assert getattr(sad.SadekOomAlgo, "SELF_LOADING", False) is True, "SELF_LOADING must be True (self-loads daily CSVs)"
    print("DATA_SOURCES + SELF_LOADING: OK")

    # 3. from_registry() must not alias the shared registry
    algo = sad.SadekOomAlgo.from_registry("sadekoom")
    algo.config["tickers"]["spy"] = "MUTATED"
    assert sad.MODE_REGISTRY["sadekoom"]["tickers"]["spy"] == "SPY", "from_registry aliased MODE_REGISTRY"
    print("from_registry .copy(): OK (registry unaliased)")

    # 4. Data files present (taa_prices.csv read directly; sadekoom_inputs
    #    via ensure_cache, which resolves inside data/)
    root = os.path.join(os.path.dirname(__file__), "..")
    for name in ["taa_prices.csv", "sadekoom_inputs.csv"]:
        p = os.path.join(root, "data", name)
        assert os.path.exists(p) and os.path.getsize(p) > 0, f"missing data file: {p}"
    print("data files: taa_prices.csv + sadekoom_inputs.csv present")

    # 5. End-to-end run on the headline mode; sanity-check results only
    algo = sad.SadekOomAlgo.from_registry("sadekoom")
    res = algo.run(None)
    eq = res.equity.dropna()
    assert len(eq) > 1000, f"equity too short: {len(eq)}"
    assert (eq > 0).all(), "degenerate equity"
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (252 / len(eq)) - 1
    assert 0.05 < cagr < 0.20, f"CAGR out of sane range: {cagr:.2%}"
    rets = eq.pct_change().dropna()
    sharpe = rets.mean() / rets.std() * (252**0.5)
    assert 0.3 < sharpe < 2.5, f"Sharpe out of sane range: {sharpe:.2f}"
    maxdd = (eq / eq.cummax() - 1).min()
    assert -0.6 < maxdd < 0, f"MaxDD out of sane range: {maxdd:.2%}"
    print(f"sadekoom run OK: CAGR={cagr:.2%} Sharpe={sharpe:.2f} MaxDD={maxdd:.2%}")

    print("ALL SADEKOOM TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
