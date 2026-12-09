import io
import zipfile

import numpy as np
import pandas as pd

from data.pull_historical_us_rf import build_historical_rf
from data.pull_schwert_monthly import parse_schwert_monthly_archive


def make_schwert_zip():
    rows = []
    dates = pd.date_range("1857-01-31", "1925-12-31", freq="ME")
    missing_dates = set(pd.date_range("1914-08-31", "1914-11-30", freq="ME"))
    for date in dates:
        yyyymm = date.strftime("%Y%m")
        rows.append(
            f"{yyyymm:>6}"
            f"{(float('nan') if date in missing_dates else 0.01):12.8f}"
            f"{0.005:12.8f}"
            f"{0.002:12.8f}"
            f"{0.006:12.8f}"
        )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("stkdatm.dat", "\n".join(rows))
    return buffer.getvalue()


def test_schwert_fixed_width_parser_extracts_exact_1857_to_1925_sample():
    frame = parse_schwert_monthly_archive(make_schwert_zip())
    assert frame.shape == (828, 4)
    assert frame.index[0] == pd.Timestamp("1857-01-31")
    assert frame.index[-1] == pd.Timestamp("1925-12-31")
    assert np.isclose(frame["market_return"].iloc[0], 0.01)
    expected_missing = pd.date_range("1914-08-31", "1914-11-30", freq="ME")
    assert frame.index[frame["market_return"].isna()].equals(expected_missing)


def test_historical_rf_uses_paper_regression_and_observed_treasury_rates(monkeypatch):
    cp_index = pd.date_range("1857-01-31", "1919-12-31", freq="ME")
    middle_index = pd.date_range("1920-01-31", "1933-12-31", freq="ME")
    post_index = pd.date_range("1934-01-31", "2020-12-31", freq="ME")
    series = {
        "commercial_paper": pd.Series(5.0, index=cp_index),
        "treasury_1920_1933": pd.Series(4.0, index=middle_index),
        "treasury_1934_onward": pd.Series(3.0, index=post_index),
    }

    def fake_loader(series_id, column):
        key = {
            "M13002US35620M156NNBR": "commercial_paper",
            "M1329AUSM193NNBR": "treasury_1920_1933",
            "TB3MS": "treasury_1934_onward",
        }[series_id]
        return series[key].rename(column)

    monkeypatch.setattr("data.pull_historical_us_rf.load_fred_series", fake_loader)
    frame = build_historical_rf()
    assert len(frame) == 1968
    assert np.isclose(
        frame.loc[pd.Timestamp("1875-01-31"), "risk_free_return"],
        (-0.00039 + 0.9156 * 0.05) / 12.0,
    )
    assert np.isclose(frame.loc[pd.Timestamp("1920-01-31"), "risk_free_return"], 0.04 / 12.0)
    assert np.isclose(frame.loc[pd.Timestamp("1934-01-31"), "risk_free_return"], 0.03 / 12.0)
    assert frame["source"].notna().all()
    assert frame["risk_free_return"].notna().all()
