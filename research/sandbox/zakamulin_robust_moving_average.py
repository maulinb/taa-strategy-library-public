#!/usr/bin/env python3
"""Zakamulin (2015), SSRN 2612307 / 2585056: robust EMA market timing.

The paper represents moving-average indicators as weighted averages of price
changes. Its most robust rule is the convex EMA of price changes with decay
lambda=0.87. The signal is evaluated over k=4,...,18 monthly price changes;
buy when the weighted indicator is positive, otherwise hold the risk-free
asset. The paper selected lambda by median performance ranks over 30
overlapping 10-year historical blocks and 15 window lengths.

This implementation keeps the paper's published lambda fixed (no full-sample
re-optimization), uses price changes for the signal, and applies the decision
to the following month's total return. It uses Shiller monthly S&P data as a
public proxy, not the paper's Schwert/Goyal composite dataset. The sample and
risk-free proxy therefore do not constitute an exact replication.
"""

from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult

DATA_PATH = ROOT / "data" / "shiller_sp500_price_monthly.csv"
RF_PATH = ROOT / "data" / "historical_us_rf_monthly.parquet"
ROBUST_DECAY = 0.87
WINDOWS = tuple(range(4, 19))
OOS_START = "1875-01-31"
OOS_END = "2014-12-31"

MODE_REGISTRY = {
    **{f"zakamulin_2612307_robust_k{k}": f"Robust convex EMA, k={k}" for k in WINDOWS},
    "zakamulin_2612307_momentum_k12": "Equal-weight 12-month price-change momentum",
    "zakamulin_2612307_price_sma_k12": "Price-minus-SMA(12), equivalent linear change weights",
    "zakamulin_2612307_buy_hold": "Buy and hold",
}


def convex_ema_price_change_indicator(
    prices: pd.Series, window: int, decay: float = ROBUST_DECAY
) -> pd.Series:
    """Paper's convex EMA indicator: sum(lambda**j * DeltaP[t-j]), j=0..k-1.

    The current month's price change is observable at the month-end decision.
    Positive indicator means long market; nonpositive means cash.
    """
    if not isinstance(window, int) or window < 1:
        raise ValueError("window must be a positive integer.")
    if not np.isfinite(decay) or not 0.0 <= decay < 1.0:
        raise ValueError("decay must lie in [0,1).")
    p = pd.to_numeric(prices, errors="coerce").astype(float).sort_index()
    changes = p.diff()
    weights = decay ** np.arange(window, dtype=float)
    weights /= weights.sum()
    values = np.full(len(changes), np.nan, dtype=float)
    x = changes.to_numpy()
    for i in range(window, len(x)):
        sample = x[i - window + 1 : i + 1]
        if np.isfinite(sample).all():
            values[i] = float(weights @ sample[::-1])
    return pd.Series(values, index=p.index, name="robust_ema_indicator")


def price_change_indicator(
    prices: pd.Series, window: int, weighting: str
) -> pd.Series:
    """Build MOM or P-SMA comparator indicators from monthly price changes."""
    if weighting not in {"equal", "linear"}:
        raise ValueError("weighting must be 'equal' or 'linear'.")
    if not isinstance(window, int) or window < 1:
        raise ValueError("window must be a positive integer.")
    p = pd.to_numeric(prices, errors="coerce").astype(float).sort_index()
    changes = p.diff()
    weights = np.ones(window, dtype=float)
    if weighting == "linear":
        weights = np.arange(window, 0, -1, dtype=float)
    weights /= weights.sum()
    values = np.full(len(changes), np.nan, dtype=float)
    x = changes.to_numpy()
    for i in range(window, len(x)):
        sample = x[i - window + 1 : i + 1]
        if np.isfinite(sample).all():
            values[i] = float(weights @ sample[::-1])
    return pd.Series(values, index=p.index, name=f"{weighting}_price_change_indicator")


def build_decision_weights(
    prices: pd.Series,
    mode: str,
    decay: float = ROBUST_DECAY,
) -> pd.DataFrame:
    """Return month-end decision weights; AlgoResult supplies the one-month lag."""
    if mode not in MODE_REGISTRY:
        raise ValueError(f"Unknown mode: {mode}")
    if mode == "zakamulin_2612307_buy_hold":
        signal = pd.Series(1.0, index=prices.index, name="signal")
    elif mode == "zakamulin_2612307_momentum_k12":
        signal = price_change_indicator(prices, 12, "equal")
    elif mode == "zakamulin_2612307_price_sma_k12":
        signal = price_change_indicator(prices, 12, "linear")
    else:
        window = int(mode.rsplit("k", 1)[1])
        signal = convex_ema_price_change_indicator(prices, window, decay)
    market = (signal > 0.0).astype(float).where(signal.notna())
    weights = pd.DataFrame(index=prices.index, columns=["MARKET", "CASH"], dtype=float)
    weights["MARKET"] = market
    weights["CASH"] = 1.0 - market
    return weights


def align_historical_risk_free(
    monthly_index: pd.DatetimeIndex,
    historical_rf: pd.DataFrame,
) -> pd.Series:
    """Align the paper's short-term Treasury-bill return proxy to month ends."""
    if "risk_free_return" not in historical_rf.columns:
        raise ValueError("Historical RF panel must contain risk_free_return.")
    rf = pd.to_numeric(historical_rf["risk_free_return"], errors="coerce").reindex(monthly_index)
    if rf.isna().any():
        missing = rf.index[rf.isna()]
        raise ValueError(
            f"Historical Treasury-bill returns are missing for {len(missing)} months; "
            f"first={missing[0]}."
        )
    return rf.rename("RF")


def apply_one_way_turnover_cost(
    decision_weights: pd.DataFrame,
    market_total_returns: pd.Series,
    risk_free_returns: pd.Series,
    one_way_cost: float = 0.0,
) -> pd.DataFrame:
    """Apply binary market/cash decisions to t+1 and charge costs on signal flips."""
    if not np.isfinite(one_way_cost) or not 0.0 <= one_way_cost < 1.0:
        raise ValueError("one_way_cost must be finite and lie in [0, 1).")
    weights = decision_weights.reindex(market_total_returns.index)
    market = pd.to_numeric(market_total_returns, errors="coerce").astype(float)
    rf = pd.to_numeric(risk_free_returns, errors="coerce").reindex(market.index).astype(float)
    held_market = weights["MARKET"].shift(1)
    gross = held_market * market + (1.0 - held_market) * rf
    # A binary 0/1 market-vs-cash portfolio has no intra-position weight drift.
    # Charge the one-way notional only when the month-end decision changes.
    turnover_at_decision = weights["MARKET"].sub(weights["MARKET"].shift(1).fillna(0.0)).abs()
    turnover_for_return = turnover_at_decision.shift(1)
    net = gross - float(one_way_cost) * turnover_for_return
    return pd.DataFrame(
        {
            "gross_return": gross,
            "turnover": turnover_for_return,
            "cost_fraction": float(one_way_cost) * turnover_for_return,
            "net_return": net,
            "excess_return": net - rf,
        },
        index=market.index,
    )


def monthly_performance_stats(backtest: pd.DataFrame) -> dict[str, float | int]:
    """CAGR, annualized excess Sharpe, drawdown and turnover for monthly returns."""
    data = backtest.dropna(subset=["net_return", "excess_return"])
    if data.empty:
        raise ValueError("No valid monthly strategy returns.")
    wealth = (1.0 + data["net_return"]).cumprod()
    years = len(data) / 12.0
    cagr = float(wealth.iloc[-1] ** (1.0 / years) - 1.0) if years > 0 else np.nan
    excess_vol = float(data["excess_return"].std(ddof=1) * np.sqrt(12.0))
    sharpe = (
        float(data["excess_return"].mean() * np.sqrt(12.0) / data["excess_return"].std(ddof=1))
        if data["excess_return"].std(ddof=1) > 0 else np.nan
    )
    drawdown = wealth / wealth.cummax() - 1.0
    return {
        "observations": int(len(data)),
        "cagr": cagr,
        "annualized_excess_volatility": excess_vol,
        "sharpe": sharpe,
        "max_drawdown": float(drawdown.min()),
        "average_monthly_one_way_turnover_pct": float(data["turnover"].mean() * 100.0),
    }


def paper_weighting_scheme(
    window: int, decay: float, family: str
) -> np.ndarray:
    """Return normalized ΔP weights for the paper's CV-, CC-, or hump-EMA.

    Lag zero is the most recent monthly price change. The concave family is
    the P-REMA indicator; the hump family is the EMA double-crossover
    indicator MA(s)-MA(k), with s=floor(k/4) as specified in Section 4.2.
    """
    if not isinstance(window, int) or window < 1:
        raise ValueError("window must be a positive integer.")
    if not np.isfinite(decay) or not 0.0 <= decay <= 0.99:
        raise ValueError("paper decay grid is 0.00 through 0.99.")
    lag = np.arange(1, window + 1, dtype=float)
    if family == "convex":
        weights = decay ** (lag - 1.0)
    elif family == "concave":
        # P-REMA: cumulative reverse-EMA price weights (Eq. 23).
        weights = np.array(
            [sum(decay ** (window - j) for j in range(int(i), window + 1)) for i in lag],
            dtype=float,
        )
    elif family == "hump":
        # DCM(s,k) = [P-EMA(k)] - [P-EMA(s)] in price-change form.
        short_window = max(1, window // 4)
        long_denominator = sum(decay**j for j in range(window + 1))
        short_denominator = sum(decay**j for j in range(short_window + 1))
        weights = np.empty(window, dtype=float)
        for offset, i in enumerate(lag.astype(int)):
            long_cumulative = sum(decay**j for j in range(i, window + 1)) / long_denominator
            short_cumulative = (
                sum(decay**j for j in range(i, short_window + 1)) / short_denominator
                if i <= short_window
                else 0.0
            )
            weights[offset] = long_cumulative - short_cumulative
    else:
        raise ValueError("family must be convex, concave, or hump.")
    total = float(weights.sum())
    if not np.isfinite(total) or abs(total) < 1e-14:
        return np.zeros(window, dtype=float)
    return weights / total


def robust_selection_rankings(
    prices: pd.Series,
    market_total_returns: pd.Series,
    risk_free_returns: pd.Series,
    *,
    first_block_year: int = 1875,
    last_block_year: int = 2005,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Replicate the paper's 300-shape median-rank selection on available data.

    The paper uses 30 ten-year blocks beginning 1860, 1865, ..., 2005.
    The public Shiller proxy begins later, so this run starts with the first
    complete local block (normally 1875) and retains 5-year block overlap.
    """
    if last_block_year < first_block_year or (last_block_year - first_block_year) % 5:
        raise ValueError("Block start years must be ordered in five-year steps.")
    price = pd.to_numeric(prices, errors="coerce").astype(float).sort_index()
    market = pd.to_numeric(market_total_returns, errors="coerce").astype(float).sort_index()
    rf = pd.to_numeric(risk_free_returns, errors="coerce").astype(float).reindex(market.index)
    changes = price.diff()
    families = ("convex", "concave", "hump")
    lambdas = np.round(np.arange(0.0, 1.0, 0.01), 2)
    block_years = range(first_block_year, last_block_year + 1, 5)
    detail_rows = []
    for window in range(4, 19):
        candidate_signals = {}
        for family in families:
            for decay in lambdas:
                weights = paper_weighting_scheme(window, float(decay), family)
                values = np.full(len(price), np.nan, dtype=float)
                raw = changes.to_numpy(dtype=float)
                for t in range(window, len(raw)):
                    sample = raw[t - window + 1 : t + 1][::-1]
                    if np.isfinite(sample).all():
                        values[t] = float(weights @ sample)
                indicator = pd.Series(values, index=price.index)
                candidate_signals[(family, float(decay))] = (indicator > 0.0).astype(float).where(
                    indicator.notna()
                ).shift(1)
        for start_year in block_years:
            start = pd.Timestamp(start_year, 1, 31)
            end = pd.Timestamp(start_year + 9, 12, 31) + pd.offsets.MonthEnd(0)
            block_index = market.index[(market.index >= start) & (market.index <= end)]
            if len(block_index) != 120:
                continue
            block_rf = rf.reindex(block_index)
            if block_rf.isna().any():
                continue
            for (family, decay), held in candidate_signals.items():
                position = held.reindex(block_index)
                strategy = position * market.reindex(block_index) + (1.0 - position) * block_rf
                excess = strategy - block_rf
                mean_excess = float(excess.mean())
                sd = float(excess.std(ddof=1))
                if sd > 0 and np.isfinite(sd):
                    sharpe = mean_excess / sd
                elif mean_excess > 0:
                    sharpe = np.inf
                else:
                    # The degenerate all-cash candidate has zero excess return
                    # and zero volatility; treat it as the worst risk-adjusted
                    # alternative rather than dropping it from the 300-way rank.
                    sharpe = -np.inf
                detail_rows.append(
                    {
                        "window": window,
                        "block_start_year": start_year,
                        "block_end_year": start_year + 9,
                        "family": family,
                        "decay": decay,
                        "sharpe": sharpe,
                    }
                )
    detail = pd.DataFrame(detail_rows)
    if detail.empty:
        raise ValueError("No complete 120-month blocks are available for robust selection.")
    detail["rank"] = detail.groupby(["window", "block_start_year"])["sharpe"].rank(
        method="first", ascending=False
    )
    summary = (
        detail.groupby(["family", "decay"], as_index=False)
        .agg(
            median_rank=("rank", "median"),
            mean_rank=("rank", "mean"),
            rank_observations=("rank", "count"),
            mean_block_sharpe=("sharpe", "mean"),
        )
        .sort_values(["median_rank", "mean_rank", "family", "decay"])
        .reset_index(drop=True)
    )
    return detail, summary


class ZakamulinRobustMovingAverage(Algo):
    """Research-sandbox monthly implementation of SSRN 2612307."""

    SELF_LOADING = True
    PRICE_TYPE = "absolute"

    def __init__(self, mode: str = "zakamulin_2612307_robust_k12", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown mode: {mode}")
        self.mode = mode

    @staticmethod
    def load_monthly_inputs() -> tuple[pd.DataFrame, pd.Series, pd.Series]:
        ensure_cache("shiller_sp500_price_monthly.csv")
        ensure_cache("historical_us_rf_monthly.parquet")
        frame = pd.read_csv(DATA_PATH, parse_dates=["Date"]).set_index("Date").sort_index()
        required = {"P", "D"}
        missing = required.difference(frame.columns)
        if missing:
            raise ValueError(f"Shiller cache is missing required columns: {sorted(missing)}")
        prices = pd.to_numeric(frame["P"], errors="coerce")
        dividends = pd.to_numeric(frame["D"], errors="coerce")
        # Shiller D is an annualized dividend series; D/12 is the monthly
        # dividend cash flow used in this public total-return proxy.
        market_total = (prices + dividends / 12.0).div(prices.shift(1)) - 1.0
        historical_rf = pd.read_parquet(RF_PATH).sort_index()
        sample_mask = (
            (frame.index >= pd.Timestamp(OOS_START))
            & (frame.index <= pd.Timestamp(OOS_END))
        )
        sample_index = frame.index[sample_mask]
        rf = align_historical_risk_free(sample_index, historical_rf)
        inputs = pd.DataFrame({"P": prices, "D": dividends}, index=frame.index).loc[sample_index]
        market_total = market_total.loc[sample_index]
        keep = market_total.notna()
        if not keep.any():
            raise ValueError("No overlapping Shiller equity and historical Treasury-bill data in the paper sample.")
        return inputs.loc[keep], market_total.loc[keep], rf.loc[keep]

    def run_daily_direct(self, prices_daily=None):
        inputs, market_total, rf = self.load_monthly_inputs()
        weights = build_decision_weights(inputs["P"], self.mode)
        relatives = pd.DataFrame(
            {"MARKET": 1.0 + market_total, "CASH": 1.0 + rf},
            index=market_total.index,
        )
        result = AlgoResult(relatives, weights.reindex(relatives.index))
        result.mode = self.mode
        result.robust_ma_signal = (
            convex_ema_price_change_indicator(
                inputs["P"], int(self.mode.rsplit("k", 1)[1])
            )
            if self.mode.startswith("zakamulin_2612307_robust_k")
            else None
        )
        return result


def main():
    """Spyder-friendly runner with the paper's 0%-0.5% one-way cost sensitivity."""
    inputs, market_total, rf = ZakamulinRobustMovingAverage.load_monthly_inputs()
    cost_grid = (0.0, 0.001, 0.0025, 0.005)
    rows = []
    print(
        "Zakamulin (2015) SSRN 2612307 — fixed robust convex EMA lambda=0.87; "
        f"sample {inputs.index.min().date()} to {inputs.index.max().date()}."
    )
    for mode, label in MODE_REGISTRY.items():
        decisions = build_decision_weights(inputs["P"], mode)
        for cost in cost_grid:
            backtest = apply_one_way_turnover_cost(
                decisions, market_total, rf, one_way_cost=cost
            )
            stats = monthly_performance_stats(backtest)
            rows.append({"mode": mode, "label": label, "one_way_cost": cost, **stats})
            print(
                f"{label:52s} cost={cost:.2%} CAGR={stats['cagr']:.2%} "
                f"Sharpe={stats['sharpe']:.3f} MaxDD={stats['max_drawdown']:.2%} "
                f"turnover={stats['average_monthly_one_way_turnover_pct']:.2f}%"
            )
    output = pd.DataFrame(rows)
    results_path = Path(__file__).resolve().parent / "results" / "zakamulin_2612307_robust_moving_average_metrics.csv"
    results_path.parent.mkdir(parents=True, exist_ok=True)
    output.to_csv(results_path, index=False)
    print(f"Wrote {results_path}")


if __name__ == "__main__":
    main()
