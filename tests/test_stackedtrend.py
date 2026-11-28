#!/usr/bin/env python3
"""CI test for strategy_stackedtrend.py (Stacked Trend Allocator —
r/LETFs Aug 2026 via BestFolio; LABELED RECONSTRUCTION, verdict
VALIDATED-STRUCTURAL).

Validates:
  - Both modes construct via from_registry(), with .copy() semantics
    (mutating an instance's config never leaks into the registry)
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use
    compliance); the panel resolves via ensure_cache
    (data/scoutd_oct2026_daily.parquet, builder
    data/pull_scoutd_oct2026.py)
  - Headline (live) mode runs end-to-end and reproduces the documented
    numbers (13.35% CAGR / 0.980 Sharpe / -28.60% MaxDD, 254 months,
    final 14.18x) within tolerance; composite mode 14.29% / 1.041 /
    -24.44% / 16.89x. Bounds are ±1pp (not exact: the cache is a dated
    Oct-2026 snapshot and a refresh moves the last month), per
    AGENT_PROCEDURES §4.2 step 3a.
  - Runner accounting: (B.shift(1) * (X - 1)) reproduces the legacy
    monthly engine's returns exactly (max diff < 1e-9) on both modes,
    and AlgoResult equity matches the standalone equity curve.
  - Weight invariants: every B row sums to 1.0, weights in [0, 1];
    B carries the tail signal row (254 rows for 253 holding months).

Run: python3 tests/test_stackedtrend.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import strategy_stackedtrend as st  # noqa: E402
from strategy_stackedtrend import StackedTrendAlgo  # noqa: E402

MODES = {"stackedtrend", "stackedtrend_live", "stackedtrend_ext_gcf", "stackedtrend_live_ext_gcf"}

# Documented standalone numbers (strategy docstring, 2026-10-27 build):
# mode -> (CAGR, Sharpe, MaxDD, final equity, worst-DD peak/trough).
EXPECTED = {
    "stackedtrend": (0.1429, 1.041, -0.2444, 16.89, "2021-12", "2023-02"),
    "stackedtrend_live": (0.1335, 0.980, -0.2860, 14.18, "2021-12", "2023-02"),
}


def _stats_monthly(r: pd.Series):
    """Same convention as the strategy's standalone _stats: CAGR from
    the raw cumprod over n/12 years, plain mean/std Sharpe (rf=0)."""
    r = pd.Series(r).dropna()
    eq = (1 + r).cumprod()
    yrs = len(r) / 12.0
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0) if yrs > 0 else 0.0
    vol = float(r.std(ddof=1) * np.sqrt(12))
    sharpe = float(r.mean() * 12 / vol) if vol > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return cagr, sharpe, maxdd, float(eq.iloc[-1])


def main():
    # 1. Registry + construction + copy semantics
    assert hasattr(st, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    assert set(st.MODE_REGISTRY.keys()) == MODES, f"unexpected modes: {sorted(st.MODE_REGISTRY.keys())}"
    for mode in sorted(MODES):
        algo = StackedTrendAlgo.from_registry(mode)
        assert algo.mode == mode
        assert algo.live is (mode == "stackedtrend_live"), f"{mode}: live flag wrong (got {algo.live})"
        assert algo.tickers == ["SPY", "GLD", "IEF", "GDE", "NTSX", "BIL"], f"{mode}: unexpected tickers {algo.tickers}"
        algo.config["tickers"].append("_probe")
        assert "_probe" not in st.MODE_REGISTRY[mode]["tickers"], f"{mode}: registry alias leak via from_registry"
        print(f"{mode}: constructed OK")

    # Unknown mode must fail loudly.
    try:
        StackedTrendAlgo.from_registry("nope")
        raise AssertionError("from_registry('nope') must raise ValueError")
    except ValueError:
        print("unknown mode raises ValueError OK")

    # 2. Declare-then-use compliance
    assert hasattr(st, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert "scoutd_oct2026_daily.parquet" in st.DATA_SOURCES["parquet"], f"unexpected DATA_SOURCES: {st.DATA_SOURCES}"
    assert getattr(StackedTrendAlgo, "SELF_LOADING", False) is True, (
        "SELF_LOADING must be True (self-loads its own parquet panel)"
    )
    print("declare-then-use OK")

    # 3. Both modes end-to-end; documented numbers within tolerance.
    for mode in sorted(MODES):
        port, months, state_frac = st._run_monthly(st.MODE_REGISTRY[mode]["live"])
        assert len(port) == 254, f"{mode}: expected 254 months, got {len(port)}"
        assert str(months.index[0].date()) == "2005-09-30", (
            f"{mode}: window must start 2005-09-30, got {months.index[0].date()}"
        )
        assert str(months.index[-1].date()) == "2026-10-31", (
            f"{mode}: window must end 2026-10-31, got {months.index[-1].date()}"
        )
        cagr, sharpe, maxdd, final = _stats_monthly(port)
        ec, es, em, ef, _, _ = EXPECTED[mode]
        assert abs(cagr - ec) < 0.01, f"{mode}: CAGR {cagr:.2%} vs documented {ec:.2%}"
        assert abs(sharpe - es) < 0.05, f"{mode}: Sharpe {sharpe:.3f} vs documented {es:.3f}"
        assert abs(maxdd - em) < 0.01, f"{mode}: MaxDD {maxdd:.2%} vs documented {em:.2%}"
        assert abs(final - ef) < 0.05, f"{mode}: final equity {final:.2f}x vs documented {ef:.2f}x"
        # Gate-state fractions (documented: 0 on 2.4%, 1 on 22.1%,
        # 2 on 36.0%, 3 on 39.5%).
        for j, want in ((0, 0.024), (1, 0.221), (2, 0.360), (3, 0.395)):
            assert abs(state_frac[j] - want) < 0.005, f"{mode}: {j}-on fraction {state_frac[j]:.3f} vs {want:.3f}"
        print(f"{mode} standalone OK: CAGR={cagr:.2%} Sharpe={sharpe:.3f} MaxDD={maxdd:.2%} final={final:.2f}x")

        # 4. Runner accounting: AlgoResult B/X reproduces the legacy
        # monthly returns exactly, and its equity matches.
        res = StackedTrendAlgo.from_registry(mode).run_daily_direct()
        acct = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        assert acct.index.equals(port.index), f"{mode}: runner-accounting index mismatch"
        maxdiff = float(np.abs(acct - port).max())
        assert maxdiff < 1e-9, f"{mode}: runner accounting diverges: {maxdiff:.3e}"
        eq_ref = (1 + port).cumprod()
        eqdiff = float(np.abs(res.equity - eq_ref).max())
        assert eqdiff < 1e-9, f"{mode}: runner equity diverges: {eqdiff:.3e}"
        print(f"{mode} runner accounting OK (max return diff {maxdiff:.2e}, max equity diff {eqdiff:.2e})")

        # 5. Weight invariants: 254 rows (253 holding months + tail
        # signal row), every row sums to 1.0, weights in [0, 1].
        B = res.B
        assert len(B) == 254, f"{mode}: B must carry 254 rows (253 + tail), got {len(B)}"
        rowsum = B.sum(axis=1)
        assert float((rowsum - 1.0).abs().max()) < 1e-9, (
            f"{mode}: rows do not sum to 1: max dev {float((rowsum - 1.0).abs().max())}"
        )
        assert float(B.min().min()) >= -1e-9 and float(B.max().max()) <= 1.0 + 1e-9, (
            f"{mode}: weights outside [0, 1]: min {float(B.min().min())} max {float(B.max().max())}"
        )
        print(f"{mode} weight invariants OK (254 rows, all sum to 1.0, weights in [0, 1])")

    print("ALL STACKEDTREND TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
