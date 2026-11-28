#!/usr/bin/env python3
"""Tests for strategy_qpetfmom (Quantpedia ETF Momentum Selective-Hedge
promotion, Pauchlyová Dec 2024).

Covers: registry/mode structure and per-mode ticker roles, from_registry
.copy() hygiene, self-loading declarations, the rule's invariants
(top-4 equal-weight longs, single -30% short gated by the 20d>250d
correlation filter, long-only mode never short), month-end labels on
last trading days (SS2.2), Convention-A accounting reproduction
(decision weights + single shift + turnover/borrow costs reproduce
the standalone equity), the runner synthetic encoding (runner-recomputed
equity == standalone NET equity; modes DIFFER under runner accounting),
determinism, and standalone stats vs the validated root numbers
(2026-10-22; bounds are sane ranges, not exact values, so data-vintage
drift does not flake the test).

The headline mode is qpetfmom_hedge. Paper (Quantpedia Table 10,
2006-04 -> 2023-02): CAR 9.36%, vol 14.25%, MaxDD -27.37%, Sharpe 0.66.
Our paper-window slice starts 2007-04-30 (warmup, deviation A2).

Run: python3 tests/test_qpetfmom.py
"""

import copy as _copy
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import strategy_qpetfmom as sq  # noqa: E402
from strategy_qpetfmom import (  # noqa: E402
    MODE_REGISTRY,
    QPETFMOM_MODE_REGISTRY,
    UNIVERSE,
    Qpetfmom,
    _load_panel,
    _momentum_scores,
    _signals,
)
from trading_calendar import month_end  # noqa: E402

MODES = {"qpetfmom_hedge", "qpetfmom_longonly"}

# Validated root run 2026-10-22 (2007-04-30 -> 2026-10-22, n=5084):
# sane (loose) bounds per mode: (CAGR lo, hi, Sharpe lo, hi, MaxDD lo, hi)
BOUNDS = {
    "qpetfmom_hedge": (0.090, 0.106, 0.60, 0.76, -0.36, -0.29),
    "qpetfmom_longonly": (0.090, 0.106, 0.63, 0.79, -0.41, -0.34),
}


def _stats(eq):
    n = len(eq)
    cagr = float(eq.iloc[-1] ** (252.0 / n) - 1.0)
    r = eq.pct_change().dropna()
    sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return cagr, sharpe, maxdd


def _paper_window(eq):
    pw = eq[(eq.index >= "2006-04-01") & (eq.index <= "2023-02-28")]
    return pw / pw.iloc[0]


def main():
    # --- registry structure -------------------------------------------
    assert MODE_REGISTRY is QPETFMOM_MODE_REGISTRY
    assert set(MODE_REGISTRY) == MODES
    snapshot = _copy.deepcopy(MODE_REGISTRY)
    for key, cfg in MODE_REGISTRY.items():
        assert cfg["tickers"]["universe"] == UNIVERSE, key
        a = Qpetfmom.from_registry(key)
        assert a.mode == key
        assert a.short_leg == cfg["short_leg"]
        # mutating the instance's config must not pollute the registry
        a.config["tickers"]["universe"] = ["POLLUTED"]
    assert MODE_REGISTRY == snapshot, "from_registry must .copy()"
    assert Qpetfmom.from_registry("QPETFMOM_HEDGE").mode == "qpetfmom_hedge"
    try:
        Qpetfmom.from_registry("nope")
        raise AssertionError("unknown mode must raise")
    except ValueError:
        pass

    # --- self-loading declarations -------------------------------------
    assert Qpetfmom.SELF_LOADING is True
    assert sq.DATA_SOURCES["csv"] == ["taa_prices.csv"]
    assert sq.DATA_SOURCES["yahoo"] == [] and sq.DATA_SOURCES["fmp"] == []

    panel = _load_panel()
    assert list(panel.columns) == UNIVERSE
    assert str(panel.index.dtype) == "datetime64[ns]"

    # --- signal invariants ----------------------------------------------
    W, meta = _signals(panel)
    # SS2.2: every signal label is an actual trading day in the panel
    assert W.index.isin(panel.index).all()
    assert len(W) >= 230 and W.index[0] == pd.Timestamp("2007-04-30")
    # long leg: exactly 4 names at +25% in every signal
    assert ((W > 1e-12).sum(axis=1) == 4).all()
    assert np.allclose(W.values[W.values > 1e-12], 0.25)
    # short leg: at most one name, exactly -30%, present iff filter fired
    assert ((W < -1e-12).sum(axis=1) <= 1).all()
    assert np.allclose(W.values[W.values < -1e-12], -0.30)
    assert bool((meta["short_on"] == meta["filter"]).all())
    assert bool((meta["short_on"] == (W < -1e-12).any(axis=1)).all())
    assert bool(((meta["corr20"] > meta["corr250"]) == meta["filter"]).all())
    n_short = int(meta["short_on"].sum())
    assert 95 <= n_short <= 115, n_short  # validated: 105/235 (44.7%)

    # rule spot-checks recomputed from first principles
    me = month_end(panel, "last")
    rets = panel.pct_change()
    for t, expect_short in ((pd.Timestamp("2008-08-29"), False), (pd.Timestamp("2008-10-31"), True)):
        k = me.index.get_loc(t)
        score = _momentum_scores(me, k)
        ranked = score.sort_values(ascending=False)
        w = W.loc[t]
        assert set(w[w > 1e-12].index) == set(ranked.index[:4]), t
        if expect_short:
            assert w.idxmin() == ranked.index[-1] and w.min() == -0.30, t
            assert meta.loc[t, "corr20"] > meta.loc[t, "corr250"], t
        else:
            assert (w >= 0).all() and not meta.loc[t, "filter"], t
        assert len(rets.loc[:t]) >= 251

    # --- run both modes ---------------------------------------------------
    res = {m: Qpetfmom.from_registry(m).run() for m in MODES}
    hedge, longonly = res["qpetfmom_hedge"], res["qpetfmom_longonly"]
    for m, r in res.items():
        assert len(r.equity) >= 5000, m
        assert r.equity.index[0] == pd.Timestamp("2007-04-30"), m
        assert np.isfinite(r.equity).all() and (r.equity > 0).all(), m
        assert list(r.weights.columns) == UNIVERSE, m
        # decision weights change only on signal dates (monthly)
        chg = r.weights.diff().abs().sum(axis=1)
        chg_dates = set(chg[chg > 1e-9].index[1:])
        assert chg_dates <= set(meta.index), m
        # every weights row is a full long book (gross long = 100%)
        assert np.allclose(r.weights.clip(lower=0).sum(axis=1), 1.0), m
    # long-only: never short, anywhere
    assert (longonly.weights >= -1e-12).all().all()
    assert not longonly.meta["short_on"].any()
    # hedge: shorts appear in the decision weights exactly on filter months
    assert ((hedge.weights < -1e-12).sum(axis=1) <= 1).all()
    for t in meta.index[:-1]:  # last signal has no next trading day yet
        has_short = bool((hedge.weights.loc[t] < -1e-12).any())
        assert has_short == bool(meta.loc[t, "short_on"]), t

    # --- Convention-A accounting reproduction -----------------------------
    # Decision weights (unshifted) + the single shift(1) + the modelled
    # costs must reproduce the standalone net equity exactly. This pins
    # the Batch D1a single-lag timing: any extra inner lag breaks it.
    for m, r in res.items():
        Bd = r.weights
        Xg = panel.pct_change().add(1.0).fillna(1.0).loc[Bd.index]
        Be = Bd.shift(1).fillna(0.0)
        turnover = (Bd - Bd.shift(1).fillna(0.0)).abs().sum(axis=1)
        borrow = (-Be.clip(upper=0.0)).sum(axis=1) * sq.BORROW_RATE / 252.0
        port = (Be * (Xg - 1.0)).sum(axis=1) - turnover * sq.COST - borrow
        eq = (1.0 + port.fillna(0.0)).cumprod()
        assert np.allclose(eq.values, r.equity.values, atol=1e-9), m

    # --- validated standalone numbers (2026-10-22) ------------------------
    stats = {}
    for m, r in res.items():
        c, s, d = _stats(r.equity)
        stats[m] = (c, s, d)
        lo = BOUNDS[m]
        print(f"{m}: CAGR={c:.2%} Sharpe={s:.2f} MaxDD={d:.2%}")
        assert lo[0] < c < lo[1] and lo[2] < s < lo[3] and lo[4] < d < lo[5], m
    # paper-window slice: hedge replicates the paper and beats long-only
    pw = {m: _stats(_paper_window(r.equity)) for m, r in res.items()}
    print(
        f"qpetfmom_hedge paper-window: CAGR={pw['qpetfmom_hedge'][0]:.2%} "
        f"Sharpe={pw['qpetfmom_hedge'][1]:.2f} MaxDD={pw['qpetfmom_hedge'][2]:.2%} "
        f"(paper 9.36% / 0.66 / -27.37%)"
    )
    assert abs(pw["qpetfmom_hedge"][0] - 0.0936) < 0.01  # CAR within 1pp
    assert abs(pw["qpetfmom_hedge"][1] - 0.66) < 0.06  # Sharpe on target
    assert pw["qpetfmom_hedge"][0] > pw["qpetfmom_longonly"][0] + 0.005
    assert pw["qpetfmom_hedge"][2] > pw["qpetfmom_longonly"][2] + 0.02

    # --- runner accounting --------------------------------------------------
    # Both modes return the synthetic single-column encoding of the NET
    # series; the runner's (B.shift(1) * (X - 1)) must reproduce the
    # standalone net numbers (to the dropped first-day entry cost).
    for m, r in res.items():
        assert list(r.B.columns) == ["QPETFMOM"], m
        assert list(r.X.columns) == ["QPETFMOM"], m
        assert (r.B == 1.0).all().all(), m
        pr = (r.B.shift(1) * (r.X - 1.0)).sum(axis=1).dropna()
        eq_r = (1.0 + pr).cumprod()
        eq_r = eq_r / eq_r.iloc[0] * float(r.equity.iloc[len(r.equity) - len(eq_r)])
        c_r, s_r, d_r = _stats(eq_r)
        c, s, d = stats[m]
        print(f"{m} runner-encoded: CAGR={c_r:.2%} Sharpe={s_r:.2f} MaxDD={d_r:.2%}")
        assert abs(c_r - c) < 0.005 and abs(d_r - d) < 0.005, m
    # and the two modes must DIFFER under runner accounting
    assert abs(stats["qpetfmom_hedge"][2] - stats["qpetfmom_longonly"][2]) > 0.02
    assert not np.allclose(hedge.equity.values, longonly.equity.values)

    # --- determinism ------------------------------------------------------
    again = Qpetfmom.from_registry("qpetfmom_hedge").run()
    assert np.allclose(again.equity.values, hedge.equity.values)

    print("ALL QPETFMOM TESTS PASSED")


if __name__ == "__main__":
    main()
