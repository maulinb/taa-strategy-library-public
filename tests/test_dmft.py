#!/usr/bin/env python3
"""Tests for strategy_dmft (Garrone 2026 DMFT promotion).

Covers: registry/mode structure and per-mode ticker roles,
self-loading declarations, the rule's invariants (fully-invested
long-only EW-skeleton book, bounded tilts bind, semi-annual vs
monthly cadence, last-trading-day month-end rebalances, the
smallcap liquidity cap never binding on the S&P 500 so
dmft_smallcap == dmft_base to float noise), determinism, standalone
stats vs the validated numbers, and runner accounting
(B.shift(1) * (X - 1) reproduces the standalone equity — i.e. B
carries no inner shift, Convention A).

Run: python3 tests/test_dmft.py
"""

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from strategy_dmft import (  # noqa: E402
    DMFT_MODE_REGISTRY,
    MODE_REGISTRY,
    Dmft,
    _load_market,
)


def _stats(eq):
    n = len(eq)
    yrs = n / 252.0
    cagr = float(eq.iloc[-1] ** (1 / yrs) - 1)
    r = eq.pct_change().dropna()
    sharpe = float(r.mean() / r.std() * math.sqrt(252))
    maxdd = float((eq / eq.cummax() - 1).min())
    return cagr, sharpe, maxdd


def main():
    # --- registry structure -------------------------------------------
    assert MODE_REGISTRY is DMFT_MODE_REGISTRY
    assert set(MODE_REGISTRY) == {"dmft_base", "dmft_monthly", "dmft_smallcap"}
    for key, cfg in MODE_REGISTRY.items():
        assert cfg["tickers"]["universe_panel"] == "sp500_ohlcv.parquet", key
        assert cfg["tickers"]["membership"] == "membership/sp500.csv", key
        a = Dmft.from_registry(key)
        assert a.mode == key
        assert a.cadence == cfg["cadence"]
        assert a.liqcap is cfg["liqcap"]
        # from_registry / __init__ must copy, never alias the registry
        assert a.config is not cfg
    assert Dmft.from_registry("dmft_base").cadence == "semiannual"
    assert Dmft.from_registry("dmft_monthly").cadence == "monthly"
    assert Dmft.from_registry("dmft_smallcap").liqcap is True
    try:
        Dmft.from_registry("nope")
        raise AssertionError("unknown mode must raise")
    except ValueError:
        pass

    # --- self-loading declarations -------------------------------------
    assert Dmft.SELF_LOADING is True
    import strategy_dmft as sd

    assert sd.DATA_SOURCES["parquet"] == ["sp500_ohlcv.parquet"]
    assert sd.DATA_SOURCES["csv"] == ["fundamentals_pit_q.csv", "membership/sp500.csv"]
    from data.ensure_cache import ensure_cache

    for f in ("sp500_ohlcv.parquet", "fundamentals_pit_q.csv", "membership/sp500.csv"):
        assert os.path.exists(ensure_cache(f)), f"{f} cache missing"

    closes, dvol = _load_market()
    assert closes.shape[1] == 786
    assert str(closes.index.dtype) == "datetime64[ns]"
    assert closes.index[0] == pd.Timestamp("2015-01-02")
    assert dvol.index.equals(closes.index)

    base = Dmft.from_registry("dmft_base").run()
    monthly = Dmft.from_registry("dmft_monthly").run()
    smallcap = Dmft.from_registry("dmft_smallcap").run()

    # --- result shape / window -----------------------------------------
    expect = {
        "dmft_base": (base, 2585, "2016-06-30"),
        "dmft_monthly": (monthly, 2691, "2016-01-29"),
        "dmft_smallcap": (smallcap, 2585, "2016-06-30"),
    }
    for key, (res, n, start) in expect.items():
        assert len(res.equity) == n, (key, len(res.equity))
        assert res.equity.index[0] == pd.Timestamp(start), key
        assert res.equity.index[-1] == pd.Timestamp("2026-10-09"), key
        assert np.isfinite(res.equity).all() and (res.equity > 0).all()
        assert res.B.shape == res.X.shape
        assert res.B.index.equals(res.equity.index)
        # long-only, fully invested every day (no cash, no zero-fill
        # through warmup — the series starts at the first rebalance)
        assert res.B.min().min() >= 0.0
        assert np.allclose(res.B.sum(axis=1), 1.0, atol=1e-9), key

    # --- the smallcap liquidity cap never binds on the S&P 500 ---------
    # (largest tilted weight ~0.35% << the 5% c_max): the mode must be
    # tick-for-tick identical to base, as validated.
    assert np.allclose(smallcap.B.values, base.B.values)
    assert np.allclose(smallcap.equity.values, base.equity.values)
    # ... while the monthly cadence is a genuinely different book
    common = base.B.index.intersection(monthly.B.index)
    assert not np.allclose(monthly.B.loc[common].values, base.B.loc[common].values)

    # --- tilts bind, and stay bounded ----------------------------------
    held = (base.B > 1e-12).sum(axis=1)
    assert held.min() >= 400  # ~474 names on average
    # average max single-name weight 0.317% vs ~0.211% for pure EW —
    # the factor tilts visibly bind at name level ...
    assert base.B.max(axis=1).mean() > 0.0030
    # ... but the [0.5, 1.5] multiplier clip (applied pre-normalization)
    # keeps every name near its equal weight: measured max ratio
    # w_max * n_held = 1.52 (renormalization lifts it slightly past 1.5)
    assert float((base.B.max(axis=1) * held).max()) <= 1.55

    # --- rebalances land on last trading days ---------------------------
    idx = closes.index
    for key, (res, _, _) in expect.items():
        chg = res.B.diff().abs().sum(axis=1)
        chg_dates = chg.index[chg > 1e-10]
        for d in chg_dates:
            nxt = idx[idx > d]
            assert len(nxt) == 0 or nxt[0].month != d.month, f"{key} rebalance on {d.date()} is not a last trading day"
        if key in ("dmft_base", "dmft_smallcap"):
            # semi-annual: Jun/Dec only; 20 changes after the entry row
            assert set(chg_dates.month) <= {6, 12}, key
            assert len(chg_dates) == 20, (key, len(chg_dates))
        else:
            assert len(chg_dates) >= 120  # monthly cadence

    # --- validated standalone numbers (root build, 2026-10-22) ----------
    # Sandbox (calendar labels): base 10.72/0.64/-40.31,
    # monthly 11.60/0.69/-40.10, smallcap = base. Root differs only by
    # the last-trading-day month-end labels (S2.2): -0.02pp on base.
    c, s, d = _stats(base.equity)
    print(f"dmft_base: CAGR={c:.2%} Sharpe={s:.2f} MaxDD={d:.2%}")
    assert abs(c - 0.1070) < 0.003 and abs(s - 0.64) < 0.03
    assert abs(d - (-0.4031)) < 0.003
    c2, s2, d2 = _stats(monthly.equity)
    print(f"dmft_monthly: CAGR={c2:.2%} Sharpe={s2:.2f} MaxDD={d2:.2%}")
    assert abs(c2 - 0.1160) < 0.003 and abs(s2 - 0.69) < 0.03
    assert abs(d2 - (-0.4008)) < 0.003
    c3, s3, d3 = _stats(smallcap.equity)
    print(f"dmft_smallcap: CAGR={c3:.2%} Sharpe={s3:.2f} MaxDD={d3:.2%}")
    # identical to base up to float noise (the cap path renormalizes;
    # measured max |weight diff| ~1e-18 — the cap itself never binds)
    assert abs(c3 - c) < 1e-9 and abs(s3 - s) < 1e-9 and abs(d3 - d) < 1e-9
    assert float(np.abs(smallcap.B.values - base.B.values).max()) < 1e-15

    # --- runner accounting ----------------------------------------------
    # B is decision-date aligned (Convention A): recomputing returns
    # as (B.shift(1) * (X - 1)).sum(1) reproduces the standalone equity.
    pr = (base.B.shift(1) * (base.X - 1.0)).sum(axis=1)
    eq_r = (1.0 + pr.fillna(0.0)).cumprod()
    rel = float((eq_r - base.equity).abs().max() / base.equity.max())
    assert rel < 1e-9, f"runner accounting mismatch {rel}"

    # --- determinism ------------------------------------------------------
    again = Dmft.from_registry("dmft_base").run()
    assert np.allclose(again.equity.values, base.equity.values)
    assert np.allclose(again.B.values, base.B.values)

    print("ALL DMFT TESTS PASSED")


if __name__ == "__main__":
    main()
