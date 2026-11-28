#!/usr/bin/env python3
"""Tests for strategy_finlabmombreadth (FinLab US momentum-breadth promotion).

Covers: registry/mode structure and per-mode ticker roles,
from_registry copy semantics, self-loading declarations and cache
availability, the rule's invariants (two-name risk-on book,
single-name defensive book, QQQ gate-only and never held, a single
GLD column after the 2026-10-22 de-duplication fix — B row sums are
exactly 1.0), last-trading-day rebalance dates, the stop walk
(trips > 0, base weights differ from nostop, base MaxDD much
shallower), determinism, standalone stats in sane bounds vs the
validated root numbers, and runner accounting (B.shift(1) * (X - 1)
reproduces the standalone equity for BOTH modes — the base mode
returns the stop walk's effective decision weights, not the raw
monthly frame).

Run: python3 tests/test_finlabmombreadth.py
"""

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import strategy_finlabmombreadth as sf  # noqa: E402
from strategy_finlabmombreadth import (  # noqa: E402
    DEFENSIVE,
    ETF_UNIVERSE,
    FINLABMB_MODE_REGISTRY,
    MODE_REGISTRY,
    RISK_ON,
    FinLabMomBreadth,
    _load_etf_panel,
    _load_stock_panel,
)

MODES = {"finlabmombreadth_base", "finlabmombreadth_nostop"}

# Validated root run 2026-10-22, POST GLD de-duplication fix
# (2016-01-29 -> 2026-10-09, n=2690):
# base 38.19%/1.07/-36.43%, nostop 35.73%/0.84/-72.53%.
# (Pre-fix, GLD doubled: base 43.04%/1.08/-32.92%, nostop
# 37.28%/0.85/-72.53%.)
# Sane (loose) bounds per mode: (CAGR lo, hi, Sharpe lo, hi, MaxDD lo, hi)
BOUNDS = {
    "finlabmombreadth_base": (0.33, 0.43, 0.95, 1.20, -0.41, -0.31),
    "finlabmombreadth_nostop": (0.30, 0.41, 0.72, 0.98, -0.78, -0.68),
}


def _stats(eq):
    n = len(eq)
    yrs = n / 252.0
    cagr = float(eq.iloc[-1] ** (1 / yrs) - 1)
    r = eq.pct_change().dropna()
    sharpe = float(r.mean() / r.std(ddof=0) * math.sqrt(252))
    maxdd = float((eq / eq.cummax() - 1).min())
    return cagr, sharpe, maxdd


def main():
    # --- registry structure -------------------------------------------
    assert MODE_REGISTRY is FINLABMB_MODE_REGISTRY
    assert set(MODE_REGISTRY) == MODES
    for key, cfg in MODE_REGISTRY.items():
        assert cfg["tickers"]["universe_panel"] == "sp500_ohlcv.parquet", key
        assert cfg["tickers"]["risk_on"] == RISK_ON, key
        assert cfg["tickers"]["defensive"] == DEFENSIVE, key
        assert cfg["tickers"]["gate"] == "QQQ", key
        a = FinLabMomBreadth.from_registry(key)
        assert a.mode == key
        assert a.use_stop is cfg["use_stop"]
        # from_registry / __init__ must copy, never alias the registry
        assert a.config is not cfg
    assert FinLabMomBreadth.from_registry("finlabmombreadth_base").use_stop is True
    assert FinLabMomBreadth.from_registry("finlabmombreadth_nostop").use_stop is False
    try:
        FinLabMomBreadth.from_registry("nope")
        raise AssertionError("unknown mode must raise")
    except ValueError:
        pass

    # --- self-loading declarations -------------------------------------
    assert FinLabMomBreadth.SELF_LOADING is True
    assert sf.DATA_SOURCES["parquet"] == ["sp500_ohlcv.parquet"]
    assert set(sf.DATA_SOURCES["csv"]) == {f"finlabmombreadth_{t}_daily.csv" for t in ETF_UNIVERSE}
    from data.ensure_cache import ensure_cache

    for name in ["sp500_ohlcv.parquet"] + list(sf.DATA_SOURCES["csv"]):
        p = ensure_cache(name)
        assert p is not None and os.path.exists(p), f"cache missing: {name}"

    closes, dvol = _load_stock_panel()
    assert closes.shape[1] == 785  # raw panel 786 minus GLD (ETF leg; dedup fix)
    assert "GLD" not in closes.columns
    assert str(closes.index.dtype) == "datetime64[ns]"
    assert closes.index[0] == pd.Timestamp("2015-01-02")
    etf = _load_etf_panel()
    assert list(etf.columns) == ETF_UNIVERSE
    assert str(etf.index.dtype) == "datetime64[ns]"

    base_algo = FinLabMomBreadth.from_registry("finlabmombreadth_base")
    base = base_algo.run()
    nostop_algo = FinLabMomBreadth.from_registry("finlabmombreadth_nostop")
    nostop = nostop_algo.run()
    for res in (base, nostop):
        assert len(res.equity) == 2690
        assert res.equity.index[0] == pd.Timestamp("2016-01-29")
        assert res.equity.index[-1] == pd.Timestamp("2026-10-09")
        assert np.isfinite(res.equity).all() and (res.equity > 0).all()
        assert res.B.shape == res.X.shape
        assert res.B.index.equals(res.equity.index)
        assert res.B.shape[1] == 791  # 785 panel + 6 ETF (GLD once, via ETF frame)
        assert not res.B.columns.duplicated().any()

    # --- rule invariants -------------------------------------------------
    for res in (base, nostop):
        # only the five tradable ETFs are ever held; QQQ is gate-only
        held = set((res.B > 1e-12).any(axis=0).loc[lambda s: s].index)
        assert held <= {"TQQQ", "TECL", "IEF", "GLD", "SHY"}, held
        assert "QQQ" not in held
        assert "GLD" in held  # GLD is still held — once (dedup fix)
        # row sums are exactly 1.0 everywhere: GLD was de-duplicated
        # on 2026-10-22 (the raw stock panel's GLD column is dropped
        # at load, so a GLD assignment lands on the single ETF column;
        # before the fix GLD days summed to 2.0).
        sums = res.B.sum(axis=1)
        assert set(np.round(sums.unique(), 6)) == {1.0}
        # risk-on rows hold exactly the pair at 0.5/0.5 (unique names)
        tqqq = res.B["TQQQ"]
        tecl = res.B["TECL"]
        assert np.allclose(tqqq[tqqq > 1e-12], 0.5)
        assert np.allclose(tecl[tecl > 1e-12], 0.5)
        assert (tqqq > 1e-12).equals(tecl > 1e-12)  # always held together

    # --- the stop walk ---------------------------------------------------
    assert base_algo._stop_trips == 62
    assert nostop_algo._stop_trips == 0
    assert len(base_algo._risk_flags) == 130
    assert sum(base_algo._risk_flags.values()) == 101  # risk-on months
    # the stop changes the traded weights (else the modes would coincide)
    assert not np.allclose(base.B.values, nostop.B.values)
    assert not np.allclose(base.equity.values, nostop.equity.values)

    # --- rebalances land on last trading days ---------------------------
    chg = nostop.B.diff().abs().sum(axis=1)
    chg_dates = chg.index[chg > 1e-12][1:]  # skip the first (entry) row
    idx = closes.index
    for d in chg_dates:
        nxt = idx[idx > d]
        assert len(nxt) == 0 or nxt[0].month != d.month, f"rebalance on {d.date()} is not a last trading day"

    # --- validated standalone numbers (root build, 2026-10-22) ----------
    res_by_mode = {"finlabmombreadth_base": base, "finlabmombreadth_nostop": nostop}
    stats_by_mode = {}
    for mode, res in res_by_mode.items():
        c, s, d = _stats(res.equity)
        stats_by_mode[mode] = (c, s, d)
        print(f"{mode}: CAGR={c:.2%} Sharpe={s:.2f} MaxDD={d:.2%}")
        lo = BOUNDS[mode]
        assert lo[0] < c < lo[1] and lo[2] < s < lo[3] and lo[4] < d < lo[5], f"{mode} outside sane bounds: {(c, s, d)}"
    cb, sb_, db = stats_by_mode["finlabmombreadth_base"]
    cn, sn, dn = stats_by_mode["finlabmombreadth_nostop"]
    # the stop is load-bearing: base beats nostop on all three, hugely on MaxDD
    assert cb > cn and sb_ > sn and db > dn + 0.30

    # --- runner accounting ----------------------------------------------
    # B is decision-date aligned (no inner shift): the runner's
    # (B.shift(1) * (X - 1)).sum(axis=1) must reproduce each equity —
    # for the base mode this validates the effective-weights encoding.
    for res in (base, nostop):
        pr = (res.B.shift(1) * (res.X - 1.0)).sum(axis=1)
        eq_r = (1.0 + pr.fillna(0.0)).cumprod()
        rel = float((eq_r - res.equity).abs().max() / res.equity.max())
        assert rel < 1e-9, f"runner accounting mismatch {rel}"

    # --- determinism ------------------------------------------------------
    again = FinLabMomBreadth.from_registry("finlabmombreadth_base").run()
    assert np.allclose(again.equity.values, base.equity.values)
    assert np.allclose(again.B.values, base.B.values)

    print("ALL FINLABMOMBREADTH TESTS PASSED")


if __name__ == "__main__":
    main()
