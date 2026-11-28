#!/usr/bin/env python3
"""Build the Economic Policy Uncertainty monthly index into data/epu.csv.

Source: Baker-Bloom-Davis US EPU, policyuncertainty.com, free CSV.

Downloads the daily EPU series
(https://www.policyuncertainty.com/media/All_Daily_Policy_Data.csv,
1985-01-01 -> present) and aggregates to monthly month-end values,
written as date,epu (month-end dates).

REWRITE (Oct 15, 2026, #190, Maulin: "use real data"): the previous
adapter copied a user-local master file (~/workspace/user/files/data/
epu.csv) that does not exist in fresh clones or CI, and the upstream
monthly CSV 404s. The daily CSV downloads fine. History now starts 1985
(not 1900); strategy_sentiment_canary.py docstring updated accordingly.

Download retries transient failures with exponential backoff (follows
the #169 fmp_get pattern); raises loudly when retries are exhausted —
never silently skips data.

Usage:
    python3 data/pull_epu.py          # no-op if output exists
    python3 data/pull_epu.py --force  # re-download and rebuild
"""

import argparse
import io
import os
import sys
import time
import urllib.error
import urllib.request

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "epu.csv")

DAILY_URL = "https://www.policyuncertainty.com/media/All_Daily_Policy_Data.csv"

# Retry policy (follows #169 fmp_get pattern): retry transient failures
# with exponential backoff, fail loudly when exhausted.
MAX_RETRIES = int(os.environ.get("EPU_MAX_RETRIES", "6"))
BASE_DELAY = float(os.environ.get("EPU_BASE_DELAY", "5"))
MAX_DELAY = float(os.environ.get("EPU_MAX_DELAY", "120"))


def _is_retryable(exc):
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code == 429 or 500 <= exc.code < 600
    return isinstance(exc, urllib.error.URLError)


def _retry_delay(exc, attempt):
    if isinstance(exc, urllib.error.HTTPError) and exc.code == 429:
        try:
            retry_after = exc.headers.get("Retry-After") if exc.headers else None
        except Exception:
            retry_after = None
        if retry_after:
            try:
                return max(int(float(retry_after)), 1)
            except (ValueError, TypeError):
                pass
        return min(30 * (2**attempt), MAX_DELAY)
    return min(BASE_DELAY * (2**attempt), MAX_DELAY)


def download_daily():
    """Download the daily EPU CSV with retry/backoff; return raw bytes."""
    req = urllib.request.Request(DAILY_URL, headers={"User-Agent": "muse-epu/1.0"})
    last = None
    for attempt in range(MAX_RETRIES):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return resp.read()
        except Exception as e:
            last = e
            if not _is_retryable(e) or attempt == MAX_RETRIES - 1:
                raise
            wait = _retry_delay(e, attempt)
            print(f"[pull_epu] download: {e} — retry {attempt + 1}/{MAX_RETRIES} in {wait:.0f}s", flush=True)
            time.sleep(wait)
    raise last  # pragma: no cover — loop always raises on last attempt


def build_monthly(raw):
    """Parse daily CSV, aggregate to monthly month-end values."""
    df = pd.read_csv(io.BytesIO(raw))
    cols = {c.strip().lower(): c for c in df.columns}
    day_c = cols.get("day")
    mon_c = cols.get("month")
    yr_c = cols.get("year")
    val_c = None
    for key in ("daily_policy_index", "policy_index", "epu"):
        if key in cols:
            val_c = cols[key]
            break
    if not all([day_c, mon_c, yr_c, val_c]):
        raise RuntimeError(
            f"[pull_epu] unrecognized daily schema {list(df.columns)} — expected day,month,year,daily_policy_index"
        )
    df["date"] = pd.to_datetime(
        df[yr_c].astype(int).astype(str)
        + "-"
        + df[mon_c].astype(int).astype(str)
        + "-"
        + df[day_c].astype(int).astype(str)
    )
    df = df.dropna(subset=["date", val_c]).sort_values("date")
    df = df.drop_duplicates(subset=["date"], keep="last")
    monthly = df.set_index("date")[val_c].resample("ME").last().dropna()
    out = pd.DataFrame({"date": monthly.index, "epu": monthly.values})
    return out


def verify(df):
    if len(df) < 30:
        raise RuntimeError(f"[pull_epu] only {len(df)} monthly rows (need >=30).")
    if (df["epu"] <= 0).any():
        raise RuntimeError("[pull_epu] non-positive EPU values found.")
    print(f"[pull_epu] verified: {len(df)} months, {df['date'].min().date()}..{df['date'].max().date()}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="re-download even if the output file exists")
    args = ap.parse_args()

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        print(f"[pull_epu] {OUT} exists ({os.path.getsize(OUT)} bytes); nothing to do. Use --force to re-download.")
        return 0

    print(f"[pull_epu] downloading {DAILY_URL} ...", flush=True)
    try:
        raw = download_daily()
    except Exception as e:
        raise RuntimeError(
            f"[pull_epu] download failed after {MAX_RETRIES} attempts: "
            f"{type(e).__name__}: {e}\n"
            "Manual step: download "
            "https://www.policyuncertainty.com/media/"
            "All_Daily_Policy_Data.csv by hand, save it as "
            f"{OUT}.daily.csv, and re-run with --force. "
            "Never invent values."
        ) from e
    print(f"[pull_epu] downloaded {len(raw)} bytes", flush=True)
    df = build_monthly(raw)
    verify(df)
    from atomic_io import atomic_write_csv

    atomic_write_csv(df, OUT, index=False)
    print(f"[pull_epu] wrote {OUT}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)
