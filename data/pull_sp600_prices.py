#!/usr/bin/env python3
"""Build data/sp600_prices.parquet: daily CLOSE-only panel for S&P 600 members.

Mirror of data/pull_sp500_prices.py, but for the S&P SmallCap 600
ever-member universe (the sp500 script covers current members only;
this one covers ever_members("sp600") because the TR OHLCV builder
needs total-return closes for every name in data/sp600_ohlcv.parquet,
which is an ever-member panel).

Consumers: data/build_ohlcv_tr.py (total-return OHLCV panels for the
O'Shaughnessy strategies). Other strategies may read it the same way
they read data/sp500_prices.parquet.

Recipe mirrors data/pull_sp500_prices.py exactly:
    yf.download(syms, start="2019-01-01", auto_adjust=True)["Close"]
in batches of 100, with Yahoo's dash convention (BRK-B) mapped back to
the membership-file dot convention (BRK.B) on output.

SOURCE: Yahoo Finance, auto_adjust=True (adjusted = total-return close),
2019-01-01 -> now. Close-only panel; open/high/low/volume live in the
separate data/sp600_ohlcv.parquet (built by data/pull_ohlcv.py).

No credentials needed (Yahoo is public).

Usage:
    python3 data/pull_sp600_prices.py            # no-op if panel exists
    python3 data/pull_sp600_prices.py --force    # rebuild even if it exists

Idempotent: an existing non-empty sp600_prices.parquet is left untouched
unless --force is passed.
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))  # repo root for data.investable_universe
OUT = os.path.join(HERE, "sp600_prices.parquet")
START = "2019-01-01"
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
            f"[pull_sp600_prices] {OUT} exists ({os.path.getsize(OUT)} bytes); nothing to do. Use --force to rebuild."
        )
        return 0

    import pandas as pd

    from data.investable_universe import ever_members

    members = sorted(set(ever_members("sp600")))
    print(
        f"[pull_sp600_prices] {len(members)} S&P 600 ever-members; "
        f"downloading from Yahoo in batches of {BATCH} "
        f"(start={START}) ...",
        flush=True,
    )

    frames = {}
    for i in range(0, len(members), BATCH):
        batch = members[i : i + BATCH]
        frames[i] = _download_batch(batch)
        print(f"[pull_sp600_prices]   batch {i // BATCH + 1}/{(len(members) + BATCH - 1) // BATCH} done", flush=True)
    px = pd.concat(frames.values(), axis=1)
    px = px.loc[:, ~px.columns.duplicated()]
    # Drop all-NaN columns (names Yahoo has no history for) -- they would
    # otherwise count as "covered" while carrying no data.
    all_nan = [c for c in px.columns if px[c].notna().sum() == 0]
    px = px.drop(columns=all_nan)
    # Restore membership-file dot convention (BRK-B -> BRK.B).
    inv = {s.replace(".", "-"): s for s in members}
    px.columns = [inv.get(s, s) for s in px.columns]
    px.index = pd.to_datetime(px.index).tz_localize(None)
    px = px.sort_index()
    if px.empty:
        raise RuntimeError(
            "[pull_sp600_prices] Yahoo downloads returned no data.\n"
            "Manual step: check network access to query1.finance.yahoo.com, "
            "then re-run: python3 data/pull_sp600_prices.py --force"
        )
    missing = len(members) - len(px.columns)
    if missing > 0:
        print(
            f"[pull_sp600_prices] WARNING: {missing} members returned no Yahoo data (delisted/renamed names land here)."
        )
    if len(px.columns) < len(members) // 2:
        raise RuntimeError(
            f"[pull_sp600_prices] only {len(px.columns)}/{len(members)} members "
            "have Yahoo data -- suspiciously low (rate limit?); refusing to write a "
            "hole-filled panel. Wait and re-run with --force."
        )

    from atomic_io import atomic_write_parquet

    atomic_write_parquet(px, OUT)
    print(f"[pull_sp600_prices] wrote {OUT}: shape {px.shape}, {px.index[0].date()} -> {px.index[-1].date()}")
    return 0


def _download_batch(batch, tries=2, base_sleep=60, allow_partial=False):
    """yf.download with retry. A rate-limited (HTTP 429) batch comes back
    as all-NaN columns rather than an exception -- but ever-members
    include delisted names Yahoo no longer serves, so a moderate empty
    fraction is expected, not a rate limit. A 429 signature is a
    NEARLY-EMPTY batch (>90%); retry only on that, then accept the
    partial batch; main() drops all-NaN columns and reports the
    coverage."""
    import time

    import pandas as pd
    import yfinance as yf

    cl = None
    for t in range(tries):
        d = yf.download(batch, start=START, auto_adjust=True, progress=False, threads=True)
        cl = d["Close"] if isinstance(d.columns, pd.MultiIndex) else d.to_frame()
        empty = [c for c in cl.columns if cl[c].notna().sum() == 0]
        if len(empty) <= int(len(batch) * 0.9):
            return cl
        print(
            f"[pull_sp600_prices]   {len(empty)}/{len(batch)} empty "
            f"(rate limit?); retry {t + 1}/{tries} in {base_sleep * (t + 1)}s",
            flush=True,
        )
        time.sleep(base_sleep * (t + 1))
    if allow_partial and cl is not None:
        print("[pull_sp600_prices]   keeping partial batch (repair mode)", flush=True)
        return cl
    empty = [c for c in cl.columns if cl[c].notna().sum() == 0]
    print(
        f"[pull_sp600_prices]   WARNING: accepting partial batch: "
        f"{len(empty)}/{len(batch)} empty (delisted names stay empty)",
        flush=True,
    )
    return cl


def _repair():
    import pandas as pd

    px = pd.read_parquet(OUT)
    empty = [c for c in px.columns if px[c].notna().sum() == 0]
    print(f"[pull_sp600_prices] repair: {len(empty)} all-NaN columns", flush=True)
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
    print(f"[pull_sp600_prices] repair done; {left} all-NaN columns remain")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)
