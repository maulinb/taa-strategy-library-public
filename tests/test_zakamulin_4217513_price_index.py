import io
import zipfile

import numpy as np
import pandas as pd

from data.pull_zakamulin_4217513_price_index import (
    build_composite_price_index,
    parse_schwert_price_returns,
)


def test_schwert_parser_extracts_only_1835_to_1870_capital_returns():
    rows = []
    for date in pd.date_range("1835-01-31", "1870-12-31", freq="ME"):
        yyyymm = int(date.strftime("%Y%m"))
        rows.append(f"{yyyymm:06d}{0.01:12.8f}{0.009:12.8f}{0.001:12.8f}{0.008:12.8f}")
    payload = io.BytesIO()
    with zipfile.ZipFile(payload, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("stkdatm.dat", "\n".join(rows))
    parsed = parse_schwert_price_returns(payload.getvalue())
    assert len(parsed) == 432
    assert parsed.index[0] == pd.Timestamp("1835-01-31")
    assert parsed.index[-1] == pd.Timestamp("1870-12-31")
    assert np.allclose(parsed.to_numpy(), 0.008)


def test_composite_price_index_splices_all_sources_without_duplicate_months():
    schwert_dates = pd.date_range("1835-01-31", "1870-12-31", freq="ME")
    nber_dates = pd.date_range("1871-01-31", "1956-12-31", freq="ME")
    shiller_dates = pd.date_range("1957-01-31", "1997-05-31", freq="ME")
    schwert = pd.Series(np.full(len(schwert_dates), 0.005), index=schwert_dates)
    nber = pd.Series(100.0 * np.exp(np.arange(len(nber_dates)) * 0.001), index=nber_dates)
    shiller = pd.Series(1000.0 * np.exp(np.arange(len(shiller_dates)) * 0.001), index=shiller_dates)
    result = build_composite_price_index(schwert, nber, shiller)
    expected = pd.date_range("1835-01-31", "1997-05-31", freq="ME")
    assert result.index.equals(expected)
    assert not result.index.has_duplicates
    assert result["price_index"].gt(0.0).all()
    assert np.isfinite(result["price_index"]).all()
    # The source splice must not introduce an artificial discontinuity.
    monthly_returns = result["price_index"].pct_change()
    assert abs(monthly_returns.loc["1871-01-31"]) < 0.02
    assert abs(monthly_returns.loc["1957-01-31"]) < 0.02
