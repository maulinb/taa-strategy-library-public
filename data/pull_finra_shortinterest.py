#!/usr/bin/env python3
"""Pull FINRA short-sale activity and cache it for the short-interest strategy.

WHAT THIS BUILDS
----------------
data/finra_shortinterest.parquet — daily panel, MultiIndex columns
(field, ticker), fields = short_volume, total_volume, for every ticker that
was ever an S&P 500 member (see data/investable_universe.ever_members).
Index = trade date (DatetimeIndex).

WHY SHORT-SALE *VOLUME* AND NOT SHORT *INTEREST* (honest source note)
--------------------------------------------------------------------
The task was to use FINRA's twice-monthly consolidated short-interest
(position) data. On 2026-10-13 we attempted each free route and documented
the outcome:

1. FINRA api.finra.org EquityShortInterest (group/otcMarket) — WORKS
   keyless (HTTP 200, verified live 2026-10-13), but returns ONLY OTC
   securities (marketCategoryCode 'u', e.g. AAALF). FINRA Rule 4560
   requires members to report short positions in *OTC* equities; the
   NMS-scoped dataset (equityMarket/equityShortInterest) requires
   registered FINRA Query API credentials (401 keyless, verified by a
   third party 2026-08). All S&P 500 names are NMS-listed, so this feed
   is empty for our universe.
2. FINRA short-interest download page — same OTC scope, one rolling
   year online.
3. NYSE bulk per-security short interest — NOT published free. The
   public archive (https://ftp.nyse.com/NYSEGroupConsolidatedShortInterest/)
   holds only exchange-summary workbooks (4 rows per file), verified
   live 2026-10-13.
4. NASDAQ bulk short interest — secured FTP, paid product
   (https://www.nasdaq.com/products/data/equities/short-interest).

So there is NO free, keyless, historical, per-security short-interest
*position* feed for NMS stocks. The implemented fallback is FINRA's
Reg SHO **daily short-sale volume** feed — free, keyless, per-security,
NMS, daily since 2010:

    https://cdn.finra.org/equity/regsho/daily/CNMSshvolYYYYMMDD.txt
    (Consolidated NMS; from 2018-08-01)
    https://cdn.finra.org/equity/regsho/daily/{FNYX,FNSQ}shvolYYYYMMDD.txt
    (FINRA/NYSE + FINRA/NASDAQ TRFs, summed; before 2018-08-01)

Columns: Date|Symbol|ShortVolume|ShortExemptVolume|TotalVolume|Market
(pre-2010 files lack ShortExemptVolume). Volumes may be fractional
(split-adjusted). The strategy turns this *flow* into a short-demand
proxy: trailing-63-trading-day short_volume / total_volume, which is the
"Heavily shorted" sort of Boehmer, Jones & Zhang (2008) — their paper
uses short-selling *activity*, not positions. The deviation from the
Asquith-Pathak-Ritter position-based measure is flagged in
strategy_shortinterest.py (LABELED RECONSTRUCTION).

PIT / PUBLICATION LAG
---------------------
FINRA posts each day's file by 6:00pm ET on the trade date itself, so at
a month-end signal time (M's close) the file for M is NOT yet published.
The strategy therefore ends its trailing window at M minus one trading
day: PIT lag = 1 trading day. (True short-interest prints lag ~2 weeks;
we do not have them — documented, not fudged.)

COVERAGE CAVEATS
----------------
- These files cover trades *reported to a TRF/ADF/ORF* (off-exchange
  prints). Short sales executed on-exchange are not included — the
  proxy understates total shorting, consistently across names.
- Pre-2018 we sum the FINRA/NYSE (FNYX) and FINRA/NASDAQ (FNSQ) TRF
  files; the ADF's volume is negligible per FINRA. The Chicago TRF
  launched in 2018, so FNYX+FNSQ is the complete TRF set before then.
- Symbols use '/' for class shares (BRK/B); normalized to '-' to match
  the price panel convention (BRK-B). A numeric trailer line at file
  end is skipped.

BUILDER CONTRACT
----------------
Registered in data/ensure_cache.py BUILDERS as
"finra_shortinterest.parquet": "pull_finra_shortinterest.py".
Default run is incremental: loads the existing cache (if any) and pulls
only missing trade dates. --force wipes and rebuilds from 2010-01-01.

Usage:
    python3 data/pull_finra_shortinterest.py [--force] [--workers N]
                                             [--start YYYY-MM-DD]
"""

import argparse
import concurrent.futures
import os
import sys
import urllib.error
import urllib.request

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))  # repo root
from data.investable_universe import ever_members  # noqa: E402

CACHE = os.path.join(HERE, "finra_shortinterest.parquet")
BASE = "https://cdn.finra.org/equity/regsho/daily"
START_DEFAULT = "2010-01-01"
CNMS_CUTOVER = pd.Timestamp("2018-08-01")  # consolidated files start here
UA = {"User-Agent": "Mozilla/5.0 (taa-repo research pull)"}


def _norm(sym: str) -> str:
    return sym.strip().upper().replace("/", "-").replace(".", "-")


def _urls_for(day: pd.Timestamp):
    s = day.strftime("%Y%m%d")
    if day >= CNMS_CUTOVER:
        return [f"{BASE}/CNMSshvol{s}.txt"]
    return [f"{BASE}/FNYXshvol{s}.txt", f"{BASE}/FNSQshvol{s}.txt"]


def _fetch(url: str):
    """Return list of (symbol, short_vol, total_vol); [] on 404."""
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=60) as r:
            text = r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return []
        raise
    lines = [ln for ln in text.splitlines() if "|" in ln]
    if not lines:
        return []
    header = [h.strip() for h in lines[0].split("|")]
    try:
        i_sym = header.index("Symbol")
        i_short = header.index("ShortVolume")
        i_tot = header.index("TotalVolume")
    except ValueError:
        return []
    out = []
    for ln in lines[1:]:
        parts = ln.split("|")
        if len(parts) <= max(i_sym, i_short, i_tot):
            continue
        try:
            out.append((parts[i_sym], float(parts[i_short]), float(parts[i_tot])))
        except ValueError:
            continue
    return out


def _fetch_day(day: pd.Timestamp, tickers: set):
    """Aggregate one trade date across its TRF files -> {ticker: (s, t)}."""
    agg = {}
    for url in _urls_for(day):
        try:
            rows = _fetch(url)
        except Exception as e:  # network hiccup: log, treat as missing
            print(f"  WARN {day.date()} {url.split('/')[-1]}: {type(e).__name__} {str(e)[:80]}", flush=True)
            rows = []
        for sym, s, t in rows:
            n = _norm(sym)
            if n not in tickers:
                continue
            if n in agg:
                agg[n][0] += s
                agg[n][1] += t
            else:
                agg[n] = [s, t]
    return day, agg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="wipe the cache and rebuild from --start")
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--start", default=START_DEFAULT)
    args = ap.parse_args()

    tickers = {_norm(t) for t in ever_members("sp500")}
    print(f"S&P 500 ever-members: {len(tickers)} tickers", flush=True)

    have = set()
    frames = []
    if os.path.exists(CACHE) and not args.force and os.path.getsize(CACHE):
        old = pd.read_parquet(CACHE)
        have = set(old.index)
        frames.append(old)
        print(
            f"Resuming: {len(have)} trade dates already cached ({min(have).date()} -> {max(have).date()})", flush=True
        )
    elif args.force and os.path.exists(CACHE):
        os.remove(CACHE)
        print("  --force: existing cache removed", flush=True)

    start = max(pd.Timestamp(args.start), max(have) + pd.Timedelta(days=1) if have else pd.Timestamp(args.start))
    days = pd.bdate_range(start, pd.Timestamp.today().normalize())
    days = [d for d in days if d not in have]
    print(
        f"Pulling {len(days)} trade dates "
        f"({days[0].date() if len(days) else '-'} -> "
        f"{days[-1].date() if len(days) else '-'}) "
        f"with {args.workers} workers ...",
        flush=True,
    )
    print("NOTE: one-time full build; incremental runs afterwards are fast.", flush=True)

    if days:
        agg = {}
        done = 0
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
            futs = {ex.submit(_fetch_day, d, tickers): d for d in days}
            for fut in concurrent.futures.as_completed(futs):
                day, rows = fut.result()
                done += 1
                if rows:
                    agg[day] = rows
                if done % 200 == 0:
                    print(f"  ... {done}/{len(days)} days ({len(agg)} with data)", flush=True)
        print(f"Done: {len(agg)}/{len(days)} days returned data", flush=True)
        if agg:
            recs = [(d, t, v[0], v[1]) for d, rows in agg.items() for t, v in rows.items()]
            df = pd.DataFrame(recs, columns=["date", "ticker", "short_volume", "total_volume"])
            piv = df.pivot_table(index="date", columns="ticker", values=["short_volume", "total_volume"], aggfunc="sum")
            piv.columns = pd.MultiIndex.from_tuples([(f, t) for f, t in piv.columns], names=["field", "ticker"])
            piv = piv.sort_index()
            frames.append(piv)

    if not frames:
        raise RuntimeError("No data pulled and no cache present — check network access to cdn.finra.org")
    full = pd.concat(frames).sort_index()
    full = full.loc[~full.index.duplicated(keep="last")]
    if full.empty:
        raise SystemExit("[pull_finra_shortinterest] empty panel; not writing parquet (prior cache left intact).")
    import sys

    sys.path.insert(0, HERE)
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(full, CACHE)
    n_tickers = full.columns.get_level_values("ticker").nunique()
    print(
        f"Wrote {CACHE}: {len(full)} trade dates x {n_tickers} tickers "
        f"({full.index[0].date()} -> {full.index[-1].date()})",
        flush=True,
    )
    return CACHE


if __name__ == "__main__":
    main()
