#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Feng, Huang & Su (2026): ex-ante volatility-managed momentum overlay.

SOURCE
------
Feng, Xuan, Linghan Huang & Yu Su (2026), "Revisiting Momentum Crashes:
Volatility Timing across Developed and Emerging Markets", Applied Economics,
published online 21 Oct 2026, DOI 10.1080/00036846.2026.2749703.
SSRN 7612298. Full article and author-linked replication package:
https://www.academia.edu/179354892/Revisiting_momentum_crashes_volatility_timing_across_developed_and_emerging_markets
https://github.com/XUAN-FENG9/Quant-Finance-and-InvestmentResearch/tree/main/AE_Momentum_Crashes_across_Developed_and_Emerging_Markets

ALGORITHM INTUITION
-------------------
The paper's simplest investable risk-control rule scales a momentum factor by
its own trailing variance. It is a risk-budgeting overlay, not a return
forecast: when recent momentum variance rises, exposure falls; when variance
falls, exposure rises, subject to a fixed 3x leverage cap.

IMPLEMENTED RULE
----------------
At each month-end t:
  1. Calculate the sample variance of the prior 12 completed monthly momentum
     returns (the return through t is available at the month-end close).
  2. Form raw inverse-variance exposure 1 / variance_t.
  3. Normalize recursively by dividing by the expanding mean of raw
     inverse-variance signals observed through t.
  4. Cap exposure at 3.0.
  5. Hold that weight from the next trading session until the next monthly
     rebalance. AlgoResult applies the framework's single one-day execution
     lag.

PAPER RESULTS (factor-level, not an ETF replication)
----------------------------------------------------
For developed-market WML, the paper reports static / volatility-managed:
annualized return 6.85% / 6.52%, annualized volatility 12.85% / 7.54%,
Sharpe 0.533 / 0.865, max drawdown -43.61% / -10.74%.
For emerging-market WML: 10.24% / 15.65% annualized return, 10.45% / 12.14%
volatility, 0.980 / 1.289 Sharpe, and -37.26% / -15.45% max drawdown.
These are gross factor returns using Kenneth French data, not MTUM ETF results.

PROXY AND DEVIATIONS
--------------------
This sandbox implementation uses MTUM (iShares MSCI USA Momentum Factor ETF)
as an accessible US momentum proxy. It does NOT replicate the paper's
developed/emerging WML factor portfolios or reproduce its tables. MTUM has
ETF fees, tracking error, a different universe/construction and its own
implementation frictions. The strategy therefore tests whether the paper's
risk-scaling rule transfers to a liquid US momentum ETF. Do not compare its
CAGR/Sharpe directly with the paper's factor-level numbers.

WHEN IT MAY HELP
----------------
The paper finds the clearest full-sample benefit in downside-risk control.
This is attractive when momentum is a sleeve in a broader allocation and
drawdown containment matters more than maximizing standalone exposure.

WHEN IT MAY FAIL
---------------
The paper documents weaker post-2010 Sharpe improvements, particularly for
emerging momentum. Inverse-variance scaling can also increase exposure after
quiet periods immediately before volatility shocks. It is not a crash
prediction, a stop-loss, or a guarantee of a lower future drawdown.

PAPER-UNIQUE ITEMS / TIMING
---------------------------
- 12 completed monthly momentum returns; sample variance (ddof=1).
- Expanding, recursive normalization; never use a full-sample mean.
- Fixed maximum exposure of 3.0; no parameter optimization.
- Signal formed at month-end and executed from the next trading session.
- No contemporaneous return is multiplied by a weight formed using that same
  return. The month-t return only affects the weight set at month-end t for
  subsequent returns.

VALIDATION STATUS
-----------------
RULES VERIFIED against the article text. US ETF PROXY IMPLEMENTATION only.
The authors' replication notebook/data are the reference for exact paper
replication; compare our factor-level output against that package before
calling this a full replication. Local MTUM backtest results are written by
main() to data/feng_momentum_volatility_validation.csv.

MAINTENANCE
-----------
If the window, normalization, cap, data source, or execution convention
changes, update this documentation and the unit tests. Keep this file in
research/sandbox until the proxy results and timing audit are reviewed.
"""

import os

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult


DATA_SOURCES = {
    "yahoo": ["MTUM"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv", "feng_momentum_volatility_validation.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
DATA = os.path.join(ROOT, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")
VALIDATION_CSV = os.path.join(DATA, "feng_momentum_volatility_validation.csv")

FENG_MOMENTUM_MODE_REGISTRY = {
    "static": {
        "label": "Feng et al. momentum proxy: static MTUM 1x",
        "tickers": {"momentum": "MTUM"},
        "lookback_months": 12,
        "max_leverage": 3.0,
        "method": "static",
        "citation": "Feng, Huang & Su (2026), SSRN 7612298, Table 6",
    },
    "vol_managed": {
        "label": "Feng et al. expanding inverse-variance momentum (MTUM proxy)",
        "tickers": {"momentum": "MTUM"},
        "lookback_months": 12,
        "max_leverage": 3.0,
        "method": "inverse_variance",
        "citation": "Feng, Huang & Su (2026), SSRN 7612298, Section III / Table 6",
    },
}

MODE_REGISTRY = FENG_MOMENTUM_MODE_REGISTRY


def expanding_inverse_variance_weights(
    monthly_returns: pd.Series,
    lookback_months: int = 12,
    max_leverage: float = 3.0,
) -> pd.Series:
    """Paper-style expanding-normalized inverse-variance exposure.

    The value indexed by month t is a decision made after month t closes and
    is held only from the next trading session. Its variance input includes
    returns through t, so it cannot earn month t's return.

    The expanding mean includes the current inverse-variance observation,
    matching the paper's description that the expanding normalizer includes
    the current signal (which itself uses only data through t-1 relative to
    the return it will scale).
    """
    r = pd.Series(monthly_returns, dtype=float).sort_index()
    variance = r.rolling(lookback_months, min_periods=lookback_months).var(ddof=1)
    raw = 1.0 / variance.where(variance > 0)
    normalizer = raw.expanding(min_periods=1).mean()
    weights = (raw / normalizer).clip(lower=0.0, upper=float(max_leverage))
    return weights.replace([np.inf, -np.inf], np.nan).rename("weight")


class FengMomentumVolatility(Algo):
    """Monthly volatility-managed exposure to a single momentum return stream."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs):
        key = mode.lower()
        if key not in FENG_MOMENTUM_MODE_REGISTRY:
            raise ValueError(f"Unknown Feng momentum mode: {mode}")
        cfg = FENG_MOMENTUM_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return FengMomentumVolatility(
            tickers=tickers,
            mode=key,
            lookback_months=kwargs.pop("lookback_months", cfg["lookback_months"]),
            max_leverage=kwargs.pop("max_leverage", cfg["max_leverage"]),
            **kwargs,
        )

    def __init__(
        self,
        tickers=None,
        mode="vol_managed",
        lookback_months=12,
        max_leverage=3.0,
        **kwargs,
    ):
        super().__init__(min_history_months=int(lookback_months) + 1, **kwargs)
        self.tickers = dict(tickers or {"momentum": "MTUM"})
        self.mode = str(mode).lower()
        self.lookback_months = int(lookback_months)
        self.max_leverage = float(max_leverage)
        if self.max_leverage <= 0:
            raise ValueError("max_leverage must be positive")
        self.momentum = self.tickers["momentum"]
        self.universe = [self.momentum]
        self.investable = list(self.universe)

    def _monthly_prices(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        px = prices_daily[self.universe].sort_index()
        valid = px.dropna(how="all")
        if valid.empty:
            raise ValueError("No valid momentum price observations")
        return valid.groupby(valid.index.to_period("M")).tail(1).ffill()

    def _compute_monthly_weights(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        prices_m = self._monthly_prices(prices_daily)
        weights_m = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        if self.mode == "static":
            weights_m.loc[:, self.momentum] = 1.0
            return weights_m

        monthly_returns = prices_m[self.momentum].pct_change(fill_method=None)
        weights = expanding_inverse_variance_weights(
            monthly_returns,
            lookback_months=self.lookback_months,
            max_leverage=self.max_leverage,
        )
        weights_m.loc[:, self.momentum] = weights.fillna(0.0)
        return weights_m

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily[self.investable].sort_index()
        monthly_weights = self._compute_monthly_weights(px)
        if self.mode == "static":
            first_date = px.dropna().index[0]
        else:
            active = monthly_weights[self.momentum] > 0
            if not active.any():
                raise ValueError("Insufficient history to form a volatility-managed signal")
            first_date = monthly_weights.index[active][0]

        px = px.loc[first_date:]
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        combined = monthly_weights.index.union(px.index).sort_values()
        B_d = (
            monthly_weights.reindex(combined)
            .ffill()
            .reindex(px.index)
            .fillna(0.0)
            .reindex(columns=self.investable)
        )
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    cfg = FENG_MOMENTUM_MODE_REGISTRY["vol_managed"]
    ticker = cfg["tickers"]["momentum"]
    if not os.path.exists(TAA_PRICES):
        raise FileNotFoundError(
            f"Missing {TAA_PRICES}. Build the repository's Yahoo price cache first."
        )
    px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).sort_index()
    if ticker not in px.columns:
        raise KeyError(
            f"{ticker} is absent from {TAA_PRICES}; add it to the data source cache "
            "and rebuild the prices file."
        )

    rows = []
    for mode in FENG_MOMENTUM_MODE_REGISTRY:
        algo = FengMomentumVolatility.from_registry(mode)
        result = algo.run(px[[ticker]])
        equity = result.equity.dropna()
        stats = compute_stats(equity)
        rows.append(
            {
                "mode": mode,
                "ticker_proxy": ticker,
                "CAGR": stats.get("CAGR"),
                "Sharpe": stats.get("Sharpe"),
                "MaxDD": stats.get("MaxDD"),
                "start": str(equity.index[0].date()),
                "end": str(equity.index[-1].date()),
                "max_leverage": algo.max_leverage,
                "lookback_months": algo.lookback_months,
            }
        )
        print(
            f"{mode:12s} CAGR {stats['CAGR']:.2%} | "
            f"Sharpe {stats['Sharpe']:.2f} | MaxDD {stats['MaxDD']:.2%} "
            f"({rows[-1]['start']} -> {rows[-1]['end']})"
        )

    pd.DataFrame(rows).to_csv(VALIDATION_CSV, index=False)
    print(f"Wrote {VALIDATION_CSV}")


if __name__ == "__main__":
    main()
