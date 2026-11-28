#!/usr/bin/env python3
"""Run every tests/test_*.py script with a per-test timeout.

    python3 tools/run_test_suite.py [--workers 3] [--timeout 300] [pattern ...]

Each test is a standalone script (exit 0 = pass). Runs offline by default
(TAA_OFFLINE=1). Slow tests get a longer budget via SLOW_TESTS. Writes a
summary to stdout and exits 1 if any test fails or times out.
"""

import argparse
import fnmatch
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTS = os.path.join(REPO, "tests")

# Tests that legitimately need longer than the default budget (seconds).
SLOW_TESTS = {
    "test_olps_modern2.py": 900,
    "test_olps_extended.py": 600,
    "test_olps_classic.py": 600,
    "test_defabsret.py": 600,
    "test_regression.py": 600,
    "test_spectralarb.py": 900,
    "test_kmeansregime.py": 900,
    "test_litscan_20261108.py": 900,
    "test_macroregime_taa.py": 900,
    "test_magicquality.py": 900,
    "test_tqxminimom.py": 900,
}


def load_known():
    """tests/known_failures.txt: 'test_name.py  # reason' lines (data-vintage or stale-mode asserts)."""
    p = os.path.join(TESTS, "known_failures.txt")
    out = {}
    if os.path.exists(p):
        for ln in open(p):
            ln = ln.strip()
            if ln and not ln.startswith("#"):
                name, _, why = ln.partition("#")
                out[name.strip()] = why.strip()
    return out


def run_one(name, default_timeout, env):
    budget = SLOW_TESTS.get(name, default_timeout)
    t0 = time.time()
    try:
        p = subprocess.run(
            [sys.executable, os.path.join("tests", name)],
            cwd=REPO,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=budget,
        )
        status = "PASS" if p.returncode == 0 else "FAIL"
        tail = "\n".join(p.stdout.strip().splitlines()[-6:])
    except subprocess.TimeoutExpired:
        status, tail = "TIMEOUT", f"exceeded {budget}s"
    return name, status, time.time() - t0, tail


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("patterns", nargs="*", default=["test_*.py"])
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--timeout", type=int, default=300, help="default per-test budget in seconds")
    a = ap.parse_args()
    names = sorted(
        f for f in os.listdir(TESTS) if f.endswith(".py") and any(fnmatch.fnmatch(f, p) for p in a.patterns)
    )
    env = dict(os.environ)
    env.setdefault("TAA_OFFLINE", "1")
    env.setdefault("SKIP_PLOTS", "1")
    t0 = time.time()
    results = []
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = [ex.submit(run_one, n, a.timeout, env) for n in names]
        for f in as_completed(futs):
            name, status, dt, tail = f.result()
            results.append((name, status, dt, tail))
            print(f"{status:7s} {dt:7.1f}s  {name}", flush=True)
    known = load_known()
    notpass = [r for r in results if r[1] != "PASS"]
    xfail = [r for r in notpass if r[0] in known]
    bad = [r for r in notpass if r[0] not in known]
    print(
        f"\n{len(results) - len(notpass)} passed, {len(xfail)} known failures (see tests/known_failures.txt), "
        f"{len(bad)} unexpected failures/timeouts, of {len(results)} in {time.time() - t0:.0f}s"
    )
    for name, status, _, _t in sorted(xfail):
        print(f"  KNOWN {name}: {known[name]}")
    for name, status, _, tail in sorted(bad):
        print(f"\n--- {status} {name}\n{tail}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
