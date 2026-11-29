#!/usr/bin/env python3
"""Sensitivity audit for the unspecified rolling-GARCH choices in Zhou et al. (2012).

This is a research diagnostic, not a new trading strategy. It holds the proxy
panel, signal, full-sample moment estimator, constrained optimizer, and
portfolio-return accounting fixed while varying only the GARCH rolling window.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from sandbox_strategy_zhou_zhu_qiang_2012 import full_sample_paper_backtest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--panel",
        default="research/sandbox/data/zhou_zhu_qiang_2012_daily.csv",
    )
    parser.add_argument(
        "--windows",
        default="756,1260,1890",
        help="Rolling GARCH estimation windows in trading sessions.",
    )
    parser.add_argument("--refit-every", type=int, default=21)
    parser.add_argument(
        "--output",
        default="research/sandbox/results/zhou_2012_garch_sensitivity.csv",
    )
    args = parser.parse_args()

    panel_path = Path(args.panel)
    if not panel_path.exists():
        raise FileNotFoundError(f"Missing panel: {panel_path}")
    panel = pd.read_csv(panel_path, parse_dates=["Date"]).set_index("Date").sort_index()
    windows = [int(value) for value in args.windows.split(",") if value.strip()]
    if not windows or any(value < 252 for value in windows):
        raise ValueError("Each GARCH window must be at least 252 sessions.")
    if args.refit_every < 1:
        raise ValueError("--refit-every must be positive.")

    frames = []
    for window in windows:
        result = full_sample_paper_backtest(
            panel,
            garch_window=window,
            garch_refit_every=args.refit_every,
        )
        result.insert(0, "garch_window", window)
        result.insert(1, "garch_refit_every", args.refit_every)
        frames.append(result)
        print(
            f"Completed window={window}, refit_every={args.refit_every}; "
            f"rows={len(result)}"
        )

    combined = pd.concat(frames, ignore_index=True)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    combined.to_csv(output, index=False)
    focus = combined.loc[
        (combined["lookback"] == 200)
        & (combined["gamma"] == 4)
        & (combined["strategy"].isin(["GMA", "Pure MA", "Fixed"])),
        [
            "garch_window",
            "garch_refit_every",
            "strategy",
            "mean_ann",
            "std_ann",
            "ce_ann",
            "sharpe",
            "maxdd",
            "sell_state_weight",
            "buy_state_weight",
            "unconstrained_xi_fix",
            "unconstrained_xi_mv",
            "moment_observations",
        ],
    ]
    print("\n200-day / gamma=4 comparison:")
    print(focus.to_string(index=False))
    print(f"Saved full sensitivity grid to {output}")


if __name__ == "__main__":
    main()
