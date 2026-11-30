#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  BestFolio Research, "Five Ways to Survive Everything" (May 2026)
  and June 2026 changelog, HAA Quartet. The published rule uses the
  HAA TIP canary as a monthly on/off switch over the Return Stacked
  Quartet: 20% NTSX, 20% GDE, 30% RSST, 30% ZROZ when TIP 13612U
  momentum is positive; otherwise 100% T-bills (BIL).
  Source references:
    https://bestfolio.app/blog/may-2026-five-ways-to-survive-everything
    https://bestfolio.app/changelog/2026-06
  Status: RULE REPLICATION WITH LIVE-ETF-ONLY HISTORY. No synthetic
  pre-inception history is generated. The common live history begins
  only after all four holdings, TIP and BIL have usable prices.
  Transaction costs are optional and default to zero. Pass fee=0.001
  for a 10 bps one-way turnover assumption; this is not a verified
  source-specific fee setting. No performance claim is made here.

ALGORITHM:
  Month-end TIP 13612U = arithmetic mean of 1/3/6/12-month returns.
  If TIP score > 0, hold 20% NTSX, 20% GDE, 30% RSST, 30% ZROZ.
  Otherwise hold 100% BIL. Execute using the framework's one-and-only
  T+1 decision-weight convention. The quartet weights sum to 100%.

LIMITATIONS:
  This is a live-instrument implementation, not BestFolio's reconstructed
  1987 history. The funds are relatively recent; the backtest window is
  therefore short and must be reported explicitly. The canary is monthly
  and is not a fast intramonth crash detector.
 
ALGORITHM INTUITION:
  A broad inflation-sensitive bond canary gates a diversified return-stacked
  equity/managed-futures/long-duration quartet. Risk-off moves fully to
  T-bills rather than retaining partial risk-on exposure.

WHEN IT WORKS / WHEN IT DOESN'T:
  It can participate when TIP's blended momentum is positive and diversify
  equity risk through managed futures and duration. It can exit late in abrupt
  crashes, whipsaw around zero momentum, and suffer losses from duration and
  the stacked funds. Its short live history cannot establish full-cycle value.

PAPER-UNIQUE ITEMS:
  TIP 13612U is the arithmetic mean of 1/3/6/12-month returns. Risk-on is
  exactly 20% NTSX, 20% GDE, 30% RSST and 30% ZROZ; risk-off is 100% BIL.
  Only common live ETF history is used. Decisions are monthly and the
  framework applies the single T+1 execution lag.

DRAWDOWN ANATOMY:
  No strategy-specific drawdown attribution has yet been measured. Structural
  risks include delayed monthly exits, false switches near zero, long-duration
  ZROZ drawdowns and the embedded equity/managed-futures risks of the funds.
  Do not infer 1987-era behavior from the live-only ETF window.

WHERE TO FIND RESULTS:
  Production implementation: strategy_haa_quartet.py
  Focused tests: tests/test_haa_quartet.py
  BestFolio source: https://bestfolio.app/blog/may-2026-five-ways-to-survive-everything
  No validated local performance report is currently published.

MAINTENANCE NOTE:
  Preserve the published risk-on weights, TIP 13612U threshold, 100% BIL
  defensive state, monthly frequency and live-only history. Any proxy
  extension, altered canary or execution change must be a separate variant
  with updated tests and no-look-ahead validation.

"""

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult


DATA_SOURCES = {
    "yahoo": ["TIP", "BIL", "NTSX", "GDE", "RSST", "ZROZ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

HAA_QUARTET_MODE_REGISTRY = {
    "haa_quartet": {
        "label": "HAA Quartet (TIP canary, live ETFs)",
        "holding_assets": ["NTSX", "GDE", "RSST", "ZROZ"],
        "risk_on_weights": {"NTSX": 0.20, "GDE": 0.20, "RSST": 0.30, "ZROZ": 0.30},
        "defensive_asset": "BIL",
        "citation": "BestFolio Research, HAA Quartet; actual ETF histories only",
    }
}
MODE_REGISTRY = HAA_QUARTET_MODE_REGISTRY
MODES = {"HAAQuartet": list(HAA_QUARTET_MODE_REGISTRY)}


class HAAQuartet(Algo):
    """TIP-canary switch over the fixed Return Stacked Quartet."""

    PRICE_TYPE = "absolute"
    SIGNAL_ASSETS = ("TIP",)
    DEFENSIVE_ASSET = "BIL"
    DEFAULT_TURNOVER_FEE = 0.0  # Fees are opt-in; pass 0.001 for 10 bps one-way.

    @classmethod
    def from_registry(cls, mode="haa_quartet", **kwargs):
        key = mode.lower()
        if key not in HAA_QUARTET_MODE_REGISTRY:
            raise ValueError(f"Unknown HAA Quartet mode: {mode}")
        return cls(mode=key, config=HAA_QUARTET_MODE_REGISTRY[key].copy(), **kwargs)

    def __init__(self, mode="haa_quartet", config=None, fee=DEFAULT_TURNOVER_FEE, **kwargs):
        if config is None:
            if mode not in HAA_QUARTET_MODE_REGISTRY:
                raise ValueError(f"Unknown HAA Quartet mode: {mode}")
            config = HAA_QUARTET_MODE_REGISTRY[mode].copy()
        super().__init__(min_history_months=12, **kwargs)
        self.mode = mode
        self.config = config
        self.fee = self.DEFAULT_TURNOVER_FEE if fee is None else fee
        if not isinstance(self.fee, (int, float, pd.Series, dict)):
            raise TypeError("fee must be a scalar, per-asset Series/dict, or None")
        if isinstance(self.fee, (int, float)) and self.fee < 0:
            raise ValueError("fee must be non-negative")
        self.holding_assets = list(config["holding_assets"])
        self.risk_on_weights = dict(config["risk_on_weights"])
        self.defensive_asset = config["defensive_asset"]
        self.investable = self.holding_assets + [self.defensive_asset]
        self.PANEL_UNIVERSE = set(self.investable) | set(self.SIGNAL_ASSETS)
        if set(self.risk_on_weights) != set(self.holding_assets):
            raise ValueError("Risk-on weights must cover the quartet holdings.")
        if not np.isclose(sum(self.risk_on_weights.values()), 1.0):
            raise ValueError("Quartet risk-on weights must sum to 1.")

    @staticmethod
    def _mom_13612u(monthly_prices):
        returns = [monthly_prices.pct_change(h, fill_method=None) for h in (1, 3, 6, 12)]
        return sum(returns) / 4.0

    @staticmethod
    def _month_ends(prices):
        return prices.groupby(prices.index.to_period("M")).tail(1)

    def _required_panel(self, prices_daily):
        required = sorted(self.PANEL_UNIVERSE)
        missing = [ticker for ticker in required if ticker not in prices_daily.columns]
        if missing:
            raise ValueError(f"{self.mode}: missing required price columns: {missing}")
        panel = prices_daily.loc[:, required].copy().sort_index()
        panel.index = pd.to_datetime(panel.index)
        if panel.index.has_duplicates:
            raise ValueError("Price panel contains duplicate dates.")
        return panel.ffill().dropna(subset=required)

    def _compute_monthly_weights(self, prices_daily):
        panel = self._required_panel(prices_daily)
        monthly = self._month_ends(panel)
        tip_momentum = self._mom_13612u(monthly)["TIP"]
        valid = tip_momentum.notna()
        for ticker in self.holding_assets:
            valid &= monthly[ticker].notna()
        if not valid.any():
            raise ValueError("HAA Quartet: insufficient common history for TIP 13612U.")
        first_valid = valid[valid].index[0]
        weights = pd.DataFrame(np.nan, index=monthly.index, columns=self.investable, dtype=float)
        for date in monthly.index[monthly.index >= first_valid]:
            weights.loc[date, :] = 0.0
            if tip_momentum.loc[date] > 0.0:
                for ticker, weight in self.risk_on_weights.items():
                    weights.loc[date, ticker] = weight
            else:
                weights.loc[date, self.defensive_asset] = 1.0
        active = weights.dropna(how="all")
        if not np.allclose(active.sum(axis=1).to_numpy(), 1.0, atol=1e-10):
            raise RuntimeError("HAA Quartet weights do not sum to 1.")
        return weights

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        panel = self._required_panel(prices_daily)
        monthly_weights = self._compute_monthly_weights(panel)
        first_signal = monthly_weights.dropna(how="all").index.min()
        px = panel.loc[panel.index >= first_signal, self.investable].copy()
        if px.empty:
            raise ValueError("HAA Quartet: no daily prices after first valid signal.")
        signal_dates = monthly_weights.index.union(px.index).sort_values()
        B = monthly_weights.reindex(signal_dates).ffill().reindex(px.index)
        if B.isna().any().any():
            raise RuntimeError("Unexpected NaN allocation after the first valid signal.")
        X = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        result = AlgoResult(X, B, initial_wealth=initial_wealth)
        if self.fee is not None:
            result.fee = self.fee
        return result

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)
