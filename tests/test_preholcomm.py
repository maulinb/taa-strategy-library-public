#!/usr/bin/env python3
"""CI test for strategy_preholcomm.py (Dujava / Quantpedia, Oct 2024 —
Pre-Holiday Effect in Commodities; LABELED RECONSTRUCTION, published
numbers image-only so no numeric validation is possible).

Validates:
  - Both modes construct via from_registry(), with .copy() semantics
    (mutating an instance's config never leaks into the registry)
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use
    compliance); the two CSVs resolve via ensure_cache
    (data/taa_prices.csv, data/nyse_scheduled_holidays.csv)
  - Headline modes run end-to-end and reproduce this build's own
    ARTICLE-window numbers (frozen window, so bounds are tight):
    USO 3.58% CAGR / 0.443 Sharpe / -20.23% MaxDD,
    UGA 7.83% / 0.909 / -13.11% (2006-04-10 / 2008-02-26 ->
    2024-08-30); full-window stats checked only for sane bounds
    (they drift as new closes arrive)
  - Runner accounting: (B.shift(1) * (X - 1)) reproduces the
    standalone daily-return series exactly (Convention A: B is
    decision-date aligned, 1.0 on D-5..D-2, effective D-4..D-1)
  - Weight invariants: single ETF column, weights in {0, 1}

Run: python3 tests/test_preholcomm.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import strategy_preholcomm as prehol  # noqa: E402
from strategy_preholcomm import PreholcommAlgo  # noqa: E402

MODES = {"prehol_uso", "prehol_uga"}
ARTICLE_END = "2024-08-30"
# This build's own article-window numbers (frozen window; see the
# strategy docstring SOURCE section). No published numeric anchor
# exists (article tables are images), so these are reproduction
# bounds for the build itself, not a paper validation.
ARTICLE = {
    "prehol_uso": {"cagr": 0.0358, "sharpe": 0.443, "maxdd": -0.2023, "n_events": 147},
    "prehol_uga": {"cagr": 0.0783, "sharpe": 0.909, "maxdd": -0.1311, "n_events": 131},
}


def _stats(rets):
    """Standalone stats convention (len/252 annualisation)."""
    r = pd.Series(rets).dropna()
    eq = (1 + r).cumprod()
    yrs = len(r) / 252
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
    ann_mean = float(r.mean() * 252)
    vol = float(r.std(ddof=1) * np.sqrt(252))
    sharpe = ann_mean / vol if vol > 0 else float("nan")
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return cagr, sharpe, maxdd


def main():
    # 1. Registry + construction + copy semantics
    assert hasattr(prehol, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    assert set(prehol.MODE_REGISTRY.keys()) == MODES, f"unexpected modes: {sorted(prehol.MODE_REGISTRY.keys())}"
    for mode in sorted(MODES):
        algo = PreholcommAlgo.from_registry(mode)
        assert algo.mode == mode
        assert algo.etf == prehol.MODE_REGISTRY[mode]["tickers"]["etf"], f"{mode}: etf mismatch"
        assert algo.tickers["etf"] == algo.etf
        algo.config["tickers"]["_probe"] = "X"
        assert "_probe" not in prehol.MODE_REGISTRY[mode]["tickers"], f"{mode}: registry alias leak via from_registry"
        print(f"{mode}: constructed OK ({algo.etf}, from {algo.start})")

    # 2. Declare-then-use compliance
    assert hasattr(prehol, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert set(prehol.DATA_SOURCES["csv"]) == {"taa_prices.csv", "nyse_scheduled_holidays.csv"}, (
        f"unexpected DATA_SOURCES: {prehol.DATA_SOURCES}"
    )
    assert getattr(PreholcommAlgo, "SELF_LOADING", False) is True, "SELF_LOADING must be True (self-loads its own CSVs)"
    print("declare-then-use OK")

    # 3. Headline modes end-to-end; article-window reproduction bounds
    for mode in sorted(MODES):
        algo = PreholcommAlgo.from_registry(mode)
        res = algo.run()
        daily = prehol.compute_mode_returns(mode)
        assert len(res.B) == len(daily), f"{mode}: B rows {len(res.B)} != standalone days {len(daily)}"
        art = daily.loc[:ARTICLE_END]
        art_events = [ev for ev in daily.attrs["events"] if ev[0] <= pd.Timestamp(ARTICLE_END)]
        assert len(art_events) == ARTICLE[mode]["n_events"], (
            f"{mode}: article windows {len(art_events)} != {ARTICLE[mode]['n_events']}"
        )
        cagr, sharpe, maxdd = _stats(art)
        assert abs(cagr - ARTICLE[mode]["cagr"]) < 0.002, (
            f"{mode}: article CAGR must be {ARTICLE[mode]['cagr']:.2%}, got {cagr:.2%}"
        )
        assert abs(sharpe - ARTICLE[mode]["sharpe"]) < 0.01, (
            f"{mode}: article Sharpe must be {ARTICLE[mode]['sharpe']:.3f}, got {sharpe:.3f}"
        )
        assert abs(maxdd - ARTICLE[mode]["maxdd"]) < 0.002, (
            f"{mode}: article MaxDD must be {ARTICLE[mode]['maxdd']:.2%}, got {maxdd:.2%}"
        )
        print(f"{mode} article OK: CAGR={cagr:.2%} Sharpe={sharpe:.3f} MaxDD={maxdd:.2%} windows={len(art_events)}")
        # Full window: sane bounds only (drifts with new closes).
        cagr_f, sharpe_f, maxdd_f = _stats(daily)
        assert 0.0 < cagr_f < 0.15, f"{mode}: full CAGR out of bounds: {cagr_f:.2%}"
        assert 0.0 < sharpe_f < 1.5, f"{mode}: full Sharpe out of bounds: {sharpe_f:.2f}"
        assert maxdd_f > -0.30, f"{mode}: full MaxDD out of bounds: {maxdd_f:.2%}"
        print(
            f"{mode} full OK: CAGR={cagr_f:.2%} Sharpe={sharpe_f:.3f} "
            f"MaxDD={maxdd_f:.2%} windows={daily.attrs['n_events']}"
        )

    # 4. Runner accounting: (B.shift(1) * (X - 1)) reproduces the
    # standalone daily series exactly on the shared index.
    for mode in sorted(MODES):
        res = PreholcommAlgo.from_registry(mode).run()
        B, X = res.B, res.X
        port = (B.shift(1) * (X - 1)).sum(axis=1).dropna()
        daily = prehol.compute_mode_returns(mode)
        common = port.index.intersection(daily.index)
        assert len(common) == len(daily), f"{mode}: runner accounting covers {len(common)} of {len(daily)} days"
        diff = (port.loc[common] - daily.loc[common]).abs().max()
        assert diff < 1e-12, f"{mode}: runner accounting diverges from standalone: {diff:.3e}"
        print(f"{mode} runner accounting OK (max diff {diff:.3e})")

    # 5. Weight invariants: single ETF column, weights in {0, 1},
    # B decision-date aligned (first nonzero row is the close of
    # D-5 before the first traded holiday, i.e. before the first
    # held day).
    for mode in sorted(MODES):
        res = PreholcommAlgo.from_registry(mode).run()
        B = res.B
        assert list(B.columns) == [prehol.MODE_REGISTRY[mode]["tickers"]["etf"]], (
            f"{mode}: B must carry the single ETF column, got {list(B.columns)}"
        )
        vals = set(np.unique(B.values))
        assert vals <= {0.0, 1.0}, f"{mode}: weights outside {{0, 1}}: {vals}"
        assert B.dtypes.iloc[0] == np.float64, f"{mode}: B must be float64, got {B.dtypes.iloc[0]}"
        held, _ = prehol._held_mask(mode)
        held = held.loc[prehol.MODE_REGISTRY[mode]["start"] :]
        first_held = held[held].index[0]
        first_decision = B[B.sum(axis=1) > 0].index[0]
        assert first_decision < first_held, (
            f"{mode}: first decision {first_decision} must precede first held {first_held}"
        )
        print(
            f"{mode} weight invariants OK "
            f"(first decision {first_decision.date()}, "
            f"first held {first_held.date()}, {int(B.sum().iloc[0])} decision days)"
        )

    print("ALL PREHOLCOMM TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
