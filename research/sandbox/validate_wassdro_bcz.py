#!/usr/bin/env python3
"""Same-window validation for the BCZ Wasserstein DRO sandbox.

Run from the repository root:
    python research/sandbox/validate_wassdro_bcz.py

The harness compares the delta=0 classical target-variance control with
two fixed-delta BCZ Theorem 1 variants. It uses the library's canonical
perf_stats and Convention-A's single T+1 execution lag.
"""

from pathlib import Path

import pandas as pd

from research.sandbox.sandbox_strategy_wassdro_bcz import (
    TAA_PRICES,
    WASSDRO_BCZ_MODE_REGISTRY,
    WassersteinBCZ,
)
from taa_common.metrics import perf_stats


def _equity(result):
    daily_returns = (result.B.shift(1) * (result.X - 1.0)).sum(axis=1)
    return (1.0 + daily_returns.fillna(0.0)).cumprod()


def main():
    prices = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).sort_index()
    modes = list(WASSDRO_BCZ_MODE_REGISTRY)
    curves = {}
    rows = []
    for mode in modes:
        print(f"Running {mode} ...", flush=True)
        algo = WassersteinBCZ.from_registry(mode)
        result = algo.run(prices[algo.universe])
        curves[mode] = _equity(result)

    # Align every candidate to the latest first-invested date. This prevents
    # a longer warm-up from giving any variant a different evaluation window.
    common_start = max(curve.first_valid_index() for curve in curves.values())
    common_end = min(curve.last_valid_index() for curve in curves.values())
    for mode, curve in curves.items():
        aligned = curve.loc[common_start:common_end].dropna()
        stats = perf_stats(aligned)
        rows.append({
            "mode": mode,
            "start": str(stats["Start"]),
            "end": str(stats["End"]),
            "CAGR": stats["CAGR"],
            "Vol": stats["Vol"],
            "Sharpe": stats["Sharpe"],
            "MaxDD": stats["MaxDD"],
            "terminal_wealth": float(aligned.iloc[-1] / aligned.iloc[0]),
            "observations": len(aligned),
            "delta": WASSDRO_BCZ_MODE_REGISTRY[mode]["params"]["delta"],
            "alpha_bar": WASSDRO_BCZ_MODE_REGISTRY[mode]["params"]["alpha_bar"],
        })

    out = Path(TAA_PRICES).with_name("wassdro_bcz_validation.csv")
    report = pd.DataFrame(rows)
    report.to_csv(out, index=False)
    print(report.to_string(index=False))
    print(f"\nCommon evaluation window: {common_start.date()} -> {common_end.date()}")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
