#!/usr/bin/env python3
"""Tests for strategy_targetvol (Dai et al. 2025 target-vol promotion).

Covers: registry/mode structure and per-mode ticker roles,
from_registry .copy() hygiene, self-loading declarations, the rule's
invariants (weights sum to 1, 2x cap, BIL = 1 - SPY, the forecast
formulas recomputed by hand), the paper's viability ordering (every
target-vol variant beats SPY buy-and-hold on Sharpe at ~half the
MaxDD; RV best CAGR; IV realized vol farthest below target),
standalone stats vs the validated numbers (sane bounds), the runner
encoding (synthetic B/X for the cost modes reproduces the net
CAGR/MaxDD; real B/X for spy_bh reproduces its equity), and
determinism.

Stats convention = the sandbox's: calendar-year CAGR, sample-std
Sharpe (see strategy_targetvol._stats / the spec S6).

Run: python3 tests/test_targetvol.py
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import strategy_targetvol as st  # noqa: E402
from strategy_targetvol import (  # noqa: E402
    MODE_REGISTRY,
    TARGETVOL_MODE_REGISTRY,
    TargetVol,
    _load_panel,
)

MODES = {"targetvol_rv", "targetvol_iv", "targetvol_combo", "spy_bh", "targetvol_combo_ext", "targetvol_rv_ext"}

# Validated root run 2026-10-22 (2007 -> 2026-10-22): sane (loose)
# bounds per mode: (CAGR lo, hi, Sharpe lo, hi, MaxDD lo, hi)
BOUNDS = {
    "targetvol_rv": (0.06, 0.11, 0.45, 0.80, -0.32, -0.18),
    "targetvol_iv": (0.03, 0.08, 0.48, 0.82, -0.30, -0.16),
    "targetvol_combo": (0.045, 0.095, 0.50, 0.83, -0.31, -0.17),
    "spy_bh": (0.08, 0.13, 0.38, 0.70, -0.62, -0.48),
}


def _stats(eq):
    r = eq.pct_change().dropna()
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] ** (1 / yrs) - 1)
    sharpe = float(r.mean() / r.std() * np.sqrt(252)) if r.std() else np.nan
    maxdd = float((eq / eq.cummax() - 1).min())
    vol = float(r.std() * np.sqrt(252))
    return cagr, sharpe, maxdd, vol


def main():
    # --- registry structure -------------------------------------------
    assert MODE_REGISTRY is TARGETVOL_MODE_REGISTRY
    assert set(MODE_REGISTRY) == MODES
    for key, cfg in MODE_REGISTRY.items():
        assert cfg["tickers"] == {"equity": "SPY", "cash": "BIL", "vol": "^VIX"}, key
        a = TargetVol.from_registry(key)
        assert a.mode == key
        assert a.kind == cfg["kind"]
        # from_registry / __init__ must copy, never alias the registry
        assert a.config is not cfg
        assert a.config["tickers"] is not cfg["tickers"]
    # mutating an instance config must not touch the registry
    probe = TargetVol.from_registry("targetvol_rv")
    probe.config["tickers"]["equity"] = "XXXX"
    assert TARGETVOL_MODE_REGISTRY["targetvol_rv"]["tickers"]["equity"] == "SPY"
    try:
        TargetVol.from_registry("nope")
        raise AssertionError("unknown mode must raise")
    except ValueError:
        pass
    print("registry: 4 modes construct via from_registry, registry unmutated")

    # --- self-loading declarations -------------------------------------
    assert TargetVol.SELF_LOADING is True
    assert st.DATA_SOURCES["csv"] == ["taa_prices.csv"]
    assert st.DATA_SOURCES["yahoo"] == [] and st.DATA_SOURCES["fmp"] == []
    from data.ensure_cache import ensure_cache

    assert os.path.exists(ensure_cache("taa_prices.csv"))

    px = _load_panel()
    assert sorted(px.columns) == ["BIL", "SPY", "^VIX"]  # file column order
    assert str(px.index.dtype) == "datetime64[ns]"
    assert px.index[0] == pd.Timestamp("2007-05-30")  # BIL inception binds
    print(f"panel: {px.index[0].date()} -> {px.index[-1].date()}, {px.shape}")

    # --- run every mode end-to-end --------------------------------------
    results = {}
    for mode in sorted(MODES):
        res = TargetVol.from_registry(mode).run()
        results[mode] = res
        assert np.isfinite(res.equity).all() and (res.equity > 0).all(), mode
        lo_c, hi_c, lo_s, hi_s, lo_d, hi_d = BOUNDS[mode]
        c, s, d, v = _stats(res.equity)
        print(
            f"{mode}: CAGR={c:.2%} Sharpe={s:.2f} MaxDD={d:.2%} vol={v:.2%} "
            f"TO={res.turnover:.1f}x/yr (n={len(res.equity)}, "
            f"{res.equity.index[0].date()}->{res.equity.index[-1].date()})"
        )
        assert lo_c < c < hi_c, (mode, f"CAGR {c:.2%} out of bounds")
        assert lo_s < s < hi_s, (mode, f"Sharpe {s:.2f} out of bounds")
        assert lo_d < d < hi_d, (mode, f"MaxDD {d:.2%} out of bounds")
    # structural lengths: the 21-row RV window costs rv/combo exactly
    # 21 equity rows vs iv; bh starts one row after the panel start
    n = {m: len(r.equity) for m, r in results.items()}
    assert n["targetvol_rv"] == n["targetvol_combo"]
    assert n["targetvol_iv"] - n["targetvol_rv"] == 21
    assert n["spy_bh"] - n["targetvol_iv"] == 1
    assert results["targetvol_rv"].equity.index[0] == pd.Timestamp("2007-07-02")
    assert results["targetvol_iv"].equity.index[0] == pd.Timestamp("2007-06-01")
    assert results["spy_bh"].equity.index[0] == pd.Timestamp("2007-05-31")

    # --- rule invariants on the real weights ----------------------------
    for mode in ("targetvol_rv", "targetvol_iv", "targetvol_combo"):
        W = results[mode].weights
        assert list(W.columns) == ["SPY", "BIL"], mode
        assert np.allclose(W.sum(axis=1), 1.0, atol=1e-12), mode
        assert np.allclose(W["BIL"], 1.0 - W["SPY"], atol=1e-12), mode
        assert W["SPY"].max() <= 2.0 + 1e-12, mode  # leverage cap
        assert W["SPY"].min() >= 0.0, mode  # never short SPY
        # daily rebalance: the SPY weight changes on ~77-80% of panel
        # rows — every trading day; the flat rows are the panel's
        # forward-filled weekend rows (zero returns, forecast
        # unchanged) and stretches pinned at the 2x cap
        chg = int((W["SPY"].diff().abs() > 1e-12).sum())
        assert chg > 0.70 * len(W), (mode, chg)
    # the RV book actually uses the leverage cap; the IV book never does
    assert results["targetvol_rv"].weights["SPY"].max() == 2.0
    assert results["targetvol_iv"].weights["SPY"].max() < 1.2
    # turnover: RV churns most, benchmark none
    assert 7.0 < results["targetvol_rv"].turnover < 11.0
    assert 4.0 < results["targetvol_iv"].turnover < 7.5
    assert 4.0 < results["targetvol_combo"].turnover < 7.5
    assert results["spy_bh"].turnover == 0.0

    # --- forecast formulas, recomputed by hand --------------------------
    rets = px.pct_change(fill_method=None)
    rv = rets["SPY"].rolling(21).std() * np.sqrt(252)
    iv = px["^VIX"] / 100.0
    expect = {
        "targetvol_rv": (0.10 / rv).clip(upper=2.0),
        "targetvol_iv": (0.10 / iv).clip(upper=2.0),
        "targetvol_combo": (0.10 / (0.5 * rv + 0.5 * iv)).clip(upper=2.0),
    }
    for mode, w_exp in expect.items():
        W = results[mode].weights["SPY"]
        common = W.index.intersection(w_exp.dropna().index)
        assert len(common) == len(W), mode
        assert np.allclose(W.loc[common], w_exp.loc[common], atol=1e-12), mode
    print("formulas: weights == clip(0.10 / forecast, max 2.0) for all 3 modes")

    # --- the paper's viability claims (ordering form) -------------------
    bh = _stats(results["spy_bh"].equity)
    vols = {}
    for mode in ("targetvol_rv", "targetvol_iv", "targetvol_combo"):
        c, s, d, v = _stats(results[mode].equity)
        vols[mode] = v
        assert s > bh[1], f"{mode} Sharpe must beat buy-and-hold"
        assert d > bh[2] + 0.20, f"{mode} MaxDD must be ~half of SPY's"
    # RV has the best CAGR of the three variants (paper-consistent)
    assert (
        _stats(results["targetvol_rv"].equity)[0]
        > _stats(results["targetvol_combo"].equity)[0]
        > _stats(results["targetvol_iv"].equity)[0]
    )
    # realized vol vs the 10% target: IV undershoots most (VIX premium),
    # combo lands closest, RV overshoots slightly
    assert vols["targetvol_iv"] < 0.075  # 6.92% — farthest below target
    assert 0.07 < vols["targetvol_combo"] < 0.10  # 8.29% — closest
    assert abs(vols["targetvol_combo"] - 0.10) < abs(vols["targetvol_iv"] - 0.10)
    assert 0.095 < vols["targetvol_rv"] < 0.13  # 11.31% — slight overshoot
    print("viability: all variants Sharpe > SPY, MaxDD ~half; RV best CAGR; IV vol undershoots target — PASS")

    # --- runner accounting ----------------------------------------------
    for mode in ("targetvol_rv", "targetvol_iv", "targetvol_combo"):
        res = results[mode]
        # synthetic single-column encoding of the NET series
        assert list(res.B.columns) == ["TARGETVOL"], mode
        assert list(res.X.columns) == ["TARGETVOL"], mode
        assert (res.B == 1.0).all().all(), mode
        pr = (res.B.shift(1) * (res.X - 1.0)).sum(axis=1).dropna()
        eq_r = (1.0 + pr).cumprod()
        c, s, d, _ = _stats(res.equity)
        cr, sr, dr, _ = _stats(eq_r)
        print(f"{mode} runner-encoded: CAGR={cr:.2%} Sharpe={sr:.2f} MaxDD={dr:.2%}")
        assert abs(cr - c) < 0.005 and abs(dr - d) < 0.005, mode
        assert abs(sr - s) < 0.03, mode
    # spy_bh: real B/X reproduce the standalone equity exactly
    res = results["spy_bh"]
    assert list(res.B.columns) == ["SPY", "BIL"]
    pr = (res.B.shift(1) * (res.X - 1.0)).sum(axis=1).dropna()
    eq_r = (1.0 + pr).cumprod()
    eq_o = res.equity.loc[eq_r.index]
    rel = float((eq_r / eq_r.iloc[0] * eq_o.iloc[0] - eq_o).abs().max() / eq_o.max())
    assert rel < 1e-9, f"spy_bh runner accounting mismatch {rel}"
    print("runner accounting: cost modes via synthetic encoding (CAGR/MaxDD within 0.005); spy_bh exact")

    # --- headline mode end-to-end (targetvol_combo) ----------------------
    head = TargetVol.from_registry("targetvol_combo").run()
    c, s, d, v = _stats(head.equity)
    assert abs(c - 0.0693) < 0.02 and abs(s - 0.66) < 0.10
    assert abs(d - (-0.2364)) < 0.05

    # --- determinism ------------------------------------------------------
    again = TargetVol.from_registry("targetvol_combo").run()
    assert np.allclose(again.equity.values, head.equity.values)
    assert np.allclose(again.weights.values, head.weights.values)
    print("determinism: re-run reproduces headline equity and weights")

    print("ALL TARGETVOL TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
