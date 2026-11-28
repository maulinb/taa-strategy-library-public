#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Tue Jan 13 05:05:49 2026

@author: maulin
"""

import fcntl
import logging
import os

os.environ.setdefault("TAA_OFFLINE", "1")  # bundled data only; set TAA_OFFLINE=0 to allow network
import shutil

import pandas as pd
import pandas_datareader.data as web
import yfinance as yf

log = logging.getLogger("data_loader")

FORCE_LOCAL = True  # 2026-10-12: default to local-only. The old default (False)
# made every strategy run hit Yahoo and REWRITE the shared
# data/taa_prices.csv, corrupting it with duplicate dates (caught 18:50 UTC
# when strategy_investclock.py's audit run was mid-rewrite). Backtests must
# be reproducible from the local cache; use force_local=False explicitly for
# a deliberate refresh via data/pull_taa_prices.py instead.


# ── Oct 15, 2026: missing-ticker recovery ─────────────────────────────────
# Root cause of the "insufficient data (0 tickers)" / KeyError skips: a big
# yf.download under Yahoo 429 returns failed tickers as missing or all-NaN
# columns WITHOUT raising (or raises, and we fall back to the CSV), so those
# tickers silently vanished. After every download we now detect requested
# tickers that are absent/all-NaN, retry them in small Yahoo batches (25)
# with exponential backoff on 429, and validate each one (>=20 rows, last
# date within 14 days). Yahoo only for now (President, Oct 15). Whatever is still missing is printed
# and stored in LAST_MISSING so the runner's preflight can fail loudly.
LAST_MISSING = []


def _offline_or_snapshot():
    """True when TAA_OFFLINE is set, or TAA_DATA_DIR implies offline.

    Mirrors ``taa_testdata.offline()``: TAA_OFFLINE unset + TAA_DATA_DIR set
    defaults to offline; TAA_OFFLINE=0 allows network even with a snapshot.
    """
    v = os.environ.get("TAA_OFFLINE")
    if v is not None:
        return v.strip().lower() in ("1", "true", "yes", "on")
    return bool(os.environ.get("TAA_DATA_DIR"))


def _yf_close(tickers, start="1980-01-01"):
    """yf.download adjusted Close for ``tickers`` as a DataFrame."""
    if _offline_or_snapshot():
        raise RuntimeError(
            "[data_loader] yf.download blocked in offline/snapshot mode (TAA_OFFLINE or TAA_DATA_DIR); use cache only."
        )
    d = yf.download(list(tickers), start=start, auto_adjust=True, progress=False, threads=False)
    if isinstance(d.columns, pd.MultiIndex):
        return d["Close"]
    cl = d[["Close"]]
    cl.columns = list(tickers)
    return cl


def _absent(prices, tickers):
    if prices is None:
        return list(tickers)
    return [t for t in tickers if t not in prices.columns or prices[t].notna().sum() == 0]


def _valid_series(sr, min_rows=20, max_stale_days=14):
    """Validate a downloaded series: enough non-NaN rows, sane last date."""
    sr = sr.dropna() if sr is not None else None
    if sr is None or len(sr) < min_rows:
        return False
    if max_stale_days is None:  # delisted history (FMP fallback)
        return True
    last = pd.Timestamp(sr.index[-1]).tz_localize(None)
    return (pd.Timestamp.today().normalize() - last).days <= max_stale_days


def recover_missing(prices, tickers, start="1980-01-01", batch=25, retries=5, backoff=5):
    """Fill requested tickers absent/all-NaN in ``prices``.

    Yahoo only, small batches with exponential backoff. Returns
    (prices, still_missing).
    """
    import time

    missing = _absent(prices, tickers)
    if not missing:
        return prices, []
    print(
        f"[data_loader] {len(missing)} requested tickers missing after "
        f"download; retrying: {missing[:20]}{' ...' if len(missing) > 20 else ''}",
        flush=True,
    )
    got = {}
    for i in range(0, len(missing), batch):
        chunk0 = missing[i : i + batch]
        for attempt in range(retries):
            # retry only the tickers this batch still lacks
            chunk = [t for t in chunk0 if t not in got]
            try:
                cl = _yf_close(chunk, start=start)
                for t in chunk:
                    if t in cl.columns and _valid_series(cl[t]):
                        got[t] = cl[t]
                if all(t in got for t in chunk0):
                    break
            except Exception as e:  # noqa: BLE001
                log.warning("Yahoo retry failed for %s: %s", chunk, e)
            time.sleep(backoff * (2**attempt))  # backoff on 429
        time.sleep(1)  # short pause between batches
    if got:
        add = pd.DataFrame(got)
        add.index = pd.to_datetime(add.index).tz_localize(None)
        base = (
            prices.drop(columns=[c for c in add.columns if prices is not None and c in prices.columns])
            if prices is not None
            else None
        )
        prices = add if base is None else base.join(add, how="outer")
    still = _absent(prices, missing)
    if still and _fmp_fallback_enabled():
        print(
            f"[data_loader] Yahoo could not supply {still}; trying FMP fallback (TAA_FMP_FALLBACK=0 disables)",
            flush=True,
        )
        prices, still = fmp_fill(prices, still, start=start)
    if still:
        print(
            f"[data_loader] STILL MISSING after Yahoo retries"
            f"{' + FMP fallback' if _fmp_fallback_enabled() else ''}: "
            f"{still}",
            flush=True,
        )
    return prices, still


# ── Oct 15, 2026: FMP fallback for tickers Yahoo cannot supply ────────────
# President-approved: Yahoo stays primary. ONLY tickers still missing after
# the Yahoo retries above (e.g. delisted WBA, whose history Yahoo dropped)
# are requested from FMP's dividend-adjusted EOD endpoint. Never silent:
# each fill is printed and recorded in LAST_FMP_FILLED (ticker -> source note
# with rows / date range) and FMP_SOURCE_NOTE. Validation is _valid_series
# (>=20 rows); the 14-day staleness rule is waived only for FMP because a
# delisted series necessarily ends at its delisting date (reported). No
# ticker aliasing. Switch: TAA_FMP_FALLBACK=1 (default) / 0 disables.
LAST_FMP_FILLED = {}
FMP_SOURCE_NOTE = "source=FMP (Yahoo could not supply)"


def _fmp_fallback_enabled():
    return os.environ.get("TAA_FMP_FALLBACK", "1").strip() not in ("0", "false", "False", "no", "")


def _fmp_close(ticker, start="1980-01-01"):
    """Not available in this distribution; cached data only."""
    return None


def _log_fmp_fill(ticker, note, path="./data/fmp_filled_tickers.csv"):
    """Persistent source record: one row per FMP-filled ticker."""
    try:
        new = not os.path.exists(path)
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "a") as fh:
            if new:
                fh.write("ticker,source_note,logged_at\n")
            fh.write(f"{ticker},\"{note}\",{pd.Timestamp.now():%Y-%m-%d %H:%M}\n")
    except OSError as e:
        log.warning("could not record FMP fill for %s: %s", ticker, e)


def fmp_fill(prices, tickers, start="1980-01-01"):
    """Fill ``tickers`` from FMP. Returns (prices, still_missing)."""
    import time

    got = {}
    for t in tickers:
        sr = _fmp_close(t, start=start)
        if sr is not None and _valid_series(sr, max_stale_days=None):
            sr = sr.dropna()
            got[t] = sr
            note = f"{FMP_SOURCE_NOTE}: {len(sr)} rows {sr.index[0].date()}..{sr.index[-1].date()}"
            if not _valid_series(sr):
                note += " (stale: likely delisted)"
            LAST_FMP_FILLED[t] = note
            print(f"[data_loader] FMP FILLED {t}: {note}", flush=True)
            _log_fmp_fill(t, note)
        time.sleep(0.3)
    if got:
        add = pd.DataFrame(got)
        add.index = pd.to_datetime(add.index).tz_localize(None)
        base = prices.drop(columns=[c for c in add.columns if c in prices.columns]) if prices is not None else None
        prices = add if base is None else base.join(add, how="outer")
    return prices, _absent(prices, tickers)


def merge_into_csv(new_cols, csv_path="./data/taa_prices.csv"):
    """Merge new columns into the panel CSV (locked, atomic)."""
    if new_cols is None or new_cols.empty:
        return
    with open(csv_path + ".lock", "w") as lock_fh:
        fcntl.flock(lock_fh, fcntl.LOCK_EX)
        try:
            if os.path.exists(csv_path):
                existing = pd.read_csv(csv_path, index_col=0, parse_dates=True)
                merged = existing.combine_first(new_cols)
            else:
                merged = new_cols
            merged.index.name = merged.index.name or "Date"
            tmp = f"{csv_path}.tmp.{os.getpid()}"
            merged.sort_index().to_csv(tmp)
            os.replace(tmp, csv_path)
        finally:
            fcntl.flock(lock_fh, fcntl.LOCK_UN)


def load_prices_with_fallback(tickers, csv_path="./data/taa_prices.csv", force_local=FORCE_LOCAL):
    """
    Downloads prices from Yahoo Finance with optional forced-local mode.

    Modes:
    - Normal mode (force_local=False):
        1. Try downloading from Yahoo.
        2. If successful, save to CSV.
        3. If download fails, load from CSV.

    - Forced-local mode (force_local=True):
        Skip Yahoo entirely.
        Load only from CSV and error if missing.
    """

    tickers = sorted(set(tickers))
    download_tickers = [t for t in tickers if t.upper() != "CASH"]

    # ───────────────────────────────────────────────────────────────
    # 0. Forced-local mode
    # ───────────────────────────────────────────────────────────────
    if force_local or _offline_or_snapshot():
        _why = "FORCED LOCAL" if force_local else "OFFLINE/SNAPSHOT"
        print(f"[{_why}] Loading prices from {csv_path} only...")
        if not os.path.exists(csv_path):
            raise FileNotFoundError(f"Forced-local mode failed: {csv_path} not found.")

        prices = pd.read_csv(csv_path, index_col=0, parse_dates=True)

        # Keep only requested tickers that exist in the file
        valid_cols = [t for t in download_tickers if t in prices.columns]
        prices = prices[valid_cols]

        LAST_MISSING[:] = _absent(prices, download_tickers)
        if LAST_MISSING:
            print(f"[FORCED LOCAL] {len(LAST_MISSING)} requested tickers not in {csv_path}: {LAST_MISSING}", flush=True)

        # Add synthetic CASH
        if "CASH" not in prices.columns:
            prices["CASH"] = 1.0

        return prices.ffill()

    # ───────────────────────────────────────────────────────────────
    # 1. Try downloading from Yahoo
    # ───────────────────────────────────────────────────────────────
    prices = None
    try:
        print(f"Downloading {len(download_tickers)} tickers from Yahoo Finance...")
        data = yf.download(download_tickers, start="1980-01-01", auto_adjust=True)

        if isinstance(data.columns, pd.MultiIndex):
            prices = data["Close"]
        else:
            prices = data[["Close"]]
            prices.columns = download_tickers

        if prices.empty:
            raise ValueError("Downloaded DataFrame is empty.")
        # tickers already in the CSV don't need recovery
        _cached = set()
        if os.path.exists(csv_path):
            _cached = set(pd.read_csv(csv_path, nrows=0, index_col=0).columns)
        prices, _ = recover_missing(prices, [t for t in download_tickers if t not in _cached])

        # Save to CSV — MERGE with existing panel, never overwrite.
        # A subset download must not destroy other tickers' columns.
        os.makedirs(os.path.dirname(csv_path) or ".", exist_ok=True)
        # Exclusive lock + temp file + atomic rename: concurrent runs must
        # never interleave writes into the shared panel (corrupted rows).
        with open(csv_path + ".lock", "w") as lock_fh:
            fcntl.flock(lock_fh, fcntl.LOCK_EX)
            try:
                if os.path.exists(csv_path):
                    try:
                        existing = pd.read_csv(csv_path, index_col=0, parse_dates=True)
                        prices = existing.combine_first(prices)
                    except Exception as _e:
                        # unreadable existing file: keep a .bak copy before
                        # the plain write so no cached tickers are lost
                        _bak = csv_path + ".bak"
                        shutil.copy2(csv_path, _bak)
                        log.warning(
                            "cache %s unreadable (%s: %s); backed up to %s before writing %d downloaded tickers",
                            csv_path,
                            type(_e).__name__,
                            _e,
                            _bak,
                            prices.shape[1],
                        )
                tmp_path = f"{csv_path}.tmp.{os.getpid()}"
                # 2026-10-16: combine_first can drop the index name (None) when
                # the Yahoo frame's index is unnamed. An unnamed index writes
                # an empty header column, breaking every reader that expects
                # a literal "Date" column (parse_dates=["Date"] /
                # usecols=["Date", ...]). Guard it like merge_into_csv does.
                prices.index.name = prices.index.name or "Date"
                prices.to_csv(tmp_path)
                os.replace(tmp_path, csv_path)
            finally:
                fcntl.flock(lock_fh, fcntl.LOCK_UN)
        # Return only the requested tickers. The merged panel above holds
        # every cached ticker; returning it made callers that concat the
        # result onto an existing frame create duplicate column labels.
        prices = prices[[t for t in download_tickers if t in prices.columns]]

    except Exception as e:
        print(f"\n[OFFLINE MODE] Download failed: {e}")

        if os.path.exists(csv_path):
            prices = pd.read_csv(csv_path, index_col=0, parse_dates=True)
            valid_cols = [t for t in download_tickers if t in prices.columns]
            prices = prices[valid_cols]
        else:
            prices = None  # fresh checkout: rebuild from the Yahoo retries
        # Yahoo failed outright: retry tickers the CSV lacks (small Yahoo
        # batches) and
        # persist them so the next run has them.
        _need = _absent(prices, download_tickers)
        if _need:
            prices, _ = recover_missing(prices, _need)
            if prices is None:
                raise FileNotFoundError(
                    f"Offline mode failed: {csv_path} not found and Yahoo retries returned nothing."
                ) from e
            _new = prices[[c for c in _need if c in prices.columns]]
            if not _new.empty:
                os.makedirs(os.path.dirname(csv_path) or ".", exist_ok=True)
                merge_into_csv(_new, csv_path)

    LAST_MISSING[:] = _absent(prices, download_tickers)

    # ───────────────────────────────────────────────────────────────
    # 2. Add synthetic CASH
    # ───────────────────────────────────────────────────────────────
    if "CASH" not in prices.columns:
        prices["CASH"] = 1.0

    return prices.ffill()


# ── FRED cache hardening (Nov 14, 2026, fix/fred-py314) ──────────────────
# data/fred_cache.csv is the shared FRED panel (builder:
# data/pull_fred_cache.py, registered in data/ensure_cache.py). Two silent
# failure modes lived in the loaders below:
#   1. A stale-but-complete panel was used without a word. The builder
#      no-ops when all series exist, so staleness never heals itself.
#      We now warn LOUDLY (once per process per path) when the panel's
#      last date is older than _FRED_CACHE_STALE_DAYS, naming the refresh.
#   2. Total failure (cache missing / series absent AND FRED unreachable)
#      returned None, and callers silently degraded or crashed later with
#      a confusing AttributeError. It now raises, naming the manual step.
# The raise is safe for every audited caller: they already raise on None
# (cpiaccel, inflationthreshold, jpmduration, carlsonvanguard, dga
# TB3MS/GS10, eydynamic, gtt, runner LAA2/GTT blocks) or wrap the call in
# try/except with a documented fallback (conover, dmscarrier, dga dividend
# yield, consensus_canary, newfound_duration, adaptive_canary, bondui1).
_FRED_CACHE_STALE_DAYS = 60
_FRED_REBUILD_CMD = "python3 data/pull_fred_cache.py"
_FRED_STALE_WARNED = set()


def _warn_fred_cache_stale(cache_path, master_fred):
    """Loud once-per-process warning when the FRED panel is stale.

    Staleness is panel-level (last index date), not per-series: monthly
    series legitimately lag 1-2 months, quarterly GDP a full quarter, and
    discontinued series (e.g. M1346BUSM156NNBR, last obs 1969) never
    update, so a per-series age would false-positive forever. Never
    raises: a stale cache is usable data, just flagged.
    """
    try:
        if master_fred is None or master_fred.empty:
            return
        last = pd.to_datetime(master_fred.index).max()
        if pd.isna(last):
            return
        age_days = (pd.Timestamp.today().normalize() - last.normalize()).days
        if age_days > _FRED_CACHE_STALE_DAYS and cache_path not in _FRED_STALE_WARNED:
            _FRED_STALE_WARNED.add(cache_path)
            print(
                f"[FRED STALE] {cache_path} last observation {last.date()} "
                f"({age_days} days ago; threshold {_FRED_CACHE_STALE_DAYS}d). "
                f"Refresh: {_FRED_REBUILD_CMD} --force",
                flush=True,
            )
    except Exception:
        return


def load_fred_series(series_id, start="1980-01-01", cache_path="./data/fred_cache.csv"):
    """
    Load FRED series (e.g. UNRATE) with local cache fallback.

    Raises RuntimeError (naming the manual rebuild step) when the series
    cannot be obtained from the cache or from FRED; never returns None
    (Nov 14, 2026: the silent-None path let callers degrade without a
    word — all-NaN signals, skipped legs, assumed-easing fallbacks — or
    crash later with a confusing AttributeError).
    """
    master_fred = None
    if os.path.exists(cache_path):
        try:
            master_fred = pd.read_csv(cache_path, index_col=0, parse_dates=True)
        except Exception as read_err:
            print(f"Error reading local FRED cache: {read_err}")

    if master_fred is not None and series_id in master_fred.columns:
        _warn_fred_cache_stale(cache_path, master_fred)
        print(f"  Using local fallback for {series_id}")
        return master_fred[series_id].ffill()
    else:
        if _offline_or_snapshot():
            raise RuntimeError(
                f"FRED {series_id} unavailable: not in {cache_path} and "
                f"offline/snapshot mode forbids a FRED download. Rebuild "
                f"the cache with: {_FRED_REBUILD_CMD}"
            )
        print(f"  Fetching {series_id} from FRED...")
        try:
            series = web.DataReader(series_id, "fred", start=start)
            series = series[series_id].ffill()

            # Save/update cache
            if master_fred is None:
                master_fred = pd.DataFrame(index=series.index)
            master_fred[series_id] = series
            master_fred.to_csv(cache_path)
            print(f"  Saved/updated FRED cache: {cache_path}")

            return series
        except Exception as e:
            raise RuntimeError(
                f"FRED {series_id} unavailable: not in {cache_path} and "
                f"download failed ({e}). Rebuild the cache with: "
                f"{_FRED_REBUILD_CMD}"
            ) from e


if __name__ == "__main__":
    # Quick test
    test_tickers = ["SPY", "IEF", "VNQ", "GLD", "DBC", "SHY", "CASH"]
    prices = load_prices_with_fallback(test_tickers)
    if prices is not None:
        print("Sample prices:")
        print(prices.tail(3))
    else:
        print("Failed to load prices.")


def load_fred_with_fallback(
    series_id, csv_path="./data/fred_cache.csv", start_date="1900-01-01", force_local=FORCE_LOCAL
):
    """
    Modular loader for FRED data with optional forced-local mode.

    Modes:
    - Normal mode (force_local=False):
        1. Try downloading from FRED.
        2. If successful, update local CSV.
        3. If download fails, load from CSV.

    - Forced-local mode (force_local=True):
        Skip FRED entirely.
        Load only from CSV and error if missing.

    Raises RuntimeError (naming the manual rebuild step) when no data can
    be obtained; never returns None (Nov 14, 2026 hardening — the old
    silent None let callers degrade without a word). A stale cache still
    returns data, with a loud [FRED STALE] warning (once per process).
    """

    os.makedirs(os.path.dirname(csv_path), exist_ok=True)

    # ───────────────────────────────────────────────────────────────
    # 0. Forced-local mode
    # ───────────────────────────────────────────────────────────────
    if force_local:
        print(f"[FORCED LOCAL] Loading {series_id} from {csv_path} only...")
        if not os.path.exists(csv_path):
            raise RuntimeError(
                f"FRED {series_id} unavailable: local cache file {csv_path} "
                f"does not exist (forced-local mode; no download attempted). "
                f"Rebuild the cache with: {_FRED_REBUILD_CMD}"
            )

        try:
            master_fred = pd.read_csv(csv_path, index_col=0, parse_dates=True)
        except Exception as read_err:
            raise RuntimeError(
                f"FRED {series_id} unavailable: cannot read {csv_path} "
                f"({read_err}). Rebuild the cache with: {_FRED_REBUILD_CMD}"
            ) from read_err
        _warn_fred_cache_stale(csv_path, master_fred)

        if series_id not in master_fred.columns:
            raise RuntimeError(
                f"FRED {series_id} unavailable: {series_id} not found in "
                f"{csv_path} (forced-local mode; no download attempted). "
                f"Rebuild the cache with: {_FRED_REBUILD_CMD}"
            )

        print(f"  Success: Loaded {series_id} from local cache.")
        return master_fred[series_id].ffill()

    # ───────────────────────────────────────────────────────────────
    # 1. Try downloading from FRED
    # ───────────────────────────────────────────────────────────────
    try:
        print(f"  Attempting to download {series_id} from FRED...")
        new_data = web.DataReader(series_id, "fred", start=start_date)

        if new_data.empty:
            raise ValueError(f"Downloaded series {series_id} is empty.")

        # Update or create local cache
        if os.path.exists(csv_path):
            master_fred = pd.read_csv(csv_path, index_col=0, parse_dates=True)
            new_s = new_data[series_id].dropna()
            # Align to the cache's monthly frequency: daily-native series
            # (e.g. BAMLH0A0HYM2) must be resampled before assignment,
            # otherwise index misalignment wipes the column's history.
            new_m = new_s.resample("MS").last()
            full_idx = master_fred.index.union(new_m.index).sort_values()
            master_fred = master_fred.reindex(full_idx)
            # New download takes precedence (FRED revisions), old fills gaps.
            # (A series_id not yet in the cache has no old values to keep.)
            _old = (
                master_fred[series_id] if series_id in master_fred.columns else pd.Series(index=full_idx, dtype=float)
            )
            master_fred[series_id] = new_m.reindex(full_idx).combine_first(_old)
        else:
            master_fred = new_data

        master_fred.to_csv(csv_path)
        print(f"  Success: Updated {series_id} in {csv_path}")
        return master_fred[series_id].ffill()

    except Exception as e:
        print(f"  [FRED OFFLINE] Download failed for {series_id}: {e}")

        # ───────────────────────────────────────────────────────────────
        # 2. Fallback to local CSV
        # ───────────────────────────────────────────────────────────────
        if os.path.exists(csv_path):
            try:
                master_fred = pd.read_csv(csv_path, index_col=0, parse_dates=True)
                if series_id in master_fred.columns:
                    _warn_fred_cache_stale(csv_path, master_fred)
                    print(f"  Using local fallback for {series_id}")
                    return master_fred[series_id].ffill()
                else:
                    print(f"  Error: {series_id} not found in existing local cache.")
            except Exception as read_err:
                print(f"  Error reading local FRED cache: {read_err}")

        raise RuntimeError(
            f"FRED {series_id} unavailable: download failed and {series_id} "
            f"is not in {csv_path}. Rebuild the cache with: {_FRED_REBUILD_CMD}"
        ) from e
