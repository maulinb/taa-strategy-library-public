#!/usr/bin/env python3
"""Build data/sp500_prices.parquet: daily CLOSE-only panel for current S&P 500 members.

Consumers: strategy_breadth.py (load_constituent_panel), strategy_stockmom.py
(load_stock_panel MAIN_PANEL), strategy_stockpick.py (PANEL_CACHE),
strategy_stockpick_pit.py (main panel for _current universe modes),
strategy_earnings_breadth.py, strategy_defcyc.py (load_constituent_panel).
All read it with pd.read_parquet(...).sort_index(); columns = tickers.

Recipe mirrors strategy_breadth.py's Yahoo fallback exactly:
    yf.download(syms, start="1995-01-01", auto_adjust=True)["Close"]
in batches of 100, with Yahoo's dash convention (BRK-B) mapped back to the
membership-file dot convention (BRK.B) on output. The only difference: the
constituent list comes from data/investable_universe.py members_on("sp500",
today) instead of the legacy data/sp500_constituents.csv (no longer present;
membership CSVs are the maintained source, built by
data/build_index_membership.py).

SOURCE: Yahoo Finance, auto_adjust=True (adjusted = total-return close),
1995-01-01 -> now. Close-only panel; open/high/low/volume live in the
separate data/sp500_ohlcv.parquet (built by data/pull_ohlcv.py).

SURVIVORSHIP NOTE: this panel holds CURRENT members only (Maulin's standing
clarification: PIT membership means algos trade what's actually in the index,
so this is not a bias so much as a data-coverage statement). Delisted/removed
names live in data/sp500_pit_prices.parquet (built by
data/pull_sp500_pit_prices.py); the stockmom/stockpick_pit loaders overlay
the two. Tickers added to the index after the build are absent until --force
rebuild.

No credentials needed (Yahoo is public).

Usage:
    python3 data/pull_sp500_prices.py            # no-op if panel exists
    python3 data/pull_sp500_prices.py --force    # rebuild even if it exists

Idempotent: an existing non-empty sp500_prices.parquet is left untouched
unless --force is passed.
"""

import argparse
import datetime
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))  # repo root for data.investable_universe
OUT = os.path.join(HERE, "sp500_prices.parquet")
START = "1995-01-01"
BATCH = 100


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repair", action="store_true", help="re-download only all-NaN columns of an existing panel")
    ap.add_argument("--force", action="store_true", help="rebuild even if the output file exists")
    args = ap.parse_args()

    if args.repair and os.path.exists(OUT):
        return _repair()
    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        print(
            f"[pull_sp500_prices] {OUT} exists ({os.path.getsize(OUT)} bytes); nothing to do. Use --force to rebuild."
        )
        return 0

    import pandas as pd

    from data.investable_universe import members_on

    today = datetime.date.today().isoformat()
    members = sorted(set(members_on("sp500", today)))
    print(
        f"[pull_sp500_prices] {len(members)} current S&P 500 members as of "
        f"{today}; downloading from Yahoo in batches of {BATCH} "
        f"(start={START}) ...",
        flush=True,
    )

    frames = {}
    for i in range(0, len(members), BATCH):
        batch = members[i : i + BATCH]
        frames[i] = _download_batch(batch)
        print(f"[pull_sp500_prices]   batch {i // BATCH + 1}/{(len(members) + BATCH - 1) // BATCH} done", flush=True)
    px = pd.concat(frames.values(), axis=1)
    px = px.loc[:, ~px.columns.duplicated()]
    # Restore membership-file dot convention (BRK-B -> BRK.B).
    inv = {s.replace(".", "-"): s for s in members}
    px.columns = [inv.get(s, s) for s in px.columns]
    px.index = pd.to_datetime(px.index).tz_localize(None)
    px = px.sort_index()
    if px.empty:
        raise RuntimeError(
            "[pull_sp500_prices] Yahoo downloads returned no data.\n"
            "Manual step: check network access to query1.finance.yahoo.com, "
            "then re-run: python3 data/pull_sp500_prices.py --force"
        )
    missing = len(members) - len(px.columns)
    if missing > 0:
        print(
            f"[pull_sp500_prices] WARNING: {missing} members returned no Yahoo data (delisted/renamed names land here)."
        )

    from atomic_io import atomic_write_parquet

    atomic_write_parquet(px, OUT)
    print(f"[pull_sp500_prices] wrote {OUT}: shape {px.shape}, {px.index[0].date()} -> {px.index[-1].date()}")
    return 0


def _download_batch(batch, tries=4, base_sleep=60, allow_partial=False):
    """yf.download with retry. A rate-limited (HTTP 429) batch comes back
    as all-NaN columns rather than an exception; previously those were
    written to the panel silently (114 empty members incl. AAPL/AMZN)."""
    import time

    import pandas as pd
    import yfinance as yf

    cl = None
    for t in range(tries):
        d = yf.download(batch, start=START, auto_adjust=True, progress=False, threads=True)
        cl = d["Close"] if isinstance(d.columns, pd.MultiIndex) else d.to_frame()
        empty = [c for c in cl.columns if cl[c].notna().sum() == 0]
        if len(empty) < max(1, len(batch) // 10):
            return cl
        print(
            f"[pull_sp500_prices]   {len(empty)}/{len(batch)} empty "
            f"(rate limit?); retry {t + 1}/{tries} in {base_sleep * (t + 1)}s",
            flush=True,
        )
        time.sleep(base_sleep * (t + 1))
    if allow_partial and cl is not None:
        print("[pull_sp500_prices]   keeping partial batch (repair mode)", flush=True)
        return cl
    raise RuntimeError(
        f"[pull_sp500_prices] batch still empty after {tries} "
        f"tries ({batch[0]}..{batch[-1]}); not writing a panel "
        "with silent all-NaN columns."
    )


def _repair():
    import pandas as pd

    px = pd.read_parquet(OUT)
    empty = [c for c in px.columns if px[c].notna().sum() == 0]
    print(f"[pull_sp500_prices] repair: {len(empty)} all-NaN columns", flush=True)
    for i in range(0, len(empty), BATCH):
        batch = empty[i : i + BATCH]
        try:
            cl = _download_batch([s.replace(".", "-") for s in batch], allow_partial=True)
        except RuntimeError as e:
            print(e, flush=True)
            continue
        cl.columns = [c.replace("-", ".") for c in cl.columns]
        cl.index = pd.to_datetime(cl.index).tz_localize(None)
        for c in cl.columns:
            if c in px.columns and cl[c].notna().any():
                px[c] = cl[c].reindex(px.index)
        from atomic_io import atomic_write_parquet

        atomic_write_parquet(px.sort_index(), OUT)  # save after every batch
    left = sum(px[c].notna().sum() == 0 for c in px.columns)
    print(f"[pull_sp500_prices] repair done; {left} all-NaN columns remain")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)
