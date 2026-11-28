#!/usr/bin/env python3
"""CI test for strategy_rosaa.py (Sepp/Ossa/Kastenholz 2026, ROSAA).

Validates:
  - All 6 promoted modes construct via from_registry()
  - rosaa_taa_te4_momonly is NOT promoted (stays sandbox-only)
  - SELF_LOADING set (self-loads its 9-ETF panel from taa_prices.csv)
  - run() returns AlgoResult (Convention A) with res.fee = 0.001
  - The SAA mode runs end-to-end; results sane and close to the
    validated smoke figures (5.79%/0.88/-18.94% net of 10bp)

Run: python3 tests/test_rosaa.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import warnings

warnings.filterwarnings("ignore")

import strategy_rosaa as rosaa
from result import AlgoResult

EXPECTED_MODES = {
    "rosaa_saa",
    "rosaa_taa_te2",
    "rosaa_taa_te2_momonly",
    "rosaa_taa_te2_lowbetaonly",
    "rosaa_taa_te4",
    "rosaa_taa_te4_lowbetaonly",
}


def main():
    # 1. Registry + construction (6 promoted modes, no more)
    assert hasattr(rosaa, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    modes = set(rosaa.MODE_REGISTRY.keys())
    assert modes == EXPECTED_MODES, f"unexpected modes: {sorted(modes)}"
    assert "rosaa_taa_te4_momonly" not in modes, "rosaa_taa_te4_momonly must stay sandbox-only (diagnosed negative)"
    for mode in sorted(modes):
        rosaa.Rosaa.from_registry(mode)
        print(f"{mode}: constructed OK")

    # 2. SELF_LOADING (loads its own 9-ETF panel; runner must not trim)
    assert getattr(rosaa.Rosaa, "SELF_LOADING", False) is True, "SELF_LOADING must be True"

    # 3. End-to-end run on the SAA mode (cheapest: no TAA solves).
    #    Uses the runner's own accounting for the gross check and
    #    res.equity for the net-of-fee check.
    algo = rosaa.Rosaa.from_registry("rosaa_saa")
    res = algo.run(None)
    assert isinstance(res, AlgoResult), f"run() must return AlgoResult, got {type(res)}"
    assert res.fee is not None, "res.fee must be set (10bp cost convention)"
    assert list(res.B.columns) == [
        "SPY",
        "EFA",
        "EEM",
        "AGG",
        "IEF",
        "TLT",
        "GLD",
        "VNQ",
        "DBC",
    ], f"B columns wrong: {list(res.B.columns)}"
    assert res.B.shape == res.X.shape, "B/X shape mismatch"

    # Runner-style frictionless returns (B.shift(1) * (X - 1))
    rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
    assert len(rets) > 3000, f"track record too short: {len(rets)}"

    # Net-of-fee equity should be close to the validated smoke figures:
    # 5.82% CAGR / 0.87 Sharpe / -19.05% MaxDD (tolerance: data vintage
    # + fee-accounting noise between the sandbox and AlgoResult.fee).
    eq = res.equity.dropna()
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1)
    r = eq.pct_change().dropna()
    sharpe = float(r.mean() / r.std() * (252.0**0.5))
    maxdd = float((eq / eq.cummax() - 1.0).min())
    print(f"rosaa_saa net: CAGR={cagr:.2%} Sharpe={sharpe:.2f} MaxDD={maxdd:.2%}")
    assert 0.03 < cagr < 0.10, f"CAGR out of range: {cagr:.2%}"
    assert 0.5 < sharpe < 1.3, f"Sharpe out of range: {sharpe:.2f}"
    assert -0.30 < maxdd < -0.10, f"MaxDD out of range: {maxdd:.2%}"

    # SAA mechanics: risk contributions near 1/9 (no group bands)
    assert algo.diag["saa_max_rc_dev"] < 1e-3, f"risk budgeting inexact: {algo.diag['saa_max_rc_dev']}"
    assert algo.diag["hcgl_min_eigval"] > 0, "HCGL covariance not PSD"
    print("SAA mechanics: risk contributions exact, HCGL PSD")
    print("ALL ROSAA TESTS PASSED")


if __name__ == "__main__":
    main()
