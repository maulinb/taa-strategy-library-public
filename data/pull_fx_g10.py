#!/usr/bin/env python3
"""FRED G10 FX panel builder for the conditional currency momentum strategy.

Downloads, with NO API key (FRED fredgraph.csv endpoint):
  1. Daily spot rates vs USD for the 10 most liquid G10 currencies used by
     Iwanaga & Sakemoto (2025) "Conditional currency momentum portfolios":
     AUD, CAD, DKK, CHF, GBP, JPY, NOK, NZD, SEK, EUR.
     -> data/fx_g10_spot_daily.csv (columns = currency codes, values = USD
     per one unit of foreign currency, log-ready levels).
  2. Monthly 3-month interbank/offered rates for the same 10 countries plus
     the USA (FRED IR3TIB01* panel). Used as the covered-interest-parity
     proxy for 1-month forward discounts: fd_i = r_foreign - r_US.
     -> data/fx_g10_rates3m.csv (columns = currency codes + USA, % p.a.).

Quotations on FRED are mixed (DEXUSEU = USD per EUR; DEXJPUS = JPY per USD),
so series flagged `invert` are reciprocated. Every series is sanity-checked
for plausible magnitude; any violation fails loudly instead of writing a
corrupt cache.

Registered in data/ensure_cache.py under both cache names; a single run
writes both files.
"""

import os
import sys
import time

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SPOT_CSV = os.path.join(HERE, "fx_g10_spot_daily.csv")
RATES_CSV = os.path.join(HERE, "fx_g10_rates3m.csv")

# (FRED id, invert_to_usd_per_foreign, (lo, hi) plausible band for USD/foreign)
SPOT_SERIES = {
    "EUR": ("DEXUSEU", False, (0.50, 2.00)),
    "JPY": ("DEXJPUS", True, (0.004, 0.020)),
    "GBP": ("DEXUSUK", False, (0.90, 2.60)),
    "AUD": ("DEXUSAL", False, (0.40, 1.20)),
    "NZD": ("DEXUSNZ", False, (0.30, 1.60)),
    "CAD": ("DEXCAUS", True, (0.55, 1.10)),
    "CHF": ("DEXSZUS", True, (0.40, 1.60)),
    "SEK": ("DEXSDUS", True, (0.080, 0.200)),
    "NOK": ("DEXNOUS", True, (0.085, 0.220)),
    "DKK": ("DEXDNUS", True, (0.100, 0.220)),
}

# FRED 3-month interbank rate panel (percent per annum, monthly).
RATE_SERIES = {
    "AUD": "IR3TIB01AUM156N",
    "CAD": "IR3TIB01CAM156N",
    "DKK": "IR3TIB01DKM156N",
    "CHF": "IR3TIB01CHM156N",
    "GBP": "IR3TIB01GBM156N",
    "JPY": "IR3TIB01JPM156N",
    "NOK": "IR3TIB01NOM156N",
    "NZD": "IR3TIB01NZM156N",
    "SEK": "IR3TIB01SEM156N",
    "EUR": "IR3TIB01EZM156N",
    "USA": "IR3TIB01USM156N",
}

RATE_BAND = (-5.0, 30.0)  # % p.a.; loud failure outside


def _fetch_fred(series_id, tries=3):
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
    last = None
    for a in range(tries):
        try:
            df = pd.read_csv(url, index_col=0, parse_dates=True)
            s = df.iloc[:, 0]
            s = pd.to_numeric(s, errors="coerce").dropna()
            if len(s) > 100:
                return s.sort_index()
            last = f"too few rows ({len(s)})"
        except Exception as e:  # noqa: BLE001 - retry then fail loudly
            last = str(e)[:120]
        time.sleep(2 * (a + 1))
    raise RuntimeError(f"FRED download failed for {series_id}: {last}")


def build_spot():
    frames = {}
    for ccy, (fid, invert, (lo, hi)) in SPOT_SERIES.items():
        s = _fetch_fred(fid)
        if invert:
            s = 1.0 / s
        med = float(s.median())
        if not (lo < med < hi):
            raise RuntimeError(
                f"Sanity check failed for {ccy} ({fid}): median USD/foreign "
                f"{med:.4f} outside [{lo}, {hi}]. Quotation may have changed; "
                "refusing to write cache."
            )
        frames[ccy] = s
        print(f"  {ccy:3s} {fid:18s} {s.index[0].date()} -> {s.index[-1].date()} n={len(s)}", flush=True)
    px = pd.DataFrame(frames).sort_index()
    # FRED daily FX skips weekends/holidays; forward-fill up to 5 days so a
    # month-end landing on a holiday still resolves. Longer gaps stay NaN and
    # are handled PIT by the strategy (no forward-fill across months).
    px = px.ffill(limit=5)
    # Common sample: EUR (DEXUSEU) starts 1999-01-04; drop leading all-NaN.
    px = px.loc[px.notna().any(axis=1)]
    return px


def build_rates():
    frames = {}
    for ccy, fid in RATE_SERIES.items():
        s = _fetch_fred(fid)
        med = float(s.median())
        if not (RATE_BAND[0] < med < RATE_BAND[1]):
            raise RuntimeError(
                f"Sanity check failed for {ccy} ({fid}): median {med:.2f}% "
                f"outside {RATE_BAND}. Refusing to write cache."
            )
        frames[ccy] = s
        print(f"  {ccy:3s} {fid:22s} {s.index[0].date()} -> {s.index[-1].date()} n={len(s)}", flush=True)
    rt = pd.DataFrame(frames).sort_index()
    return rt


def main():
    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_csv

    print("Downloading FRED G10 FX spot panel...", flush=True)
    spot = build_spot()
    if spot.empty:
        raise SystemExit("[pull_fx_g10] spot panel empty; not writing cache.")
    atomic_write_csv(spot, SPOT_CSV)
    print(f"wrote {SPOT_CSV} {spot.shape}", flush=True)
    print("Downloading FRED 3m rate panel...", flush=True)
    rates = build_rates()
    if rates.empty:
        raise SystemExit("[pull_fx_g10] rates panel empty; not writing cache.")
    atomic_write_csv(rates, RATES_CSV)
    print(f"wrote {RATES_CSV} {rates.shape}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
