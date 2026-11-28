#!/usr/bin/env python3
"""Rebuild data/treasury_inputs.csv: term spread + ETF month-end panel.

Consumer: strategy_treasuryreturns.load_treasury_inputs(tickers,
cache_path="data/treasury_inputs.csv"):
    df = pd.read_csv(cache_path, index_col=0, parse_dates=True)
expects a month-end DataFrame with columns [spread, ief, spy, gsci].

Construction (faithful to load_treasury_inputs):
  - spread = (DGS10 - DGS3MO), last observation of each month, from
    1985-01-01 (FRED daily yields; via fredgraph.csv, no key — the
    strategy used pandas_datareader, same FRED source).
  - ief/spy/gsci = month-end closes (auto_adjust=True) of the registry's
    bond_asset / equity_asset / commodity_asset roles, from 1995-01-01,
    via yfinance (public; no key).

The role->ticker mapping is NOT hardcoded here: it is parsed (via ast,
read-only, no import) from TREASURYRET_MODE_REGISTRY in
strategy_treasuryreturns.py. The column rename (role -> ief/spy/gsci)
mirrors the strategy's own rename.

Output: month-end DatetimeIndex, columns spread,ief,spy,gsci. ETF columns
are NaN before each fund's inception (committed file: ief from 2002-07,
spy from 1993-01, gsci NaN throughout early years).

DATA-VINTAGE CAVEAT: FRED daily yields are revised rarely; the yield
spread is effectively point-in-time. ETF closes are adjusted for splits/
distributions (auto_adjust=True) — same as the strategy's own pull.

Requires: yfinance (pip install yfinance). No credentials needed.

Usage:
    python3 data/pull_treasury_inputs.py           # no-op if data/treasury_inputs.csv exists
    python3 data/pull_treasury_inputs.py --force   # rebuild even if the file exists
"""

import argparse
import ast
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
OUT = os.path.join(HERE, "treasury_inputs.csv")
STRATEGY = os.path.join(REPO, "strategy_treasuryreturns.py")

# role -> output column, mirroring the strategy's rename in load_treasury_inputs
ROLE_COLS = {"bond_asset": "ief", "equity_asset": "spy", "commodity_asset": "gsci"}


def read_registry_tickers(strategy_path=STRATEGY):
    """Parse TREASURYRET_MODE_REGISTRY tickers (read-only, ast)."""
    src = open(strategy_path).read()
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            names = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if "TREASURYRET_MODE_REGISTRY" in names:
                reg = ast.literal_eval(node.value)
                mode = next(iter(reg))
                return reg[mode]["tickers"]
    raise RuntimeError(f"TREASURYRET_MODE_REGISTRY not found in {strategy_path}")


def fred_daily(sid, timeout=60):
    """Pull a FRED daily series via fredgraph.csv -> DatetimeIndex Series."""
    from io import StringIO

    import pandas as pd

    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"
    req = urllib.request.Request(url)  # default UA (custom UAs get throttled)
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
    return df.set_index(date_col)[val_col]


def main(force=False):
    import pandas as pd

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not force:
        print(
            f"[pull_treasury_inputs] {OUT} exists "
            f"({os.path.getsize(OUT)} bytes); nothing to do. Use --force to rebuild."
        )
        return 0

    try:
        import yfinance as yf
    except ImportError as e:
        raise RuntimeError(
            "[pull_treasury_inputs] yfinance is not installed (pip install yfinance), cannot fetch ETF prices."
        ) from e

    tickers = read_registry_tickers()
    print(f"[pull_treasury_inputs] registry tickers: {tickers}")

    dgs10 = fred_daily("DGS10")
    dgs3m = fred_daily("DGS3MO")
    spread = (dgs10 - dgs3m).resample("ME").last().rename("spread")
    spread = spread[spread.index >= "1985-01-01"]
    print(f"[pull_treasury_inputs] spread: {len(spread)} months, {spread.index[0].date()}..{spread.index[-1].date()}")

    dl_tickers = [tickers[r] for r in ("bond_asset", "equity_asset", "commodity_asset", "cash_asset")]
    px = yf.download(dl_tickers, start="1995-01-01", auto_adjust=True, progress=False)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px_m = px.resample("ME").last().rename(columns={tickers[r]: c for r, c in ROLE_COLS.items()})
    empty_roles = [c for c in ROLE_COLS.values() if c not in px_m.columns or px_m[c].dropna().empty]
    if empty_roles:
        raise RuntimeError(
            f"[pull_treasury_inputs] Yahoo returned no data for {empty_roles}; not writing a partial cache."
        )
    px_m = px_m[[c for c in ROLE_COLS.values()]]

    df = pd.concat([spread, px_m], axis=1).sort_index()
    if df.empty:
        raise RuntimeError("[pull_treasury_inputs] empty panel")
    from atomic_io import atomic_write_csv

    atomic_write_csv(df, OUT)
    print(f"[pull_treasury_inputs] wrote {OUT} ({len(df)} rows, {df.index[0].date()}..{df.index[-1].date()})")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output file exists")
    args = ap.parse_args()
    try:
        main(force=args.force)
    except RuntimeError as e:
        print(
            f"{e}\nManual step: build the monthly panel by hand — "
            f"term spread = FRED DGS10 minus DGS3MO (month-end), plus "
            f"month-end closes of the registry's bond/equity/commodity "
            f"assets — and save as {OUT} with columns spread,ief,spy,gsci.",
            file=sys.stderr,
        )
        sys.exit(1)
