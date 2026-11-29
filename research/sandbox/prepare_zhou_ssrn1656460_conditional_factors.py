"""Build public monthly predictors for Han, Yang & Zhou (2013), Tables X–XI.

Source data are downloaded at run time and kept outside version control:
- Baker–Wurgler historical monthly sentiment (HBS April 2019 workbook)
- Pastor–Stambaugh monthly liquidity series (Wharton)
- FRED USREC monthly recession indicator
- Existing repository FRED cache for BAA and AAA yields

The script emits both traded and non-traded Pastor–Stambaugh liquidity
series because the paper text says "aggregate liquidity" while Table XI's
note says "liquidity tradable factor". The main "Liquidity" column uses the
current Wharton traded LIQ_V series named in the table note. Its source-file
header warns that it uses a historical-beta sort, not the original paper's
predicted-beta traded-factor construction; treat it as a proxy until that
original series is recovered. LiquidityAggregate is retained as an alternative.
"""
from __future__ import annotations

import hashlib
import io
import json
import time
import urllib.request
from pathlib import Path
from urllib.error import HTTPError, URLError

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SENTIMENT_URL = "https://www.hbs.edu/behavioral-finance-and-financial-stability/Documents/ChartData/LineCharts/InvestorCreditSentiment.xlsx"
# Lubos Pastor's Chicago Booth faculty mirror of the Pastor–Stambaugh file.
# The older Wharton URL intermittently stalls in hosted CI; tidyfinance's
# current public downloader also references this Chicago Booth mirror.
LIQUIDITY_URL = (
    "https://faculty.chicagobooth.edu/-/media/faculty/lubos-pastor/data/"
    "liq_data_1962_2025.txt"
)
NBER_URL = "https://www.nber.org/research/data/us-business-cycle-expansions-and-contractions"
NBER_PEAK_TROUGH = (
    ("1960-04-01", "1961-02-01"),
    ("1969-12-01", "1970-11-01"),
    ("1973-11-01", "1975-03-01"),
    ("1980-01-01", "1980-07-01"),
    ("1981-07-01", "1982-11-01"),
    ("1990-07-01", "1991-03-01"),
    ("2001-03-01", "2001-11-01"),
    ("2007-12-01", "2009-06-01"),
    ("2020-02-01", "2020-04-01"),
)
CACHE_DIR = ROOT / "research" / "sandbox" / "data" / "conditional_source_cache"
OUTPUT_PATH = (
    ROOT / "research" / "sandbox" / "data"
    / "zhou_1656460_conditional_predictors.csv"
)
METADATA_PATH = (
    ROOT / "research" / "sandbox" / "data"
    / "zhou_1656460_conditional_predictors_metadata.json"
)
FRED_CACHE_PATH = ROOT / "data" / "fred_cache.csv"


def download_bytes(url: str, timeout: int = 120, retries: int = 3) -> bytes:
    """Download public research data with bounded retries for slow source hosts."""
    if retries < 1:
        raise ValueError("retries must be at least one.")
    request = urllib.request.Request(
        url, headers={"User-Agent": "TAA-Strategy-Library research replication"}
    )
    last_error = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                payload = response.read()
            if not payload:
                raise ValueError(f"Empty download from {url}")
            return payload
        except HTTPError as exc:
            if exc.code not in {408, 429, 500, 502, 503, 504}:
                raise
            last_error = exc
        except (TimeoutError, URLError, OSError) as exc:
            last_error = exc
        if attempt + 1 < retries:
            time.sleep(2 ** (attempt + 1))
    raise RuntimeError(
        f"Could not download {url} after {retries} attempts."
    ) from last_error


def _year_month_index(values: pd.Series) -> pd.DatetimeIndex:
    text = values.astype(str).str.replace(r"\.0$", "", regex=True).str.strip()
    six_digit = text.str.fullmatch(r"\d{6}")
    parsed = pd.Series(pd.NaT, index=text.index, dtype="datetime64[ns]")
    if six_digit.any():
        parsed.loc[six_digit] = pd.to_datetime(
            text.loc[six_digit], format="%Y%m", errors="raise"
        )
    if (~six_digit).any():
        parsed.loc[~six_digit] = pd.to_datetime(
            text.loc[~six_digit], errors="raise"
        )
    return pd.DatetimeIndex(parsed)


def parse_baker_wurgler_sentiment(source: bytes | pd.DataFrame) -> pd.DataFrame:
    """Parse monthly Baker-Wurgler index levels and form the paper's ΔSent.

    Han, Yang & Zhou (2013), Table XI, explicitly use monthly changes in the
    Baker-Wurgler sentiment index (ΔSent). This is the first difference of the
    published composite index level, not a new PCA of changes in the six
    underlying proxies. The HBS April-2019 workbook preserves the historical
    monthly vintage used here; the revised NYU 2026 workbook is not substituted.
    """
    if isinstance(source, pd.DataFrame):
        frame = source.copy()
    else:
        raw = pd.read_excel(
            io.BytesIO(source),
            sheet_name="Investor Sentiment Monthly",
            header=None,
        )
        header_row = None
        for row_number in range(min(12, len(raw))):
            labels = {
                str(value).strip().upper()
                for value in raw.iloc[row_number].dropna().tolist()
            }
            has_month = bool(
                labels.intersection({"YEARMO", "YEARMONTH", "DATE", "MONTH"})
            )
            has_sentiment = "SENT" in labels
            has_orthogonalized = bool(
                labels.intersection({"SENT^", "SENT_ORTH", "SENT⊥"})
            )
            if has_month and has_sentiment and has_orthogonalized:
                header_row = row_number
                break
        if header_row is None:
            raise ValueError(
                "Could not locate the HBS monthly sentiment header row in the first 12 rows."
            )
        frame = raw.iloc[header_row + 1 :].copy()
        frame.columns = raw.iloc[header_row].tolist()
    frame.columns = [str(column).strip().upper() for column in frame.columns]
    date_column = next(
        (name for name in ("YEARMO", "YEARMONTH", "YEARM", "DATE", "MONTH")
         if name in frame.columns),
        None,
    )
    if date_column is None:
        raise ValueError(
            "Baker-Wurgler data must contain a year-month column; "
            f"found {list(frame.columns)}"
        )

    def monthly_change(
        change_names: tuple[str, ...],
        level_names: tuple[str, ...],
        label: str,
    ) -> pd.Series:
        change_column = next(
            (name for name in change_names if name in frame.columns), None
        )
        if change_column is not None:
            return pd.to_numeric(frame[change_column], errors="coerce")
        level_column = next((name for name in level_names if name in frame.columns), None)
        if level_column is None:
            raise ValueError(
                f"Baker-Wurgler source is missing both a {label} change column "
                f"and its composite level column; found {list(frame.columns)}"
            )
        return pd.to_numeric(frame[level_column], errors="coerce").diff()

    dates = _year_month_index(frame[date_column])
    result = pd.DataFrame(
        {
            "SentimentChange": monthly_change(
                ("DELTA_SENT", "SENT_CHANGE", "DSENT", "SENT_DELTA"),
                ("SENT",),
                "raw sentiment",
            ).to_numpy(),
            "SentimentChangeOrthogonalized": monthly_change(
                ("DELTA_SENT_ORT", "DELTA_SENT_ORTH", "SENT_ORTH_CHANGE",
                 "DSENT_ORTH", "SENT_ORTH_DELTA", "DELTA_SENT⊥"),
                ("SENT^", "SENT_ORTH", "SENT⊥"),
                "orthogonalized sentiment",
            ).to_numpy(),
        },
        index=dates,
    ).sort_index()
    if result.index.has_duplicates:
        result = result[~result.index.duplicated(keep="last")]
    return result


def parse_pastor_stambaugh_liquidity(
    source: bytes | str | pd.DataFrame,
) -> pd.DataFrame:
    """Parse Wharton's monthly liquidity text file.

    Column 3 is the non-traded innovation in aggregate liquidity (Eq. 8).
    Column 4 is the traded LIQ_V factor (10-1 portfolio return). The file
    uses -99 for unavailable traded-factor observations before 1968.
    """
    if isinstance(source, pd.DataFrame):
        frame = source.copy()
    else:
        text = source.decode("utf-8") if isinstance(source, bytes) else source
        frame = pd.read_csv(
            io.StringIO(text),
            sep=r"\s+",
            comment="%",
            header=None,
            names=[
                "YearMonth",
                "AggregateLiquidityLevel",
                "LiquidityAggregate",
                "Liquidity",
            ],
            engine="python",
        )
    if "YearMonth" not in frame.columns:
        if len(frame.columns) != 4:
            raise ValueError(
                "Pastor-Stambaugh source must have four columns "
                "(month, aggregate level, innovation, traded LIQ_V)."
            )
        frame.columns = [
            "YearMonth",
            "AggregateLiquidityLevel",
            "LiquidityAggregate",
            "Liquidity",
        ]
    dates = _year_month_index(frame["YearMonth"])
    result = pd.DataFrame(
        {
            name: pd.to_numeric(frame[name], errors="coerce").to_numpy()
            for name in (
                "AggregateLiquidityLevel",
                "LiquidityAggregate",
                "Liquidity",
            )
        },
        index=dates,
    ).sort_index()
    result = result.replace(-99, np.nan)
    if result.index.has_duplicates:
        result = result[~result.index.duplicated(keep="last")]
    return result


def parse_fred_default_spread(source: str | Path | pd.DataFrame) -> pd.Series:
    """Compute the monthly BAA-minus-AAA default spread from FRED cache."""
    frame = (
        source.copy()
        if isinstance(source, pd.DataFrame)
        else pd.read_csv(source)
    )
    frame.columns = [str(column).strip().upper() for column in frame.columns]
    date_column = next(
        (name for name in ("DATE", "OBSERVATION_DATE") if name in frame.columns),
        None,
    )
    if date_column is None or not {"BAA", "AAA"}.issubset(frame.columns):
        raise ValueError("FRED cache must contain DATE, BAA and AAA columns.")
    dates = pd.to_datetime(frame[date_column], errors="coerce")
    spread = (
        pd.to_numeric(frame["BAA"], errors="coerce")
        - pd.to_numeric(frame["AAA"], errors="coerce")
    )
    result = pd.Series(spread.to_numpy(), index=dates, name="DefaultSpread")
    result = result.dropna().sort_index()
    if result.index.has_duplicates:
        result = result[~result.index.duplicated(keep="last")]
    return result


def parse_nber_recession(source: bytes | str | pd.DataFrame) -> pd.Series:
    """Parse FRED's monthly USREC 0/1 recession-state series."""
    if isinstance(source, pd.DataFrame):
        frame = source.copy()
    else:
        text = source.decode("utf-8") if isinstance(source, bytes) else source
        frame = pd.read_csv(io.StringIO(text))
    frame.columns = [str(column).strip().upper() for column in frame.columns]
    date_column = next(
        (name for name in ("DATE", "OBSERVATION_DATE") if name in frame.columns),
        None,
    )
    if date_column is None or "USREC" not in frame.columns:
        raise ValueError("FRED USREC file must contain DATE and USREC columns.")
    dates = pd.to_datetime(frame[date_column], errors="coerce")
    values = pd.to_numeric(frame["USREC"], errors="coerce")
    result = pd.Series(values.to_numpy(), index=dates, name="NBER_Recession")
    result = result.dropna().sort_index()
    if result.index.has_duplicates:
        result = result[~result.index.duplicated(keep="last")]
    if not result.isin([0, 1]).all():
        raise ValueError("USREC must contain only 0/1 values.")
    return result


def build_nber_recession(
    start_date: str = "1960-01-01",
    end_date: str = "2026-12-01",
) -> pd.Series:
    """Construct monthly recession states from official NBER peak/trough months.

    The peak month is the final expansion month; recession begins the following
    month and ends in the trough month, inclusive. This is retrospective, not
    a real-time tradable predictor.
    """
    index = pd.date_range(start_date, end_date, freq="MS")
    state = pd.Series(0.0, index=index, name="NBER_Recession")
    for peak, trough in NBER_PEAK_TROUGH:
        first_recession_month = pd.Timestamp(peak) + pd.offsets.MonthBegin(1)
        last_recession_month = pd.Timestamp(trough)
        state.loc[
            (state.index >= first_recession_month)
            & (state.index <= last_recession_month)
        ] = 1.0
    return state


def align_monthly_to_daily(
    monthly: pd.Series,
    daily_index: pd.Index,
    lag_months: int = 1,
) -> pd.Series:
    """Align month observations to daily dates using an explicit availability lag.

    lag_months=1 means an observation for month t first becomes available on
    the first calendar day of month t+1. lag_months=0 is reserved for
    retrospective effective-month labels such as NBER recession states.
    """
    if not isinstance(lag_months, int) or lag_months < 0:
        raise ValueError("lag_months must be an integer >= 0.")
    values = pd.to_numeric(monthly, errors="coerce").copy()
    values.index = pd.to_datetime(values.index)
    if values.index.has_duplicates:
        values = values[~values.index.duplicated(keep="last")]
    available = values.index.to_period("M").to_timestamp(how="start")
    available = available + pd.offsets.MonthBegin(lag_months)
    values.index = available
    target = pd.DatetimeIndex(pd.to_datetime(daily_index))
    if target.has_duplicates:
        raise ValueError("Daily target calendar contains duplicate dates.")
    target = target.sort_values()
    aligned = values.reindex(target.union(values.index)).sort_index().ffill()
    return aligned.reindex(target).rename(monthly.name)


def build_conditional_predictor_panel(
    daily_index: pd.Index,
    sentiment: pd.DataFrame | None,
    liquidity: pd.DataFrame,
    default_spread: pd.Series,
    recession: pd.Series,
) -> pd.DataFrame:
    """Build daily-aligned predictors with source-specific availability timing."""
    daily = pd.DatetimeIndex(pd.to_datetime(daily_index))
    if daily.has_duplicates:
        raise ValueError("Daily target calendar contains duplicate dates.")
    daily = daily.sort_values()
    result = pd.DataFrame(index=daily)
    if sentiment is None:
        # Current NYU 2026 levels are not a verified vintage for monthly
        # changes; preserve schema but do not manufacture this predictor.
        result["SentimentChange"] = np.nan
        result["SentimentChangeOrthogonalized"] = np.nan
    else:
        result["SentimentChange"] = align_monthly_to_daily(
            sentiment["SentimentChange"], daily, lag_months=1
        )
        result["SentimentChangeOrthogonalized"] = align_monthly_to_daily(
            sentiment["SentimentChangeOrthogonalized"], daily, lag_months=1
        )
    result["DefaultSpread"] = align_monthly_to_daily(
        default_spread, daily, lag_months=1
    )
    result["Liquidity"] = align_monthly_to_daily(
        liquidity["Liquidity"], daily, lag_months=1
    )
    result["LiquidityTradedProxy"] = result["Liquidity"]
    result["LiquidityAggregate"] = align_monthly_to_daily(
        liquidity["LiquidityAggregate"], daily, lag_months=1
    )
    # NBER dates label the effective recession month ex post; this is an
    # explanatory state variable, not a tradable real-time signal.
    result["NBER_Recession"] = align_monthly_to_daily(recession, daily, lag_months=0)
    return result


def _read_daily_calendar() -> pd.DatetimeIndex:
    candidates = [
        ROOT / "data" / "zhou_1656460_crsp_volatility_deciles.csv",
        ROOT / "research" / "sandbox" / "data" / "ssrn_1656460_daily.csv",
        ROOT / "research" / "sandbox" / "data" / "ssrn_1656460_size_proxy.csv",
        ROOT / "data" / "french_daily_factors.csv",
    ]
    for path in candidates:
        if path.exists():
            frame = pd.read_csv(path, nrows=5)
            date_column = next(
                (name for name in frame.columns if name.strip().lower() == "date"),
                None,
            )
            if date_column is not None:
                dates = pd.read_csv(path, usecols=[date_column])[date_column]
                return pd.DatetimeIndex(pd.to_datetime(dates)).drop_duplicates()
    raise FileNotFoundError(
        "No daily calendar found. Build the CRSP volatility-decile panel or French size-decile proxy first."
    )


def main() -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    # Use the HBS April-2019 historical workbook; the NYU 2026 revised vintage is excluded.
    sources = {
        "sentiment": (SENTIMENT_URL, CACHE_DIR / "baker_wurgler_hbs_april_2019.xlsx"),
        "liquidity": (LIQUIDITY_URL, CACHE_DIR / "liq_data_1962_2025.txt"),
    }
    payloads: dict[str, bytes] = {}
    metadata = {
        "sources": {},
        "alignment": {
            "SentimentChange": "one-month observation lag",
            "DefaultSpread": "one-month observation lag",
            "Liquidity": "one-month observation lag; traded LIQ_V",
            "LiquidityAggregate": "one-month observation lag; non-traded Eq. 8",
            "NBER_Recession": "same effective month; retrospective, not tradable",
            "conditional_ff3": "additional one-trading-observation Z[t-1] lag",
        },
    }
    for name, (url, cache_path) in sources.items():
        if cache_path.exists():
            payload = cache_path.read_bytes()
        else:
            payload = download_bytes(url)
            cache_path.write_bytes(payload)
        payloads[name] = payload
        metadata["sources"][name] = {
            "url": url,
            "sha256": hashlib.sha256(payload).hexdigest(),
            "bytes": len(payload),
        }

    sentiment = parse_baker_wurgler_sentiment(payloads["sentiment"])
    metadata["sources"]["sentiment"].update(
        {
            "status": "historical_hbs_april_2019_vintage",
            "method": (
                "ΔSent is the first difference of monthly composite SENT; "
                "orthogonalized ΔSent is the first difference of SENT^"
            ),
            "sheet": "Investor Sentiment Monthly",
            "date_range": [
                str(sentiment.index.min().date()),
                str(sentiment.index.max().date()),
            ],
            "available_months": int(sentiment["SentimentChange"].notna().sum()),
            "readme_url": "https://github.com/BWInvestorSentimentIndex/BakerandWurglerInvestorSentimentIndex",
            "vintage_note": "Historical HBS April-2019 workbook; do not substitute the revised NYU 2026 level series.",
        }
    )
    liquidity = parse_pastor_stambaugh_liquidity(payloads["liquidity"])
    recession = build_nber_recession()
    metadata["sources"]["recession"] = {
        "url": NBER_URL,
        "method": (
            "official NBER peak/trough months; recession starts the month after the peak and ends in the trough month"
        ),
        "peak_trough_months": list(NBER_PEAK_TROUGH),
    }
    default_spread = parse_fred_default_spread(FRED_CACHE_PATH)
    try:
        daily_index = _read_daily_calendar()
    except FileNotFoundError:
        # Reuse the existing public Ken French cache builder for a daily
        # calendar when no primary CRSP or prebuilt proxy panel is present.
        # This script is executed directly from research/sandbox, so import
        # the sibling module by its script-directory name rather than relying
        # on research being an installed Python package.
        from prepare_zhou_ssrn1656460_size_proxy import main as build_size_proxy

        build_size_proxy()
        daily_index = _read_daily_calendar()
    panel = build_conditional_predictor_panel(daily_index, sentiment, liquidity, default_spread, recession)
    panel.to_csv(OUTPUT_PATH, index_label="Date")
    metadata.update(
        {
            "daily_start": str(panel.index.min().date()),
            "daily_end": str(panel.index.max().date()),
            "daily_rows": int(len(panel)),
            "columns": list(panel.columns),
            "source_ranges": {
                "sentiment": [
                    str(sentiment.index.min().date()),
                    str(sentiment.index.max().date()),
                ],
                "liquidity": [
                    str(liquidity.index.min().date()),
                    str(liquidity.index.max().date()),
                ],
                "default_spread": [
                    str(default_spread.index.min().date()),
                    str(default_spread.index.max().date()),
                ],
                "nber": [
                    str(recession.index.min().date()),
                    str(recession.index.max().date()),
                ],
            },
            "default_spread_source": "data/fred_cache.csv; BAA minus AAA",
            "liquidity_choice": (
                "Liquidity is the current Wharton traded LIQ_V series (file column 4), "
                "matching the Table XI note but using the source file's "
                "historical-beta proxy rather than the original predicted-beta "
                "traded-factor construction. LiquidityAggregate (column 3) is "
                "preserved as the non-traded Eq. 8 alternative."
            ),
        }
    )
    METADATA_PATH.write_text(json.dumps(metadata, indent=2) + "\n")
    print(f"Wrote {OUTPUT_PATH} ({len(panel)} daily rows)")
    print(f"Wrote {METADATA_PATH}")
    print(panel.notna().sum().to_string())


if __name__ == "__main__":
    main()
