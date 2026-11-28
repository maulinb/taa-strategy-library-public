#!/usr/bin/env python3
"""Build data/sp500_removed_prices.parquet: daily CLOSE panel for REMOVED S&P 500 members.

Mirror of data/pull_sp500_prices.py, but for ever_members("sp500") MINUS
current members — i.e. names that were in the index but left (acquired,
bankrupt, demoted, renamed). The current-member panel
(data/sp500_prices.parquet) plus this panel covers the full ever-member
universe in data/sp500_ohlcv.parquet.

Consumers: data/build_ohlcv_tr.py (total-return OHLCV panels for the
O'Shaughnessy strategies). Yahoo retains history for delisted tickers,
so most removed names return full series; names with no Yahoo data are
reported and skipped (their OHLCV rows stay price-only in the TR panel).

Recipe mirrors data/pull_sp500_prices.py exactly:
    yf.download(syms, start="2015-01-01", auto_adjust=True)["Close"]
in batches of 100, with Yahoo's dash convention (BRK-B) mapped back to
the membership-file dot convention (BRK.B) on output.

SOURCE: Yahoo Finance, auto_adjust=True (adjusted = total-return close),
2015-01-01 -> now. Close-only panel.

No credentials needed (Yahoo is public).

Usage:
    python3 data/pull_sp500_removed_prices.py            # no-op if panel exists
    python3 data/pull_sp500_removed_prices.py --force    # rebuild even if it exists

Idempotent: an existing non-empty sp500_removed_prices.parquet is left
untouched unless --force is passed.
"""

import argparse
import datetime
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))  # repo root for data.investable_universe
OUT = os.path.join(HERE, "sp500_removed_prices.parquet")
START = "2015-01-01"
BATCH = 100


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output file exists")
    args = ap.parse_args()

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        print(
            f"[pull_sp500_removed_prices] {OUT} exists ({os.path.getsize(OUT)} bytes); "
            "nothing to do. Use --force to rebuild."
        )
        return 0

    import pandas as pd

    from data.investable_universe import ever_members, members_on

    today = datetime.date.today().isoformat()
    current = set(members_on("sp500", today))
    members = sorted(set(ever_members("sp500")) - current)
    print(
        f"[pull_sp500_removed_prices] {len(members)} removed S&P 500 "
        f"members; downloading from Yahoo in batches of {BATCH} "
        f"(start={START}) ...",
        flush=True,
    )

    frames = {}
    for i in range(0, len(members), BATCH):
        batch = members[i : i + BATCH]
        frames[i] = _download_batch(batch)
        print(
            f"[pull_sp500_removed_prices]   batch {i // BATCH + 1}/{(len(members) + BATCH - 1) // BATCH} done",
            flush=True,
        )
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
            "[pull_sp500_removed_prices] Yahoo downloads returned no data.\n"
            "Manual step: check network access to query1.finance.yahoo.com, "
            "then re-run: python3 data/pull_sp500_removed_prices.py --force"
        )
    missing = len(members) - len(px.columns)
    if missing > 0:
        print(
            f"[pull_sp500_removed_prices] WARNING: {missing} members returned no Yahoo data "
            "(delisted/renamed names land here; they stay price-only in the TR panel)."
        )
    # Floor on the tickers the TR builder actually needs (OHLCV-panel
    # names not in the current-member panel), NOT on all removed members:
    # most of the 674 removed names predate the OHLCV panel (2015+) and
    # are irrelevant to it. First run: 269/674 members had data, which
    # tripped the old all-members floor even though the needed set was
    # well covered.
    try:
        ohlcv = pd.read_parquet(os.path.join(HERE, "sp500_ohlcv.parquet"))
        cur = pd.read_parquet(os.path.join(HERE, "sp500_prices.parquet"))
        needed = set(ohlcv["Close"].columns) - set(cur.columns)
        covered = needed & set(px.columns)
        print(
            f"[pull_sp500_removed_prices] TR-needed coverage: {len(covered)}/{len(needed)} "
            "OHLCV-panel removed names have Yahoo data"
        )
        if len(covered) < len(needed) // 2:
            raise RuntimeError(
                f"[pull_sp500_removed_prices] only {len(covered)}/{len(needed)} TR-needed "
                "names have Yahoo data -- suspiciously low (rate limit?); refusing to "
                "write a hole-filled panel. Wait and re-run with --force."
            )
    except FileNotFoundError:
        if len(px.columns) < len(members) // 2:
            raise RuntimeError(
                f"[pull_sp500_removed_prices] only {len(px.columns)}/{len(members)} members "
                "have Yahoo data -- suspiciously low (rate limit?); refusing to write a "
                "hole-filled panel. Wait and re-run with --force."
            ) from None

    from atomic_io import atomic_write_parquet

    atomic_write_parquet(px, OUT)
    print(f"[pull_sp500_removed_prices] wrote {OUT}: shape {px.shape}, {px.index[0].date()} -> {px.index[-1].date()}")
    return 0


def _download_batch(batch, tries=2, base_sleep=60):
    """yf.download with retry. A rate-limited (HTTP 429) batch comes back
    as all-NaN columns rather than an exception -- but for REMOVED
    members many names are genuinely gone from Yahoo (delisted long ago),
    so a high empty fraction is expected, not a rate limit. A 429
    signature is a NEARLY-EMPTY batch (>90%); genuinely-delisted
    batches run 40-70% empty. Retry only on the 429 signature, then
    accept the partial batch and let main() report the coverage. Never
    raise here: aborting would discard all completed batches."""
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
            f"[pull_sp500_removed_prices]   {len(empty)}/{len(batch)} empty "
            f"(rate limit?); retry {t + 1}/{tries} in {base_sleep * (t + 1)}s",
            flush=True,
        )
        time.sleep(base_sleep * (t + 1))
    empty = [c for c in cl.columns if cl[c].notna().sum() == 0]
    print(
        f"[pull_sp500_removed_prices]   WARNING: accepting partial batch: "
        f"{len(empty)}/{len(batch)} empty (delisted names stay empty)",
        flush=True,
    )
    return cl


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)
