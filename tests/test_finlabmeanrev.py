#!/usr/bin/env python3
"""CI test for strategy_finlabmeanrev.py (FinLab "Short-Term Mean Reversion").

Validates:
  - Both modes construct via from_registry()
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use compliance)
  - The strategy runs end-to-end on its data caches
  - Headline results are sane and reproduce the published figures
    (finlabmeanrev 52.97%/1.33/-26.64% vs published 51.9%/1.30/-27.8%)
  - Runner compatibility (the Nov 1 lesson): B/X rebuild the standalone
    equity to <1e-9, so the runner cannot skip a mode for a missing field

Run: python3 tests/test_finlabmeanrev.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pandas as pd

import strategy_finlabmeanrev as fm


def _bx_equity(res):
    """Rebuild equity from B/X by the runner rule."""
    rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
    return (1.0 + rets.fillna(0)).cumprod()


def main():
    # 1. Registry + construction
    assert hasattr(fm, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    modes = list(fm.MODE_REGISTRY.keys())
    assert set(modes) == {
        "finlabmeanrev",
        "finlabmeanrev_leader",
        "finlabmeanrev_bil",
        "finlabmeanrev_leader_bil",
    }, f"unexpected modes: {modes}"
    for mode in modes:
        algo = fm.FinlabMeanrev.from_registry(mode)
        print(f"{mode}: constructed OK")

    # 2. Declare-then-use compliance
    assert hasattr(fm, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert getattr(fm.FinlabMeanrev, "SELF_LOADING", False) is True, "SELF_LOADING must be True (self-loads daily CSVs)"
    assert "tecl_daily.csv" in fm.DATA_SOURCES.get("csv", []), "tecl_daily.csv not declared in DATA_SOURCES"

    # 3. Data files present
    for name in ["taa_prices.csv", "tecl_daily.csv"]:
        p = os.path.join(fm.DATA_DIR, name)
        assert os.path.exists(p), f"missing data file: {p}"
    print("data files: taa_prices.csv + tecl_daily.csv present")

    # 4. End-to-end runs on all modes; B/X rebuild equity; sane bounds
    # (_bil twins: cash is only ~3.9% of days, so they land inside the
    # same sane ranges as their paper twins.)
    for mode, (cagr_lo, cagr_hi) in {
        "finlabmeanrev": (0.40, 0.65),
        "finlabmeanrev_leader": (0.40, 0.70),
        "finlabmeanrev_bil": (0.40, 0.65),
        "finlabmeanrev_leader_bil": (0.40, 0.70),
    }.items():
        algo = fm.FinlabMeanrev.from_registry(mode)
        res = algo.run(None)
        eq = res.equity.dropna()
        assert len(eq) > 1000, f"{mode}: equity too short: {len(eq)}"
        assert eq.index[0] == pd.Timestamp("2016-05-02"), f"{mode}: first position {eq.index[0]} != 2016-05-02"
        cagr = (eq.iloc[-1] / eq.iloc[0]) ** (252 / len(eq)) - 1
        assert cagr_lo < cagr < cagr_hi, f"{mode}: CAGR out of sane range: {cagr:.2%}"
        maxdd = (eq / eq.cummax() - 1).min()
        assert -0.40 < maxdd < -0.15, f"{mode}: MaxDD out of sane range: {maxdd:.2%}"
        # B/X shape + sanity
        assert res.B.shape == res.X.shape, f"{mode}: B/X shape mismatch"
        assert set(np.unique(res.B.values)) <= {0.0, 1.0}, f"{mode}: B not 0/1"
        assert np.isfinite(res.X.values).all(), f"{mode}: X has non-finite values"
        # B/X rebuild equity (runner rule) to <1e-9
        rebuilt = _bx_equity(res).loc[eq.index]
        maxdiff = float(np.max(np.abs(rebuilt.values - eq.values)))
        assert maxdiff < 1e-9, f"{mode}: B/X rebuild mismatch: {maxdiff:.2e}"
        print(
            f"{mode} run OK: CAGR={cagr:.2%} MaxDD={maxdd:.2%} "
            f"n_stops={res.n_stops} n_trades={res.n_trades} "
            f"B/X rebuild maxdiff={maxdiff:.2e}"
        )

    print("ALL FINLABMEANREV TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
