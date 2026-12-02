"""Han, Huang & Zhou (2019 SSRN draft), Anomalies Enhanced.

Research-only, data-agnostic implementation primitives.  The source SSRN
draft (March 2019) reports eight annual characteristic portfolios and three
monthly enhancements: volatility-managed, CAPM-alpha-managed, and
price-trend-managed.  The 2021 published article describes two dynamic
strategies; this module deliberately targets the cited SSRN draft.

Licensed CRSP/Compustat inputs are not bundled.  The functions below require
already-linked PERMNO data and point-in-time annual availability dates.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

ANOMALIES: dict[str, bool] = {
    "BM": True,  # high book-to-market is long
    "GP": True,  # high gross profitability is long
    "OP": True,  # high operating profitability is long
    "AG": False,  # low asset growth is long
    "IK": False,  # low investment growth is long
    "NS": False,  # low net stock issue is long
    "AC": False,  # low accrual is long
    "NOA": False,  # low net operating assets is long
}

CHARACTERISTIC_COLUMNS = {
    "BM": "bm",
    "GP": "gp",
    "OP": "op",
    "AG": "ag",
    "IK": "ik",
    "NS": "ns",
    "AC": "ac",
    "NOA": "noa",
}


def _as_month_end(index: pd.Index) -> pd.DatetimeIndex:
    dates = pd.DatetimeIndex(pd.to_datetime(index))
    return dates.to_period("M").to_timestamp("M")


def _numeric(frame: pd.DataFrame, name: str, default: float = np.nan) -> pd.Series:
    if name not in frame.columns:
        return pd.Series(default, index=frame.index, dtype=float)
    return pd.to_numeric(frame[name], errors="coerce").astype(float)


def _first_available(frame: pd.DataFrame, columns: tuple[str, ...]) -> pd.Series:
    out = pd.Series(np.nan, index=frame.index, dtype=float)
    for column in columns:
        candidate = _numeric(frame, column)
        out = out.where(out.notna(), candidate)
    return out


def compute_book_equity(annual: pd.DataFrame) -> pd.Series:
    """Apply the Appendix A tiered stockholders-equity/preferred-stock rule."""
    frame = annual.copy()
    preferred = _first_available(frame, ("pstkrv", "pstkl", "pstk")).fillna(0.0)
    stockholders_equity = _numeric(frame, "seq")
    stockholders_equity = stockholders_equity.where(
        stockholders_equity.notna(),
        _numeric(frame, "ceq") + preferred,
    )
    stockholders_equity = stockholders_equity.where(
        stockholders_equity.notna(),
        _numeric(frame, "at") - _numeric(frame, "lt"),
    )
    return (
        stockholders_equity
        + _numeric(frame, "itcb", default=0.0).fillna(0.0)
        + _numeric(frame, "txdb", default=0.0).fillna(0.0)
        - preferred
    ).rename("book_equity")


def build_monthly_total_return_panel(
    monthly_crsp: pd.DataFrame,
) -> pd.DataFrame:
    """Create a month-end PERMNO return panel, combining RET and DLRET.

    Column names are normalized case-insensitively; required fields are
    PERMNO, date and RET, with optional DLRET. CRSP missing-value sentinels
    below -100% are treated as missing, never as real returns.
    Duplicate PERMNO/month observations fail closed.
    """
    frame = monthly_crsp.copy()
    frame.columns = [str(column).strip().lower() for column in frame.columns]
    required = {"permno", "date", "ret"}
    missing = sorted(required.difference(frame.columns))
    if missing:
        raise ValueError(f"monthly CRSP input missing columns: {missing}")
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    if frame["date"].isna().any():
        raise ValueError("monthly CRSP input contains invalid dates")
    frame["month"] = frame["date"].dt.to_period("M").dt.to_timestamp("M")
    frame["ret"] = pd.to_numeric(frame["ret"], errors="coerce")
    frame.loc[frame["ret"] < -1.0, "ret"] = np.nan
    if "dlret" in frame:
        frame["dlret"] = pd.to_numeric(frame["dlret"], errors="coerce")
        frame.loc[frame["dlret"] < -1.0, "dlret"] = np.nan
        both = frame["ret"].notna() & frame["dlret"].notna()
        only_dlret = frame["ret"].isna() & frame["dlret"].notna()
        frame["total_ret"] = frame["ret"]
        frame.loc[both, "total_ret"] = (1.0 + frame.loc[both, "ret"]) * (1.0 + frame.loc[both, "dlret"]) - 1.0
        frame.loc[only_dlret, "total_ret"] = frame.loc[only_dlret, "dlret"]
    else:
        frame["total_ret"] = frame["ret"]
    if frame.duplicated(["permno", "month"]).any():
        raise ValueError("monthly CRSP input has duplicate PERMNO/month rows")
    if (frame["total_ret"].dropna() < -1.0).any():
        raise ValueError("combined CRSP total return is below -100%")
    panel = frame.pivot(index="month", columns="permno", values="total_ret")
    panel.index.name = "Date"
    return panel.sort_index()


def build_formation_price_panels(
    monthly_crsp: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return December market equity and June absolute prices by formation year.

    monthly_crsp must contain PERMNO, date, PRC and SHROUT.  CRSP PRC is
    converted to absolute price; market equity uses the December price times
    SHROUT (whose scale cancels in book-to-market ratios).
    """
    source = monthly_crsp.copy()
    source.columns = [str(column).strip().lower() for column in source.columns]
    required = {"permno", "date", "prc", "shrout"}
    missing = sorted(required.difference(source.columns))
    if missing:
        raise ValueError(f"monthly CRSP input missing columns: {missing}")
    frame = source[["permno", "date", "prc", "shrout"]].copy()
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    frame["prc"] = pd.to_numeric(frame["prc"], errors="coerce").abs()
    frame["shrout"] = pd.to_numeric(frame["shrout"], errors="coerce")
    if frame["date"].isna().any():
        raise ValueError("monthly CRSP price input contains invalid dates")
    frame["month"] = frame["date"].dt.month
    frame["year"] = frame["date"].dt.year
    if frame.duplicated(["permno", "year", "month"]).any():
        raise ValueError("monthly CRSP price input has duplicate PERMNO/month rows")
    december = frame.loc[frame["month"] == 12].copy()
    december["formation_year"] = december["year"] + 1
    december["market_equity"] = december["prc"] * december["shrout"]
    june = frame.loc[frame["month"] == 6].copy()
    june["formation_year"] = june["year"]
    december_panel = december[["formation_year", "permno", "market_equity"]]
    june_panel = june[["formation_year", "permno"]].copy()
    june_panel["june_price"] = june["prc"].values
    return december_panel.reset_index(drop=True), june_panel.reset_index(drop=True)


def compute_annual_characteristics(
    annual_fundamentals: pd.DataFrame,
    december_market_equity: pd.DataFrame,
) -> pd.DataFrame:
    """Build the eight Appendix A characteristics for each June formation.

    annual_fundamentals must already be CCM-linked to PERMNO and contain
    datadate plus accepted_date (or available_date).  A fiscal-year record is
    eligible only if it was available by June 30 of the formation year.
    december_market_equity has formation_year, permno, market_equity, where
    market_equity is the December t-1 CRSP price times shares outstanding.
    """
    frame = annual_fundamentals.copy()
    frame.columns = [str(column).strip().lower() for column in frame.columns]
    required = {"permno", "datadate"}
    missing = sorted(required.difference(frame.columns))
    if missing:
        raise ValueError(f"annual fundamentals missing columns: {missing}")
    available_column = next(
        (name for name in ("available_date", "accepted_date", "accepteddate", "availabledate") if name in frame),
        None,
    )
    if available_column is None:
        raise ValueError(
            "annual fundamentals require accepted_date/available_date; no publication-time proxy is silently assumed"
        )
    frame["datadate"] = pd.to_datetime(frame["datadate"], errors="coerce")
    frame["available_date"] = pd.to_datetime(frame[available_column], errors="coerce")
    if frame[["datadate", "available_date"]].isna().any().any():
        raise ValueError("annual fundamentals contain invalid datadate/availability dates")
    frame["calendar_year"] = frame["datadate"].dt.year
    frame = frame.sort_values(["permno", "calendar_year", "available_date", "datadate"])

    dec = december_market_equity.copy()
    dec.columns = [str(column).strip().lower() for column in dec.columns]
    dec_required = {"formation_year", "permno", "market_equity"}
    missing = sorted(dec_required.difference(dec.columns))
    if missing:
        raise ValueError(f"December market-equity input missing columns: {missing}")
    dec["market_equity"] = pd.to_numeric(dec["market_equity"], errors="coerce")
    if dec.duplicated(["formation_year", "permno"]).any():
        raise ValueError("December market-equity input has duplicate formation-year/PERMNO rows")

    zero_if_missing = ("itcb", "txdb", "dlc", "dltt", "mib")
    for column in zero_if_missing:
        if column not in frame:
            frame[column] = 0.0
    for column in (
        "seq",
        "ceq",
        "at",
        "lt",
        "gp",
        "xsga",
        "xint",
        "capx",
        "csho",
        "ajex",
        "act",
        "che",
        "lct",
        "pstk",
        "pstkl",
        "pstkrv",
    ):
        if column not in frame:
            frame[column] = np.nan
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    for column in zero_if_missing:
        frame[column] = pd.to_numeric(frame[column], errors="coerce").fillna(0.0)

    results = []
    dec["formation_year"] = pd.to_numeric(dec["formation_year"], errors="coerce")
    if dec["formation_year"].isna().any():
        raise ValueError("December market-equity input contains invalid formation years")
    dec["formation_year"] = dec["formation_year"].astype(int)
    formation_years = sorted(int(y) for y in dec["formation_year"].unique())
    for formation_year in formation_years:
        asof = pd.Timestamp(year=formation_year, month=6, day=30)
        current = frame.loc[
            (frame["calendar_year"] == formation_year - 1) & (frame["available_date"] <= asof)
        ].sort_values(["permno", "available_date", "datadate"])
        prior = frame.loc[
            (frame["calendar_year"] == formation_year - 2) & (frame["available_date"] <= asof)
        ].sort_values(["permno", "available_date", "datadate"])
        current = current.drop_duplicates("permno", keep="last")
        prior = prior.drop_duplicates("permno", keep="last")
        if current.empty:
            continue
        keep_fields = [
            "permno",
            "at",
            "capx",
            "csho",
            "ajex",
            "act",
            "che",
            "lct",
            "dlc",
            "dltt",
            "mib",
            "ceq",
        ]
        prior_fields = prior[["permno", *keep_fields[1:]]].copy()
        prior_fields = prior_fields.rename(columns={column: f"{column}_prior" for column in keep_fields[1:]})
        pair = current.merge(prior_fields, on="permno", how="left", validate="one_to_one")
        pair = pair.merge(
            dec.loc[dec["formation_year"] == formation_year, ["permno", "market_equity"]],
            on="permno",
            how="left",
            validate="one_to_one",
        )
        pair["book_equity"] = compute_book_equity(pair)
        valid_book_equity = pair["book_equity"] > 0
        pair["bm"] = (pair["book_equity"] / pair["market_equity"]).where(
            valid_book_equity & (pair["market_equity"] > 0)
        )
        pair["gp"] = pair["gp"] / pair["at"]
        pair["op"] = (
            (pair["gp"] * pair["at"] - pair["xsga"].fillna(0.0) - pair["xint"].fillna(0.0)) / pair["book_equity"]
        ).where(valid_book_equity)

        pair["ag"] = pair["at"] / pair["at_prior"].where(pair["at_prior"] > 0) - 1.0
        pair["ik"] = pair["capx"] / pair["capx_prior"].where(pair["capx_prior"] > 0) - 1.0
        shares = pair["csho"] * pair["ajex"]
        shares_prior = pair["csho_prior"] * pair["ajex_prior"]
        pair["ns"] = shares / shares_prior.where(shares_prior > 0) - 1.0

        owc = pair["act"] - pair["che"] - (pair["lct"] - pair["dlc"])
        owc_prior = pair["act_prior"] - pair["che_prior"] - (pair["lct_prior"] - pair["dlc_prior"])
        owc_per_share = owc / shares
        owc_prior_per_share = owc_prior / shares_prior
        book_equity_per_share = pair["book_equity"] / shares
        pair["ac"] = (owc_per_share - owc_prior_per_share) / book_equity_per_share.where(book_equity_per_share > 0)

        preferred = _first_available(pair, ("pstkrv", "pstkl", "pstk")).fillna(0.0)
        operating_assets = pair["at"] - pair["che"]
        operating_liabilities = pair["at"] - pair["dlc"] - pair["dltt"] - pair["mib"] - preferred - pair["ceq"]
        pair["noa"] = (operating_assets - operating_liabilities) / pair["at_prior"].where(pair["at_prior"] > 0)
        pair["formation_year"] = formation_year
        results.append(
            pair[
                [
                    "formation_year",
                    "permno",
                    "book_equity",
                    "market_equity",
                    "bm",
                    "gp",
                    "op",
                    "ag",
                    "ik",
                    "ns",
                    "ac",
                    "noa",
                ]
            ]
        )
    if not results:
        raise ValueError("no annual characteristics could be built for any June formation")
    out = pd.concat(results, ignore_index=True)
    out = out.replace([np.inf, -np.inf], np.nan)
    return out.sort_values(["formation_year", "permno"]).reset_index(drop=True)


def form_decile_membership(
    characteristics: pd.DataFrame,
    june_prices: pd.DataFrame,
    *,
    price_floor: float = 5.0,
    n_deciles: int = 10,
) -> pd.DataFrame:
    """Form the paper's annual equal-weighted extreme-decile memberships."""
    if n_deciles != 10:
        raise ValueError("the source paper specifies ten deciles")
    char = characteristics.copy()
    prices = june_prices.copy()
    char.columns = [str(column).strip().lower() for column in char.columns]
    prices.columns = [str(column).strip().lower() for column in prices.columns]
    required = {"formation_year", "permno", *CHARACTERISTIC_COLUMNS.values()}
    missing = sorted(required.difference(char.columns))
    if missing:
        raise ValueError(f"characteristics missing columns: {missing}")
    price_required = {"formation_year", "permno", "june_price"}
    missing = sorted(price_required.difference(prices.columns))
    if missing:
        raise ValueError(f"June-price input missing columns: {missing}")
    prices["june_price"] = pd.to_numeric(prices["june_price"], errors="coerce")
    if prices.duplicated(["formation_year", "permno"]).any():
        raise ValueError("June-price input has duplicate formation-year/PERMNO rows")
    frame = char.merge(
        prices[["formation_year", "permno", "june_price"]],
        on=["formation_year", "permno"],
        how="inner",
        validate="one_to_one",
    )
    frame = frame.loc[frame["june_price"] >= float(price_floor)].copy()
    outputs = []
    for anomaly, long_high in ANOMALIES.items():
        column = CHARACTERISTIC_COLUMNS[anomaly]
        eligible = frame.loc[frame[column].notna()].copy()
        for formation_year, group in eligible.groupby("formation_year", sort=True):
            if len(group) < n_deciles:
                raise ValueError(
                    f"{anomaly} formation {formation_year} has only {len(group)} stocks after the $5 price filter"
                )
            group["decile"] = (
                pd.qcut(
                    group[column].rank(method="first"),
                    q=n_deciles,
                    labels=False,
                ).astype(int)
                + 1
            )
            long_decile = n_deciles if long_high else 1
            short_decile = 1 if long_high else n_deciles
            for leg, decile in (("long", long_decile), ("short", short_decile)):
                side = group.loc[group["decile"] == decile].copy()
                if side.empty:
                    raise ValueError(f"{anomaly} formation {formation_year} has an empty {leg} decile")
                side["anomaly"] = anomaly
                side["leg"] = leg
                side["weight_at_formation"] = 1.0 / len(side)
                outputs.append(
                    side[
                        [
                            "formation_year",
                            "permno",
                            "anomaly",
                            "leg",
                            "decile",
                            "weight_at_formation",
                            column,
                            "june_price",
                        ]
                    ].rename(columns={column: "characteristic"})
                )
    if not outputs:
        raise ValueError("no anomaly memberships were formed")
    return (
        pd.concat(outputs, ignore_index=True)
        .sort_values(["formation_year", "anomaly", "leg", "permno"])
        .reset_index(drop=True)
    )


def moving_average_signal(
    split_adjusted_daily_prices: pd.DataFrame,
    *,
    short_window: int = 50,
    long_window: int = 200,
) -> pd.DataFrame:
    """Month-end MA(short)-MA(long), using only trailing daily closes."""
    if short_window < 1 or long_window <= short_window:
        raise ValueError("require 1 <= short_window < long_window")
    prices = split_adjusted_daily_prices.copy().sort_index()
    if not isinstance(prices.index, pd.DatetimeIndex) or prices.index.has_duplicates:
        raise ValueError("daily prices require a unique DatetimeIndex")
    if prices.empty:
        raise ValueError("daily price panel is empty")
    prices = prices.apply(pd.to_numeric, errors="coerce")
    short = prices.rolling(short_window, min_periods=short_window).mean()
    long = prices.rolling(long_window, min_periods=long_window).mean()
    daily_signal = short - long
    last_rows = daily_signal.groupby(daily_signal.index.to_period("M"), sort=True).tail(1)
    last_rows.index = last_rows.index.to_period("M").to_timestamp("M")
    last_rows.index.name = "Date"
    return last_rows


def rolling_capm_alpha(
    monthly_stock_returns: pd.DataFrame,
    market_excess_return: pd.Series,
    risk_free_return: pd.Series,
    *,
    window: int = 60,
) -> pd.DataFrame:
    """Rolling CAPM intercepts from trailing monthly total returns.

    The estimate dated m uses observations through month m and is therefore
    usable only for the holding month m+1.
    """
    if window < 2:
        raise ValueError("CAPM window must be at least two months")
    stocks = monthly_stock_returns.copy()
    stocks.index = _as_month_end(stocks.index)
    market = pd.to_numeric(market_excess_return, errors="coerce").copy()
    rf = pd.to_numeric(risk_free_return, errors="coerce").copy()
    market.index = _as_month_end(market.index)
    rf.index = _as_month_end(rf.index)
    if stocks.index.has_duplicates or market.index.has_duplicates or rf.index.has_duplicates:
        raise ValueError("monthly return inputs contain duplicate months")
    common = stocks.index.intersection(market.index).intersection(rf.index)
    stocks = stocks.reindex(common)
    x = market.reindex(common)
    cash = rf.reindex(common)
    output = {}
    x_mean = x.rolling(window, min_periods=window).mean()
    x_var = x.rolling(window, min_periods=window).var(ddof=1)
    for column in stocks.columns:
        y = pd.to_numeric(stocks[column], errors="coerce") - cash
        cov = y.rolling(window, min_periods=window).cov(x)
        beta = cov / x_var
        alpha = y.rolling(window, min_periods=window).mean() - beta * x_mean
        output[column] = alpha.where(x_var > 0)
    result = pd.DataFrame(output, index=common)
    result.index.name = "Date"
    return result


def alpha_moving_average_signal(
    capm_alpha: pd.DataFrame,
    *,
    short_window: int = 2,
    long_window: int = 12,
) -> pd.DataFrame:
    """Month-end MA(2)-MA(12) of rolling 60-month CAPM alpha."""
    if short_window < 1 or long_window <= short_window:
        raise ValueError("require 1 <= short_window < long_window")
    alpha = capm_alpha.copy()
    alpha.index = _as_month_end(alpha.index)
    short = alpha.rolling(short_window, min_periods=short_window).mean()
    long = alpha.rolling(long_window, min_periods=long_window).mean()
    return short - long


def simulate_anomaly_legs(
    membership: pd.DataFrame,
    monthly_stock_returns: pd.DataFrame,
    risk_free_return: pd.Series,
    *,
    signal: pd.DataFrame | None = None,
    delisting_events: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Simulate fixed-share decile legs with signal exits and delisting-to-cash.

    Each June formation equal-weights the new extreme decile.  Between June
    formations, weights drift with returns; a removed long stock (signal < 0)
    or covered short-leg stock (signal > 0) is liquidated at that month-end
    and its proceeds earn the supplied money-market return from the next
    month. Explicit delisting events also liquidate a holding after its valid
    delisting-month return; proceeds earn cash from the following month.
    Survivors are not reweighted. Signals dated m affect m+1 only.
    """
    required = {"formation_year", "permno", "anomaly", "leg"}
    missing = sorted(required.difference(membership.columns))
    if missing:
        raise ValueError(f"membership missing columns: {missing}")
    if membership.duplicated(["formation_year", "permno", "anomaly", "leg"]).any():
        raise ValueError("membership contains duplicate formation-year/stock/leg rows")
    stocks = monthly_stock_returns.copy()
    stocks.index = _as_month_end(stocks.index)
    stocks.columns = [str(column) for column in stocks.columns]
    if stocks.index.has_duplicates:
        raise ValueError("monthly stock returns contain duplicate months")
    rf = pd.to_numeric(risk_free_return, errors="coerce").copy()
    rf.index = _as_month_end(rf.index)
    if rf.index.has_duplicates:
        raise ValueError("risk-free series contains duplicate months")
    sig = None
    if signal is not None:
        sig = signal.copy()
        sig.index = _as_month_end(sig.index)
        sig.columns = [str(column) for column in sig.columns]
        if sig.index.has_duplicates:
            raise ValueError("signal panel contains duplicate months")
    months = stocks.index
    delisting_lookup: dict[str, set[pd.Timestamp]] = {}
    if delisting_events is not None:
        events = delisting_events.copy()
        events.columns = [str(column).strip().lower() for column in events.columns]
        event_required = {"permno", "delisting_month"}
        missing = sorted(event_required.difference(events.columns))
        if missing:
            raise ValueError(f"delisting events missing columns: {missing}")
        events["permno"] = events["permno"].astype(str)
        event_dates = pd.to_datetime(events["delisting_month"], errors="coerce")
        if event_dates.isna().any():
            raise ValueError("delisting events contain invalid dates")
        events["delisting_month"] = _as_month_end(event_dates)
        if events.duplicated(["permno", "delisting_month"]).any():
            raise ValueError("delisting events contain duplicate PERMNO/month rows")
        for row in events.itertuples(index=False):
            delisting_lookup.setdefault(str(row.permno), set()).add(pd.Timestamp(row.delisting_month))
        for name, event_months in delisting_lookup.items():
            if name not in stocks.columns:
                raise ValueError(f"monthly stock-return panel missing delisted PERMNO {name}")
            for event_month in event_months:
                if event_month >= months[0] and event_month not in months:
                    raise ValueError(f"delisting month {event_month:%Y-%m} is absent from monthly returns")
                if event_month > months[-1]:
                    raise ValueError(f"delisting month {event_month:%Y-%m} is after the return sample")
    results: dict[str, pd.Series] = {}

    for anomaly in sorted(membership["anomaly"].unique()):
        for leg in ("long", "short"):
            side = membership.loc[(membership["anomaly"] == anomaly) & (membership["leg"] == leg)]
            if side.empty:
                raise ValueError(f"{anomaly} has no {leg} membership")
            values: dict[str, float] = {}
            cash = 0.0
            delisted = {
                name
                for name, event_months in delisting_lookup.items()
                if any(event_month < months[0] for event_month in event_months)
            }
            side_returns = []
            for month in months:
                formation_year = month.year if month.month >= 7 else month.year - 1
                if month.month == 7:
                    new_members = side.loc[side["formation_year"] == formation_year, "permno"]
                    names = [str(value) for value in new_members]
                    if set(names).intersection(delisted):
                        raise ValueError(f"{anomaly} {leg} formation {formation_year} includes a delisted PERMNO")
                    if not names:
                        raise ValueError(f"{anomaly} {leg} has no membership for formation {formation_year}")
                    wealth = sum(values.values()) + cash if values or cash else 1.0
                    values = {name: wealth / len(names) for name in names}
                    cash = 0.0
                if not values and cash == 0.0:
                    side_returns.append(np.nan)
                    continue
                start_value = sum(values.values()) + cash
                if start_value <= 0:
                    raise ValueError(f"{anomaly} {leg} portfolio wealth became non-positive")
                for name in list(values):
                    if name not in stocks.columns:
                        raise ValueError(f"monthly stock-return panel missing PERMNO {name}")
                    ret = stocks.at[month, name]
                    if not np.isfinite(ret) or ret < -1.0:
                        raise ValueError(f"missing/invalid held-stock return for {name} in {month:%Y-%m}")
                    values[name] *= 1.0 + float(ret)
                cash_return = rf.get(month, np.nan)
                if cash > 0:
                    if not np.isfinite(cash_return):
                        raise ValueError(f"missing money-market return in {month:%Y-%m}")
                    cash *= 1.0 + float(cash_return)
                # Apply the delisting-month return above, then liquidate at
                # month-end so proceeds earn cash only from the next month.
                for name, event_months in delisting_lookup.items():
                    if month in event_months:
                        if name in values:
                            cash += values.pop(name)
                        delisted.add(name)
                end_value = sum(values.values()) + cash
                side_returns.append(end_value / start_value - 1.0)

                # Month-m signals are observed after month-m returns and can
                # only change holdings for month m+1. June re-formation
                # supersedes any final signal for the old portfolio.
                if sig is not None and month.month != 6 and month in sig.index:
                    for name in list(values):
                        value = sig.at[month, name] if name in sig.columns else np.nan
                        exit_position = np.isfinite(value) and (
                            (leg == "long" and value < 0) or (leg == "short" and value > 0)
                        )
                        if exit_position:
                            cash += values.pop(name)
            results[f"{anomaly}_{leg}"] = pd.Series(side_returns, index=months)
        results[f"{anomaly}_spread"] = results[f"{anomaly}_long"] - results[f"{anomaly}_short"]
    return pd.DataFrame(results, index=months)


def volatility_manage_spread(
    monthly_spread_return: pd.Series,
    daily_spread_return: pd.Series,
    *,
    target_annual_volatility: float = 0.12,
) -> pd.DataFrame:
    """Paper Eq. (1)-(2): scale month m using month m-1 daily realized vol."""
    if target_annual_volatility <= 0:
        raise ValueError("target annual volatility must be positive")
    daily = pd.to_numeric(daily_spread_return, errors="coerce").copy()
    daily.index = pd.to_datetime(daily.index)
    if daily.index.has_duplicates:
        raise ValueError("daily spread returns contain duplicate dates")
    if daily.isna().any():
        raise ValueError("daily spread returns contain missing values")
    grouped = daily.groupby(daily.index.to_period("M"), sort=True)
    variance = grouped.apply(lambda values: 21.0 * float(np.square(values).sum()) / len(values))
    variance.index = variance.index.to_timestamp("M")
    variance.name = "realized_monthly_variance"
    expected = pd.date_range(variance.index.min(), variance.index.max(), freq="ME")
    if not variance.index.equals(expected):
        raise ValueError("daily spread returns have missing calendar months")
    monthly = pd.to_numeric(monthly_spread_return, errors="coerce").copy()
    monthly.index = _as_month_end(monthly.index)
    if monthly.index.has_duplicates:
        raise ValueError("monthly spread returns contain duplicate months")
    prior_vol = np.sqrt(variance.shift(1).reindex(monthly.index))
    target_monthly_vol = float(target_annual_volatility) / np.sqrt(12.0)
    scale = target_monthly_vol / prior_vol
    managed = monthly * scale
    return pd.DataFrame(
        {
            "original_spread_return": monthly,
            "prior_month_realized_volatility": prior_vol,
            "scale": scale,
            "volatility_managed_return": managed,
        },
        index=monthly.index,
    )
