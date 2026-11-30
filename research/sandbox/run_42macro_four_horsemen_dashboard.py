#!/usr/bin/env python3
"""Build and print the public-data Four Horsemen country risk dashboard."""

import os
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from research.sandbox.sandbox_strategy_42macro_four_horsemen import (
    PILLARS,
    build_four_horsemen_dashboard,
)

DATA_DIR = os.path.join(ROOT, "data", "four_horsemen")


def read_input(name):
    path = os.path.join(DATA_DIR, name)
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Missing {path}; run data/pull_42macro_four_horsemen_data.py first"
        )
    return pd.read_csv(path)


def main():
    wpp = read_input("wpp_population.csv")
    credit = read_input("bis_credit.csv")
    dsr = read_input("bis_dsr.csv")
    world_bank = read_input("world_bank.csv")
    ilo_epr = read_input("ilo_prime_age_epr.csv")
    dashboard = build_four_horsemen_dashboard(
        wpp, credit, dsr, world_bank, ilo_epr
    )
    if dashboard.empty:
        raise RuntimeError("Four Horsemen dashboard returned no countries")
    output = os.path.join(ROOT, "data", "four_horsemen_dashboard.csv")
    dashboard.to_csv(output, index=False)
    print(f"FOUR_HORSEMEN_COUNTRIES={len(dashboard)}")
    print(f"FOUR_HORSEMEN_FULL_COVERAGE={int(dashboard['overall_risk_score'].notna().sum())}")
    for pillar in PILLARS:
        score = f"{pillar}_risk_score"
        coverage = int(dashboard[score].notna().sum())
        print(f"FOUR_HORSEMEN_COVERAGE={pillar}:{coverage}")
        columns = ["iso3", "country", score]
        print(
            "FOUR_HORSEMEN_TOP_RISK="
            f"{pillar}:\n{dashboard[columns].dropna().sort_values(score, ascending=False).head(10).to_string(index=False)}"
        )
    overall = dashboard.dropna(subset=["overall_risk_score"])
    print(
        "FOUR_HORSEMEN_OVERALL_TOP_RISK=\n"
        + overall[
            ["iso3", "country", "overall_risk_score", "overall_risk_rank"]
        ].head(15).to_string(index=False)
    )
    print(f"FOUR_HORSEMEN_OUTPUT={output}")


if __name__ == "__main__":
    main()
