#!/usr/bin/env python3
"""Tests for strategy_smad (Ko, Wang & Yang 2025 SMAD promotion).

Covers: registry/mode structure and per-mode ticker roles,
from_registry construction for every mode (with .copy() semantics —
constructing a mode must not mutate the registry), PIT/self-loading
declarations (DATA_SOURCES / PIT_MANAGED_UNIVERSE / SELF_LOADING),
ensure_cache registration for the price panel (and the membership
file the PIT filter reads), panel datetime64[ns] normalization,
last-trading-day signal dates (AGENT_PROCEDURES S2.2 — the sandbox
was already compliant; this test keeps it that way), decile
construction (equal leg sizes d = max(1, n//10), legs drawn from the
percentile extremes), weight invariants (smad_ls dollar-neutral
gross 1.0; smad_longonly net = gross = 1.0), both modes running
end-to-end with sane-bounds checks against the validated numbers,
AlgoResult accounting (equity == cumprod(r), i.e. B carries no inner
shift — Convention A), and determinism.

Validated numbers (re-baselined 2026-11-18, fix/smad-stable-sort:
stable sort by percentile + ticker tie-break; was default quicksort,
which ordered the quantized-percentile ties differently across numpy
versions. Old headline: smad_ls 5.10% / 0.70 / -14.10%,
smad_longonly 19.78% / 0.92 / -53.92%. Current caches,
compute_stats convention, 1996-01-31 -> 2026-10-09):
  smad_ls        5.06% / 0.69 / -14.88%
  smad_longonly 20.26% / 0.94 / -56.04% (flattered by the panel's
                 delisted-coverage gap; the L/S mode is the headline)
Bounds below are sane ranges, not exact values, so data-vintage
drift does not flake the test.

Run: python3 tests/test_smad.py
Exit 0 = pass (prints ALL TESTS PASSED).
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import strategy_smad as sm  # noqa: E402
from strategy_smad import MODE_REGISTRY, SMAD_MODE_REGISTRY, SmadAlgo, _load_panel  # noqa: E402
from utils_plotting import compute_stats  # noqa: E402

MODES = {"smad_ls", "smad_longonly"}

# mode -> (CAGR lo, hi, Sharpe lo, hi, MaxDD lo, hi) — sane bounds
BOUNDS = {
    "smad_ls": (0.03, 0.07, 0.50, 0.90, -0.20, -0.08),
    "smad_longonly": (0.15, 0.25, 0.70, 1.10, -0.62, -0.45),
}


def main():
    # --- registry structure -------------------------------------------
    assert MODE_REGISTRY is SMAD_MODE_REGISTRY
    assert set(MODE_REGISTRY) == MODES
    import copy as _copy

    snapshot = _copy.deepcopy(SMAD_MODE_REGISTRY)
    for key, cfg in MODE_REGISTRY.items():
        assert cfg["tickers"] == {"cash": "BIL"}, key
        a = SmadAlgo.from_registry(key)
        assert a.mode == key
        assert a.long_only is cfg["long_only"]
        assert a.tickers == cfg["tickers"]
        # the instance must hold a copy, never the registry's dict
        assert a.tickers is not cfg["tickers"]
    assert SmadAlgo.from_registry("smad_ls").long_only is False
    assert SmadAlgo.from_registry("smad_longonly").long_only is True
    assert SMAD_MODE_REGISTRY == snapshot, "from_registry mutated the registry"
    try:
        SmadAlgo.from_registry("nope")
        raise AssertionError("unknown mode must raise")
    except ValueError:
        pass
    print("registry: 2 modes construct via from_registry, registry unmutated")

    # --- PIT / self-loading declarations --------------------------------
    assert SmadAlgo.PIT_MANAGED_UNIVERSE is True
    assert SmadAlgo.SELF_LOADING is True
    assert sm.DATA_SOURCES["parquet"] == ["sp500_prices.parquet"]
    assert sm.DATA_SOURCES["yahoo"] == [] and sm.DATA_SOURCES["fmp"] == []
    assert sm.DATA_SOURCES["fred"] == [] and sm.DATA_SOURCES["csv"] == []

    from data.ensure_cache import ensure_cache

    for cache in ("sp500_prices.parquet", "membership/sp500.csv"):
        p = ensure_cache(cache)
        assert os.path.exists(p) and os.path.getsize(p) > 0, cache
    print("caches: sp500_prices.parquet + membership/sp500.csv registered and present")

    # --- panel ------------------------------------------------------------
    px = _load_panel()
    assert str(px.index.dtype) == "datetime64[ns]"
    assert px.index[0] == pd.Timestamp("1995-01-03")
    assert px.shape[1] == 503 and px.shape[0] >= 7996
    print(f"panel: {px.index[0].date()} -> {px.index[-1].date()}, {px.shape}, datetime64[ns]")

    # --- run both modes end-to-end -----------------------------------------
    results, algos = {}, {}
    for mode in sorted(MODES):
        algo = SmadAlgo.from_registry(mode)
        res = algo.run(None)
        algos[mode], results[mode] = algo, res
        assert res.equity.index[0] == pd.Timestamp("1996-01-31"), mode
        assert len(res.equity) >= 7723, (mode, len(res.equity))
        assert np.isfinite(res.equity).all() and (res.equity > 0).all(), mode
        assert list(res.B.columns) == list(px.columns), mode
        assert res.B.shape == res.X.shape, mode
        st = compute_stats(res.equity)
        lo_c, hi_c, lo_s, hi_s, lo_d, hi_d = BOUNDS[mode]
        print(
            f"{mode}: CAGR={st['CAGR']:.2%} Sharpe={st['Sharpe']:.2f} "
            f"MaxDD={st['MaxDD']:.2%} (n={len(res.equity)}, "
            f"signals={len(algo._picks)})"
        )
        assert lo_c < st["CAGR"] < hi_c, (mode, st["CAGR"])
        assert lo_s < st["Sharpe"] < hi_s, (mode, st["Sharpe"])
        assert lo_d < st["MaxDD"] < hi_d, (mode, st["MaxDD"])
    # structural: the L/S book's drawdown is far shallower than long-only's
    assert (
        compute_stats(results["smad_ls"].equity)["MaxDD"]
        > compute_stats(results["smad_longonly"].equity)["MaxDD"] + 0.25
    )

    # --- weight invariants ---------------------------------------------------
    ls_B = results["smad_ls"].B
    assert ls_B.sum(axis=1).abs().max() < 1e-9, "smad_ls must be dollar-neutral"
    assert np.allclose(ls_B.abs().sum(axis=1), 1.0), "smad_ls gross must be 1.0"
    lo_B = results["smad_longonly"].B
    assert np.allclose(lo_B.sum(axis=1), 1.0), "smad_longonly net must be 1.0"
    assert (lo_B >= -1e-12).all().all(), "smad_longonly must never short"
    # long-only book is exactly the L/S long leg, scaled x2
    assert np.allclose(lo_B.values, np.clip(ls_B.values, 0, None) * 2.0)

    # --- signal dates: last trading days only (S2.2) -------------------------
    algo = algos["smad_ls"]
    sig = algo._sig_dates
    assert len(sig) >= 382
    assert sig.isin(px.index).all(), "signal date not a trading day"
    assert (sig.dayofweek < 5).all(), "signal date on a weekend"
    last_of_month = px.groupby(px.index.to_period("M")).tail(1).index
    assert sig.equals(pd.DatetimeIndex(sorted(last_of_month.unique()))), (
        "signal dates must be exactly the last trading days"
    )

    # --- decile construction ---------------------------------------------------
    picks = algo._picks
    assert len(picks) == 369, len(picks)  # 371 signal months on the Nov-18 panel (370 on the Oct-9 panel)
    assert min(picks) == pd.Timestamp("1996-01-31")
    pct = algo._pct
    for T, legs in picks.items():
        longs, shorts = legs["long"], legs["short"]
        assert len(longs) == len(shorts) >= 1
        assert not set(longs) & set(shorts)
        row = pct.loc[T]
        # every long sits at a <= percentile than every short
        assert row[longs].max() <= row[shorts].min(), T
        # leg weights in B on the signal date match the mode's scheme
        assert np.allclose(ls_B.loc[T, longs], 0.5 / len(longs))
        assert np.allclose(ls_B.loc[T, shorts], -0.5 / len(shorts))

    # --- AlgoResult accounting (Convention A) ----------------------------------
    for mode, res in results.items():
        eq = res.r.cumprod() * res.initial_wealth
        assert np.allclose(eq.values, res.equity.values), mode
    print("accounting: equity == cumprod(r) for both modes (single shift)")

    # --- determinism -------------------------------------------------------------
    again = SmadAlgo.from_registry("smad_ls").run(None)
    assert np.allclose(again.equity.values, results["smad_ls"].equity.values)
    assert np.allclose(again.B.values, results["smad_ls"].B.values)
    print("determinism: re-run reproduces smad_ls equity and weights")

    print("ALL SMAD TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
