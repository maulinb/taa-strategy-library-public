#!/usr/bin/env python3
"""Registry check: every cache in data/ensure_cache.py BUILDERS must resolve
to a builder script that exists.

Run: python3 tests/test_registry.py
"""

import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

from data.ensure_cache import BUILDERS, BUNDLED_ONLY


def main():
    data_dir = os.path.join(HERE, "data")
    failures = []
    for cache, builder in sorted(BUILDERS.items()):
        if cache in BUNDLED_ONLY:
            if not os.path.exists(os.path.join(data_dir, cache)):
                failures.append(f"{cache} (bundled cache file missing)")
            continue
        path = os.path.join(data_dir, builder)
        if not os.path.exists(path):
            failures.append(f"{cache} -> {builder} (script missing)")
    print(f"Registry: {len(BUILDERS)} caches registered.")
    if failures:
        print(f"{len(failures)} broken builder reference(s):")
        for f_ in failures:
            print(f"  {f_}")
        sys.exit(1)
    print("All builder scripts resolve.")


if __name__ == "__main__":
    main()
