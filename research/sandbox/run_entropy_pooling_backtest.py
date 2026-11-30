"""Historical Entropy Pooling comparison using the repository Algo runner.

Uses the checked-in acanto8a adjusted-close panel, actual Algo.run() timing,
and AlgoResult fee accounting. This is a reproducible research harness, not
a claim that the momentum view is part of Meucci's original method.
"""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd

from algo import Algo
from research.sandbox.sandbox_strategy_entropy_pooling import EntropyPooling


DATA_DIR = ROOT / "research" / "sandbox" / "data"
OUTPUT = ROOT / "research" / "sandbox" / "results" / "entropy_pooling_backtest.csv"
TICKERS = ("SPY", "QQQ", "IEF", "GLD", "DBC", "BIL")
CSV_COLUMNS = ["Date", "Adj Close", "Close", "High", "Low", "Open", "Volume"]


def load_prices() -> pd.DataFrame:
    """Load the common adjusted-close history for the fixed six-ETF universe."""
    series = []
    for ticker in TICKERS:
        path = DATA_DIR / f"acanto8a_{ticker}_daily.csv"
        frame = pd.read_csv(
            path,
            skiprows=3,
            header=None,
            names=CSV_COLUMNS,
            parse_dates=["Date"],
        )
        close = frame.set_index("Date")["Adj Close"].rename(ticker)
        series.append(close)
    prices = pd.concat(series, axis=1, join="inner").dropna().sort_index()
    if prices.empty or prices.isna().any().any():
        raise ValueError("No complete common adjusted-close price panel was loaded")
    return prices.astype(float)


class EqualWeight(Algo):
    """Daily-rebalanced equal-weight benchmark under the standard Algo contract."""

    PRICE_TYPE = "absolute"

    def __init__(self):
        super().__init__()

    def init_weights(self, columns):
        return pd.Series(1.0 / len(columns), index=columns)

    def step(self, x, last_b, history):
        return last_b


def summarize(name: str, result, fee_bps: float) -> dict:
    """Compute comparable daily metrics from the AlgoResult net-return series."""
    daily = result.r.dropna().astype(float)
    daily = daily.replace([np.inf, -np.inf], np.nan).dropna()
    wealth = float(daily.prod())
    periods = len(daily)
    cagr = wealth ** (252.0 / periods) - 1.0 if periods else np.nan
    excess = daily - 1.0
    volatility = float(excess.std(ddof=1) * np.sqrt(252.0))
    sharpe = (
        float(excess.mean() / excess.std(ddof=1) * np.sqrt(252.0))
        if excess.std(ddof=1) > 0
        else np.nan
    )
    equity = daily.cumprod()
    max_drawdown = float((equity / equity.cummax() - 1.0).min())
    turnover = float(result._to_rebalance().abs().sum(axis=1).mean() * 252.0)
    return {
        "strategy": name,
        "fee_bps": fee_bps,
        "start": str(daily.index[0].date()) if periods else None,
        "end": str(daily.index[-1].date()) if periods else None,
        "observations": periods,
        "CAGR": cagr,
        "annualized_volatility": volatility,
        "Sharpe_rf0": sharpe,
        "MaxDD": max_drawdown,
        "annualized_one_way_turnover_proxy": turnover,
        "terminal_wealth": wealth,
    }


def run_one(name: str, algo: Algo, prices: pd.DataFrame, fee_bps: float) -> dict:
    result = algo.run(prices, log_progress=False)
    result.fee = fee_bps / 10_000.0
    return summarize(name, result, fee_bps)


def main() -> None:
    prices = load_prices()
    print(
        f"Panel: {len(prices)} sessions, {prices.index[0].date()} to "
        f"{prices.index[-1].date()}, assets={list(prices.columns)}"
    )
    rows = []
    specs = [
        ("EW_daily", EqualWeight),
        ("EP_prior_max_sharpe", lambda: EntropyPooling(mode="ep_prior")),
        ("EP_momentum_max_sharpe", lambda: EntropyPooling(mode="ep_mom")),
        (
            "EP_prior_mean_cvar",
            lambda: EntropyPooling(
                mode="ep_prior", allocator="mean_cvar", risk_aversion=1.0
            ),
        ),
        (
            "EP_momentum_mean_cvar",
            lambda: EntropyPooling(
                mode="ep_mom", allocator="mean_cvar", risk_aversion=1.0
            ),
        ),
    ]
    for fee_bps in (0.0, 10.0):
        for name, factory in specs:
            rows.append(run_one(name, factory(), prices, fee_bps))
    output = pd.DataFrame(rows)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    output.to_csv(OUTPUT, index=False)
    print(output.to_string(index=False, float_format=lambda value: f"{value:.4f}"))
    print(f"Saved: {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
