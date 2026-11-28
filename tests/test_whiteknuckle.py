#!/usr/bin/env python3
"""CI test for strategy_whiteknuckle.py (Carter "White Knuckle", via BestFolio).

Validates:
  - Both modes construct via from_registry() (with copy semantics)
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use compliance)
  - ensure_cache("taa_prices.csv") resolves (already registered)
  - The strategy runs end-to-end (repo panel + live Yahoo legs)
  - Rule invariants: 87 signal months, validated rotation picks,
    monthly/daily weight rows sum to 1.0, identical picks across modes
  - Runner accounting: (B.shift(1) * (X - 1)).sum(axis=1) reproduces
    the standalone equity returns (from the second sliced day on)
  - Headline results match the promotion-vintage validation
    (standard 13.59%/0.52/-46.94%, vol12m 13.43%/0.51/-46.41%)
    within loose bounds (the five Yahoo legs are live pulls, so the
    CAGR tail can drift slightly with data vintage)

Run: python3 tests/test_whiteknuckle.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import strategy_whiteknuckle as wk  # noqa: E402

MODES = {"whiteknuckle_standard", "whiteknuckle_vol12m"}
TICKERS = {"SPXL", "TQQQ", "TMF", "EUO", "IVOL", "UUP", "USDU", "YCS"}

# Promotion-vintage validation 2026-10-22 (sandbox re-run x2 stable;
# root logic is the sandbox logic verbatim):
# standard 13.59%/0.52/-46.94%, vol12m 13.43%/0.51/-46.41%,
# window 2019-09-02 -> 2026-10-22, 87 signal months.
# (Oct-22 sweep vintage: standard 13.65%/0.52/-46.94% — the -0.06pp
# CAGR delta is accepted live-Yahoo data-vintage drift; picks,
# weights, window, MaxDD and Sharpe identical.)
# Sane (loose) bounds per mode: (CAGR lo, hi, Sharpe lo, hi, MaxDD lo, hi)
BOUNDS = {
    "whiteknuckle_standard": (0.128, 0.144, 0.46, 0.58, -0.50, -0.44),
    "whiteknuckle_vol12m": (0.126, 0.142, 0.45, 0.57, -0.495, -0.435),
}
PICKS = {"TQQQ": 36, "YCS": 16, "SPXL": 13, "TMF": 12, "EUO": 6, "IVOL": 3, "UUP": 1, "USDU": 0}


def main():
    # 1. Registry + construction
    assert hasattr(wk, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    assert wk.MODE_REGISTRY is wk.WK_MODE_REGISTRY
    modes = list(wk.MODE_REGISTRY.keys())
    assert set(modes) == MODES, f"unexpected modes: {modes}"
    for mode in modes:
        algo = wk.WhiteKnuckle.from_registry(mode)
        assert algo.mode == mode
        assert algo.vol_days == wk.MODE_REGISTRY[mode]["vol_days"]
        assert set(algo.tickers.values()) == TICKERS
        # from_registry / __init__ must copy, never alias the registry
        assert algo.config is not wk.MODE_REGISTRY[mode]
        assert algo.tickers is not wk.MODE_REGISTRY[mode]["tickers"]
        print(f"{mode}: constructed OK (vol_days={algo.vol_days})")
    assert wk.WhiteKnuckle.from_registry("whiteknuckle_standard").vol_days == 60
    assert wk.WhiteKnuckle.from_registry("whiteknuckle_vol12m").vol_days == 252
    try:
        wk.WhiteKnuckle.from_registry("nope")
        raise AssertionError("unknown mode must raise")
    except ValueError:
        pass

    # 2. Declare-then-use compliance
    assert hasattr(wk, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert getattr(wk.WhiteKnuckle, "SELF_LOADING", False) is True, (
        "SELF_LOADING must be True (self-loads panel + Yahoo legs)"
    )
    assert wk.DATA_SOURCES["csv"] == ["taa_prices.csv"]
    assert set(wk.DATA_SOURCES["yahoo"]) == {"SPXL", "EUO", "IVOL", "USDU", "YCS"}

    # 3. Cache registration present (taa_prices.csv already registered)
    from data.ensure_cache import ensure_cache

    p = ensure_cache("taa_prices.csv")
    assert p is not None and os.path.exists(p), "taa_prices.csv cache missing"
    print("ensure_cache: taa_prices.csv OK (registered)")

    # 4. End-to-end runs; rule invariants + validated numbers
    results = {}
    for mode in modes:
        res = wk.WhiteKnuckle.from_registry(mode).run()
        results[mode] = res
        eq = res.equity.dropna()
        assert len(eq) > 1500, f"equity too short: {len(eq)}"
        assert eq.index[0] == pd.Timestamp("2019-09-02"), eq.index[0]
        assert eq.index[-1] == pd.Timestamp("2026-10-22"), eq.index[-1]
        assert np.isfinite(eq).all() and (eq > 0).all()
        assert res.B.shape == res.X.shape
        assert res.B.index.equals(eq.index)
        assert set(res.B.columns) == TICKERS
        # 87 signal months; monthly and daily weight rows sum to 1.0
        assert len(res.picks) == 87, f"picks: {len(res.picks)}"
        assert len(res.monthly_B) == 87
        assert np.allclose(res.monthly_B.sum(axis=1), 1.0)
        assert np.allclose(res.B.sum(axis=1), 1.0)
        counts = res.picks.value_counts().to_dict()
        for t, n in PICKS.items():
            assert counts.get(t, 0) == n, f"{mode} picks {t}: {counts.get(t, 0)} != {n}"
        # runner accounting reproduces the standalone equity returns
        pr = (res.B.shift(1) * (res.X - 1.0)).sum(axis=1)
        assert np.allclose(pr.iloc[1:], eq.pct_change().iloc[1:], atol=1e-12), f"{mode}: runner accounting mismatch"
        s = wk._stats(eq)
        print(f"{mode}: CAGR={s['cagr']:.2%} Sharpe={s['sharpe']:.2f} MaxDD={s['maxdd']:.2%} (n={len(eq)}, picks=87)")
        lo = BOUNDS[mode]
        assert lo[0] < s["cagr"] < lo[1], f"{mode} CAGR out of bounds: {s['cagr']:.2%}"
        assert lo[2] < s["sharpe"] < lo[3], f"{mode} Sharpe out of bounds: {s['sharpe']:.2f}"
        assert lo[4] < s["maxdd"] < lo[5], f"{mode} MaxDD out of bounds: {s['maxdd']:.2%}"

    # A1 ablation: identical rotation picks in all 87 months
    std, abl = results["whiteknuckle_standard"], results["whiteknuckle_vol12m"]
    assert std.picks.equals(abl.picks), "vol12m picks differ from standard"
    # ...but the core weights do differ (the lookback is really wired in)
    assert not np.allclose(std.monthly_B.values, abl.monthly_B.values)

    print("ALL WHITEKNUCKLE TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
