#!/usr/bin/env python3
"""Reproduce Zhou, Zhu & Qiang (2012) Table 2 conditional return diagnostics.

Table 2 reports market-return moments. The paper defines its market return in
log terms; this diagnostic therefore uses daily log changes in the dividend-
inclusive total-return index. The MA signal uses ex-dividend prices, and the
close-t signal is paired with return t+1. The unconditional row uses the full
available return sample, independent of MA warm-up. This is a proxy-data audit,
not an exact replication of the authors' source.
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
    from sandbox_strategy_zhou_zhu_qiang_2012 import arithmetic_ma_signal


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


def log_total_returns(total_return_index: pd.Series) -> pd.Series:
    """Convert a dividend-inclusive total-return index to daily log returns."""
    values = pd.to_numeric(total_return_index, errors="coerce").astype(float)
    if (values.dropna() <= 0.0).any():
        raise ValueError("Total-return index values must be positive.")
    return np.log(values).diff().rename("market_return")


def conditional_return_statistics(
    market_returns: pd.Series, signal: pd.Series
) -> pd.DataFrame:
    """Return annualized log-return mean/volatility and daily skew/kurtosis."""
    returns = pd.to_numeric(market_returns, errors="coerce").replace(
        [np.inf, -np.inf], np.nan
    ).dropna()
    paired = pd.concat(
        {
            "market_return": pd.to_numeric(market_returns, errors="coerce"),
            "signal": pd.to_numeric(signal, errors="coerce").shift(1),
        },
        axis=1,
    ).replace([np.inf, -np.inf], np.nan).dropna()
    if returns.empty or paired.empty or not paired["signal"].isin([0.0, 1.0]).all():
        raise ValueError("Need market returns and paired binary lagged MA signals.")

    rows = []
    for label, sample in (
        ("buy", paired.loc[paired["signal"] == 1.0, "market_return"]),
        ("sell", paired.loc[paired["signal"] == 0.0, "market_return"]),
        ("all", returns),
    ):
        if len(sample) < 2:
            raise ValueError(f"Insufficient observations for {label} state.")
        rows.append(
            {
                "state": label,
                "observations": int(len(sample)),
                "fraction": float(
                    len(sample) / (len(paired) if label != "all" else len(returns))
                ),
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

    market_sources = [("schwert_sp500_shiller", "ASSET_TR")]
    if "FRENCH_MKT_TR" in panel.columns:
        market_sources.append(("french_crsp_value_weighted", "FRENCH_MKT_TR"))

    frames = []
    for source_name, market_col in market_sources:
        market_returns = log_total_returns(panel[market_col])
        for lookback in (20, 200, 250):
            signal = arithmetic_ma_signal(
                panel["PRICE"],
                lookback=lookback,
                segment=panel["PRICE_SEGMENT"] if "PRICE_SEGMENT" in panel.columns else None,
            )
            stats = conditional_return_statistics(market_returns, signal)
            stats.insert(0, "lookback", lookback)
            stats.insert(0, "market_source", source_name)
            stats = stats.reset_index()
            frames.append(stats)
            print(
                f"\nSource={source_name}; L={lookback} days; "
                f"paper targets: {PAPER_TABLE_2[lookback]}"
            )
            print(stats.to_string(index=False, float_format=lambda value: f"{value:.4f}"))

    result = pd.concat(frames, ignore_index=True)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(output, index=False)
    print(f"Saved Table 2 proxy comparison to {output}")


if __name__ == "__main__":
    main()
