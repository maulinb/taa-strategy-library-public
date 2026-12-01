#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build a local, documented daily proxy panel for Zhou, Zhu & Qiang (2012).

The raw inputs are downloaded directly from their publishers/authors and kept
outside version control. This is a best-available public-data reconstruction,
not a CRSP-identical replication:
- Schwert daily Dow/S&P composite data supplies total and capital-gain returns
  through 1962-07-02.
- Existing data/GSPC_daily.csv supplies daily ^GSPC closes from 1950 onward.
- Existing data/kumarmargin_shiller.csv supplies monthly Shiller P/D observations;
  its D column is used for monthly dividend accrual after 1962-07-02.
- Yahoo Finance and the Shiller workbook are fallback sources only when caches
  are absent or do not cover the requested sample.
- Existing repository caches data/french_mkt_rf_daily.parquet and
  data/french_rf_daily.parquet supply Mkt-RF and Treasury-bill returns from 1926.
  French RF supplies the risk-free leg; Mkt-RF + RF is retained as a diagnostic
  market-return series. The paper-style S&P proxy equity leg is reconstructed
  from Schwert/Yahoo price changes plus Shiller dividend accrual. No duplicate
  factor download is performed.

Schwert's source explicitly requests academic citation, no redistribution, and
no commercial use without permission. Yahoo data are not redistributed either.
"""

from __future__ import annotations

import argparse
import csv
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "research" / "sandbox" / "data"
OUTPUT = DATA_DIR / "zhou_zhu_qiang_2012_daily.csv"

SCHWERT_URL = "https://www.billschwert.com/stkdatd.zip"
SHILLER_URL = "https://www.econ.yale.edu/~shiller/data/ie_data.xls"

SCHWERT_CACHE = DATA_DIR / "stkdatd.zip"
SHILLER_CACHE = DATA_DIR / "shiller_ie_data.xls"

SAMPLE_END = pd.Timestamp("2011-03-31")
SCHWERT_END = pd.Timestamp("1962-07-02")
SCHWERT_INDEX_SWITCH = pd.Timestamp("1928-01-04")


def download_if_missing(url: str, destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() and destination.stat().st_size:
        return destination
    request = urllib.request.Request(url, headers={"User-Agent": "TAA-strategy-library academic research"})
    with urllib.request.urlopen(request, timeout=90) as response:
        payload = response.read()
    if not payload:
        raise RuntimeError("Downloaded an empty file from %s" % url)
    destination.write_bytes(payload)
    return destination


def _zip_text(path: Path) -> str:
    with zipfile.ZipFile(path) as archive:
        members = [name for name in archive.namelist() if not name.endswith("/")]
        if not members:
            raise ValueError("ZIP contains no files: %s" % path)
        # The source archives contain one data file; prefer a .dat/.csv member.
        member = next(
            (name for name in members if name.lower().endswith((".dat", ".csv", ".txt"))),
            members[0],
        )
        return archive.read(member).decode("latin1")


def parse_schwert_text(source: str) -> pd.DataFrame:
    """Parse STKDATD.DAT: YYYYMMDD, total return, capital gain, dividend yield."""
    rows = []
    for line in source.splitlines():
        fields = line.split()
        if len(fields) < 4 or len(fields[0]) != 8 or not fields[0].isdigit():
            continue
        try:
            rows.append(
                (
                    pd.to_datetime(fields[0], format="%Y%m%d"),
                    float(fields[1]),
                    float(fields[2]),
                    float(fields[3]),
                )
            )
        except ValueError:
            continue
    if not rows:
        raise ValueError("No dated Schwert observations found in STKDATD.")
    frame = (
        pd.DataFrame(
            rows,
            columns=["Date", "total_return", "capital_gain_return", "dividend_yield"],
        )
        .set_index("Date")
        .sort_index()
    )
    if frame.index.has_duplicates:
        raise ValueError("Schwert source contains duplicate dates.")
    return frame


def parse_schwert_file(path: Path) -> pd.DataFrame:
    return parse_schwert_text(_zip_text(path))


def load_cached_french_factors(data_dir: Path) -> pd.DataFrame:
    """Reuse the repository's daily French Mkt-RF and RF parquet caches.

    Existing cache values are in percent. Convert to decimal returns and
    reconstruct market total return as Mkt-RF + RF.
    """
    cache_dir = ROOT / "data"
    mkt_path = cache_dir / "french_mkt_rf_daily.parquet"
    rf_path = cache_dir / "french_rf_daily.parquet"
    missing = [str(path) for path in (mkt_path, rf_path) if not path.exists()]
    if missing:
        raise FileNotFoundError(
            "Missing French factor cache(s): %s. Build with "
            "python data/pull_french_industry_daily.py." % ", ".join(missing)
        )
    mkt = pd.read_parquet(mkt_path)
    rf = pd.read_parquet(rf_path)
    if "Mkt-RF" not in mkt.columns or "RF" not in rf.columns:
        raise ValueError("French cache schema mismatch: expected Mkt-RF and RF.")
    mkt.index = pd.to_datetime(mkt.index).tz_localize(None)
    rf.index = pd.to_datetime(rf.index).tz_localize(None)
    joined = pd.concat(
        [pd.to_numeric(mkt["Mkt-RF"], errors="coerce"), pd.to_numeric(rf["RF"], errors="coerce")],
        axis=1,
        join="inner",
    ).dropna()
    joined.columns = ["Mkt-RF_pct", "RF_pct"]
    joined["market_return"] = (joined["Mkt-RF_pct"] + joined["RF_pct"]) / 100.0
    joined["rf_return"] = joined["RF_pct"] / 100.0
    return joined[["market_return", "rf_return"]].sort_index()


def parse_french_text(source: str) -> pd.DataFrame:
    """Parse French daily factors; convert percent returns to decimal returns."""
    lines = source.splitlines()
    header = next(
        (i for i, line in enumerate(lines) if line.strip().startswith(",Mkt-RF")),
        None,
    )
    if header is None:
        raise ValueError("Could not find the Fama/French daily factor header.")
    rows = []
    for row in csv.reader(lines[header + 1 :]):
        if not row or not row[0].strip().isdigit() or len(row[0].strip()) != 8:
            if rows:
                break
            continue
        if len(row) < 5:
            continue
        try:
            date = pd.to_datetime(row[0].strip(), format="%Y%m%d")
            market_excess, _smb, _hml, rf = map(float, row[1:5])
        except (ValueError, TypeError):
            continue
        rows.append((date, (market_excess + rf) / 100.0, rf / 100.0))
    if not rows:
        raise ValueError("No daily Fama/French observations found.")
    return pd.DataFrame(rows, columns=["Date", "market_return", "rf_return"]).set_index("Date").sort_index()


def parse_french_file(path: Path) -> pd.DataFrame:
    return parse_french_text(_zip_text(path))


def _month_key(value) -> str | None:
    if pd.isna(value):
        return None
    if isinstance(value, (pd.Timestamp, np.datetime64)):
        return pd.Timestamp(value).strftime("%Y-%m")
    if isinstance(value, str):
        value = value.strip()
        try:
            return pd.to_datetime(value).strftime("%Y-%m")
        except (ValueError, TypeError):
            try:
                value = float(value)
            except ValueError:
                return None
    try:
        number = float(value)
        year = int(number)
        fraction = number - year
        if fraction < 0:
            return None
        # Shiller workbooks have appeared with both YYYY.MM and decimal-year dates.
        if 0 < fraction <= 0.12 and abs(fraction * 100 - round(fraction * 100)) < 0.02:
            month = int(round(fraction * 100))
        else:
            month = int(round(fraction * 12)) + 1
        if not 1 <= month <= 12:
            return None
        return "%04d-%02d" % (year, month)
    except (ValueError, TypeError, OverflowError):
        return None


def parse_shiller_file(path: Path) -> pd.Series:
    """Read the monthly annualized dividend column D from Shiller's Excel file."""
    raw = pd.read_excel(path, sheet_name=0, header=None)
    header_row = None
    for i in range(min(20, len(raw))):
        values = {str(v).strip().lower() for v in raw.iloc[i].dropna().tolist()}
        if "d" in values and ("date" in values or "date fraction" in values):
            header_row = i
            break
    if header_row is None:
        raise ValueError("Could not locate Date and D columns in Shiller workbook.")
    frame = pd.read_excel(path, sheet_name=0, header=header_row)
    columns = {str(c).strip().lower(): c for c in frame.columns}
    date_col = columns.get("date") or columns.get("date fraction")
    dividend_col = columns.get("d")
    if date_col is None or dividend_col is None:
        raise ValueError("Shiller workbook must contain Date and D columns.")
    keys = frame[date_col].map(_month_key)
    dividends = pd.to_numeric(frame[dividend_col], errors="coerce")
    out = pd.Series(dividends.to_numpy(), index=keys, name="annualized_dividend")
    out = out[~out.index.isna()].dropna()
    out = out[~out.index.duplicated(keep="last")].sort_index()
    if out.empty:
        raise ValueError("No monthly Shiller dividend observations found.")
    return out


def load_cached_sp500_close(data_dir: Path | None = None) -> pd.Series:
    """Load the repository's daily S&P 500 close cache (Date,GSPC)."""
    path = (ROOT / "data" / "GSPC_daily.csv") if data_dir is None else data_dir / "GSPC_daily.csv"
    if not path.exists():
        raise FileNotFoundError("Missing cached S&P close file: %s" % path)
    frame = pd.read_csv(path, parse_dates=["Date"])
    if not {"Date", "GSPC"}.issubset(frame.columns):
        raise ValueError("GSPC cache schema mismatch: expected Date and GSPC.")
    close = pd.to_numeric(frame["GSPC"], errors="coerce")
    out = pd.Series(close.to_numpy(), index=pd.DatetimeIndex(frame["Date"]), name="sp500_close")
    out = out[~out.index.isna() & out.notna()]
    out = out[out > 0]
    out = out[~out.index.duplicated(keep="last")].sort_index()
    if out.empty:
        raise ValueError("Cached GSPC file contains no valid positive closes.")
    return out


def load_cached_shiller_dividends(data_dir: Path | None = None) -> pd.Series:
    """Load monthly Shiller dividends from the repository's date,P,D CSV."""
    path = (ROOT / "data" / "kumarmargin_shiller.csv") if data_dir is None else data_dir / "kumarmargin_shiller.csv"
    if not path.exists():
        raise FileNotFoundError("Missing cached Shiller P/D file: %s" % path)
    frame = pd.read_csv(path)
    if not {"date", "D"}.issubset(frame.columns):
        raise ValueError("Shiller cache schema mismatch: expected date and D columns.")
    dates = pd.to_datetime(frame["date"], errors="coerce")
    dividends = pd.to_numeric(frame["D"], errors="coerce")
    valid = dates.notna() & dividends.notna()
    dates = dates.loc[valid]
    dividends = dividends.loc[valid]
    out = pd.Series(dividends.to_numpy(), index=dates.dt.to_period("M").astype(str), name="annualized_dividend")
    out = out[~out.index.duplicated(keep="last")].sort_index()
    if out.empty:
        raise ValueError("Cached Shiller file contains no valid monthly dividends.")
    return out


def download_sp500_close(start: str, end: str) -> pd.Series:
    try:
        import yfinance as yf
    except ImportError as exc:
        raise ImportError("Install yfinance to download ^GSPC prices: pip install yfinance") from exc
    quotes = yf.download(
        "^GSPC",
        start=start,
        end=end,
        auto_adjust=False,
        actions=False,
        progress=False,
        threads=False,
    )
    if quotes.empty:
        raise RuntimeError("Yahoo Finance returned no ^GSPC observations.")
    close = quotes["Close"]
    if isinstance(close, pd.DataFrame):
        close = close.iloc[:, 0]
    close = pd.to_numeric(close, errors="coerce").dropna()
    close.index = pd.to_datetime(close.index).tz_localize(None)
    close = close[~close.index.duplicated(keep="last")].sort_index()
    return close.rename("sp500_close")


def build_panel(
    schwert: pd.DataFrame,
    french: pd.DataFrame,
    shiller_dividends: pd.Series,
    sp500_close: pd.Series,
    sample_end: pd.Timestamp = SAMPLE_END,
) -> pd.DataFrame:
    """Build ASSET_TR, PRICE (ex-dividend), and RF total-return indices."""
    sch = schwert.loc[
        (schwert.index >= pd.Timestamp("1926-01-01"))
        & (schwert.index <= SCHWERT_END)
    ].copy()
    if sch.empty or sch.index.min().to_period("M") > pd.Period("1926-01", freq="M"):
        raise ValueError("Schwert daily data do not cover January 1926.")
    if SCHWERT_END not in sch.index:
        raise ValueError("Schwert data must include 1962-07-02 for a clean splice.")

    # Reconstruct two price-index regimes: Dow Composite through 1928-01-03,
    # then S&P Composite. Reset the MA warm-up after the index-family change.
    price_schwert = pd.Series(index=sch.index, dtype=float, name="PRICE")
    dow_dates = sch.index[sch.index < SCHWERT_INDEX_SWITCH]
    sp_dates = sch.index[sch.index >= SCHWERT_INDEX_SWITCH]
    if len(dow_dates):
        price_schwert.loc[dow_dates] = 100.0 * (1.0 + sch.loc[dow_dates, "capital_gain_return"]).cumprod()
    if len(sp_dates):
        sp_returns = sch.loc[sp_dates, "capital_gain_return"].copy()
        sp_levels = pd.Series(index=sp_dates, dtype=float)
        sp_levels.iloc[0] = 100.0
        if len(sp_dates) > 1:
            sp_levels.iloc[1:] = 100.0 * (1.0 + sp_returns.iloc[1:]).cumprod().to_numpy()
        price_schwert.loc[sp_dates] = sp_levels
        # Start a fresh S&P price history at the source change. Each MA
        # lookback then warms up naturally from these S&P observations; do not
        # blank 199 sessions here, which would add an unintended second warm-up
        # on top of the rolling lookback (especially damaging for L=20).

    close = pd.to_numeric(sp500_close, errors="coerce").dropna().sort_index()
    close.index = pd.to_datetime(close.index).tz_localize(None)
    close = close[~close.index.duplicated(keep="last")]
    # Bound the reconstruction to the paper's sample. The shared S&P cache
    # may extend years beyond SAMPLE_END, which must not create dividend-data
    # requirements for dates outside the study period.
    close = close.loc[close.index <= sample_end]
    later_price_dates = close.index[close.index > SCHWERT_END]
    dates = sch.index.union(later_price_dates).sort_values()
    if dates.empty:
        raise ValueError("No historical market dates overlap the requested sample.")
    overlap = close.index.intersection(pd.DatetimeIndex([SCHWERT_END]))
    if len(overlap) == 0:
        prior = close.index[close.index <= SCHWERT_END]
        if len(prior) == 0:
            raise ValueError("Yahoo ^GSPC has no close on or before the Schwert endpoint.")
        anchor = prior[-1]
    else:
        anchor = SCHWERT_END
    scale = float(price_schwert.loc[SCHWERT_END] / close.loc[anchor])
    close_scaled = close * scale

    price = price_schwert.copy()
    after = close_scaled.loc[close_scaled.index > SCHWERT_END]
    price = pd.concat([price, after]).sort_index()
    price = price[~price.index.duplicated(keep="last")].reindex(dates)
    # The price series changes source at 1928-01-04. Keep that boundary
    # explicit so the MA calculation restarts instead of blending Dow and
    # S&P observations into a single moving-average window.
    price_segment = pd.Series("sp", index=dates, name="PRICE_SEGMENT", dtype=object)
    price_segment.loc[dates < SCHWERT_INDEX_SWITCH] = "dow"

    # Schwert total returns end on 1962-07-02. Thereafter, reconstruct daily
    # S&P total returns from ^GSPC price changes plus Shiller monthly dividends.
    asset_returns = pd.Series(index=dates, dtype=float, name="asset_return")
    early_dates = dates[dates <= SCHWERT_END]
    early_returns = sch["total_return"].reindex(early_dates)
    asset_returns.loc[early_dates] = early_returns

    later_dates = dates[dates > SCHWERT_END]
    if len(later_dates):
        close_daily = close.reindex(close.index.union(later_dates)).sort_index()
        price_return = close_daily.pct_change(fill_method=None)
        month_keys = pd.Series(close_daily.index.to_period("M").astype(str), index=close_daily.index)
        daily_dividend_yield = pd.Series(0.0, index=close_daily.index)
        for month, grouped_dates in month_keys.groupby(month_keys).groups.items():
            annualized_dividend = shiller_dividends.get(month, np.nan)
            if not np.isfinite(annualized_dividend):
                raise ValueError("Missing Shiller dividend observation for %s." % month)
            month_dates = pd.DatetimeIndex(grouped_dates)
            month_dates = month_dates[close_daily.reindex(month_dates).notna().to_numpy()]
            month_count = len(month_dates)
            if month_count == 0:
                continue
            previous_close = close_daily.shift(1).reindex(month_dates)
            daily_dividend_yield.loc[month_dates] = (float(annualized_dividend) / 12.0 / month_count) / previous_close
        total_return_later = price_return + daily_dividend_yield
        asset_returns.loc[later_dates] = total_return_later.reindex(later_dates)

    rf_returns = pd.to_numeric(french["rf_return"], errors="coerce").reindex(dates)
    french_market_returns = pd.to_numeric(
        french["market_return"], errors="coerce"
    ).reindex(dates)
    asset_returns = asset_returns.replace([np.inf, -np.inf], np.nan)
    if asset_returns.isna().any():
        missing = int(asset_returns.isna().sum())
        raise ValueError("Missing market returns on %d sessions." % missing)

    # Daily French RF/Mkt-RF starts 1926-07-01. Preserve Schwert market
    # returns from January-June for the Table 2 unconditional sample, while
    # leaving RF unavailable there so the GMA backtest cannot invent a cash
    # return. From the first observed factor date onward, require full coverage.
    for name, series in (("RF", rf_returns), ("French market", french_market_returns)):
        first_valid = series.first_valid_index()
        if first_valid is None or series.loc[first_valid:].isna().any():
            raise ValueError("Missing %s observations inside its available sample." % name)

    asset_tr = 100.0 * (1.0 + asset_returns).cumprod()
    french_market_tr = 100.0 * (1.0 + french_market_returns).cumprod()
    rf_index = 100.0 * (1.0 + rf_returns).cumprod()
    panel = pd.DataFrame(
        {
            "ASSET_TR": asset_tr,
            "FRENCH_MKT_TR": french_market_tr,
            "PRICE": price,
            "PRICE_SEGMENT": price_segment,
            "RF": rf_index,
        },
        index=dates,
    )
    if panel["PRICE"].notna().sum() < 1000:
        raise ValueError("Insufficient daily ex-dividend price history after splicing.")
    return panel


def _daily_series(series: pd.Series, name: str) -> pd.Series:
    values = pd.to_numeric(series, errors="coerce").copy()
    values.index = pd.to_datetime(values.index).tz_localize(None)
    if values.index.has_duplicates:
        raise ValueError("%s contains duplicate dates." % name)
    return values.sort_index().rename(name)


def build_live_spy_panel(
    raw_close: pd.Series,
    rf_returns: pd.Series,
    dividends: pd.Series,
) -> pd.DataFrame:
    """Build a current SPY panel using raw closes and actual cash dividends.

    Dividend-adjusted total returns are reconstructed on ex-dividend dates:
    (close[t] + dividend[t]) / close[t-1] - 1. Raw closes remain the signal
    input, while the total-return index includes reinvested distributions.
    RF inputs are decimal daily returns.
    """
    raw = _daily_series(raw_close, "raw_close")
    rf = _daily_series(rf_returns, "rf_return")
    div = _daily_series(dividends, "dividend")
    joined = pd.concat([raw, rf], axis=1, join="inner").dropna()
    if joined.empty:
        raise ValueError("No overlapping SPY raw-close and RF observations.")
    if (joined["raw_close"] <= 0.0).any():
        raise ValueError("SPY raw closes must be positive.")
    if (joined["rf_return"] <= -1.0).any():
        raise ValueError("Risk-free returns must be greater than -100%.")
    daily_dividends = div.reindex(joined.index).fillna(0.0)
    if (daily_dividends < 0.0).any():
        raise ValueError("SPY cash dividends must be non-negative.")
    total_returns = (joined["raw_close"] + daily_dividends) / joined["raw_close"].shift(1) - 1.0
    total_returns.iloc[0] = 0.0

    panel = pd.DataFrame(index=joined.index)
    panel["ASSET_TR"] = 100.0 * (1.0 + total_returns).cumprod()
    panel["PRICE"] = 100.0 * joined["raw_close"] / joined["raw_close"].iloc[0]
    panel["RF"] = 100.0 * (1.0 + joined["rf_return"]).cumprod()
    if not np.isfinite(panel.to_numpy()).all():
        raise ValueError("Live SPY panel contains non-finite values.")
    return panel


def _download_spy_dividends() -> pd.Series:
    try:
        import yfinance as yf
    except ImportError as exc:
        raise ImportError("Install yfinance to download SPY cash dividends.") from exc
    dividends = yf.Ticker("SPY").dividends
    if dividends is None or dividends.empty:
        raise ValueError("Yahoo returned no SPY cash-dividend history.")
    dividends.index = pd.to_datetime(dividends.index).tz_localize(None)
    return pd.to_numeric(dividends, errors="coerce").dropna().sort_index()


def load_live_spy_panel(data_dir: Path = ROOT / "data") -> pd.DataFrame:
    """Load current SPY close, dividend, and risk-free inputs from repository caches."""
    raw_path = data_dir / "spy_ohlc_daily.parquet"
    rf_path = data_dir / "french_rf_daily.parquet"
    fred_path = data_dir / "fred_cache.csv"
    missing = [str(path) for path in (raw_path, rf_path, fred_path) if not path.exists()]
    if missing:
        raise FileNotFoundError(
            "Missing live SPY cache(s): %s. Build/update SPY OHLC, French RF, "
            "and FRED caches first." % ", ".join(missing)
        )

    raw = pd.read_parquet(raw_path)
    rf = pd.read_parquet(rf_path)
    if "close" not in raw.columns or "RF" not in rf.columns:
        raise ValueError("Live SPY cache schema mismatch; expected close and RF columns.")
    raw_close = _daily_series(raw["close"], "raw_close")
    rf_daily = _daily_series(rf["RF"] / 100.0, "rf_return").reindex(raw_close.index)

    # French daily RF currently ends before the latest SPY OHLC observations.
    # Fill only missing tail dates with the prior month's 3-month T-bill rate
    # (TB3MS), converted to a daily approximation. The one-month availability
    # lag avoids using a monthly yield before it could have been observed.
    fred = pd.read_csv(fred_path, parse_dates=["DATE"]).set_index("DATE")
    if "TB3MS" not in fred.columns:
        raise ValueError("FRED cache missing TB3MS for the live RF tail.")
    tb3 = pd.to_numeric(fred["TB3MS"], errors="coerce").dropna()
    tb3.index = pd.to_datetime(tb3.index)
    tb3.index = tb3.index + pd.offsets.MonthBegin(1)
    tb3_daily = tb3.reindex(tb3.index.union(raw_close.index)).sort_index().ffill().reindex(raw_close.index)
    rf_fallback = tb3_daily / 100.0 / 252.0
    rf_daily = rf_daily.fillna(rf_fallback)
    if rf_daily.isna().any():
        raise ValueError("Could not fill all live SPY dates with a causal RF return.")

    dividends = _download_spy_dividends()
    print(
        "Live SPY inputs: raw close %s -> %s; dividends through %s; "
        "French RF with lagged TB3MS tail"
        % (
            raw_close.index.min().date(),
            raw_close.index.max().date(),
            dividends.index.max().date(),
        ),
        flush=True,
    )
    return build_live_spy_panel(raw_close, rf_daily, dividends)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--refresh-shiller",
        action="store_true",
        help="redownload Shiller monthly dividend workbook",
    )
    args = parser.parse_args()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print("Reusing existing daily Kenneth French factor caches...")
    french = load_cached_french_factors(DATA_DIR)
    print(
        "French cache: %s -> %s (%d aligned daily rows)"
        % (french.index.min().date(), french.index.max().date(), len(french))
    )
    print("Downloading/reading only the missing historical price/dividend inputs...")
    schwert_path = download_if_missing(SCHWERT_URL, SCHWERT_CACHE)
    schwert = parse_schwert_file(schwert_path)

    try:
        if args.refresh_shiller:
            raise FileNotFoundError("--refresh-shiller requested workbook refresh")
        dividends = load_cached_shiller_dividends(ROOT / "data")
        required_last_month = SAMPLE_END.to_period("M").strftime("%Y-%m")
        if dividends.index.max() < required_last_month:
            raise ValueError(
                "Cached Shiller dividends end at %s, before required %s." % (dividends.index.max(), required_last_month)
            )
        print(
            "Shiller cache: %s -> %s (%d monthly rows)" % (dividends.index.min(), dividends.index.max(), len(dividends))
        )
    except (FileNotFoundError, ValueError) as exc:
        print("Cached Shiller data unavailable (%s); using workbook fallback." % exc)
        if args.refresh_shiller and SHILLER_CACHE.exists():
            SHILLER_CACHE.unlink()
        shiller_path = download_if_missing(SHILLER_URL, SHILLER_CACHE)
        dividends = parse_shiller_file(shiller_path)

    try:
        close = load_cached_sp500_close(ROOT / "data")
        required_start = SCHWERT_END + pd.Timedelta(days=1)
        if close.index.min() > required_start or close.index.max() < SAMPLE_END:
            raise ValueError(
                "Cached GSPC coverage %s -> %s does not span %s -> %s."
                % (close.index.min().date(), close.index.max().date(), required_start.date(), SAMPLE_END.date())
            )
        print("S&P cache: %s -> %s (%d daily rows)" % (close.index.min().date(), close.index.max().date(), len(close)))
    except (FileNotFoundError, ValueError) as exc:
        print("Cached S&P prices unavailable (%s); using Yahoo fallback." % exc)
        close = download_sp500_close("1962-06-29", "2011-04-01")
    panel = build_panel(schwert, french, dividends, close)
    panel.to_csv(OUTPUT, index_label="Date", float_format="%.12g")

    live_panel = load_live_spy_panel(ROOT / "data")
    live_output = DATA_DIR / "zhou_zhu_qiang_2012_spy_live.csv"
    live_panel.to_csv(live_output, index_label="Date", float_format="%.12g")
    print(
        "Live SPY panel: %s -> %s (%d rows)"
        % (live_panel.index.min().date(), live_panel.index.max().date(), len(live_panel))
    )
    print("Wrote %s" % live_output)

    print("Wrote %s" % OUTPUT)
    print("Rows: %d | start: %s | end: %s" % (len(panel), panel.index.min().date(), panel.index.max().date()))
    print("Price-signal observations: %d" % panel["PRICE"].notna().sum())
    print(
        "IMPORTANT: this is a proxy reconstruction. The early daily index changes "
        "from Dow Composite to S&P Composite; post-1962 daily dividends are "
        "reconstructed from Shiller monthly data. It is not a CRSP-exact replication."
    )


if __name__ == "__main__":
    main()
