#!/usr/bin/env python3
"""Build data/grdg_cta_proxy.csv: daily RYMFX adjusted close (total return).

Consumer: research/sandbox/sandbox_strategy_goldenratiodualgate.py — the
managed-futures (DBMF) sleeve of the BestFolio "Golden Ratio Dual Gate"
strategy. DBMF launched 2019-05-08; BestFolio's own backtest splices the
Barclay BTOP50 index for the pre-2019 sleeve. BTOP50 daily values are not
freely downloadable, so our documented substitute is RYMFX (Rydex Managed
Futures Strategy Fund, inception 2007-03-30, daily NAV on Yahoo from
2007-04-02) — a live managed-futures mutual fund covering the entire
2008-04-04 -> 2019-05-07 pre-DBMF window. The strategy chains RETURNS
(RYMFX daily returns before 2019-05-08, DBMF after), so no level splice is
needed; the docstring in the strategy file labels this substitution.

Read with pd.read_csv(path, index_col=0, parse_dates=True).iloc[:, 0].

SOURCE: Yahoo Finance RYMFX, start 2007-01-01, auto_adjust=True
(adjusted = total-return close; mutual-fund distributions reinvested).

DATA-VINTAGE CAVEAT: mutual-fund NAVs post after market close; Yahoo
stamps them to the trade date. Adjusted closes are revised when
distributions are declared — fine for return math.

No credentials needed (Yahoo is public).

Usage:
    python3 data/pull_grdg_inputs.py            # no-op if CSV exists
    python3 data/pull_grdg_inputs.py --force    # rebuild even if it exists

Idempotent: an existing non-empty grdg_cta_proxy.csv is left untouched
unless --force is passed.
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "grdg_cta_proxy.csv")
TICKER = "RYMFX"
START = "2007-01-01"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output file exists")
    args = ap.parse_args()

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        print(f"[pull_grdg_inputs] {OUT} exists ({os.path.getsize(OUT)} bytes); nothing to do. Use --force to rebuild.")
        return 0

    import pandas as pd
    import yfinance as yf

    print(f"[pull_grdg_inputs] downloading {TICKER} from Yahoo (start={START}) ...", flush=True)
    d = yf.download(TICKER, start=START, auto_adjust=True, progress=False)
    if isinstance(d.columns, pd.MultiIndex):
        s = d["Close"]
        s = s.iloc[:, 0] if isinstance(s, pd.DataFrame) else s
    else:
        s = d["Close"] if "Close" in d.columns else d.iloc[:, 0]
    s = s.astype(float).dropna()
    s.index = pd.to_datetime(s.index).tz_localize(None)
    s = s.sort_index()
    if s.empty:
        raise RuntimeError(
            "[pull_grdg_inputs] Yahoo returned no RYMFX data.\n"
            "Manual step: verify RYMFX (Rydex Managed Futures Strategy Fund) "
            "on finance.yahoo.com, then re-run: "
            "python3 data/pull_grdg_inputs.py --force"
        )

    s.index.name = "Date"  # header line becomes "Date,RYMFX"
    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_csv

    atomic_write_csv(s.rename(TICKER), OUT, header=True, date_format="%Y-%m-%d")
    print(f"[pull_grdg_inputs] wrote {OUT}: {len(s)} obs, {s.index[0].date()} -> {s.index[-1].date()}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)
