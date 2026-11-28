#!/usr/bin/env python3
"""CI test for strategy_cashtrigger.py (Carter "Cash Trigger", BestFolio
"Seven Leveraged Tactical Strategies" sec. 7).

Validates:
  - Both modes construct via from_registry() (with copy semantics)
  - DATA_SOURCES declared (declare-then-use compliance); the strategy
    is panel-fed (not SELF_LOADING) with an untrimmed panel contract
  - Headline mode runs end-to-end; weights are single-name, rows sum
    to 1.0, signals land on last trading days, warmup is respected
  - Standalone results match the validated numbers within sane bounds
    (standard 12.10%/0.77/-23.76%, control 10.62%/0.78/-24.85%,
    2008-04-01 -> 2026-10-22) and are deterministic

Run: python3 tests/test_cashtrigger.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import strategy_cashtrigger as ct  # noqa: E402


def _stats(eq):
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0) if yrs > 0 else 0.0
    r = eq.pct_change().dropna()
    sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return cagr, sharpe, maxdd


def main():
    # 1. Registry + construction
    assert hasattr(ct, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    assert ct.MODE_REGISTRY is ct.CASHTRIGGER_MODE_REGISTRY
    modes = list(ct.MODE_REGISTRY.keys())
    assert set(modes) == {"cashtrigger_standard", "cashtrigger_shy_defense"}, f"unexpected modes: {modes}"
    for mode in modes:
        algo = ct.CashTrigger.from_registry(mode)
        print(f"{mode}: constructed OK")
        # per-mode ticker roles
        tk = algo.tickers
        assert tk == {"equity": "SPY", "bond_tlt": "TLT", "bond_jnk": "JNK", "bond_mub": "MUB", "bond_shy": "SHY"}, tk
        assert algo.required_tickers() == ["SPY", "TLT", "JNK", "MUB", "SHY"]
        # from_registry must copy, never alias the registry
        assert algo.config is not ct.MODE_REGISTRY[mode]
        assert algo.tickers is not ct.MODE_REGISTRY[mode]["tickers"]
    assert ct.CashTrigger.from_registry("cashtrigger_standard").defense == "rotate"
    assert ct.CashTrigger.from_registry("cashtrigger_shy_defense").defense == "shy"
    try:
        ct.CashTrigger.from_registry("nope")
        raise AssertionError("unknown mode must raise")
    except ValueError:
        pass

    # 2. Declare-then-use compliance + panel contract
    assert hasattr(ct, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert set(ct.DATA_SOURCES["yahoo"]) == {"SPY", "TLT", "JNK", "MUB", "SHY"}
    assert ct.DATA_SOURCES["csv"] == ["taa_prices.csv"]
    assert getattr(ct.CashTrigger, "SELF_LOADING", False) is not True, (
        "cashtrigger is panel-fed via the runner, not self-loading"
    )
    panel = pd.DataFrame({"SPY": [1.0, np.nan]}, index=pd.to_datetime(["2020-01-02", "2020-01-03"]))
    algo = ct.CashTrigger.from_registry("cashtrigger_standard")
    assert algo.prepare_panel(panel) is panel, "prepare_panel must return the panel untrimmed (compute-then-trim)"

    # 3. Data file present via ensure_cache (already registered)
    from data.ensure_cache import ensure_cache

    p = ensure_cache("taa_prices.csv")
    assert p is not None and os.path.exists(p), "taa_prices.csv cache missing"
    print("data files: taa_prices.csv present (ensure_cache)")

    # 4. End-to-end runs; rule invariants + validated numbers
    bounds = {
        # (CAGR lo, hi, Sharpe lo, hi, MaxDD lo, hi) — validated root
        # numbers: standard 12.10/0.77/-23.76, control 10.62/0.78/-24.85
        "cashtrigger_standard": (0.10, 0.14, 0.60, 0.90, -0.28, -0.20),
        "cashtrigger_shy_defense": (0.085, 0.125, 0.62, 0.92, -0.29, -0.21),
    }
    results = {}
    for mode in modes:
        algo = ct.CashTrigger.from_registry(mode)
        res = algo.run_daily_direct(None)
        results[mode] = (algo, res)
        # B/X alignment and warmup: start at the first signal date
        assert res.B.index.equals(res.X.index)
        assert list(res.B.columns) == ["SPY", "TLT", "JNK", "MUB", "SHY"]
        assert str(res.B.index.dtype) == "datetime64[ns]"
        assert res.B.index[0] == pd.Timestamp("2008-03-31"), res.B.index[0]
        # every daily row is a single-name book summing to exactly 1.0
        sums = res.B.sum(axis=1)
        assert np.allclose(sums, 1.0), "B rows must sum to 1.0"
        assert set(np.round(res.B.values, 10).ravel()) <= {0.0, 1.0}
        # monthly decisions: 224 signal months, each single-name,
        # each stamped on the last trading day of its month
        mb = algo._monthly_B
        assert len(mb) == 224, len(mb)
        assert np.allclose(mb.sum(axis=1), 1.0)
        px = ct._load_panel(algo.tickers)
        ltd = set(ct.last_trading_days(px.index))
        assert all(d in ltd for d in mb.index), "signal not on a last trading day"
        # standalone equity (sandbox slice) + sane validated bounds
        eq = ct._equity_from_result(res)
        assert eq.index[0] == pd.Timestamp("2008-04-01")
        assert len(eq) > 6000 and np.isfinite(eq).all() and (eq > 0).all()
        cagr, sharpe, maxdd = _stats(eq)
        lo = bounds[mode]
        assert lo[0] < cagr < lo[1], f"{mode} CAGR out of bounds: {cagr:.2%}"
        assert lo[2] < sharpe < lo[3], f"{mode} Sharpe out of bounds: {sharpe:.2f}"
        assert lo[4] < maxdd < lo[5], f"{mode} MaxDD out of bounds: {maxdd:.2%}"
        print(
            f"{mode} run OK: CAGR={cagr:.2%} Sharpe={sharpe:.2f} "
            f"MaxDD={maxdd:.2%} ({eq.index[0].date()} -> {eq.index[-1].date()})"
        )

    # 5. Headline-mode specifics: defensive frequency and picks
    algo, _ = results["cashtrigger_standard"]
    mb = algo._monthly_B
    defensive = mb[mb["SPY"] == 0]
    assert len(defensive) == 50, len(defensive)
    picks = defensive.sum().drop(labels=["SPY"]).astype(int).to_dict()
    assert picks == {"TLT": 24, "JNK": 5, "MUB": 5, "SHY": 16}, picks
    print(f"defensive picks OK: {picks}")
    # control mode: defense is always SHY, never a rotated bond
    _, res_shy = results["cashtrigger_shy_defense"]
    shy_algo = results["cashtrigger_shy_defense"][0]
    mb_shy = shy_algo._monthly_B
    assert (mb_shy.loc[mb_shy["SPY"] == 0, "SHY"] == 1.0).all()
    assert mb_shy[["TLT", "JNK", "MUB"]].sum().sum() == 0
    # the rotation beats the SHY-parking control on CAGR
    c_std = _stats(ct._equity_from_result(results["cashtrigger_standard"][1]))[0]
    c_ctl = _stats(ct._equity_from_result(res_shy))[0]
    assert c_std > c_ctl + 0.005, (c_std, c_ctl)

    # 6. Determinism
    again = ct.CashTrigger.from_registry("cashtrigger_standard").run_daily_direct(None)
    assert np.allclose(again.B.values, results["cashtrigger_standard"][1].B.values)
    assert np.allclose(again.X.values, results["cashtrigger_standard"][1].X.values)

    print("ALL TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
