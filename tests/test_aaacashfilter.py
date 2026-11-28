#!/usr/bin/env python3
"""CI test for strategy_aaacashfilter.py (PortfoliosLab "Adaptive Asset
Allocation with Cash Filter", labeled reconstruction).

Validates:
  - Both modes construct via from_registry()
  - DATA_SOURCES declared (runner-panel strategy; NOT self-loading)
  - The strategy runs end-to-end on the repo's daily price panel
  - Headline results are sane (positive CAGR, finite Sharpe, bounded
    drawdown) — bounds only, never exact values, which drift with data

Panel hygiene note: data/taa_prices.csv is a union panel that carries
all-NaN weekend rows. The strategy's signals assume a trading-day
panel (126/63-trading-day windows counted in rows), so the test drops
all-NaN rows first — the same cleaning the runner's panel preparation
applies. Running on the raw union panel understates CAGR through
window miscounting and is not a valid test input.

Run: python3 tests/test_aaacashfilter.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pandas as pd

import strategy_aaacashfilter as acf


def _run_stats(algo, prices):
    res = algo.run(prices)
    rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
    eq = (1 + rets).cumprod()
    n = len(eq)
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (252 / n) - 1
    r = eq.pct_change().dropna()
    sharpe = r.mean() / r.std() * np.sqrt(252)
    maxdd = (eq / eq.cummax() - 1).min()
    return eq, cagr, sharpe, maxdd


def main():
    # 1. Registry + construction
    assert hasattr(acf, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    modes = list(acf.MODE_REGISTRY.keys())
    assert set(modes) == {"aaacashfilter", "aaacashfilter_survivors", "aaacashfilter_ext", "aaacashfilter_survivors_ext"}, f"unexpected modes: {modes}"
    for mode in modes:
        algo = acf.AAACashFilter.from_registry(mode)
        print(f"{mode}: constructed OK")

    # 2. Declare-then-use compliance: DATA_SOURCES declared; this is a
    # runner-panel strategy, so SELF_LOADING must NOT be set.
    assert hasattr(acf, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert set(acf.DATA_SOURCES["yahoo"]) == set(acf.FUNDS) | {acf.CASH_TICKER}, (
        f"DATA_SOURCES yahoo mismatch: {acf.DATA_SOURCES['yahoo']}"
    )
    assert getattr(acf.AAACashFilter, "SELF_LOADING", False) is False, (
        "SELF_LOADING must be False (consumes the runner panel)"
    )
    print("DATA_SOURCES: all 10 Yahoo tickers declared; not self-loading")

    # 3. Panel present and cleaned to trading days
    panel_path = os.path.join(os.path.dirname(__file__), "..", "data", "taa_prices.csv")
    assert os.path.exists(panel_path), f"missing panel: {panel_path}"
    tickers = sorted(set(acf.FUNDS) | {acf.CASH_TICKER})
    prices = (
        pd.read_csv(panel_path, usecols=["Date"] + tickers, parse_dates=["Date"])
        .set_index("Date")
        .sort_index()
        .dropna(how="all")
    )
    assert len(prices) > 1000, f"panel too short: {len(prices)}"
    print(f"panel: {len(prices)} trading-day rows, {prices.index[0].date()} -> {prices.index[-1].date()}")

    # 4. End-to-end run on the headline mode; sanity-check results only
    algo = acf.AAACashFilter.from_registry("aaacashfilter")
    eq, cagr, sharpe, maxdd = _run_stats(algo, prices)
    assert len(eq) > 1000, f"equity too short: {len(eq)}"
    assert 0.02 < cagr < 0.30, f"CAGR out of sane range: {cagr:.2%}"
    assert 0.2 < sharpe < 2.5, f"Sharpe out of sane range: {sharpe:.2f}"
    assert -0.6 < maxdd < 0, f"MaxDD out of sane range: {maxdd:.2%}"
    assert len(algo.cash_months) > 0, "cash filter never fired"
    assert not algo.fallback_months, f"unexpected optimizer fallbacks: {len(algo.fallback_months)}"
    print(
        f"aaacashfilter run OK: CAGR={cagr:.2%} Sharpe={sharpe:.2f} MaxDD={maxdd:.2%} "
        f"cash_months={len(algo.cash_months)}"
    )

    # 5. Sensitivity mode runs end-to-end with sane (loose) bounds
    algo_s = acf.AAACashFilter.from_registry("aaacashfilter_survivors")
    _, cagr_s, sharpe_s, maxdd_s = _run_stats(algo_s, prices)
    assert np.isfinite(cagr_s) and np.isfinite(sharpe_s) and -0.6 < maxdd_s < 0, (
        f"survivors mode out of sane range: {cagr_s:.2%} / {sharpe_s:.2f} / {maxdd_s:.2%}"
    )
    print(f"aaacashfilter_survivors run OK: CAGR={cagr_s:.2%} Sharpe={sharpe_s:.2f} MaxDD={maxdd_s:.2%}")

    print("ALL TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
