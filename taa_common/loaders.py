"""Shared data-loading helpers (FX-RF2, proposed_tickets row 80).

Each helper takes the file path(s) and settings as arguments. Strategy files keep
their own ensure_cache(...) calls and path constants and pass the resolved path in,
so the data contract stays visible in each strategy. Bodies are verbatim moves of
code that was identical across 3+ strategy files.
"""

import os

import pandas as pd

from data.ensure_cache import ensure_cache


def read_price_csv(path, cols):
    """Date-indexed closes from a taa_prices-style CSV, sorted, tz-naive."""
    px = pd.read_csv(path, index_col=0, parse_dates=True, usecols=["Date"] + list(cols)).sort_index()
    px.index = pd.to_datetime(px.index).tz_localize(None)
    return px


def read_french_rf(path, name=None):
    """Fama-French daily RF parquet, percent -> decimal; optionally renamed."""
    rf = pd.read_parquet(path)["RF"] / 100.0
    if name is not None:
        rf.name = name
    return rf


def spy_with_rf(prices_path, rf_path, rf_name):
    """SPY closes from a taa_prices-style CSV left-joined with French daily RF."""
    px = pd.read_csv(prices_path, index_col=0, parse_dates=True, usecols=["Date", "SPY"]).sort_index()
    rf = read_french_rf(rf_path, rf_name)
    return px.join(rf, how="left")


def main_plus_pit_panel(main_path, pit_path):
    """Main price panel overlaid with PIT-only tickers (PIT fills missing columns)."""
    main = pd.read_parquet(main_path).sort_index()
    pit = pd.read_parquet(pit_path).sort_index()
    extra = [c for c in pit.columns if c not in main.columns]
    if extra:
        return pd.concat([main, pit[extra].reindex(main.index)], axis=1)
    return main


def read_ohlc_parquet(path, missing_msg):
    """Sorted, datetime-indexed OHLC parquet; FileNotFoundError(missing_msg) if absent."""
    if not os.path.exists(path):
        raise FileNotFoundError(missing_msg)
    df = pd.read_parquet(path).sort_index()
    df.index = pd.to_datetime(df.index)
    return df


def read_panel_parquet(path):
    """Sorted parquet panel; FileNotFoundError('Missing <path>') if absent."""
    if not os.path.exists(path):
        raise FileNotFoundError(f"Missing {path}")
    return pd.read_parquet(path).sort_index()


def tb3ms_daily(fred_path, dates, lag_months=0):
    """Daily T-bill rate from FRED TB3MS (monthly, forward-filled); 0.0 on any error.

    TB3MS is a monthly AVERAGE labeled at month start and published only
    after the month ends, so the plain forward-fill accrues the
    concurrent month's average before it is knowable (a small
    lookahead). lag_months=1 shifts the monthly index one month later
    so each day accrues the most recently PUBLISHED monthly average.
    Default 0 preserves the historical behavior for existing callers.
    """
    try:
        df = pd.read_csv(fred_path, index_col=0, parse_dates=True).sort_index()
        tb = df["TB3MS"].astype(float).dropna()
        tb.index = pd.to_datetime(tb.index)
        if lag_months:
            tb.index = tb.index + pd.DateOffset(months=int(lag_months))
        daily = tb.reindex(dates, method="ffill") / 100.0 / 252.0
        return daily.fillna(0.0)
    except Exception:
        return pd.Series(0.0, index=dates)


def yf_closes(tickers, start):
    """Daily auto-adjusted closes via yfinance (in-memory only)."""
    import yfinance as yf

    tickers = sorted(set(tickers))
    dl = yf.download(tickers, start=start, auto_adjust=True, progress=False)["Close"]
    if isinstance(dl, pd.Series):
        dl = dl.to_frame(tickers[0])
    dl.columns = [str(c) for c in dl.columns]
    dl.index = pd.to_datetime(dl.index).tz_localize(None)
    return dl.sort_index()


# Dedupe #30 (2026-11-14): append to taa_common/loaders.py
# Verbatim moves of byte-identical helpers. Provenance comments only; bodies
# are unchanged from the strategy files listed.


# Byte-identical copy from strategy_sector_bcm.py, strategy_sector_dns.py,
# strategy_sector_finimize.py, strategy_sector_rbi.py.
def load_broad_prices(tickers):
    """Daily closes for broad tickers via yfinance (in-memory only)."""
    return yf_closes(tickers, start="1998-01-01")


# Byte-identical copy from strategy_divstreak.py, strategy_goldencross.py,
# strategy_qvm.py. Fixed cache paths (identical literals in every caller).
def load_stock_panel():
    return main_plus_pit_panel(ensure_cache("sp500_prices.parquet"), ensure_cache("sp500_pit_prices.parquet"))


# Byte-identical copy from strategy_jetsholiday.py, strategy_preholiday.py.
# Fixed cache path (identical literal in every caller).
def _load_holidays():
    return pd.DatetimeIndex(
        pd.read_csv(ensure_cache("nyse_scheduled_holidays.csv"), parse_dates=["date"])["date"].values
    )


# Byte-identical copy from strategy_oshaughnessy_mlv.py, strategy_weinstein.py.
# Fixed cache path (identical literal in every caller).
def load_ohlcv():
    px = pd.read_parquet(ensure_cache("sp500_ohlcv.parquet")).sort_index()
    return (px["Close"].astype(float), px["Open"].astype(float), px["Volume"].astype(float))


# Byte-identical copy from strategy_kmeansregime.py, strategy_macroregime_taa.py.
# Fixed cache paths (identical literals in every caller). The lazy
# ensure_cache import travels with the body, so the function is self-contained.
def load_kmeans_inputs():
    from data.ensure_cache import ensure_cache

    panel = pd.read_csv(ensure_cache("kmeans_fredmd.csv"), index_col=0, parse_dates=True).sort_index()
    # publication lag: signal at month-end t sees macro through t-1
    panel = panel.shift(1)
    px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True).sort_index()
    return panel, px


# Byte-identical copy from strategy_dmdualroc.py, strategy_freefincal_dmma.py.
# NOTE: distinct from data_loader.load_prices_with_fallback (different
# signature/behaviour); this is the strategy-local Yahoo-fallback variant.
def load_prices_with_fallback(tickers, csv_path="data/taa_prices.csv"):
    import yfinance as yf

    prices = pd.read_csv(csv_path, index_col=0, parse_dates=True)
    missing = [t for t in tickers if t not in prices.columns]
    if missing:
        print(f"Downloading missing tickers from Yahoo: {missing}")
        dl = yf.download(missing, start="1980-01-01", auto_adjust=True)["Close"]
        if isinstance(dl.columns, pd.MultiIndex):
            dl.columns = dl.columns.get_level_values(-1)
        for t in missing:
            prices[t] = dl[t]
        prices = prices.sort_index()
    return prices.ffill()
