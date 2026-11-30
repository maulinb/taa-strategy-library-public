"""Prepare Liu-Zhou-Zhu GP monthly panel from a licensed CRSP daily extract."""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

MA_WINDOWS = (3, 5, 10, 20, 50, 100, 200, 400, 600, 800, 1000)
REQUIRED = {"permno", "date", "prc", "ret", "shrout", "exchcd", "shrcd", "siccd"}


def _normalise_crsp_daily(data: pd.DataFrame) -> pd.DataFrame:
    frame = data.copy()
    frame.columns = [str(c).strip().lower() for c in frame.columns]
    missing = sorted(REQUIRED.difference(frame.columns))
    if missing:
        raise ValueError(f"CRSP daily extract missing columns: {missing}")
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    if frame["date"].isna().any():
        raise ValueError("CRSP daily extract contains invalid dates")
    if frame.duplicated(["permno", "date"]).any():
        raise ValueError("CRSP daily extract has duplicate permno/date rows")
    for col in ("permno", "prc", "ret", "shrout", "exchcd", "shrcd", "siccd"):
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
    # Legacy CRSP numeric extracts can encode missing returns with negative
    # sentinels (e.g. -44/-55/-66/-77/-88/-99). A valid simple return cannot
    # be below -100%; treat values below -1 as missing, not as real returns.
    frame.loc[frame["ret"] < -1.0, "ret"] = np.nan
    if "dlret" in frame:
        frame["dlret"] = pd.to_numeric(frame["dlret"], errors="coerce")
        frame.loc[frame["dlret"] < -1.0, "dlret"] = np.nan
        both = frame["ret"].notna() & frame["dlret"].notna()
        total = frame["ret"].copy()
        total.loc[both] = (
            (1.0 + frame.loc[both, "ret"]) * (1.0 + frame.loc[both, "dlret"]) - 1.0
        )
        only_dlret = frame["ret"].isna() & frame["dlret"].notna()
        total.loc[only_dlret] = frame.loc[only_dlret, "dlret"]
        frame["total_ret"] = total
    else:
        frame["total_ret"] = frame["ret"]
    invalid = frame["total_ret"].notna() & (frame["total_ret"] < -1.0)
    if invalid.any():
        raise ValueError("CRSP combined return contains values below -100%")
    frame["price"] = frame["prc"].abs()
    frame = frame.loc[
        frame["permno"].notna()
        & frame["price"].gt(0)
        & frame["shrout"].gt(0)
        & frame["exchcd"].isin([1, 2, 3])
        & frame["shrcd"].isin([10, 11])
        & frame["siccd"].notna()
        & frame["siccd"].ne(6798)
    ].copy()
    if frame.empty:
        raise ValueError("no NYSE/AMEX/Nasdaq common-stock rows remain after CRSP filters")
    frame["month"] = frame["date"].dt.to_period("M")
    return frame.sort_values(["permno", "date"]).reset_index(drop=True)


def build_liu_zhou_zhu_gp_panel(
    daily_stock_data: pd.DataFrame,
    *,
    start_date: str = "1945-01-31",
    end_date: str = "2021-12-31",
    ma_windows: tuple[int, ...] = MA_WINDOWS,
    price_floor: float = 5.0,
    require_complete_monthly_returns: bool = True,
    risk_free_monthly_percent: pd.Series | None = None,
) -> pd.DataFrame:
    """Build month-end features and next-month CRSP total-return labels.

    Features at formation month m use only information through the last
    observed trading day in m. Market equity is abs(PRC)*SHROUT (SHROUT is
    thousands of shares). Size is log market equity: an explicit convention
    because the accessible paper names market capitalization but does not
    state its transform. MA signals are trailing mean(abs(PRC))/abs(PRC),
    following the Han-Zhou-Zhu trend-factor signal construction.
    """
    if not ma_windows or any(int(w) < 1 for w in ma_windows):
        raise ValueError("ma_windows must contain positive integers")
    if price_floor < 0:
        raise ValueError("price_floor must be non-negative")
    start, end = pd.Timestamp(start_date), pd.Timestamp(end_date)
    if start > end:
        raise ValueError("start_date must not be after end_date")

    daily = _normalise_crsp_daily(daily_stock_data)
    if risk_free_monthly_percent is not None:
        rf = pd.to_numeric(risk_free_monthly_percent, errors="coerce").copy()
        rf.index = pd.to_datetime(rf.index).to_period("M")
        if rf.index.has_duplicates:
            raise ValueError("risk-free monthly series has duplicate month keys")
        rf = rf / 100.0
    daily["market_equity"] = daily["price"] * daily["shrout"]
    for window in ma_windows:
        mean_price = daily.groupby("permno", sort=False)["price"].transform(
            lambda s, n=int(window): s.rolling(n, min_periods=n).mean()
        )
        daily[f"ma_{int(window)}d"] = mean_price / daily["price"]

    snapshots = daily.groupby(["permno", "month"], sort=True, group_keys=False).tail(1).copy()
    month_last_dates = daily.groupby("month")["date"].max()
    snapshots["feature_asof_date"] = snapshots["date"]
    snapshots["date"] = snapshots["month"].map(month_last_dates)

    monthly_ret_group = daily.groupby(["permno", "month"], sort=True)["total_ret"]
    if require_complete_monthly_returns:
        monthly_ret = monthly_ret_group.agg(
            lambda x: float((1.0 + x).prod() - 1.0) if x.notna().all() and len(x) else np.nan
        )
    else:
        monthly_ret = monthly_ret_group.agg(
            lambda x: float((1.0 + x.dropna()).prod() - 1.0) if x.notna().any() else np.nan
        )
    snapshots = snapshots.merge(
        monthly_ret.rename("month_ret").reset_index(),
        on=["permno", "month"], how="left", validate="one_to_one"
    )
    snapshots = snapshots.sort_values(["permno", "month"]).reset_index(drop=True)
    by_asset = snapshots.groupby("permno", sort=False)["month_ret"]

    snapshots["srev_1m"] = snapshots["month_ret"]
    snapshots["mom_12_2"] = by_asset.transform(
        lambda s: s.shift(1).rolling(11, min_periods=11).apply(
            lambda x: float(np.prod(1.0 + x) - 1.0), raw=True
        )
    )
    snapshots["lrev_60_13"] = by_asset.transform(
        lambda s: s.shift(12).rolling(48, min_periods=48).apply(
            lambda x: float(np.prod(1.0 + x) - 1.0), raw=True
        )
    )
    snapshots["size"] = np.log(snapshots["market_equity"].where(snapshots["market_equity"] > 0))
    snapshots["mcap"] = snapshots["market_equity"]
    snapshots["next_ret"] = by_asset.shift(-1)
    if risk_free_monthly_percent is not None:
        snapshots["next_rf"] = (snapshots["month"] + 1).map(rf)
        snapshots["next_excess_ret"] = snapshots["next_ret"] - snapshots["next_rf"]
    snapshots["return_period_end"] = (snapshots["month"] + 1).map(month_last_dates)

    feature_cols = [
        "size", "srev_1m", "mom_12_2", "lrev_60_13",
        *[f"ma_{int(w)}d" for w in ma_windows],
    ]
    keep = (
        snapshots["date"].between(start, end)
        & snapshots["price"].ge(price_floor)
        & snapshots[feature_cols].notna().all(axis=1)
        & snapshots["mcap"].gt(0)
        & snapshots["next_ret"].notna()
        & snapshots["return_period_end"].notna()
    )
    if risk_free_monthly_percent is not None:
        keep = keep & snapshots["next_excess_ret"].notna()
    output_cols = [
        "date", "permno", "feature_asof_date", "return_period_end",
        *feature_cols, "next_ret", "mcap",
    ]
    if risk_free_monthly_percent is not None:
        output_cols.extend(["next_rf", "next_excess_ret"])
    result = snapshots.loc[
        keep,
        output_cols,
    ].rename(columns={"permno": "asset"}).reset_index(drop=True)
    if result.empty:
        raise ValueError(
            "no complete monthly rows remain; provide enough pre-start history "
            "for the 1000-day MA and 60-month return features"
        )
    result["asset"] = result["asset"].astype("int64").astype(str)
    return result.sort_values(["date", "asset"]).reset_index(drop=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="Licensed CRSP daily CSV extract")
    parser.add_argument("--output", required=True, help="Output CSV or Parquet")
    parser.add_argument("--start", default="1945-01-31")
    parser.add_argument("--end", default="2021-12-31")
    args = parser.parse_args()
    daily = pd.read_csv(args.input)
    panel = build_liu_zhou_zhu_gp_panel(daily, start_date=args.start, end_date=args.end)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.suffix.lower() in {".parquet", ".pq"}:
        panel.to_parquet(output, index=False)
    else:
        panel.to_csv(output, index=False)
    print(f"Wrote {len(panel):,} rows, {panel['date'].nunique():,} months to {output}")


if __name__ == "__main__":
    main()
