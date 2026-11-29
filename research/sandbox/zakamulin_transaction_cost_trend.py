#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zakamulin & Giner (2023), SSRN 4282126: transaction-cost-aware trend following.

Full-text specification: research/hunts/zakamulin_4282126_transaction_cost_optimal_trend_spec.md.
Uses the exact Ken French value-weighted bottom-size-quintile (Lo 20) daily
portfolio and daily RF. The historical optimization is intentionally labeled
in-sample because the paper selects the short SMA window on the full 1952-2021
sample. A separate chronological robustness split is reported as an extension.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

SIZE_PATH = ROOT / "data" / "french_7116239_size_vw_daily.parquet"
RF_PATH = ROOT / "data" / "french_rf_daily.parquet"
SAMPLE_START = "1952-01-01"
SAMPLE_END = "2021-12-31"
SLOW_WINDOW = 25
FAST_WINDOWS = tuple(range(1, 14))
COST_GRID = tuple(sorted(set(np.round(np.arange(0.0, 0.01001, 0.001), 6).tolist()) | {0.0025, 0.0065, 0.0095}))


def sma_position(price: pd.Series, window: int) -> pd.Series:
    """Close-t long/cash signal from price versus its trailing SMA."""
    if not isinstance(window, int) or window < 2:
        raise ValueError("window must be an integer >= 2")
    p = pd.to_numeric(price, errors="coerce").astype(float)
    average = p.rolling(window, min_periods=window).mean()
    return (p > average).astype(float).where(average.notna()).rename("position_signal")


def sma_crossover_position(price: pd.Series, fast: int, slow: int = SLOW_WINDOW) -> pd.Series:
    """Close-t long/cash signal from fast SMA minus slow SMA."""
    if not isinstance(fast, int) or not isinstance(slow, int) or fast < 1 or slow <= fast:
        raise ValueError("Require integer windows with 1 <= fast < slow.")
    p = pd.to_numeric(price, errors="coerce").astype(float)
    fast_average = p.rolling(fast, min_periods=fast).mean()
    slow_average = p.rolling(slow, min_periods=slow).mean()
    return (fast_average > slow_average).astype(float).where(slow_average.notna()).rename("position_signal")


def build_price_index(total_returns: pd.Series) -> pd.Series:
    """Construct a positive total-return wealth index for the price-based rule."""
    r = pd.to_numeric(total_returns, errors="coerce").astype(float)
    if r.dropna().le(-1.0).any():
        raise ValueError("Returns must be greater than -100%.")
    price = (1.0 + r.fillna(0.0)).cumprod()
    price = price.where(r.notna())
    return price.rename("wealth_index")


def apply_position_and_costs(
    risky_total_returns: pd.Series,
    risk_free_returns: pd.Series,
    close_signal: pd.Series,
    one_way_cost: float = 0.0,
) -> pd.DataFrame:
    """Apply close-t signal to t+1 and charge costs on subsequent position changes.

    Costs are multiplicative against NAV: net wealth relative is
    (1 + gross return) * (1 - tau * turnover). The initial position is not
    charged, matching the paper's stationary reversal-cost convention.
    """
    if not np.isfinite(one_way_cost) or not 0.0 <= one_way_cost < 1.0:
        raise ValueError("one_way_cost must be in [0, 1).")
    risky = pd.to_numeric(risky_total_returns, errors="coerce").astype(float)
    cash = pd.to_numeric(risk_free_returns, errors="coerce").reindex(risky.index).astype(float)
    signal = pd.to_numeric(close_signal, errors="coerce").reindex(risky.index)
    held = signal.shift(1)
    gross = held * risky + (1.0 - held) * cash
    turnover = held.diff().abs().fillna(0.0)
    cost_fraction = one_way_cost * turnover
    net = (1.0 + gross) * (1.0 - cost_fraction) - 1.0
    result = pd.DataFrame(
        {
            "position": held,
            "gross_return": gross,
            "turnover": turnover,
            "cost_fraction": cost_fraction,
            "net_return": net,
        },
        index=risky.index,
    )
    return result


def performance_stats(returns: pd.Series, rf: pd.Series) -> dict[str, float]:
    """Daily performance metrics with 252 trading days per year."""
    r = pd.to_numeric(returns, errors="coerce").dropna()
    risk_free = pd.to_numeric(rf, errors="coerce").reindex(r.index)
    if r.empty:
        raise ValueError("No valid returns to score.")
    wealth = (1.0 + r).cumprod()
    years = len(r) / 252.0
    cagr = float(wealth.iloc[-1] ** (1.0 / years) - 1.0) if years > 0 else np.nan
    excess = r - risk_free
    mean_return = float(r.mean() * 252.0)
    mean_excess = float(excess.mean() * 252.0)
    vol = float(r.std(ddof=1) * np.sqrt(252.0))
    excess_vol = float(excess.std(ddof=1) * np.sqrt(252.0))
    # Conventional Sharpe uses excess mean divided by total portfolio volatility.
    sharpe = float(mean_excess / vol) if vol > 0 else np.nan
    drawdown = wealth / wealth.cummax() - 1.0
    return {
        "observations": int(len(r)),
        "cagr": cagr,
        "annualized_mean_return": mean_return,
        "annualized_mean_excess": mean_excess,
        "annualized_volatility": vol,
        "annualized_excess_volatility": excess_vol,
        "excess_sharpe": sharpe,
        "max_drawdown": float(drawdown.min()),
        "total_return": float(wealth.iloc[-1] - 1.0),
    }


def load_daily_inputs() -> tuple[pd.Series, pd.Series]:
    """Load exact daily Lo 20 value-weighted portfolio and RF from French caches."""
    from data.ensure_cache import ensure_cache

    ensure_cache("french_7116239_size_vw_daily.parquet")
    ensure_cache("french_rf_daily.parquet")
    size = pd.read_parquet(SIZE_PATH)
    rf = pd.read_parquet(RF_PATH)
    if "Lo 20" not in size.columns:
        raise ValueError(f"Expected exact bottom-quintile 'Lo 20' column, got {list(size.columns)}")
    risky = size["Lo 20"].replace([-99.99, -999.0, -99.9], np.nan) / 100.0
    risk_free = rf["RF"].replace([-99.99, -999.0, -99.9], np.nan) / 100.0
    common = risky.index.intersection(risk_free.index)
    risky = risky.loc[common].sort_index()
    risk_free = risk_free.loc[common].sort_index()
    keep = (common >= pd.Timestamp(SAMPLE_START)) & (common <= pd.Timestamp(SAMPLE_END))
    risky = risky.loc[keep]
    risk_free = risk_free.loc[keep]
    if risky.empty or risky.index[0] > pd.Timestamp("1952-01-31"):
        raise ValueError("Lo 20 daily data do not cover the paper's January 1952 start.")
    return risky, risk_free


def run_backtest_grid(
    risky: pd.Series,
    rf: pd.Series,
    costs: tuple[float, ...] = COST_GRID,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Report the paper's full-sample search and a separate chronological holdout."""
    price = build_price_index(risky)
    signals = {
        "buy_hold": pd.Series(1.0, index=risky.index),
        "sma_25": sma_position(price, SLOW_WINDOW),
    }
    for fast in FAST_WINDOWS:
        signals[f"sma_crossover_{fast}_25"] = sma_crossover_position(price, fast, SLOW_WINDOW)

    full_rows = []
    holdout_rows = []
    train_end = pd.Timestamp("1986-12-31")
    test_start = pd.Timestamp("1987-01-01")
    for tau in costs:
        full_candidates = []
        training_candidates = []
        for fast in FAST_WINDOWS:
            result = apply_position_and_costs(
                risky, rf, signals[f"sma_crossover_{fast}_25"], tau
            )
            full_stats = performance_stats(result["net_return"], rf)
            full_candidates.append((full_stats["excess_sharpe"], fast))

            training = result.loc[:train_end, "net_return"]
            training_stats = performance_stats(training, rf.reindex(training.index))
            training_candidates.append((training_stats["excess_sharpe"], fast))

        # Paper-style historical optimization: select s on the entire 1952-2021
        # sample, then report the full-sample result (explicitly in-sample).
        selected_full_fast = max(full_candidates, key=lambda item: item[0])[1]
        for name in ("buy_hold", "sma_25", f"sma_crossover_{selected_full_fast}_25"):
            result = apply_position_and_costs(risky, rf, signals[name], tau)
            stats = performance_stats(result["net_return"], rf)
            full_rows.append(
                {
                    "cost": tau,
                    "strategy": name,
                    "selected_fast_window": (
                        selected_full_fast if name.startswith("sma_crossover") else np.nan
                    ),
                    "selection_sample": "full_1952_2021" if name.startswith("sma_crossover") else "not_applicable",
                    **stats,
                    "average_daily_turnover": float(result["turnover"].mean()),
                    "cumulative_cost_drag": float(result["cost_fraction"].sum()),
                }
            )

        # Separate chronological robustness: choose s on 1952-1986 only,
        # freeze it, and evaluate 1987-2021 without re-optimizing.
        selected_training_fast = max(training_candidates, key=lambda item: item[0])[1]
        holdout = apply_position_and_costs(
            risky, rf, signals[f"sma_crossover_{selected_training_fast}_25"], tau
        ).loc[test_start:]
        holdout_rows.append(
            {
                "cost": tau,
                "strategy": "chronological_holdout_crossover",
                "training_selected_fast_window": selected_training_fast,
                "selection_sample": "1952_1986",
                **performance_stats(holdout["net_return"], rf.loc[holdout.index]),
                "average_daily_turnover": float(holdout["turnover"].mean()),
                "cumulative_cost_drag": float(holdout["cost_fraction"].sum()),
            }
        )
    return pd.DataFrame(full_rows), pd.DataFrame(holdout_rows)


def main() -> None:
    risky, rf = load_daily_inputs()
    full, holdout = run_backtest_grid(risky, rf)
    out_dir = ROOT / "research" / "sandbox" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    full.to_csv(out_dir / "zakamulin_4282126_full_sample.csv", index=False)
    holdout.to_csv(out_dir / "zakamulin_4282126_holdout.csv", index=False)
    print(f"Lo 20 / RF: {risky.index[0].date()} -> {risky.index[-1].date()}, {len(risky)} daily observations")
    print("FULL-SAMPLE PAPER-STYLE SEARCH (in-sample s selection)")
    print(full.to_string(index=False, float_format=lambda value: f"{value:.4f}"))
    print("CHRONOLOGICAL ROBUSTNESS (s selected on 1952-1986, held 1987-2021)")
    print(holdout.to_string(index=False, float_format=lambda value: f"{value:.4f}"))


if __name__ == "__main__":
    main()
