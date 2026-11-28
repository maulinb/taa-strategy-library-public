#!/usr/bin/env python3
"""Build the US CPI cache for the EqER carry strategy.

Writes ONE file:
  data/eqercarry_us_cpi.csv -- monthly US CPI, all items, NSA
  (FRED CPIAUCSL, 1947-01 -> present), two columns:
  observation_date, CPI_US

Why a separate cache: the repo's OECD MEI macro panel
(data/countrymom_macro.csv) carries CPI for the nine foreign G-10
economies but has NO US CPI column, and the real exchange rate
q_it = log(S_it) + log(P_it) - log(P_US,t) needs the US deflator.
Source is FRED's public fredgraph.csv endpoint (no API key), the
same endpoint data/pull_fx_g10.py uses. Values are sanity-checked
(median in a plausible band, no gaps > 3 months); any violation
fails loudly instead of writing a corrupt cache.

Usage: python3 data/pull_eqercarry_us_cpi.py [--force]
Re-run to refresh; without --force it no-ops when the cache exists.
"""

import os
import sys
import time

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_CSV = os.path.join(HERE, "eqercarry_us_cpi.csv")
FRED_ID = "CPIAUCSL"
URL = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={FRED_ID}"


def fetch(tries=3):
    last = None
    for a in range(tries):
        try:
            df = pd.read_csv(URL, index_col=0, parse_dates=True)
            s = pd.to_numeric(df.iloc[:, 0], errors="coerce").dropna()
            if len(s) > 100:
                return s.sort_index()
            last = f"too few rows ({len(s)})"
        except Exception as e:  # noqa: BLE001 - retry then fail loudly
            last = str(e)[:120]
        time.sleep(2 * (a + 1))
    raise RuntimeError(f"FRED download failed for {FRED_ID}: {last}")


def main():
    if "--force" not in sys.argv and os.path.exists(OUT_CSV) and os.path.getsize(OUT_CSV) > 0:
        print("[pull_eqercarry_us_cpi] cache exists; use --force to rebuild")
        return
    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_csv

    print(f"[pull_eqercarry_us_cpi] fetching {FRED_ID} ...", flush=True)
    s = fetch()
    med = float(s.median())
    if not (50.0 < med < 400.0):
        raise RuntimeError(
            f"[pull_eqercarry_us_cpi] sanity check failed: median CPI "
            f"{med:.1f} outside (50, 400); refusing to write cache."
        )
    gaps = s.index.to_series().diff().dt.days.dropna()
    if (gaps > 95).any():
        raise RuntimeError("[pull_eqercarry_us_cpi] gap > 3 months in CPI series; refusing to write cache.")
    out = pd.DataFrame({"CPI_US": s})
    out.index.name = "observation_date"
    atomic_write_csv(out, OUT_CSV)
    print(f"[pull_eqercarry_us_cpi] wrote {OUT_CSV} {s.index[0].date()} -> {s.index[-1].date()} n={len(s)}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
