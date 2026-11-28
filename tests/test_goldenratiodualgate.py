#!/usr/bin/env python3
"""CI test for strategy_goldenratiodualgate.py (BestFolio Golden Ratio Dual Gate).

Validates:
  - Both modes construct via from_registry()
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use compliance)
  - Required caches are registered in the ensure_cache registry
  - The strategy runs end-to-end and the runner accounting
    (B.shift(1) * (X - 1)) reproduces the standalone equity
  - Headline results are sane and near the validated numbers
    (19.68% CAGR / 1.00 Sharpe / -37.01% MaxDD, measured 2026-10-21;
    bounds are loose so data-vintage drift does not flake the test)

Run: python3 tests/test_goldenratiodualgate.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np

import strategy_goldenratiodualgate as gr


def _stats(eq):
    eq = eq.dropna()
    n = len(eq)
    cagr = float(eq.iloc[-1] ** (252.0 / n) - 1.0)
    r = eq.pct_change().dropna()
    sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return cagr, sharpe, maxdd


def main():
    # 1. Registry + construction
    assert hasattr(gr, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    modes = list(gr.MODE_REGISTRY.keys())
    assert set(modes) == {"grdg_base", "grdg_noband"}, f"unexpected modes: {modes}"
    for mode in modes:
        algo = gr.GoldenRatioDualGate.from_registry(mode)
        print(f"{mode}: constructed OK")
        # Per-mode ticker roles must be declared (ticker-role convention)
        assert "tickers" in gr.MODE_REGISTRY[mode], f"{mode}: tickers missing"
        assert gr.MODE_REGISTRY[mode]["tickers"]["levered_equity"] == "UPRO"

    # 2. Declare-then-use compliance
    assert hasattr(gr, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert getattr(gr.GoldenRatioDualGate, "SELF_LOADING", False) is True, (
        "SELF_LOADING must be True (self-loads via ensure_cache)"
    )

    # 3. Cache registration (every regenerable cache must be in ensure_cache)
    from data.ensure_cache import ensure_cache

    for cache in ["taa_prices.csv", "grdg_cta_proxy.csv"]:
        p = ensure_cache(cache)
        assert os.path.exists(p), f"missing cache: {cache}"
    print("caches: taa_prices + grdg_cta_proxy present and registered")

    # 4. End-to-end run on the headline mode; runner accounting must
    #    reproduce the standalone equity (B/X are the runner's inputs).
    algo = gr.GoldenRatioDualGate.from_registry("grdg_base")
    res = algo.run()
    assert list(res.B.columns) == ["UPRO", "SPMO", "VBR", "DBMF", "GLD", "TLT"]
    rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
    eq_runner = (1 + rets).cumprod()
    eq_own = res.equity.loc[eq_runner.index]
    rel = abs(eq_runner.iloc[-1] / eq_own.iloc[-1] - 1.0)
    assert rel < 1e-6, f"runner accounting diverges from standalone: {rel:.2e}"
    cagr, sharpe, maxdd = _stats(res.equity)
    assert len(res.equity) > 4000, f"equity too short: {len(res.equity)}"
    assert 0.15 < cagr < 0.25, f"CAGR out of sane range: {cagr:.2%}"
    assert 0.7 < sharpe < 1.3, f"Sharpe out of sane range: {sharpe:.2f}"
    assert -0.45 < maxdd < -0.25, f"MaxDD out of sane range: {maxdd:.2%}"
    print(
        f"grdg_base run OK: CAGR={cagr:.2%} Sharpe={sharpe:.2f} "
        f"MaxDD={maxdd:.2%} ({res.equity.index[0].date()} -> "
        f"{res.equity.index[-1].date()})"
    )

    # 5. No-band sensitivity mode runs and flips more often than base
    algo_nb = gr.GoldenRatioDualGate.from_registry("grdg_noband")
    algo_nb.run()
    assert algo_nb._last_flips > algo._last_flips, "noband must flip more often than base"
    print(f"grdg_noband run OK: flips {algo_nb._last_flips} > base {algo._last_flips}")

    print("ALL GOLDENRATIODUALGATE TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
