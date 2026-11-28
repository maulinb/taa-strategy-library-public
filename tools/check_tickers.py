#!/usr/bin/env python3
"""Pre-push check: every ticker declared in strategy files is a valid Yahoo symbol.

Uses tools/collect_tickers.py (static AST scan; NON_TICKERS such as CASH and
FRED series ids are already excluded) and flags:
  (a) bare 3-letter ISO currency codes (CAD, AUD, GBP, ...) -> Yahoo FX form
      (CAD=X is CAD per USD; AUDUSD=X is USD per AUD);
  (b) malformed symbols (lowercase, whitespace, bad '=' / '^' / '.' / '-'
      placement, too long).
  (c) bare USD/EUR when they sit inside an actual ticker list (they are
      ignored as prose/labels elsewhere);
  (d) lowercase symbols in ticker lists ("spy" -> SPY).
Offline by default (fast, no network). --online additionally verifies every
ticker via Yahoo (data_loader.recover_missing: batches of 25, backoff,
>=20 rows and last date within 14 days).
--resolve: for every flagged or Yahoo-failing ticker, generate candidate
symbols (XXX=X, XXXUSD=X, USDXXX=X, uppercase, '.'<->'-', ^index, exchange
suffixes) and test them live on Yahoo (same small batches/backoff and
_valid_series rule); prints the working symbol(s) with rows/first/last and
the FX quoting direction. --universe adds universe8 / lazy portfolios /
pull_taa_prices registry tickers; --report writes a CSV table.
DATA_SOURCES (module-level, §8.11) is validated too: yahoo/fmp names must be
valid symbols and must not be FRED series ids.
Exit 1 on problems, printing strategy file, ticker and suggested fix.
Strategies keep their own lists; fix offenders in the strategy file itself
(AGENT_PROCEDURES §7.6, §8.8), never with a loader alias.
"""

import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
# Yahoo-only verification: an FMP fill would mask a bad Yahoo symbol.
os.environ["TAA_FMP_FALLBACK"] = "0"
from collect_tickers import collect, data_sources, fred_ids  # noqa: E402

# Yahoo quotes these majors as XXXUSD=X (USD per unit); the rest as XXX=X.
USD_BASE = {"EUR", "GBP", "AUD", "NZD"}
ISO_CCY = {
    "USD",
    "EUR",
    "JPY",
    "GBP",
    "CAD",
    "AUD",
    "CHF",
    "NZD",
    "SEK",
    "NOK",
    "DKK",
    "CNY",
    "CNH",
    "HKD",
    "SGD",
    "KRW",
    "INR",
    "MXN",
    "BRL",
    "ZAR",
    "TRY",
    "RUB",
    "PLN",
    "CZK",
    "HUF",
    "ILS",
    "TWD",
    "THB",
    "IDR",
    "MYR",
    "PHP",
    "CLP",
    "COP",
    "PEN",
    "ARS",
    "SAR",
    "AED",
    "ISK",
}
# Real US-listed tickers that collide with ISO codes (none known today).
ISO_ALLOW = set()
VALID_RE = re.compile(
    r"^(\^[A-Z0-9]{1,9}"  # index: ^GSPC, ^VIX
    r"|[A-Z]{6}=X|[A-Z]{3}=X"  # FX: AUDUSD=X, CAD=X
    r"|[A-Z]{1,4}=F"  # futures: GC=F, CL=F
    r"|[A-Z0-9]{1,6}([.\-][A-Z0-9]{1,4})?"  # equity/ETF/fund: BRK-B, VFIAX, 7203.T
    r"|[A-Z0-9]{2,6}-USD)$"  # crypto: BTC-USD
)


def suggest_fx(code):
    if code == "USD":
        return "USD is the base currency; use CASH/BIL or drop it"
    return f"{code}USD=X (USD per {code})" if code in USD_BASE else f"{code}=X ({code} per USD)"


def check_static(rows):
    problems = []
    for strat, t, src in rows:
        if src.endswith("|lowercase"):
            problems.append((strat, t, src, f"malformed Yahoo symbol (lowercase); use {t.upper()}"))
        elif t in ISO_CCY and t not in ISO_ALLOW:
            problems.append((strat, t, src, "bare ISO currency code; use " + suggest_fx(t)))
        elif not VALID_RE.match(t):
            problems.append((strat, t, src, "malformed Yahoo symbol"))
    return problems


DS_KEYS = {"yahoo", "fmp", "fred", "parquet", "csv"}


def check_data_sources(repo=REPO):
    """Validate module-level DATA_SOURCES (AGENT_PROCEDURES §8.11): known keys
    only; every yahoo/fmp name a valid Yahoo symbol; no FRED series id under
    yahoo/fmp (it would be downloaded as an unrelated stock); fred names must
    not look like Yahoo symbols with '^' or '='."""
    import glob

    problems, n = [], 0
    fred = fred_ids(repo)
    for p in sorted(glob.glob(os.path.join(repo, "strategy_*.py"))):
        ds = data_sources(p)
        if ds is None:
            continue
        n += 1
        strat = os.path.splitext(os.path.basename(p))[0]
        for k in sorted(set(ds) - DS_KEYS):
            problems.append((strat, k, "DATA_SOURCES", f"unknown DATA_SOURCES key; use one of {sorted(DS_KEYS)}"))
        for k in ("yahoo", "fmp"):
            for t in ds.get(k, []):
                if t in fred:
                    problems.append(
                        (strat, t, f"DATA_SOURCES:{k}", "FRED series listed as a Yahoo name; move it to 'fred'")
                    )
                elif not VALID_RE.match(t):
                    problems.append((strat, t, f"DATA_SOURCES:{k}", "malformed Yahoo symbol"))
        for t in ds.get("fred", []):
            if "^" in t or "=" in t:
                problems.append((strat, t, "DATA_SOURCES:fred", "Yahoo-style symbol listed as FRED"))
    return problems, n


def check_online(rows):
    sys.path.insert(0, REPO)
    import data_loader

    tickers = sorted({t for _, t, _ in rows})
    _, still = data_loader.recover_missing(None, tickers)
    bad = set(still)
    return [(s, t, src, "Yahoo returned no valid data (delisted/renamed?)") for s, t, src in rows if t in bad]


SUFFIXES = (".L", ".TO", ".DE", ".PA", ".AX", ".T", ".HK", ".SW")


def candidates(t):
    """Plausible Yahoo spellings for a failing symbol, best guess first."""
    u = t.upper().strip()
    c = []
    if u in ISO_CCY and u != "USD":
        c += [f"{u}USD=X", f"{u}=X", f"USD{u}=X"] if u in USD_BASE else [f"{u}=X", f"USD{u}=X", f"{u}USD=X"]
    elif u == "USD":
        c += ["DX-Y.NYB", "UUP"]
    if u in ISO_CCY:
        return [x for x in c if x != t]
    c.append(u)
    if "." in u:
        c.append(u.replace(".", "-"))
    if "-" in u and not u.endswith("-USD"):
        c.append(u.replace("-", "."))
    if not u.startswith("^") and "=" not in u and "-" not in u and len(u) <= 5:
        c.append("^" + u)
        if "." not in u:
            c += [u + s for s in SUFFIXES]
    if u.startswith("^"):
        c.append(u[1:])
    seen, out = set(), []
    for x in c:
        if x != t and x not in seen:
            seen.add(x)
            out.append(x)
    return out


def fx_note(sym):
    if not sym.endswith("=X"):
        return ""
    b = sym[:-2]
    if len(b) == 3:
        return f"quoted {b} per USD (units per USD)"
    base, quote = b[:3], b[3:]
    if quote == "USD":
        return f"quoted USD per {base} (USD per unit)"
    if base == "USD":
        return f"quoted {quote} per USD (units per USD; same as {quote}=X)"
    return f"quoted {quote} per {base}"


def resolve(tickers, max_cands=6):
    """Try candidates live on Yahoo; small batches/backoff via recover_missing."""
    sys.path.insert(0, REPO)
    import data_loader

    cmap = {t: candidates(t)[:max_cands] for t in tickers}
    allc = sorted({c for v in cmap.values() for c in v})
    if not allc:
        return {}
    px, _ = data_loader.recover_missing(None, allc, retries=2)
    res = {}
    for t, cs in cmap.items():
        hits = []
        for c in cs:
            if px is not None and c in px:
                sr = px[c].dropna()
                if data_loader._valid_series(sr):
                    hits.append((c, len(sr), sr.index[0].date(), sr.index[-1].date(), fx_note(c)))
        res[t] = hits
    return res


def universe_rows():
    """Extra (source, ticker) rows outside strategy files, like tickuniv/run.py."""
    sys.path.insert(0, REPO)
    sys.path.insert(0, os.path.join(REPO, "data"))
    rows = []
    try:
        from universe8 import get_all_known_tickers

        rows += [("universe8", t, "get_all_known_tickers") for t in get_all_known_tickers()]
    except Exception as e:  # noqa: BLE001
        print("[check_tickers] universe8 skipped:", e)
    try:
        import pull_taa_prices as ptp

        rows += [("pull_taa_prices", t, "registry") for t in ptp.collect_tickers()]
    except Exception as e:  # noqa: BLE001
        print("[check_tickers] registry skipped:", e)
    from collect_tickers import NON_TICKERS

    return [r for r in rows if r[1].strip() and "/" not in r[1] and r[1].upper() != "CASH" and r[1] not in NON_TICKERS]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--online", action="store_true", help="also verify each ticker via Yahoo (slow, network)")
    ap.add_argument("--resolve", action="store_true", help="search live Yahoo for a working symbol for each problem")
    ap.add_argument("--universe", action="store_true", help="also check universe8 / pull_taa_prices registry tickers")
    ap.add_argument("--report", help="write ticker,files,status,working,notes CSV")
    a = ap.parse_args()
    rows = collect(REPO, include_suspect=True)
    if a.universe:
        rows += universe_rows()
    problems = check_static(rows)
    ds_problems, n_ds = check_data_sources(REPO)
    problems += ds_problems
    if a.online:
        flagged = {p[1] for p in problems}
        problems += check_online([r for r in rows if r[1] not in flagged])
    if a.resolve and problems:
        found = resolve(sorted({p[1] for p in problems}))
        print("[check_tickers] --resolve results:")
        for t in sorted(found):
            hits = found[t]
            if hits:
                for c, n, f, last, note in hits:
                    print(f"  {t!r} -> {c}  rows={n} first={f} last={last}  {note}")
            else:
                print(f"  {t!r} -> no working Yahoo symbol among {candidates(t)[:6]}")
        if a.report:
            import csv

            by_t = {}
            for strat, t, _src, why in problems:
                by_t.setdefault(t, [set(), why])[0].add(strat)
            with open(a.report, "w", newline="") as fh:
                w = csv.writer(fh, lineterminator="\n")
                w.writerow(["ticker", "files", "status", "working_symbol", "notes"])
                for t, (fs, why) in sorted(by_t.items()):
                    h = found.get(t, [])
                    w.writerow(
                        [
                            t,
                            ";".join(sorted(fs)),
                            why,
                            ";".join(x[0] for x in h),
                            ";".join(f"{x[0]} {x[1]} rows {x[2]}..{x[3]} {x[4]}".strip() for x in h),
                        ]
                    )
    n_t = len({r[1] for r in rows})
    if problems:
        print(f"[check_tickers] FAILED: {len(problems)} problem(s) ({len(rows)} rows, {n_t} unique tickers checked)")
        for strat, t, src, why in sorted(problems):
            print(f"  {strat}.py  {t!r}  [{src}]  -> {why}")
        return 1
    print(
        f"[check_tickers] OK: {len(rows)} rows, {n_t} unique tickers, "
        f"{len({r[0] for r in rows})} files"
        + f", {n_ds} DATA_SOURCES files"
        + (" (online verified)" if a.online else " (static)")
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
