#!/usr/bin/env python3
"""Find docstring figures that quote a moved standalone stat (proposal #34).

Reads the reconciliation CSV (/tmp/prop34_reconciliation.csv) and, for each
file with a material move, searches the file's module docstring for the OLD
figure rendered the way docstrings usually quote it (CAGR/MaxDD as percents
with 1-2 decimals, Sharpe with 2 decimals). Prints candidate lines so a
human can decide whether the docstring quotes the standalone figure (update
it) or the runner figure (leave it — runner figures did not move).

Usage: python3 tools/find_docstring_figures.py [--csv /tmp/prop34_reconciliation.csv]
"""

import argparse
import os

import pandas as pd

ROOT = os.path.join(os.path.dirname(__file__), "..")


def _fmts(value, kind):
    """Renderings of a figure as a docstring might quote it."""
    if value is None or (isinstance(value, float) and value != value):
        return []
    out = set()
    if kind in ("cagr", "maxdd"):
        pct = value * 100
        for dec in (2, 1, 0):
            out.add(f"{pct:.{dec}f}%")
            out.add(f"{pct:.{dec}f} percent")
        out.add(f"{value:.4f}")
        out.add(f"{value:.3f}")
    else:  # sharpe
        for dec in (2, 3, 1):
            out.add(f"{value:.{dec}f}")
    return sorted(out, key=len, reverse=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default="/tmp/prop34_reconciliation.csv")
    args = ap.parse_args()

    df = pd.read_csv(args.csv)
    loc = df[df["scope"] == "local_stats"].copy()
    # Per file, the largest absolute move across its modes.
    loc["move"] = loc["d_sharpe"].abs() + loc["d_cagr_pp"].abs() / 10 + loc["d_maxdd_pp"].abs() / 10
    files = sorted(loc.groupby("file")["move"].max().items(), key=lambda kv: -kv[1])
    for fname, _ in files:
        sub = loc[loc["file"] == fname]
        # Representative old figures: the mode with the biggest Sharpe move.
        row = sub.reindex(sub["d_sharpe"].abs().sort_values(ascending=False).index).iloc[0]
        path = os.path.join(ROOT, fname)
        text = open(path, encoding="utf-8").read()
        # Module docstring = text up to the first top-level code (approx:
        # first 400 lines or up to the first "import" block end).
        head = "\n".join(text.splitlines()[:400])
        hits = []
        for kind, old in (
            ("cagr", row["old_cagr"]),
            ("sharpe", row["old_sharpe"]),
            ("maxdd", row["old_maxdd"]),
        ):
            for fmt in _fmts(old, kind):
                for i, line in enumerate(head.splitlines(), 1):
                    if fmt in line and "perf_stats" not in line:
                        hits.append((kind, fmt, i, line.strip()))
                        break
        print(
            f"\n== {fname} (mode {row['mode']}: "
            f"CAGR {row['old_cagr']:.2%}->{row['new_cagr']:.2%} "
            f"Sharpe {row['old_sharpe']:.2f}->{row['new_sharpe']:.2f} "
            f"MaxDD {row['old_maxdd']:.2%}->{row['new_maxdd']:.2%})"
        )
        if not hits:
            print("   no docstring line quotes the old figures at 0-2dp")
        for kind, fmt, ln, line in hits:
            print(f"   [{kind} {fmt}] L{ln}: {line[:150]}")


if __name__ == "__main__":
    main()
