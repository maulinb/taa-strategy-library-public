#!/usr/bin/env python3
"""Han, Zhou & Zhu (2016) stop-loss execution engine.

Implements the paper's daily OHLC trigger + next-session stop-limit execution
mechanics. This is deliberately a sandbox event simulator, not an Algo weight
stream: intramonth OHLC execution cannot be represented faithfully by close-only
daily weights. Portfolio formation and CRSP data ingestion are separate inputs.
See docs/research/zhou_han_zhou_zhu_2016_stoploss_momentum_rule_sheet.md.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class PositionResult:
    side: str
    return_: float
    stopped: bool
    trigger_date: pd.Timestamp | None
    exit_date: pd.Timestamp | None
    exit_price: float | None
    trigger_price: float | None
    limit_price: float | None
    cash_growth: float


def _validate_ohlc(ohlc: pd.DataFrame) -> pd.DataFrame:
    required = {"Open", "High", "Low", "Close"}
    missing = required.difference(ohlc.columns)
    if missing:
        raise ValueError(f"OHLC panel missing columns: {sorted(missing)}")
    x = ohlc.loc[:, ["Open", "High", "Low", "Close"]].copy().sort_index()
    if x.empty:
        raise ValueError("OHLC panel is empty")
    if not isinstance(x.index, pd.DatetimeIndex):
        x.index = pd.to_datetime(x.index)
    if x.index.has_duplicates:
        raise ValueError("OHLC dates must be unique")
    if x.isna().any().any():
        raise ValueError("OHLC values must be complete for the holding interval")
    if (x[["Open", "High", "Low", "Close"]] <= 0).any().any():
        raise ValueError("OHLC prices must be positive")
    if (x["High"] < x[["Open", "Low", "Close"]].max(axis=1)).any():
        raise ValueError("High must be >= Open, Low and Close")
    if (x["Low"] > x[["Open", "High", "Close"]].min(axis=1)).any():
        raise ValueError("Low must be <= Open, High and Close")
    return x


def _cash_growth(risk_free: pd.Series | None, dates: pd.DatetimeIndex,
                 exit_date: pd.Timestamp) -> float:
    """Compound daily RF returns strictly AFTER the exit date."""
    if risk_free is None:
        return 1.0
    rf = pd.Series(risk_free, dtype=float).copy()
    rf.index = pd.to_datetime(rf.index)
    rf = rf.sort_index()
    after = rf.loc[rf.index > exit_date]
    after = after.reindex(dates[dates > exit_date]).fillna(0.0)
    if (after <= -1.0).any():
        raise ValueError("Daily risk-free returns must exceed -100%")
    return float((1.0 + after).prod())


def simulate_position(
    ohlc: pd.DataFrame,
    formation_price: float,
    side: str,
    theta: float = 0.15,
    risk_free: pd.Series | None = None,
) -> PositionResult:
    """Simulate one stock through one monthly holding period.

    Winner/long:
      trigger when Low <= (1-theta)*P0; do not execute on trigger day;
      thereafter fill at LPD=(1-theta/2)*trigger if the day's range crosses
      LPD, sell at Close if the whole day is below LPD, otherwise keep waiting.

    Loser/short:
      trigger when High >= (1+theta)*P0; do not execute on trigger day;
      thereafter fill at LPU=(1+theta/2)*trigger if the day's range crosses
      LPU, buy at Close if the whole day is above LPU, otherwise keep waiting.

    Once closed, the resulting equity is held in the daily risk-free asset
    through the end of the holding month. If no stop is triggered/filled, the
    position is marked to the final close. OHLC must use a consistent
    split/dividend-adjusted price convention.
    """
    x = _validate_ohlc(ohlc)
    if side not in {"long", "short"}:
        raise ValueError("side must be 'long' or 'short'")
    if not np.isfinite(formation_price) or formation_price <= 0:
        raise ValueError("formation_price must be positive and finite")
    if not 0 < theta < 1:
        raise ValueError("theta must be between 0 and 1")

    p0 = float(formation_price)
    trigger_date = None
    exit_date = None
    exit_price = None
    trigger_price = None
    limit_price = None

    for i, (date, bar) in enumerate(x.iterrows()):
        if trigger_date is None:
            if side == "long" and float(bar.Low) <= (1.0 - theta) * p0:
                trigger_date = pd.Timestamp(date)
                trigger_price = (1.0 - theta) * p0
                limit_price = (1.0 - theta / 2.0) * trigger_price
            elif side == "short" and float(bar.High) >= (1.0 + theta) * p0:
                trigger_date = pd.Timestamp(date)
                trigger_price = (1.0 + theta) * p0
                limit_price = (1.0 + theta / 2.0) * trigger_price
            continue

        # Trigger-day execution is expressly prohibited. Evaluate only later bars.
        if pd.Timestamp(date) <= trigger_date:
            continue
        low, high, close = float(bar.Low), float(bar.High), float(bar.Close)
        if side == "long":
            if low <= limit_price <= high:
                exit_price = float(limit_price)
            elif high < limit_price:
                exit_price = close
            # If Low > limit, price never reached the sell stop-limit.
        else:
            if low <= limit_price <= high:
                exit_price = float(limit_price)
            elif low > limit_price:
                exit_price = close
            # If High < limit, price never reached the buy stop-limit.
        if exit_price is not None:
            exit_date = pd.Timestamp(date)
            break

    if trigger_date is not None and exit_date is not None:
        growth = _cash_growth(risk_free, x.index, exit_date)
        if side == "long":
            wealth_at_exit = exit_price / p0
        else:
            # Unit-capital short: initial equity plus short P&L at cover.
            wealth_at_exit = 2.0 - exit_price / p0
        total_return = wealth_at_exit * growth - 1.0
        return PositionResult(side, float(total_return), True, trigger_date,
                              exit_date, float(exit_price), float(trigger_price),
                              float(limit_price), growth)

    final_price = float(x.Close.iloc[-1])
    if side == "long":
        total_return = final_price / p0 - 1.0
    else:
        total_return = 1.0 - final_price / p0
    return PositionResult(side, float(total_return), False,
                          trigger_date, None, None,
                          None if trigger_price is None else float(trigger_price),
                          None if limit_price is None else float(limit_price), 1.0)


def form_momentum_deciles(
    monthly_returns: pd.DataFrame,
    formation_month,
    formation_prices: pd.Series,
    market_caps: pd.Series,
    share_codes: pd.Series,
    exchanges: pd.Series,
    nyse_size_10pct: float,
) -> dict[int, list[str]]:
    """Form equal-count 6-1 momentum deciles using point-in-time inputs.

    formation_month is the month-end immediately before the holding month.
    The signal compounds the six completed monthly total returns before
    formation_month, skipping formation_month itself. Eligible stocks are
    CRSP common shares 10/11 on NYSE/AMEX/Nasdaq (1/2/3), price >= $5,
    and outside the smallest NYSE size decile.
    """
    r = monthly_returns.copy()
    r.index = pd.to_datetime(r.index)
    formation_month = pd.Timestamp(formation_month)
    if formation_month not in r.index:
        raise ValueError("formation_month must be an exact monthly-return index")
    pos = r.index.get_loc(formation_month)
    if not isinstance(pos, (int, np.integer)) or pos < 6:
        raise ValueError("Need six completed signal months before formation_month")
    window = r.iloc[pos - 6:pos]
    if len(window) != 6:
        raise ValueError("Momentum signal requires exactly six prior months")
    signal = (1.0 + window).prod(axis=0, min_count=6) - 1.0
    common = signal.index.intersection(formation_prices.index)
    common = common.intersection(market_caps.index)
    common = common.intersection(share_codes.index)
    common = common.intersection(exchanges.index)
    eligible = []
    for ticker in common:
        if pd.isna(signal[ticker]) or pd.isna(formation_prices[ticker]) or pd.isna(market_caps[ticker]):
            continue
        if int(share_codes[ticker]) not in (10, 11):
            continue
        if int(exchanges[ticker]) not in (1, 2, 3):
            continue
        if float(formation_prices[ticker]) < 5.0:
            continue
        if float(market_caps[ticker]) < float(nyse_size_10pct):
            continue
        eligible.append(ticker)
    if len(eligible) < 10:
        raise ValueError("At least 10 eligible securities are required for deciles")
    ranked = signal.loc[eligible].sort_values(kind="mergesort")
    groups = np.array_split(ranked.index.to_numpy(), 10)
    return {i + 1: list(group) for i, group in enumerate(groups)}


def simulate_monthly_wml(
    daily_ohlc: pd.DataFrame,
    formation_prices: pd.Series,
    winners: Iterable[str],
    losers: Iterable[str],
    risk_free: pd.Series | None = None,
    theta: float = 0.15,
) -> dict:
    """Equal-weighted WML return for a pre-formed monthly winner/loser book.

    daily_ohlc is long-form with columns Date, Ticker, Open, High, Low, Close.
    formation_prices is indexed by ticker. The caller is responsible for
    constructing the paper's CRSP 6-1 deciles and point-in-time eligibility.
    """
    required = {"Date", "Ticker", "Open", "High", "Low", "Close"}
    if not required.issubset(daily_ohlc.columns):
        raise ValueError(f"daily_ohlc requires {sorted(required)}")
    panel = daily_ohlc.copy()
    panel["Date"] = pd.to_datetime(panel["Date"])
    outputs = {}
    for side, names in (("long", list(winners)), ("short", list(losers))):
        if not names:
            raise ValueError(f"{side} portfolio cannot be empty")
        results = []
        for ticker in names:
            sub = panel.loc[panel.Ticker == ticker].set_index("Date")
            if sub.empty or ticker not in formation_prices.index:
                raise ValueError(f"Missing OHLC or formation price for {ticker}")
            results.append(simulate_position(
                sub[["Open", "High", "Low", "Close"]],
                float(formation_prices.loc[ticker]), side, theta, risk_free))
        outputs[side] = results
    long_ret = float(np.mean([r.return_ for r in outputs["long"]]))
    short_ret = float(np.mean([r.return_ for r in outputs["short"]]))
    return {
        "winner_return": long_ret,
        "loser_short_return": short_ret,
        "wml_return": long_ret + short_ret,
        "winner_stop_rate": float(np.mean([r.stopped for r in outputs["long"]])),
        "loser_stop_rate": float(np.mean([r.stopped for r in outputs["short"]])),
        "winner_results": outputs["long"],
        "loser_results": outputs["short"],
    }


def main() -> None:
    print("Han, Zhou & Zhu (2016) stop-loss momentum execution engine")
    print("Paper-faithful event engine implemented; CRSP security-level OHLC data")
    print("is required for the 1926-2013 portfolio replication.")
    print("Use simulate_position() / simulate_monthly_wml() with adjusted CRSP OHLC.")


if __name__ == "__main__":
    main()
