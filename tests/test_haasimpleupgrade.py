#!/usr/bin/env python3
"""CI test for strategy_haasimpleupgrade.py (BestFolio "HAA Simple Upgrade",
Baltassar, 2026).

Validates:
  - The mode constructs via from_registry()
  - DATA_SOURCES / MODES declared (declare-then-use compliance)
  - The strategy runs end-to-end on the repo panel (runner path)
  - Headline results are sane (positive CAGR, finite Sharpe, bounded drawdown)
  - Monthly decisions match an independent recomputation of the rule
    (HAA gate + BAA-canary-gated best-of SPY/QQQ/EEM) — catches logic
    breaks without freezing figures that drift as data updates
  - First decision is the Nov 2013 month-end (validated window start, D7)

Run: python3 tests/test_haasimpleupgrade.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pandas as pd

import strategy_haasimpleupgrade as hsu
from data.ensure_cache import ensure_cache

TICKERS = ["TIP", "SPY", "IEF", "BIL", "IEFA", "IEMG", "AGG", "QQQ", "EEM"]


def _independent_monthly_holdings(prices_m: pd.DataFrame) -> pd.Series:
    """Independent recomputation of the rule (sandbox accounting):
    13612U gate on TIP/SPY, defensive best of IEF/BIL, else SPY unless
    all four BAA canaries are 13612W-positive, then best of SPY/QQQ/EEM
    by average 3/6/12m momentum. First decision Nov 2013 month-end."""
    u = sum(prices_m.pct_change(k, fill_method=None) for k in (1, 3, 6, 12)) / 4.0
    w = 12 * prices_m.pct_change(1, fill_method=None) + 4 * prices_m.pct_change(3, fill_method=None)
    w = w + 2 * prices_m.pct_change(6, fill_method=None) + prices_m.pct_change(12, fill_method=None)
    a = sum(prices_m.pct_change(k, fill_method=None) for k in (3, 6, 12)) / 3.0
    holdings = pd.Series(index=prices_m.index, dtype=object)
    for t in prices_m.index:
        if pd.isna(u.loc[t, "TIP"]) or pd.isna(u.loc[t, "SPY"]):
            holdings[t] = None
            continue
        if u.loc[t, "TIP"] <= 0 or u.loc[t, "SPY"] <= 0:
            holdings[t] = max(["IEF", "BIL"], key=lambda x: u.loc[t, x])
        elif bool((w.loc[t, ["SPY", "IEFA", "IEMG", "AGG"]] > 0).all()):
            holdings[t] = max(["SPY", "QQQ", "EEM"], key=lambda x: a.loc[t, x])
        else:
            holdings[t] = "SPY"
    return holdings.loc["2013-11-30":]


def test_momentum_helpers_do_not_forward_fill_missing_month_ends():
    prices = pd.DataFrame(
        {"TIP": [100.0, 102.0, np.nan, 108.0, 110.0]},
        index=pd.date_range("2020-01-31", periods=5, freq="ME"),
    )
    assert pd.isna(hsu._mom_13612u(prices).loc[prices.index[2], "TIP"])
    assert pd.isna(hsu._mom_13612w(prices).loc[prices.index[2], "TIP"])
    assert pd.isna(hsu._avg_3612(prices).loc[prices.index[2], "TIP"])


def main():
    test_momentum_helpers_do_not_forward_fill_missing_month_ends()
    # 1. Registry + construction
    assert hasattr(hsu, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    modes = list(hsu.MODE_REGISTRY.keys())
    assert modes == ["haasimpleupgrade"], f"unexpected modes: {modes}"
    algo = hsu.HaaSimpleUpgrade.from_registry("haasimpleupgrade")
    print("haasimpleupgrade: constructed OK")

    # 2. Declare-then-use compliance
    assert hasattr(hsu, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert set(hsu.DATA_SOURCES["yahoo"]) == set(TICKERS), "DATA_SOURCES tickers wrong"
    assert hsu.MODES == {"HaaSimpleUpgrade": ["haasimpleupgrade"]}, "MODES wrong"
    print("DATA_SOURCES + MODES: OK")

    # 3. Panel + runner-path run
    panel = pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True)
    sub = panel[TICKERS].replace(0, np.nan).dropna(how="any")
    assert len(sub) > 3000, f"panel too short: {len(sub)}"
    res = algo.run_daily_direct(sub)
    B, X = res.B, res.X
    assert not B.isna().any().any(), "NaN in daily weights"
    assert np.allclose(B.sum(axis=1).values, 1.0, atol=1e-10), "daily weights do not sum to 1"
    assert set(B.columns) == {"SPY", "QQQ", "EEM", "IEF", "BIL"}, f"B columns: {list(B.columns)}"
    # 100% in one asset every day (no leverage, no split).
    assert ((B == 1.0).sum(axis=1) == 1).all(), "not single-asset 100% weights"
    print(f"run_daily_direct OK: B {B.index.min().date()} -> {B.index.max().date()}, n={len(B)}")

    # 4. Runner-style accounting + sane bounds (canonical daily stats).
    rets = (B.shift(1) * (X - 1)).sum(axis=1).dropna()
    eq = (1 + rets).cumprod()
    assert len(eq) > 3000, f"equity too short: {len(eq)}"
    n_years = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] ** (1.0 / n_years) - 1.0)
    vol = float(rets.std() * np.sqrt(252))
    sharpe = cagr / vol if vol > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    assert 0.05 < cagr < 0.35, f"CAGR out of sane range: {cagr:.2%}"
    assert 0.3 < sharpe < 2.5, f"Sharpe out of sane range: {sharpe:.2f}"
    assert -0.6 < maxdd < 0, f"MaxDD out of sane range: {maxdd:.2%}"
    print(f"runner-path figures OK: CAGR={cagr:.2%} Sharpe={sharpe:.2f} MaxDD={maxdd:.2%}")

    # 5. Monthly decisions match the independent recomputation exactly.
    prices_m = sub.resample("ME").last()
    B_dec, holdings, start_date = algo._compute_monthly_decisions(sub.groupby(sub.index.to_period("M")).tail(1))
    assert start_date.date().isoformat() == "2013-11-29", f"first decision {start_date.date()}"
    assert start_date == B_dec.index[0] == holdings.index[0], "start date mismatch"
    expected = _independent_monthly_holdings(prices_m)
    assert list(holdings.values) == list(expected.values), "monthly holdings differ from rule"
    print(f"monthly decisions OK: first {start_date.date()}, {len(holdings)} months, rule match")

    # 6. Standalone monthly validation reproduces the docstring figures
    # (loose bands: figures drift as data appends; the band catches logic
    # breaks, not new months). Tight check lives in strategy file main().
    Be = B_dec.shift(1).fillna(0.0)
    Xm = sub.groupby(sub.index.to_period("M")).tail(1).loc[start_date:]
    Xm = Xm.pct_change(fill_method=None).add(1.0).fillna(1.0)
    meq = (1.0 + (Be * (Xm - 1.0)).sum(axis=1).fillna(0.0)).cumprod()
    meq = meq / meq.iloc[0]
    mcagr = float(meq.iloc[-1] ** (12.0 / len(meq)) - 1.0)
    mr = meq.pct_change().dropna()
    msharpe = float(mr.mean() / mr.std() * np.sqrt(12))
    mmaxdd = float((meq / meq.cummax() - 1.0).min())
    assert 0.13 < mcagr < 0.18, f"monthly CAGR out of band: {mcagr:.2%}"
    assert 1.0 < msharpe < 1.6, f"monthly Sharpe out of band: {msharpe:.2f}"
    assert -0.20 < mmaxdd < -0.05, f"monthly MaxDD out of band: {mmaxdd:.2%}"
    print(f"monthly validation OK: CAGR={mcagr:.2%} Sharpe={msharpe:.2f} MaxDD={mmaxdd:.2%}")

    print("ALL HAASIMPLEUPGRADE TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
