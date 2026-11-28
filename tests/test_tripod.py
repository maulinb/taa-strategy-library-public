#!/usr/bin/env python3
"""CI test for strategy_tripod.py (imtaehyun/tripod-signal, GitHub 2026).

Validates:
  - All modes construct via from_registry()
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use compliance)
  - The headline mode runs end-to-end on data/taa_prices.csv
  - Headline results are sane (SANE-BOUNDS only, never exact values,
    which drift as data updates)

Run: python3 tests/test_tripod.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import strategy_tripod as tp


def _sane_bounds(mode, res):
    eq = res.equity.dropna()
    assert len(eq) > 1000, f"{mode}: equity too short: {len(eq)}"
    assert (eq > 0).all(), f"{mode}: non-positive equity"
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (252 / len(eq)) - 1
    assert 0.0 < cagr < 0.60, f"{mode}: CAGR out of sane range: {cagr:.2%}"
    rets = eq.pct_change().dropna()
    sharpe = rets.mean() / rets.std() * (252**0.5)
    assert 0.0 < sharpe < 2.5, f"{mode}: Sharpe out of sane range: {sharpe:.2f}"
    maxdd = (eq / eq.cummax() - 1).min()
    assert -0.80 < maxdd < 0, f"{mode}: MaxDD out of sane range: {maxdd:.2%}"
    print(f"{mode} run OK: CAGR={cagr:.2%} Sharpe={sharpe:.2f} MaxDD={maxdd:.2%}")
    return cagr, sharpe, maxdd


def main():
    # 1. Registry + construction
    assert hasattr(tp, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    modes = list(tp.MODE_REGISTRY.keys())
    assert set(modes) == {"tripod", "voltarget", "qqq_bh"}, f"unexpected modes: {modes}"
    for mode in modes:
        algo = tp.TripodAlgo.from_registry(mode)
        print(f"{mode}: constructed OK")

    # 2. Declare-then-use compliance
    assert hasattr(tp, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert tp.DATA_SOURCES.get("csv") == ["taa_prices.csv"], (
        f"unexpected DATA_SOURCES csv: {tp.DATA_SOURCES.get('csv')}"
    )
    assert getattr(tp.TripodAlgo, "SELF_LOADING", False) is True, (
        "SELF_LOADING must be True (self-loads data/taa_prices.csv)"
    )

    # 3. Data file present
    p = os.path.join(tp._ROOT, "data", "taa_prices.csv")
    assert os.path.exists(p) and os.path.getsize(p) > 0, f"missing data file: {p}"
    print("data file: data/taa_prices.csv present")

    # 4. End-to-end runs; sane bounds only (validated figures, Oct 2026:
    # tripod 26.80%/0.753/-58.17%, voltarget 20.96%/0.790/-36.69% —
    # bounds below are deliberately wide so data-vintage drift passes).
    for mode in modes:
        algo = tp.TripodAlgo.from_registry(mode)
        res = algo.run(None)
        _sane_bounds(mode, res)

    print("ALL TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
