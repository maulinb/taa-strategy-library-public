#!/usr/bin/env python3
"""CI test for strategy_trendvoltarget.py (Wang "trend_vol_target",
financial-agent / fa-quant 1.3.0).

Validates:
  - The single mode constructs via from_registry()
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use compliance)
  - The strategy runs end-to-end on data/taa_prices.csv
  - Headline results are sane (positive CAGR, finite Sharpe, bounded drawdown)

Run: python3 tests/test_trendvoltarget.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import strategy_trendvoltarget as tvt


def main():
    # 1. Registry + construction
    assert hasattr(tvt, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    modes = list(tvt.MODE_REGISTRY.keys())
    assert set(modes) == {"trendvoltarget"}, f"unexpected modes: {modes}"
    for mode in modes:
        algo = tvt.TrendVolTarget.from_registry(mode)
        print(f"{mode}: constructed OK")

    # 2. Declare-then-use compliance
    assert hasattr(tvt, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert set(tvt.DATA_SOURCES["csv"]) == {"taa_prices.csv"}, f"unexpected csv sources: {tvt.DATA_SOURCES['csv']}"
    assert set(tvt.DATA_SOURCES["yahoo"]) == {
        "DBC",
        "EEM",
        "EFA",
        "GLD",
        "IEF",
        "IWM",
        "LQD",
        "QQQ",
        "SPY",
        "TLT",
        "VNQ",
    }, f"unexpected yahoo tickers: {tvt.DATA_SOURCES['yahoo']}"
    assert getattr(tvt.TrendVolTarget, "SELF_LOADING", False) is True, (
        "SELF_LOADING must be True (self-loads data/taa_prices.csv)"
    )

    # 3. Data file present and carrying the universe
    path = os.path.join(tvt.DATA, "taa_prices.csv")
    assert os.path.exists(path) and os.path.getsize(path) > 0, f"missing or empty data file: {path}"
    print("data file: taa_prices.csv present")

    # 4. End-to-end run on the headline mode; sanity-check results.
    # Use the strategy's own port_rets_ (includes the 5bp one-way cost
    # model); res.equity recomputes from B/X without that cost deduction
    # and would test a different (cost-free) series.
    algo = tvt.TrendVolTarget.from_registry("trendvoltarget")
    res = algo.run(None)
    port = res.port_rets_.dropna()
    eq = (1.0 + port).cumprod()
    assert len(eq) > 1000, f"equity too short: {len(eq)}"
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (252 / len(eq)) - 1
    assert 0.02 < cagr < 0.20, f"CAGR out of sane range: {cagr:.2%}"
    rets = eq.pct_change().dropna()
    sharpe = rets.mean() / rets.std() * (252**0.5)
    assert 0.3 < sharpe < 2.0, f"Sharpe out of sane range: {sharpe:.2f}"
    maxdd = (eq / eq.cummax() - 1).min()
    assert -0.4 < maxdd < 0, f"MaxDD out of sane range: {maxdd:.2%}"
    print(f"trendvoltarget run OK: CAGR={cagr:.2%} Sharpe={sharpe:.2f} MaxDD={maxdd:.2%} ({len(eq)} days)")

    print("ALL TRENDVOLTARGET TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
