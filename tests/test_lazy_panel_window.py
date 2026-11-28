#!/usr/bin/env python3
"""Regression test for the lazy panel-window fix (headline-vs-curve mismatch).

The runner hands every lazy mode the module-wide union panel (all ~160
lazy tickers). Before the fix, both the runner's default prepare_panel
trim and LazyPortfolioAlgo's own strip scoped to that whole panel, so
every portfolio's track record started at the latest inception in the
union (RSSY, 2024-05-29) instead of the portfolio's own first all-valid
date: the 60/40 Classic (VTI/BND) headline CAGR was measured over
2024-05-29 -> end (11.78% on the Nov-13 vintage) while its own
full-history curve (from BND's 2007 inception) implies ~8%. The fix
subsets the panel to the portfolio's own holdings before any trim
(_own_panel, applied in prepare_panel and in run), so headline metrics
and the equity curve cover the same window — the portfolio's own.

Offline, synthetic panel, no network. Run: python3 tests/test_lazy_panel_window.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pandas as pd

from lp_algo import LazyPortfolioAlgo


def _synthetic_panel(n=600, seed=7):
    """VTI valid throughout, BND valid from row 100, LATE (an unrelated
    union ticker) valid only from row 400 — the RSSY role."""
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2000-01-03", periods=n)
    vti = 100 * np.exp(np.cumsum(rng.normal(0.0004, 0.01, n)))
    bnd = 100 * np.exp(np.cumsum(rng.normal(0.0002, 0.004, n)))
    late = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.01, n)))
    df = pd.DataFrame({"VTI": vti, "BND": bnd, "LATE": late}, index=idx)
    df.loc[idx[:100], "BND"] = np.nan
    df.loc[idx[:400], "LATE"] = np.nan
    return df


def main():
    failures = []
    panel = _synthetic_panel()
    own_start = panel.index[100]  # first date VTI and BND are both valid

    # --- 1. run(): window and columns scope to the portfolio's holdings ---
    algo = LazyPortfolioAlgo({"VTI": 0.6, "BND": 0.4}, 252)
    res = algo.run(panel.copy(), log_progress=False)
    B = res.B
    if list(B.columns) != ["VTI", "BND"]:
        failures.append(f"B columns {list(B.columns)} != ['VTI', 'BND'] (union ticker leaked in)")
    else:
        print("B columns: VTI, BND (own holdings only)")
    if len(B) == 0 or B.index[0] != own_start:
        got = B.index[0] if len(B) else None
        failures.append(f"B starts {got} != own first-valid {own_start} (union window leaked in)")
    else:
        print(f"B starts at own first-valid date {own_start.date()} ({len(B)} rows)")

    # --- 2. prepare_panel(): same scoping on the runner path ---
    prepared = algo.prepare_panel(panel.copy())
    if list(prepared.columns) != ["VTI", "BND"]:
        failures.append(f"prepare_panel columns {list(prepared.columns)} != ['VTI', 'BND']")
    if len(prepared) == 0 or prepared.index[0] != own_start:
        got = prepared.index[0] if len(prepared) else None
        failures.append(f"prepare_panel starts {got} != {own_start}")
    else:
        print(f"prepare_panel: own columns, starts {own_start.date()}")

    # --- 3. CASH-leg portfolio still gets its leg after subsetting (D15) ---
    lev = LazyPortfolioAlgo({"TLT": 0.4, "UPRO": 0.4, "CASH": 0.2}, 63)
    rng = np.random.default_rng(3)
    idx = pd.bdate_range("2000-01-03", periods=600)
    tlt = 100 * np.exp(np.cumsum(rng.normal(0.0002, 0.008, 600)))
    upro = 50 * np.exp(np.cumsum(rng.normal(0.0005, 0.02, 600)))
    late = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.01, 600)))
    wide = pd.DataFrame({"TLT": tlt, "UPRO": upro, "LATE": late}, index=idx)
    wide.loc[idx[:400], "LATE"] = np.nan
    res3 = lev.run(wide, log_progress=False)
    if list(res3.B.columns) != ["TLT", "UPRO", "CASH"]:
        failures.append(f"CASH-leg B columns {list(res3.B.columns)} != ['TLT', 'UPRO', 'CASH']")
    elif res3.B.index[0] != idx[0]:
        failures.append(f"CASH-leg B starts {res3.B.index[0]} != panel start {idx[0]}")
    else:
        print("CASH-leg portfolio: B = TLT/UPRO/CASH from the panel start (no union truncation)")

    if failures:
        print("FAILURES:")
        for f in failures:
            print(f"  - {f}")
        return 1
    print("ALL LAZY PANEL-WINDOW TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
