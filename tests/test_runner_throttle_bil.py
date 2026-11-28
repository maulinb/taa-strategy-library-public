#!/usr/bin/env python3
"""CI test for the runner #106 synthetic-BIL fix (Oct 31, 2026).

Background: the Oct 30 full run printed `OK EquityManagedFutures
[equitymf_70_30] CAGR=inf`. Root cause was a units bug in
run_all_strategies.py: the stress throttle adds a synthetic BIL column
to B, and the #106 block appended BIL's RAW prices (~80) into X, a
frame of price relatives (~1.0). The return formula then read ~79 as
a ~7900% daily return on the cash weight. The fix converts appended
series to price relatives and fails loudly on corrupted returns.

Validates:
  - _append_missing_relatives converts raw prices to relatives
    (first row 1.0, later rows = price ratios, never ~80)
  - No-op when B holds no column X lacks
  - The full throttle + #106 sequence for equitymf_70_30 on a
    synthetic panel gives finite returns matching an independently
    computed throttled series using proper BIL relatives
  - The same sequence shape for the second victim, vaa_u6
    (VWESX + BIL)
  - _check_returns_sane rejects the old buggy output (raw-price
    concat -> inf/absurd returns) and accepts sane returns

Run: python3 tests/test_runner_throttle_bil.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pandas as pd

from run_all_strategies import (
    _append_missing_relatives,
    _check_returns_sane,
    _portfolio_returns,
)
from strategy_equitymanagedfutures import EquityManagedFutures


def _synthetic_panel(n=600, seed=7):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2021-01-04", periods=n)

    def walk(start, vol):
        return start * np.exp(np.cumsum(rng.normal(0, vol, n)))

    return pd.DataFrame(
        {
            "VTI": walk(200.0, 0.010),
            "KMLM": walk(25.0, 0.008),
            "RYMFX": walk(30.0, 0.008),
            "BIL": 80.0 + np.cumsum(rng.normal(0.005, 0.010, n)),
            "VWESX": walk(15.0, 0.006),
        },
        index=idx,
    )


def _throttle_like(B, scale=0.7185):
    """Simulate apply_stress_throttle for a no-safe-column B: scale the
    equity columns and park the freed weight in a new BIL column."""
    out = B * scale
    out["BIL"] = 1.0 - out.sum(axis=1)
    return out


def test_relatives_conversion():
    px = _synthetic_panel()
    X = pd.DataFrame(
        {"VTI": px["VTI"].pct_change().add(1.0).fillna(1.0)},
        index=px.index,
    )
    B = pd.DataFrame({"VTI": 0.7, "BIL": 0.3}, index=px.index)
    X1 = _append_missing_relatives(X, B, px)
    assert "BIL" in X1.columns, "BIL column not appended"
    assert X1["BIL"].iloc[0] == 1.0, "first relative must be 1.0"
    expect = px["BIL"].pct_change().add(1.0).fillna(1.0)
    assert np.allclose(X1["BIL"].values, expect.values), "BIL relatives mismatch"
    assert X1["BIL"].max() < 1.1, f"BIL relatives look like raw prices: max {X1['BIL'].max()}"
    assert X1["VTI"].equals(X["VTI"]), "existing X columns must be untouched"


def test_noop_when_nothing_missing():
    px = _synthetic_panel()
    X = pd.DataFrame({"VTI": np.ones(len(px))}, index=px.index)
    B = pd.DataFrame({"VTI": np.ones(len(px))}, index=px.index)
    X1 = _append_missing_relatives(X, B, px)
    assert X1.equals(X), "helper must be a no-op when nothing is missing"


def test_equitymf_throttled_sequence():
    px = _synthetic_panel()
    algo = EquityManagedFutures.from_registry("equitymf_70_30")
    res = algo.run(px[["VTI", "KMLM", "RYMFX"]])
    B_thr = _throttle_like(res.B)
    X1 = _append_missing_relatives(res.X, B_thr, px)
    rets = _portfolio_returns(B_thr, X1)
    _check_returns_sane("equitymf_70_30", rets)
    assert np.isfinite(rets).all(), "throttled returns must be finite"
    assert rets.abs().max() < 0.5, f"absurd return survived: {rets.abs().max()}"
    # Independent recomputation with proper BIL relatives.
    bil_rel = px["BIL"].reindex(X1.index).ffill().pct_change().add(1.0).fillna(1.0)
    Xman = res.X.copy()
    Xman["BIL"] = bil_rel
    rets_man = (B_thr.shift(1) * (Xman - 1)).sum(axis=1).dropna()
    assert np.allclose(rets.values, rets_man.values), "returns mismatch vs manual computation"
    eq = (1 + rets.fillna(0)).cumprod()
    assert np.isfinite(eq.iloc[-1]), "final equity must be finite"
    years = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] ** (1.0 / years) - 1.0)
    # Synthetic panel drifts arbitrarily, so only finiteness and sane
    # magnitude are asserted here (agreement with the manual series above
    # is the correctness check).
    assert np.isfinite(cagr) and abs(cagr) < 2.0, f"throttled CAGR absurd: {cagr}"


def test_vaa_u6_shape():
    px = _synthetic_panel()
    idx = px.index
    B = pd.DataFrame({"VWESX": 0.718, "BIL": 0.282}, index=idx)
    X = pd.DataFrame(
        {"VWESX": px["VWESX"].pct_change().add(1.0).fillna(1.0)},
        index=idx,
    )
    X1 = _append_missing_relatives(X, B, px)
    rets = _portfolio_returns(B, X1)
    _check_returns_sane("vaa_u6", rets)
    assert np.isfinite(rets).all(), "vaa_u6-shape returns must be finite"


def test_guard_rejects_buggy_output():
    px = _synthetic_panel()
    X = pd.DataFrame(
        {"VTI": px["VTI"].pct_change().add(1.0).fillna(1.0)},
        index=px.index,
    )
    B = pd.DataFrame({"VTI": 0.7, "BIL": 0.3}, index=px.index)
    # Old buggy behavior: raw prices concatenated into the relatives frame.
    X_bug = pd.concat([X, px[["BIL"]]], axis=1)
    rets_bug = _portfolio_returns(B, X_bug)
    assert rets_bug.abs().max() > 5.0, "buggy concat should explode (test setup broken?)"
    try:
        _check_returns_sane("equitymf_70_30", rets_bug)
    except ValueError:
        pass
    else:
        raise AssertionError("guard accepted absurd returns")
    try:
        _check_returns_sane("x", pd.Series([0.01, np.inf]))
    except ValueError:
        pass
    else:
        raise AssertionError("guard accepted inf returns")
    _check_returns_sane("x", pd.Series([0.01, -0.02, 0.005]))


def main():
    tests = [
        test_relatives_conversion,
        test_noop_when_nothing_missing,
        test_equitymf_throttled_sequence,
        test_vaa_u6_shape,
        test_guard_rejects_buggy_output,
    ]
    for t in tests:
        try:
            t()
        except Exception as e:
            print(f"FAIL {t.__name__}: {type(e).__name__}: {e}")
            return 1
        print(f"pass {t.__name__}")
    print("ALL RUNNER-THROTTLE-BIL TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
