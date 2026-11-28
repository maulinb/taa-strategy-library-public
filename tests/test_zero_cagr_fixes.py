#!/usr/bin/env python3
"""CI tests for the two Oct 31, 2026 zero-CAGR bug fixes.

  - FXHedge (strategy_fxhedge.py): FRED TB3MS is dated 1st-of-month
    while the FX basket's month_end() labels are last-trading-day, so
    the two monthly series shared zero index labels and
    _signals().dropna() emptied every row — all three modes flat.
    Fix: reindex monthly TB3MS onto the FX month-end labels (ffill).
  - PercentileChannels (strategy_percentilechannels.py):
    _channel_states() initialized its accumulator to NaN, and NaN
    propagates through `states += sig`, so the composite signal was
    all-NaN, no month ever received weights, and the mode ran flat.
    Fix: initialize the accumulator to 0.0.

Both tests use synthetic panels (no downloads, no caches) and assert
the fixed behavior plus the bug mechanism, so a regression back to
the buggy code fails them.

Run: python3 tests/test_zero_cagr_fixes.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pandas as pd

from strategy_fxhedge import FXHedge
from strategy_percentilechannels import PercentileChannels
from trading_calendar import month_end


def _walk(start, vol, n, seed):
    rng = np.random.default_rng(seed)
    return start * np.exp(np.cumsum(rng.normal(0, vol, n)))


def test_pctchannel_states_not_nan():
    idx = pd.bdate_range("2021-01-04", periods=900)
    px = pd.DataFrame(
        {
            "SPY": _walk(400.0, 0.010, 900, 1),
            "VNQ": _walk(90.0, 0.011, 900, 2),
            "LQD": _walk(110.0, 0.004, 900, 3),
            "DBC": _walk(20.0, 0.012, 900, 4),
            "SHY": _walk(80.0, 0.001, 900, 5),
        },
        index=idx,
    )
    algo = PercentileChannels.from_registry("pctchannel_standard")
    states = algo._channel_states(px)
    assert not states.isna().all().all(), "composite signal must not be all-NaN"
    assert states.notna().sum().sum() > 0, "composite signal must have values"
    assert ((states >= -1.0) & (states <= 1.0)).all().all(), "composite must stay in [-1, 1]"
    res = algo.run(px)
    nz = res.B.abs().sum(axis=1) > 0
    assert nz.sum() > 0, "pctchannel_standard must take positions on some months"
    active = res.B[nz]
    assert np.allclose(active.sum(axis=1).values, 1.0, atol=1e-6), "active weights must sum to 1"
    rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
    eq = (1 + rets).cumprod()
    assert float(eq.iloc[-1]) != 1.0, "equity must move once positions exist"


def test_fxhedge_month_end_alignment():
    # Daily FX basket + EFA, 2005-2026 (signals need 120 monthly obs).
    idx = pd.bdate_range("2005-01-03", periods=5400)
    fx = pd.DataFrame(
        {
            "FXE": _walk(130.0, 0.006, 5400, 11),
            "FXY": _walk(90.0, 0.006, 5400, 12),
            "FXB": _walk(160.0, 0.006, 5400, 13),
        },
        index=idx,
    )
    efa = pd.Series(_walk(60.0, 0.010, 5400, 14), index=idx)
    # TB3MS dated 1st-of-month, like FRED-MD.
    months_1st = pd.date_range("2005-01-01", "2026-10-01", freq="MS")
    rng = np.random.default_rng(15)
    tb3 = pd.Series(2.0 + np.cumsum(rng.normal(0, 0.15, len(months_1st))), index=months_1st)
    # Bug mechanism: raw month_end() outputs share no index labels.
    fx_m = month_end(fx.dropna(), "last")
    tb3_m = month_end(tb3.dropna(), "last")
    assert len(fx_m.index.intersection(tb3_m.index)) == 0, "test setup: labels must mismatch pre-fix"
    for mode, h_expect in [("fxhedge", None), ("fxhedge_full", 1.0), ("fxhedge_none", 0.0)]:
        algo = FXHedge.from_registry(mode)
        B = algo._monthly_weights(efa, fx, tb3)
        assert len(B) > 0, f"{mode}: monthly weights must be non-empty"
        assert (B.sum(axis=1).values == 1.0).all(), f"{mode}: weights must sum to 1"
        if h_expect is not None:
            assert (B["EFA_HEDGED"].values == h_expect).all(), f"{mode}: hedge ratio must be {h_expect}"
        else:
            h = B["EFA_HEDGED"]
            assert h.min() >= 0.0 and h.max() <= 1.0, "dynamic hedge ratio must stay in [0, 1]"
            assert h.nunique() > 1, "dynamic hedge ratio must vary"
    # Baselines must not be flat: none-mode equity moves with EFA.
    algo = FXHedge.from_registry("fxhedge_none")
    B = algo._monthly_weights(efa, fx, tb3)
    assert B["EFA"].iloc[0] == 1.0 and (B["EFA_HEDGED"] == 0.0).all()


def main():
    tests = [test_pctchannel_states_not_nan, test_fxhedge_month_end_alignment]
    for t in tests:
        try:
            t()
        except Exception as e:
            print(f"FAIL {t.__name__}: {type(e).__name__}: {e}")
            return 1
        print(f"pass {t.__name__}")
    print("ALL ZERO-CAGR-FIX TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
