#!/usr/bin/env python3
"""Build a frozen test-data snapshot for TAA_DATA_DIR mode.

Collects every data/cache file (parquet, csv, pkl, json, ...) from one or
more populated checkouts into OUT/data and OUT/data_cache. Earlier sources
win when the same file exists in several. Optionally writes OUT.tar.gz and
its sha256.

Usage:
  python tools/build_testdata.py --out /workspace/testdata_snapshot \
      --source . --source /other/checkout --extra /dir/with/loose/files --tar

--extra DIR copies loose files from DIR into OUT/data (e.g. hand-supplied
parquets such as sector_etf_prices_11 / regime_proxies / sgtrend_etf_ohlc).
Then run with:  TAA_DATA_DIR=/workspace/testdata_snapshot python run_all_strategies.py ...
"""

import argparse
import hashlib
import os
import shutil
import tarfile

SKIP_EXT = {".py", ".pyc", ".lock", ".md", ".sh", ".log", ".tmp"}
SKIP_DIRS = {"__pycache__", ".git"}


def _want(fn):
    return os.path.splitext(fn)[1].lower() not in SKIP_EXT and not fn.startswith(".")


def collect(src_root, dest_root, seen):
    n = 0
    if not os.path.isdir(src_root):
        return 0
    for dp, dn, fns in os.walk(src_root):  # no followlinks: skip junk links
        dn[:] = [d for d in dn if d not in SKIP_DIRS and not os.path.islink(os.path.join(dp, d))]
        rel = os.path.relpath(dp, src_root)
        for fn in fns:
            s = os.path.join(dp, fn)
            if not _want(fn) or os.path.islink(s) or os.path.getsize(s) == 0:
                continue
            key = os.path.normpath(os.path.join(rel, fn))
            if key in seen:
                continue
            d = os.path.join(dest_root, key)
            os.makedirs(os.path.dirname(d), exist_ok=True)
            shutil.copy2(s, d)
            seen.add(key)
            n += 1
    return n


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--source", action="append", default=[], help="checkout root containing data/ and data_cache/")
    ap.add_argument(
        "--extra", action="append", default=[], help="dir of loose files to place in OUT/data (wins over sources)"
    )
    ap.add_argument("--tar", action="store_true")
    a = ap.parse_args()
    if os.path.exists(a.out):
        shutil.rmtree(a.out)
    seen = {"data": set(), "data_cache": set()}
    for x in a.extra:
        print(f"extra {x}: {collect(x, os.path.join(a.out, 'data'), seen['data'])} files")
    for src in a.source or ["."]:
        for sub in ("data", "data_cache"):
            n = collect(os.path.join(src, sub), os.path.join(a.out, sub), seen[sub])
            print(f"{src}/{sub}: {n} new files")
    total = sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(a.out) for f in fs)
    print(f"snapshot: {sum(map(len, seen.values()))} files, {total / 1e6:.1f} MB -> {a.out}")
    if a.tar:
        tgz = a.out.rstrip("/") + ".tar.gz"
        with tarfile.open(tgz, "w:gz") as t:
            t.add(a.out, arcname=os.path.basename(a.out.rstrip("/")))
        digest = sha256(tgz)
        with open(tgz + ".sha256", "w") as f:
            f.write(f"{digest}  {os.path.basename(tgz)}\n")
        print(f"tarball: {tgz} {os.path.getsize(tgz) / 1e6:.1f} MB sha256 {digest}")


if __name__ == "__main__":
    main()
