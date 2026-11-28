#!/usr/bin/env python3
"""CI test for strategy_preelection.py (Vojtko & Cisár 2020, Quantpedia
"Pre-Election Drift in the Stock Market").

Validates:
  - All modes construct via from_registry()
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use compliance)
  - The required data cache is present (via ensure_cache, repo-root data/)
  - The headline mode runs end-to-end with sane results
    (CAGR/Sharpe/MaxDD within wide bounds only — never exact values,
    which drift as data updates)

Run: python3 tests/test_preelection.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import strategy_preelection as pre


def main():
    # 1. Registry + construction (every mode, own row — never collapsed)
    assert hasattr(pre, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    modes = list(pre.MODE_REGISTRY.keys())
    assert set(modes) == {"preel_d5d0", "preel_d5d1", "preel_d0"}, f"unexpected modes: {modes}"
    for mode in modes:
        algo = pre.PreelectionAlgo.from_registry(mode)
        assert algo.config == pre.MODE_REGISTRY[mode], f"{mode}: config copy mismatch"
        assert algo.config is not pre.MODE_REGISTRY[mode], f"{mode}: config must be a copy, not the registry dict"
        print(f"{mode}: constructed OK")

    # 2. Declare-then-use compliance
    assert hasattr(pre, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert "GSPC_daily.csv" in pre.DATA_SOURCES.get("csv", []), (
        f"DATA_SOURCES csv must declare GSPC_daily.csv: {pre.DATA_SOURCES}"
    )
    assert getattr(pre.PreelectionAlgo, "SELF_LOADING", False) is True, (
        "SELF_LOADING must be True (self-loads its daily ^GSPC cache)"
    )
    print("DATA_SOURCES + SELF_LOADING: declared OK")

    # 3. Data cache present at repo-root data/
    path = os.path.join(pre._ROOT, "data", "GSPC_daily.csv")
    assert os.path.exists(path) and os.path.getsize(path) > 0, f"missing or empty data cache: {path}"
    print(f"data cache present: {path}")

    # 4. End-to-end run on the headline mode; sanity-check results only
    algo = pre.PreelectionAlgo.from_registry("preel_d5d0")
    res = algo.run(None)
    eq = res.equity.dropna()
    assert len(eq) > 10000, f"equity too short: {len(eq)}"
    assert (eq > 0).all(), "degenerate equity (non-positive value)"
    assert res.n_events >= 35, f"too few election events: {res.n_events}"
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (252 / len(eq)) - 1
    assert 0.0 < cagr < 0.05, f"CAGR out of sane range: {cagr:.2%}"
    rets = eq.pct_change().dropna()
    sharpe = rets.mean() / rets.std() * (252**0.5)
    assert 0.0 < sharpe < 1.5, f"Sharpe out of sane range: {sharpe:.2f}"
    maxdd = (eq / eq.cummax() - 1).min()
    assert -0.15 < maxdd < 0, f"MaxDD out of sane range: {maxdd:.2%}"
    print(f"preel_d5d0 run OK: events={res.n_events} CAGR={cagr:.2%} Sharpe={sharpe:.2f} MaxDD={maxdd:.2%}")

    print("ALL PREELECTION TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
