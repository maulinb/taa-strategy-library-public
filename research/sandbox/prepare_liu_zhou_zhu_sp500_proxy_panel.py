"""Build a clearly labeled S&P 500 proxy panel for Liu-Zhou-Zhu GP.

This is NOT a CRSP replication. It combines FMP split-adjusted daily prices,
Yahoo auto-adjusted total-return closes, one-month-lagged FMP point-in-time diluted shares, and
the repository's historical S&P 500 membership spells. Coverage is limited
by the tracked OHLCV panel (2015 onward); after the 1000-day and 60-month
lookbacks, usable formation months begin around 2020.
"""
from __future__ import annotations

import pickle
from pathlib import Path

import numpy as np
import pandas as pd

from research.sandbox.sandbox_strategy_liu_zhou_zhu_gp_sharpe import (
    validate_point_in_time_panel,
)

MA_WINDOWS = (3, 5, 10, 20, 50, 100, 200, 400, 600, 800, 1000)


def _ticker(value: object) -> str:
    return str(value).strip().upper().replace(".", "-")


def _normalise_wide(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame.copy()
    out.columns = [_ticker(c) for c in out.columns]
    if out.columns.has_duplicates:
        # Preserve the first non-null source when normalized symbols collide.
        out = out.T.groupby(level=0, sort=False).first().T
    out.index = pd.to_datetime(out.index).tz_localize(None)
    return out.sort_index()


def _extract_pit_shares(cache_path: str | Path) -> pd.DataFrame:
    with Path(cache_path).open("rb") as handle:
        cache = pickle.load(handle)
    entries = cache.get("entries") if isinstance(cache, dict) else None
    if not isinstance(entries, dict):
        raise ValueError("stock PIT cache has no entries dictionary")
    for key, entry in entries.items():
        if not isinstance(key, tuple) or len(key) < 2 or not isinstance(entry, dict):
            continue
        specs = key[1]
        if any(isinstance(spec, tuple) and spec and spec[0] == "lvl_shares" for spec in specs):
            panel = entry.get("lvl_shares")
            if isinstance(panel, pd.DataFrame):
                return _normalise_wide(panel)
    raise ValueError("stock PIT cache does not contain a lvl_shares DataFrame")


def _membership_lookup(membership: pd.DataFrame) -> dict[str, list[tuple[pd.Timestamp, pd.Timestamp | None]]]:
    required = {"ticker", "date_added", "date_removed"}
    missing = required.difference(membership.columns)
    if missing:
        raise ValueError(f"membership file missing columns: {sorted(missing)}")
    lookup: dict[str, list[tuple[pd.Timestamp, pd.Timestamp | None]]] = {}
    for row in membership.itertuples(index=False):
        symbol = _ticker(getattr(row, "ticker"))
        added = pd.Timestamp(getattr(row, "date_added"))
        removed_value = getattr(row, "date_removed")
        removed = None if pd.isna(removed_value) or str(removed_value).strip() == "" else pd.Timestamp(removed_value)
        lookup.setdefault(symbol, []).append((added, removed))
    return lookup


def _member_on(spells, date: pd.Timestamp) -> bool:
    return any(added <= date and (removed is None or date < removed) for added, removed in spells)


def build_sp500_proxy_panel(
    raw_ohlcv: pd.DataFrame,
    current_total_return_close: pd.DataFrame,
    removed_total_return_close: pd.DataFrame,
    pit_shares: pd.DataFrame,
    membership: pd.DataFrame,
    *,
    start_date: str = "2020-01-31",
    end_date: str = "2026-10-31",
    ma_windows: tuple[int, ...] = MA_WINDOWS,
    price_floor: float = 5.0,
    risk_free_monthly_percent: pd.Series | None = None,
) -> pd.DataFrame:
    """Build month-end S&P 500 member rows with next-month total-return labels."""
    if not isinstance(raw_ohlcv.columns, pd.MultiIndex) or "Close" not in raw_ohlcv.columns.get_level_values(0):
        raise ValueError("raw_ohlcv must have a MultiIndex column level containing 'Close'")
    if not ma_windows or any(int(w) < 1 for w in ma_windows):
        raise ValueError("ma_windows must contain positive integers")
    raw_close = _normalise_wide(raw_ohlcv["Close"])
    current = _normalise_wide(current_total_return_close)
    removed = _normalise_wide(removed_total_return_close)
    adjusted = pd.concat([current, removed], axis=1)
    adjusted = adjusted.T.groupby(level=0, sort=False).first().T.sort_index()
    shares = _normalise_wide(pit_shares)
    spells = _membership_lookup(membership)
    if risk_free_monthly_percent is not None:
        rf = pd.to_numeric(risk_free_monthly_percent, errors="coerce").copy()
        rf.index = pd.to_datetime(rf.index).to_period("M")
        if rf.index.has_duplicates:
            raise ValueError("risk-free monthly series has duplicate month keys")
        rf = rf / 100.0

    # Use the raw FMP trading calendar for formation/MA signals.
    month_last_dates = pd.Series(raw_close.index, index=raw_close.index).groupby(
        raw_close.index.to_period("M")
    ).max()
    common_tickers = sorted(
        set(raw_close.columns) & set(adjusted.columns) & set(shares.columns) & set(spells)
    )
    if not common_tickers:
        raise ValueError("no tickers overlap across raw prices, total-return prices, PIT shares, and membership")

    start, end = pd.Timestamp(start_date), pd.Timestamp(end_date)
    rows: list[pd.DataFrame] = []
    for symbol in common_tickers:
        raw = raw_close[symbol].dropna()
        tr = adjusted[symbol].dropna()
        sh = shares[symbol].dropna()
        if raw.empty or tr.empty or sh.empty:
            continue

        # Monthly last available observations; MA ratios use raw split-adjusted
        # price, while holding-period returns use Yahoo's dividend-adjusted close.
        periods = pd.period_range(
            min(raw.index.min().to_period("M"), tr.index.min().to_period("M"), sh.index.min().to_period("M")),
            max(raw.index.max().to_period("M"), tr.index.max().to_period("M"), sh.index.max().to_period("M")),
            freq="M",
        )
        raw_month = raw.groupby(raw.index.to_period("M")).last().reindex(periods)
        tr_month = tr.groupby(tr.index.to_period("M")).last().reindex(periods)
        shares_month = sh.groupby(sh.index.to_period("M")).last().reindex(periods).shift(1)
        month_ret = tr_month.pct_change(fill_method=None)
        data = pd.DataFrame(index=periods)
        data["srev_1m"] = month_ret
        data["mom_12_2"] = month_ret.shift(1).rolling(11, min_periods=11).apply(
            lambda x: float(np.prod(1.0 + x) - 1.0), raw=True
        )
        data["lrev_60_13"] = month_ret.shift(12).rolling(48, min_periods=48).apply(
            lambda x: float(np.prod(1.0 + x) - 1.0), raw=True
        )
        for window in ma_windows:
            daily_ma = raw.rolling(int(window), min_periods=int(window)).mean() / raw
            data[f"ma_{int(window)}d"] = daily_ma.groupby(daily_ma.index.to_period("M")).last().reindex(periods)
        data["mcap"] = raw_month * shares_month
        data["size"] = np.log(data["mcap"].where(data["mcap"] > 0))
        data["next_ret"] = month_ret.shift(-1)
        if risk_free_monthly_percent is not None:
            data["next_rf"] = rf.reindex(periods).shift(-1)
            data["next_excess_ret"] = data["next_ret"] - data["next_rf"]
        data["price"] = raw_month
        data["date"] = [month_last_dates.get(p, pd.NaT) for p in periods]
        data["return_period_end"] = [month_last_dates.get(p + 1, pd.NaT) for p in periods]
        data["asset"] = symbol
        data["feature_asof_date"] = data["date"]

        member = pd.Series(
            [_member_on(spells[symbol], pd.Timestamp(d)) if pd.notna(d) else False for d in data["date"]],
            index=periods,
        )
        feature_cols = ["size", "srev_1m", "mom_12_2", "lrev_60_13", *[f"ma_{int(w)}d" for w in ma_windows]]
        valid = (
            member
            & pd.Series(data["date"].between(start, end).to_numpy(), index=periods)
            & data["price"].ge(price_floor)
            & data[feature_cols].notna().all(axis=1)
            & data["mcap"].gt(0)
            & data["next_ret"].notna()
            & data["return_period_end"].notna()
        )
        if risk_free_monthly_percent is not None:
            valid = valid & data["next_excess_ret"].notna()
        if valid.any():
            output_cols = [
                "date", "asset", "feature_asof_date", "return_period_end",
                *feature_cols, "next_ret", "mcap",
            ]
            if risk_free_monthly_percent is not None:
                output_cols.extend(["next_rf", "next_excess_ret"])
            rows.append(data.loc[valid, output_cols].reset_index(drop=True))

    if not rows:
        raise ValueError("no complete S&P 500 proxy rows remain after lookback and membership filters")
    result = pd.concat(rows, ignore_index=True)
    result = result.sort_values(["date", "asset"]).reset_index(drop=True)
    return validate_point_in_time_panel(result)


def load_and_build(
    data_dir: str | Path = "data",
    *,
    start_date: str = "2020-01-31",
    end_date: str = "2026-10-31",
) -> pd.DataFrame:
    data_dir = Path(data_dir)
    raw = pd.read_parquet(data_dir / "sp500_ohlcv.parquet")
    current = pd.read_parquet(data_dir / "sp500_prices.parquet")
    removed = pd.read_parquet(data_dir / "sp500_removed_prices.parquet")
    membership = pd.read_csv(data_dir / "membership" / "sp500.csv")
    shares = _extract_pit_shares(data_dir / "stock_pit_panels.pkl")
    factors = pd.read_parquet(data_dir / "french_ff3_monthly.parquet")
    return build_sp500_proxy_panel(
        raw, current, removed, shares, membership,
        start_date=start_date, end_date=end_date,
        risk_free_monthly_percent=factors["RF"],
    )


# Retain the main spread-GP proxy's no-RF behavior when a caller supplies
# already-built data; the all-stock GP requires next_excess_ret.
        )
        if valid.any():
            rows.append(data.loc[valid, [
                "date", "asset", "feature_asof_date", "return_period_end",
                *feature_cols, "next_ret", "mcap",
            ]].reset_index(drop=True))

    if not rows:
        raise ValueError("no complete S&P 500 proxy rows remain after lookback and membership filters")
    result = pd.concat(rows, ignore_index=True)
    result = result.sort_values(["date", "asset"]).reset_index(drop=True)
    return validate_point_in_time_panel(result)


def load_and_build(
    data_dir: str | Path = "data",
    *,
    start_date: str = "2020-01-31",
    end_date: str = "2026-10-31",
) -> pd.DataFrame:
    data_dir = Path(data_dir)
    raw = pd.read_parquet(data_dir / "sp500_ohlcv.parquet")
    current = pd.read_parquet(data_dir / "sp500_prices.parquet")
    removed = pd.read_parquet(data_dir / "sp500_removed_prices.parquet")
    membership = pd.read_csv(data_dir / "membership" / "sp500.csv")
    shares = _extract_pit_shares(data_dir / "stock_pit_panels.pkl")
    return build_sp500_proxy_panel(
        raw, current, removed, shares, membership,
        start_date=start_date, end_date=end_date,
    )
