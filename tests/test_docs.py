#!/usr/bin/env python3
"""Docstring check: every strategy file must carry the 7 mandatory sections.

Run: python3 tests/test_docs.py
"""

import glob
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SECTIONS = [
    "SOURCE",
    "ALGORITHM INTUITION",
    "WHEN IT WORKS",
    "PAPER-UNIQUE",
    "DRAWDOWN ANATOMY",
    "WHERE TO FIND",
    "MAINTENANCE NOTE",
]


def main():
    files = sorted(glob.glob(os.path.join(HERE, "strategy_*.py")))
    failures = []
    for f in files:
        src = open(f, encoding="utf-8", errors="replace").read()
        # Only check the module docstring (text before the first code).
        doc = src.split('"""')
        doc_text = doc[1] if len(doc) > 2 else src[:4000]
        missing = [s for s in SECTIONS if s not in doc_text]
        if missing:
            failures.append((os.path.basename(f), f"missing sections: {missing}"))
    if failures:
        print(f"{len(failures)} file(s) missing doc sections:")
        for mod, err in failures:
            print(f"  {mod}: {err}")
        sys.exit(1)
    print(f"All {len(files)} strategy files carry the 7 doc sections.")


if __name__ == "__main__":
    main()
