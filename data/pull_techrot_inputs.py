#!/usr/bin/env python3
"""Build data/techrot_<TICKER>_daily.csv for the 18-name TechRot universe.

Consumer: strategy_techrot.py (AlphaPilot "Tech Stock Momentum Rotation
with Trend Filter and Volatility Brakes", promoted 2026-10-21 from
research/sandbox/sandbox_strategy_techrot.py, which read the same files
from research/sandbox/data/).

Each file is the raw yfinance download frame for one ticker
(start="2015-01-01", auto_adjust=False), saved with its two-row
Price/Ticker header exactly as yfinance returns it — the strategy's
loader reads it with header=[0, 1] and takes Adj Close (falling back
to Close). Adjusted closes are total-return-ish (split/dividend
adjusted by Yahoo). The 2015 start reproduces the validated sandbox
caches exactly (every file begins 2015-01-02 except PLTR, which
incepted 2020-09-30); downloading full history instead would change
the strategy's start date and numbers.

Tickers: AAPL, MSFT, GOOGL, AMZN, META, NVDA, TSLA, AVGO, AMD, ORCL,
NOW, PLTR, COST, NFLX, QCOM, MU, INTC, SMH.

No credentials needed (Yahoo is public). Fails loudly if Yahoo returns
no data for a ticker — never writes an empty/partial cache.

Usage:
    python3 data/pull_techrot_inputs.py            # build only missing files
    python3 data/pull_techrot_inputs.py --force    # rebuild all 18

Idempotent: existing non-empty files are left untouched unless
--force is passed.
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

TICKERS = [
    "AAPL",
    "MSFT",
    "GOOGL",
    "AMZN",
    "META",
    "NVDA",
    "TSLA",
    "AVGO",
    "AMD",
    "ORCL",
    "NOW",
    "PLTR",
    "COST",
    "NFLX",
    "QCOM",
    "MU",
    "INTC",
    "SMH",
]


def _out(ticker: str) -> str:
    return os.path.join(HERE, f"techrot_{ticker}_daily.csv")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output files exist")
    args = ap.parse_args()

    todo = [t for t in TICKERS if args.force or not (os.path.exists(_out(t)) and os.path.getsize(_out(t)) > 0)]
    if not todo:
        print("[pull_techrot_inputs] all 18 techrot_*_daily.csv exist; nothing to do. Use --force to rebuild.")
        return 0

    import yfinance as yf
    from atomic_io import atomic_write_csv

    for t in todo:
        print(f"[pull_techrot_inputs] downloading {t} from Yahoo (from 2015-01-01) ...", flush=True)
        d = yf.download(t, start="2015-01-01", progress=False)
        if d is None or len(d) == 0:
            raise RuntimeError(
                f"[pull_techrot_inputs] Yahoo returned no data for {t}.\n"
                "Manual step: verify the ticker on finance.yahoo.com, "
                "then re-run: python3 data/pull_techrot_inputs.py --force"
            )
        atomic_write_csv(d, _out(t))
        print(f"[pull_techrot_inputs] wrote {_out(t)}: {len(d)} obs, {d.index[0].date()} -> {d.index[-1].date()}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)
