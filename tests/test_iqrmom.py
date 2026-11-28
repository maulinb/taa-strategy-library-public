#!/usr/bin/env python3
"""Tests for strategy_iqrmom (Liu et al. 2025 IQR momentum timing promotion).

Covers: registry/mode structure and per-mode ticker roles, self-loading
declarations, the rule's invariants (dollar-neutral decile book, gross
exposure = the IQR step scaler, timed == control before the scaler's
60-month history exists), last-trading-day month-end rebalances,
determinism, standalone stats vs the validated numbers, and runner
accounting (B.shift(1) * (X - 1) reproduces the standalone equity —
i.e. B carries no inner shift, Convention A).

Run: python3 tests/test_iqrmom.py
"""

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from strategy_iqrmom import (  # noqa: E402
    IQRMOM_MODE_REGISTRY,
    MODE_REGISTRY,
    IqrMom,
    _load_panel,
)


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
    assert MODE_REGISTRY is IQRMOM_MODE_REGISTRY
    assert set(MODE_REGISTRY) == {"iqrmom_ls", "iqrmom_ls_timed"}
    for key, cfg in MODE_REGISTRY.items():
        assert cfg["tickers"]["universe_panel"] == "sp500_ohlcv.parquet", key
        a = IqrMom.from_registry(key)
        assert a.mode == key
        assert a.timed is cfg["timed"]
        # from_registry / __init__ must copy, never alias the registry
        assert a.config is not cfg
    assert IqrMom.from_registry("iqrmom_ls").timed is False
    assert IqrMom.from_registry("iqrmom_ls_timed").timed is True
    try:
        IqrMom.from_registry("nope")
        raise AssertionError("unknown mode must raise")
    except ValueError:
        pass

    # --- self-loading declarations -------------------------------------
    assert IqrMom.SELF_LOADING is True
    import strategy_iqrmom as si

    assert si.DATA_SOURCES["parquet"] == ["sp500_ohlcv.parquet"]
    from data.ensure_cache import ensure_cache

    p = ensure_cache("sp500_ohlcv.parquet")
    assert os.path.exists(p), "sp500_ohlcv.parquet cache missing"

    closes = _load_panel()
    assert closes.shape[1] == 786
    assert str(closes.index.dtype) == "datetime64[ns]"
    assert closes.index[0] == pd.Timestamp("2015-01-02")

    ctrl = IqrMom.from_registry("iqrmom_ls").run()
    timed_algo = IqrMom.from_registry("iqrmom_ls_timed")
    timed = timed_algo.run()
    for res in (ctrl, timed):
        assert len(res.equity) == 2691
        assert res.equity.index[0] == pd.Timestamp("2016-01-29")
        assert res.equity.index[-1] == pd.Timestamp("2026-10-09")
        assert np.isfinite(res.equity).all() and (res.equity > 0).all()
        assert res.B.shape == res.X.shape
        assert res.B.index.equals(res.equity.index)
        # dollar-neutral: net weight is zero every day
        assert res.B.sum(axis=1).abs().max() < 1e-9

    # --- rule invariants -------------------------------------------------
    # control: gross exposure is exactly 1.0 every day (+0.5 / -0.5)
    gross_c = ctrl.B.abs().sum(axis=1)
    assert np.allclose(gross_c, 1.0, atol=1e-9)
    # timed: gross exposure is the step scaler {0, 0.5, 1.0} only
    gross_t = timed.B.abs().sum(axis=1)
    assert set(np.round(gross_t.unique(), 6)) <= {0.0, 0.5, 1.0}
    assert (gross_t == 0.0).any() and (gross_t == 0.5).any()
    # decile books: both legs populated on invested days
    invested = gross_c > 0
    assert ((ctrl.B > 1e-12).sum(axis=1)[invested] >= 50).all()
    assert ((ctrl.B < -1e-12).sum(axis=1)[invested] >= 50).all()
    # the scaler's 60-month percentile history is first available at the
    # 2020-01-31 rebalance: timed == control strictly before it
    cut = pd.Timestamp("2020-01-31")
    assert np.allclose(
        timed.B.loc[: cut - pd.Timedelta(days=1)].values, ctrl.B.loc[: cut - pd.Timedelta(days=1)].values
    )
    assert np.allclose(timed.equity.loc[:cut].values, ctrl.equity.loc[:cut].values)
    assert not np.allclose(timed.B.values, ctrl.B.values)
    # IQR diagnostics stashed by run(): percentile starts 2020-01-31
    assert timed_algo._iqr_pct.first_valid_index() == cut

    # --- rebalances land on last trading days ---------------------------
    chg = ctrl.B.diff().abs().sum(axis=1)
    chg_dates = chg.index[chg > 1e-12][1:]  # skip the first (entry) row
    idx = closes.index
    for d in chg_dates:
        nxt = idx[idx > d]
        assert len(nxt) == 0 or nxt[0].month != d.month, f"rebalance on {d.date()} is not a last trading day"

    # --- validated standalone numbers (root build, 2026-10-22) ----------
    # Sandbox (calendar labels): ls 3.39/0.31/-24.47, timed 5.67/0.58/-21.59.
    # Root differs only by the last-trading-day month-end labels (S2.2).
    c, s, d = _stats(ctrl.equity)
    print(f"iqrmom_ls: CAGR={c:.2%} Sharpe={s:.2f} MaxDD={d:.2%}")
    assert abs(c - 0.0351) < 0.005 and abs(s - 0.32) < 0.03
    assert abs(d - (-0.2414)) < 0.005
    c2, s2, d2 = _stats(timed.equity)
    print(f"iqrmom_ls_timed: CAGR={c2:.2%} Sharpe={s2:.2f} MaxDD={d2:.2%}")
    assert abs(c2 - 0.0580) < 0.005 and abs(s2 - 0.59) < 0.03
    assert abs(d2 - (-0.2132)) < 0.005
    # structural validation: the overlay must beat the control on all three
    assert c2 > c and s2 > s and d2 > d

    # --- runner accounting ----------------------------------------------
    # B is decision-date aligned (no inner shift): the runner's
    # (B.shift(1) * (X - 1)).sum(axis=1) must reproduce each equity.
    for res in (ctrl, timed):
        pr = (res.B.shift(1) * (res.X - 1.0)).sum(axis=1)
        eq_r = (1.0 + pr.fillna(0.0)).cumprod()
        rel = float((eq_r - res.equity).abs().max() / res.equity.max())
        assert rel < 1e-9, f"runner accounting mismatch {rel}"

    # --- determinism ------------------------------------------------------
    again = IqrMom.from_registry("iqrmom_ls_timed").run()
    assert np.allclose(again.equity.values, timed.equity.values)
    assert np.allclose(again.B.values, timed.B.values)

    print("ALL IQRMOM TESTS PASSED")


if __name__ == "__main__":
    main()
