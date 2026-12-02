import numpy as np
import pandas as pd
import pytest

from research.sandbox.build_zakamulin_2209048_data import (
    annual_january_predictors,
    build_annual_panel,
)


def _monthly_fixture():
    dates = []
    rows = []
    total_return_level = 100.0
    for year in range(1871, 2013):
        annual_log_return = 0.05 + 0.001 * np.sin(year - 1871)
        dates.extend(
            [
                pd.Timestamp(year, 1, 31),
                pd.Timestamp(year, 6, 30),
            ]
        )
        rows.extend(
            [
                {
                    "P": 100.0 + year - 1871,
                    "D": 2.0 + (year - 1871) / 100.0,
                    "CAPE": np.nan if year < 1881 else 15.0 + (year - 1881) / 100.0,
                    "Rate": 4.0 + (year - 1871) / 100.0,
                    "Real Total Return Price": total_return_level,
                },
                {
                    "P": 9999.0,
                    "D": 1.0,
                    "CAPE": 99.0,
                    "Rate": 99.0,
                    "Real Total Return Price": 9999.0,
                },
            ]
        )
        total_return_level *= np.exp(annual_log_return)
    return pd.DataFrame(rows, index=pd.DatetimeIndex(dates)).sort_index()


def _chapter26_fixture():
    years = np.arange(1871, 2013)
    return pd.DataFrame(
        {
            "Year": years,
            "Real_Return": np.expm1(0.05 + 0.001 * np.sin(np.arange(len(years)))),
        }
    )


def test_annual_predictors_use_january_values_not_other_months():
    monthly = _monthly_fixture()
    panel = annual_january_predictors(monthly)
    assert panel.index.min() == 1871
    assert panel.index.max() == 2012
    assert panel.loc[1900, "price_january"] == 129.0
    assert panel.loc[1900, "cape_january"] == pytest.approx(15.19)
    assert panel.loc[1900, "log_lty"] == pytest.approx(np.log(4.29))
    assert panel.loc[1900, "pd_ratio_january"] == pytest.approx(129.0 / 2.29)


def test_annual_predictors_preserve_missing_cape_and_never_fill_forward():
    panel = annual_january_predictors(_monthly_fixture())
    assert panel.loc[1871:1880, "log_pe10"].isna().all()
    assert panel.loc[1881, "log_pe10"] == pytest.approx(np.log(15.0))
    assert panel.loc[1882, "log_pe10"] == pytest.approx(np.log(15.01))
    # The Chapter 26 return row is labeled by the start year of its Jan-to-Jan
    # interval, so its predictor is the January observation in the same year.
    assert panel.loc[1881, "cape_january"] == pytest.approx(15.0)
    assert panel.loc[1881, "log_pe10"] == pytest.approx(np.log(15.0))
    assert panel.loc[1880, "log_pe10"] != panel.loc[1881, "log_pe10"]


def test_annual_predictor_builder_rejects_duplicate_january_observations():
    monthly = _monthly_fixture()
    duplicate = monthly.loc[[pd.Timestamp("1900-01-31")]]
    monthly = pd.concat([monthly, duplicate]).sort_index()
    with pytest.raises(ValueError, match="More than one January"):
        annual_january_predictors(monthly)


def test_annual_panel_uses_chapter26_log_returns_and_exact_paper_window():
    panel = build_annual_panel(_monthly_fixture(), _chapter26_fixture())
    assert len(panel) == 141
    assert panel.index.min() == 1871
    assert panel.index.max() == 2011
    expected = np.log1p(_chapter26_fixture().set_index("Year").loc[1871:2011, "Real_Return"])
    assert np.allclose(panel["annual_log_real_total_return"], expected.to_numpy())
    assert np.allclose(
        panel["monthly_index_log_return_start_year"],
        panel["annual_log_real_total_return"],
    )
    assert panel.loc[1871:1880, "log_pe10"].isna().all()


def test_annual_panel_fails_closed_when_predictor_fields_are_missing():
    monthly = _monthly_fixture().drop(columns=["Rate"])
    with pytest.raises(ValueError, match="missing required columns"):
        annual_january_predictors(monthly)
