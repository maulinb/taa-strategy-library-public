#!/usr/bin/env python3
"""CI test for strategy_vxtlt_overlay.py (QuantSeeker / Kodithyala &
Rebonato delta-VXTLT bond-volatility overlay on a 60/40).

Validates:
  - All 7 modes construct via from_registry()
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use
    compliance; the strategy self-loads its daily cache CSV)
  - The headline mode runs end-to-end and its claim-window results
    are sane (beats the control; bounded CAGR/Sharpe/MaxDD -- not
    exact values, which drift as data updates)
  - The runner encoding (B/X) reproduces the standalone equity
    exactly, including the 2.5bp toggle cost

Run: python3 tests/test_vxtlt_overlay.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import strategy_vxtlt_overlay as vx


def _stats(eq):
    """Calendar CAGR / total-return Sharpe / MaxDD on an equity slice
    that starts at 1.0."""
    import numpy as np

    r = eq.pct_change().dropna()
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
    sharpe = float(r.mean() / r.std() * np.sqrt(252)) if r.std() > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1).min())
    return cagr, sharpe, maxdd


def main():
    import numpy as np
    import pandas as pd

    # 1. Registry + construction
    assert hasattr(vx, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    modes = list(vx.MODE_REGISTRY.keys())
    assert set(modes) == {"vx6040_control", "vxtlt_c1", "vxtlt_c15", "vxtlt_c2", "move_c1", "move_c15", "move_c2"}, (
        f"unexpected modes: {modes}"
    )
    for mode in modes:
        algo = vx.VxtltOverlay.from_registry(mode)
        assert algo.tickers["equity"] == "SPY", mode
        assert algo.tickers["bond"] == "TLT", mode
        assert algo.tickers["cash"] == "DTB3", mode
        print(f"{mode}: constructed OK")

    # Registry must not be mutated by construction (.copy() contract)
    assert vx.VXTLT_MODE_REGISTRY["vxtlt_c1"]["threshold"] == 1.0
    assert vx.VXTLT_MODE_REGISTRY["vx6040_control"]["threshold"] is None
    # MOVE modes stay LABELED deviations (D7)
    for mode in ("move_c1", "move_c15", "move_c2"):
        assert "LABELED DEVIATION" in vx.VXTLT_MODE_REGISTRY[mode]["label"], mode
        assert vx.VXTLT_MODE_REGISTRY[mode]["vol_index"] == "^MOVE", mode

    # 2. Declare-then-use compliance
    assert hasattr(vx, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert vx.DATA_SOURCES["csv"] == ["vxtlt_overlay_cache.csv"], f"unexpected DATA_SOURCES: {vx.DATA_SOURCES}"
    assert getattr(vx.VxtltOverlay, "SELF_LOADING", False) is True, (
        "SELF_LOADING must be True (self-loads the daily cache CSV)"
    )

    # 3. Cache file present (registered in data/ensure_cache.py)
    p = os.path.join(vx.DATA_DIR, "vxtlt_overlay_cache.csv")
    assert os.path.exists(p) and os.path.getsize(p) > 0, f"missing/empty cache file: {p}"
    print("cache file: vxtlt_overlay_cache.csv present")

    # 4. End-to-end runs; runner B/X encoding reproduces engine equity
    results = {}
    for mode in modes:
        res = vx.VxtltOverlay.from_registry(mode).run(None)
        results[mode] = res
        eq = res.equity.dropna()
        assert len(eq) > 1000, f"{mode}: equity too short: {len(eq)}"
        assert res.B is not None and res.X is not None, f"{mode}: no B/X"
        assert list(res.B.columns) == ["SPY", "TLT", "DTB3"], mode
        assert np.allclose(res.B.sum(axis=1), 1.0), f"{mode}: B rows must sum to 1"
        rets_runner = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
        eq_runner = (1 + rets_runner.iloc[1:]).cumprod()
        eq_engine = res.equity.iloc[1:] / res.equity.iloc[0]
        diff = float((eq_runner - eq_engine).abs().max())
        assert diff < 1e-9, f"{mode}: B/X equity mismatch {diff:.2e}"
        print(f"{mode}: run OK, B/X reproduces equity (max diff {diff:.1e})")

    # 5. Headline sanity on the claim window (eval start -> 2026-09-30)
    def claim_stats(mode):
        eq = results[mode].equity
        eq = eq.loc[eq.index <= pd.Timestamp(vx.CLAIM_END)]
        return _stats(eq / eq.iloc[0])

    c_cagr, c_sharpe, c_maxdd = claim_stats("vx6040_control")
    h_cagr, h_sharpe, h_maxdd = claim_stats("vxtlt_c1")
    assert 0.05 < c_cagr < 0.12, f"control CAGR out of sane range: {c_cagr:.2%}"
    assert 0.07 < h_cagr < 0.14, f"headline CAGR out of sane range: {h_cagr:.2%}"
    assert 0.4 < h_sharpe < 1.2, f"headline Sharpe out of sane range: {h_sharpe:.2f}"
    assert -0.35 < h_maxdd < -0.15, f"headline MaxDD out of sane range: {h_maxdd:.2%}"
    # The validated claim: the overlay beats its control on all three
    assert h_cagr > c_cagr, "headline must beat control on CAGR"
    assert h_sharpe > c_sharpe, "headline must beat control on Sharpe"
    assert h_maxdd > c_maxdd, "headline must beat control on MaxDD"
    assert results["vxtlt_c1"].n_switches > 100, "headline should toggle"
    assert float(results["vx6040_control"].in_cash.mean()) == 0.0, "control must never sit in cash"
    print(
        f"claim window OK: control {c_cagr:.2%}/{c_sharpe:.2f}/{c_maxdd:.2%} "
        f"-> vxtlt_c1 {h_cagr:.2%}/{h_sharpe:.2f}/{h_maxdd:.2%}"
    )

    print("ALL TESTS PASSED (vxtlt_overlay)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
