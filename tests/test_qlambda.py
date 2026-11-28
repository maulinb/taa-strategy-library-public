#!/usr/bin/env python3
"""CI test for strategy_qlambda.py (El Khatib & Mukhamedova 2026,
Q-lambda inverse-risk objective).

Validates:
  - All 7 modes construct via from_registry() (registry unmutated)
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use)
  - Both French parquet caches resolve via ensure_cache
  - Every mode runs end-to-end on its self-loaded monthly panel;
    B rows are long-only simplex weights, B/X/equity share an index
  - Paper-window (2000-01 -> 2025-08) paper-style stats are in sane
    bounds around the validated root numbers (2026-10-22):
    qlambda_l1 10.63% gross / 15.13% vol / 0.61 Sharpe / -47.74%
    MaxDD / 7.0%/mo turnover / 10.43% net (VALIDATED-STRUCTURAL vs
    published 9.50 / 15.20 / 0.56 / -50.70 / 33.3 / 8.50 — the
    turnover/net gap is the disclosed SLSQP-vs-sampler mechanism)
  - The paper's lambda-insensitivity fingerprint: l05/l2 ~= l1
  - Runner accounting: (B.shift(1) * (X - 1)) reproduces gross_ret
    from the second held month; net = gross - 25bp * lagged turnover
  - Determinism (SLSQP is seed-free)

Run: python3 tests/test_qlambda.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import copy as _copy
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import strategy_qlambda as sq  # noqa: E402
from strategy_qlambda import (  # noqa: E402
    FF23_ROLES,
    MODE_REGISTRY,
    QLAMBDA_MODE_REGISTRY,
    QLambda,
    _load_panel,
    _paper_style_stats,
)

MODES = {
    "qlambda_l1",
    "qlambda_l05",
    "qlambda_l2",
    "qlambda_maxsharpe",
    "qlambda_markowitz",
    "qlambda_ew",
    "qlambda_riskparity",
}

FF_COLS = ["SMALL LoBM", "ME1 BM2", "SMALL HiBM", "BIG LoBM", "ME2 BM2", "BIG HiBM"]

PAPER_START = pd.Timestamp("2000-01-31")
PAPER_END = pd.Timestamp("2025-08-31")

# Sane (loose) bounds per mode on the paper window, paper-style stats:
# (gross lo/hi, vol lo/hi, Sharpe lo/hi, MaxDD lo/hi, turnover lo/hi, net lo/hi)
BOUNDS = {
    "qlambda_l1": (0.095, 0.118, 0.140, 0.165, 0.52, 0.70, -0.53, -0.43, 0.04, 0.11, 0.093, 0.115),
    "qlambda_l05": (0.095, 0.118, 0.140, 0.165, 0.52, 0.70, -0.53, -0.43, 0.04, 0.11, 0.093, 0.115),
    "qlambda_l2": (0.095, 0.118, 0.140, 0.165, 0.52, 0.70, -0.53, -0.43, 0.04, 0.11, 0.093, 0.115),
    "qlambda_maxsharpe": (0.110, 0.135, 0.160, 0.190, 0.53, 0.71, -0.62, -0.52, 0.07, 0.15, 0.105, 0.130),
    "qlambda_markowitz": (0.097, 0.120, 0.140, 0.165, 0.51, 0.69, -0.55, -0.44, 0.11, 0.19, 0.093, 0.115),
    "qlambda_ew": (0.085, 0.100, 0.165, 0.190, 0.40, 0.58, -0.59, -0.49, 0.00, 0.005, 0.085, 0.100),
    "qlambda_riskparity": (0.087, 0.103, 0.160, 0.185, 0.41, 0.59, -0.585, -0.485, 0.004, 0.012, 0.087, 0.103),
}


def main():
    # 1. Registry + construction (+ .copy() hygiene)
    assert hasattr(sq, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    assert MODE_REGISTRY is QLAMBDA_MODE_REGISTRY
    assert set(MODE_REGISTRY) == MODES, f"unexpected modes: {set(MODE_REGISTRY)}"
    snapshot = _copy.deepcopy(QLAMBDA_MODE_REGISTRY)
    for mode in sorted(MODES):
        algo = QLambda.from_registry(mode)
        assert algo.mode == mode
        assert algo.objective == QLAMBDA_MODE_REGISTRY[mode]["objective"]
        assert algo.config is not QLAMBDA_MODE_REGISTRY[mode]
        assert algo.tickers == FF23_ROLES, f"{mode}: tickers role map"
        print(f"{mode}: constructed OK")
    assert QLAMBDA_MODE_REGISTRY == snapshot, "from_registry mutated the registry"
    try:
        QLambda.from_registry("nope")
        raise AssertionError("unknown mode must raise")
    except ValueError:
        pass

    # 2. Declare-then-use compliance
    assert hasattr(sq, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert getattr(QLambda, "SELF_LOADING", False) is True, (
        "SELF_LOADING must be True (self-loads monthly French panels)"
    )
    assert sq.DATA_SOURCES["parquet"] == ["french_6port_2x3_monthly.parquet", "french_ff5_monthly.parquet"]
    assert sq.DATA_SOURCES["yahoo"] == [] and sq.DATA_SOURCES["csv"] == []

    # 3. Data caches present via ensure_cache (both already registered)
    from data.ensure_cache import ensure_cache

    for name in sq.DATA_SOURCES["parquet"]:
        p = ensure_cache(name)
        assert p is not None and os.path.exists(p), f"cache missing: {name}"
    print("data caches: both French parquets present")

    # 4. Panel contract: 6 French columns, month-end ns index
    R, rf = _load_panel(FF23_ROLES)
    assert list(R.columns) == FF_COLS
    assert str(R.index.dtype) == "datetime64[ns]"
    assert bool((R.index == R.index + pd.offsets.MonthEnd(0)).all()), "panel index must be month-end labels"
    assert len(R) > 1000 and not rf.isna().any()

    # 5. End-to-end runs, all modes; structure + paper-window bounds
    results = {}
    stats = {}
    for mode in sorted(MODES):
        res = QLambda.from_registry(mode).run()
        results[mode] = res
        assert res.B.index.equals(res.X.index)
        assert res.B.index.equals(res.equity.index)
        assert list(res.B.columns) == FF_COLS
        assert len(res.equity) > 1000, f"{mode}: track record too short"
        assert np.isfinite(res.equity).all() and (res.equity > 0).all()
        # long-only simplex rows (no zero-filled warmup: B starts held)
        assert float(res.B.min().min()) >= 0.0 and float(res.B.max().max()) <= 1.0
        assert np.allclose(res.B.sum(axis=1), 1.0, atol=1e-6), f"{mode}: B rows must sum to 1"
        m = (res.net_ret.index >= PAPER_START) & (res.net_ret.index <= PAPER_END)
        s = _paper_style_stats(res.net_ret[m], res.gross_ret[m], rf, res.turnover[m])
        stats[mode] = s
        b = BOUNDS[mode]
        vals = (s["gross"], s["vol"], s["sharpe"], s["maxdd"], s["turnover"], s["net"])
        pairs = [
            (vals[0], b[0], b[1]),
            (vals[1], b[2], b[3]),
            (vals[2], b[4], b[5]),
            (vals[3], b[6], b[7]),
            (vals[4], b[8], b[9]),
            (vals[5], b[10], b[11]),
        ]
        for v, lo, hi in pairs:
            assert lo <= v <= hi, f"{mode}: stat {v:.4f} outside [{lo}, {hi}]"
        print(
            f"{mode}: gross={s['gross']:.2%} vol={s['vol']:.2%} "
            f"Sharpe={s['sharpe']:.2f} MaxDD={s['maxdd']:.2%} "
            f"to={s['turnover']:.1%}/mo net={s['net']:.2%}"
        )

    # 6. Lambda-insensitivity fingerprint (paper Table 1 feature):
    # near-identical, not bit-identical — measured on the full history
    # (2026-10-22): l05 max single-weight diff vs l1 is 1.1pp (3 of
    # 1,142 months; mean 0.014pp), l2 max 0.6pp; paper-window stats
    # agree to <=0.01pp (l05 gross prints 10.64% vs l1 10.63%).
    for other in ("qlambda_l05", "qlambda_l2"):
        assert abs(stats[other]["net"] - stats["qlambda_l1"]["net"]) < 0.003
        d = (results[other].B - results["qlambda_l1"].B).abs()
        assert float(d.max().max()) < 0.02, f"{other}: weights diverge from l1"
        assert float(d.mean().mean()) < 1e-3, f"{other}: mean weight drift"
    print("lambda-insensitivity: l05/l2 match l1 (paper fingerprint)")

    # 7. Control ordering: Max Sharpe draws down deeper than Q_lambda
    assert stats["qlambda_maxsharpe"]["maxdd"] < stats["qlambda_l1"]["maxdd"]
    assert float(results["qlambda_ew"].turnover.mean()) == 0.0

    # 8. Accounting identities + runner reproduction (headline mode)
    res = results["qlambda_l1"]
    pr = (res.B.shift(1) * (res.X - 1.0)).sum(axis=1)
    assert np.allclose(pr.iloc[1:], res.gross_ret.iloc[1:], atol=1e-12), (
        "runner (B.shift(1)*(X-1)) must reproduce gross_ret from month 2"
    )
    cost = 0.0025 * res.turnover.shift(1)
    assert np.allclose((res.gross_ret - cost).iloc[1:], res.net_ret.iloc[1:], atol=1e-12), (
        "net must equal gross - 25bp * lagged turnover"
    )
    assert np.allclose((1.0 + res.net_ret).cumprod(), res.equity, atol=1e-9)
    print("accounting: runner gross reproduction + net/cost identity OK")

    # 9. Determinism (SLSQP, seed-free)
    again = QLambda.from_registry("qlambda_l1").run()
    assert np.allclose(again.equity.values, res.equity.values)
    assert np.allclose(again.B.values, res.B.values)
    print("determinism: re-run identical")

    print("ALL QLAMBDA TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
