#!/usr/bin/env python3
"""Zakamulin (2015), SSRN 2612307 / 2585056: robust EMA market timing.

The paper represents moving-average indicators as weighted averages of price
changes. Its most robust rule is the convex EMA of price changes with decay
lambda=0.87. The signal is evaluated over k=4,...,18 monthly price changes;
buy when the weighted indicator is positive, otherwise hold the risk-free
asset. The paper selected lambda by median performance ranks over 30
overlapping 10-year historical blocks and 15 window lengths.

This implementation keeps the paper's published lambda fixed (no full-sample
re-optimization), uses price changes for the signal, and applies the decision
to the following month's total return. It uses Shiller monthly S&P data as a
public proxy, not the paper's Schwert/Goyal composite dataset. The sample and
risk-free proxy therefore do not constitute an exact replication.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult

ROOT = Path(__file__).resolve().parents[2]
DATA_PATH = ROOT / "data" / "shiller_sp500_price_monthly.csv"
ROBUST_DECAY = 0.87
WINDOWS = tuple(range(4, 19))
OOS_START = "1871-01-31"

MODE_REGISTRY = {
    **{f"zakamulin_2612307_robust_k{k}": f"Robust convex EMA, k={k}" for k in WINDOWS},
    "zakamulin_2612307_momentum_k12": "Equal-weight 12-month price-change momentum",
    "zakamulin_2612307_price_sma_k12": "Price-minus-SMA(12), equivalent linear change weights",
    "zakamulin_2612307_buy_hold": "Buy and hold",
}


def convex_ema_price_change_indicator(
    prices: pd.Series, window: int, decay: float = ROBUST_DECAY
) -> pd.Series:
    """Paper's convex EMA indicator: sum(lambda**j * DeltaP[t-j]), j=0..k-1.

    The current month's price change is observable at the month-end decision.
    Positive indicator means long market; nonpositive means cash.
    """
    if not isinstance(window, int) or window < 1:
        raise ValueError("window must be a positive integer.")
    if not np.isfinite(decay) or not 0.0 <= decay < 1.0:
        raise ValueError("decay must lie in [0,1).")
    p = pd.to_numeric(prices, errors="coerce").astype(float).sort_index()
    changes = p.diff()
    weights = decay ** np.arange(window, dtype=float)
    weights /= weights.sum()
    values = np.full(len(changes), np.nan, dtype=float)
    x = changes.to_numpy()
    for i in range(window, len(x)):
        sample = x[i - window + 1 : i + 1]
        if np.isfinite(sample).all():
            values[i] = float(weights @ sample[::-1])
    return pd.Series(values, index=p.index, name="robust_ema_indicator")


def price_change_indicator(
    prices: pd.Series, window: int, weighting: str
) -> pd.Series:
    """Build MOM or P-SMA comparator indicators from monthly price changes."""
    if weighting not in {"equal", "linear"}:
        raise ValueError("weighting must be 'equal' or 'linear'.")
    if not isinstance(window, int) or window < 1:
        raise ValueError("window must be a positive integer.")
    p = pd.to_numeric(prices, errors="coerce").astype(float).sort_index()
    changes = p.diff()
    weights = np.ones(window, dtype=float)
    if weighting == "linear":
        weights = np.arange(window, 0, -1, dtype=float)
    weights /= weights.sum()
    values = np.full(len(changes), np.nan, dtype=float)
    x = changes.to_numpy()
    for i in range(window, len(x)):
        sample = x[i - window + 1 : i + 1]
        if np.isfinite(sample).all():
            values[i] = float(weights @ sample[::-1])
    return pd.Series(values, index=p.index, name=f"{weighting}_price_change_indicator")


def build_decision_weights(
    prices: pd.Series,
    mode: str,
    decay: float = ROBUST_DECAY,
) -> pd.DataFrame:
    """Return month-end decision weights; AlgoResult supplies the one-month lag."""
    if mode not in MODE_REGISTRY:
        raise ValueError(f"Unknown mode: {mode}")
    if mode == "zakamulin_2612307_buy_hold":
        signal = pd.Series(1.0, index=prices.index, name="signal")
    elif mode == "zakamulin_2612307_momentum_k12":
        signal = price_change_indicator(prices, 12, "equal")
    elif mode == "zakamulin_2612307_price_sma_k12":
        signal = price_change_indicator(prices, 12, "linear")
    else:
        window = int(mode.rsplit("k", 1)[1])
        signal = convex_ema_price_change_indicator(prices, window, decay)
    market = (signal > 0.0).astype(float).where(signal.notna())
    weights = pd.DataFrame(index=prices.index, columns=["MARKET", "CASH"], dtype=float)
    weights["MARKET"] = market
    weights["CASH"] = 1.0 - market
    return weights


class ZakamulinRobustMovingAverage(Algo):
    """Research-sandbox monthly implementation of SSRN 2612307."""

    SELF_LOADING = True
    PRICE_TYPE = "absolute"

    def __init__(self, mode: str = "zakamulin_2612307_robust_k12", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown mode: {mode}")
        self.mode = mode

    @staticmethod
    def load_monthly_inputs() -> tuple[pd.DataFrame, pd.Series, pd.Series]:
        ensure_cache("shiller_sp500_price_monthly.csv")
        frame = pd.read_csv(DATA_PATH, parse_dates=["Date"]).set_index("Date").sort_index()
        required = {"P", "D"}
        missing = required.difference(frame.columns)
        if missing:
            raise ValueError(f"Shiller cache is missing required columns: {sorted(missing)}")
        prices = pd.to_numeric(frame["P"], errors="coerce")
        dividends = pd.to_numeric(frame["D"], errors="coerce")
        # Shiller D is an annualized dividend series; D/12 is the monthly
        # dividend cash flow used in the total-return proxy.
        market_total = (prices + dividends / 12.0).div(prices.shift(1)) - 1.0
        if "Rate" in frame.columns:
            rf = pd.to_numeric(frame["Rate"], errors="coerce") / 1200.0
        else:
            rf = pd.Series(0.0, index=frame.index, name="RF")
        rf = rf.fillna(0.0).rename("RF")
        inputs = pd.DataFrame({"P": prices, "D": dividends}, index=frame.index)
        keep = (inputs.index >= pd.Timestamp(OOS_START)) & market_total.notna()
        return inputs.loc[keep], market_total.loc[keep], rf.loc[keep]

    def run_daily_direct(self, prices_daily=None):
        inputs, market_total, rf = self.load_monthly_inputs()
        weights = build_decision_weights(inputs["P"], self.mode)
        relatives = pd.DataFrame(
            {"MARKET": 1.0 + market_total, "CASH": 1.0 + rf},
            index=market_total.index,
        )
        result = AlgoResult(relatives, weights.reindex(relatives.index))
        result.mode = self.mode
        result.robust_ma_signal = (
            convex_ema_price_change_indicator(
                inputs["P"], int(self.mode.rsplit("k", 1)[1])
            )
            if self.mode.startswith("zakamulin_2612307_robust_k")
            else None
        )
        return result


def main():
    """Spyder-friendly runner; compares the full 4-18 month robust family."""
    from taa_common.metrics import monthly_stats_v2

    print("Zakamulin (2015) SSRN 2612307 — fixed robust convex EMA lambda=0.87.")
    for mode, label in MODE_REGISTRY.items():
        result = ZakamulinRobustMovingAverage(mode=mode).run(
            pd.DataFrame(), log_progress=False
        )
        stats = monthly_stats_v2(result.equity)
        print(
            f"{label:52s} CAGR={stats['CAGR']:.2%} "
            f"Sharpe={stats['Sharpe']:.3f} MaxDD={stats['MaxDD']:.2%}"
        )


if __name__ == "__main__":
    main()
