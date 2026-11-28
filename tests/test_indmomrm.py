#!/usr/bin/env python3
"""Tests for strategy_indmomrm (Grobys, Ruotsalainen & Äijö 2018,
risk-managed industry momentum promotion).

Covers: registry/mode structure and per-mode ticker roles,
from_registry copying, self-loading declarations, last-trading-day
month-end labels, the recalibration skip fix (commit 7c88186:
formation is shift(skip), not shift(skip+1)), the book's invariants
(dollar-neutral, plain gross = 1.0, managed gross = scale <= 3.0,
consecutive monthly decisions), determinism, standalone stats vs
the validated numbers, and runner accounting (B.shift(1) * (X - 1)
reproduces the standalone portfolio returns -- i.e. B carries no
inner shift, Convention A).

Run: python3 tests/test_indmomrm.py
"""

import inspect
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import strategy_indmomrm as sm  # noqa: E402
from strategy_indmomrm import (  # noqa: E402
    INDMOMRM_MODE_REGISTRY,
    MODE_REGISTRY,
    IndMomRm,
    _load_industries,
    _stats,
)

EXPECTED = {  # standalone, current cache (2026-10-22, monthly _stats)
    "indmom_plain_12_1": (0.0376, 0.41, -0.5938),
    "indmom_rm_12_1": (0.0876, 0.62, -0.6514),
    "indmom_rm_12_1_3m": (0.0870, 0.67, -0.5516),
    "indmom_rm_12_7": (0.0914, 0.63, -0.4163),
}


def main():
    # --- registry structure -------------------------------------------
    assert MODE_REGISTRY is INDMOMRM_MODE_REGISTRY
    assert set(MODE_REGISTRY) == set(EXPECTED)
    for key, cfg in MODE_REGISTRY.items():
        assert cfg["tickers"]["universe"] == "french48", key
        a = IndMomRm.from_registry(key)
        assert a.mode == key and a.kind == cfg["kind"]
        # from_registry must copy, never alias the registry
        assert a.config is not cfg
        a.config["kind"] = "MUTATED"
        assert INDMOMRM_MODE_REGISTRY[key]["kind"] == cfg["kind"]
    try:
        IndMomRm.from_registry("nope")
        raise AssertionError("unknown mode must raise")
    except ValueError:
        pass

    # --- self-loading declarations -------------------------------------
    assert IndMomRm.SELF_LOADING is True
    assert sm.DATA_SOURCES["parquet"] == ["french_48_industry_vw_daily.parquet"]
    assert sm.DATA_SOURCES["csv"] == ["taa_prices.csv"]
    from data.ensure_cache import ensure_cache

    for name in sm.DATA_SOURCES["parquet"] + sm.DATA_SOURCES["csv"]:
        p = ensure_cache(name)
        assert os.path.exists(p), f"missing data file: {p}"
    print("data files: both present")

    # --- recalibration fix present (7c88186): shift(skip), not +1 -------
    src = inspect.getsource(sm._momentum_book)
    assert "mret.shift(skip)" in src, "7c88186 formation fix missing"
    assert "shift(skip+1" not in src.replace(" ", ""), "double-counted skip (pre-7c88186) is back"

    # --- month-end labels are last trading days -------------------------
    mret = _load_industries()
    assert mret.shape[1] == 48
    assert str(mret.index.dtype) == "datetime64[ns]"
    daily = pd.read_parquet(ensure_cache("french_48_industry_vw_daily.parquet"))
    last_td = daily.groupby(daily.index.to_period("M")).apply(lambda x: x.index.max())
    assert (pd.DatetimeIndex(last_td.values) == mret.index).all(), "monthly labels are not the last trading days"

    # --- run every mode; invariants + validated numbers -----------------
    results = {}
    for mode in MODE_REGISTRY:
        res = IndMomRm.from_registry(mode).run()
        results[mode] = res
        assert len(res.equity) >= 1187
        assert res.equity.index[0] == pd.Timestamp("1927-10-31")
        assert res.equity.index[-1] >= pd.Timestamp("2026-08-31")
        assert np.isfinite(res.equity).all() and (res.equity > 0).all()
        # B: monthly decision weights over the 48 industries
        assert res.B.shape[1] == 48 and len(res.B) == len(res.equity) + 1
        assert res.B.index[0] == pd.Timestamp("1927-09-30")
        assert res.X.shape == res.B.shape and res.X.index.equals(res.B.index)
        periods = res.B.index.to_period("M").asi8
        assert (periods == np.arange(periods[0], periods[0] + len(periods))).all(), (
            "decision months are not consecutive"
        )
        # every B / equity label is a last trading day of its month
        assert set(res.B.index) <= set(mret.index)
        # dollar-neutral every month
        assert res.B.sum(axis=1).abs().max() < 1e-9, mode
        c, s, d, _sk = _stats(res.equity)
        ec, es, ed = EXPECTED[mode]
        print(f"{mode}: CAGR={c:.2%} Sharpe={s:.2f} MaxDD={d:.2%}")
        assert abs(c - ec) < 0.004 and abs(s - es) < 0.03 and abs(d - ed) < 0.01, (
            f"{mode} drifted from validated numbers"
        )

    plain = results["indmom_plain_12_1"]
    assert np.allclose(plain.B.abs().sum(axis=1), 1.0, atol=1e-9), "plain gross exposure must be exactly 1.0"

    # headline mode end-to-end, detailed checks
    head = results["indmom_rm_12_1"]
    gross = head.B.abs().sum(axis=1)
    assert gross.max() <= 3.0 + 1e-9, "scale clip (3.0) breached"
    assert gross.min() < 0.5, "vol scaler never actually cuts exposure"
    c, s, d, sk = _stats(head.equity)
    assert 0.07 < c < 0.10 and 0.50 < s < 0.75 and -0.72 < d < -0.58
    # validation claims: managed Sharpe beats plain; skew is repaired
    _c0, s0, _d0, sk0 = _stats(plain.equity)
    assert s > s0 and sk > sk0

    # --- runner accounting: (B.shift(1) * (X - 1)) == standalone ret ----
    for mode, res in results.items():
        rr = (res.B.shift(1) * (res.X - 1.0)).sum(axis=1)
        common = res.returns.index.intersection(rr.index)
        diff = float((rr.loc[common] - res.returns.loc[common]).abs().max())
        assert diff < 1e-9, f"{mode} runner accounting mismatch {diff}"

    # --- determinism ------------------------------------------------------
    again = IndMomRm.from_registry("indmom_rm_12_1").run()
    assert np.allclose(again.equity.values, head.equity.values)
    assert np.allclose(again.B.values, head.B.values)

    print("ALL TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
