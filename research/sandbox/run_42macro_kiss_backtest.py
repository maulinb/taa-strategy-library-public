#!/usr/bin/env python3
"""Run the KISS public-rule proxy using Bitcoin spot history.

Downloads adjusted closes for VT/GLDM/USFR and BTC-USD spot prices and the public FRED macro
inputs. Reports gross and 10 bp-per-dollar-traded net CAGR, volatility,
Sharpe, max drawdown, and turnover. This is a short live-ETF-history test,
not a claim to reproduce 42 Macro's proprietary signals.
"""
import os
import subprocess
import sys

import numpy as np
import pandas as pd
import yfinance as yf

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from research.sandbox.sandbox_strategy_42macro_kiss import KISSIndependentProxy


def download_prices():
    tickers = ["VT", "GLDM", "BTC-USD", "USFR"]
    raw = yf.download(
        tickers,
        start="2018-06-01",
        auto_adjust=True,
        progress=False,
        threads=True,
    )
    if raw.empty:
        raise RuntimeError("Yahoo returned no ETF price data")
    if isinstance(raw.columns, pd.MultiIndex):
        prices = raw["Close"].copy()
    else:
        prices = raw[["Close"]].rename(columns={"Close": tickers[0]})
    prices = prices.reindex(columns=tickers).dropna(how="any")
    prices.index = pd.to_datetime(prices.index).tz_localize(None)
    if prices.empty or len(prices) < 260:
        raise RuntimeError(f"Insufficient common ETF history: {prices.shape}")
    return prices.sort_index()


def main():
    os.environ["TAA_OFFLINE"] = "0"
    macro_path = os.path.join(ROOT, "data", "42macro_kiss_macro.csv")
    if not os.path.exists(macro_path):
        subprocess.run(
            [sys.executable, os.path.join(ROOT, "data", "pull_42macro_kiss_macro.py"), "--force"],
            cwd=ROOT,
            check=True,
        )
    macro = pd.read_csv(macro_path, index_col=0, parse_dates=True)
    prices = download_prices()
    algo = KISSIndependentProxy.from_registry("kiss_btc_proxy", macro_data=macro)
    result = algo.run(prices)

    # Convention A: close-t weights are held over the next close-to-close bar.
    weights = result.B.shift(1).fillna(0.0).reindex(result.X.index)
    asset_returns = result.X.fillna(1.0) - 1.0
    gross_daily = (weights * asset_returns).sum(axis=1)
    turnover = result.B.diff().abs().sum(axis=1).fillna(0.0)
    # 10 bp transaction cost per dollar of one-way traded notional.
    net_daily = gross_daily - 0.001 * turnover
    gross_wealth = (1.0 + gross_daily).cumprod()
    net_wealth = (1.0 + net_daily).cumprod()
    years = (gross_daily.index[-1] - gross_daily.index[0]).days / 365.25
    if years <= 0:
        raise RuntimeError("Invalid backtest date span")

    def metrics(daily, wealth):
        peak = wealth.cummax()
        drawdown = wealth / peak - 1.0
        vol = daily.std(ddof=1) * np.sqrt(252.0)
        sharpe = daily.mean() / daily.std(ddof=1) * np.sqrt(252.0) if daily.std(ddof=1) else np.nan
        return {
            "CAGR": float(wealth.iloc[-1] ** (1.0 / years) - 1.0),
            "MaxDD": float(drawdown.min()),
            "Sharpe": float(sharpe),
            "Volatility": float(vol),
            "FinalWealth": float(wealth.iloc[-1]),
        }

    print("MODEL=42 Macro KISS independent public-rule proxy (BTC-USD spot substituted for FBTC)")
    print(f"PERIOD={gross_daily.index[0].date()} to {gross_daily.index[-1].date()}")
    print(f"OBSERVATIONS={len(gross_daily)}")
    print(f"COMMON_HISTORY_START={prices.index[0].date()}")
    print("BITCOIN_SERIES=BTC-USD (spot; not FBTC ETF)")
    print(f"AVG_DAILY_TURNOVER={turnover.mean():.6f}")
    print(f"TOTAL_TURNOVER={turnover.sum():.4f}")
    print(f"GROSS={metrics(gross_daily, gross_wealth)}")
    print(f"NET_10BP={metrics(net_daily, net_wealth)}")


if __name__ == "__main__":
    main()
