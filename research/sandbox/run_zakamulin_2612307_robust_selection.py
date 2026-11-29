#!/usr/bin/env python3
"""Run Zakamulin (2015) 300-shape, 15-window median-rank selection audit."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd

from research.sandbox.zakamulin_robust_moving_average import (
    DATA_PATH,
    ZakamulinRobustMovingAverage,
    robust_selection_rankings,
)


def main() -> None:
    _, market, rf = ZakamulinRobustMovingAverage.load_monthly_inputs()
    price_history = pd.read_csv(DATA_PATH, parse_dates=["Date"]).set_index("Date")["P"].sort_index()
    detail, summary = robust_selection_rankings(
        price_history,
        market,
        rf,
        first_block_year=1875,
        last_block_year=2005,
    )
    output_dir = Path(__file__).resolve().parent / "results"
    output_dir.mkdir(parents=True, exist_ok=True)
    detail_path = output_dir / "zakamulin_2612307_300_shape_block_ranks.csv"
    summary_path = output_dir / "zakamulin_2612307_300_shape_median_ranks.csv"
    detail.to_csv(detail_path, index=False)
    summary.to_csv(summary_path, index=False)
    print(
        f"Completed {detail['block_start_year'].nunique()} complete 10-year blocks, "
        f"{detail['window'].nunique()} windows, {summary.shape[0]} candidate shapes."
    )
    print(summary.head(15).to_string(index=False))
    print(f"Wrote {detail_path} and {summary_path}")


if __name__ == "__main__":
    main()
