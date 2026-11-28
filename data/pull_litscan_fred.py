#!/usr/bin/env python3
"""Build data/litscan_20261108_fred.csv from FRED public graph CSVs.

Registered with ensure_cache. DFF and DTB3, percent per annum.
"""

from __future__ import annotations

import os
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, "research", "sandbox"))

os.environ["LITSCAN_BUILDING"] = "1"

from litscan_common import load_fred  # noqa: E402


def main() -> None:
    frame = load_fred(["DFF", "DTB3"])
    print(f"[pull_litscan_fred] {frame.shape[0]} rows x {list(frame.columns)}", flush=True)


if __name__ == "__main__":
    main()
