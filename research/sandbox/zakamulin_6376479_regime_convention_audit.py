#!/usr/bin/env python3
"""Diagnostic-only audit of 12-month regime-return conventions for SSRN 6376479.

The paper's text says trailing 12-month cumulative market excess return. The
current implementation compounds simple monthly excess returns. This script
compares that baseline with arithmetic-sum and log-compounded conventions to
see whether the remaining U.S. table gaps are caused by this interpretation.
No alternative is promoted as paper-faithful absent source confirmation.
"""
from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from research.sandbox.zakamulin_regime_optimal_market import (  # noqa: E402
    TRAIN_START, TRAIN_ENDS, SAMPLE_END, load_us_market_panel,
    _annualized_paper_sharpe, fit_dsm_weights,
)
from research.sandbox.zakamulin_regime_optimal_fulltext import (  # noqa: E402
    estimate_regime_exposures,
)


def regime_labels(market_excess: pd.Series, n_regimes: int, convention: str) -> pd.Series:
    """Build regimes from 12 trailing months using a named cumulative convention."""
    r = market_excess.astype(float).sort_index()
    if convention == "compound_simple":
        slow = (1.0 + r).rolling(12, min_periods=12).apply(np.prod, raw=True) - 1.0
    elif convention == "arithmetic_sum":
        slow = r.rolling(12, min_periods=12).sum()
    elif convention == "compound_log":
        slow = np.log1p(r).rolling(12, min_periods=12).sum()
    else:
        raise ValueError(f"Unknown convention: {convention}")
    slow_positive = slow > 0.0
    fast_positive = r > 0.0
    out = pd.Series(np.nan, index=r.index, name="regime", dtype=float)
    valid = slow.notna()
    if n_regimes == 2:
        out.loc[valid] = np.where(slow_positive.loc[valid], 0.0, 1.0)
    elif n_regimes == 4:
        labels = np.select(
            [slow_positive & fast_positive, slow_positive & ~fast_positive,
             ~slow_positive & ~fast_positive],
            [0.0, 1.0, 2.0], default=3.0,
        )
        out.loc[valid] = labels[valid]
    else:
        raise ValueError("n_regimes must be 2 or 4")
    return out


def evaluate(panel: pd.DataFrame, regimes: pd.Series, n_regimes: int,
             train_end: str, strategy: str) -> dict[str, float | str]:
    """Fit fixed training exposures and report the correctly lagged OOS Sharpe."""
    fitted, counts = estimate_regime_exposures(
        panel[["market_excess"]], regimes, TRAIN_START, train_end, n_regimes
    )
    weights = {int(s): float(fitted.loc["market_excess", s]) for s in range(n_regimes)}
    if strategy == "OPT":
        mapping = weights
    elif strategy == "TSM":
        mapping = {0: 1.0, 1: -1.0}
    elif strategy == "DSM":
        mapping = fit_dsm_weights(panel["market_excess"], panel["rf"], regimes, train_end)
    else:
        raise ValueError(strategy)
    held = regimes.map(mapping).shift(1)
    oos = panel.loc[panel.index > pd.Timestamp(train_end)]
    excess = held.reindex(oos.index) * oos["market_excess"]
    excess = excess.dropna()
    return {
        "strategy": strategy,
        "sharpe": _annualized_paper_sharpe(excess),
        "annualized_mean_excess": float(excess.mean() * 12.0),
        "annualized_excess_vol": float(excess.std(ddof=1) * np.sqrt(12.0)),
        "weights": repr({k: round(v, 6) for k, v in mapping.items()}),
        "training_counts": repr({int(k): int(v) for k, v in counts.loc["market_excess"].items()}),
        "observations": int(len(excess)),
    }


def run_audit(panel: pd.DataFrame | None = None) -> pd.DataFrame:
    data = load_us_market_panel() if panel is None else panel.copy()
    data = data.sort_index().loc[TRAIN_START:SAMPLE_END]
    rows = []
    for convention in ("compound_simple", "arithmetic_sum", "compound_log"):
        for n_regimes, strategies in ((2, ("OPT", "TSM")), (4, ("OPT", "DSM"))):
            regimes = regime_labels(data["market_excess"], n_regimes, convention)
            for train_end in TRAIN_ENDS:
                for strategy in strategies:
                    row = evaluate(data, regimes, n_regimes, train_end, strategy)
                    rows.append({
                        "convention": convention, "n_regimes": n_regimes,
                        "train_end": str(pd.Timestamp(train_end).date()), **row,
                    })
    return pd.DataFrame(rows)


def main() -> None:
    result = run_audit()
    out = ROOT / "research" / "sandbox" / "results"
    out.mkdir(parents=True, exist_ok=True)
    path = out / "zakamulin_6376479_regime_convention_audit.csv"
    result.to_csv(path, index=False)
    print(result.loc[result["train_end"].eq("1968-12-31")].to_string(index=False))
    print(f"Saved all convention/cutoff diagnostics to {path}")


if __name__ == "__main__":
    main()
