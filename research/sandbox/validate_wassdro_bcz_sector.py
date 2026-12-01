#!/usr/bin/env python3
"""Independent-universe validation of the locked BCZ allocator settings.

Uses liquid US sector ETFs not present in the original eight-ETF test universe.
The 120-month warm-up is applied before reporting performance. This is an
external-universe robustness check, not a pristine calendar-time holdout:
strategy settings were selected during the original research process.
"""

from pathlib import Path

import numpy as np
import pandas as pd

from research.sandbox.sandbox_strategy_wassdro_bcz import WassersteinBCZ
from research.sandbox.wassdro_bcz_core import select_top_momentum_assets
from taa_common.metrics import perf_stats

DATA = Path(__file__).resolve().parents[2] / "data" / "wassdro_bcz_sector_prices.csv"
UNIVERSE = ["XLK", "XLF", "XLI", "XLP", "XLY", "XLU", "XLV", "XLE", "XLB"]
LOOKBACK = 120


def _curve(result):
    returns = (result.B.shift(1) * (result.X - 1.0)).sum(axis=1)
    return (1.0 + returns.fillna(0.0)).cumprod()


def _equal_weight_top4(prices):
    monthly = (
        prices[UNIVERSE].dropna(how="any").groupby(prices[UNIVERSE].dropna(how="any").index.to_period("M")).tail(1)
    )
    decisions = pd.DataFrame(np.nan, index=monthly.index, columns=UNIVERSE)
    for i in range(LOOKBACK, len(monthly)):
        selected = select_top_momentum_assets(monthly, i, 4, 6)
        if len(selected) == 4:
            decisions.iloc[i] = 0.0
            decisions.loc[decisions.index[i], selected] = 0.25
    daily = decisions.reindex(decisions.index.union(prices.index).sort_values()).ffill()
    daily = daily.reindex(prices.index)
    returns = (daily.shift(1) * prices[UNIVERSE].pct_change(fill_method=None)).sum(axis=1)
    return (1.0 + returns.fillna(0.0)).cumprod()


def main():
    prices = pd.read_csv(DATA, index_col=0, parse_dates=True).sort_index()
    prices = prices.dropna(subset=UNIVERSE + ["SPY", "SHY"], how="all")
    configs = {
        "sector_bcz_rwpi_full": dict(target_return=0.10, confidence=0.95, calibrate_rwpi=True),
        "sector_classical_full": dict(delta=0.0, alpha_bar=0.10),
        "sector_bcz_rwpi_top4_6m": dict(
            target_return=0.10,
            confidence=0.95,
            calibrate_rwpi=True,
            momentum_top_n=4,
            momentum_lookback_months=6,
        ),
        "sector_classical_top4_6m": dict(
            delta=0.0,
            alpha_bar=0.10,
            momentum_top_n=4,
            momentum_lookback_months=6,
        ),
    }
    curves = {}
    diagnostics = []
    for name, params in configs.items():
        print(f"Running {name} ...", flush=True)
        algo = WassersteinBCZ(mode=name, tickers={"universe": UNIVERSE}, lookback_months=LOOKBACK, **params)
        result = algo.run(prices[UNIVERSE])
        curves[name] = _curve(result).reindex(prices.index).ffill()
        log = getattr(result, "calibration_log", pd.DataFrame())
        diagnostics.append(
            {
                "mode": name,
                "feasible_months": int(log.get("delta", pd.Series(dtype=float)).notna().sum()),
                "failed_months": int(log.get("error", pd.Series(dtype=object)).notna().sum()),
            }
        )

    curves["sector_equalweight_top4_6m"] = _equal_weight_top4(prices)
    spy_returns = prices["SPY"].pct_change(fill_method=None).fillna(0.0)
    curves["SPY_buy_hold"] = (1.0 + spy_returns).cumprod()
    common_start = max(curve.first_valid_index() for curve in curves.values())
    common_end = min(curve.last_valid_index() for curve in curves.values())
    rows = []
    for name, curve in curves.items():
        aligned = curve.loc[common_start:common_end].dropna()
        stats = perf_stats(aligned)
        rows.append(
            {
                "mode": name,
                "start": str(aligned.index[0].date()),
                "end": str(aligned.index[-1].date()),
                "observations": len(aligned),
                "CAGR": stats["CAGR"],
                "Vol": stats["Vol"],
                "Sharpe": stats["Sharpe"],
                "MaxDD": stats["MaxDD"],
                "terminal_wealth": float(aligned.iloc[-1] / aligned.iloc[0]),
            }
        )
    out = DATA.with_name("wassdro_bcz_sector_validation.csv")
    report = pd.DataFrame(rows).sort_values("CAGR", ascending=False)
    report.to_csv(out, index=False)
    pd.DataFrame(diagnostics).to_csv(DATA.with_name("wassdro_bcz_sector_calibration.csv"), index=False)
    print("\n=== INDEPENDENT SECTOR-ETF UNIVERSE (GROSS) ===")
    print(report.to_string(index=False))
    print(f"Common evaluation window: {common_start.date()} -> {common_end.date()}")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
