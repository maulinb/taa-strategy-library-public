"""Historical Entropy Pooling comparison using the repository Algo runner.

Uses the checked-in acanto8a adjusted-close panel, actual Algo.run() timing,
AlgoResult fee accounting, and regime subperiod metrics. This is a reproducible
research harness, not a claim that the momentum view is part of Meucci's
original method.
"""

# Ruff classifies the repository's namespace package differently across files.
# ruff: noqa: I001

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "research" / "sandbox" / "data"
OUTPUT = ROOT / "research" / "sandbox" / "results" / "entropy_pooling_backtest.csv"
TICKERS = ("SPY", "QQQ", "IEF", "GLD", "DBC", "BIL")
CSV_COLUMNS = ["Date", "Adj Close", "Close", "High", "Low", "Open", "Volume"]


def load_prices() -> pd.DataFrame:
    """Load the common adjusted-close history for the fixed six-ETF universe."""
    series = []
    for ticker in TICKERS:
        path = DATA_DIR / f"acanto8a_{ticker}_daily.csv"
        frame = pd.read_csv(
            path,
            skiprows=3,
            header=None,
            names=CSV_COLUMNS,
            parse_dates=["Date"],
        )
        close = frame.set_index("Date")["Adj Close"].rename(ticker)
        series.append(close)
    prices = pd.concat(series, axis=1, join="inner").dropna().sort_index()
    if prices.empty or prices.isna().any().any():
        raise ValueError("No complete common adjusted-close price panel was loaded")
    return prices.astype(float)


def _metric_block(daily: pd.Series, turnover: pd.Series) -> dict:
    daily = daily.dropna().astype(float)
    daily = daily.replace([np.inf, -np.inf], np.nan).dropna()
    wealth = float(daily.prod())
    periods = len(daily)
    cagr = wealth ** (252.0 / periods) - 1.0 if periods else np.nan
    excess = daily - 1.0
    std = excess.std(ddof=1)
    volatility = float(std * np.sqrt(252.0))
    sharpe = float(excess.mean() / std * np.sqrt(252.0)) if std > 0 else np.nan
    equity = daily.cumprod()
    max_drawdown = float((equity / equity.cummax() - 1.0).min())
    annualized_turnover = float(0.5 * turnover.reindex(daily.index).fillna(0.0).mean() * 252.0)
    return {
        "observations": periods,
        "CAGR": cagr,
        "annualized_volatility": volatility,
        "Sharpe_rf0": sharpe,
        "MaxDD": max_drawdown,
        "annualized_one_way_turnover_proxy": annualized_turnover,
        "terminal_wealth": wealth,
    }


def rebalance_turnover_gross(result) -> pd.Series:
    """Gross absolute trades from prior-close holdings to current-close targets.

    B[t] is the post-close weight vector and X[t] is the t-1 to t price
    relative. This reconstructs pre-trade drifted weights using B[t-1] * X[t],
    then measures the actual rebalance into B[t]. It does not count passive
    weight drift as trading.
    """
    held = result.B.shift(1)
    asset_values = held.mul(result.X)
    portfolio_value = asset_values.sum(axis=1).replace(0.0, np.nan)
    drifted = asset_values.div(portfolio_value, axis=0).fillna(0.0)
    return result.B.sub(drifted).abs().sum(axis=1).fillna(0.0)


def diagnostics_summary(algo) -> dict:
    """Aggregate monthly EP posterior diagnostics without storing full vectors."""
    history = getattr(algo, "diagnostics_history", [])
    if not history:
        return {}
    actual_kl = np.array([item["actual_kl"] for item in history], dtype=float)
    full_kl = np.array([item["full_confidence_kl"] for item in history], dtype=float)
    effective = np.array([item["effective_scenarios"] for item in history], dtype=float)
    max_probability = np.array([item["max_scenario_probability"] for item in history], dtype=float)
    active = full_kl > 1e-10
    satisfaction = []
    for item in history:
        values = item["full_confidence_view_values"]
        lower = item["lower"]
        upper = item["upper"]
        if len(values):
            satisfaction.append(bool(np.all(values >= lower - 2e-6) and np.all(values <= upper + 2e-6)))
    return {
        "EP_decisions": len(history),
        "view_active_pct": float(active.mean() * 100.0),
        "mean_actual_KL": float(actual_kl.mean()),
        "mean_full_confidence_KL": float(full_kl.mean()),
        "mean_effective_scenarios": float(effective.mean()),
        "min_effective_scenarios": float(effective.min()),
        "mean_max_scenario_probability": float(max_probability.mean()),
        "view_satisfaction_pct": (float(np.mean(satisfaction) * 100.0) if satisfaction else np.nan),
    }


def summarize(name: str, result, fee_bps: float, active_start: pd.Timestamp, algo) -> dict:
    """Report full-history and common-active-period metrics."""
    daily = result.r.dropna().astype(float)
    turnover = rebalance_turnover_gross(result).reindex(daily.index).fillna(0.0)
    if fee_bps:
        daily = daily - (fee_bps / 10_000.0) * turnover
    full = _metric_block(daily, turnover)
    active_daily = daily.loc[active_start:]
    active = _metric_block(active_daily, turnover)
    period_stats = {}
    subperiods = {
        "pre2020": (active_start, pd.Timestamp("2019-12-31")),
        "2020_2021": (pd.Timestamp("2020-01-01"), pd.Timestamp("2021-12-31")),
        "2022": (pd.Timestamp("2022-01-01"), pd.Timestamp("2022-12-31")),
        "2023_2026": (pd.Timestamp("2023-01-01"), daily.index[-1]),
    }
    for label, (start, end) in subperiods.items():
        stats = _metric_block(daily.loc[start:end], turnover)
        period_stats.update({f"{key}_{label}": value for key, value in stats.items()})

    # Crisis windows are measured from a 1.0 wealth anchor immediately before
    # the window, so drawdown includes losses from the pre-crisis close.
    crisis_windows = {
        "covid_selloff": (pd.Timestamp("2020-02-19"), pd.Timestamp("2020-03-23")),
        "2022_rates_shock": (pd.Timestamp("2022-01-03"), pd.Timestamp("2022-10-12")),
    }
    for label, (start, end) in crisis_windows.items():
        window = daily.loc[start:end]
        if len(window):
            path = window.cumprod()
            anchored = pd.concat([pd.Series([1.0], index=[window.index[0] - pd.Timedelta(days=1)]), path])
            running_peak = anchored.cummax().iloc[1:]
            drawdowns = path / running_peak - 1.0
            period_stats[f"return_{label}"] = float(path.iloc[-1] - 1.0)
            period_stats[f"maxdd_{label}"] = float(drawdowns.min())
            period_stats[f"trough_date_{label}"] = str(drawdowns.idxmin().date())
    return {
        "strategy": name,
        "fee_bps": fee_bps,
        "start": str(daily.index[0].date()) if len(daily) else None,
        "active_start": str(active_start.date()),
        "end": str(daily.index[-1].date()) if len(daily) else None,
        **{f"{key}_full": value for key, value in full.items()},
        **{f"{key}_active": value for key, value in active.items()},
        **period_stats,
        **diagnostics_summary(algo),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--include-cost-sensitivity",
        action="store_true",
        help="Also run the 10-bp transaction-cost stress case (default: zero costs).",
    )
    args = parser.parse_args()

    from research.sandbox.sandbox_strategy_entropy_pooling import EntropyPooling

    class EqualWeight(EntropyPooling):
        """Daily-rebalanced equal-weight benchmark using inherited Algo.run()."""

        def __init__(self):
            super().__init__(mode="ep_prior", lookback=12)
            self.min_history_months = 0

        def step(self, x, last_b, history):
            return pd.Series(1.0 / len(self.tickers), index=self.tickers)

    prices = load_prices()
    print(
        f"Panel: {len(prices)} sessions, {prices.index[0].date()} to "
        f"{prices.index[-1].date()}, assets={list(prices.columns)}"
    )
    core_specs = [
        ("EW_daily", EqualWeight),
        ("EP_prior_max_sharpe", lambda: EntropyPooling(mode="ep_prior")),
        ("EP_momentum_max_sharpe", lambda: EntropyPooling(mode="ep_mom")),
        (
            "EP_prior_mean_cvar",
            lambda: EntropyPooling(mode="ep_prior", allocator="mean_cvar", risk_aversion=1.0),
        ),
        (
            "EP_momentum_mean_cvar",
            lambda: EntropyPooling(mode="ep_mom", allocator="mean_cvar", risk_aversion=1.0),
        ),
    ]
    sensitivity_specs = [
        (
            f"EP_mom_strength_{strength:.2f}_confidence_{confidence:.2f}",
            lambda strength=strength, confidence=confidence: EntropyPooling(
                mode="ep_mom",
                view_strength=strength,
                view_confidence=confidence,
            ),
        )
        for strength in (0.05, 0.10, 0.20)
        for confidence in (0.25, 0.50, 1.00)
    ]
    sensitivity_specs.extend(
        [
            (
                f"EP_prior_mean_cvar_lambda_{risk_aversion:.2f}",
                lambda risk_aversion=risk_aversion: EntropyPooling(
                    mode="ep_prior",
                    allocator="mean_cvar",
                    risk_aversion=risk_aversion,
                ),
            )
            for risk_aversion in (0.25, 0.50, 2.00)
        ]
    )
    runs = []
    fee_scenarios = (0.0, 10.0) if args.include_cost_sensitivity else (0.0,)
    for fee_bps in fee_scenarios:
        for name, factory in core_specs:
            algo = factory()
            result = algo.run(prices, log_progress=False)
            result.fee = 0.0
            runs.append((name, fee_bps, result, algo))
    for name, factory in sensitivity_specs:
        algo = factory()
        result = algo.run(prices, log_progress=False)
        result.fee = 0.0
        runs.append((name, 0.0, result, algo))

    # Align active-period metrics to the first EP prior allocation, then
    # start earning returns on the following trading session. Full-history
    # metrics remain in the output to show the cash/warmup period separately.
    anchor = next(result for name, fee_bps, result, algo in runs if name == "EP_prior_max_sharpe" and fee_bps == 0.0)
    active_mask = anchor.B.sum(axis=1) > 1e-8
    active_positions = np.flatnonzero(active_mask.to_numpy())
    if len(active_positions) == 0 or active_positions[0] + 1 >= len(prices.index):
        raise RuntimeError("Entropy Pooling never produced an executable allocation")
    active_start = prices.index[active_positions[0] + 1]

    rows = [summarize(name, result, fee_bps, active_start, algo) for name, fee_bps, result, algo in runs]
    output = pd.DataFrame(rows)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    output.to_csv(OUTPUT, index=False)
    print(f"Common active-period start: {active_start.date()}")
    print(output.to_string(index=False, float_format=lambda value: f"{value:.4f}"))
    print(f"Saved: {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
