#!/usr/bin/env python3
"""Build local-only Schwert/NBER/Shiller monthly price index for SSRN 4217513.

Schwert's source prohibits redistribution and commercial use without permission.
The resulting cache is git-ignored and must never be uploaded as an artifact.
"""
from __future__ import annotations
import io, zipfile, sys
from pathlib import Path
import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
# Executing a builder as python data/script.py places data/ at sys.path[0].
# Add the repository root so the shared data.ensure_cache package is importable.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
OUTPUT = ROOT / "data" / "zakamulin_4217513_price_index_private.parquet"
SCHWERT_URL = "https://www.billschwert.com/stkdatm.zip"
NBER_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=M1125AUSM343NNBR"


def parse_schwert_price_returns(payload: bytes) -> pd.Series:
    """Read unadjusted capital returns for the Schwert 1835-1870 price splice."""
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        members = [n for n in archive.namelist() if not n.endswith("/")]
        if len(members) != 1:
            raise ValueError(f"Expected one Schwert archive member, found {members!r}")
        raw = archive.read(members[0]).decode("ascii", errors="replace")
    frame = pd.read_fwf(
        io.StringIO(raw), widths=[6, 12, 12, 12, 12],
        names=["yyyymm", "total_return", "capital_gain_adjusted", "dividend_yield", "capital_return"],
        header=None,
    ).dropna(subset=["yyyymm"]).copy()
    frame["yyyymm"] = pd.to_numeric(frame["yyyymm"], errors="coerce")
    frame = frame.dropna(subset=["yyyymm"])
    frame["yyyymm"] = frame["yyyymm"].astype(int).astype(str).str.zfill(6)
    frame.index = pd.DatetimeIndex(pd.to_datetime(frame["yyyymm"], format="%Y%m")).to_period("M").to_timestamp("M")
    values = pd.to_numeric(frame["capital_return"], errors="coerce")
    values.index = frame.index
    values = values.loc["1835-01-31":"1870-12-31"].dropna().astype(float)
    expected = pd.date_range("1835-01-31", "1870-12-31", freq="ME")
    if not values.index.equals(expected):
        raise ValueError(f"Schwert 1835-1870 data incomplete: {len(values)} vs {len(expected)}.")
    if not np.isfinite(values.to_numpy()).all() or (values <= -1.0).any():
        raise ValueError("Schwert price returns contain invalid values.")
    return values.rename("price_return")


def load_nber_price_index() -> pd.Series:
    """Fetch NBER M1125AUSM343NNBR, linearly filling the documented 1914 closure."""
    response = requests.get(NBER_URL, timeout=60)
    response.raise_for_status()
    frame = pd.read_csv(io.StringIO(response.text))
    date_col = frame.columns[0]
    value_col = "M1125AUSM343NNBR" if "M1125AUSM343NNBR" in frame else frame.columns[1]
    dates = pd.DatetimeIndex(pd.to_datetime(frame[date_col], errors="coerce"))
    values = pd.to_numeric(frame[value_col], errors="coerce")
    series = pd.Series(values.to_numpy(), index=dates).dropna().astype(float)
    series.index = series.index.to_period("M").to_timestamp("M")
    expected = pd.date_range("1871-01-31", "1956-12-31", freq="ME")
    series = series.loc["1871-01-31":"1956-12-31"].reindex(expected)
    documented_gap = pd.date_range("1914-08-31", "1914-11-30", freq="ME")
    missing = series.index[series.isna()]
    if not missing.equals(documented_gap):
        raise ValueError(f"Unexpected NBER price-index gaps: {missing.astype(str).tolist()}")
    series = series.interpolate(method="time", limit_area="inside")
    if series.isna().any() or (series <= 0).any():
        raise ValueError("NBER price index remains incomplete or nonpositive.")
    return series.rename("price_index")


def build_composite_price_index(
    schwert_price_returns: pd.Series,
    nber_price_index: pd.Series,
    shiller_price_index: pd.Series,
) -> pd.DataFrame:
    """Splice Schwert 1835-70, NBER 1871-1956, Shiller P 1957-1997."""
    pre = (1.0 + schwert_price_returns.astype(float)).cumprod()
    nber = nber_price_index.astype(float).sort_index()
    shiller = pd.to_numeric(shiller_price_index, errors="coerce").dropna().astype(float)
    shiller.index = pd.to_datetime(shiller.index).to_period("M").to_timestamp("M")
    shiller = shiller.loc["1957-01-31":"1997-05-31"].sort_index()
    if (len(pre), len(nber), len(shiller)) != (432, 1032, 485):
        raise ValueError(f"Unexpected source lengths: {len(pre)}, {len(nber)}, {len(shiller)}")
    pre *= float(nber.iloc[0]) / float(pre.iloc[-1])
    nber *= float(pre.iloc[-1]) / float(nber.iloc[0])
    shiller *= float(nber.iloc[-1]) / float(shiller.iloc[0])
    combined = pd.concat([pre, nber, shiller]).sort_index().rename("price_index")
    expected = pd.date_range("1835-01-31", "1997-05-31", freq="ME")
    if not combined.index.equals(expected) or combined.index.has_duplicates:
        raise ValueError("Composite index does not cover every month 1835-1974 exactly once.")
    if (combined <= 0).any() or not np.isfinite(combined.to_numpy()).all():
        raise ValueError("Composite price index contains invalid values.")
    return combined.to_frame()


def main() -> None:
    from data.ensure_cache import ensure_cache
    response = requests.get(SCHWERT_URL, timeout=120)
    response.raise_for_status()
    schwert = parse_schwert_price_returns(response.content)
    nber = load_nber_price_index()
    shiller_path = ensure_cache("shiller_sp500_price_monthly.csv")
    shiller = pd.read_csv(shiller_path, index_col=0, parse_dates=True)
    if "P" not in shiller:
        raise ValueError("Shiller monthly cache has no price-only P column.")
    result = build_composite_price_index(schwert, nber, shiller["P"])
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    result.to_parquet(OUTPUT)
    print(f"Wrote local-only {OUTPUT.name}: {len(result)} rows, {result.index[0].date()} -> {result.index[-1].date()}")
    print("Restricted Schwert source data and composite cache must not be redistributed.")


if __name__ == "__main__":
    main()
