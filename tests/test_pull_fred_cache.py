#!/usr/bin/env python3
"""Tests for data/pull_fred_cache.py — daily-grid layout (2026-11-20 fix).

Regression: commit 435c4959 added a to_trading_grid() final step that
re-stamped every observation to the first trading day on/after its date,
and main() resampled daily series to monthly-last. A --force rebuild
then clobbered the live daily grid (26,978 -> 4,105 rows; DFF 26,427
daily obs -> 869; DTB3 18,204 -> 875) and shifted month-start stamps
onto trading days, breaking .asfreq("MS") consumers (gonzalez UNRATE
NaN-months since 2000: 2 -> 95; gonzalez_sharpe 13.64% -> 11.31%).
The fix keeps DFF/DTB3 at native daily frequency and monthly series at
month-start stamps, with no re-stamping anywhere.

These tests are offline (synthetic series through the pure
to_panel_column); the live --force rebuild comparison against the
26,978-row live cache is a manual verification step, not CI.

Run: python3 tests/test_pull_fred_cache.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import importlib.util
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pandas as pd

_SPEC = importlib.util.spec_from_file_location(
    "pull_fred_cache",
    os.path.join(os.path.dirname(__file__), "..", "data", "pull_fred_cache.py"),
)
m = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(m)


def _daily(start, end, start_val=1.0):
    """Business-day-agnostic daily series: one obs per calendar day."""
    idx = pd.date_range(start, end, freq="D")
    return pd.Series([start_val + i for i in range(len(idx))], index=idx)


def _weekly_saturdays(start, end):
    idx = pd.date_range(start, end, freq="W-SAT")
    return pd.Series([100.0 + i for i in range(len(idx))], index=idx)


def test_dff_keeps_every_daily_obs_including_weekends():
    s = _daily("2026-10-01", "2026-11-10")  # 41 calendar days
    out = m.to_panel_column(s, "DFF")
    assert len(out) == 41, f"DFF kept {len(out)} of 41 daily obs"
    assert "2026-10-03" in out.index, "Saturday stamp dropped"  # Sat
    assert "2026-10-04" in out.index, "Sunday stamp dropped"  # Sun
    assert out["2026-10-03"] == s["2026-10-03"], "weekend value changed"
    assert out.index[0] == "2026-10-01" and out.index[-1] == "2026-11-10"
    print("DFF native daily incl. weekends: OK")


def test_dtb3_keeps_every_daily_obs():
    s = _daily("2026-10-01", "2026-11-10")
    out = m.to_panel_column(s, "DTB3")
    assert len(out) == 41, f"DTB3 kept {len(out)} of 41 daily obs"
    assert out["2026-11-06"] == s["2026-11-06"]
    print("DTB3 native daily: OK")


def test_monthly_last_at_month_start():
    # Daily series Oct 1 .. Nov 30: monthly-last must land on the 1st.
    s = _daily("2026-10-01", "2026-11-30")
    out = m.to_panel_column(s, "UNRATE")
    assert list(out.index) == ["2026-10-01", "2026-11-01"], out.index.tolist()
    assert out["2026-10-01"] == s["2026-10-31"], "Oct must be last obs of Oct"
    assert out["2026-11-01"] == s["2026-11-30"], "Nov must be last obs of Nov"
    print("monthly-last at month-start stamps: OK")


def test_month_start_stamp_not_moved_off_weekend_first():
    # 2026-11-01 is a Sunday. The old to_trading_grid() moved it to Mon
    # 2026-11-02 — the stamp shift that broke .asfreq("MS") consumers.
    s = _daily("2026-11-01", "2026-11-30")
    out = m.to_panel_column(s, "UNRATE")
    assert list(out.index) == ["2026-11-01"], out.index.tolist()
    print("month-start stamp stays on the 1st (Sunday 2026-11-01): OK")


def test_dgs1_first_of_month_quirk():
    s = _daily("2026-10-01", "2026-11-30")
    out = m.to_panel_column(s, "DGS1")
    assert list(out.index) == ["2026-10-01", "2026-11-01"]
    assert out["2026-10-01"] == s["2026-10-01"], "DGS1 must use FIRST obs"
    assert out["2026-11-01"] == s["2026-11-01"]
    print("DGS1 first-of-month quirk: OK")


def test_natively_daily_series_stored_monthly_stays_monthly():
    # DGS10 is daily on FRED but the library stores it monthly-last
    # (verified Oct 2026) — only DFF/DTB3 are daily in the live cache.
    s = _daily("2026-10-01", "2026-11-30")
    out = m.to_panel_column(s, "DGS10")
    assert list(out.index) == ["2026-10-01", "2026-11-01"]
    assert out["2026-10-01"] == s["2026-10-31"]
    print("DGS10 (daily on FRED, monthly in library): OK")


def test_icsa_weekly_native():
    s = _weekly_saturdays("2026-10-03", "2026-11-14")  # 7 Saturdays
    out = m.to_panel_column(s, "ICSA")
    assert len(out) == 7, f"ICSA kept {len(out)} of 7 weekly obs"
    assert out.index[0] == "2026-10-03" and out.index[-1] == "2026-11-14"
    assert out["2026-11-14"] == s["2026-11-14"]
    print("ICSA native weekly (Saturday stamps): OK")


def test_gdp_quarterly_lands_on_quarter_month_starts():
    idx = pd.to_datetime(["2026-01-01", "2026-04-01", "2026-07-01", "2026-10-01"])
    s = pd.Series([1.0, 2.0, 3.0, 4.0], index=idx)
    out = m.to_panel_column(s, "GDP")
    got = out.dropna()
    assert list(got.index) == ["2026-01-01", "2026-04-01", "2026-07-01", "2026-10-01"], got.index.tolist()
    assert got["2026-07-01"] == 3.0
    print("GDP quarterly at quarter month-starts: OK")


def test_asfreq_ms_finds_month_start_values():
    # The gonzalez regression: .asfreq("MS") on the panel must find a
    # value at every 1st — no NaN months from stamps shifted to the 2nd.
    s = _daily("2026-09-01", "2026-11-30")
    out = m.to_panel_column(s, "UNRATE")
    ser = pd.Series(out.values, index=pd.to_datetime(out.index))
    ms = ser.asfreq("MS")
    assert ms.notna().all(), f"asfreq('MS') NaNs: {ms[ms.isna()]}"
    assert list(ms.index.strftime("%Y-%m-%d")) == ["2026-09-01", "2026-10-01", "2026-11-01"]
    print("asfreq('MS') finds every month-start value (gonzalez guard): OK")


def test_no_trading_grid_restamper():
    # The removed helper must not come back: no function in the builder
    # may re-stamp observations onto trading days.
    assert not hasattr(m, "to_trading_grid"), "to_trading_grid still present"
    assert not hasattr(m, "_trading_days"), "_trading_days still present"
    print("to_trading_grid / _trading_days removed: OK")


def test_native_sets():
    assert m.NATIVE_DAILY == {"DFF", "DTB3"}, m.NATIVE_DAILY
    assert m.NATIVE_FREQUENCY == {"ICSA"}, m.NATIVE_FREQUENCY
    assert not (m.NATIVE_DAILY & m.NATIVE_FREQUENCY), "daily/weekly sets overlap"
    print("NATIVE_DAILY / NATIVE_FREQUENCY sets: OK")


if __name__ == "__main__":
    try:
        test_dff_keeps_every_daily_obs_including_weekends()
        test_dtb3_keeps_every_daily_obs()
        test_monthly_last_at_month_start()
        test_month_start_stamp_not_moved_off_weekend_first()
        test_dgs1_first_of_month_quirk()
        test_natively_daily_series_stored_monthly_stays_monthly()
        test_icsa_weekly_native()
        test_gdp_quarterly_lands_on_quarter_month_starts()
        test_asfreq_ms_finds_month_start_values()
        test_no_trading_grid_restamper()
        test_native_sets()
    except AssertionError as e:
        print(f"FAIL: {e}")
        sys.exit(1)
    print("ALL test_pull_fred_cache PASSED")
