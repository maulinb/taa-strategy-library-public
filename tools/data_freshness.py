#!/usr/bin/env python3
"""Data freshness check, top-up and static repackaging (Oct 15, 2026).

President-approved. Three entry points:

* ``check_and_topup(prices, tickers)`` - used by the runner preflight on
  the in-memory price panel. Every required ticker's last date is compared
  with the latest expected NYSE session; tickers more than N trading days
  behind (``TAA_STALE_DAYS``, default 1) are re-pulled from Yahoo (batches
  of 25, exponential backoff, ``data_loader._valid_series`` validation).
  Only tickers Yahoo cannot supply go to the FMP fallback
  (``TAA_FMP_FALLBACK``). A ticker whose FMP history ends long ago is
  marked DELISTED (``data/delisted_tickers.csv``) and never re-pulled.
  Every refreshed / still-stale / delisted ticker is reported by name.
* ``check_caches()`` - same idea for the FRED master cache, the
  point-in-time fundamentals and the market-data parquets. Missing FRED
  columns are filled with ``data/pull_fred_cache.py`` (append-only, safe);
  stale parquets are rebuilt with their ensure_cache builder only when
  asked (``rebuild=True``: old file kept as backup and restored if the new
  one is not newer), otherwise flagged.
* ``refresh_data()`` - ``run_all_strategies.py --refresh-data``: refresh
  data/taa_prices.csv for every ticker in data/required_tickers.csv, check
  caches, then repackage the static snapshot (tools/build_testdata.py into
  a temp dir, validate, swap; the old snapshot is kept until the new one
  validates).

Frozen mode: when TAA_DATA_DIR is set (test snapshot) nothing is checked
against today or downloaded; reports use the snapshot's own as-of date.
No ticker aliasing anywhere: tickers are fetched exactly as declared.
"""

import json
import os
import shutil
import subprocess
import sys
import time

import pandas as pd

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(HERE, "data")
if HERE not in sys.path:
    sys.path.insert(0, HERE)

DELISTED_CSV = os.path.join(DATA, "delisted_tickers.csv")
REPORT_CSV = os.path.join(DATA, "data_freshness_report.csv")
# Market-data parquets checked daily (name -> ensure_cache builder or None)
PARQUETS = {
    "regime_proxies.parquet": "pull_regime_proxies.py",
    "sector_etf_prices_11.parquet": "pull_sector_etf_11.py",
    "sgtrend_etf_ohlc.parquet": "pull_sgtrend_etf_ohlc.py",
    "turtle_etf_ohlc.parquet": "pull_turtle_etf_ohlc.py",
    "spy_ohlc_daily.parquet": "pull_spy_ohlc_daily.py",
    "canary_gates_daily.parquet": "pull_canary_gates.py",
}
# FRED: monthly stamps (month-start). Allowed calendar-day lag of the stamp.
FRED_MAX_LAG_DAYS = {"GDP": 200}  # quarterly, ~1 quarter publication lag
FRED_DEFAULT_LAG_DAYS = 100  # monthly + ~2 months publication lag
FRED_DISCONTINUED = {"M1346BUSM156NNBR"}  # NBER series, ends 1969 (by design)
FUND_MAX_LAG_DAYS = 200  # quarterly statements + filing lag


def frozen():
    return bool(os.environ.get("TAA_DATA_DIR")) or os.environ.get("TAA_OFFLINE", "1").strip().lower() in ("1", "true", "yes", "on")


def stale_days():
    try:
        return int(os.environ.get("TAA_STALE_DAYS", "1"))
    except ValueError:
        return 1


def _holidays():
    p = os.path.join(DATA, "nyse_scheduled_holidays.csv")
    try:
        return pd.to_datetime(pd.read_csv(p)["date"]).dt.normalize().tolist()
    except Exception:  # noqa: BLE001
        return []


def _bday():
    return pd.offsets.CustomBusinessDay(holidays=_holidays())


def expected_session(now=None):
    """Latest NYSE session whose close should be in Yahoo by now (PT box).

    Before 15:00 local (~18:00 ET) today's bar may not be final, so the
    previous session is expected.
    """
    now = pd.Timestamp.now() if now is None else pd.Timestamp(now)
    d = now.normalize()
    if now.hour < 15:
        d -= pd.Timedelta(days=1)
    bd = _bday()
    return d if bd.is_on_offset(d) else bd.rollback(d)


def lag_sessions(last, ref):
    """NYSE sessions after ``last`` up to and including ``ref``."""
    if last is None or pd.isna(last):
        return None
    last, ref = pd.Timestamp(last).normalize(), pd.Timestamp(ref).normalize()
    if last >= ref:
        return 0
    return len(pd.date_range(last + pd.Timedelta(days=1), ref, freq=_bday()))


def load_delisted():
    out = {}
    if os.path.exists(DELISTED_CSV):
        d = pd.read_csv(DELISTED_CSV)
        out = dict(zip(d["ticker"], d["last_date"].astype(str), strict=True))
    # FMP fills already noted as likely delisted
    fp = os.path.join(DATA, "fmp_filled_tickers.csv")
    if os.path.exists(fp):
        d = pd.read_csv(fp)
        for t, n in zip(d["ticker"], d["source_note"], strict=True):
            if "delisted" in str(n) and t not in out:
                out[t] = str(n).split("..")[-1].split(" ")[0]
    return out


def mark_delisted(ticker, last_date, note=""):
    rows = (
        pd.read_csv(DELISTED_CSV)
        if os.path.exists(DELISTED_CSV)
        else pd.DataFrame(columns=["ticker", "last_date", "note", "marked_at"])
    )
    rows = rows[rows["ticker"] != ticker]
    rows.loc[len(rows)] = [
        ticker,
        str(pd.Timestamp(last_date).date()),
        note,
        pd.Timestamp.now().strftime("%Y-%m-%d %H:%M"),
    ]
    rows.sort_values("ticker").to_csv(DELISTED_CSV, index=False)


def panel_status(prices, tickers, ref=None, n=None):
    """DataFrame ticker,last_date,lag_sessions,status (fresh/stale/delisted/missing)."""
    n = stale_days() if n is None else n
    if ref is None:
        ref = expected_session()
    dl = load_delisted()
    rows = []
    for t in sorted(set(tickers)):
        if t == "CASH":
            continue
        sr = prices[t].dropna() if (prices is not None and t in prices.columns) else pd.Series(dtype=float)
        last = sr.index[-1] if len(sr) else None
        lag = lag_sessions(last, ref)
        if last is None:
            # No history at all: "missing" even if marked delisted. The
            # delisted marker only stops re-pulling a series we HAVE; a
            # marker without data (e.g. FMP history fetched in-memory by an
            # earlier run but never written) must be fetched again.
            st = "missing"
        elif t in dl:
            st = "delisted"
        elif lag > n:
            st = "stale"
        else:
            st = "fresh"
        rows.append((t, None if last is None else pd.Timestamp(last).date(), lag, st))
    return pd.DataFrame(rows, columns=["ticker", "last_date", "lag_sessions", "status"])


def _yahoo_full(tickers, batch=25, retries=5, backoff=5):
    """Full adjusted history for ``tickers`` (whole-column replace avoids
    splicing differently dividend-adjusted segments). Returns dict."""
    import data_loader as dl

    got = {}
    nbatches = (len(tickers) + batch - 1) // batch
    for i in range(0, len(tickers), batch):
        chunk0 = tickers[i : i + batch]
        # Oct 17, 2026: batch progress — without this a 100+ ticker top-up
        # looks frozen for 10+ minutes.
        print(f"[freshness] Yahoo batch {i // batch + 1}/{nbatches} ({len(chunk0)} tickers)...", flush=True)
        for attempt in range(retries):
            chunk = [t for t in chunk0 if t not in got]
            try:
                cl = dl._yf_close(chunk)
                cl.index = pd.to_datetime(cl.index).tz_localize(None)
                for t in chunk:
                    if t in cl.columns and dl._valid_series(cl[t]):
                        got[t] = cl[t].dropna()
                if all(t in got for t in chunk0):
                    break
            except Exception as e:  # noqa: BLE001
                print(f"[freshness] Yahoo batch failed {chunk}: {e}", flush=True)
            if attempt < retries - 1:
                time.sleep(backoff * (2**attempt))
        time.sleep(1)
    return got


def check_and_topup(prices, tickers, n=None, refresh=True, ref=None):
    """Runner preflight. Returns (prices, report DataFrame)."""
    import data_loader as dl

    n = stale_days() if n is None else n
    if frozen():
        ref = ref or (prices.index.max() if prices is not None else None)
        rep = panel_status(prices, tickers, ref=ref, n=n)
        rep["action"] = "frozen snapshot (no refresh)"
        print(
            f"[freshness] TAA_DATA_DIR set: frozen snapshot, as-of {pd.Timestamp(ref).date()}; no refresh", flush=True
        )
        return prices, rep
    ref = ref or expected_session()
    rep = panel_status(prices, tickers, ref=ref, n=n)
    rep["action"] = ""
    todo = rep.loc[rep.status.isin(["stale", "missing"]), "ticker"].tolist()
    print(
        f"[freshness] expected session {ref.date()}, threshold {n} trading "
        f"days: {int((rep.status == 'fresh').sum())} fresh, "
        f"{len(todo)} stale/missing, "
        f"{int((rep.status == 'delisted').sum())} delisted (not refreshed)",
        flush=True,
    )
    if not todo or not refresh:
        return prices, rep
    print(f"[freshness] topping up from Yahoo: {todo}", flush=True)
    got = _yahoo_full(todo)
    still = [t for t in todo if t not in got]
    fmp = {}
    if still and dl._fmp_fallback_enabled():
        print(f"[freshness] Yahoo could not supply {still}; FMP fallback", flush=True)
        for t in still:
            sr = dl._fmp_close(t)
            if sr is not None and dl._valid_series(sr, max_stale_days=None):
                fmp[t] = sr.dropna()
            time.sleep(0.3)
    add = {**got, **fmp}
    if add:
        new = pd.DataFrame(add)
        new.index = pd.to_datetime(new.index).tz_localize(None)
        prices = prices.drop(columns=[c for c in new.columns if c in prices.columns])
        prices = prices.join(new, how="outer")
    for t in todo:
        i = rep.index[rep.ticker == t][0]
        if t in add:
            last = add[t].index[-1]
            lag = lag_sessions(last, ref)
            src = "yahoo" if t in got else "fmp"
            rep.loc[i, ["last_date", "lag_sessions"]] = [last.date(), lag]
            if lag > n and src == "fmp":
                mark_delisted(t, last, "FMP history ends; Yahoo has none")
                rep.loc[i, ["status", "action"]] = ["delisted", "fmp history; marked delisted"]
                dl.LAST_FMP_FILLED[t] = f"source=FMP: ends {last.date()} (delisted)"
            elif lag > n:
                rep.loc[i, ["status", "action"]] = ["stale", f"refreshed via {src}, still stale"]
            else:
                rep.loc[i, ["status", "action"]] = ["fresh", f"refreshed via {src}"]
                if src == "fmp":
                    dl.LAST_FMP_FILLED[t] = f"source=FMP: refreshed to {last.date()}"
        else:
            rep.loc[i, "action"] = "refresh failed (Yahoo+FMP)"
    for _, r in rep[rep.action != ""].iterrows():
        print(f"[freshness] {r.ticker}: {r.action} (last {r.last_date}, {r.lag_sessions} sessions behind)", flush=True)
    return prices, rep


def _last_index_date(path):
    try:
        if path.endswith(".parquet"):
            d = pd.read_parquet(path)
        else:
            d = pd.read_csv(path, index_col=0)
        if "date" in d.columns:
            idx = pd.to_datetime(d["date"], errors="coerce")
        else:
            idx = pd.to_datetime(d.index, errors="coerce")
        return idx.max()
    except Exception:  # noqa: BLE001
        return None


def _run_builder(script, args=None):
    cmd = [sys.executable, os.path.join(DATA, script)] + list(args or [])
    r = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True, timeout=3600)
    return r.returncode, (r.stdout + r.stderr)[-600:]


def check_caches(n=None, rebuild=False, fill_fred=True):
    """Freshness of FRED / fundamentals / parquet caches. Returns DataFrame
    cache,item,last_date,lag,status,action."""
    n = stale_days() if n is None else n
    now = pd.Timestamp.now().normalize()
    ref = expected_session()
    rows = []
    fz = frozen()
    # FRED master cache
    fred = os.path.join(DATA, "fred_cache.csv")
    if os.path.exists(fred):
        act = ""
        if fill_fred and not fz:
            sys.path.insert(0, DATA)
            import pull_fred_cache as pfc

            have = pd.read_csv(fred, index_col=0, nrows=1).columns
            miss = [s for s in pfc.SERIES if s not in have]
            if miss:
                rc, out = _run_builder("pull_fred_cache.py")
                act = f"pull_fred_cache filled {miss} (rc={rc})"
        d = pd.read_csv(fred, index_col=0)
        d.index = pd.to_datetime(d.index)
        for c in d.columns:
            last = d[c].dropna().index.max()
            lagd = (now - last).days if pd.notna(last) else None
            if c in FRED_DISCONTINUED:
                st = "discontinued"
            elif lagd is None:
                st = "missing"
            else:
                st = "stale" if lagd > FRED_MAX_LAG_DAYS.get(c, FRED_DEFAULT_LAG_DAYS) else "fresh"
            rows.append(
                (
                    "fred_cache.csv",
                    c,
                    last,
                    lagd,
                    st,
                    "flag only (--force rebuild uses revised values)" if st == "stale" else act,
                )
            )
    # fundamentals (point-in-time statements)
    for f in ("fundamentals_pit_quarterly.csv", "fundamentals_pit_annual.csv"):
        p = os.path.join(DATA, f)
        if os.path.exists(p):
            last = _last_index_date(p)
            lagd = (now - last).days if last is not None and pd.notna(last) else None
            st = "stale" if lagd is None or lagd > FUND_MAX_LAG_DAYS else "fresh"
            rows.append((f, "max statement date", last, lagd, st, "flag only" if st == "stale" else ""))
    # market-data parquets (daily)
    for f, builder in PARQUETS.items():
        p = os.path.join(DATA, f)
        if not os.path.exists(p):
            rows.append((f, "file", None, None, "missing", "flag"))
            continue
        last = _last_index_date(p)
        lag = lag_sessions(last, ref)
        st = "fresh" if lag is not None and lag <= n else "stale"
        act = ""
        if st == "stale" and not fz:
            if builder:
                # Oct 16, 2026: refresh to the present day by default via the
                # builder's top-up (update/append) mode — no full rebuild.
                # --rebuild-stale-caches passes --force for a full rebuild.
                bargs = ["--force"] if rebuild else []
                bak = None
                if rebuild:
                    bak = p + ".stale-bak"
                    shutil.copy2(p, bak)
                rc, out = _run_builder(builder, bargs)
                new_last = _last_index_date(p) if os.path.exists(p) else None
                if rc == 0 and new_last is not None and new_last > last:
                    if bak and os.path.exists(bak):
                        os.remove(bak)
                    last, lag = new_last, lag_sessions(new_last, ref)
                    st = "fresh" if lag <= n else "stale"
                    act = f"rebuilt via {builder} --force" if rebuild else f"topped up via {builder}"
                else:
                    if bak and os.path.exists(bak):
                        shutil.move(bak, p)
                        act = f"rebuild via {builder} --force failed/no newer data; restored"
                    else:
                        act = f"top-up via {builder} failed/no newer data; kept existing"
            else:
                act = "flag (no builder; refresh manually)"
        rows.append((f, "index", last, lag, st, act))
    rep = pd.DataFrame(rows, columns=["cache", "item", "last_date", "lag", "status", "action"])
    rep["last_date"] = pd.to_datetime(rep["last_date"]).dt.date
    for _, r in rep[rep.status != "fresh"].iterrows():
        print(f"[freshness] cache {r.cache}:{r['item']} {r.status} (last {r.last_date}) {r.action}", flush=True)
    return rep


def run_report(results, prices, ticker_rep, n=None, out_path=None):
    """End-of-run report: per strategy, sources and last date used.

    ``results``: label -> dict(file=..., tickers=str, equity_last=Timestamp).
    """
    import data_loader as dl

    n = stale_days() if n is None else n
    st = dict(zip(ticker_rep.ticker, ticker_rep.status, strict=True)) if ticker_rep is not None else {}
    ld = dict(zip(ticker_rep.ticker, ticker_rep.last_date, strict=True)) if ticker_rep is not None else {}
    ref = prices.index.max() if frozen() else expected_session()
    fmp = set(dl.LAST_FMP_FILLED)
    rows = []
    for label, r in results.items():
        tks = [t for t in str(r.get("tickers", "")).replace(",", " ").split() if t and t != "CASH"]
        srcs = {"fmp" if t in fmp else "yahoo" for t in tks if t in st}
        if frozen():
            srcs = {"snapshot"}
        stale_t = sorted(t for t in tks if st.get(t) == "stale")
        lasts = [ld[t] for t in tks if ld.get(t) is not None and st.get(t) != "delisted"]
        eq_last = r.get("equity_last")
        lag = lag_sessions(eq_last, ref)
        is_stale = bool(stale_t) or (lag is not None and lag > n)
        rows.append(
            {
                "Strategy": label,
                "File": r.get("file", ""),
                "Sources": "+".join(sorted(srcs)) or "own-cache",
                "Equity_Last": None if eq_last is None else pd.Timestamp(eq_last).date(),
                "Min_Ticker_Last": min(lasts) if lasts else None,
                "Lag_Sessions": lag,
                "Stale_Tickers": " ".join(stale_t),
                "Delisted_Tickers": " ".join(sorted(t for t in tks if st.get(t) == "delisted")),
                "STALE": "STALE" if is_stale else "",
            }
        )
    df = pd.DataFrame(rows)
    if out_path and len(df):
        df.to_csv(out_path, index=False)
    ns = int((df["STALE"] == "STALE").sum()) if len(df) else 0
    print(
        f"\nDATA REPORT: {len(df)} runs, reference session "
        f"{pd.Timestamp(ref).date()}{' (frozen snapshot)' if frozen() else ''}"
        f", {ns} ran on STALE data" + (f" -> {out_path}" if out_path else ""),
        flush=True,
    )
    if ns:
        for _, r in df[df.STALE == "STALE"].iterrows():
            print(
                f"  STALE {r.Strategy}: equity ends {r.Equity_Last} "
                f"({r.Lag_Sessions} sessions behind)"
                f"{' stale: ' + r.Stale_Tickers if r.Stale_Tickers else ''}",
                flush=True,
            )
    return df


# ── --refresh-data: refresh the panel + caches, then repackage ──────────
def _required_tickers():
    p = os.path.join(DATA, "required_tickers.csv")
    d = pd.read_csv(p)
    return sorted({t for t in d["ticker"].astype(str) if t and t != "CASH"})


def write_manifest(snap):
    """MANIFEST.csv (every file, size, last date) + TICKERS.csv (panel)."""
    rows = []
    for dp, _, fs in os.walk(snap):
        for f in fs:
            if f in ("MANIFEST.csv", "TICKERS.csv", "MANIFEST.json"):
                continue
            p = os.path.join(dp, f)
            last = None
            if f.endswith((".csv", ".parquet")) and os.path.getsize(p) < 80e6:
                last = _last_index_date(p)
            rows.append(
                (os.path.relpath(p, snap), os.path.getsize(p), None if last is None or pd.isna(last) else last.date())
            )
    pd.DataFrame(rows, columns=["file", "bytes", "last_date"]).sort_values("file").to_csv(
        os.path.join(snap, "MANIFEST.csv"), index=False
    )
    tp = os.path.join(snap, "data", "taa_prices.csv")
    if os.path.exists(tp):
        px = pd.read_csv(tp, index_col=0, parse_dates=True)
        t = pd.DataFrame(
            {
                "ticker": px.columns,
                "first_date": [px[c].first_valid_index() for c in px],
                "last_date": [px[c].last_valid_index() for c in px],
                "rows": px.notna().sum().values,
            }
        )
        t.to_csv(os.path.join(snap, "TICKERS.csv"), index=False)
    return len(rows)


def validate_snapshot(snap, old=None, required=()):
    """Raise if the new snapshot is unusable or smaller than the old one."""
    tp = os.path.join(snap, "data", "taa_prices.csv")
    if not os.path.exists(tp):
        raise RuntimeError("snapshot has no data/taa_prices.csv")
    px = pd.read_csv(tp, index_col=0, parse_dates=True, nrows=None)
    miss = [t for t in required if t not in px.columns or px[t].notna().sum() == 0]
    dl = load_delisted()
    miss = [t for t in miss if t not in dl]
    if miss:
        raise RuntimeError(f"snapshot lacks required tickers {miss[:20]}")
    nf = sum(len(fs) for _, _, fs in os.walk(snap))
    if old and os.path.isdir(old):
        no = sum(len(fs) for _, _, fs in os.walk(old))
        if nf < no:
            raise RuntimeError(f"new snapshot has fewer files ({nf} < {no})")
    return nf, px.index.max()


def repackage(snap="/workspace/testdata_snapshot", extra_sources=(), tar=True):
    snap = snap.rstrip("/")
    tmp = snap + ".new"
    if os.path.exists(tmp):
        shutil.rmtree(tmp)
    cmd = [sys.executable, os.path.join(HERE, "tools", "build_testdata.py"), "--out", tmp, "--source", HERE]
    for s in extra_sources:
        cmd += ["--source", s]
    if os.path.isdir(snap):
        cmd += ["--source", snap]  # keep files only the old snapshot had
    print("[repackage] " + " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)
    nf, asof = validate_snapshot(tmp, old=snap, required=_required_tickers())
    write_manifest(tmp)
    print(f"[repackage] new snapshot validated: {nf} files, prices as-of {asof.date()}", flush=True)
    prev = snap + ".prev"
    if os.path.exists(prev):
        shutil.rmtree(prev)
    if os.path.isdir(snap):
        os.rename(snap, prev)
    os.rename(tmp, snap)
    info = {
        "snapshot": snap,
        "files": nf,
        "prices_asof": str(asof.date()),
        "built": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M %Z"),
    }
    with open(os.path.join(snap, "MANIFEST.json"), "w") as f:
        json.dump(info, f, indent=1)  # inside the tarball (sha is a sidecar)
    if tar:
        import hashlib
        import tarfile

        tgz_new = snap + ".tar.gz.new"
        with tarfile.open(tgz_new, "w:gz") as t:
            t.add(snap, arcname=os.path.basename(snap))
        h = hashlib.sha256()
        with open(tgz_new, "rb") as f:
            for b in iter(lambda: f.read(1 << 20), b""):
                h.update(b)
        tgz = snap + ".tar.gz"
        os.replace(tgz_new, tgz)
        with open(tgz + ".sha256", "w") as f:
            f.write(f"{h.hexdigest()}  {os.path.basename(tgz)}\n")
        info.update(tarball=tgz, sha256=h.hexdigest(), tar_mb=round(os.path.getsize(tgz) / 1e6, 1))
    with open(os.path.join(snap, "MANIFEST.json"), "w") as f:
        json.dump(info, f, indent=1)
    if os.path.isdir(prev):
        shutil.rmtree(prev)  # new one validated; drop the old copy
    print(f"[repackage] {json.dumps(info)}", flush=True)
    return info


def persist_topup(prices, rep, csv=None):
    """Write the columns check_and_topup refreshed (Yahoo or FMP, including
    FMP history of delisted tickers) back into the price panel CSV, so the
    next run starts from them. Whole-column replace (no splicing of
    differently adjusted segments). Returns the list of written tickers.

    Without this, the runner's top-up lived only in memory while
    mark_delisted() persisted, so the next run saw the delisted marker,
    skipped the ticker, and preflight found it all-NaN (Oct 16, 2026)."""
    if rep is None or prices is None or frozen():
        return []
    csv = csv or os.path.join(DATA, "taa_prices.csv")
    act = rep["action"].astype(str)
    changed = sorted(
        t for t in rep.loc[act.str.startswith("refreshed") | act.str.startswith("fmp"), "ticker"] if t in prices.columns
    )
    if not changed or not os.path.exists(csv):
        return []
    import fcntl

    with open(csv + ".lock", "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        try:
            cur = pd.read_csv(csv, index_col=0, parse_dates=True)
            cur = cur.drop(columns=[c for c in changed if c in cur.columns])
            cur = cur.join(prices[changed], how="outer").sort_index()
            cur.index.name = cur.index.name or "Date"
            tmp = f"{csv}.tmp.{os.getpid()}"
            cur.to_csv(tmp)
            os.replace(tmp, csv)
        finally:
            fcntl.flock(lk, fcntl.LOCK_UN)
    print(f"[freshness] wrote {len(changed)} refreshed columns to {csv}: {changed}", flush=True)
    return changed


def refresh_data(
    n=None, rebuild_caches=False, snapshot="/workspace/testdata_snapshot", repack=True, seed_from_snapshot=True
):
    if frozen():
        print(
            "[freshness] TAA_DATA_DIR is set (frozen snapshot): "
            "--refresh-data refuses to modify it. Unset TAA_DATA_DIR.",
            flush=True,
        )
        return 2
    csv = os.path.join(DATA, "taa_prices.csv")
    if (
        not os.path.exists(csv)
        and seed_from_snapshot
        and os.path.exists(os.path.join(snapshot, "data", "taa_prices.csv"))
    ):
        print(f"[freshness] seeding {csv} from {snapshot}", flush=True)
        shutil.copy2(os.path.join(snapshot, "data", "taa_prices.csv"), csv)
    px = pd.read_csv(csv, index_col=0, parse_dates=True)
    tickers = _required_tickers()
    px2, rep = check_and_topup(px, tickers, n=n)
    changed = persist_topup(px2, rep, csv)
    rep.to_csv(REPORT_CSV, index=False)
    crep = check_caches(n=n, rebuild=rebuild_caches)
    crep.to_csv(REPORT_CSV.replace(".csv", "_caches.csv"), index=False)
    bad = rep[rep.status.isin(["stale", "missing"])]
    print(
        f"[freshness] tickers: {len(changed)} refreshed, {len(bad)} still "
        f"stale/missing {bad.ticker.tolist()}, "
        f"{int((rep.status == 'delisted').sum())} delisted "
        f"{rep.loc[rep.status == 'delisted', 'ticker'].tolist()}",
        flush=True,
    )
    print(
        f"[freshness] caches: {crep.loc[crep.status == 'stale', ['cache', 'item']].values.tolist()} stale", flush=True
    )
    if repack:
        repackage(snapshot)
    return 0


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--stale-days", type=int, default=None)
    ap.add_argument("--rebuild-stale-caches", action="store_true")
    ap.add_argument("--no-repackage", action="store_true")
    ap.add_argument("--snapshot", default="/workspace/testdata_snapshot")
    a = ap.parse_args()
    os.chdir(HERE)
    sys.exit(refresh_data(a.stale_days, a.rebuild_stale_caches, a.snapshot, not a.no_repackage))
