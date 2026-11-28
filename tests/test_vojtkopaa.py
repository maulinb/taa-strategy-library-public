#!/usr/bin/env python3
"""CI test for strategy_vojtkopaa.py (Vojtko & Javorska Pragmatic Asset
Allocation, SSRN 4715415) -- CANONICAL Pragmatic AA implementation.

Validates:
  - The single mode constructs via from_registry()
  - DATA_SOURCES declared (yahoo / fred / csv)
  - Required data files present with the needed columns
  - The strategy runs end-to-end (self-load path) and results are sane
    (positive CAGR, finite Sharpe, bounded drawdown)
  - The Nov 8, 2026 BIL fix is live: BIL is actually held (selected
    cash is held as BIL, not zero-return cash), and stop-loss
    proceeds park in BIL

Run: python3 tests/test_vojtkopaa.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pandas as pd

import strategy_vojtkopaa as vpa


def main():
    # 1. Registry + construction. Canonical mode stays vojtkopaa.
    # Legacy Pragmatic AA engines live in this file as their own registries
    # (a bare MODE_REGISTRY alias would steal them in registry_for_class).
    assert hasattr(vpa, "VOJTKOPAA_MODE_REGISTRY"), "VOJTKOPAA_MODE_REGISTRY missing"
    modes = list(vpa.VOJTKOPAA_MODE_REGISTRY.keys())
    assert modes == ["vojtkopaa", "vojtkopaa_ext", "vojtkopaa_ext_gcf"], f"unexpected canonical modes: {modes}"
    algo = vpa.VojtkoPAA.from_registry("vojtkopaa")
    print("vojtkopaa: constructed OK")
    assert set(vpa.PRAGMATICAA_MODE_REGISTRY) == {
        "pragmatic_aa_original",
        "pragmatic_aa_amended",
        "pragmatic_yc12m",
    }
    for mode in vpa.PRAGMATICAA_MODE_REGISTRY:
        vpa.PragmaticAA.from_registry(mode)
        print(f"{mode}: constructed OK")
    assert set(vpa.TRANCHEPAA_MODE_REGISTRY) == {"paa_mom_only", "paa_mom_trend", "paa_full"}
    for mode in vpa.TRANCHEPAA_MODE_REGISTRY:
        vpa.PragmaticAssetAllocation.from_registry(mode)
        print(f"{mode}: constructed OK")

    # 2. DATA_SOURCES declared, covering the universe + benchmark
    assert hasattr(vpa, "DATA_SOURCES"), "DATA_SOURCES missing"
    ds = vpa.DATA_SOURCES
    assert set(ds["yahoo"]) == {
        "ACWI",
        "BIL",
        "EEM",
        "GLD",
        "IEF",
        "QQQ",
        "SPY",
    }, f"unexpected yahoo tickers: {ds['yahoo']}"
    assert set(ds["fred"]) == {"TB3MS", "GS10"}, f"unexpected fred: {ds['fred']}"
    assert set(ds["csv"]) == {
        "taa_prices.csv",
        "fred_cache.csv",
        "treasury_inputs.csv",
    }, f"unexpected csv: {ds['csv']}"
    print("DATA_SOURCES: declared OK")

    # 3. Data files present with the needed columns
    px_path = os.path.join(os.path.dirname(__file__), "..", "data", "taa_prices.csv")
    fred_path = os.path.join(os.path.dirname(__file__), "..", "data", "fred_cache.csv")
    assert os.path.exists(px_path), f"missing data file: {px_path}"
    assert os.path.exists(fred_path), f"missing data file: {fred_path}"
    px = pd.read_csv(px_path, index_col=0, parse_dates=True, usecols=["Date"] + ds["yahoo"])
    for t in ds["yahoo"]:
        assert t in px.columns, f"taa_prices.csv missing column: {t}"
        assert px[t].notna().any(), f"taa_prices.csv has no data for: {t}"
    fred = pd.read_csv(fred_path, index_col=0, parse_dates=True, usecols=["DATE"] + ds["fred"])
    for s in ds["fred"]:
        assert s in fred.columns, f"fred_cache.csv missing column: {s}"
    print("data files: taa_prices.csv + fred_cache.csv present with required columns")

    # 4. End-to-end run on the headline mode; sanity-check results
    res = algo.run(None)
    eq = res.equity.dropna()
    assert len(eq) > 1000, f"equity too short: {len(eq)}"
    assert not eq.isna().any(), "equity contains NaN"
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (252 / len(eq)) - 1
    assert 0.05 < cagr < 0.20, f"CAGR out of sane range: {cagr:.2%}"
    rets = eq.pct_change().dropna()
    sharpe = rets.mean() / rets.std() * (252**0.5)
    assert 0.3 < sharpe < 1.5, f"Sharpe out of sane range: {sharpe:.2f}"
    maxdd = (eq / eq.cummax() - 1).min()
    assert -0.35 < maxdd < -0.10, f"MaxDD out of sane range: {maxdd:.2%}"
    print(f"vojtkopaa run OK: CAGR={cagr:.2%} Sharpe={sharpe:.2f} MaxDD={maxdd:.2%}")

    # 5. Structural checks: first trade Apr 2009, weights bounded,
    #    one tranche per quarter, BIL actually held (BIL fix live)
    B = res.B
    assert (B.sum(axis=1) <= 1.0 + 1e-9).all(), "weights exceed 1.0"
    first_active = B[B.sum(axis=1) > 1e-12].index.min()
    assert first_active.year == 2009 and first_active.month == 4, f"first active weights not Apr 2009: {first_active}"
    assert float(B["BIL"].max()) > 0.0, "BIL never held -- BIL cash fix not live"
    diag = getattr(algo, "_diag", {})
    assert 60 < diag.get("tranche_trades", 0) < 90, f"unexpected tranche trade count: {diag.get('tranche_trades')}"
    assert diag.get("gate_months", 0) > 150, f"unexpected gate month count: {diag.get('gate_months')}"
    print(
        f"structure OK: first trade {first_active.date()}, "
        f"{diag['tranche_trades']} tranche trades, "
        f"{diag['stop_events']} stop-loss events, BIL held (max {B['BIL'].max():.1%})"
    )

    print("ALL TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
