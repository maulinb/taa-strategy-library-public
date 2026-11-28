#!/usr/bin/env python3
"""CI test for strategy_tqqqbtal.py (TQQQ/BTAL anti-beta pair).

Source: Algomatic Trading Database (2025-05-07) — 67% BTAL + 33%
TQQQ, annual January rebalance (VERIFIED: monthly-measured
18.79%/1.22/-14.69% vs published 19.57%/1.14/-15.72%, 2012-2025) —
and TradeQuantiX (2025-06-17) re-engineering (LABELED
RECONSTRUCTION: weekly inverse-vol + 200d trend gate, BTAL always
held; 8.14%/0.84/-14.32% full window at promotion).

Validates:
  - Both modes construct via from_registry() (with .copy() semantics)
  - DATA_SOURCES declared and SELF_LOADING set (declare-then-use)
  - ensure_cache("taa_prices.csv") resolves (already registered)
  - Both modes run end-to-end; headline results are sane
  - Annual mode: B rows sum to 1.0, January rebalance rows are
    exactly 0.33/0.67, weights drift between rebalances
  - TQX mode: BTAL held in every row (weight > 0), rows sum to 1.0
  - Runner accounting: (B.shift(1) * (X - 1)).sum(axis=1) reproduces
    the standalone equity for BOTH modes (the annual mode returns
    the drift walk's effective decision-date weights — see the
    file's PROMOTION note (3))

Run: python3 tests/test_tqqqbtal.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402

import strategy_tqqqbtal as tq  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402
from utils_plotting import compute_stats  # noqa: E402

MODES = {"tqqqbtal_annual", "tqqqbtal_tqxre"}


def main():
    # 1. Registry + construction
    assert hasattr(tq, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    assert tq.MODE_REGISTRY is tq.TQQQBTAL_MODE_REGISTRY
    modes = list(tq.MODE_REGISTRY.keys())
    assert set(modes) == MODES, f"unexpected modes: {modes}"
    for mode in modes:
        algo = tq.TqqqBtal.from_registry(mode)
        assert algo.mode == mode
        # from_registry must copy, never alias the registry
        assert algo.config is not tq.TQQQBTAL_MODE_REGISTRY[mode]
        assert algo.tickers is not tq.TQQQBTAL_MODE_REGISTRY[mode]["tickers"]
        print(f"{mode}: constructed OK, tickers={algo.config['tickers']}")
        algo.tickers["lev_nasdaq"] = "MUTATED"
        assert tq.TQQQBTAL_MODE_REGISTRY[mode]["tickers"]["lev_nasdaq"] != "MUTATED"
    try:
        tq.TqqqBtal.from_registry("nope")
        raise AssertionError("unknown mode must raise")
    except ValueError:
        pass

    # 2. Declare-then-use compliance
    assert hasattr(tq, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert tq.DATA_SOURCES["yahoo"] == ["BTAL"]
    assert tq.DATA_SOURCES["csv"] == ["taa_prices.csv"]
    assert getattr(tq.TqqqBtal, "SELF_LOADING", False) is True, "SELF_LOADING must be True (self-loads panel + BTAL)"

    # 3. Cache present (taa_prices.csv is already registered)
    p = ensure_cache("taa_prices.csv")
    assert p is not None and os.path.exists(p), "taa_prices.csv cache missing"
    print("taa_prices.csv: present via ensure_cache")

    # 4. Annual mode end-to-end (headline, VERIFIED mode)
    res = tq.TqqqBtal.from_registry("tqqqbtal_annual").run()
    assert list(res.B.columns) == ["TQQQ", "BTAL"], list(res.B.columns)
    assert res.B.index[0] < res.equity.index[0]  # head row (PROMOTION note 4)
    assert not res.B.isna().any(axis=1).any(), "annual B has NaN rows"
    row_sums = res.B.sum(axis=1)
    assert np.allclose(row_sums, 1.0, atol=1e-9), f"annual B rows must sum to 1.0: {row_sums.min()}..{row_sums.max()}"
    rb = [d for d in res.notes["rebalance_dates"] if d.month == 1]
    assert len(rb) >= 14, f"too few January rebalances: {len(rb)}"
    for d in rb:
        assert abs(res.B.loc[d, "TQQQ"] - 0.33) < 1e-12, (d, res.B.loc[d])
        assert abs(res.B.loc[d, "BTAL"] - 0.67) < 1e-12, (d, res.B.loc[d])
    # Weights DRIFT between rebalances (not daily-rebalanced).
    # Robust form: the maximum deviation from target over the full
    # sample is large in ANY data vintage (in 2022 TQQQ fell ~-80%
    # while BTAL rose, driving the TQQQ weight to ~0.08 by year-end).
    # A single-date check is NOT used: BTAL is pulled live from
    # Yahoo (D1) and one date's drifted weight moved between
    # 0.274 and 0.336 across two downloads on 2026-10-22.
    max_dev = float((res.B["TQQQ"] - 0.33).abs().max())
    assert max_dev > 0.10, f"expected drifting weights, max dev {max_dev:.3f}"
    print(
        f"annual B: rows sum to 1.0, {len(rb)} January resets at "
        f"0.33/0.67, drift confirmed (max |TQQQ-0.33|={max_dev:.3f})"
    )

    s = compute_stats(res.equity)
    assert 0.15 < s["CAGR"] < 0.21, f"annual full CAGR out of range: {s['CAGR']:.2%}"
    assert 0.80 < s["Sharpe"] < 1.20, f"annual full Sharpe out of range: {s['Sharpe']:.2f}"
    assert -0.26 < s["MaxDD"] < -0.17, f"annual full MaxDD out of range: {s['MaxDD']:.2%}"
    print(
        f"tqqqbtal_annual full: CAGR={s['CAGR']:.2%} Sharpe={s['Sharpe']:.2f} "
        f"MaxDD={s['MaxDD']:.2%} (validated 17.82%/0.99/-21.95%)"
    )

    # Monthly-measured published slice (the VERIFIED comparison basis)
    sl = res.equity.loc["2012-01-01":"2025-12-31"]
    monthly = sl.groupby(sl.index.to_period("M")).tail(1)
    sm = compute_stats(monthly)
    assert 0.165 < sm["CAGR"] < 0.205, f"monthly CAGR out of range: {sm['CAGR']:.2%}"
    assert 1.00 < sm["Sharpe"] < 1.45, f"monthly Sharpe out of range: {sm['Sharpe']:.2f}"
    assert -0.19 < sm["MaxDD"] < -0.11, f"monthly MaxDD out of range: {sm['MaxDD']:.2%}"
    print(
        f"tqqqbtal_annual 2012-2025 MONTHLY: CAGR={sm['CAGR']:.2%} "
        f"Sharpe={sm['Sharpe']:.2f} MaxDD={sm['MaxDD']:.2%} "
        f"(validated 18.79%/1.22/-14.69% vs published 19.57%/1.14/-15.72%)"
    )

    # Runner accounting identity (annual): shifted B * X == equity
    rets = (res.B.shift(1) * (res.X.reindex(res.B.index) - 1.0)).sum(axis=1)
    req = (1.0 + rets.fillna(0.0)).cumprod()
    rel = float(((req.loc[res.equity.index] - res.equity) / res.equity).abs().max())
    assert rel < 1e-9, f"annual runner accounting mismatch: {rel:.2e}"
    print(f"annual runner accounting: max rel diff {rel:.2e} (< 1e-9)")

    # 5. TQX reconstruction mode end-to-end
    res2 = tq.TqqqBtal.from_registry("tqqqbtal_tqxre").run()
    assert list(res2.B.columns) == ["QLD", "GLD", "TLT", "DBC", "BTAL"], list(res2.B.columns)
    assert res2.notes["signal_dates"] > 700, res2.notes["signal_dates"]
    assert float(res2.B["BTAL"].min()) > 0.0, "BTAL must always be held"
    rs2 = res2.B.sum(axis=1)
    assert np.allclose(rs2, 1.0, atol=1e-9), f"tqxre B rows must sum to 1.0: {rs2.min()}..{rs2.max()}"
    s2 = compute_stats(res2.equity)
    assert 0.05 < s2["CAGR"] < 0.11, f"tqxre CAGR out of range: {s2['CAGR']:.2%}"
    assert 0.60 < s2["Sharpe"] < 1.05, f"tqxre Sharpe out of range: {s2['Sharpe']:.2f}"
    assert -0.20 < s2["MaxDD"] < -0.10, f"tqxre MaxDD out of range: {s2['MaxDD']:.2%}"
    print(
        f"tqqqbtal_tqxre: CAGR={s2['CAGR']:.2%} Sharpe={s2['Sharpe']:.2f} "
        f"MaxDD={s2['MaxDD']:.2%} signals={res2.notes['signal_dates']} "
        f"(validated 8.14%/0.84/-14.32%, LABELED RECONSTRUCTION)"
    )

    rets2 = (res2.B.shift(1) * (res2.X.reindex(res2.B.index) - 1.0)).sum(axis=1)
    req2 = (1.0 + rets2.fillna(0.0)).cumprod()
    rel2 = float(((req2.loc[res2.equity.index] - res2.equity) / res2.equity).abs().max())
    assert rel2 < 1e-9, f"tqxre runner accounting mismatch: {rel2:.2e}"
    print(f"tqxre runner accounting: max rel diff {rel2:.2e} (< 1e-9)")

    print("ALL TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
