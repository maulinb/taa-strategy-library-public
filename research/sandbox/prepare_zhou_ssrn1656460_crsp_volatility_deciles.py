"""Build the primary Han–Yang–Zhou (2013) daily CRSP volatility-decile panel.

Consumes a licensed, user-supplied CRSP Daily Stock File extract and daily
Fama–French factors. It does not download, redistribute, or require WRDS
credentials. Unspecified CRSP security filters remain explicit arguments.
"""
from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd


CRSP_REQUIRED = {"permno", "date", "ret", "retx", "exchcd"}
FACTOR_REQUIRED = {"RF", "Mkt-RF", "SMB", "HML", "Mom"}


def _normalise_crsp_columns(data: pd.DataFrame) -> pd.DataFrame:
    frame = data.copy()
    frame.columns = [str(column).strip().lower() for column in frame.columns]
    missing = sorted(CRSP_REQUIRED.difference(frame.columns))
    if missing:
        raise ValueError(f"CRSP daily extract missing required columns: {missing}")
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    if frame["date"].isna().any():
        raise ValueError("CRSP daily extract contains invalid dates.")
    if frame.duplicated(["permno", "date"]).any():
        raise ValueError("CRSP daily extract has duplicate permno/date rows.")
    for column in ("permno", "ret", "retx", "exchcd"):
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    if "shrcd" in frame:
        frame["shrcd"] = pd.to_numeric(frame["shrcd"], errors="coerce")
    if "dlret" in frame:
        frame["dlret"] = pd.to_numeric(frame["dlret"], errors="coerce")
        ret = frame["ret"]
        dlret = frame["dlret"]
        both = ret.notna() & dlret.notna()
        frame["total_ret"] = ret
        frame.loc[both, "total_ret"] = (
            (1.0 + ret.loc[both]) * (1.0 + dlret.loc[both]) - 1.0
        )
        only_delisting = ret.isna() & dlret.notna()
        frame.loc[only_delisting, "total_ret"] = dlret.loc[only_delisting]
    else:
        frame["total_ret"] = frame["ret"]
    for column in ("total_ret", "retx"):
        invalid = frame[column].notna() & (frame[column] < -1.0)
        if invalid.any():
            raise ValueError(f"CRSP {column} contains returns below -100%.")
    return frame.sort_values(["date", "permno"]).reset_index(drop=True)


def _normalise_daily_factors(
    factors: pd.DataFrame, factor_scale: float
) -> pd.DataFrame:
    frame = factors.copy()
    date_column = next(
        (column for column in frame.columns if str(column).strip().lower() == "date"),
        None,
    )
    if date_column is not None:
        frame[date_column] = pd.to_datetime(frame[date_column], errors="coerce")
        if frame[date_column].isna().any():
            raise ValueError("Daily factor file contains invalid dates.")
        frame = frame.set_index(date_column)
    if not isinstance(frame.index, pd.DatetimeIndex):
        raise TypeError("Daily factor data must have a DatetimeIndex or date column.")
    canonical_columns = {
        str(column).strip().lower(): column for column in frame.columns
    }
    missing = sorted(
        name for name in FACTOR_REQUIRED if name.lower() not in canonical_columns
    )
    if missing:
        raise ValueError(f"Daily factor file missing columns: {missing}")
    if frame.index.has_duplicates:
        raise ValueError("Daily factor data has duplicate dates.")
    if not frame.index.is_monotonic_increasing:
        frame = frame.sort_index()
    if factor_scale <= 0:
        raise ValueError("factor_scale must be positive.")
    selected = frame.loc[
        :,
        [canonical_columns[name.lower()] for name in sorted(FACTOR_REQUIRED)],
    ].copy()
    selected.columns = sorted(FACTOR_REQUIRED)
    return selected.apply(pd.to_numeric, errors="coerce") / float(factor_scale)


def build_crsp_volatility_decile_panel(
    daily_stock_data: pd.DataFrame,
    daily_factors: pd.DataFrame,
    *,
    start_date: str = "1963-07-01",
    end_date: str = "2009-12-31",
    exchange_codes: Sequence[int] = (1, 2),
    share_codes: Sequence[int] | None = (10, 11),
    min_observations: int = 2,
    factor_scale: float = 100.0,
    n_deciles: int = 10,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build daily price/total-return indices for annually rebalanced CRSP deciles.

    Portfolio-year y membership is formed using each stock's standard deviation
    of daily total returns in calendar year y-1. Exchange eligibility is taken
    from the stock's final available observation in that formation year.
    Decile 1 is the lowest-volatility group (the paper reverses CRSP's default
    high-to-low ranking). Membership is fixed within portfolio-year y, while
    daily portfolio returns and ex-dividend price returns are equal-weighted
    across constituents with valid observations that day.

    CRSP returns are decimal units. Daily French factors are percent units by
    default (factor_scale=100). The returned panel uses total-return indices in
    DECILE_1..DECILE_10, ex-dividend price indices in DECILE_1_PRICE.., and a
    compounded risk-free index in RF. The second return value records annual
    security assignments and formation-year volatility estimates.
    """
    if min_observations < 2:
        raise ValueError("min_observations must be at least 2 for sample volatility.")
    if n_deciles < 2:
        raise ValueError("n_deciles must be at least 2.")
    start = pd.Timestamp(start_date)
    end = pd.Timestamp(end_date)
    if start > end:
        raise ValueError("start_date must not be after end_date.")

    stocks = _normalise_crsp_columns(daily_stock_data)
    factors = _normalise_daily_factors(daily_factors, factor_scale)
    exchanges = set(int(value) for value in exchange_codes)
    shares = None if share_codes is None else set(int(value) for value in share_codes)

    sample_dates = factors.index[(factors.index >= start) & (factors.index <= end)]
    if len(sample_dates) == 0:
        raise ValueError("No daily factor dates in the requested sample.")
    if (
        sample_dates.min() < stocks["date"].min()
        or sample_dates.max() > stocks["date"].max()
    ):
        raise ValueError("CRSP extract does not cover the requested factor sample dates.")
    stock_dates = pd.DatetimeIndex(stocks["date"].unique()).sort_values()
    missing_stock_dates = sample_dates.difference(stock_dates)
    if len(missing_stock_dates):
        raise ValueError(
            "CRSP extract is missing trading dates from the factor calendar: "
            f"{missing_stock_dates[:5].strftime('%Y-%m-%d').tolist()}"
        )
    sample_factors = factors.loc[sample_dates]
    if sample_factors.isna().any().any():
        raise ValueError("Daily factor data contains missing/non-numeric sample values.")

    stock_years = stocks["date"].dt.year
    assignments = []
    total_parts: dict[int, list[pd.Series]] = {d: [] for d in range(1, n_deciles + 1)}
    price_parts: dict[int, list[pd.Series]] = {d: [] for d in range(1, n_deciles + 1)}

    for portfolio_year in range(start.year, end.year + 1):
        formation_year = portfolio_year - 1
        formation = stocks.loc[stock_years == formation_year].copy()
        if formation.empty:
            raise ValueError(
                f"CRSP extract lacks formation-year {formation_year} data "
                f"required for portfolio year {portfolio_year}."
            )
        last_observation = (
            formation.sort_values("date")
            .dropna(subset=["exchcd"])
            .groupby("permno", sort=False)
            .tail(1)
            .set_index("permno")
        )
        volatility = formation.groupby("permno")["total_ret"].agg(
            volatility="std", observations="count"
        )
        security_columns = ["exchcd"]
        if "shrcd" in last_observation:
            security_columns.append("shrcd")
        eligible = volatility.join(last_observation[security_columns], how="inner")
        eligible = eligible.loc[
            eligible["exchcd"].isin(exchanges)
            & (eligible["observations"] >= min_observations)
            & np.isfinite(eligible["volatility"])
        ]
        if shares is not None:
            if "shrcd" not in eligible.columns:
                raise ValueError("share_codes filter requested but CRSP extract has no shrcd.")
            eligible = eligible.loc[eligible["shrcd"].isin(shares)]
        if len(eligible) < n_deciles:
            raise ValueError(
                f"Only {len(eligible)} eligible stocks for {portfolio_year}; "
                f"cannot form {n_deciles} deciles."
            )

        eligible = eligible.sort_index()
        ranks = eligible["volatility"].rank(method="first", ascending=True)
        eligible["decile"] = pd.qcut(
            ranks, q=n_deciles, labels=False
        ).astype(int) + 1
        eligible["formation_year"] = formation_year
        eligible["portfolio_year"] = portfolio_year
        eligible = eligible.reset_index()
        assignments.append(
            eligible[
                [
                    "portfolio_year",
                    "formation_year",
                    "permno",
                    "decile",
                    "volatility",
                    "observations",
                ]
            ]
        )

        current_year = stocks.loc[stock_years == portfolio_year]
        year_dates = sample_dates[sample_dates.year == portfolio_year]
        for decile in range(1, n_deciles + 1):
            members = eligible.loc[eligible["decile"] == decile, "permno"]
            held = current_year.loc[current_year["permno"].isin(members)]
            by_date = held.groupby("date").agg(
                total_return=("total_ret", "mean"),
                price_return=("retx", "mean"),
            ).reindex(year_dates)
            by_date[["total_return", "price_return"]] = by_date[
                ["total_return", "price_return"]
            ].fillna(0.0)
            total_parts[decile].append(by_date["total_return"])
            price_parts[decile].append(by_date["price_return"])

    total_returns = pd.DataFrame(
        {
            f"DECILE_{decile}": pd.concat(parts).sort_index().reindex(sample_dates).fillna(0.0)
            for decile, parts in total_parts.items()
        },
        index=sample_dates,
    )
    price_returns = pd.DataFrame(
        {
            f"DECILE_{decile}_PRICE_RETURN": pd.concat(parts).sort_index().reindex(sample_dates).fillna(0.0)
            for decile, parts in price_parts.items()
        },
        index=sample_dates,
    )

    panel = pd.DataFrame(index=sample_dates)
    for decile in range(1, n_deciles + 1):
        total_col = f"DECILE_{decile}"
        price_ret_col = f"DECILE_{decile}_PRICE_RETURN"
        panel[total_col] = (1.0 + total_returns[total_col]).cumprod()
        panel[f"DECILE_{decile}_PRICE"] = (
            1.0 + price_returns[price_ret_col]
        ).cumprod()
    panel["RF"] = (1.0 + sample_factors["RF"]).cumprod()
    for column in ("Mkt-RF", "SMB", "HML", "Mom"):
        panel[column] = sample_factors[column]

    panel.index.name = "Date"
    assignment_frame = pd.concat(assignments, ignore_index=True)
    return panel, assignment_frame


if __name__ == "__main__":
    stock_path = "data/crsp_daily_stock_file.csv"
    factor_path = "data/french_daily_factors.csv"
    stock_frame = pd.read_csv(stock_path)
    factor_frame = pd.read_csv(factor_path)
    panel, membership = build_crsp_volatility_decile_panel(
        stock_frame, factor_frame
    )
    panel.to_csv(
        "data/zhou_1656460_crsp_volatility_deciles.csv",
        index_label="Date",
    )
    membership.to_csv(
        "data/zhou_1656460_crsp_volatility_membership.csv", index=False
    )
    print(
        "Built CRSP volatility-decile panel:",
        len(panel),
        "days;",
        len(membership),
        "stock-year assignments",
    )
