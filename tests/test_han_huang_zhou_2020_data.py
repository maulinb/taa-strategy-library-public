import hashlib
import json

import numpy as np
import pandas as pd
import pytest

from research.sandbox.han_huang_zhou_2020_anomalies_enhanced import simulate_anomaly_legs
from research.sandbox.han_huang_zhou_2020_data import (
    link_compustat_to_crsp,
    load_hhz_wrds_bundle,
    paper_sample_months,
)


def _write_csv(root, name, frame):
    path = root / name
    frame.to_csv(path, index=False)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _make_bundle(root):
    daily_dates = pd.bdate_range("1962-07-02", "2017-02-28")
    delisting_date = pd.Timestamp("2000-08-15")
    daily = pd.concat(
        [
            pd.DataFrame(
                {
                    "permno": "100",
                    "date": daily_dates[daily_dates <= delisting_date],
                    "split_adjusted_close": 10.0,
                }
            ),
            pd.DataFrame(
                {
                    "permno": "200",
                    "date": daily_dates,
                    "split_adjusted_close": 20.0,
                }
            ),
        ],
        ignore_index=True,
    )

    monthly_dates = pd.date_range("1958-07-31", "2017-02-28", freq="ME")
    monthly_rows = []
    for permno, last_month, price in (
        ("100", pd.Timestamp("2000-08-31"), 10.0),
        ("200", monthly_dates[-1], 20.0),
    ):
        for date in monthly_dates[monthly_dates <= last_month]:
            is_delisting_month = permno == "100" and date == pd.Timestamp("2000-08-31")
            monthly_rows.append(
                {
                    "permno": permno,
                    "date": date,
                    "ret": 0.02 if is_delisting_month else 0.01,
                    "dlret": -0.50 if is_delisting_month else np.nan,
                    "prc": price,
                    "shrout": 1000.0,
                }
            )
    monthly = pd.DataFrame(monthly_rows)

    annual_rows = []
    for gvkey in ("000001", "000002"):
        for year in range(1961, 2016):
            annual_rows.append(
                {
                    "gvkey": gvkey,
                    "datadate": f"{year}-12-31",
                    "accepted_date": f"{year + 1}-03-31",
                    "seq": 100.0,
                    "ceq": 100.0,
                    "at": 200.0,
                    "lt": 100.0,
                    "revt": 150.0,
                    "cogs": 100.0,
                    "xsga": 10.0,
                    "xint": 2.0,
                    "capx": 5.0,
                    "csho": 10.0,
                    "ajex": 1.0,
                    "act": 80.0,
                    "che": 10.0,
                    "lct": 50.0,
                    "dlc": 5.0,
                    "dltt": 20.0,
                    "mib": 0.0,
                    "pstk": 0.0,
                    "pstkl": 0.0,
                    "pstkrv": 0.0,
                    "itcb": 0.0,
                    "txdb": 0.0,
                }
            )
    annual = pd.DataFrame(annual_rows)
    links = pd.DataFrame(
        {
            "gvkey": ["000001", "000002"],
            "lpermno": ["100", "200"],
            "linkdt": ["1950-01-01", "1950-01-01"],
            "linkenddt": [None, None],
            "linktype": ["LC", "LC"],
            "linkprim": ["P", "P"],
        }
    )
    delistings = pd.DataFrame({"permno": ["100"], "dlstdt": [delisting_date], "dlstcd": [500]})

    manifest = {
        "paper_id": "SSRN 2624650",
        "source": "synthetic test fixture",
        "source_vintage": "synthetic-only",
        "extracted_at": "2026-12-02T00:00:00Z",
        "sample_start": "1963-07-01",
        "sample_end": "2016-12-31",
        "daily_prices": {
            "file": "daily.csv",
            "sha256": _write_csv(root, "daily.csv", daily),
            "price_field": "split_adjusted_close",
            "price_adjustment_note": "Synthetic fixture values are already split-adjusted.",
        },
        "monthly_crsp": {
            "file": "monthly.csv",
            "sha256": _write_csv(root, "monthly.csv", monthly),
        },
        "annual_fundamentals": {
            "file": "annual.csv",
            "sha256": _write_csv(root, "annual.csv", annual),
            "availability_date_field": "accepted_date",
            "gross_profit_formula": "revt - cogs",
        },
        "ccm_links": {
            "file": "links.csv",
            "sha256": _write_csv(root, "links.csv", links),
            "link_date_field": "datadate",
            "linkdt_inclusive": True,
            "linkenddt_inclusive": True,
            "open_start_policy": "unbounded",
            "open_end_policy": "unbounded",
            "accepted_linktypes": ["LC"],
            "accepted_linkprim": ["P"],
        },
        "delistings": {
            "file": "delistings.csv",
            "sha256": _write_csv(root, "delistings.csv", delistings),
            "delist_date_field": "dlstdt",
            "delist_code_field": "dlstcd",
            "delisting_return_policy": "compound_ret_dlret_when_both; otherwise_use_available_component",
            "cash_policy": "delisting_month_total_return_then_cash_from_next_month",
            "cash_policy_status": "explicit reconstruction convention; not specified in the SSRN draft",
        },
    }
    (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return manifest


def _link_config():
    return {
        "link_date_field": "datadate",
        "linkdt_inclusive": True,
        "linkenddt_inclusive": True,
        "open_start_policy": "unbounded",
        "open_end_policy": "unbounded",
        "accepted_linktypes": ["LC"],
        "accepted_linkprim": ["P"],
    }


def test_bundle_loader_validates_provenance_warmup_and_exact_sample(tmp_path):
    _make_bundle(tmp_path)
    bundle = load_hhz_wrds_bundle(tmp_path)

    assert bundle["manifest"]["paper_id"] == "SSRN 2624650"
    assert bundle["sample_months"].equals(paper_sample_months())
    assert bundle["sample_months"][0] == pd.Timestamp("1963-07-31")
    assert bundle["sample_months"][-1] == pd.Timestamp("2016-12-31")
    assert len(bundle["sample_months"]) == 642
    assert len(bundle["daily_prices"].index[bundle["daily_prices"].index <= bundle["sample_months"][0]]) >= 200
    assert bundle["daily_prices"].index.max().to_period("M") == pd.Period("2016-12", freq="M")
    assert bundle["monthly_returns"].index[-1] == pd.Timestamp("2016-12-31")
    assert bundle["monthly_crsp"]["date"].max().to_period("M") == pd.Period("2016-12", freq="M")
    assert len(bundle["monthly_returns"].index[bundle["monthly_returns"].index < bundle["sample_months"][0]]) >= 60
    assert set(bundle["annual_fundamentals"]["permno"]) == {"100", "200"}
    assert np.allclose(bundle["annual_fundamentals"]["gp"], 50.0)
    assert not bundle["december_market_equity"].empty
    assert not bundle["june_prices"].empty
    assert not bundle["monthly_crsp"].empty
    assert bundle["delisting_events"].loc[0, "permno"] == "100"
    assert bundle["delisting_events"].loc[0, "delisting_month"] == pd.Timestamp("2000-08-31")


def test_bundle_loader_rejects_sample_window_drift(tmp_path):
    manifest = _make_bundle(tmp_path)
    manifest["sample_start"] = "1963-08-01"
    (tmp_path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(ValueError, match="sample_start"):
        load_hhz_wrds_bundle(tmp_path)


def test_ccm_link_dates_are_manifest_controlled_and_overlaps_fail_closed():
    annual = pd.DataFrame({"gvkey": ["000001"], "datadate": ["2000-12-31"], "accepted_date": ["2001-03-31"]})
    links = pd.DataFrame(
        {
            "gvkey": ["000001"],
            "lpermno": ["100"],
            "linkdt": ["2000-01-01"],
            "linkenddt": ["2000-12-31"],
            "linktype": ["LC"],
            "linkprim": ["P"],
        }
    )
    linked = link_compustat_to_crsp(annual, links, _link_config())
    assert linked.loc[0, "permno"] == "100"

    after_start = links.copy()
    after_start.loc[0, "linkdt"] = "2001-01-01"
    with pytest.raises(ValueError, match="unmatched"):
        link_compustat_to_crsp(annual, after_start, _link_config())

    absent_gvkey = annual.assign(gvkey="999999")
    with pytest.raises(ValueError, match="unmatched|PERMNO"):
        link_compustat_to_crsp(absent_gvkey, links, _link_config())

    overlapping = pd.concat([links, links.assign(lpermno="101")], ignore_index=True)
    with pytest.raises(ValueError, match="overlapping"):
        link_compustat_to_crsp(annual, overlapping, _link_config())


def test_bundle_loader_rejects_delisting_without_valid_total_return(tmp_path):
    manifest = _make_bundle(tmp_path)
    monthly = pd.read_csv(tmp_path / "monthly.csv", dtype={"permno": "string"})
    row = (monthly["permno"] == "100") & (monthly["date"] == "2000-08-31")
    monthly.loc[row, ["ret", "dlret"]] = np.nan
    manifest["monthly_crsp"]["sha256"] = _write_csv(tmp_path, "monthly.csv", monthly)
    (tmp_path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(ValueError, match="valid RET/DLRET"):
        load_hhz_wrds_bundle(tmp_path)


def test_delisting_proceeds_earn_cash_only_from_the_following_month():
    months = pd.date_range("2000-07-31", periods=3, freq="ME")
    membership = pd.DataFrame(
        [
            {"formation_year": 2000, "permno": "1", "anomaly": "BM", "leg": "long"},
            {"formation_year": 2000, "permno": "2", "anomaly": "BM", "leg": "short"},
        ]
    )
    returns = pd.DataFrame(
        {"1": [0.10, 0.20, np.nan], "2": [0.0, 0.0, 0.0]},
        index=months,
    )
    cash = pd.Series([0.0, 0.0, 0.01], index=months)
    events = pd.DataFrame({"permno": ["1"], "delisting_month": ["2000-08-31"]})

    result = simulate_anomaly_legs(
        membership,
        returns,
        cash,
        delisting_events=events,
    )

    assert np.isclose(result.loc["2000-09-30", "BM_long"], 0.01)
    assert np.isclose(result.loc["2000-09-30", "BM_spread"], 0.01)


def test_delisted_holding_cannot_reenter_at_next_annual_formation():
    months = pd.date_range("2000-07-31", "2001-07-31", freq="ME")
    stock_one = [0.0] * len(months)
    stock_one[1] = 0.0
    stock_one[2:] = [np.nan] * (len(months) - 2)
    returns = pd.DataFrame({"1": stock_one, "2": [0.0] * len(months)}, index=months)
    membership = pd.DataFrame(
        [{"formation_year": year, "permno": "1", "anomaly": "BM", "leg": "long"} for year in (2000, 2001)]
        + [{"formation_year": year, "permno": "2", "anomaly": "BM", "leg": "short"} for year in (2000, 2001)]
    )
    events = pd.DataFrame({"permno": ["1"], "delisting_month": ["2000-08-31"]})
    cash = pd.Series(0.0, index=months)

    with pytest.raises(ValueError, match="delisted PERMNO"):
        simulate_anomaly_legs(membership, returns, cash, delisting_events=events)


def test_simulator_still_fails_closed_when_delisting_month_return_is_missing():
    months = pd.date_range("2000-07-31", periods=3, freq="ME")
    membership = pd.DataFrame(
        [
            {"formation_year": 2000, "permno": "1", "anomaly": "BM", "leg": "long"},
            {"formation_year": 2000, "permno": "2", "anomaly": "BM", "leg": "short"},
        ]
    )
    returns = pd.DataFrame(
        {"1": [0.10, np.nan, np.nan], "2": [0.0, 0.0, 0.0]},
        index=months,
    )
    events = pd.DataFrame({"permno": ["1"], "delisting_month": ["2000-08-31"]})

    with pytest.raises(ValueError, match="missing/invalid held-stock return"):
        simulate_anomaly_legs(
            membership,
            returns,
            pd.Series(0.0, index=months),
            delisting_events=events,
        )
