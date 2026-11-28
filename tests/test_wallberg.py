#!/usr/bin/env python3
"""CI test for strategy_wallberg.py (Wallberg & Karolin, arXiv:2610.36491).

Validates:
  - All four modes construct via from_registry()
  - DATA_SOURCES and MODES declared (declare-then-use compliance)
  - PANEL_UNIVERSE set per mode (BTC-USD must not truncate eq/spyvol)
  - Paper-window validation reproduces the Table-25 figures in the
    docstring (total CAGR, excess Sharpe, MaxDD, turnover) within
    tolerance for every mode
  - D10: the only NaN-weight months in the paper window are Jan-Apr
    2015 (BTC covariance not yet estimable -> 100% cash)
  - Runner path (run_daily_direct) returns a valid AlgoResult for the
    headline eq mode and the max-div mode: B/X share an index, weights
    sum to 1, no NaN, rebuilt equity is finite

Run: python3 tests/test_wallberg.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np

import strategy_wallberg as m

# Paper Table 25 window figures (paper-validation path, 2005-01-03 ->
# 2024-12-31): total CAGR, excess Sharpe, MaxDD, one-way turnover.
# Paper Table 25: eq 0.08/0.09/0.24/0.68/0.17; maxdiv 0.10/0.09/0.28/
# 0.90/0.42; spyvol 0.06/0.09/0.20/0.53/0.29. See the docstring KNOWN
# DISCREPANCIES K1-K4 for the residual gaps (maxdiv Sharpe +0.16,
# TO +0.09, MaxDD 5.9pp shallower) — the assertions below pin OUR
# figures, not the paper's.
EXPECTED = {
    "wallberg_eq": {"cagr": 0.0796, "sharpe": 0.67, "maxdd": -0.2379, "to": 0.18},
    "wallberg_maxdiv": {"cagr": 0.1017, "sharpe": 1.06, "maxdd": -0.2215, "to": 0.51},
    "wallberg_maxdiv_novol": {"cagr": 0.1149, "sharpe": 1.04, "maxdd": -0.2884, "to": 0.45},
    "wallberg_spyvol": {"cagr": 0.0595, "sharpe": 0.49, "maxdd": -0.2104, "to": 0.30},
}
TOL = {"cagr": 0.0015, "sharpe": 0.03, "maxdd": 0.005, "to": 0.03}


def _stats(res):
    eq = res.equity / res.equity.iloc[0]
    ex = res.equity_excess / res.equity_excess.iloc[0]
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
    r = eq.pct_change().dropna()
    sigma = float(r.std() * np.sqrt(252.0))
    sharpe = float((ex.iloc[-1] ** (1.0 / yrs) - 1.0) / sigma)
    maxdd = float((eq / eq.cummax() - 1.0).min())
    to = float(res.turnover_annual.mean())
    return cagr, sharpe, maxdd, to


def main():
    # 1. Registry + construction
    assert hasattr(m, "WALLBERG_MODE_REGISTRY"), "WALLBERG_MODE_REGISTRY missing"
    modes = list(m.WALLBERG_MODE_REGISTRY.keys())
    assert set(modes) == set(EXPECTED), f"unexpected modes: {modes}"
    algos = {}
    for mode in modes:
        algos[mode] = m.Wallberg.from_registry(mode)
        print(f"{mode}: constructed OK")
    # from_registry must not mutate the shared registry (#193/#194)
    assert m.WALLBERG_MODE_REGISTRY["wallberg_eq"]["kind"] == "eq"

    # 2. Declare-then-use compliance
    assert hasattr(m, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert set(m.DATA_SOURCES["yahoo"]) == {"SPY", "AGG", "GLD", "TLT", "BTC-USD", "BIL"}, (
        f"DATA_SOURCES yahoo wrong: {m.DATA_SOURCES['yahoo']}"
    )
    assert m.MODES == {"Wallberg": sorted(EXPECTED)}, f"MODES wrong: {m.MODES}"
    for mode, algo in algos.items():
        assert getattr(algo, "PANEL_UNIVERSE", None), f"{mode}: PANEL_UNIVERSE missing"
    assert algos["wallberg_eq"].PANEL_UNIVERSE == {"SPY", "AGG", "GLD", "BIL"}
    assert algos["wallberg_spyvol"].PANEL_UNIVERSE == {"SPY", "BIL"}
    assert "BTC-USD" in algos["wallberg_maxdiv"].PANEL_UNIVERSE
    print("declarations OK")

    # 3. Paper-window validation reproduces the docstring figures
    panel = m._load_panel()
    for mode in modes:
        res = algos[mode].run_paper_validation(panel)
        cagr, sharpe, maxdd, to = _stats(res)
        exp = EXPECTED[mode]
        assert abs(cagr - exp["cagr"]) <= TOL["cagr"], f"{mode}: CAGR {cagr:.4f} != {exp['cagr']}"
        assert abs(sharpe - exp["sharpe"]) <= TOL["sharpe"], f"{mode}: SR {sharpe:.2f} != {exp['sharpe']}"
        assert abs(maxdd - exp["maxdd"]) <= TOL["maxdd"], f"{mode}: MaxDD {maxdd:.4f} != {exp['maxdd']}"
        assert abs(to - exp["to"]) <= TOL["to"], f"{mode}: TO {to:.2f} != {exp['to']}"
        assert res.neg_clip_months == 0, f"{mode}: neg-clip months {res.neg_clip_months} != 0"
        print(f"{mode}: paper-window CAGR={cagr:.2%} SR={sharpe:.2f} MaxDD={maxdd:.2%} TO={to:.2f} OK")

    # 4. D10: only Jan-Apr 2015 are NaN-weight months (max-div modes)
    for mode in ("wallberg_maxdiv", "wallberg_maxdiv_novol"):
        B_dec, _, _ = algos[mode]._monthly_decisions(panel)
        nan_months = B_dec.loc["2005-01-01":"2025-01-01"].isna().any(axis=1)
        got = [str(d.date())[:7] for d in B_dec.loc["2005-01-01":"2025-01-01"].index[nan_months]]
        assert got == ["2015-01", "2015-02", "2015-03", "2015-04"], f"{mode}: NaN months {got}"
    print("D10 NaN-covariance interval OK (Jan-Apr 2015 only)")

    # 5. Runner path: AlgoResult contract for eq + maxdiv
    for mode in ("wallberg_eq", "wallberg_maxdiv"):
        res = algos[mode].run_daily_direct(panel)
        B, X = res.B, res.X
        assert B.index.equals(X.index), f"{mode}: B/X index mismatch"
        assert not B.isna().any().any(), f"{mode}: NaN in B"
        assert not X.isna().any().any(), f"{mode}: NaN in X"
        dev = float((B.sum(axis=1) - 1.0).abs().max())
        assert dev < 1e-8, f"{mode}: weights don't sum to 1 (max dev {dev})"
        rets = (B.shift(1) * (X - 1)).sum(axis=1).dropna()
        eq = (1 + rets).cumprod()
        assert np.isfinite(eq.iloc[-1]) and eq.iloc[-1] > 0, f"{mode}: bad rebuilt equity"
        assert len(eq) > 5000, f"{mode}: equity too short: {len(eq)}"
        print(f"{mode}: runner path OK (B {B.shape}, equity {eq.iloc[-1]:.2f}x)")

    print("ALL WALLBERG TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
