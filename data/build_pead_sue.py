#!/usr/bin/env python3
"""Build data/pead_sue.parquet: (months x symbols) SUE + quarter-end panels.

SUE_q = (EPS_q - EPS_{q-4}) / std(seasonal EPS diffs over prior 8 qtrs),
forward-filled by availability date (quarter-end + 45d) onto month-ends —
no lookahead by construction.

Source: data/fundamentals_quarterly.csv (registered) and
data/sp500_prices.parquet (registered, for the month calendar).
Extracted from strategy_pead.load_sue_panel() (#5 follow-up): a data builder
must not live inside a strategy module. strategy_pead imports build_panels()
back from here.

Run: python3 data/build_pead_sue.py
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from ensure_cache import ensure_cache  # noqa: E402

OUT = os.path.join(HERE, "pead_sue.parquet")
REPORT_LAG_DAYS = 45  # quarter usable 45 days after quarter-end


def _symbol_sue(df, symbol):
    """SUE series for one symbol, indexed by availability date (qe + 45d)."""
    inc = df[(df["symbol"] == symbol) & (df["stmt"] == "income-statement")].copy()
    inc = inc.sort_values("date").drop_duplicates("date", keep="last")
    if len(inc) < 12:
        return None, None
    eps = pd.to_numeric(inc["netIncome"], errors="coerce") / pd.to_numeric(
        inc["weightedAverageShsOut"], errors="coerce"
    )
    eps = eps.replace([np.inf, -np.inf], np.nan)
    qe = inc["date"].reset_index(drop=True)
    eps = eps.reset_index(drop=True)
    if eps.isna().all():
        return None, None
    diff = eps - eps.shift(4)  # seasonal EPS diff
    std = diff.rolling(8).std()  # std of prior 8 diffs
    # rolling(8).std() at position t uses diffs t-7..t; paper uses the 8
    # diffs ENDING at t-1 -> shift by 1 for strict no-lookahead
    sue = diff / std.shift(1)
    sue = sue.replace([np.inf, -np.inf], np.nan)
    avail = qe + pd.to_timedelta(REPORT_LAG_DAYS, unit="D")
    out = pd.DataFrame({"sue": sue.values, "qe": qe.values}, index=avail.values)
    out = out.dropna(subset=["sue"]).sort_index()
    out = out[~out.index.duplicated(keep="last")]
    if out.empty:
        return None, None
    return out["sue"], out["qe"]


def build_panels():
    """Return (sue_panel, qe_panel) DataFrames."""
    fund_path = ensure_cache("fundamentals_quarterly.csv")
    close_path = ensure_cache("sp500_prices.parquet")
    df = pd.read_csv(fund_path)
    df["date"] = pd.to_datetime(df["date"])
    symbols = sorted(df["symbol"].unique())
    close = pd.read_parquet(close_path).sort_index()
    months = close[close.notna().any(axis=1)].resample("ME").last().index

    sue_cols, qe_cols = {}, {}
    for sym in symbols:
        sue_s, qe_s = _symbol_sue(df, sym)
        if sue_s is None:
            continue
        # forward-fill the latest AVAILABLE SUE onto month-ends (no lookahead)
        sue_cols[sym] = sue_s.reindex(months, method="ffill")
        qe_cols[sym] = qe_s.reindex(months, method="ffill")
    sue_panel = pd.DataFrame(sue_cols, index=months)
    qe_panel = pd.DataFrame(qe_cols, index=months)
    # cross-sectional winsorization at 1%/99% per month (standard)
    lo = sue_panel.quantile(0.01, axis=1)
    hi = sue_panel.quantile(0.99, axis=1)
    sue_panel = sue_panel.clip(lower=lo, upper=hi, axis=0)
    return sue_panel, qe_panel


def build():
    """Build (or refresh) data/pead_sue.parquet. Idempotent."""
    if os.path.exists(OUT) and os.path.getsize(OUT) > 0:
        print(f"{OUT} exists; nothing to do.")
        return OUT
    sue_panel, qe_panel = build_panels()
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(pd.concat({"sue": sue_panel, "qe": qe_panel}, axis=1), OUT)
    print(f"Wrote {OUT}")
    return OUT


if __name__ == "__main__":
    build()
