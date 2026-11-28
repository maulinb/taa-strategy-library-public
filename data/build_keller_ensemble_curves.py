#!/usr/bin/env python3
"""Build data/keller_ensemble_curves.parquet.

Extracts the 14 Keller-family member equity curves needed by
strategy_keller_unanimity.py and strategy_keller_majority.py from the
full-library equity curves file.

The member lists are the greedy-selected sets from the Keller N-way
hybrid study (research/keller_nway_20261012.csv):
  - majority N=10 members
  - unanimity N=9 members
  - union = 14 unique curves

Fails loudly if data/equity_curves.parquet is missing (it is produced by
the full-library run) or if any member column is absent.
"""

import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "equity_curves.parquet")
DST = os.path.join(HERE, "keller_ensemble_curves.parquet")

MEMBERS = [
    "HAAGold [haa_gold_standard]",
    "RiskAdjustedAllocation [raa_risky]",
    "PragmaticAssetAllocation [paa_full]",
    "RiskAdjustedAllocation [raa_loose]",
    "RobustAssetAllocation [raa_balanced]",
    "DefensiveAssetAllocation",
    "RiskAdjustedAllocation [raa_ue]",
    "ProtectiveAssetAllocation",
    "RiskAdjustedAllocation [raa_cash]",
    "PragmaticAssetAllocation [paa_mom_only]",
    "HybridAssetAllocation [haa_simple_spy]",
    "PAABreadth [paa]",
    "HybridAssetAllocation [haa_balanced_g9t4]",
    "PragmaticAssetAllocation [paa_mom_trend]",
]


def main():
    if not os.path.exists(SRC) or os.path.getsize(SRC) == 0:
        raise FileNotFoundError(
            "Missing data/equity_curves.parquet. It is produced by the "
            "full-library run (run_all or equivalent). Build that first, "
            "then re-run this builder."
        )
    eq = pd.read_parquet(SRC)
    missing = [m for m in MEMBERS if m not in eq.columns]
    if missing:
        raise KeyError(
            "Member curves absent from data/equity_curves.parquet: "
            + ", ".join(missing)
            + ". Re-run the full library so all member strategies are present."
        )
    out = eq[MEMBERS].copy()
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(out, DST)
    print(f"Wrote {DST}: shape {out.shape}, {out.index[0].date()} -> {out.index[-1].date()}")


if __name__ == "__main__":
    sys.exit(main())
