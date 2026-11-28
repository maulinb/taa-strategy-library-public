#!/usr/bin/env python3
"""Build data/commshock_<KEY>_daily.csv for the 10-commodity CommShock universe.

Consumer: strategy_commshock.py (Quantpedia "commodity inflation-shock"
momentum, promoted 2026-10-22 from
research/sandbox/sandbox_strategy_commshock.py, which read the same files
from research/sandbox/data/).

Each file is the raw yfinance download frame for one ticker
(start="2008-01-01", auto_adjust=False), saved with its two-row
Price/Ticker header exactly as yfinance returns it — the strategy's
loader reads it with header=[0, 1] and takes Adj Close (falling back
to Close). The 2008 start reproduces the validated sandbox caches
(the earliest cache begins 2008-01-02); downloading from a later start
would change the strategy's warmup and numbers.

KEY is the panel column name: the WEAT file is saved as
commshock_WHEAT_daily.csv (the strategy's panel column is WHEAT; the
live ticker is WEAT).

Tickers: CANE, CPER, CORN, GLD, PALL, PPLT, SLV, SOYB, USO, WEAT.

No credentials needed (Yahoo is public). Fails loudly if Yahoo returns
no data for a ticker — never writes an empty/partial cache.

Usage:
    python3 data/pull_commshock_inputs.py            # build only missing files
    python3 data/pull_commshock_inputs.py --force    # rebuild all 10

Idempotent: existing non-empty files are left untouched unless
--force is passed.
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

# (panel KEY, yahoo ticker)
KEYS = [
    ("CANE", "CANE"),
    ("CPER", "CPER"),
    ("CORN", "CORN"),
    ("GLD", "GLD"),
    ("PALL", "PALL"),
    ("PPLT", "PPLT"),
    ("SLV", "SLV"),
    ("SOYB", "SOYB"),
    ("USO", "USO"),
    ("WHEAT", "WEAT"),
]


def _out(key: str) -> str:
    return os.path.join(HERE, f"commshock_{key}_daily.csv")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output files exist")
    args = ap.parse_args()

    todo = [(k, t) for k, t in KEYS if args.force or not (os.path.exists(_out(k)) and os.path.getsize(_out(k)) > 0)]
    if not todo:
        print("[pull_commshock_inputs] all 10 commshock_*_daily.csv exist; nothing to do. Use --force to rebuild.")
        return 0

    import yfinance as yf
    from atomic_io import atomic_write_csv

    for key, t in todo:
        print(f"[pull_commshock_inputs] downloading {t} from Yahoo (from 2008-01-01) ...", flush=True)
        d = yf.download(t, start="2008-01-01", progress=False)
        if d is None or len(d) == 0:
            raise RuntimeError(
                f"[pull_commshock_inputs] Yahoo returned no data for {t}.\n"
                "Manual step: verify the ticker on finance.yahoo.com, "
                "then re-run: python3 data/pull_commshock_inputs.py --force"
            )
        atomic_write_csv(d, _out(key))
        print(f"[pull_commshock_inputs] wrote {_out(key)}: {len(d)} obs, {d.index[0].date()} -> {d.index[-1].date()}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)
