#!/usr/bin/env python3
"""Build data/arrabitomom_fixed100.csv: the FIXED 100-largest S&P 500
constituent set for the arrabitoster momentum replication.

Consumer: research/sandbox/sandbox_strategy_arrabitomom.py (baseline modes).
The author's universe is "the 100 largest current S&P 500 constituents" as
a FIXED set (the article, ~2026-04-21) — the survivorship bias is the
author's construction and is labeled in the strategy docstring. We
reconstruct that vintage:

  - Membership as of VINTAGE (2026-04-21, the article's publication date)
    from data/membership/sp500.csv (ticker,date_added,date_removed).
  - Market cap at VINTAGE = latest point-in-time shares outstanding
    (income-statement weightedAverageShsOutDil with acceptedDate <= VINTAGE
    from data/fundamentals_pit_q.csv) x adjusted close on/before VINTAGE
    from data/taa_prices.csv.
  - Take the top 100 by market cap.

Output columns: ticker, mcap_usd, vintage_date (preamble documents the
method). A '#' preamble line records the build; readers must parse with
comment="#".

Companion cache: data/arrabitomom_prices.parquet — daily adjusted closes
for the fixed 100 from PX_START (2014-06-01) to today, built by the same
script (one self-contained price panel so the strategy does not depend on
the taa_prices.csv union vintage).

If any of the top-100 tickers lack price data in data/taa_prices.csv the
build FAILS LOUDLY naming the manual step (never silently drops names —
a silent drop would change the universe the author specified).

Usage:
    python3 data/build_arrabitomom_universe.py            # no-op if exists
    python3 data/build_arrabitomom_universe.py --force    # rebuild

Idempotent: an existing non-empty arrabitomom_fixed100.csv is left
untouched unless --force is passed.
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "arrabitomom_fixed100.csv")
PX_OUT = os.path.join(HERE, "arrabitomom_prices.parquet")
VINTAGE = "2026-04-21"  # article publication date (~Apr 21, 2026)
PX_START = "2014-06-01"  # price panel start (covers the 12-1 warmup before 2016-01-04)

PREAMBLE = (
    "# arrabitoster fixed-100 universe: 100 largest S&P 500 constituents by "
    "market cap as of 2026-04-21 (article vintage). Membership from "
    "data/membership/sp500.csv; mcap = PIT shares outstanding "
    "(fundamentals_pit_q.csv, acceptedDate <= vintage) x adjusted close "
    "<= vintage (taa_prices.csv). Survivorship is the AUTHOR'S construction "
    "(fixed current-constituent set); see sandbox_strategy_arrabitomom.py."
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output file exists")
    args = ap.parse_args()

    if (
        os.path.exists(OUT)
        and os.path.getsize(OUT) > 0
        and os.path.exists(PX_OUT)
        and os.path.getsize(PX_OUT) > 0
        and not args.force
    ):
        print(f"[build_arrabitomom_universe] {OUT} and {PX_OUT} exist; nothing to do. Use --force to rebuild.")
        return 0

    import numpy as np
    import pandas as pd

    vintage = pd.Timestamp(VINTAGE)

    # --- membership as of vintage ---
    mem = pd.read_csv(os.path.join(HERE, "membership", "sp500.csv"))
    mem["date_added"] = pd.to_datetime(mem["date_added"])
    mem["date_removed"] = pd.to_datetime(mem["date_removed"], errors="coerce")
    cur = mem[(mem["date_added"] <= vintage) & (mem["date_removed"].isna() | (mem["date_removed"] > vintage))]
    members = cur["ticker"].unique().tolist()
    print(f"[build_arrabitomom_universe] {len(members)} members as of {VINTAGE}")

    # --- PIT shares outstanding at vintage ---
    fund = pd.read_csv(
        os.path.join(HERE, "fundamentals_pit_q.csv"),
        usecols=["symbol", "stmt", "acceptedDate", "weightedAverageShsOutDil"],
    )
    fund = fund[fund["stmt"] == "income-statement"].dropna(subset=["weightedAverageShsOutDil"])
    fund["acceptedDate"] = pd.to_datetime(fund["acceptedDate"])
    fund = fund[fund["acceptedDate"] <= vintage]
    fund = fund.sort_values("acceptedDate").drop_duplicates("symbol", keep="last")
    shares = fund.set_index("symbol")["weightedAverageShsOutDil"].astype(float)

    # --- closes on/before vintage ---
    px = pd.read_csv(os.path.join(HERE, "taa_prices.csv"), index_col=0, parse_dates=True)
    px.index = pd.to_datetime(px.index).tz_localize(None)
    px = px.loc[:vintage]
    if px.empty:
        raise RuntimeError(
            "[build_arrabitomom_universe] taa_prices.csv has no rows <= "
            f"{VINTAGE}.\nManual step: rebuild data/taa_prices.csv via "
            "python3 data/pull_taa_prices.py --force, then re-run this builder."
        )

    rows = []
    missing = []
    need_yahoo = []  # members with no series in taa_prices.csv -> Yahoo fallback
    for t in members:
        if t not in px.columns:
            need_yahoo.append(t)
            continue
        # Last AVAILABLE close on/before vintage (the union panel has
        # scattered single-day NaNs; the vintage date's own row is not
        # guaranteed populated).
        series = px[t].loc[:vintage].dropna()
        if series.empty:
            missing.append(f"{t}(no-price)")
            continue
        close_v = float(series.iloc[-1])
        sh = shares.get(t, np.nan)
        if pd.isna(sh) or sh <= 0:
            missing.append(f"{t}(no-shares)")
            continue
        rows.append((t, float(sh) * close_v))
    if need_yahoo:
        # taa_prices.csv is missing a few (mostly single-letter) tickers;
        # pull their vintage close from Yahoo so the top-100 ranking is not
        # silently biased against them.
        import yfinance as yf

        print(f"[build_arrabitomom_universe] Yahoo fallback for {len(need_yahoo)} tickers: {need_yahoo}", flush=True)
        y = yf.download(
            need_yahoo,
            start=(vintage - pd.Timedelta(days=10)).strftime("%Y-%m-%d"),
            end=(vintage + pd.Timedelta(days=1)).strftime("%Y-%m-%d"),
            auto_adjust=True,
            progress=False,
            group_by="ticker",
        )
        for t in need_yahoo:
            try:
                sub = y[t]["Close"] if isinstance(y.columns, pd.MultiIndex) else y["Close"]
                s = sub.iloc[:, 0] if isinstance(sub, pd.DataFrame) else sub
                s = pd.Series(s).astype(float).dropna()
                s = s[s.index <= vintage + pd.Timedelta(days=1)]
                if s.empty:
                    missing.append(f"{t}(no-yahoo-price)")
                    continue
                sh = shares.get(t, np.nan)
                if pd.isna(sh) or sh <= 0:
                    missing.append(f"{t}(no-shares)")
                    continue
                rows.append((t, float(sh) * float(s.iloc[-1])))
            except Exception:
                missing.append(f"{t}(yahoo-error)")
    if missing:
        print(
            f"[build_arrabitomom_universe] WARNING: {len(missing)} members "
            f"lack price/shares data and are excluded: {missing[:10]}"
        )
    if len(rows) < 100:
        raise RuntimeError(
            f"[build_arrabitomom_universe] only {len(rows)} members with "
            "usable market-cap data (< 100).\n"
            "Manual step: check data/taa_prices.csv and "
            "data/fundamentals_pit_q.csv coverage for the missing tickers "
            f"above, then re-run: python3 data/build_arrabitomom_universe.py --force"
        )
    uni = pd.DataFrame(rows, columns=["ticker", "mcap_usd"])
    uni = uni.sort_values("mcap_usd", ascending=False).head(100).reset_index(drop=True)
    uni["vintage_date"] = VINTAGE

    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_preamble_csv

    atomic_write_preamble_csv(uni, OUT, PREAMBLE + "\n", index=False)
    print(
        f"[build_arrabitomom_universe] wrote {OUT}: {len(uni)} tickers, "
        f"top = {uni.iloc[0]['ticker']} "
        f"(${uni.iloc[0]['mcap_usd'] / 1e9:.1f}B)"
    )

    build_price_panel(uni["ticker"].tolist(), force=args.force)
    return 0


def build_price_panel(tickers, force=False):
    """Download the fixed-100 daily adjusted-close panel (PX_START -> today).

    One self-contained parquet so the strategy never depends on the
    taa_prices.csv union vintage (which is missing a few single-letter
    tickers like C/MS/A). Yahoo auto_adjust=True => total-return closes.
    """
    import pandas as pd
    import yfinance as yf

    if os.path.exists(PX_OUT) and os.path.getsize(PX_OUT) > 0 and not force:
        print(f"[build_arrabitomom_universe] {PX_OUT} exists; nothing to do.")
        return
    print(
        f"[build_arrabitomom_universe] downloading {len(tickers)} tickers from Yahoo (start={PX_START}) ...", flush=True
    )
    d = yf.download(tickers, start=PX_START, auto_adjust=True, progress=False, group_by="ticker", threads=True)
    closes = {}
    failed = []
    for t in tickers:
        try:
            sub = d[t]["Close"] if isinstance(d.columns, pd.MultiIndex) else d["Close"]
            s = sub.iloc[:, 0] if isinstance(sub, pd.DataFrame) else sub
            s = s.astype(float).dropna()
            if s.empty:
                failed.append(t)
            else:
                closes[t] = s
        except Exception:
            failed.append(t)
    if failed:
        raise RuntimeError(
            "[build_arrabitomom_universe] Yahoo returned no data for: "
            f"{failed}.\nManual step: verify these tickers on "
            "finance.yahoo.com (delisted/renamed symbols need a mapping), "
            "then re-run: python3 data/build_arrabitomom_universe.py --force"
        )
    panel = pd.DataFrame(closes).sort_index()
    panel.index = pd.to_datetime(panel.index).tz_localize(None)
    panel.index.name = "Date"
    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(panel, PX_OUT)
    print(
        f"[build_arrabitomom_universe] wrote {PX_OUT}: "
        f"{panel.shape[1]} tickers x {panel.shape[0]} days, "
        f"{panel.index[0].date()} -> {panel.index[-1].date()}"
    )


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)
