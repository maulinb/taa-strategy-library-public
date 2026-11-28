#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Jan  2 19:48:47 2026

@author: maulin
"""

import pandas as pd

# Local imports (assuming these exist in your project)
from algo import Algo


# ──────────────────────────────────────────────────────────────────────────────
# Lazy Portfolio Algorithm — Pure Periodic Rebalancing
# ──────────────────────────────────────────────────────────────────────────────
class LazyPortfolioAlgo(Algo):
    """
    Pure periodic rebalancing.
    Includes logic to strip leading NaNs to ensure valid start dates.
    """

    PRICE_TYPE = 'ratio'
    REPLACE_MISSING = True

    def strip_until_all_tickers_valid(self, S: pd.DataFrame):
        """Finds the first row where no NaNs exist for the requested tickers."""
        # #128: the base class raises a clear ValueError on empty input;
        # this override must not bypass it with a raw IndexError.
        if S.empty:
            raise ValueError("Empty price panel passed to LazyPortfolioAlgo.")
        # Find index where all columns first have non-NaN values
        first_valid_idx = S.dropna().index[0] if not S.dropna().empty else S.index[0]
        return S.loc[first_valid_idx:], first_valid_idx

    def run(self, S, n_jobs=1, log_progress=True):
        """Overriding run to ensure data is cleaned before processing."""
        # Clean data exactly like HAA does
        S_clean, first_valid = self.strip_until_all_tickers_valid(S)

        # Use the underlying Algo.run logic on the cleaned data
        return super().run(S_clean, n_jobs=n_jobs, log_progress=log_progress)

    def __init__(self, target_weights, rebalance_period=63):
        super().__init__(frequency=1)  # evaluate daily
        self.target_weights = pd.Series(target_weights, dtype=float)
        total = self.target_weights.sum()
        # #128: an empty (or non-positive-sum) weights dict is a programming
        # error — fail loudly instead of running a flat-zero portfolio.
        if total <= 0:
            raise ValueError(f"LazyPortfolioAlgo requires weights summing to > 0, got {total}.")
        if abs(total - 1.0) > 1e-6:
            # #38: the old code printed "normalizing" but never normalized;
            # step()'s rebalance path then emitted unnormalized weights.
            print(
                f"[LazyPortfolioAlgo WARNING] weights sum to {total:.4f}, not 1.0 "
                f"— normalizing. Check the portfolio definition for missing holdings."
            )
            if total > 0:
                self.target_weights = self.target_weights / total
        self.rebalance_period = rebalance_period

    def init_weights(self, columns):
        """Initialize weights to target weights (normalized)."""
        weights = pd.Series(0.0, index=columns)
        # #127: never silently run a portfolio with different weights than
        # documented (same class as #82) — warn loudly when tickers are dropped.
        missing = [t for t in self.target_weights.index if t not in weights.index]
        if missing:
            print(
                f"[LazyPortfolioAlgo WARNING] target tickers missing from price "
                f"panel, dropping from portfolio: {missing}. Weights of the "
                f"remaining holdings are renormalized."
            )
        for t in self.target_weights.index:
            if t in weights.index:
                weights[t] = self.target_weights[t]
        total = weights.sum()
        return weights / total if total > 0 else weights

    def init_step(self, X):
        """Track last rebalance date."""
        self.last_rebalance = 0

    def step(self, x, last_b, history):
        """
        Drift weights daily, rebalance only when:
        - periodic trigger hits (rebalance_period)
        """
        t = len(history) - 1
        # Drift
        drifted = last_b * x
        total = drifted.sum()
        drifted = drifted / total if total > 0 else last_b
        # Periodic rebalance only
        days_since = t - self.last_rebalance
        if days_since >= self.rebalance_period:
            self.last_rebalance = t
            w = self.target_weights.reindex(drifted.index, fill_value=0)
            # #127: renormalize so a target ticker missing from the price panel
            # (dropped + warned in init_weights) doesn't leave the portfolio
            # underweight for one day on each rebalance. No-op when all target
            # tickers are present (weights already sum to 1.0).
            tot = w.sum()
            return w / tot if tot > 0 else drifted
        return drifted
