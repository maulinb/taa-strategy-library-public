#!/usr/bin/env python3
"""Unit test for the FRED loader hardening (Nov 14, 2026, fix/fred-py314).

Covers data_loader.load_fred_series / load_fred_with_fallback:
  (a) series present in a fresh cache -> returned, no warning, no raise
  (b) series present in a stale cache (last date > 60d old) -> returned
      PLUS a loud [FRED STALE] warning naming the refresh step
  (c) series absent + offline mode -> load_fred_series raises RuntimeError
      naming data/pull_fred_cache.py (no pointless network attempt)
  (d) series absent + FRED download mocked to fail -> load_fred_series
      raises RuntimeError naming data/pull_fred_cache.py (was: silent None)
  (e) force_local + cache file missing -> load_fred_with_fallback raises
      RuntimeError naming data/pull_fred_cache.py (was: silent None)
  (f) force_local + series absent from cache -> raises RuntimeError
      (was: silent None)
  (g) force_local + series present -> returned
  (h) download mocked to fail + series in cache -> cached series returned
      (offline fallback still works)
  (i) download mocked to fail + series absent from cache -> raises
      RuntimeError naming data/pull_fred_cache.py (was: silent None)
  (j) the stale warning fires once per cache path per process

No network is touched: the FRED download is monkeypatched to fail, and
offline mode is set via TAA_OFFLINE for (c).

Run: python3 tests/test_fred_loader_hardening.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import io
import os
import sys
import tempfile
from contextlib import redirect_stdout
from unittest import mock

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import data_loader as dl


def _write_cache(path, last_date, series=("CPIAUCSL", "UNRATE")):
    idx = pd.date_range("2020-01-01", last_date, freq="MS")
    df = pd.DataFrame({s: [100.0 + i for i in range(len(idx))] for s in series}, index=idx)
    df.index.name = "DATE"
    df.to_csv(path)
    return df


def _expect_runtime_error(fn, needle, label, failures):
    try:
        fn()
    except RuntimeError as e:
        if needle not in str(e):
            failures.append(f"{label} wrong error (missing {needle!r}): {e!r}")
        return
    except Exception as e:  # noqa: BLE001 - any other error is a failure
        failures.append(f"{label} raised {type(e).__name__} instead of RuntimeError: {e!r}")
        return
    failures.append(f"{label} did not raise")


def main():
    failures = []
    tmp = tempfile.mkdtemp(prefix="fred_loader_test_")
    today = pd.Timestamp.today().normalize()

    def fresh_path(name):
        p = os.path.join(tmp, name)
        _write_cache(p, today)
        return p

    def stale_path(name):
        p = os.path.join(tmp, name)
        _write_cache(p, pd.Timestamp("2020-01-01"))
        return p

    dl._FRED_STALE_WARNED.clear()

    # (a) fresh cache, series present -> returned, no stale warning
    p = fresh_path("fresh.csv")
    buf = io.StringIO()
    with redirect_stdout(buf):
        s = dl.load_fred_series("CPIAUCSL", cache_path=p)
    if s is None or s.dropna().empty:
        failures.append("(a) fresh cache did not return the series")
    if "[FRED STALE]" in buf.getvalue():
        failures.append("(a) fresh cache wrongly warned stale")

    # (b) stale cache, series present -> returned + loud stale warning
    p = stale_path("stale.csv")
    buf = io.StringIO()
    with redirect_stdout(buf):
        s = dl.load_fred_series("UNRATE", cache_path=p)
    if s is None or s.dropna().empty:
        failures.append("(b) stale cache did not return the series")
    out = buf.getvalue()
    if "[FRED STALE]" not in out or "pull_fred_cache.py" not in out:
        failures.append(f"(b) stale warning not loud/informative: {out!r}")

    # (j) stale warning fires once per path per process
    buf = io.StringIO()
    with redirect_stdout(buf):
        dl.load_fred_series("UNRATE", cache_path=p)
    if "[FRED STALE]" in buf.getvalue():
        failures.append("(j) stale warning repeated for the same path")

    # (c) series absent + offline mode -> raise, naming the rebuild step
    p = fresh_path("no_series.csv")
    old_offline = os.environ.get("TAA_OFFLINE")
    os.environ["TAA_OFFLINE"] = "1"
    try:
        _expect_runtime_error(
            lambda: dl.load_fred_series("NOPE", cache_path=p),
            "pull_fred_cache.py",
            "(c)",
            failures,
        )
    finally:
        if old_offline is None:
            os.environ.pop("TAA_OFFLINE", None)
        else:
            os.environ["TAA_OFFLINE"] = old_offline

    # (d) series absent + download mocked to fail -> raise
    with mock.patch.object(dl.web, "DataReader", side_effect=RuntimeError("no network")):
        _expect_runtime_error(
            lambda: dl.load_fred_series("NOPE", cache_path=p),
            "pull_fred_cache.py",
            "(d)",
            failures,
        )

    # (e) force_local + cache file missing -> raise
    _expect_runtime_error(
        lambda: dl.load_fred_with_fallback("UNRATE", csv_path=os.path.join(tmp, "missing.csv")),
        "pull_fred_cache.py",
        "(e)",
        failures,
    )

    # (f) force_local + series absent -> raise
    _expect_runtime_error(
        lambda: dl.load_fred_with_fallback("NOPE", csv_path=p),
        "pull_fred_cache.py",
        "(f)",
        failures,
    )

    # (g) force_local + series present -> returned
    p2 = fresh_path("fresh2.csv")
    try:
        s = dl.load_fred_with_fallback("UNRATE", csv_path=p2)
    except Exception as e:  # noqa: BLE001
        failures.append(f"(g) force_local present series raised: {e!r}")
        s = None
    if s is None or s.dropna().empty:
        failures.append("(g) force_local present series not returned")

    # (h) download fails + series in cache -> cached series returned
    with mock.patch.object(dl.web, "DataReader", side_effect=RuntimeError("no network")):
        buf = io.StringIO()
        with redirect_stdout(buf):
            s = dl.load_fred_with_fallback("UNRATE", csv_path=p2, force_local=False)
        if s is None or s.dropna().empty:
            failures.append("(h) download-fail fallback did not return cached series")

    # (i) download fails + series absent -> raise
    with mock.patch.object(dl.web, "DataReader", side_effect=RuntimeError("no network")):
        _expect_runtime_error(
            lambda: dl.load_fred_with_fallback("NOPE", csv_path=p2, force_local=False),
            "pull_fred_cache.py",
            "(i)",
            failures,
        )

    if failures:
        for f_ in failures:
            print("FAIL:", f_)
        return 1
    print("test_fred_loader_hardening: all 10 checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
