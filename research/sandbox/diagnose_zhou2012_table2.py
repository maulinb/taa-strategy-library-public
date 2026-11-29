#!/usr/bin/env python3
"""Reproduce Zhou, Zhu & Qiang (2012) Table 2 conditional return diagnostics.

Table 2 reports simple market total returns (not the log excess returns used
in the GMA estimation equations). Returns include dividends; the binary MA
signal uses ex-dividend prices. The close-t signal is paired with return t+1.
This is a proxy-data audit, not an exact replication of the authors' source.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

try:
    from research.sandbox.sandbox_strategy_zhou_zhu_qiang_2012 import (
        arithmetic_ma_signal,
    )
except ModuleNotFoundError:
    from sandbox_strategy_zhou_zhu_qiang_2012 import (
        arithmetic_ma_signal,
        log_excess_returns,
    )


PAPER_TABLE_2 = {
    20: {
        "buy": (8.29, 14.70, -0.12, 13.46),
        "sell": (8.44, 22.23, 0.04, 18.06),
        "all": (8.33, 18.19, -0.01, 20.01),
    },
    200: {
        "buy": (12.27, 14.27, -0.27, 15.28),
        "sell": (0.72, 24.09, 0.13, 15.59),
        "all": (8.33, 18.19, -0.01, 20.01),
    },
    250: {
        "buy": (11.36, 14.55, -0.99, 27.66),
        "sell": (2.31, 24.01, 0.46, 12.60),
        "all": (8.33, 18.19, -0.01, 20.01),
    },
}


def simple_total_returns(total_return_index: pd.Series) -> pd.Series:
    """Convert a dividend-inclusive total-return index to simple daily returns."""
    values = pd.to_numeric(total_return_index, errors="coerce").astype(float)
    if (values.dropna() <= 0.0).any():
        raise ValueError("Total-return index values must be positive.")
    return values.pct_change(fill_method=None).rename("market_return")


def conditional_return_statistics(
    market_returns: pd.Series, signal: pd.Series
) -> pd.DataFrame:
    """Return annualized simple-return mean/volatility and daily skew/kurtosis."""
    paired = pd.concat(
        {
            "market_return": pd.to_numeric(market_returns, errors="coerce"),
            "signal": pd.to_numeric(signal, errors="coerce").shift(1),
        },
        axis=1,
    ).replace([np.inf, -np.inf], np.nan).dropna()
    if paired.empty or not paired["signal"].isin([0.0, 1.0]).all():
        raise ValueError("Need paired daily returns and a binary lagged MA signal.")

    rows = []
    for label, sample in (
        ("buy", paired.loc[paired["signal"] == 1.0, "market_return"]),
        ("sell", paired.loc[paired["signal"] == 0.0, "excess"]),
        ("all", paired["market_return"]),
    ):
        if len(sample) < 2:
            raise ValueError(f"Insufficient observations for {label} state.")
        rows.append(
            {
                "state": label,
                "observations": int(len(sample)),
                "fraction": float(len(sample) / len(paired)),
                "mean_ann_pct": float(sample.mean() * 252.0 * 100.0),
                "std_ann_pct": float(sample.std(ddof=1) * np.sqrt(252.0) * 100.0),
                "skew": float(sample.skew()),
                "kurtosis": float(sample.kurt() + 3.0),
            }
        )
    return pd.DataFrame(rows).set_index("state")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--panel",
        default="research/sandbox/data/zhou_zhu_qiang_2012_daily.csv",
    )
    parser.add_argument(
        "--output",
        default="research/sandbox/results/zhou_2012_table2_conditional_returns.csv",
    )
    args = parser.parse_args()

    panel_path = Path(args.panel)
    if not panel_path.exists():
        raise FileNotFoundError(f"Missing panel: {panel_path}")
    panel = pd.read_csv(panel_path, parse_dates=["Date"]).set_index("Date").sort_index()
    required = {"ASSET_TR", "PRICE", "RF"}
    missing = required.difference(panel.columns)
    if missing:
        raise ValueError(f"Missing panel columns: {sorted(missing)}")

    market_returns = simple_total_returns(panel["ASSET_TR"])
    frames = []
    for lookback in (20, 200, 250):
        signal = arithmetic_ma_signal(panel["PRICE"], lookback=lookback)
        stats = conditional_return_statistics(market_returns, signal)
        stats.insert(0, "lookback", lookback)
        stats = stats.reset_index()
        frames.append(stats)
        print(f"\nL={lookback} days; paper targets: {PAPER_TABLE_2[lookback]}")
        print(stats.to_string(index=False, float_format=lambda value: f"{value:.4f}"))

    result = pd.concat(frames, ignore_index=True)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(output, index=False)
    print(f"Saved Table 2 proxy comparison to {output}")


if __name__ == "__main__":
    main()
