#!/usr/bin/env python3
"""Build data/taa_prices.csv: daily Yahoo adjusted-close panel for the TAA union frame.

Consumers: run_all_strategies.py (the shared union price frame, built via
data_loader.load_prices_with_fallback(union) writing to this path),
strategy_stockmom.py (BIL month-ends via load_bil_monthly),
strategy_defcyc.py (__main__ validation). Format: CSV, first column "Date",
remaining columns = tickers, daily adjusted closes (Yahoo auto_adjust=True),
read with pd.read_csv(path, index_col=0, parse_dates=True).

Ticker universe: the union of every "tickers" dict/list collected (read-only,
via ast — modules are never imported) from:
  - each strategy_*.py MODE_REGISTRY "tickers" dict (role -> actual ticker;
    per-algorithm ticker roles, per Maulin's standing convention), plus
    module-level _TICKERS dicts, UNIVERSE / INVESTABLE lists;
  - portfolios.py "tickers" lists (the lazy portfolios);
  - research sandbox extras: RSST, XS2D.L and DBMF.L (BestFolio HAA return stacking).
This mirrors how run_all_strategies.py assembles its union, without importing
the whole library. The panel is a superset of any single run's need — each
consumer slices its own tickers.

SOURCE: Yahoo Finance (yfinance), start 1980-01-01, auto_adjust=True
(adjusted = total-return close). Downloaded in batches of 50; tickers that
return nothing (FRED series names that leak into registries, dead symbols)
are dropped and listed. Weekend rows are kept (the raw Yahoo calendar; the
runner drops them in-memory).

DATA-VINTAGE CAVEAT: Yahoo adjusted closes are revised for splits/dividends
after the fact (fine for return math). The union is recomputed at build time,
so re-running after new strategies are added grows the panel. Crypto pairs
(BTC-USD/ETH-USD) trade weekends — their weekend bars are in the CSV;
consumers that care (run_all_strategies) drop weekend rows after load.

No credentials needed (Yahoo is public).

Usage:
    python3 data/pull_taa_prices.py            # no-op if CSV exists
    python3 data/pull_taa_prices.py --force    # rebuild even if it exists

Idempotent: an existing non-empty taa_prices.csv is left untouched unless
--force is passed.
"""

import argparse
import ast
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
OUT = os.path.join(HERE, "taa_prices.csv")
START = "1980-01-01"
BATCH = 50
JUNK = {"ME", "D", "M", "A", "N", "N/A", "DATE", "CASH"}
# Research sandbox additions: HAA + return-stacking (BestFolio).
RESEARCH_EXTRA_TICKERS = {"RSST", "XS2D.L", "DBMF.L"}
# Same ticker-shape regex as run_all_strategies.py: registry "tickers" dicts
# sometimes hold descriptive strings (e.g. "11 SPDR SECTOR ETFS (...)") as
# values — those must not reach Yahoo.
TICKER_RE = re.compile(r"^\^?[A-Z][A-Z0-9.\-^=/]{0,12}$")


def collect_tickers():
    """Union of strategy registry tickers + portfolio tickers (ast, read-only)."""
    found = set()

    def grab(node):
        if isinstance(node, ast.Dict):
            for k, v in zip(node.keys, node.values, strict=True):
                if isinstance(k, ast.Constant) and k.value == "tickers":
                    if isinstance(v, ast.Dict):
                        for vv in v.values:
                            if isinstance(vv, ast.Constant) and isinstance(vv.value, str):
                                found.add(vv.value)
                    elif isinstance(v, (ast.List, ast.Tuple, ast.Set)):
                        for e in v.elts:
                            if isinstance(e, ast.Constant) and isinstance(e.value, str):
                                found.add(e.value)
        for ch in ast.iter_child_nodes(node):
            grab(ch)

    for p in glob.glob(os.path.join(REPO, "strategy_*.py")) + [os.path.join(REPO, "portfolios.py")]:
        try:
            tree = ast.parse(open(p).read())
        except (SyntaxError, OSError):
            continue
        grab(tree)
    found |= RESEARCH_EXTRA_TICKERS
    return sorted({t for t in found if t not in JUNK and t.upper() != "CASH" and TICKER_RE.match(t)})


def download(tickers):
    import pandas as pd
    import yfinance as yf

    frames = {}
    for i in range(0, len(tickers), BATCH):
        batch = tickers[i : i + BATCH]
        d = yf.download(batch, start=START, auto_adjust=True, progress=False, threads=True)
        cl = d["Close"] if isinstance(d.columns, pd.MultiIndex) else d.to_frame()
        cl.columns = [c if isinstance(c, str) else c[1] for c in cl.columns]
        frames[i] = cl
        print(f"[pull_taa_prices]   batch {i // BATCH + 1}/{(len(tickers) + BATCH - 1) // BATCH} done", flush=True)
    px = pd.concat(frames.values(), axis=1)
    px = px.loc[:, ~px.columns.duplicated()]
    px.index = pd.to_datetime(px.index).tz_localize(None)
    return px.sort_index()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output file exists")
    args = ap.parse_args()

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        print(f"[pull_taa_prices] {OUT} exists ({os.path.getsize(OUT)} bytes); nothing to do. Use --force to rebuild.")
        return 0

    tickers = collect_tickers()
    print(f"[pull_taa_prices] {len(tickers)} tickers in union; downloading from Yahoo (start={START}) ...", flush=True)
    px = download(tickers)
    if px.empty:
        raise RuntimeError(
            "[pull_taa_prices] Yahoo downloads returned no data.\n"
            "Manual step: check network access to query1.finance.yahoo.com, "
            "then re-run: python3 data/pull_taa_prices.py --force"
        )
    dead = [c for c in px.columns if px[c].notna().sum() == 0]
    missing = [t for t in tickers if t not in px.columns]
    lost = missing + dead
    if lost:
        print(f"[pull_taa_prices] dropping {len(lost)} tickers with no Yahoo data: {lost}")
    if len(lost) > len(tickers) // 4:
        # A whole 50-ticker batch lost to a rate-limit/outage would land
        # here (>25% of the union); a handful of delisted names never does.
        # Refuse to write a shrunken panel rather than let the runner treat
        # it as the complete universe.
        raise RuntimeError(
            f"[pull_taa_prices] {len(lost)}/{len(tickers)} tickers returned no Yahoo data "
            "(>25% — likely a rate-limit/outage, not delistings); refusing to write a partial panel.\n"
            "Manual step: check network access to query1.finance.yahoo.com, "
            "then re-run: python3 data/pull_taa_prices.py --force"
        )
    if dead:
        px = px.drop(columns=dead)
    px = px.reindex(columns=sorted(px.columns))
    print(f"[pull_taa_prices] panel: {px.shape}, {px.index[0].date()} -> {px.index[-1].date()}")

    out = px.copy()
    out.index.name = "Date"
    from atomic_io import atomic_write_csv

    atomic_write_csv(out, OUT, date_format="%Y-%m-%d")
    print(f"[pull_taa_prices] wrote {OUT}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)
