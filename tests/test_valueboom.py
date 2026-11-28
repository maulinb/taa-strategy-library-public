#!/usr/bin/env python3
"""Tests for strategy_valueboom (Chibane/Dobrynskaya/Ouzan 2026,
"Value booms" dynamic value/momentum switch promotion).

Covers: registry/mode structure and per-mode ticker roles,
from_registry construction for every mode (with .copy() semantics --
constructing a mode must not mutate the registry), self-loading
declarations (DATA_SOURCES / SELF_LOADING), ensure_cache registration
for both French monthly panels, panel datetime64[ns] normalization,
all five modes running end-to-end with sane-bounds checks, the
validated headline numbers (vb_switch24: +8.60% / +0.37 / -30.09%,
1965-07 -> 2026-08; bounds are loose so data-vintage drift does not
flake the test, but the structural ordering switch > both legs must
hold), the runner encoding (synthetic single-column B/X; the runner's
(B.shift(1) * (X - 1)).sum(axis=1) accounting reproduces the standalone
returns from the second holding month onward), and determinism.

Run: python3 tests/test_valueboom.py
Exit 0 = pass (prints ALL TESTS PASSED). Any failure raises / exits 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import strategy_valueboom as vb  # noqa: E402
from strategy_valueboom import (  # noqa: E402
    MODE_REGISTRY,
    VALUEBOOM_MODE_REGISTRY,
    ValueBoom,
    _get_panel,
    _stats,
)

EXPECTED_MODES = {"vb_switch24", "vb_switch12", "vb_switch36", "vb_valueonly", "vb_momonly"}

# Validated standalone numbers (sandbox 2026-10-21; reproduced exactly
# by the root file on promotion day 2026-10-22).
# mode -> (ann_ret, sharpe, maxdd, n_months)
VALIDATED = {
    "vb_switch24": (0.0860, 0.37, -0.3009, 734),
    "vb_switch12": (0.0785, 0.33, -0.2538, 746),
    "vb_switch36": (0.0737, 0.27, -0.2779, 722),
    "vb_valueonly": (0.0304, -0.08, -0.5778, 758),
    "vb_momonly": (0.0622, 0.19, -0.5778, 758),
}


def main():
    # --- registry structure -------------------------------------------
    assert MODE_REGISTRY is VALUEBOOM_MODE_REGISTRY
    assert set(MODE_REGISTRY) == EXPECTED_MODES, set(MODE_REGISTRY)
    for key, cfg in MODE_REGISTRY.items():
        assert cfg["tickers"] == {"value_leg": "HML", "mom_leg": "UMD", "market": "MKT", "cash": "RF"}, key
    assert MODE_REGISTRY["vb_switch24"]["switch_window"] == 24
    assert MODE_REGISTRY["vb_switch12"]["switch_window"] == 12
    assert MODE_REGISTRY["vb_switch36"]["switch_window"] == 36
    assert MODE_REGISTRY["vb_valueonly"]["static_leg"] == "HML"
    assert MODE_REGISTRY["vb_momonly"]["static_leg"] == "UMD"

    # --- every mode constructs via from_registry -----------------------
    snapshot = {k: dict(v, tickers=dict(v["tickers"])) for k, v in VALUEBOOM_MODE_REGISTRY.items()}
    for mode in sorted(EXPECTED_MODES):
        a = ValueBoom.from_registry(mode)
        assert a.mode == mode
        assert a.switch_window == MODE_REGISTRY[mode]["switch_window"]
        assert a.static_leg == MODE_REGISTRY[mode]["static_leg"]
        assert a.tickers == MODE_REGISTRY[mode]["tickers"]
        print(f"{mode}: constructed OK")
    # .copy() semantics: construction must not mutate the registry
    assert VALUEBOOM_MODE_REGISTRY == snapshot, "registry mutated!"
    try:
        ValueBoom.from_registry("nope")
        raise AssertionError("unknown mode must raise")
    except ValueError:
        pass

    # --- self-loading declarations -------------------------------------
    assert ValueBoom.SELF_LOADING is True
    assert vb.DATA_SOURCES["parquet"] == ["french_ff5_monthly.parquet", "french_mom_monthly.parquet"]
    assert vb.DATA_SOURCES["yahoo"] == [] and vb.DATA_SOURCES["fmp"] == []

    # --- caches registered + present ------------------------------------
    from data.ensure_cache import ensure_cache

    for cache in vb.DATA_SOURCES["parquet"]:
        p = ensure_cache(cache)
        assert os.path.exists(p) and os.path.getsize(p) > 0, cache
    print("caches: french_ff5_monthly + french_mom_monthly registered and present")

    # --- panel contract ---------------------------------------------------
    panel = _get_panel()
    assert str(panel.index.dtype) == "datetime64[ns]"
    assert list(panel.columns) == ["HML", "MKT_XS", "RF", "MKT", "UMD"]
    assert panel.index.min() == pd.Timestamp("1963-07-01")

    # --- every mode runs end-to-end; validated numbers (loose bounds) ---
    results = {}
    for mode in sorted(EXPECTED_MODES):
        res = ValueBoom.from_registry(mode).run()
        results[mode] = res
        s = _stats(res.monthly["port"], res.monthly["rf"])
        ann, shp, dd, n = VALIDATED[mode]
        print(
            f"{mode}: ann_ret={s['ann_ret']:+.2%} sharpe={s['sharpe']:+.2f} "
            f"maxdd={s['maxdd']:.2%} (n={len(res.monthly)})"
        )
        assert len(res.monthly) == n, (mode, len(res.monthly), n)
        assert abs(s["ann_ret"] - ann) < 0.005, (mode, s["ann_ret"])
        assert abs(s["sharpe"] - shp) < 0.05, (mode, s["sharpe"])
        assert abs(s["maxdd"] - dd) < 0.005, (mode, s["maxdd"])
        # sane bounds
        assert -0.05 < s["ann_ret"] < 0.20 and -1.0 < s["sharpe"] < 1.5
        assert -0.70 < s["maxdd"] < 0.0
        # no zero-filling through warmup: equity starts at first holding
        # month, finite and positive throughout
        assert np.isfinite(res.equity).all() and (res.equity > 0).all()
        assert res.equity.index.equals(res.monthly.index)
        # runner interface present for every mode
        assert list(res.B.columns) == ["VALUEBOOM"]
        assert list(res.X.columns) == ["VALUEBOOM"]
        assert (res.B == 1.0).all().all()
        assert np.allclose(res.X["VALUEBOOM"].values - 1.0, res.monthly["port"].values)

    # first holding months: switch modes wait for their trailing window;
    # static legs start with the panel
    assert results["vb_switch24"].monthly.index.min() == pd.Timestamp("1965-07-01")
    assert results["vb_switch12"].monthly.index.min() == pd.Timestamp("1964-07-01")
    assert results["vb_switch36"].monthly.index.min() == pd.Timestamp("1966-07-01")
    assert results["vb_valueonly"].monthly.index.min() == pd.Timestamp("1963-07-01")

    # --- structural claim: the switch beats BOTH static legs ------------
    sw = _stats(results["vb_switch24"].monthly["port"], results["vb_switch24"].monthly["rf"])
    va = _stats(results["vb_valueonly"].monthly["port"], results["vb_valueonly"].monthly["rf"])
    mo = _stats(results["vb_momonly"].monthly["port"], results["vb_momonly"].monthly["rf"])
    assert sw["sharpe"] > va["sharpe"] and sw["sharpe"] > mo["sharpe"]
    assert sw["maxdd"] > va["maxdd"] and sw["maxdd"] > mo["maxdd"]
    ratio = sw["sharpe"] / mo["sharpe"]
    print(
        f"structural: switch Sharpe {sw['sharpe']:+.2f} vs value "
        f"{va['sharpe']:+.2f} / momentum {mo['sharpe']:+.2f}; "
        f"ratio vs momentum {ratio:.2f} (paper ~1.6)"
    )
    assert 1.3 <= ratio <= 2.2, ratio

    # --- runner accounting (headline mode) ------------------------------
    # (B.shift(1) * (X - 1)).sum(axis=1): with constant B = 1.0 this
    # reproduces the standalone returns from the 2nd holding month on;
    # the runner equity therefore equals the standalone equity re-based
    # at the first holding month.
    head = results["vb_switch24"]
    pr = (head.B.shift(1) * (head.X - 1.0)).sum(axis=1).dropna()
    eq_r = (1.0 + pr).cumprod()
    # The runner's sum(skipna) turns the first (all-NaN shifted) row into
    # a 0 return, so eq_r spans the full index and equals the standalone
    # equity re-based at the first holding month.
    eq_ref = head.equity / head.equity.iloc[0]
    assert eq_r.index.equals(eq_ref.index)
    assert np.allclose(eq_r.values, eq_ref.values, rtol=0, atol=1e-12), "runner accounting mismatch for vb_switch24"
    yrs = len(eq_r) / 12.0
    cagr_r = float(eq_r.iloc[-1] ** (1.0 / yrs) - 1.0)
    print(
        f"vb_switch24 runner-encoded: CAGR={cagr_r:.2%} "
        f"(standalone {sw['ann_ret']:+.2%}, differs only by the first "
        f"holding month dropped by the runner shift)"
    )
    assert abs(cagr_r - sw["ann_ret"]) < 0.01

    # --- determinism ------------------------------------------------------
    again = ValueBoom.from_registry("vb_switch24").run()
    assert np.allclose(again.equity.values, head.equity.values)
    assert np.allclose(again.monthly["port"].values, head.monthly["port"].values)

    print("ALL TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
