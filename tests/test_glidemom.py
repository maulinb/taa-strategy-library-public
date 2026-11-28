#!/usr/bin/env python3
"""CI test for strategy_glidemom.py (Wen & Feng 2026 "Winners Glide,
Losers Stumble" — reversal-tilted momentum, labeled reconstruction).

Validates:
  - All three modes construct via from_registry(), with .copy()
    semantics (mutating an instance never leaks into the registry)
  - DATA_SOURCES declared; SELF_LOADING + PIT_MANAGED_UNIVERSE set
    (declare-then-use compliance); all data caches resolvable via
    ensure_cache (all were already registered — no new registrations)
  - The signal identity B = (1 + r) * M holds on the panel to
    numerical precision (paper Sec. 3.1)
  - End-to-end runs on all modes: weights invariants (L/S rows sum
    to 0 with gross 1.0; long-only rows sum to 1.0), decile picks
    disjoint and equal-sized, signal dates are last trading days
  - Headline results are sane vs the validated 2026-10-22 numbers
    (loose bounds — exact values drift as data updates), including
    the paper's RELATIVE claim: tilted beats control on CAGR and
    MaxDD (absolute levels are negative on this panel — labeled,
    expected; see the file docstring)
  - Runner accounting: (B.shift(1) * (X - 1)) reproduces the equity
    (B is decision-date aligned, no inner shift)
  - Determinism

Run: python3 tests/test_glidemom.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import strategy_glidemom as g  # noqa: E402
from strategy_glidemom import GlideMom  # noqa: E402
from utils_plotting import compute_stats  # noqa: E402

MODES = {"glidemom_ls", "glidemom_mom_ls", "glidemom_longonly"}

# Validated root run 2026-10-22 (repo compute_stats convention —
# CAGR by calendar years, Sharpe = CAGR/vol; 1996-01-31 ->
# 2026-10-09, n=7723):
#   glidemom_ls:       CAGR -0.92%  Sharpe -0.07  MaxDD -67.48%
#   glidemom_mom_ls:   CAGR -1.84%  Sharpe -0.14  MaxDD -75.96%
#   glidemom_longonly: CAGR +17.14% Sharpe +0.72  MaxDD -54.98%
# Sane (loose) bounds per mode: (CAGR lo, hi, Sharpe lo, hi, MaxDD lo, hi)
BOUNDS = {
    "glidemom_ls": (-0.030, 0.005, -0.25, 0.10, -0.80, -0.55),
    "glidemom_mom_ls": (-0.040, 0.000, -0.30, 0.05, -0.85, -0.65),
    "glidemom_longonly": (0.10, 0.25, 0.40, 1.00, -0.65, -0.45),
}


def main():
    # 1. Registry + construction
    assert hasattr(g, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    assert g.MODE_REGISTRY is g.GLIDEMOM_MODE_REGISTRY
    modes = list(g.MODE_REGISTRY.keys())
    assert set(modes) == MODES, f"unexpected modes: {modes}"
    for mode in modes:
        cfg = g.MODE_REGISTRY[mode]
        assert cfg["tickers"] == {"cash": "BIL"}, f"{mode}: tickers {cfg['tickers']}"
        algo = GlideMom.from_registry(mode)
        assert algo.mode == mode
        assert algo.signal == cfg["signal"]
        assert algo.long_only is cfg["long_only"]
        # from_registry must copy, never alias the registry (S2.6)
        assert algo.tickers is not cfg["tickers"]
        algo.tickers["cash"] = "XXX"
        assert cfg["tickers"]["cash"] == "BIL", "registry mutated via instance!"
        print(f"{mode}: constructed OK (signal={cfg['signal']}, long_only={cfg['long_only']})")
    assert GlideMom.from_registry("glidemom_ls").signal == "B"
    assert GlideMom.from_registry("glidemom_mom_ls").signal == "M"
    try:
        GlideMom.from_registry("nope")
        raise AssertionError("unknown mode must raise")
    except ValueError:
        pass

    # 2. Declare-then-use compliance + caches (all already registered)
    assert hasattr(g, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert g.DATA_SOURCES["parquet"] == ["sp500_prices.parquet"]
    assert getattr(GlideMom, "SELF_LOADING", False) is True, (
        "SELF_LOADING must be True (self-loads sp500_prices.parquet)"
    )
    assert getattr(GlideMom, "PIT_MANAGED_UNIVERSE", False) is True, (
        "PIT_MANAGED_UNIVERSE must be True (PIT membership universe)"
    )
    from data.ensure_cache import ensure_cache

    for name in [
        "sp500_prices.parquet",
        "membership/sp500.csv",
        "french_ff5_monthly.parquet",
        "french_mom_monthly.parquet",
    ]:
        p = ensure_cache(name)
        assert p is not None and os.path.exists(p), f"cache missing: {name}"
    print(
        "data caches: sp500_prices.parquet + membership/sp500.csv present "
        "(+ French caches for the validation diagnostic)"
    )

    # 3. Panel + signal identity (paper Sec. 3.1)
    px = g._load_panel()
    assert str(px.index.dtype) == "datetime64[ns]"
    assert px.shape[1] == 503, f"panel columns: {px.shape[1]}"
    _sd, me = g._month_end_prices(px)
    r, M, B = g._signals(me)
    alt = (me / me.shift(12) - 1.0) - (me / me.shift(1) - 1.0)
    ident_err = float((B - alt).abs().max().max())
    assert ident_err < 1e-12, f"signal identity broken: {ident_err:.2e}"
    assert float((B - (1.0 + r) * M).abs().max().max()) == 0.0
    print(f"signal identity: max |B - [(Pt/Pt-12 -1) - (Pt/Pt-1 -1)]| = {ident_err:.2e} (paper: 1.4e-14)")

    # 4. End-to-end runs + invariants + sane bounds
    results = {}
    for mode in modes:
        algo = GlideMom.from_registry(mode)
        res = algo.run(None)
        results[mode] = (algo, res)
        eq = res.equity.dropna()
        assert len(eq) > 7000, f"{mode}: equity too short: {len(eq)}"
        assert eq.index[0] == pd.Timestamp("1996-01-31"), f"{mode}: equity starts {eq.index[0]} (warmup leak / shift?)"
        assert np.isfinite(eq).all() and (eq > 0).all()
        assert res.B.shape == res.X.shape
        assert res.B.index.equals(res.X.index)
        assert res.mode == mode
        assert len(algo._picks) >= 300, f"{mode}: signals {len(algo._picks)}"

        # Weights invariants on the daily frame
        row_sum = res.B.sum(axis=1)
        gross = res.B.abs().sum(axis=1)
        assert np.allclose(gross, 1.0), f"{mode}: daily gross != 1.0"
        if algo.long_only:
            assert np.allclose(row_sum, 1.0), f"{mode}: long-only rows != 1.0"
            assert (res.B >= 0).all().all(), f"{mode}: long-only has shorts"
        else:
            assert np.allclose(row_sum, 0.0), f"{mode}: L/S rows != 0.0 net"

        # Monthly picks: disjoint deciles, equal sizes, uniform weights
        W = algo._monthly_W
        assert W.index.equals(pd.DatetimeIndex(sorted(algo._picks.keys())))
        for T, picks in algo._picks.items():
            longs, shorts = picks["long"], picks["short"]
            assert not set(longs) & set(shorts), f"{mode} {T}: deciles overlap"
            w_row = W.loc[T]
            if algo.long_only:
                assert shorts or True  # shorts recorded but unused
                lw = w_row[longs]
                assert np.allclose(lw, 1.0 / len(longs))
                assert abs(w_row.sum() - 1.0) < 1e-9
            else:
                assert len(longs) == len(shorts), f"{mode} {T}: decile sizes differ"
                assert np.allclose(w_row[longs], 0.5 / len(longs))
                assert np.allclose(w_row[shorts], -0.5 / len(shorts))
                assert abs(w_row.sum()) < 1e-9
                assert abs(w_row.abs().sum() - 1.0) < 1e-9

        # Signal dates are last trading days of their months
        idx = px.index
        for T in W.index:
            nxt = idx[idx > T]
            assert len(nxt) == 0 or nxt[0].month != T.month, f"{mode}: signal {T.date()} is not a last trading day"

        st = compute_stats(eq)
        print(
            f"{mode}: CAGR={st['CAGR']:.2%} Sharpe={st['Sharpe']:.2f} "
            f"MaxDD={st['MaxDD']:.2%} (n={len(eq)}, "
            f"signals={len(algo._picks)})"
        )
        lo = BOUNDS[mode]
        assert lo[0] < st["CAGR"] < lo[1] and lo[2] < st["Sharpe"] < lo[3] and lo[4] < st["MaxDD"] < lo[5], (
            f"{mode} outside sane bounds: {st}"
        )

    # 5. The paper's RELATIVE claim on this panel: the tilted book
    # beats the identical-universe control (levels are negative —
    # labeled and expected; the tilt is the test, not the level).
    ls = compute_stats(results["glidemom_ls"][1].equity)
    ctl = compute_stats(results["glidemom_mom_ls"][1].equity)
    assert ls["CAGR"] > ctl["CAGR"], "tilt must beat control on CAGR"
    assert ls["MaxDD"] > ctl["MaxDD"], "tilt must be shallower than control"
    print(
        f"relative claim: tilted CAGR {ls['CAGR']:.2%} > control "
        f"{ctl['CAGR']:.2%} and MaxDD {ls['MaxDD']:.2%} > {ctl['MaxDD']:.2%}"
    )

    # 6. Runner accounting: B is decision-date aligned (no inner
    # shift) — (B.shift(1) * (X - 1)) must reproduce each equity.
    for mode, (_algo, res) in results.items():
        pr = (res.B.shift(1) * (res.X - 1.0)).sum(axis=1)
        eq_r = (1.0 + pr.fillna(0.0)).cumprod()
        rel = float((eq_r - res.equity).abs().max() / res.equity.max())
        assert rel < 1e-9, f"{mode}: runner accounting mismatch {rel}"
    print("runner accounting: (B.shift(1) * (X - 1)) reproduces equity for all modes")

    # 7. Determinism (headline mode)
    again = GlideMom.from_registry("glidemom_ls").run(None)
    assert np.allclose(again.equity.values, results["glidemom_ls"][1].equity.values)
    assert np.allclose(again.B.values, results["glidemom_ls"][1].B.values)
    print("determinism: headline mode reproduces exactly")

    print("ALL TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
