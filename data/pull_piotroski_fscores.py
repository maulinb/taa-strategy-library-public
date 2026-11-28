#!/usr/bin/env python3
"""Builder: derive data/piotroski_fscores_pit.parquet from PIT fundamentals.

The derivation itself lives in strategy_piotroski.compute_pit_fscore_panel
(the strategy regenerates this cache on demand); this script makes that
derivation callable as a standalone data/ builder.

Derivation spec (from the strategy docstring):
  For each ticker and each fiscal quarter q with all three statements
  (income, balance sheet, cash flow) present, compute the 9 Piotroski
  signals on TTM(q) vs TTM(q-4). The score for quarter q becomes known at
  avail[q] = max acceptedDate over the 8 quarters of inputs. Month-end T
  sees the latest quarter with avail <= T (merge_asof). No lookahead:
  only rows with acceptedDate <= T ever enter the computation.

Inputs:
  - data/fundamentals_pit_q.csv (PIT quarterly statements w/ acceptedDate)
  - data/sp500_ohlcv.parquet (defines the month-end grid, >= 2015-01-31)
Output:
  - data/piotroski_fscores_pit.parquet (month-end x ticker panel)

Importing strategy_piotroski is side-effect free (no ensure_cache call at
import time), so there is no builder/strategy regress.

Usage:
    python3 data/pull_piotroski_fscores.py          # no-op if output exists
    python3 data/pull_piotroski_fscores.py --force  # full recompute
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
OUT = os.path.join(HERE, "piotroski_fscores_pit.parquet")
FUND_PIT_Q = os.path.join(HERE, "fundamentals_pit_q.csv")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="recompute even if the output file exists")
    args = ap.parse_args()

    if os.path.exists(OUT) and os.path.getsize(OUT) > 0 and not args.force:
        print(
            f"[pull_piotroski_fscores] {OUT} exists "
            f"({os.path.getsize(OUT)} bytes); nothing to do. "
            "Use --force to recompute."
        )
        return 0

    if not (os.path.exists(FUND_PIT_Q) and os.path.getsize(FUND_PIT_Q) > 0):
        raise RuntimeError(
            "[pull_piotroski_fscores] input missing: "
            f"{FUND_PIT_Q}\nManual step: run\n"
            "    python3 data/pull_fundamentals_pit.py "
            "--index sp500 --limit 60\n"
            "then re-run this builder."
        )

    sys.path.insert(0, REPO)
    # strategy_piotroski was quarantined to research/sandbox/ (30ee102);
    # import it from there, or from the root once it is promoted back.
    sys.path.insert(0, os.path.join(REPO, "research", "sandbox"))
    import strategy_piotroski as sp

    print("[pull_piotroski_fscores] computing PIT F-score panel (per-ticker loop; this takes a while)...", flush=True)
    panel = sp.compute_pit_fscore_panel(force=args.force)
    if panel is None or len(panel) == 0:
        raise RuntimeError(
            "[pull_piotroski_fscores] derivation returned an empty panel — refusing to leave a bad cache."
        )
    print(
        f"[pull_piotroski_fscores] wrote {OUT} "
        f"({panel.shape[0]} months x {panel.shape[1]} tickers, "
        f"{panel.index.min().date()}..{panel.index.max().date()})"
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as e:
        print(e, file=sys.stderr)
        sys.exit(1)
