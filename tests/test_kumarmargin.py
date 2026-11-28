#!/usr/bin/env python3
"""Offline checks for the Kumar Margin (Deuskar-Kumar-Poland) strategy.

Run: python3 tests/test_kumarmargin.py
Exit 0 prints ALL TESTS PASSED. The parser/splice/detrend checks are
pure; the weight and panel checks read the local data caches (built by
the strategy's fetch_data()) and skip loudly if a cache is absent.
"""

from __future__ import annotations

import io
import os
import sys

import numpy as np
import pandas as pd

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, REPO)

import strategy_kumarmargin as km  # noqa: E402


def test_registry_and_modes():
    assert set(km.MODES["KumarMargin"]) == set(km.KUMARMARGIN_MODE_REGISTRY)
    assert set(km.KUMARMARGIN_MODE_REGISTRY) == {
        "dkp_mc_longonly",
        "dkp_mc_meanvar",
        "dkp_md_longonly",
        "dkp_md_meanvar",
        "dkp_mc_longonly_ext",
        "dkp_mc_meanvar_ext",
    }
    for mode, cfg in km.KUMARMARGIN_MODE_REGISTRY.items():
        algo = km.KumarMargin.from_registry(mode)
        assert algo.tickers["held"] == "SPY"
        assert algo.tickers["cash"] == "DTB3"
        assert cfg["params"]["gamma"] == 3.0
        assert cfg["params"]["w_min"] == -0.5 and cfg["params"]["w_max"] == 1.5
        assert cfg["params"]["var_months"] == 120
    assert km.KUMARMARGIN_MODE_REGISTRY["dkp_mc_longonly_ext"]["params"]["span"] == "ext"
    assert km.KUMARMARGIN_MODE_REGISTRY["dkp_mc_longonly"]["params"]["span"] == "paper"


def test_nyse_parser_multicolumn():
    def table(year, third_header=None):
        third = f"<td>{third_header}</td>" if third_header else ""
        jan_third = "<td>900</td>" if third_header else ""
        return (
            f"<p>Securities market credit, {year}</p><table>"
            "<tr><td>End of month</td><td>Margin debt</td>"
            f"<td>Credit balances in margin accounts</td>{third}</tr>"
            f"<tr><td>January</td><td>1,000</td><td>2,000</td>{jan_third}</tr>"
            "<tr><td>February</td><td>1,100</td><td>2,100</td></tr></table>"
        )

    page = table(2002) + table(2004, "Free credit cash acounts")
    frame = km.parse_nyse_facts_figures_multi(page)
    jan02 = pd.Timestamp("2002-01-31")
    assert frame.loc[jan02, "nyse_debit"] == 1000.0
    assert frame.loc[jan02, "nyse_credit"] == 2000.0
    assert pd.isna(frame.loc[jan02, "nyse_credit_cash"])
    jan04 = pd.Timestamp("2004-01-31")
    assert frame.loc[jan04, "nyse_credit_cash"] == 900.0  # misspelled header still maps


def test_finra_parser():
    rows = [
        ["Year-Month", "Debit Balances", "Cash", "Margin"],
        ["2020-02", 500, 60, 70],
        ["2020-01", 400, 50, None],
    ]
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        pd.DataFrame(rows).to_excel(writer, sheet_name="Customer Margin Balances", index=False, header=False)
    frame = km.parse_finra_margin(buf.getvalue())
    assert frame.loc[pd.Timestamp("2020-02-29"), "finra_debit"] == 500.0
    assert frame.loc[pd.Timestamp("2020-02-29"), "finra_credit"] == 70.0
    assert pd.isna(frame.loc[pd.Timestamp("2020-01-31"), "finra_credit"])


def test_splice_to_nyse_basis():
    idx = pd.period_range("2015-01", "2020-12", freq="M").to_timestamp(how="end").normalize()
    nyse = pd.Series(np.arange(len(idx), dtype=float) + 100.0, index=idx)
    nyse.loc[idx[-24:]] = np.nan  # NYSE ends Dec 2018
    finra = pd.Series((np.arange(len(idx), dtype=float) + 100.0) * 1.2, index=idx)
    spliced, factor = km.splice_to_nyse_basis(nyse, finra)
    assert abs(factor - 1.2) < 1e-9
    assert spliced.loc[idx[0]] == 100.0  # NYSE months verbatim
    assert abs(spliced.loc[idx[-1]] - (100.0 + len(idx) - 1)) < 1e-6  # FINRA scaled back to NYSE basis
    assert spliced.notna().all()


def test_detrend_z():
    idx = pd.period_range("2000-01", periods=24, freq="M")
    rng = np.random.default_rng(7)
    ratios = pd.Series(5.0 + 0.1 * np.arange(24) + rng.normal(0, 0.5, 24), index=idx)
    z = km.detrend_z(ratios)
    assert abs(z.mean()) < 1e-9 and abs(z.std(ddof=1) - 1.0) < 1e-9
    pure_trend = pd.Series(1.0 + 2.0 * np.arange(24), index=idx)
    try:
        km.detrend_z(pure_trend)
        raise AssertionError("a pure trend must be degenerate")
    except RuntimeError:
        pass


def test_vintage_and_lag():
    if not os.path.exists(km._GDP_CSV) or not os.path.exists(km._MARGIN_CSV):
        print("SKIP vintage/lag: caches absent")
        return
    gdp = km.load_gdp_vintages()
    assert km.vintage_for(gdp, pd.Period("1993-12", "M")) == "NOUTPUT93Q4"
    assert km.vintage_for(gdp, pd.Period("1997-08", "M")) == "NOUTPUT97Q3"
    frame = km.load_margin_frame()
    margin_m = km.to_monthly(frame["nyse_credit"].dropna())
    # The paper's example, inverted: an Aug 1995 prediction reads the
    # June 1995 margin statistics - the ratio history ends at t-2.
    hist = km.ratio_history(margin_m, pd.Period("1995-08", "M"), gdp)
    assert hist.index.max() == pd.Period("1995-06", "M")
    assert hist.index.min() == pd.Period("1983-10", "M")


def test_monthly_weights_paper_longonly():
    if not os.path.exists(km._MARGIN_CSV):
        print("SKIP weights: margin cache absent")
        return
    w = km.monthly_weights(km.KUMARMARGIN_MODE_REGISTRY["dkp_mc_longonly"]["params"])
    assert w.index.min() == pd.Period("1994-01", "M")
    assert w.index.max() == pd.Period("2014-12", "M")
    assert len(w) == 252
    assert set(w.unique()) <= {0.0, 1.0}


def test_meanvar_clipping():
    months = pd.period_range("2000-01", periods=200, freq="M")
    rng = np.random.default_rng(3)
    ex = pd.Series(rng.normal(0.005, 0.04, len(months)), index=months)
    rets = {"ex_simple": ex, "rf": pd.Series(0.001, index=months), "logex": np.log1p(ex)}
    fc = pd.DataFrame({"forecast": [10.0] * 130}, index=months[60:190])
    params = {"gamma": 3.0, "w_min": -0.5, "w_max": 1.5, "var_months": 120}
    w = km.strategy_weights(fc, rets, "meanvar", params)
    assert len(w) > 0 and w.max() <= 1.5 and w.min() >= -0.5
    assert (w == 1.5).all()  # an absurd forecast clips to the cap everywhere


def test_daily_panel_smoke():
    if not os.path.exists(km._MARGIN_CSV):
        print("SKIP panel: caches absent")
        return
    prices = km.load_price_panel()
    algo = km.KumarMargin.from_registry("dkp_mc_longonly")
    result = algo.run_daily_direct(prices)
    assert list(result.B.columns) == ["SPY", "DTB3"]
    assert np.allclose(result.B.sum(axis=1), 1.0)
    assert set(result.B["SPY"].unique()) <= {0.0, 1.0}
    equity = km.runner_equity(result)
    assert len(equity) > 1000 and np.isfinite(equity).all() and (equity > 0).all()
    assert str(equity.index.min().date()) >= "1994-01-01"
    assert str(equity.index.max().date()) <= "2014-12-31"


def main():
    test_registry_and_modes()
    test_nyse_parser_multicolumn()
    test_finra_parser()
    test_splice_to_nyse_basis()
    test_detrend_z()
    test_vintage_and_lag()
    test_monthly_weights_paper_longonly()
    test_meanvar_clipping()
    test_daily_panel_smoke()
    print("ALL TESTS PASSED")


if __name__ == "__main__":
    main()
