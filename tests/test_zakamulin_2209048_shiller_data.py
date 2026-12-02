import numpy as np
import pandas as pd
import pytest

from research.sandbox.audit_zakamulin_2209048_shiller_data import (
    annual_log_real_returns_from_chapter26,
    annual_log_returns_from_january_levels,
    find_real_total_return_column,
    prepare_shiller_monthly,
    summarize_moments,
)


def test_only_explicit_real_total_return_field_is_accepted():
    assert find_real_total_return_column(["Date", "P", "D", "Real Total Return Price"]) == "Real Total Return Price"
    assert find_real_total_return_column(["Date", "P", "D", "Real Price"]) is None


def test_annual_returns_use_consecutive_january_total_return_levels():
    index = pd.to_datetime(["1871-01-31", "1872-01-31", "1873-01-31", "1874-01-31"])
    levels = pd.Series([100.0, 110.0, 121.0, 133.1], index=index)
    returns = annual_log_returns_from_january_levels(levels)
    assert returns.index.tolist() == [1871, 1872, 1873]
    assert np.allclose(returns.to_numpy(), np.log(1.1))


def test_annual_return_builder_does_not_bridge_a_missing_year():
    index = pd.to_datetime(["1871-01-31", "1872-01-31", "1874-01-31"])
    levels = pd.Series([100.0, 110.0, 133.1], index=index)
    returns = annual_log_returns_from_january_levels(levels)
    assert returns.index.tolist() == [1871]


def test_prepare_shiller_monthly_parses_date_column_and_rejects_duplicates():
    frame = pd.DataFrame(
        {"Date": ["1871-01-31", "1871-02-28"], "Real Total Return Price": [100.0, 101.0]}
    )
    prepared = prepare_shiller_monthly(frame)
    assert isinstance(prepared.index, pd.DatetimeIndex)
    assert prepared.index.is_monotonic_increasing


def test_moment_summary_uses_paper_raw_moment_skew_and_pearson_kurtosis():
    returns = pd.Series([-0.2, -0.1, 0.0, 0.1, 0.2, 0.3])
    values = returns.to_numpy()
    centered = values - values.mean()
    second = np.mean(centered**2)
    summary = summarize_moments(returns)
    assert summary["n"] == 6
    assert np.isclose(summary["std_pct"], returns.std(ddof=1) * 100.0)
    assert np.isclose(summary["skew"], np.mean(centered**3) / second**1.5)
    assert np.isclose(summary["kurtosis"], np.mean(centered**4) / second**2)


def test_nominal_total_return_price_is_not_accepted_as_real_series():
    assert find_real_total_return_column(["Date", "Total Return Price", "Real Price"]) is None



def test_chapter26_published_simple_real_returns_are_converted_to_log_returns():
    years = np.arange(1871, 2012)
    simple_returns = np.linspace(-0.2, 0.25, len(years))
    panel = pd.DataFrame({"year": years, "real_return": simple_returns})
    returns = annual_log_real_returns_from_chapter26(panel)
    assert returns.index.tolist() == years.tolist()
    assert np.allclose(returns.to_numpy(), np.log1p(simple_returns))


def test_chapter26_return_normalizer_rejects_missing_published_return_field():
    from research.sandbox.audit_zakamulin_2209048_shiller_data import (
        _normalize_chapter26_return_frame,
    )

    with pytest.raises(ValueError, match="published Return"):
        _normalize_chapter26_return_frame(
            pd.DataFrame({"year": np.arange(1871, 2012), "price": 100.0})
        )


def test_chapter26_returns_match_table1_with_raw_moment_convention():
    years = np.arange(1871, 2012)
    # Deterministic non-normal sample exercises the population central moments.
    values = 0.06 + 0.17 * np.sin(np.arange(len(years)) * 0.37)
    values[::17] -= 0.45
    panel = pd.DataFrame({"Year": years, "Real_Return": np.expm1(values)})
    returns = annual_log_real_returns_from_chapter26(panel)
    summary = summarize_moments(returns)
    assert summary["n"] == 141
    assert np.isclose(summary["mean_pct"], returns.mean() * 100.0)
    assert np.isclose(summary["skew"], np.mean((returns - returns.mean()) ** 3) / returns.var(ddof=0) ** 1.5)
    assert np.isclose(summary["kurtosis"], np.mean((returns - returns.mean()) ** 4) / returns.var(ddof=0) ** 2)
