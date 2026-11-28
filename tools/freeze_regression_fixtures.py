#!/usr/bin/env python3
"""Freeze the regression test's data fixtures (one-off, re-runnable).

Builds the hermetic inputs tests/test_regression.py reads so the 17
golden checks produce identical numbers locally and in CI:

  tests/fixtures/regression_panel.parquet
      The shared price panel build_panel() returns (union tickers of the
      17 strategies, 2008-01-01..2024-12-31, weekdays, ffilled exactly as
      load_prices_with_fallback returns it). Captured by RUNNING build_panel
      once against the live maintained panel -- never hand-built from the
      raw CSV, so it reproduces the local run by construction.
  tests/fixtures/fred_cache.csv
      Copy of data/fred_cache.csv (FRED series DGA / Merton need).
  tests/fixtures/fcfaristocrats_pit.parquet
      Row-slice (<= 2024-12-31) of data/fcfaristocrats_pit.parquet.
  tests/fixtures/fundamentals_ttm_pit.parquet
      Row-slice (<= 2024-12-31) of data/fundamentals_ttm_pit.parquet.
  tests/fixtures/fundamentals_pit_q.csv
      Row-slice (date <= 2024-12-31) of data/fundamentals_pit_q.csv
      (stock_pit loads it at runtime for the FCF strategy; sliced on the
      fiscal date, not acceptedDate, so restatements still dedup right).
  tests/fixtures/sp500_ohlcv.parquet
      Close+Open slice (<= 2024-12-31) of data/sp500_ohlcv.parquet
      (accruals only reads Close/Open).
  tests/fixtures/sp500_sectors.csv / sp500_constituents.csv
      Copies of the sector / constituent lists (fcf reads sectors).
  tests/fixtures/taa_prices.csv
      Slim column-slice (Date + Sepp-Lucic's 26-ticker UNIVERSE, all rows)
      of the raw data/taa_prices.csv. Sepp-Lucic ignores the panel passed
      to it and reads this file directly, then ffills it itself -- so the
      slice is taken from the RAW live file, not the ffilled panel.
  tests/fixtures/DBA_daily.csv, DBB_daily.csv, DBE_daily.csv, DBP_daily.csv
      Copies of CommDual's daily files (it downloads via yfinance when
      they are absent).

The test copies the data/ files into place ONLY when absent, so a live
cache is never overwritten; the panel is read directly from fixtures.
Idempotent: fixtures that already exist are left alone (re-run with
--force to rebuild one). Re-freezing is legitimate when the underlying
data is deliberately updated (then the goldens must be regenerated too --
see tools/regen_regression_goldens.py). Record the freeze in the manifest.

Usage:
    python3 tools/freeze_regression_fixtures.py [--force]
"""

import argparse
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tests"))
os.chdir(REPO)

import pandas as pd  # noqa: E402
import test_regression as tr  # noqa: E402

FIXTURES = REPO / "tests" / "fixtures"
WINDOW_END = "2024-12-31"

FROZEN_NAMES = {
    "regression_panel.parquet",
    "fred_cache.csv",
    "fcfaristocrats_pit.parquet",
    "fundamentals_ttm_pit.parquet",
    "fundamentals_pit_q.csv",
    "sp500_ohlcv.parquet",
    "sp500_sectors.csv",
    "sp500_constituents.csv",
    "taa_prices.csv",
    "DBA_daily.csv",
    "DBB_daily.csv",
    "DBE_daily.csv",
    "DBP_daily.csv",
}


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _slice_parquet(src, dst, what):
    df = pd.read_parquet(src).sort_index()
    sl = df.loc[:WINDOW_END]
    sl.to_parquet(dst, compression="snappy")
    print(f"  {what}: {df.shape} -> {sl.shape}, {dst.stat().st_size / 1e6:.2f} MB")
    return dst


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="rebuild fixtures that already exist")
    a = ap.parse_args()

    def need(name):
        p = FIXTURES / name
        if p.exists() and not a.force:
            print(f"  {name}: exists, skipping")
            return None
        return p

    old = json.loads((FIXTURES / "regression_20261015.json").read_text())

    # 1. Frozen panel: capture exactly what build_panel() returns against
    # the live maintained panel (downloads/merges once, as the old test did).
    panel_path = need("regression_panel.parquet")
    if panel_path is not None:
        keys = [k for k, v in old["strategies"].items() if "error" not in v]
        panel_keys, self_loading = [], []
        for key in keys:
            mod_name, mode = key.split(":", 1)
            import importlib

            cls = getattr(importlib.import_module(mod_name), tr.CLASS_MAP[key])
            algo = cls.from_registry(mode)
            tk = tr._strategy_tickers(algo, cls)
            is_pit = bool(getattr(algo, "PIT_MANAGED_UNIVERSE", False))
            (panel_keys if (tk or is_pit) else self_loading).append(key)
        print(f"panel keys: {len(panel_keys)}, self-loading: {len(self_loading)} {self_loading}")
        print("building panel (one live load_prices_with_fallback call)...")
        prices, specs = tr.build_panel(old, panel_keys)
        prices.to_parquet(panel_path, compression="snappy")
        print(f"  panel: {prices.shape}, {panel_path.stat().st_size / 1e6:.2f} MB")
        print(f"  panel index: {prices.index.min()} -> {prices.index.max()}")
        print(f"  panel cols: {len(prices.columns)}")

    # 2. FRED cache (whole file; 152 KB).
    if need("fred_cache.csv") is not None:
        shutil.copy2(REPO / "data" / "fred_cache.csv", FIXTURES / "fred_cache.csv")
        print(f"  fred_cache.csv: {(FIXTURES / 'fred_cache.csv').stat().st_size / 1e3:.1f} KB")

    # 3. PIT slices (row-slices; same values/dtypes as the live files).
    if need("fcfaristocrats_pit.parquet") is not None:
        _slice_parquet(
            REPO / "data" / "fcfaristocrats_pit.parquet",
            FIXTURES / "fcfaristocrats_pit.parquet",
            "fcfaristocrats_pit",
        )
    if need("fundamentals_ttm_pit.parquet") is not None:
        _slice_parquet(
            REPO / "data" / "fundamentals_ttm_pit.parquet",
            FIXTURES / "fundamentals_ttm_pit.parquet",
            "fundamentals_ttm_pit",
        )
    if need("fundamentals_pit_q.csv") is not None:
        q = pd.read_csv(REPO / "data" / "fundamentals_pit_q.csv", parse_dates=["date"])
        sl = q[q["date"] <= WINDOW_END]
        sl.to_csv(FIXTURES / "fundamentals_pit_q.csv", index=False)
        print(
            f"  fundamentals_pit_q: {q.shape} -> {sl.shape}, "
            f"{(FIXTURES / 'fundamentals_pit_q.csv').stat().st_size / 1e6:.2f} MB"
        )
    if need("sp500_ohlcv.parquet") is not None:
        px = pd.read_parquet(REPO / "data" / "sp500_ohlcv.parquet").sort_index()
        co = px.loc[:WINDOW_END][["Close", "Open"]]
        co.to_parquet(FIXTURES / "sp500_ohlcv.parquet", compression="snappy")
        print(
            f"  sp500_ohlcv Close+Open: {px.shape} -> {co.shape}, "
            f"{(FIXTURES / 'sp500_ohlcv.parquet').stat().st_size / 1e6:.2f} MB"
        )

    # 4. Sector / constituent lists.
    for name in ("sp500_sectors.csv", "sp500_constituents.csv"):
        if need(name) is not None:
            shutil.copy2(REPO / "data" / name, FIXTURES / name)
            print(f"  {name}: {(FIXTURES / name).stat().st_size / 1e3:.1f} KB")

    # 5. Slim taa_prices.csv for Sepp-Lucic (raw live values, Date + UNIVERSE).
    if need("taa_prices.csv") is not None:
        import strategy_sepplucic as sep

        cols = ["Date"] + list(sep.UNIVERSE)
        slim = pd.read_csv(REPO / "data" / "taa_prices.csv", usecols=cols)
        slim.to_csv(FIXTURES / "taa_prices.csv", index=False)
        print(
            f"  taa_prices.csv (slim, {len(cols)} cols): {slim.shape}, "
            f"{(FIXTURES / 'taa_prices.csv').stat().st_size / 1e6:.2f} MB"
        )

    # 6. CommDual daily files (whole; small).
    for name in ("DBA_daily.csv", "DBB_daily.csv", "DBE_daily.csv", "DBP_daily.csv"):
        if need(name) is not None:
            shutil.copy2(REPO / "data" / name, FIXTURES / name)
            print(f"  {name}: {(FIXTURES / name).stat().st_size / 1e3:.1f} KB")

    # 7. Manifest for the audit trail (refresh only when something changed).
    manifest_path = FIXTURES / "regression_fixtures_manifest.json"
    manifest = {
        "frozen": "2026-11-08",
        "window": old["window"],
        "panel_keys": 17,
        "files": {},
    }
    if manifest_path.exists():
        try:
            manifest["panel_keys"] = json.loads(manifest_path.read_text()).get("panel_keys", 17)
        except Exception:
            pass
    for name in sorted(FROZEN_NAMES):
        p = FIXTURES / name
        if p.exists():
            manifest["files"][name] = {
                "bytes": p.stat().st_size,
                "sha256": _sha256(p),
            }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    total = sum(v["bytes"] for v in manifest["files"].values())
    print(f"fixtures total: {total / 1e6:.1f} MB across {len(manifest['files'])} files")
    print("manifest written: tests/fixtures/regression_fixtures_manifest.json")


if __name__ == "__main__":
    main()
