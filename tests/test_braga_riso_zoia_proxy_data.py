import numpy as np
import pandas as pd
import pytest

from research.sandbox.braga_riso_zoia_proxy_data import (
    build_eur_proxy_returns,
    usd_adjusted_prices_to_eur,
)


def test_usd_per_eur_conversion_divides_usd_asset_value_by_fx():
    dates = pd.date_range("2024-01-01", periods=3, freq="D")
    usd_prices = pd.DataFrame({"SPY": [100.0, 110.0, 110.0]}, index=dates)
    eurusd = pd.Series([1.0, 1.1, 1.0], index=dates)
    eur_prices = usd_adjusted_prices_to_eur(usd_prices, eurusd)
    np.testing.assert_allclose(eur_prices["SPY"], [100.0, 100.0, 110.0])
    returns = eur_prices.pct_change(fill_method=None).dropna()
    np.testing.assert_allclose(returns["SPY"], [0.0, 0.1], atol=1e-12)


def test_monthly_and_weekly_proxy_returns_are_common_date_complete():
    # Business-day observations make March 29 the final synthetic trading
    # observation in March, rather than adding weekend rows after it.
    dates = pd.bdate_range("2024-01-01", "2024-04-30")
    prices = pd.DataFrame(
        {
            "SPY": np.linspace(100, 120, len(dates)),
            "EWU": np.linspace(100, 105, len(dates)),
        },
        index=dates,
    )
    fx = pd.Series(1.1, index=dates)
    prices.loc[pd.Timestamp("2024-03-29"), "EWU"] = np.nan
    monthly = build_eur_proxy_returns(prices, fx, "monthly")
    weekly = build_eur_proxy_returns(prices, fx, "weekly")
    assert monthly.index.is_monotonic_increasing
    assert weekly.index.is_monotonic_increasing
    assert monthly.notna().all().all()
    assert weekly.notna().all().all()
    # A missing Friday observation invalidates that week and the next return;
    # no implicit carry-forward or multi-week bridging is permitted.
    assert pd.Timestamp("2024-03-29") not in weekly.index
    assert pd.Timestamp("2024-04-05") not in weekly.index
    assert pd.Timestamp("2024-03-31") not in monthly.index
    assert pd.Timestamp("2024-04-30") not in monthly.index
    assert monthly.shape[1] == 2 and weekly.shape[1] == 2


def test_proxy_builder_rejects_unknown_frequency_and_bad_fx():
    dates = pd.date_range("2024-01-01", periods=2, freq="D")
    prices = pd.DataFrame({"SPY": [100.0, 101.0]}, index=dates)
    fx = pd.Series([1.1, 1.2], index=dates)
    with pytest.raises(ValueError):
        build_eur_proxy_returns(prices, fx, "daily")
    with pytest.raises(ValueError):
        usd_adjusted_prices_to_eur(prices, pd.Series([1.1, 0.0], index=dates))
