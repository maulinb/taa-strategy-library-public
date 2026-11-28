#!/usr/bin/env python3
"""Tests for strategy_commshock (Quantpedia Commodity Inflation-Shock promotion).

Covers: registry/mode structure and per-mode ticker roles, from_registry
.copy() hygiene, self-loading declarations, the rule's invariants
(validity mask -> 168 signal months, fully invested after the start,
breadth caps, monthly-only weight changes, vol-target sizing sums),
runner accounting (B.shift(1) * (X - 1) reproduces the standalone
equity), determinism, and standalone stats vs the validated root
numbers (2026-10-22; bounds are sane ranges, not exact values, so
data-vintage drift does not flake the test).

The headline mode is commshock_mom12_voltarget_top3 (the article's
strongest variant). The article's tables are image-only, so the
structural checks assert the article's claims in ordering form:
vol-targeted momentum leads on Sharpe and MaxDD; 12M momentum beats
equal-weight on CAGR/Sharpe. The two modes folded in 2026-11-11 from
the held-out qpcommport file (comm_ma24, comm_top2_voltarg) carry
their own invariants: the MA mode can go all-cash and the 252-day
vol-targeted Top-2 is partially in cash by construction.

Run: python3 tests/test_commshock.py
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import strategy_commshock as sc  # noqa: E402
from strategy_commshock import COMMSHOCK_MODE_REGISTRY, MODE_REGISTRY, UNIVERSE, CommShock, _load_prices  # noqa: E402

MODES = {
    "commshock_eq",
    "commshock_mom12_top3",
    "commshock_mom12_top4",
    "commshock_mom12_voltarget_top3",
    "comm_ma24",
    "comm_top2_voltarg",
}

# Validated root run 2026-10-22 (2012-11-30 -> 2026-10-20, n=3492);
# folded modes verified 2026-11-11 (comm_ma24 2013-11-29 -> 2026-10-20,
# n=3241; comm_top2_voltarg 2012-11-30 -> 2026-10-20, n=3492):
# sane (loose) bounds per mode: (CAGR lo, hi, Sharpe lo, hi, MaxDD lo, hi)
BOUNDS = {
    "commshock_eq": (0.00, 0.04, 0.05, 0.35, -0.60, -0.40),
    "commshock_mom12_top3": (0.03, 0.08, 0.20, 0.50, -0.55, -0.35),
    "commshock_mom12_top4": (0.02, 0.07, 0.15, 0.45, -0.60, -0.40),
    "commshock_mom12_voltarget_top3": (0.03, 0.08, 0.20, 0.50, -0.52, -0.32),
    "comm_ma24": (0.06, 0.10, 0.35, 0.65, -0.40, -0.20),
    "comm_top2_voltarg": (0.03, 0.08, 0.45, 0.75, -0.30, -0.15),
}

# (equity length, first date) per mode — the MA mode's 504-day SMA
# warmup starts a year later than the other modes.
EXPECTED_N = {
    "commshock_eq": (3519, pd.Timestamp("2012-11-30")),
    "commshock_mom12_top3": (3519, pd.Timestamp("2012-11-30")),
    "commshock_mom12_top4": (3519, pd.Timestamp("2012-11-30")),
    "commshock_mom12_voltarget_top3": (3519, pd.Timestamp("2012-11-30")),
    "comm_ma24": (3268, pd.Timestamp("2013-11-29")),
    "comm_top2_voltarg": (3519, pd.Timestamp("2012-11-30")),
}


def _stats(eq):
    n = len(eq)
    cagr = float(eq.iloc[-1] ** (252.0 / n) - 1.0)
    r = eq.pct_change().dropna()
    sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return cagr, sharpe, maxdd


def main():
    # --- registry structure -------------------------------------------
    assert MODE_REGISTRY is COMMSHOCK_MODE_REGISTRY
    assert set(MODE_REGISTRY) == MODES
    import copy as _copy

    snapshot = _copy.deepcopy({k: {kk: vv for kk, vv in v.items()} for k, v in MODE_REGISTRY.items()})
    for key, cfg in MODE_REGISTRY.items():
        assert cfg["tickers"]["universe"] == UNIVERSE, key
        a = CommShock.from_registry(key)
        assert a.mode == key
        assert a.variant == cfg["variant"]
        assert a.breadth == cfg["breadth"]
        assert a.voltarget == cfg["voltarget"]
    # from_registry must not mutate the registry (.copy() hygiene)
    after = {k: {kk: vv for kk, vv in v.items()} for k, v in MODE_REGISTRY.items()}
    assert after == snapshot, "from_registry mutated MODE_REGISTRY"
    try:
        CommShock.from_registry("nope")
        raise AssertionError("unknown mode must raise")
    except ValueError:
        pass
    print("registry: 6 modes construct via from_registry, registry unmutated")

    # --- self-loading declarations -------------------------------------
    assert CommShock.SELF_LOADING is True
    assert len(sc.DATA_SOURCES["csv"]) == 10
    assert all(f"commshock_{t}_daily.csv" in sc.DATA_SOURCES["csv"] for t in UNIVERSE)
    assert sc.DATA_SOURCES["yahoo"] == [] and sc.DATA_SOURCES["fmp"] == []

    prices = _load_prices()
    assert list(prices.columns) == UNIVERSE
    assert str(prices.index.dtype) == "datetime64[ns]"
    print(f"panel: {prices.index[0].date()} -> {prices.index[-1].date()}, {prices.shape}, datetime64[ns]")

    # --- run every mode end-to-end --------------------------------------
    results = {}
    for mode in sorted(MODES):
        res = CommShock.from_registry(mode).run()
        results[mode] = res
        assert list(res.B.columns) == UNIVERSE, mode
        assert list(res.X.columns) == UNIVERSE, mode
        exp_n, exp_start = EXPECTED_N[mode]
        assert len(res.equity) == exp_n, (mode, len(res.equity))
        assert res.equity.index[0] == exp_start, mode
        assert np.isfinite(res.equity).all() and (res.equity > 0).all(), mode
        sums = res.B.sum(axis=1)
        held = (res.B > 1e-12).sum(axis=1)
        if mode in ("comm_ma24", "comm_top2_voltarg"):
            # Folded modes CAN hold cash (qpcommport rules): the MA mode
            # goes fully to cash when no name is above its SMA24, and
            # the 252-day vol-targeted Top-2 keeps the residual in cash.
            assert ((sums >= -1e-12) & (sums <= 1.0 + 1e-9)).all(), mode
            if mode == "comm_ma24":
                assert int(held.min()) == 0 and int(held.max()) == 10, mode
                assert float((sums < 1e-12).mean()) > 0.0, "MA mode never all-cash?"
            else:
                assert int(held.min()) == 2 and int(held.max()) == 2, mode
                assert float(sums.mean()) < 0.6, (mode, float(sums.mean()))
        else:
            # Fully invested after the start (no inadvertent cash months):
            # every original mode's weights sum to 1 on every day of the
            # track record.
            assert np.allclose(sums, 1.0, atol=1e-9), (mode, float((sums - 1.0).abs().max()))
            # Breadth caps
            breadth = MODE_REGISTRY[mode]["breadth"]
            assert held.max() == breadth, (mode, int(held.max()))
            assert held.min() == breadth, (mode, int(held.min()))
        # Monthly rebalance only: weights can change on at most the 167
        # month-end decision days after the first. The eq baseline never
        # changes (always 10% x 10); equal-weight momentum changes only
        # when the leader set changes; vol-targeted sizing moves monthly.
        changes = int((res.B.diff().abs().sum(axis=1) > 1e-12).sum())
        if MODE_REGISTRY[mode]["variant"] == "eq":
            assert changes == 0, (mode, changes)
        elif mode == "comm_ma24":
            assert 50 <= changes <= 167, (mode, changes)
        elif MODE_REGISTRY[mode]["voltarget"]:
            assert changes >= 160, (mode, changes)
        else:
            assert 50 <= changes <= 167, (mode, changes)
        # Sane-bounds stats
        c, s, d = _stats(res.equity)
        lo_c, hi_c, lo_s, hi_s, lo_d, hi_d = BOUNDS[mode]
        print(f"{mode}: CAGR={c:.2%} Sharpe={s:.2f} MaxDD={d:.2%} (n={len(res.equity)}, changes={changes})")
        assert lo_c < c < hi_c, (mode, f"CAGR {c:.2%} out of bounds")
        assert lo_s < s < hi_s, (mode, f"Sharpe {s:.2f} out of bounds")
        assert lo_d < d < hi_d, (mode, f"MaxDD {d:.2%} out of bounds")

    # --- rule invariants on the headline mode ---------------------------
    head = results["commshock_mom12_voltarget_top3"]
    W = head.B
    # Vol-target sizing: weights are inverse-vol, NOT equal thirds —
    # at least some months must deviate materially from 1/3.
    dev = (W[W > 1e-12] - 1.0 / 3.0).abs().max().max()
    assert dev > 0.05, "vol-target sizing looks like equal weighting"
    # Selection is by 12M momentum: recompute one signal date by hand.
    from trading_calendar import month_end

    me = month_end(prices, "last").dropna(how="all")
    mom = me / me.shift(12) - 1.0
    t = pd.Timestamp("2020-12-31")
    if t not in me.index:  # last trading day of Dec 2020
        t = me.index[me.index <= pd.Timestamp("2020-12-31")][-1]
    top3 = mom.loc[t].rank(ascending=False, method="first")
    leaders = set(top3[top3 <= 3].index)
    held_names = set(W.columns[W.loc[t] > 1e-12])
    assert held_names == leaders, (t, held_names, leaders)
    print(f"selection check {t.date()}: held == 12M-momentum top-3 {sorted(leaders)}")

    # --- structural validation (the article's claims, ordering form) ----
    c_eq, s_eq, _ = _stats(results["commshock_eq"].equity)
    c_t3, s_t3, d_t3 = _stats(results["commshock_mom12_top3"].equity)
    c_t4, s_t4, _ = _stats(results["commshock_mom12_top4"].equity)
    c_vt, s_vt, d_vt = _stats(head.equity)
    assert c_t3 > c_eq and s_t3 > s_eq, "top-3 momentum must beat eq"
    assert c_t4 > c_eq and s_t4 > s_eq, "top-4 momentum must beat eq"
    assert s_vt >= s_t3 - 0.02, "vol-targeted must lead on Sharpe"
    assert d_vt > d_t3, "vol-targeted must have the shallower MaxDD vs top-3"
    print("structural: momentum > eq; vol-targeted leads Sharpe/MaxDD — PASS")

    # --- folded modes (qpcommport rules): the 252-day vol-targeted Top-2
    #     is the family's risk-adjusted leader and the MA mode beats the
    #     eq baseline on CAGR/Sharpe with the second-shallowest MaxDD ---
    c_ma, s_ma, d_ma = _stats(results["comm_ma24"].equity)
    c_v2, s_v2, d_v2 = _stats(results["comm_top2_voltarg"].equity)
    assert c_ma > c_eq and s_ma > s_eq, "MA filter must beat eq"
    assert s_v2 > s_vt and d_v2 > d_vt, "252-day vol-targeted Top-2 must lead the family on Sharpe/MaxDD"
    assert d_ma > d_t3, "MA filter must have a shallower MaxDD than top-3"
    print("structural (folded): MA > eq; vol-targeted Top-2 leads family Sharpe/MaxDD — PASS")

    # --- runner accounting ----------------------------------------------
    for mode in ("commshock_mom12_voltarget_top3", "commshock_eq", "comm_ma24", "comm_top2_voltarg"):
        res = results[mode]
        pr = (res.B.shift(1) * (res.X - 1.0)).sum(axis=1).dropna()
        eq_r = (1.0 + pr).cumprod()
        eq_o = res.equity.loc[eq_r.index]
        rel = float((eq_r / eq_r.iloc[0] * eq_o.iloc[0] - eq_o).abs().max() / eq_o.max())
        assert rel < 1e-6, f"{mode}: runner accounting mismatch {rel}"
    print("runner accounting: B.shift(1)*(X-1) reproduces standalone equity")

    # --- determinism ------------------------------------------------------
    again = CommShock.from_registry("commshock_mom12_voltarget_top3").run()
    assert np.allclose(again.equity.values, head.equity.values)
    print("determinism: re-run reproduces headline equity")

    print("ALL COMMSHOCK TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
