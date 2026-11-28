#!/usr/bin/env python3
"""Build data/newfound_macro.csv — macro input for the Newfound
(2019) macro-and-momentum factor-rotation sandbox strategy.

Sources (public FRED fredgraph.csv endpoint, no API key):
  - CFNAI: Chicago Fed National Activity Index (monthly).

Output: CSV, month-end DatetimeIndex, single column ``cfnai``.

Deliberately CFNAI-ONLY, and deliberately loud about why. The
post's macro rule uses three indicators (PMI, CFNAI, ADS):
  - PMI (ISM Manufacturing): FRED deleted all 22 ISM Report on
    Business series in June 2016
    (fred.stlouisfed.org/news/2016/06/
    institute-for-supply-management-data-to-be-removed-from-fred),
    and the ISM series endpoint now returns an error page.
    No free FRED replacement exists.
  - ADS (Aruoba-Diebold-Scotti, Philadelphia Fed): the
    Philly Fed download endpoint returns a bot-challenge page
    to headless fetches in this environment, so no ADS series
    can be pulled here without a browser session.
A three-indicator blended portfolio therefore CANNOT be built
from this cache, and the strategy does not pretend otherwise:
it runs the paper-faithful single-indicator CFNAI mode plus
the momentum modes, and labels the missing PMI/ADS legs as a
deviation. If PMI/ADS series are ever vendored manually, add
them as columns here and extend the strategy — do not silently
substitute a different indicator for PMI or ADS.

Requires: internet. No credentials.

Usage:
    python3 data/pull_newfound_macro.py            # no-op if cache exists
    python3 data/pull_newfound_macro.py --force    # rebuild even if present
"""

import argparse
import os
import urllib.request

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "newfound_macro.csv")


def _fred(sid, timeout=60):
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"
    req = urllib.request.Request(url)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        text = r.read().decode("utf-8")
    lines = text.strip().splitlines()
    if not lines or not lines[0].startswith("observation_date"):
        raise RuntimeError(
            f"[pull_newfound_macro] FRED series {sid} did not return CSV "
            "(series may be retired or the endpoint blocked the fetch). "
            "Manual step: download the series from FRED and write "
            "data/newfound_macro.csv with columns date,cfnai."
        )
    dates, vals = [], []
    for line in lines[1:]:
        d, v = line.split(",", 1)
        dates.append(d)
        vals.append(float(v) if v.strip() not in ("", ".") else float("nan"))
    s = pd.Series(vals, index=pd.to_datetime(dates), name=sid).sort_index()
    return s.dropna()


def build(force=False):
    if not force and os.path.exists(OUT) and os.path.getsize(OUT) > 0:
        print(f"[pull_newfound_macro] {OUT} exists; nothing to do.")
        return OUT
    print("[pull_newfound_macro] fetching FRED CFNAI ...")
    cfna = _fred("CFNAI").resample("ME").last()
    cfna.index = cfna.index.astype("datetime64[ns]")
    out = pd.DataFrame({"cfnai": cfna})
    out.index.name = "date"
    out.to_csv(OUT)
    print(f"[pull_newfound_macro] wrote {OUT} ({out.index[0].date()} -> {out.index[-1].date()}, {len(out)} months).")
    return OUT


if __name__ == "__main__":
    _ap = argparse.ArgumentParser()
    _ap.add_argument("--force", action="store_true")
    _args = _ap.parse_args()
    build(force=_args.force)
