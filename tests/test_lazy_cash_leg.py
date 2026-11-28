#!/usr/bin/env python3
"""Regression test for the D15 CASH-leg fix (Stocks/Bonds 40/60 Leveraged).

The 20% CASH leg is a zero-yield pseudo-asset, not a price ticker, so the
runner's price panel never contains it. Before the fix, LazyPortfolioAlgo
dropped CASH in init_weights() and renormalized the rest to 50/50 TLT/UPRO
— the backtest never ran the documented 40/40/20 allocation. The fix
synthesizes CASH as a constant-1.0 price series in LazyPortfolioAlgo.run()
before weights are initialized.

Offline, synthetic panel, no network. Run: python3 tests/test_lazy_cash_leg.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pandas as pd

from lp_algo import LazyPortfolioAlgo


def _synthetic_panel(n=300, seed=42):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2020-01-02", periods=n)
    # Random-walk prices; CASH is deliberately NOT in the panel (as in the runner).
    tlt = 100 * np.exp(np.cumsum(rng.normal(0.0002, 0.008, n)))
    upro = 50 * np.exp(np.cumsum(rng.normal(0.0005, 0.02, n)))
    return pd.DataFrame({"TLT": tlt, "UPRO": upro}, index=idx)


def main():
    failures = []

    # --- 1. CASH leg is backtested at its documented weight ---
    panel = _synthetic_panel()
    algo = LazyPortfolioAlgo({"TLT": 0.4, "UPRO": 0.4, "CASH": 0.2}, 63)
    res = algo.run(panel, log_progress=False)
    B = res.B
    if list(B.columns) != ["TLT", "UPRO", "CASH"]:
        failures.append(f"B columns {list(B.columns)} != ['TLT', 'UPRO', 'CASH']")
    else:
        print("B columns: TLT, UPRO, CASH")
    first = B.iloc[0]
    for t, w in (("TLT", 0.4), ("UPRO", 0.4), ("CASH", 0.2)):
        if abs(float(first[t]) - w) > 1e-9:
            failures.append(f"first-row {t} weight {float(first[t]):.6f} != {w}")
    print(
        f"first-row weights: TLT={float(first['TLT']):.2f} UPRO={float(first['UPRO']):.2f} CASH={float(first['CASH']):.2f}"
    )
    # CASH earns zero: its price relatives are exactly 1.0 throughout.
    if "CASH" in res.X.columns:
        if not bool((res.X["CASH"] == 1.0).all()):
            failures.append("res.X CASH relatives are not all 1.0 (cash must earn zero)")
        else:
            print("res.X CASH relatives: all 1.0 (zero yield)")
    else:
        failures.append("res.X has no CASH column")
    eq = pd.Series(res.equity).dropna()
    if len(eq) != len(panel) or not np.isfinite(eq).all():
        failures.append(f"equity malformed: len={len(eq)} vs panel {len(panel)}")
    else:
        print(f"equity: {len(eq)} rows, finite")

    # --- 2. Portfolios without CASH are unaffected ---
    algo2 = LazyPortfolioAlgo({"TLT": 0.6, "UPRO": 0.4}, 63)
    res2 = algo2.run(panel, log_progress=False)
    if list(res2.B.columns) != ["TLT", "UPRO"]:
        failures.append(f"no-CASH portfolio B columns {list(res2.B.columns)} != ['TLT', 'UPRO']")
    else:
        print("no-CASH portfolio: B columns unchanged (TLT, UPRO)")

    # --- 3. A pre-existing CASH column is left untouched ---
    panel3 = panel.copy()
    panel3["CASH"] = 2.0
    algo3 = LazyPortfolioAlgo({"TLT": 0.4, "UPRO": 0.4, "CASH": 0.2}, 63)
    res3 = algo3.run(panel3, log_progress=False)
    if list(res3.B.columns) != ["TLT", "UPRO", "CASH"]:
        failures.append(f"pre-existing CASH: B columns {list(res3.B.columns)}")
    elif not bool((res3.X["CASH"] == 1.0).all()):
        failures.append("pre-existing constant CASH column did not yield 1.0 relatives")
    else:
        print("pre-existing CASH column: left untouched, relatives 1.0")

    if failures:
        print("FAILURES:")
        for f in failures:
            print(f"  - {f}")
        return 1
    print("ALL LAZY CASH-LEG TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
