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

    # Zero-yield cash pseudo-asset (D15): the only lazy portfolio with a
    # CASH leg is Stocks/Bonds 40/60 Leveraged (20% CASH, documented in
    # lazy_portfolios.py). CASH is not a price ticker, so the runner's
    # price panel never contains it; synthesizing it here as a constant
    # 1.0 price series (zero yield) is what makes the documented weights
    # actually run. This matches the pre-consolidation bespoke block and
    # the runner's post-run X synthesis (run_all_strategies.py: "CASH is
    # a zero-yield pseudo-asset"), which on its own is too late — B is
    # already fixed by then. NOTE: this is NOT BIL (no T-bill yield);
    # the source specifies zero-yield cash, and BIL would change the
    # documented allocation's meaning.
    CASH_TICKER = "CASH"

    def _with_cash_leg(self, S: pd.DataFrame) -> pd.DataFrame:
        """Add a constant-1.0 CASH column when the definition has a CASH leg.

        Without this, init_weights() drops CASH (not in the panel) and
        renormalizes the rest — 40/40/20 became 50/50 TLT/UPRO, so the
        backtest never ran the documented allocation (D15). A CASH column
        already present in S is left untouched; any other missing target
        ticker still warns + drops in init_weights (#127).
        """
        if (
            isinstance(S, pd.DataFrame)
            and self.CASH_TICKER in self.target_weights.index
            and self.CASH_TICKER not in S.columns
        ):
            S = S.copy()
            S[self.CASH_TICKER] = 1.0
        return S

    def _own_panel(self, S: pd.DataFrame) -> pd.DataFrame:
        """Restrict a price panel to this portfolio's own holdings.

        The runner hands every lazy mode the module-wide union panel:
        strategy_lazy's DATA_SOURCES lists all ~160 lazy tickers, ticker
        discovery takes the file-level union, and the shared price frame
        carries every one of them. Trimming THAT panel to its common
        valid period starts every portfolio at the latest inception in
        the whole union (RSSY, 2024-05-29): a 60/40 of VTI/BND was
        measured over 2024-05-29 -> end only (headline CAGR 11.78% on
        the Nov-13 vintage) instead of its own common history from
        BND's 2007 inception (~8% CAGR) — the headline described a
        different window than the portfolio's own full-history curve.
        Subsetting to the holdings first makes every downstream trim
        scope to the portfolio itself, so headline and curve cover the
        same window: the first date every HOLDING has valid data.
        """
        if isinstance(S, pd.DataFrame):
            own = [t for t in self.target_weights.index if t in S.columns]
            if own and len(own) != len(S.columns):
                return S[own]
        return S

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        """Panel contract: subset to own holdings, then common-valid trim.

        Overrides the Algo default, which dropna-trims the WHOLE handed
        panel. For lazy modes the handed panel is the module union (see
        _own_panel), so the default contract measured every portfolio
        over the union's common window instead of its own. Subsetting
        first scopes the same trim to the portfolio's holdings.
        """
        panel = self._own_panel(panel)
        return panel.dropna(axis=0, how="any")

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
        # D15: synthesize the zero-yield CASH leg BEFORE init_weights runs,
        # so the documented weights (not a renormalized subset) are backtested.
        S = self._with_cash_leg(S)
        # Measure the portfolio over its OWN holdings only (see
        # _own_panel): a wider handed panel must not truncate the track
        # record to another ticker's inception. Idempotent with the
        # prepare_panel subset on the runner path; covers direct callers.
        S = self._own_panel(S)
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
