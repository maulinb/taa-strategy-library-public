#!/usr/bin/env python3
"""Tests for algo.relabel_to_trading_days (Track W shared helper).

Covers: calendar month-end labels relabeled to last trading days
(including month-ends falling on weekends and a mid-month holiday),
the no-trading-day fallback (label kept as-is), shift_months=0
identity on trading-day labels, shift_months=1 positional
decision-month semantics matching ivol's hand-rolled spelling
(including the first-label MonthEnd fill and index-name
preservation), the tutor groupby-tail(1) pattern (helper applied to
the resampled calendar index), the pead _relabel_to_trading_days
pattern, and the shift_months<0 guard.

Equivalence against the three hand-rolled spellings was additionally
verified on the live data/sp500_prices.parquet panel (see the helper
docstring); this test stays synthetic so it runs without data caches.

Run: python3 tests/test_relabel_to_trading_days.py
Exit 0 = pass (prints ALL TESTS PASSED).
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from algo import relabel_to_trading_days  # noqa: E402


def _trading_index():
    """Business days Dec 2024 - Mar 2025, minus a fake Feb holiday."""
    idx = pd.date_range("2024-12-02", "2025-03-31", freq="B")
    return idx.delete(idx.get_loc("2025-02-28"))


def test_calendar_to_trading_days():
    td = _trading_index()
    # 2025-08-31 is a Sunday and 2025-11-30 is a Sunday; use months in range:
    # 2024-12-31 Tue, 2025-01-31 Fri, 2025-02-28 Fri (holiday in this panel),
    # 2025-03-31 Mon.
    cal = pd.DatetimeIndex(["2024-12-31", "2025-01-31", "2025-02-28", "2025-03-31"])
    out = relabel_to_trading_days(cal, td)
    assert list(out) == [
        pd.Timestamp("2024-12-31"),
        pd.Timestamp("2025-01-31"),
        pd.Timestamp("2025-02-27"),  # Feb 28 dropped: last trading day is Feb 27
        pd.Timestamp("2025-03-31"),
    ], out
    print("calendar -> last trading day (weekend + holiday cases)")


def test_fallback_no_trading_day():
    td = _trading_index()
    # April 2025 has no trading day in the panel: label kept as-is.
    cal = pd.DatetimeIndex(["2025-03-31", "2025-04-30"])
    out = relabel_to_trading_days(cal, td)
    assert out[0] == pd.Timestamp("2025-03-31")
    assert out[1] == pd.Timestamp("2025-04-30")
    print("fallback: month with no trading day keeps its label")


def test_shift_zero_identity():
    td = _trading_index()
    me = td.to_series().groupby(td.to_period("M")).tail(1).index
    out = relabel_to_trading_days(me, td)
    assert out.equals(me)
    print("shift_months=0 is the identity on trading-day labels")


def test_shift_one_matches_ivol():
    # ivol's hand-rolled spelling (strategy_ivol.py, Nov 2026 #40 fix).
    idx = pd.DatetimeIndex(["2024-12-31", "2025-01-31", "2025-02-27", "2025-03-31"], name="Date")
    dec_idx = idx.to_series().shift(1)
    dec_idx.iloc[0] = idx[0] - pd.offsets.MonthEnd(1)
    expected = pd.DatetimeIndex(dec_idx)
    out = relabel_to_trading_days(idx, idx, shift_months=1)
    assert out.equals(expected), (list(out), list(expected))
    assert out[0] == pd.Timestamp("2024-11-30")
    assert out.name == "Date"
    print("shift_months=1 matches ivol positional shift (first label + name)")


def test_tutor_groupby_tail_pattern():
    td = _trading_index()
    valid_px = pd.DataFrame({"A": 1.0}, index=td)
    expected = valid_px.groupby(valid_px.index.to_period("M")).tail(1).index
    cal = valid_px.resample("ME").last().dropna(how="all").index
    out = relabel_to_trading_days(cal, valid_px.index)
    assert out.equals(expected), (list(out), list(expected))
    print("tutor pattern: helper on resampled calendar index == groupby-tail(1)")


def test_pead_pattern():
    # pead's hand-rolled _relabel_to_trading_days (strategy_pead.py, #40).
    td = _trading_index()
    px_daily = pd.DataFrame({"A": 1.0, "B": np.nan}, index=td)
    idx = pd.DatetimeIndex(["2024-12-31", "2025-01-31", "2025-02-28", "2025-03-31"])
    _px = px_daily[px_daily.notna().any(axis=1)]
    _td = _px.groupby(_px.index.to_period("M")).tail(1).index
    _td_by_p = pd.Series(_td.values, index=_td.to_period("M"))
    expected = pd.DatetimeIndex([_td_by_p.get(p, d) for d, p in zip(idx, idx.to_period("M"), strict=True)])
    out = relabel_to_trading_days(idx, _px.index)
    assert out.equals(expected), (list(out), list(expected))
    print("pead pattern: helper == hand-rolled _relabel_to_trading_days")


def test_negative_shift_rejected():
    td = _trading_index()
    try:
        relabel_to_trading_days(td[:2], td, shift_months=-1)
    except ValueError:
        print("shift_months<0 raises ValueError")
        return
    raise AssertionError("shift_months=-1 did not raise")


def main():
    test_calendar_to_trading_days()
    test_fallback_no_trading_day()
    test_shift_zero_identity()
    test_shift_one_matches_ivol()
    test_tutor_groupby_tail_pattern()
    test_pead_pattern()
    test_negative_shift_rejected()
    print("ALL RELABEL_TO_TRADING_DAYS TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
