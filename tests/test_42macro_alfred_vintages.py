"""Point-in-time reconstruction tests for the 42 Macro ALFRED macro proxy."""

import json

import numpy as np
import pandas as pd

from data.pull_42macro_alfred_vintages import (
    build_asof_macro_panel,
    conservative_month_end_asof_dates,
    parse_observations,
)


def _vintage_fixture():
    rows = []
    gdp_dates = pd.date_range("2017-01-01", "2019-04-01", freq="QS")
    cpi_dates = pd.date_range("2017-01-01", "2019-06-01", freq="MS")
    for series_id, dates, base, slope, revised_date, first_release in (
        ("GDPC1", gdp_dates, 18000.0, 150.0, pd.Timestamp("2019-04-01"), "2019-07-26"),
        ("CPIAUCSL", cpi_dates, 240.0, 0.8, pd.Timestamp("2019-06-01"), "2019-07-15"),
    ):
        for i, date in enumerate(dates):
            value = base + slope * i + 0.025 * i * i
            if date == revised_date:
                rows.extend(
                    [
                        {
                            "series_id": series_id,
                            "observation_date": date,
                            "value": value,
                            "realtime_start": first_release,
                            "realtime_end": "2019-08-14",
                        },
                        {
                            "series_id": series_id,
                            "observation_date": date,
                            "value": value * 1.02,
                            "realtime_start": "2019-08-15",
                            "realtime_end": "9999-12-31",
                        },
                    ]
                )
            else:
                rows.append(
                    {
                        "series_id": series_id,
                        "observation_date": date,
                        "value": value,
                        "realtime_start": "2017-05-01",
                        "realtime_end": "9999-12-31",
                    }
                )
    return pd.DataFrame(rows)


def test_parse_observations_keeps_real_time_period_and_skips_missing():
    payload = json.dumps(
        {
            "observations": [
                {
                    "date": "2020-01-01",
                    "value": "100.5",
                    "realtime_start": "2020-02-14",
                    "realtime_end": "2020-03-15",
                },
                {
                    "date": "2020-02-01",
                    "value": ".",
                    "realtime_start": "2020-03-15",
                    "realtime_end": "9999-12-31",
                },
            ]
        }
    )
    frame = parse_observations(payload, "GDPC1")
    assert len(frame) == 1
    assert frame.loc[0, "series_id"] == "GDPC1"
    assert frame.loc[0, "value"] == 100.5
    assert frame.loc[0, "realtime_start"] == "2020-02-14"


def test_asof_panel_never_uses_not_yet_released_observations():
    panel = build_asof_macro_panel(
        _vintage_fixture(),
        pd.to_datetime(["2019-06-30", "2019-07-31", "2019-08-31"]),
    )
    assert panel.loc["2019-06-30", "activity_observation_date"] == pd.Timestamp("2019-01-01")
    assert panel.loc["2019-07-31", "activity_observation_date"] == pd.Timestamp("2019-04-01")
    assert panel.loc["2019-08-31", "activity_observation_date"] == pd.Timestamp("2019-04-01")
    assert panel.loc["2019-06-30", "inflation_observation_date"] == pd.Timestamp("2019-05-01")
    assert panel.loc["2019-07-31", "inflation_observation_date"] == pd.Timestamp("2019-06-01")
    assert panel.loc["2019-06-30", "regime"] in {
        "GOLDILOCKS", "REFLATION", "INFLATION", "DEFLATION"
    }


def test_asof_panel_uses_the_revision_only_after_its_vintage_date():
    panel = build_asof_macro_panel(
        _vintage_fixture(),
        pd.to_datetime(["2019-07-31", "2019-08-31"]),
    )
    before = panel.loc["2019-07-31", "activity_yoy"]
    after = panel.loc["2019-08-31", "activity_yoy"]
    assert np.isfinite(before)
    assert np.isfinite(after)
    assert after != before


def test_month_end_close_excludes_same_day_alfred_revisions():
    vintages = _vintage_fixture()
    latest_cpi = vintages.loc[
        (vintages["series_id"] == "CPIAUCSL")
        & (vintages["observation_date"] == pd.Timestamp("2019-06-01"))
    ].iloc[-1].copy()
    vintages.loc[
        (vintages["series_id"] == "CPIAUCSL")
        & (vintages["observation_date"] == pd.Timestamp("2019-06-01"))
        & (vintages["realtime_start"] == "2019-07-15"),
        "realtime_end",
    ] = "2019-07-30"
    latest_cpi["value"] = float(latest_cpi["value"]) * 1.05
    latest_cpi["realtime_start"] = "2019-07-31"
    latest_cpi["realtime_end"] = "2019-08-14"
    vintages = pd.concat([vintages, latest_cpi.to_frame().T], ignore_index=True)

    decision_date = pd.to_datetime(["2019-07-31"])
    safe_asof = conservative_month_end_asof_dates(decision_date)
    assert safe_asof[0] == pd.Timestamp("2019-07-30")

    safe_panel = build_asof_macro_panel(vintages, safe_asof)
    same_day_panel = build_asof_macro_panel(vintages, decision_date)
    assert safe_panel.iloc[0]["headline_cpi_yoy"] != same_day_panel.iloc[0]["headline_cpi_yoy"]
