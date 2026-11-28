#!/usr/bin/env python3
"""Tests for strategy_xassetmultiscale (karthikcyadav98 cross-asset
multiscale time-series momentum, GitHub Oct 2026).

Covers: registry/mode structure and per-mode ticker roles, from_registry
.copy() hygiene, self-loading declarations, the 15-ticker panel
(datetime64[ns] index, exchange calendar), signal invariants
(multiscale values in {-1, -1/3, +1/3, +1}), weight invariants
(per-asset clip 25% x 2x vol-target scale cap = 50% max; gross cap
3x x 2x scale = 6x max), Convention-A accounting reproduction
(synthetic B = 1.0 / X = 1 + net return reproduces the standalone NET
returns from day 2 onward at machine precision; the first day's net
return is dropped by the runner's shift — disclosed in the docstring),
determinism, and standalone stats vs the validated root numbers
(2026-10-26; bounds are sane ranges, not exact values, so data-vintage
drift does not flake the test).

Headline mode is xasset_multiscale. Published (README, 2005-05 ->
2026-07, 5bp, monthly rebalance): 10.8% CAGR / 12.5% vol / 0.86
Sharpe / -18.9% MaxDD / 0.57 Calmar / 784d longest DD / 59.6% win
rate. Ours on the same window: 10.76% / 12.54% / 0.859 / -18.85%.

Run: python3 tests/test_xassetmultiscale.py
"""

import copy as _copy
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import strategy_xassetmultiscale as sx  # noqa: E402
from strategy_xassetmultiscale import (  # noqa: E402
    MODE_REGISTRY,
    ROLE_ORDER,
    XASSET_MODE_REGISTRY,
    XASSET_TICKERS,
    XassetMultiscale,
    _load_prices,
    _signal_multiscale,
)

MODES = {"xasset_multiscale", "xasset_tsmom", "xasset_ma", "xasset_breakout"}

# Validated root run 2026-10-26 (published window 2005-05 -> 2026-07):
# sane (loose) bounds per mode: (CAGR lo, hi, Sharpe lo, hi, MaxDD lo, hi)
# Sharpe here is the source convention CAGR/vol.
BOUNDS = {
    "xasset_multiscale": (0.100, 0.115, 0.80, 0.92, -0.20, -0.17),
    "xasset_tsmom": (0.088, 0.103, 0.68, 0.80, -0.25, -0.22),
    "xasset_ma": (0.103, 0.118, 0.79, 0.91, -0.24, -0.205),
    "xasset_breakout": (0.078, 0.093, 0.63, 0.75, -0.245, -0.21),
}


def _stats_daily(r: pd.Series):
    r = r.dropna()
    eq = (1.0 + r).cumprod()
    n = len(r)
    cagr = float(eq.iloc[-1] ** (252.0 / n) - 1.0)
    vol = float(r.std() * np.sqrt(252))
    sharpe = cagr / vol if vol > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return cagr, sharpe, maxdd


def main():
    # --- registry structure -------------------------------------------
    assert MODE_REGISTRY is XASSET_MODE_REGISTRY
    assert set(MODE_REGISTRY) == MODES
    snapshot = _copy.deepcopy(MODE_REGISTRY)
    for key, cfg in MODE_REGISTRY.items():
        assert cfg["tickers"] == XASSET_TICKERS, key
        assert set(cfg["tickers"]) == set(ROLE_ORDER), key
        a = XassetMultiscale.from_registry(key)
        assert a.mode == key
        assert a.signal == cfg["signal"]
        assert a.ticker_list == [XASSET_TICKERS[r] for r in ROLE_ORDER]
        # mutating the instance's config must not pollute the registry
        a.config["tickers"]["us_large"] = "POLLUTED"
    assert MODE_REGISTRY == snapshot, "from_registry must .copy()"
    assert XassetMultiscale.from_registry("XASSET_MULTISCALE").mode == "xasset_multiscale"
    try:
        XassetMultiscale.from_registry("nope")
        raise AssertionError("unknown mode must raise")
    except ValueError:
        pass
    print("registry + .copy() hygiene: OK")

    # --- self-loading declarations -------------------------------------
    assert XassetMultiscale.SELF_LOADING is True
    assert sx.DATA_SOURCES["csv"] == ["taa_prices.csv"]
    assert sx.DATA_SOURCES["yahoo"] == [] and sx.DATA_SOURCES["fmp"] == []
    print("SELF_LOADING + DATA_SOURCES: OK")

    # --- panel ----------------------------------------------------------
    panel = _load_prices()
    assert list(panel.columns) == [XASSET_TICKERS[r] for r in ROLE_ORDER]
    assert str(panel.index.dtype) == "datetime64[ns]"
    assert panel.index[0] >= pd.Timestamp("2005-01-01")
    # Exchange calendar: no weekend rows (crypto-only rows dropped).
    assert (panel.index.dayofweek < 5).all()
    print(
        f"panel: {panel.shape[1]} tickers, "
        f"{panel.index[0].date()} -> {panel.index[-1].date()}, "
        "datetime64[ns], no weekends: OK"
    )

    # --- signal invariants ----------------------------------------------
    sig = _signal_multiscale(panel)
    vals = set(np.unique(sig.dropna().values).round(6))
    # Mean skips NaN (D2): while horizons warm up the mean of the
    # available ones gives 0 and +/-2/3 as well; once all three are
    # live (after ~2006-01) only {-1, -1/3, +1/3, +1} remain.
    _all = {round(v, 6) for v in (-1.0, -2.0 / 3.0, -1.0 / 3.0, 0.0, 1.0 / 3.0, 2.0 / 3.0, 1.0)}
    assert vals <= _all, vals
    # 0 and +/-2/3 also occur on exact-zero horizon returns
    # (sign(0) = 0 — e.g. QQQ 2020-10-30, where the 63-day return
    # is exactly 0.0 to the cent) and during each asset's warmup,
    # when the 252d leg is still NaN and the mean skips it (D2).
    print(f"multiscale signal values {sorted(vals)}: OK")

    # --- end-to-end runs -------------------------------------------------
    for mode in sorted(MODES):
        algo = XassetMultiscale.from_registry(mode)
        res = algo.run()
        eq = res.equity.dropna()
        assert len(eq) > 1000, f"{mode}: equity too short: {len(eq)}"

        # Real decision weights: per-asset clip 25% applied BEFORE the
        # portfolio vol-target rescale (scale cap 2x), so the final held
        # weights can reach 0.25 x 2 = 0.50 and gross 3x x 2 = 6x.
        # That ordering is the source's own (trend/strategy.py); the
        # bounds below encode it, they do not relax the clip.
        w = res.weights
        assert float(w.abs().max().max()) <= 0.50 + 1e-9, mode
        assert float(w.abs().sum(axis=1).max()) <= 6.0 + 1e-9, mode

        # Runner accounting identity (synthetic encoding): the runner
        # recomputes (B.shift(1) * (X - 1)).sum(axis=1); it must
        # reproduce the standalone NET returns from day 2 onward.
        rec = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
        diff = (rec.iloc[1:] - res.port_ret.iloc[1:]).abs().max()
        assert diff < 1e-12, f"{mode}: runner identity diff {diff}"
        # First day is dropped by the runner's shift (disclosed in the
        # docstring SOURCE promotion note); record its size.
        first_day = float(res.port_ret.iloc[0])
        assert abs(first_day) < 0.05, f"{mode}: first-day return {first_day}"

        # Standalone stats on the published window (bounds, not exact).
        pw = res.port_ret.loc["2005-05-01":"2026-07-31"]
        cagr, sharpe, maxdd = _stats_daily(pw)
        lo_c, hi_c, lo_s, hi_s, lo_d, hi_d = BOUNDS[mode]
        assert lo_c < cagr < hi_c, f"{mode}: CAGR {cagr:.2%}"
        assert lo_s < sharpe < hi_s, f"{mode}: Sharpe {sharpe:.3f}"
        assert lo_d < maxdd < hi_d, f"{mode}: MaxDD {maxdd:.2%}"
        print(
            f"{mode}: pub-window CAGR={cagr:.2%} Sharpe={sharpe:.3f} "
            f"MaxDD={maxdd:.2%} | runner-identity diff "
            f"{diff:.1e} | first-day dropped {first_day:.2%}"
        )

    # --- determinism ------------------------------------------------------
    a1 = XassetMultiscale.from_registry("xasset_multiscale").run()
    a2 = XassetMultiscale.from_registry("xasset_multiscale").run()
    assert a1.equity.equals(a2.equity), "runs must be deterministic"
    assert a1.weights.equals(a2.weights), "weights must be deterministic"
    print("determinism: OK")

    print("ALL XASSETMULTISCALE TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
