"""Download exploratory US-listed ETF proxies and build EUR return panels.

This is not an exact replication of the MSCI EUR total-return universe.
Yahoo Finance adjusted prices are used as an approximate distribution-adjusted
proxy; provider history, ETF inception, tracking error, tax treatment and fees
differ from MSCI gross/net total-return indices.

Usage: python3 data/pull_braga_riso_zoia_proxy.py [--start 2002-07-01] [--force]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from research.sandbox.braga_riso_zoia_proxy_data import (  # noqa: E402
    ETF_PROXY_TICKERS, FX_TICKER, build_eur_proxy_returns,
)

DATA = ROOT / "data"
PRICE_CACHE = DATA / "braga_riso_zoia_proxy_usd_adjusted.parquet"
FX_CACHE = DATA / "braga_riso_zoia_proxy_eurusd.parquet"
MONTHLY_CACHE = DATA / "braga_riso_zoia_proxy_eur_monthly.parquet"
WEEKLY_CACHE = DATA / "braga_riso_zoia_proxy_eur_weekly.parquet"


def _adjusted_close(raw: pd.DataFrame, tickers: list[str]) -> pd.DataFrame:
    """Extract auto-adjusted Close columns across yfinance column layouts."""
    if raw.empty:
        raise RuntimeError("Yahoo Finance returned no observations")
    if isinstance(raw.columns, pd.MultiIndex):
        if "Close" in raw.columns.get_level_values(0):
            close = raw["Close"]
        elif "Close" in raw.columns.get_level_values(1):
            close = raw.xs("Close", axis=1, level=1)
        else:
            raise RuntimeError("Yahoo Finance response has no Close field")
    else:
        if "Close" not in raw.columns:
            raise RuntimeError("Yahoo Finance response has no Close field")
        close = raw[["Close"]].rename(columns={"Close": tickers[0]})
    if isinstance(close, pd.Series):
        close = close.to_frame(name=tickers[0])
    missing = set(tickers) - set(close.columns)
    if missing:
        raise RuntimeError(f"Yahoo Finance response missing tickers: {sorted(missing)}")
    close = close.loc[:, tickers].copy()
    close.index = pd.DatetimeIndex(close.index).tz_localize(None)
    return close.sort_index()


def download_and_build(start: str = "2002-07-01", force: bool = False) -> dict[str, pd.DataFrame]:
    """Download adjusted USD prices and EURUSD, then persist EUR return panels."""
    if not force and all(p.exists() for p in (PRICE_CACHE, FX_CACHE, MONTHLY_CACHE, WEEKLY_CACHE)):
        return {
            "prices": pd.read_parquet(PRICE_CACHE),
            "fx": pd.read_parquet(FX_CACHE).iloc[:, 0],
            "monthly": pd.read_parquet(MONTHLY_CACHE),
            "weekly": pd.read_parquet(WEEKLY_CACHE),
        }
    end = (pd.Timestamp.utcnow().normalize() + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    tickers = list(ETF_PROXY_TICKERS.values())
    raw = yf.download(
        tickers, start=start, end=end, auto_adjust=True, actions=False,
        progress=False, group_by="column", threads=False,
    )
    prices = _adjusted_close(raw, tickers)
    fx_raw = yf.download(
        FX_TICKER, start=start, end=end, auto_adjust=True, actions=False,
        progress=False, threads=False,
    )
    fx_frame = _adjusted_close(fx_raw, [FX_TICKER])
    fx = fx_frame[FX_TICKER].rename("USD_per_EUR")
    monthly = build_eur_proxy_returns(prices, fx, "monthly")
    weekly = build_eur_proxy_returns(prices, fx, "weekly")
    DATA.mkdir(parents=True, exist_ok=True)
    prices.to_parquet(PRICE_CACHE)
    fx.to_frame().to_parquet(FX_CACHE)
    monthly.to_parquet(MONTHLY_CACHE)
    weekly.to_parquet(WEEKLY_CACHE)
    return {"prices": prices, "fx": fx, "monthly": monthly, "weekly": weekly}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", default="2002-07-01")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    panels = download_and_build(args.start, args.force)
    print("Proxy tickers:", ETF_PROXY_TICKERS)
    print("FX:", FX_TICKER, "(USD per EUR; USD asset levels divided by FX)")
    for name in ("prices", "fx", "monthly", "weekly"):
        panel = panels[name]
        print(f"{name}: {panel.shape}, {panel.index.min()} -> {panel.index.max()}")
    print("WARNING: exploratory ETF proxies, not exact MSCI total-return replication.")


if __name__ == "__main__":
    main()