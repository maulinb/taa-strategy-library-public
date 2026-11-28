#!/usr/bin/env python3
"""Build data/finlabmombreadth_<TICKER>_daily.csv for the FinLabMomBreadth ETFs.

Consumer: strategy_finlabmombreadth.py (FinLab "US Momentum Strategy",
promoted 2026-10-22 from research/sandbox/sandbox_strategy_finlabmombreadth.py,
which read the same files from research/sandbox/data/).

Each file is the raw yfinance download frame for one ticker
(start="2007-01-01", auto_adjust=False), saved with its two-row
Price/Ticker header exactly as yfinance returns it — the strategy's
loader reads it with header=[0, 1] and takes Adj Close (falling back
to Close). The 2007 start reproduces the validated sandbox caches
(QQQ/IEF/GLD/SHY begin 2007-01-03; TECL incepted 2008-12 and TQQQ
2010-02, so their files begin at inception).

Tickers: TQQQ, TECL (3x leveraged tech, risk-on), QQQ (gate),
IEF, GLD, SHY (defensive sleeve).

No credentials needed (Yahoo is public). Fails loudly if Yahoo returns
no data for a ticker — never writes an empty/partial cache.

Usage:
    python3 data/pull_finlabmombreadth_inputs.py            # build only missing files
    python3 data/pull_finlabmombreadth_inputs.py --force    # rebuild all 6

Idempotent: existing non-empty files are left untouched unless
--force is passed.

NOTE (promotion, 2026-10-22): this builder must be registered in
data/ensure_cache.py (one line per cache, mapping each
finlabmombreadth_<T>_daily.csv to pull_finlabmombreadth_inputs.py)
by the promotion coordinator — the strategy calls ensure_cache() for
all six files and will fail loudly until the registrations land and
the caches exist. The caches in the promotion tree are the validated
sandbox copies, present on disk and gitignored (data/*.csv).
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

TICKERS = ["TQQQ", "TECL", "QQQ", "IEF", "GLD", "SHY"]


def _out(ticker: str) -> str:
    return os.path.join(HERE, f"finlabmombreadth_{ticker}_daily.csv")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output files exist")
    args = ap.parse_args()

    todo = [t for t in TICKERS if args.force or not (os.path.exists(_out(t)) and os.path.getsize(_out(t)) > 0)]
    if not todo:
        print(
            "[pull_finlabmombreadth_inputs] all 6 finlabmombreadth_*_daily.csv "
            "exist; nothing to do. Use --force to rebuild."
        )
        return 0

    import yfinance as yf
    from atomic_io import atomic_write_csv

    for t in todo:
        print(f"[pull_finlabmombreadth_inputs] downloading {t} from Yahoo (from 2007-01-01) ...", flush=True)
        d = yf.download(t, start="2007-01-01", progress=False)
        if d is None or len(d) == 0:
            raise RuntimeError(
                f"[pull_finlabmombreadth_inputs] Yahoo returned no data for {t}.\n"
                "Manual step: verify the ticker on finance.yahoo.com, "
                "then re-run: python3 data/pull_finlabmombreadth_inputs.py --force"
            )
        atomic_write_csv(d, _out(t))
        print(
            f"[pull_finlabmombreadth_inputs] wrote {_out(t)}: {len(d)} obs, {d.index[0].date()} -> {d.index[-1].date()}"
        )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)
