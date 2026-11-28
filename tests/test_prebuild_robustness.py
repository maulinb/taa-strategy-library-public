#!/usr/bin/env python3
"""Unit test for the prebuild stale-cache-failure tolerance (issue #67).

Covers _collect_prebuild_result in run_all_strategies.py:
  (a) future raises + cache file present and non-empty -> loud warning,
      returns the cache name, run continues
  (b) future raises + cache file absent -> re-raises the original exception
  (c) future raises + cache file present but EMPTY -> re-raises (empty is
      not healed; ensure_cache treats empty as missing too)
  (d) future succeeds -> returns the future's value unchanged

Run: python3 tests/test_prebuild_robustness.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import concurrent.futures as cf
import io
import os
import sys
import tempfile
from contextlib import redirect_stdout

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import run_all_strategies as ras


def _failed_future(exc):
    f = cf.Future()
    f.set_exception(exc)
    return f


def _ok_future(name):
    f = cf.Future()
    f.set_result(name)
    return f


def main():
    failures = []
    tmp = tempfile.mkdtemp(prefix="prebuild_test_")
    data_dir = os.path.join(tmp, "data")
    os.makedirs(data_dir)
    real_here = ras.HERE
    ras.HERE = tmp  # helper resolves os.path.join(HERE, "data", name)
    try:
        # (a) raises + file present & non-empty -> warn + return name
        name = "healed_cache.parquet"
        with open(os.path.join(data_dir, name), "wb") as fh:
            fh.write(b"x" * 100)
        buf = io.StringIO()
        with redirect_stdout(buf):
            out = ras._collect_prebuild_result(_failed_future(RuntimeError("builder boom")), name)
        if out != name:
            failures.append(f"(a) expected {name!r}, got {out!r}")
        warned = buf.getvalue()
        if "WARNING" not in warned or name not in warned or "builder boom" not in warned:
            failures.append(f"(a) warning not loud/informative: {warned!r}")

        # (d) success path unchanged
        if ras._collect_prebuild_result(_ok_future("ok.csv"), "ok.csv") != "ok.csv":
            failures.append("(d) success path did not return future value")

        # (b) raises + file absent -> re-raise original
        try:
            ras._collect_prebuild_result(_failed_future(RuntimeError("builder boom")), "missing.csv")
            failures.append("(b) did not re-raise for missing cache")
        except RuntimeError as e:
            if "builder boom" not in str(e):
                failures.append(f"(b) wrong exception re-raised: {e!r}")

        # (c) raises + file present but empty -> re-raise
        open(os.path.join(data_dir, "empty.csv"), "wb").close()
        try:
            ras._collect_prebuild_result(_failed_future(RuntimeError("builder boom")), "empty.csv")
            failures.append("(c) did not re-raise for empty cache")
        except RuntimeError:
            pass
    finally:
        ras.HERE = real_here

    if failures:
        for f_ in failures:
            print("FAIL:", f_)
        return 1
    print("test_prebuild_robustness: all 4 checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
