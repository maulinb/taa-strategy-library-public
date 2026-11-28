"""Shared data-loading helpers (FX-RF2, proposed_tickets row 80).

Each helper takes the file path(s) and settings as arguments. Strategy files keep
their own ensure_cache(...) calls and path constants and pass the resolved path in,
so the data contract stays visible in each strategy. Bodies are verbatim moves of
code that was identical across 3+ strategy files.
"""

import os

import pandas as pd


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


def tb3ms_daily(fred_path, dates):
    """Daily T-bill rate from FRED TB3MS (monthly, forward-filled); 0.0 on any error."""
    try:
        df = pd.read_csv(fred_path, index_col=0, parse_dates=True).sort_index()
        tb = df["TB3MS"].astype(float).dropna()
        tb.index = pd.to_datetime(tb.index)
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
