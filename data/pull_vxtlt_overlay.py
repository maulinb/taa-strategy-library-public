#!/usr/bin/env python3
"""Build data/vxtlt_overlay_cache.csv: daily panel for the Delta-VXTLT
bond-volatility overlay on a 60/40 portfolio (QuantSeeker 2026-10-04;
underlying paper Kodithyala & Rebonato 2026, SSRN 7526798).

Columns: Date, SPY, TLT, VXTLT, MOVE, DTB3
  SPY, TLT  -- Yahoo adjusted closes (total return), start 2002-01-01.
  MOVE      -- Yahoo ^MOVE close (ICE BofA MOVE Index). Yahoo's history
               starts 2002-11-12 (the index itself goes back to 1988;
               the pre-2002 stretch is not available free -- labeled in
               the strategy file).
  VXTLT     -- Cboe VXTLT index close from Cboe's official index-history
               CSV (cdn.cboe.com/.../VXTLT_History.csv), 2004-01-02 ->.
               Yahoo serves only 1d/5d windows for ^VXTLT via yfinance
               (verified 2026-10-22), so the official Cboe file is the
               primary source.
  DTB3      -- FRED DTB3 (3-month T-bill secondary market rate, % p.a.),
               via the FRED fredgraph CSV endpoint (no key needed).

Consumers: research/sandbox/sandbox_strategy_vxtlt_overlay.py (via
data/ensure_cache.py registration "vxtlt_overlay_cache.csv").

Usage:
    python3 data/pull_vxtlt_overlay.py            # no-op if CSV exists
    python3 data/pull_vxtlt_overlay.py --force    # rebuild

Idempotent: an existing non-empty cache is left untouched unless
--force is passed. Fails loudly (never silently degrades) if any
source is unreachable.
"""

import argparse
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "vxtlt_overlay_cache.csv")
START = "2002-01-01"
CBOE_VXTLT_URL = "https://cdn.cboe.com/api/global/us_indices/daily_prices/VXTLT_History.csv"
FRED_DTB3_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DTB3&cosd=2002-01-01"


def _yahoo(tickers):
    import pandas as pd
    import yfinance as yf

    d = yf.download(tickers, start=START, auto_adjust=True, progress=False, threads=False)
    if isinstance(d.columns, pd.MultiIndex):
        cl = d["Close"]
    else:
        cl = d[["Close"]]
        cl.columns = tickers[:1]
    cl.index = pd.to_datetime(cl.index).tz_localize(None)
    return cl.sort_index()


class _Resp:
    def __init__(self, text):
        self.text = text


def _get_with_retries(url, label, attempts=3):
    """GET a CSV over HTTPS. Primary: curl subprocess with its DEFAULT
    user-agent -- on 2026-10-22 FRED's CDN slow-walked browser-style
    User-Agents (Mozilla/Chrome UAs read-timed-out at 45-120s via curl,
    requests AND urllib) while the default curl UA fetched the same
    fredgraph URL in ~1s. Fallback: requests with its default UA.
    Do NOT add a browser UA here."""
    import shutil
    import subprocess
    import time

    last = None
    curl = shutil.which("curl")
    for i in range(attempts):
        try:
            if curl:
                p = subprocess.run([curl, "-sL", "--max-time", "90", url], capture_output=True, text=True, timeout=120)
                if p.returncode == 0 and p.stdout.strip():
                    return _Resp(p.stdout)
                raise RuntimeError(f"curl exit {p.returncode}: {p.stderr[:200]}")
            import requests

            r = requests.get(url, timeout=90)
            r.raise_for_status()
            return r
        except Exception as e:  # noqa: BLE001 -- retry any fetch failure
            last = e
            print(f"[pull_vxtlt_overlay] {label} attempt {i + 1}/{attempts} failed: {e}", flush=True)
            time.sleep(5 * (2**i))
    raise RuntimeError(
        f"[pull_vxtlt_overlay] {label} fetch failed after {attempts} "
        f"attempts: {last}\nManual step: download {url} by hand, then "
        "re-run: python3 data/pull_vxtlt_overlay.py --force"
    )


def _cboe_vxtlt():
    import pandas as pd

    r = _get_with_retries(CBOE_VXTLT_URL, "Cboe VXTLT")
    df = pd.read_csv(io.StringIO(r.text))
    df.columns = [c.strip().upper() for c in df.columns]
    df["DATE"] = pd.to_datetime(df["DATE"])
    s = df.set_index("DATE")["VXTLT"].astype(float).sort_index()
    s.index = s.index.tz_localize(None)
    return s


def _fred_dtb3():
    import pandas as pd

    r = _get_with_retries(FRED_DTB3_URL, "FRED DTB3")
    df = pd.read_csv(io.StringIO(r.text))
    df.columns = ["Date", "DTB3"]
    df["Date"] = pd.to_datetime(df["Date"])
    s = df.set_index("Date")["DTB3"]
    s = pd.to_numeric(s, errors="coerce").sort_index()
    s.index = s.index.tz_localize(None)
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild even if the output file exists")
    args = ap.parse_args()

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        print(
            f"[pull_vxtlt_overlay] {OUT} exists ({os.path.getsize(OUT)} bytes); nothing to do. Use --force to rebuild."
        )
        return 0

    print(f"[pull_vxtlt_overlay] downloading SPY/TLT/^MOVE from Yahoo (start={START}) ...", flush=True)
    px = _yahoo(["SPY", "TLT", "^MOVE"])
    px = px.rename(columns={"^MOVE": "MOVE"})
    for col in ("SPY", "TLT", "MOVE"):
        if col not in px or px[col].dropna().empty:
            raise RuntimeError(
                f"[pull_vxtlt_overlay] Yahoo returned no {col} data.\n"
                "Manual step: check network access to "
                "query1.finance.yahoo.com, then re-run: "
                "python3 data/pull_vxtlt_overlay.py --force"
            )

    print("[pull_vxtlt_overlay] downloading VXTLT from Cboe ...", flush=True)
    vxtlt = _cboe_vxtlt()
    if vxtlt.empty:
        raise RuntimeError(
            "[pull_vxtlt_overlay] Cboe VXTLT history CSV was empty.\n"
            f"Manual step: download {CBOE_VXTLT_URL} by hand, then "
            "re-run: python3 data/pull_vxtlt_overlay.py --force"
        )
    px["VXTLT"] = vxtlt

    print("[pull_vxtlt_overlay] downloading DTB3 from FRED ...", flush=True)
    px["DTB3"] = _fred_dtb3()

    px = px.sort_index()
    px.index.name = "Date"
    # Trading calendar = days with both tradable legs present.
    px = px.dropna(subset=["SPY", "TLT"])
    out = px[["SPY", "TLT", "VXTLT", "MOVE", "DTB3"]]

    from atomic_io import atomic_write_csv

    atomic_write_csv(out.reset_index(), OUT, index=False, date_format="%Y-%m-%d")
    print(
        f"[pull_vxtlt_overlay] wrote {OUT}: {len(out)} rows, "
        f"{out.index[0].date()} -> {out.index[-1].date()}; "
        f"VXTLT from {vxtlt.index[0].date()}, "
        f"MOVE from {px['MOVE'].first_valid_index().date()}"
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)
