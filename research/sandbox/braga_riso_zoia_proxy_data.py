"""Exploratory EUR ETF proxy-panel utilities for Braga-Riso-Zoia (2026).

Convert USD-denominated dividend-adjusted ETF price levels into EUR before
computing returns. These utilities do not equate ETF proxies with MSCI
net/gross total-return indices and do not download market data.
"""
from __future__ import annotations

import pandas as pd

# Approximate regional proxies; not constituent-equivalent MSCI index series.
ETF_PROXY_TICKERS = {
    "MSCI_EMU": "EZU",
    "MSCI_UK": "EWU",
    "MSCI_USA": "SPY",
    "MSCI_CANADA": "EWC",
    "MSCI_JAPAN": "EWJ",
    "MSCI_PACIFIC_EX_JAPAN": "EPP",
    "MSCI_EM": "EEM",
}
FX_TICKER = "EURUSD=X"  # USD per EUR


def usd_adjusted_prices_to_eur(
    usd_adjusted_prices: pd.DataFrame,
    eurusd_usd_per_eur: pd.Series,
) -> pd.DataFrame:
    """Convert USD adjusted-price levels into EUR using USD per EUR.

    EUR value = USD adjusted price / (USD per EUR). No forward fill is used:
    observations without a same-date FX quote remain missing.
    """
    if not isinstance(usd_adjusted_prices, pd.DataFrame) or usd_adjusted_prices.empty:
        raise ValueError("usd_adjusted_prices must be a non-empty DataFrame")
    if not isinstance(eurusd_usd_per_eur, pd.Series) or eurusd_usd_per_eur.empty:
        raise ValueError("eurusd_usd_per_eur must be a non-empty Series")
    prices = usd_adjusted_prices.copy()
    fx = eurusd_usd_per_eur.copy()
    prices.index = pd.to_datetime(prices.index).tz_localize(None)
    fx.index = pd.to_datetime(fx.index).tz_localize(None)
    if prices.index.has_duplicates or fx.index.has_duplicates:
        raise ValueError("price and FX indices must be unique")
    fx = fx.reindex(prices.index)
    if (fx.dropna() <= 0).any():
        raise ValueError("FX levels must be positive")
    if (prices.stack().dropna() <= 0).any():
        raise ValueError("adjusted prices must be positive")
    return prices.div(fx, axis=0)


def build_eur_proxy_returns(
    usd_adjusted_prices: pd.DataFrame,
    eurusd_usd_per_eur: pd.Series,
    frequency: str = "monthly",
) -> pd.DataFrame:
    """Create common-date EUR returns from adjusted USD ETF price levels.

    Monthly samples month-end; weekly samples Friday week-end. Returns are
    retained only when every proxy has a valid observation. This strict
    complete-case panel avoids silently filling holiday or inception gaps.
    """
    if frequency not in {"monthly", "weekly"}:
        raise ValueError("frequency must be 'monthly' or 'weekly'")
    eur_prices = usd_adjusted_prices_to_eur(
        usd_adjusted_prices, eurusd_usd_per_eur
    )
    rule = "ME" if frequency == "monthly" else "W-FRI"
    sampled = eur_prices.resample(rule).apply(lambda column: column.iloc[-1])
    returns = sampled.pct_change(fill_method=None)
    return returns.dropna(how="any")
