#!/usr/bin/env python3
"""CI test for strategy_gayedvix2.py (Gayed 2026 VIX sector rotation).

Validates:
  - All four modes construct via from_registry()
  - DATA_SOURCES declared (declare-then-use compliance)
  - The headline mode (rolling72) runs end-to-end; results sane
  - The fixed-33/12 mode reproduces the paper-window validation numbers
    (near-exact: 12.72% / 0.64 / -54.22% vs paper 12.71% / 0.61 / -54.22%)

Run: python3 tests/test_gayedvix2.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import warnings

warnings.filterwarnings("ignore")

import pandas as pd

import strategy_gayedvix2 as gv

EXPECTED_MODES = {"gayedvix2_rolling72", "gayedvix2_rolling60", "gayedvix2_fixed3312", "gayedvix2_dollarneutral"}


def _paper_window_stats(mode):
    """CAGR/Sharpe/MaxDD of res.equity (net of 5bp fee) over the paper window."""
    algo = gv.GayedVix2.from_registry(mode)
    res = algo.run(None)
    assert res.fee is not None, "res.fee must be set (5bp cost convention)"
    eq = res.equity.dropna().loc["2005-01-04":"2026-08-31"]
    assert len(eq) > 5000, f"equity too short: {len(eq)}"
    rets = eq.pct_change().dropna()
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1)
    bil = (
        pd.read_csv(os.path.join(gv.DATA, "taa_prices.csv"), usecols=["Date", "BIL"], parse_dates=["Date"])
        .set_index("Date")
        .sort_index()["BIL"]
        .ffill()
    )
    cash = bil.pct_change().reindex(rets.index).fillna(0.0)
    er = rets - cash
    sharpe = float(er.mean() / er.std() * (252**0.5))
    maxdd = float((eq / eq.cummax() - 1).min())
    return cagr, sharpe, maxdd


def main():
    # 1. Registry + construction
    assert hasattr(gv, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    modes = set(gv.MODE_REGISTRY.keys())
    assert modes == EXPECTED_MODES, f"unexpected modes: {modes}"
    for mode in sorted(modes):
        gv.GayedVix2.from_registry(mode)
        print(f"{mode}: constructed OK")

    # 2. Declare-then-use compliance
    assert hasattr(gv, "DATA_SOURCES"), "DATA_SOURCES missing"
    yahoo = set(gv.DATA_SOURCES.get("yahoo", []))
    for t in ["XLB", "XLE", "XLF", "XLI", "XLK", "XLY", "XLU", "XLP", "XLV", "^VIX", "BIL"]:
        assert t in yahoo, f"{t} missing from DATA_SOURCES['yahoo']"
    print("DATA_SOURCES: all 11 tickers declared")

    # 3. Headline mode end-to-end; sanity bounds
    cagr, sharpe, maxdd = _paper_window_stats("gayedvix2_rolling72")
    assert 0.05 < cagr < 0.25, f"rolling72 CAGR out of sane range: {cagr:.2%}"
    assert 0.2 < sharpe < 2.0, f"rolling72 Sharpe out of sane range: {sharpe:.2f}"
    assert -0.75 < maxdd < -0.20, f"rolling72 MaxDD out of sane range: {maxdd:.2%}"
    print(f"gayedvix2_rolling72 run OK: CAGR={cagr:.2%} Sharpe={sharpe:.2f} MaxDD={maxdd:.2%}")

    # 4. Fixed 33/12 reproduces the paper-window validation (near-exact).
    cagr, sharpe, maxdd = _paper_window_stats("gayedvix2_fixed3312")
    assert abs(cagr - 0.1272) < 0.010, f"fixed3312 CAGR drifted: {cagr:.2%}"
    assert abs(sharpe - 0.64) < 0.10, f"fixed3312 Sharpe drifted: {sharpe:.2f}"
    assert abs(maxdd + 0.5422) < 0.050, f"fixed3312 MaxDD drifted: {maxdd:.2%}"
    print(
        f"gayedvix2_fixed3312 run OK: "
        f"CAGR={cagr:.2%} Sharpe={sharpe:.2f} MaxDD={maxdd:.2%} "
        f"(target 12.72%/0.64/-54.22%)"
    )

    print("ALL GAYEDVIX2 TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
