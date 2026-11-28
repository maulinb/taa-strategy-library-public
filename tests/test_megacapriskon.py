#!/usr/bin/env python3
"""Tests for strategy_megacapriskon (AlphaPilot Mega-Cap Risk-On promotion).

Covers: registry/mode structure (primary mode only — the same-day
sensitivity is HELD in the sandbox, see the docstring D1), self-loading
declarations, the rule's invariants (four exposure states, equal
weights, votes 0..3, first trade 2021-05-26), determinism, standalone
published-window figures vs the validated numbers (root file, corrected
friction — the sandbox's quoted figures are superseded, see the
docstring discrepancy (6)), the friction level (guards the sandbox's
phantom-turnover bug from returning), and the runner accounting
(runner-recomputed equity == standalone net equity via B/X + declared
fee; no synthetic encoding).

Run: python3 tests/test_megacapriskon.py
"""

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from strategy_megacapriskon import (  # noqa: E402
    MAG7,
    MEGACAPRISKON_MODE_REGISTRY,
    MODE_REGISTRY,
    PUB_END,
    START,
    MegaCapRiskOn,
    _load_panel,
)
from utils import to_rebalance  # noqa: E402


def _stats(eq):
    n = len(eq)
    yrs = n / 252.0
    cagr = float(eq.iloc[-1] ** (1 / yrs) - 1)
    r = eq.pct_change().dropna()
    sharpe = float(r.mean() / r.std() * math.sqrt(252)) if r.std() > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1).min())
    return cagr, sharpe, maxdd


def main():
    # --- registry structure -------------------------------------------
    assert MODE_REGISTRY is MEGACAPRISKON_MODE_REGISTRY
    assert set(MODE_REGISTRY) == {"megacapriskon"}, (
        "primary mode only: megacapriskon_sameday is HELD in the sandbox (D1)"
    )
    assert "megacapriskon_sameday" not in MODE_REGISTRY
    cfg = MODE_REGISTRY["megacapriskon"]
    assert cfg["execution"] == "next_close"
    assert cfg["tickers"] == {t: t for t in MAG7}
    a = MegaCapRiskOn.from_registry("megacapriskon")
    assert a.mode == "megacapriskon"
    assert a.execution == "next_close"
    try:
        MegaCapRiskOn.from_registry("nope")
        raise AssertionError("unknown mode must raise")
    except ValueError:
        pass
    try:
        MegaCapRiskOn.from_registry("megacapriskon_sameday")
        raise AssertionError("held same-day mode must raise")
    except ValueError:
        pass

    # --- self-loading declarations -------------------------------------
    assert MegaCapRiskOn.SELF_LOADING is True
    import strategy_megacapriskon as st

    assert st.DATA_SOURCES["csv"] == ["taa_prices.csv"]
    assert sorted(st.DATA_SOURCES["yahoo"]) == sorted(MAG7)

    prices = _load_panel()
    assert list(prices.columns) == MAG7
    assert str(prices.index.dtype) == "datetime64[ns]"
    assert len(prices) > 3000

    res = MegaCapRiskOn.from_registry("megacapriskon").run()
    assert np.isfinite(res.equity).all() and (res.equity > 0).all()
    assert res.first_trade == pd.Timestamp("2021-05-26")
    assert str(res.first_trade)[:10] == "2021-05-26"

    # --- rule invariants on the real weights ---------------------------
    B = res.B
    assert list(B.columns) == MAG7
    # four exposure states only, equal weight per name
    exposure = B.sum(axis=1)
    states = set(np.round(exposure.unique(), 6))
    assert states <= {0.0, 0.333333, 0.666667, 1.0}, f"exposure states {states}"
    for c in MAG7:
        assert np.allclose(B[c], exposure / 7.0), "equal-weight rule breached"
    # votes 0..3, exposure == votes/3 once the 100-day MA exists
    # (before the first vote day exposure is forced 0.0 per D-warmup)
    assert set(res.votes.unique()) <= {0, 1, 2, 3}
    assert np.allclose(res.exposure.loc["2021-05-26":], res.votes.loc["2021-05-26":] / 3.0)
    assert np.allclose(exposure, res.exposure.loc[B.index])
    # pre-vote position is cash (page: "held no positions"); first trade
    # is the first day the 100-day MA exists
    assert float(exposure.loc[:"2021-05-25"].max()) == 0.0
    assert float(exposure.loc["2021-05-26"]) > 0.0
    # avg exposure in the published window
    avg_exp = float(res.exposure.loc[START:PUB_END].mean())
    print(f"avg exposure (published window): {avg_exp:.1%} (source: 61%)")
    assert abs(avg_exp - 0.635) < 0.01

    # --- validated standalone numbers (root file, 2026-11-24) ----------
    pub = res.equity.loc[START:PUB_END]
    pub = pub / pub.iloc[0]
    c, s, d = _stats(pub)
    print(f"megacapriskon published-window: CAGR={c:.2%} Sharpe={s:.2f} MaxDD={d:.2%} total={pub.iloc[-1] - 1:+.1%}")
    assert abs(c - 0.2164) < 0.003, f"CAGR {c:.4f} vs validated 0.2164"
    assert abs(s - 1.21) < 0.05, f"Sharpe {s:.2f} vs validated 1.21"
    assert abs(d - (-0.2618)) < 0.005, f"MaxDD {d:.4f} vs validated -0.2618"
    assert abs(float(pub.iloc[-1] - 1) - 2.150) < 0.02
    # yearly figures (page: 2022 -19.7%, 2023 +82%)
    yr = pub.resample("YE").last().pct_change()
    yr.index = yr.index.year
    print("yearly: " + " ".join(f"{int(y)}:{v:+.1%}" for y, v in yr.items() if not np.isnan(v)))
    assert abs(float(yr.loc[2022]) - (-0.202)) < 0.01
    assert abs(float(yr.loc[2023]) - 0.706) < 0.02

    # --- friction level (guards the sandbox phantom-turnover bug) ------
    # The sandbox charged 6.16% in the published window (phantom (1-exp)
    # turnover on partial-exposure days); the true friction is ~2.8%.
    total_fee = float(res.fees.sum().sum())
    print(f"total friction paid: {total_fee:.1%} of starting capital (source: 7.0%)")
    assert 0.02 < total_fee < 0.04, f"friction {total_fee:.4f} outside 2-4% band"

    # --- benchmark sanity (data-series check) --------------------------
    bh = (1.0 + prices.pct_change(fill_method=None).mean(axis=1).fillna(0.0)).cumprod()
    bh = bh.loc[START:PUB_END]
    bh = bh / bh.iloc[0]
    bc, _, _ = _stats(bh)
    print(f"benchmark same window: CAGR={bc:.2%} total={bh.iloc[-1] - 1:+.1%} (source: +256.6% / ~24%/yr)")
    assert abs(float(bh.iloc[-1] - 1) - 2.618) < 0.02
    assert abs(bc - 0.2455) < 0.005

    # --- determinism ----------------------------------------------------
    res2 = MegaCapRiskOn.from_registry("megacapriskon").run()
    assert res.equity.equals(res2.equity), "run must be deterministic"
    assert res.B.equals(res2.B)

    # --- runner accounting ----------------------------------------------
    # The runner recomputes returns as (B.shift(1) * (X-1)).sum minus the
    # declared fee (to_rebalance turnover x 0.03%); that must reproduce
    # the standalone net equity. No synthetic encoding in this file.
    assert list(res.B.columns) == MAG7 and list(res.X.columns) == MAG7
    pr = (res.B.shift(1) * (res.X - 1.0)).sum(axis=1)
    fee_cost = (to_rebalance(res.B, res.X).abs() * res.fee).sum(axis=1)
    pr = (pr - fee_cost).dropna()
    eq_r = (1.0 + pr).cumprod()
    common = eq_r.index
    lhs = eq_r / eq_r.iloc[0]
    rhs = res.equity.loc[common] / res.equity.loc[common[0]]
    rel = float((lhs - rhs).abs().max())
    print(f"runner-rebuild max rel diff: {rel:.2e}")
    assert rel < 1e-6, f"runner accounting mismatch {rel}"

    print("ALL TESTS PASSED")


if __name__ == "__main__":
    main()
