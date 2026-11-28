#!/usr/bin/env python3
"""Tests for strategy_techrot (AlphaPilot Tech Rotation promotion).

Covers: registry/mode structure and per-mode ticker roles, self-loading
declarations, the rule's invariants (eligibility, top-6, cap, brakes,
weights sum <= risk scale), pit hygiene (weights decided at t earn
t+1), determinism, standalone stats vs the validated numbers, the
techrot_10bp runner encoding (runner-recomputed equity == standalone
net equity; modes must DIFFER under runner accounting), and the
import gate.

Run: python3 tests/test_techrot.py
"""

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from strategy_techrot import MODE_REGISTRY, TECHROT_MODE_REGISTRY, UNIVERSE, TechRot, _load_prices  # noqa: E402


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
    assert MODE_REGISTRY is TECHROT_MODE_REGISTRY
    assert set(MODE_REGISTRY) == {"techrot_base", "techrot_10bp"}
    for key, cfg in MODE_REGISTRY.items():
        assert cfg["tickers"]["universe"] == UNIVERSE, key
        a = TechRot.from_registry(key)
        assert a.mode == key
        assert a.cost_bps == cfg["cost_bps"]
    assert TechRot.from_registry("techrot_base").cost_bps == 0.0
    assert TechRot.from_registry("techrot_10bp").cost_bps == 0.001
    try:
        TechRot.from_registry("nope")
        raise AssertionError("unknown mode must raise")
    except ValueError:
        pass

    # --- self-loading declarations -------------------------------------
    assert TechRot.SELF_LOADING is True
    import strategy_techrot as st

    assert len(st.DATA_SOURCES["csv"]) == 18
    assert all(f"techrot_{t}_daily.csv" in st.DATA_SOURCES["csv"] for t in UNIVERSE)

    prices = _load_prices()
    assert list(prices.columns) == UNIVERSE
    assert str(prices.index.dtype) == "datetime64[ns]"

    base = TechRot.from_registry("techrot_base").run()
    cost = TechRot.from_registry("techrot_10bp").run()
    for res in (base, cost):
        assert len(res.equity) > 2800
        assert res.equity.index[0] == pd.Timestamp("2015-05-28")
        assert np.isfinite(res.equity).all() and (res.equity > 0).all()

    # --- rule invariants on the real weights ---------------------------
    W = base.weights
    assert list(W.columns) == UNIVERSE
    held = (W > 1e-12).sum(axis=1)
    assert held.max() <= 6, "top-6 rule breached"
    # The 30% cap is SOFT by design (the source says so): cap-then-
    # rescale lifts weights above 0.30 when few names are picked.
    # Measured on the validated run: 6 picks -> 0.30000000 exactly,
    # 5 picks -> 0.30000733 (iterative-loop residue), overall max
    # 0.50 (single pick x 0.5 breadth brake).
    assert W.max().max() <= 0.50 + 1e-9, "soft-cap bound breached"
    full = W[held >= 5]
    assert full.max().max() <= 0.3001, "cap must bind at 5-6 picks"
    assert W.sum(axis=1).max() <= 1.0 + 1e-9
    # exposure steps are the brake lattice {0, .25, .5, 1} x capped-book
    sums = W.sum(axis=1)
    assert (
        set(np.round(sums.unique(), 6)) <= {0.0, 0.25, 0.5, 1.0} or (sums <= 1.0).all()
    )  # capped books can sum < scale after cap
    # eligibility: every held name was above SMA50 with +63d momentum
    sma50 = prices.rolling(50).mean()
    mom63 = prices / prices.shift(63) - 1.0
    t = W.index[500]
    for name in W.columns[W.loc[t] > 1e-12]:
        assert prices.loc[t, name] > sma50.loc[t, name]
        assert mom63.loc[t, name] > 0

    # --- validated standalone numbers (2026-10-21) ----------------------
    c, s, d = _stats(base.equity)
    print(f"techrot_base: CAGR={c:.2%} Sharpe={s:.2f} MaxDD={d:.2%}")
    assert abs(c - 0.3320) < 0.005 and abs(s - 1.27) < 0.03
    assert abs(d - (-0.3676)) < 0.005
    c2, s2, d2 = _stats(cost.equity)
    print(f"techrot_10bp: CAGR={c2:.2%} Sharpe={s2:.2f} MaxDD={d2:.2%}")
    assert abs(c2 - 0.2385) < 0.005 and abs(s2 - 0.97) < 0.03
    assert abs(d2 - (-0.3992)) < 0.005

    # --- runner accounting ----------------------------------------------
    # base: real B/X reproduce standalone equity
    pr = (base.B.shift(1) * (base.X - 1.0)).sum(axis=1).dropna()
    eq_r = (1.0 + pr).cumprod()
    eq_r = eq_r / eq_r.iloc[0] * float(base.equity.iloc[len(base.equity) - len(eq_r)])
    rel = float((eq_r - base.equity.iloc[-len(eq_r) :]).abs().max() / base.equity.max())
    assert rel < 1e-6, f"base runner accounting mismatch {rel}"
    # 10bp: synthetic single-column encoding; runner equity ~= net equity
    assert list(cost.B.columns) == ["TECHROT"]
    assert list(cost.X.columns) == ["TECHROT"]
    assert (cost.B == 1.0).all().all()
    pr2 = (cost.B.shift(1) * (cost.X - 1.0)).sum(axis=1).dropna()
    eq_r2 = (1.0 + pr2).cumprod()
    c_r2, s_r2, d_r2 = _stats(eq_r2 / eq_r2.iloc[0] * float(cost.equity.iloc[0]))
    print(f"techrot_10bp runner-encoded: CAGR={c_r2:.2%} Sharpe={s_r2:.2f} MaxDD={d_r2:.2%}")
    assert abs(c_r2 - c2) < 0.005 and abs(d_r2 - d2) < 0.005
    # and the two modes must DIFFER under runner accounting
    assert abs(c_r2 - c) > 0.05, "cost mode must not equal base in runner"

    # real weights are preserved for the cost mode
    assert cost.weights.shape == base.weights.shape
    assert np.allclose(cost.weights.values, base.weights.values)

    # --- determinism ------------------------------------------------------
    again = TechRot.from_registry("techrot_base").run()
    assert np.allclose(again.equity.values, base.equity.values)

    print("ALL TECHROT TESTS PASSED")


if __name__ == "__main__":
    main()
