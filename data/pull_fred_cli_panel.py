#!/usr/bin/env python3
"""Rebuild data/fred_cli_panel.csv: 17-country OECD CLI panel from FRED.

Consumer: strategy_growthcycle.load_cli_panel(cache_path=
"data/fred_cli_panel.csv", start="1985-01-01"), which reads
    pd.read_csv(cache_path, index_col=0, parse_dates=True)
and expects one column per country code (US, DE, JP, ...) of monthly
OECD Composite Leading Indicator (amplitude-adjusted, normalized, SA)
values; the strategy then computes the diffusion share
(# countries CLI[t] > CLI[t-1]) with a 1-month publication lag.

The 17 country-code -> FRED-series mappings are NOT hardcoded here: they
are parsed (via ast, read-only, no import) from the GGCEM_CLI_SERIES dict
in strategy_growthcycle.py, so the builder can never drift from the
consumer. (Importing the strategy would trigger its data pulls; ast
avoids that.)

Source: FRED per-series pulls via
fred.stlouisfed.org/graph/fredgraph.csv?id=<SID> (no API key; urllib
default User-Agent — custom UAs get throttled to timeout). Native FRED
monthly dates (month-start).

Output: DATE (YYYY-MM-DD, month-start) + one column per country code,
monthly = last observation of the month (all 17 series are monthly, so
this is a no-op resample kept for uniformity).

DATA-VINTAGE CAVEAT: FRED serves REVISED current CLI values, not
real-time vintages. The strategy docstring already flags this: BestFolio's
real-time replay cuts the card's Sharpe 1.24 -> 0.79; our backtest uses
revised vintages (documented, not corrected).

DATA COVERAGE CAVEAT (verified Oct 2026): FRED's OECD-CLI mirrors are
STALE — 11 of the 17 series end 2024-01-01, 6 (NL/BE/AT/CH/SE/NO) end
2022-11-01; the OECD stopped updating the FRED feed. The strategy's
validation window is unaffected, but for current-vintage CLI use
data/pull_oecd_cli.py (OECD SDMX direct, current to 2026-09).

No credentials needed (public FRED).

Usage:
    python3 data/pull_fred_cli_panel.py           # no-op if data/fred_cli_panel.csv exists
    python3 data/pull_fred_cli_panel.py --force   # rebuild even if the file exists
"""

import argparse
import ast
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
OUT = os.path.join(HERE, "fred_cli_panel.csv")
STRATEGY = os.path.join(REPO, "strategy_growthcycle.py")

# NOTE: no custom User-Agent — fred.stlouisfed.org slow-lorises non-default
# UAs (verified: custom UA -> read timeout; urllib default -> 200).


def read_cli_series(strategy_path=STRATEGY):
    """Parse GGCEM_CLI_SERIES out of strategy_growthcycle.py (read-only).

    Uses ast so the strategy module is never imported (importing it could
    trigger data pulls -> infinite regress when the panel is missing).
    Returns {country_code: fred_series_id}.
    """
    src = open(strategy_path).read()
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            names = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if "GGCEM_CLI_SERIES" in names:
                return ast.literal_eval(node.value)
    raise RuntimeError(f"GGCEM_CLI_SERIES dict not found in {strategy_path}")


def fetch_series(sid, timeout=60):
    """Pull one FRED series via fredgraph.csv -> monthly-last Series."""
    from io import StringIO

    import pandas as pd

    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"
    req = urllib.request.Request(url)  # default UA (see NOTE above)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            text = r.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code} for {url}") from e
    except Exception as e:
        raise RuntimeError(f"{type(e).__name__}: {e} for {url}") from e
    df = pd.read_csv(StringIO(text))
    date_col, val_col = df.columns[0], df.columns[1]
    df[date_col] = pd.to_datetime(df[date_col])
    df[val_col] = pd.to_numeric(df[val_col], errors="coerce")
    df = df.dropna(subset=[val_col]).sort_values(date_col)
    if df.empty:
        raise RuntimeError(f"fred:{sid}: no usable observations")
    s = df.set_index(date_col)[val_col]
    m = s.resample("ME").last()
    m.index = m.index.strftime("%Y-%m-01")  # month-start stamp
    return m


def main(force=False):
    import pandas as pd

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not force:
        print(
            f"[pull_fred_cli_panel] {OUT} exists ({os.path.getsize(OUT)} bytes); nothing to do. Use --force to rebuild."
        )
        return 0

    mapping = read_cli_series()
    print(f"[pull_fred_cli_panel] {len(mapping)} countries from strategy_growthcycle.GGCEM_CLI_SERIES")
    frames = {}
    for cc, sid in mapping.items():
        m = fetch_series(sid)
        m.name = cc
        frames[cc] = m
        print(f"[pull_fred_cli_panel] {cc} ({sid}): {len(m)} months, {m.index[0]}..{m.index[-1]}", flush=True)

    panel = pd.DataFrame(frames).sort_index()
    panel.index.name = "DATE"
    if panel.empty:
        raise RuntimeError("[pull_fred_cli_panel] empty panel")
    from atomic_io import atomic_write_csv

    atomic_write_csv(panel, OUT)
    print(f"[pull_fred_cli_panel] wrote {OUT} ({len(panel)} rows, {panel.index[0]}..{panel.index[-1]})")
    print("[pull_fred_cli_panel] CAVEAT: REVISED (not real-time-vintage) OECD CLI values — see docstring.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output file exists")
    args = ap.parse_args()
    try:
        main(force=args.force)
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)
