#!/usr/bin/env python3
"""Tests for the canonical performance statistics (proposal #34, issue #34).

The canonical definitions (taa_common.metrics.perf_stats, adopted Nov 2026):
- CAGR: geometric, (E_last / E_first) ** (1 / Y) - 1, Y = calendar days / 365.25.
- Vol: std (ddof=1) of simple returns at native frequency, sqrt(252) daily /
  sqrt(12) monthly, with day-split detection (meta-strategies that split a
  monthly return geometrically across days annualise monthly).
- Sharpe: CAGR / Vol, risk-free rate 0%.
- MaxDD: min(E / running_max(E) - 1) on the native-frequency equity series.

Covers: hand-computed synthetic series, Sharpe == CAGR/Vol, day-split
detection, monthly series, edge cases, the utils_plotting delegates'
return contracts, and reproduction of the Nov 11 2026 full-run numbers
(final_summary_report.csv) from the saved equity curves.

Run: python3 tests/test_canonical_stats.py
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from taa_common.metrics import annualized_vol_and_sharpe, perf_stats  # noqa: E402
from utils_plotting import annualized_vol_and_sharpe as up_avs  # noqa: E402
from utils_plotting import compute_stats, compute_stats2  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")


def _daily_equity(n=2520, mu=0.0004, sigma=0.01, seed=7):
    rng = np.random.default_rng(seed)
    rets = rng.normal(mu, sigma, n)
    idx = pd.bdate_range("2016-01-04", periods=n)
    return pd.Series(np.cumprod(1 + rets), index=idx)


def test_synthetic_daily():
    # Constant daily return: CAGR exact, MaxDD 0, Sharpe == CAGR / Vol.
    # (Vol is NOT 0: constant daily returns are indistinguishable from a
    # day-split series, so the day-split detection annualises monthly and
    # the varying trading-days-per-month give a small nonzero vol. That is
    # the runner's inherited behaviour, preserved exactly.)
    idx = pd.bdate_range("2020-01-02", periods=252)
    eq = pd.Series((1.0005) ** np.arange(252), index=idx)
    s = perf_stats(eq)
    years = (idx[-1] - idx[0]).days / 365.25
    expect_cagr = (eq.iloc[-1] / eq.iloc[0]) ** (1 / years) - 1
    assert abs(s["CAGR"] - expect_cagr) < 1e-12, s
    assert abs(s["Sharpe"] - s["CAGR"] / s["Vol"]) < 1e-12, s
    assert s["MaxDD"] == 0.0, s
    assert s["Start"] == idx[0].date() and s["End"] == idx[-1].date()

    # Constant monthly return: Vol ~0 (float noise only), MaxDD 0.
    midx = pd.date_range("2020-01-31", periods=24, freq="ME")
    meq = pd.Series((1.01) ** np.arange(24), index=midx)
    sm = perf_stats(meq)
    assert sm["Vol"] < 1e-12 and sm["MaxDD"] == 0.0, sm

    # Random daily series: Sharpe must equal CAGR / Vol exactly.
    eq = _daily_equity()
    s = perf_stats(eq)
    assert abs(s["Sharpe"] - s["CAGR"] / s["Vol"]) < 1e-12, s
    assert abs(s["MaxDD"] - float((eq / eq.cummax() - 1).min())) < 1e-15, s
    # Vol is the daily annualisation (not monthly): within 20% of raw sqrt(252).
    raw_vol = eq.pct_change().std() * np.sqrt(252)
    assert abs(s["Vol"] / raw_vol - 1) < 0.2, (s["Vol"], raw_vol)


def test_monthly_series():
    # Monthly equity: vol annualised with sqrt(12), Sharpe = CAGR / Vol.
    idx = pd.date_range("2010-01-31", periods=120, freq="ME")
    rng = np.random.default_rng(3)
    rets = rng.normal(0.006, 0.03, 120)
    eq = pd.Series(np.cumprod(1 + rets), index=idx)
    s = perf_stats(eq)
    raw_vol = eq.pct_change().std() * np.sqrt(12)
    assert abs(s["Vol"] / raw_vol - 1) < 1e-9, (s["Vol"], raw_vol)
    assert abs(s["Sharpe"] - s["CAGR"] / s["Vol"]) < 1e-12, s


def test_day_split_detection():
    # Monthly returns split geometrically across each month's trading days:
    # daily vol would understate true vol ~4.6x, so canonical vol must use
    # the monthly annualisation.
    months = pd.date_range("2015-01-31", periods=120, freq="ME").to_period("M")
    rng = np.random.default_rng(11)
    mrets = pd.Series(rng.normal(0.008, 0.04, 120), index=months)
    days = pd.bdate_range("2015-01-05", "2025-01-31")
    periods = days.to_period("M")
    daily = pd.Series(index=days, dtype=float)
    for p in periods.unique():
        mask = periods == p
        r_m = float(mrets.get(p, 0.0))
        daily.loc[mask] = (1 + r_m) ** (1 / int(mask.sum())) - 1
    eq = (1 + daily).cumprod()
    s = perf_stats(eq)
    monthly_eq = eq.resample("ME").last()
    monthly_vol = monthly_eq.pct_change().std() * np.sqrt(12)
    daily_vol = eq.pct_change().std() * np.sqrt(252)
    # Canonical vol must be the monthly one (ratio to monthly ~1, to daily >>1).
    assert abs(s["Vol"] / monthly_vol - 1) < 0.05, (s["Vol"], monthly_vol, daily_vol)
    assert daily_vol / monthly_vol < 0.5, (daily_vol, monthly_vol)


def test_edge_cases():
    # Empty / single point.
    s = perf_stats(pd.Series([], dtype=float, index=pd.DatetimeIndex([])))
    assert np.isnan(s["CAGR"]) and s["equity"] is None, s
    idx = pd.DatetimeIndex(["2020-01-02"])
    s = perf_stats(pd.Series([1.0], index=idx))
    assert np.isnan(s["CAGR"]), s
    # Two points on the same day: years <= 0 -> zeros.
    idx = pd.DatetimeIndex(["2020-01-02", "2020-01-02"])
    s = perf_stats(pd.Series([1.0, 1.05], index=idx))
    assert s["CAGR"] == 0 and s["Vol"] == 0 and s["Sharpe"] == 0 and s["MaxDD"] == 0, s
    # Flat series: Vol 0 -> Sharpe 0, MaxDD 0.
    idx = pd.bdate_range("2020-01-02", periods=100)
    s = perf_stats(pd.Series(np.ones(100), index=idx))
    assert s["Vol"] == 0.0 and s["Sharpe"] == 0 and s["MaxDD"] == 0.0, s
    # DataFrame input takes the first column.
    eq = _daily_equity(n=500)
    s_df = perf_stats(pd.DataFrame({"a": eq, "b": eq * 2}))
    s_s = perf_stats(eq)
    assert s_df["CAGR"] == s_s["CAGR"] and s_df["Sharpe"] == s_s["Sharpe"], (s_df, s_s)
    # compute_stats2 contract: no equity/final_weights keys; years<=0 has no End.
    s2 = compute_stats2(eq)
    assert set(s2) == {"Start", "End", "CAGR", "Vol", "Sharpe", "MaxDD"}, s2
    s2z = compute_stats2(pd.Series([1.0, 1.05], index=pd.DatetimeIndex(["2020-01-02", "2020-01-02"])))
    assert set(s2z) == {"Start", "CAGR", "Vol", "Sharpe", "MaxDD"}, s2z
    # Delegates agree with perf_stats exactly.
    s_up = compute_stats(eq)
    assert s_up["CAGR"] == s_s["CAGR"] and s_up["Vol"] == s_s["Vol"], (s_up, s_s)
    assert s_up["Sharpe"] == s_s["Sharpe"] and s_up["MaxDD"] == s_s["MaxDD"]
    v1, sh1 = annualized_vol_and_sharpe(eq, s_s["CAGR"])
    v2, sh2 = up_avs(eq, s_s["CAGR"])
    assert v1 == v2 and sh1 == sh2, (v1, v2)


def test_nov11_run_reproduction():
    """Canonical perf_stats reproduces the Nov 11 2026 full-run numbers.

    The runner's published figures (final_summary_report.csv) were computed
    with the old utils_plotting.compute_stats; the canonical implementation
    must reproduce them from the saved equity curves. Skipped gracefully
    when the run outputs are absent (e.g. fresh CI checkout).
    """
    csv_path = os.path.join(ROOT, "data", "final_summary_report.csv")
    pq_path = os.path.join(ROOT, "data", "equity_curves.parquet")
    if not (os.path.exists(csv_path) and os.path.exists(pq_path)):
        print("test_nov11_run_reproduction: SKIPPED (no Nov 11 run outputs)")
        return
    rep = pd.read_csv(csv_path, usecols=["Strategy", "CAGR", "Sharpe", "MaxDD"])
    eq = pd.read_parquet(pq_path)
    labels = [c for c in eq.columns if c in set(rep["Strategy"])]
    assert len(labels) >= 100, f"only {len(labels)} labels matched"
    # Deterministic spread across the file (daily, monthly, meta strategies).
    sample = labels[:: max(1, len(labels) // 120)][:120]
    worst = {"CAGR": 0.0, "Sharpe": 0.0, "MaxDD": 0.0}
    for lab in sample:
        s = eq[lab].dropna()
        got = perf_stats(s / s.iloc[0])
        row = rep.loc[rep["Strategy"] == lab].iloc[0]
        for k in ("CAGR", "Sharpe", "MaxDD"):
            d = abs(float(got[k]) - float(row[k]))
            worst[k] = max(worst[k], d)
            assert d < 1e-6, (lab, k, got[k], row[k])
    print(f"test_nov11_run_reproduction: {len(sample)} modes, worst diffs {worst}")


def main():
    test_synthetic_daily()
    test_monthly_series()
    test_day_split_detection()
    test_edge_cases()
    test_nov11_run_reproduction()
    print("ALL CANONICAL-STATS TESTS PASSED")


if __name__ == "__main__":
    main()
