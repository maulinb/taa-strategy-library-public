#!/usr/bin/env python3
"""CI test for strategy_rosaa.py (Sepp/Ossa/Kastenholz 2026, ROSAA).

Validates:
  - All 6 promoted modes + their 6 `_net` fee twins construct via from_registry()
  - rosaa_taa_te4_momonly is NOT promoted (stays sandbox-only)
  - SELF_LOADING set (self-loads its 9-ETF panel from taa_prices.csv)
  - run() returns AlgoResult (Convention A); res.fee = 0.001 on `_net`
    modes (net of 10bp) and 0.0 on plain modes (gross)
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
    "rosaa_saa_net",
    "rosaa_taa_te2_net",
    "rosaa_taa_te2_momonly_net",
    "rosaa_taa_te2_lowbetaonly_net",
    "rosaa_taa_te4_net",
    "rosaa_taa_te4_lowbetaonly_net",
}


def _fee_is(fee, want):
    # res.fee is a per-asset Series (the AlgoResult setter broadcasts
    # scalars); `res.fee == want` is a boolean Series, so compare
    # element-wise. A plain float compares directly.
    if hasattr(fee, "all"):
        return bool((fee == want).all())
    return fee == want


def main():
    # 1. Registry + construction (6 promoted modes + 6 `_net` fee twins)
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
    #    The `_net` twin charges the 10bp fee; the plain mode is gross.
    #    Uses the runner's own accounting for the gross check and
    #    res.equity for the net-of-fee check.
    algo = rosaa.Rosaa.from_registry("rosaa_saa_net")
    res = algo.run(None)
    assert isinstance(res, AlgoResult), f"run() must return AlgoResult, got {type(res)}"
    assert _fee_is(res.fee, 0.001), f"res.fee must be 0.001 on _net modes (got {res.fee})"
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

    # Gross returns (B.shift(1) * (X - 1)) — length check only; the
    # runner nets the declared res.fee out of these per mode (fee 0 on
    # plain modes, 10bp on `_net` twins).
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
    print(f"rosaa_saa_net: CAGR={cagr:.2%} Sharpe={sharpe:.2f} MaxDD={maxdd:.2%}")
    assert 0.03 < cagr < 0.10, f"CAGR out of range: {cagr:.2%}"
    assert 0.5 < sharpe < 1.3, f"Sharpe out of range: {sharpe:.2f}"
    assert -0.30 < maxdd < -0.10, f"MaxDD out of range: {maxdd:.2%}"

    # Plain mode is gross: fee 0, and its equity must beat the net twin's
    # (the 10bp drag is positive on this track record).
    algo_gross = rosaa.Rosaa.from_registry("rosaa_saa")
    res_gross = algo_gross.run(None)
    assert _fee_is(res_gross.fee, 0.0), f"res.fee must be 0.0 on plain modes (got {res_gross.fee})"
    eq_gross = res_gross.equity.dropna()
    cagr_gross = float(eq_gross.iloc[-1] ** (1.0 / yrs) - 1)
    print(f"rosaa_saa gross: CAGR={cagr_gross:.2%}")
    assert cagr_gross > cagr, "gross CAGR must exceed net CAGR (fee drag > 0)"

    # SAA mechanics: risk contributions near 1/9 (no group bands)
    assert algo.diag["saa_max_rc_dev"] < 1e-3, f"risk budgeting inexact: {algo.diag['saa_max_rc_dev']}"
    assert algo.diag["hcgl_min_eigval"] > 0, "HCGL covariance not PSD"
    print("SAA mechanics: risk contributions exact, HCGL PSD")
    print("ALL ROSAA TESTS PASSED")


if __name__ == "__main__":
    main()
