#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Oct  9 2026

@author: maulin

DMS BAMBOO (Dual Momentum Systems) — BestFolio
------------------------------------------------
Randy Harris / Dual Momentum Systems. Fixed-allocation portfolio
with a drawdown-triggered "smart leverage" overlay on the equity
sleeve. Conservative long-horizon mix: US large-cap equity, US
aggregate bonds, managed futures (trend), gold.

Base rules (BestFolio's public specification):
  Base Bamboo: static 40% IWB / 20% BND / 20% DBMF / 20% SGOL,
  rebalanced monthly.

  Bamboo+ / Bamboo++: each month, check the IWB drawdown from its
  running month-end high. If drawdown > 15%, replace the 40% IWB
  sleeve with SSO (2x S&P 500; Bamboo+) or UPRO (3x S&P 500;
  Bamboo++) for up to 12 months.

CITATIONS:
  - BestFolio, "Bamboo (DMS) Strategy by Randy Harris":
    https://bestfolio.app/strategies/dms-bamboo
    (base Bamboo full backtest 1985-03-29 -> 2026-10-08:
    9.05% CAGR, -23.38% MaxDD; trailing 12m +10.91%, trailing 36m
    +66.14%; original publication 2024-05)
  - Dual Momentum Systems: https://dualmomentumsystems.com/

NOTES:
  - Month-end signals apply to the following month (no lookahead).
  - IWB drawdown computed on month-end total-return closes; the
    running high uses all available history (pre-window IWB data
    is information available at the time — no lookahead).
  - No weights are emitted during warmup (never zero-filled; the
    runner trims to the valid start date).
  - BestFolio's backtest starts 1985-03-29 using stand-in funds
    (KMLM -> DBMF before 2019-05-08; AGG -> BND before 2007-04-10;
    SPY -> IWB before 2000-05-19). This implementation uses real
    tickers only, so its window starts at DBMF inception
    (~2019-05-08) — a materially shorter window. Results are not
    directly comparable; the window is stated in the report.
  - SSO/UPRO real data start 2006-06-21 / 2009-06-25; DBMF is the
    binding constraint on the start date.
  - BestFolio's page shows only base Bamboo numbers (9.05% /
    -23.38%); no published card numbers were found for the + / ++
    variants as of 2026-10-09.

ASSUMPTIONS (flagged):
  - A1: The BestFolio rule text truncates at "After 12 months
    of...". Implemented: after 12 leveraged months the 40% sleeve
    reverts to IWB regardless of the drawdown state; a fresh
    drawdown > 15% signal can re-enter leverage immediately
    (so a prolonged drawdown can produce back-to-back 12-month
    blocks).
  - A2: No early exit: the leveraged sleeve is held for the full
    12 months even if IWB makes a new high first.
  - A3: "replace IWB" applies only to the 40% equity sleeve; the
    BND / DBMF / SGOL sleeves are unchanged.
  - A4: The trigger is strict: drawdown strictly greater than 15%.
  - A5: Warmup = 12 month-end IWB observations before the first
    signal, so the running high is meaningful.

SOURCE:
  - Paper/site: Randy Harris / Dual Momentum Systems, "Bamboo" (via
    BestFolio public specification)
  - URL: https://bestfolio.app/strategies/dms-bamboo
  - Status: verified replication of the public spec (base; +/++ per
    assumptions A1–A5)
  - What we implemented: static 40% IWB / 20% BND / 20% DBMF /
    20% SGOL, monthly rebalance; Bamboo+/++ replace the 40% IWB
    sleeve with SSO/UPRO for up to 12 months when IWB drawdown from
    its running month-end high exceeds 15%.
  - Our deviations: A1–A5 flagged in header (12-month block reset,
    no early exit, sleeve-only replacement, strict trigger, warmup).
    Real tickers only → window starts at DBMF inception (~2019).
  - Validation: BestFolio base 1985→2026: 9.05%/−23.38%; ours
    (real-ticker window): base 12.26%/−10.68% — window-driven gap,
    stated in header.
  - 2026-10-13 audit fix (MINOR): removed the inner .shift(1) from
    run_daily_direct's B_d construction — combined with the library
    runner's own shift(1) it double-lagged every signal by one extra
    trading day. B_d is now Convention-A signal-date weights.
    Re-validate before quoting the figures above.

ALGORITHM INTUITION:
  Bets that a static diversified core (equity/bonds/trend/gold) is
  the right long-horizon mix, and that adding leverage ONLY after a
  15% equity drawdown ("smart leverage") buys the dip with
  convex payoff while keeping leverage off the table in calm
  markets. Counter-cyclical leverage, not permanent leverage.

WHEN IT WORKS:
  Deep equity drawdowns that recover (2020, 2022): the leveraged
  sleeve amplifies the rebound. The static core diversifies across
  regimes the rest of the time.

WHEN IT DOESN'T:
  Drawdowns that keep grinding (leverage held the full 12 months
  into further losses — no early exit per A2); back-to-back 12-month
  leveraged blocks in secular bears. Also: the trigger needs a 15%
  drawdown, so shallow corrections get no boost.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: A1–A5 in header; no published
  card numbers for +/++ variants as of 2026-10-09. Replication
  status: verified (base, window-driven gap documented).

DRAWDOWN ANATOMY:
  - needs review: no strategy-specific drawdown episodes measured on
    the real-ticker window yet; the ++ variant's 3x sleeve implies
    equity-sleeve drawdowns materially deeper than base in a
    grinding bear.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
  - Plots: plots/ (dashboard PNGs named by strategy)

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
  - New validation run -> update WHERE TO FIND RESULTS with new file paths
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
  - Source correction -> update SOURCE block and paper_algorithm_map.csv
  Do not leave stale documentation. A file whose docs contradict its code
  is worse than a file with no docs. When in doubt, mark a section
  "needs review" rather than leaving it wrong.
"""

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BND", "DBMF", "IWB", "SGOL", "SSO", "UPRO"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# DMS BAMBOO MODE REGISTRY
# ============================================================
MODE_REGISTRY = {
    "bamboo": {
        "tickers": {
            "equity": "IWB",  # US large-cap equity sleeve (drawdown trigger)
            "leveraged": None,  # no smart leverage in base mode
            "bond": "BND",  # US aggregate bond sleeve
            "trend": "DBMF",  # managed-futures (trend) sleeve
            "gold": "SGOL",  # gold sleeve
        },
        "label": "DMS Bamboo (base)",
        "citation": (
            "Dual Momentum Systems via BestFolio: static 40% IWB / 20% BND / 20% DBMF / 20% SGOL, monthly rebalance"
        ),
    },
    "bamboo_plus": {
        "tickers": {
            "equity": "IWB",
            "leveraged": "SSO",  # 2x S&P 500 smart-leverage sleeve
            "bond": "BND",
            "trend": "DBMF",
            "gold": "SGOL",
        },
        "label": "DMS Bamboo+",
        "citation": (
            "Dual Momentum Systems via BestFolio: base allocation; "
            "if IWB drawdown from running month-end high > 15%, "
            "replace IWB with SSO (2x) for up to 12 months"
        ),
    },
    "bamboo_plusplus": {
        "tickers": {
            "equity": "IWB",
            "leveraged": "UPRO",  # 3x S&P 500 smart-leverage sleeve
            "bond": "BND",
            "trend": "DBMF",
            "gold": "SGOL",
        },
        "label": "DMS Bamboo++",
        "citation": (
            "Dual Momentum Systems via BestFolio: base allocation; "
            "if IWB drawdown from running month-end high > 15%, "
            "replace IWB with UPRO (3x) for up to 12 months"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DMSBamboo": ["bamboo", "bamboo_plus", "bamboo_plusplus"]}

# Sleeve roles that each receive a fixed 20% weight (tickers per entry).
SLEEVE_ROLES = ["bond", "trend", "gold"]
DRAWDOWN_TRIGGER = 0.15
LEVERAGE_MONTHS = 12
WARMUP_MONTHS = 12


# ============================================================
# DMS BAMBOO
# ============================================================
class DMSBamboo(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DMSBamboo":
        key = mode.lower()

        if key not in MODE_REGISTRY:
            raise ValueError(f"Unknown DMS Bamboo registry mode: {mode}")

        cfg = MODE_REGISTRY[key].copy()

        return DMSBamboo(
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(self, mode="bamboo", config=None, **kwargs):
        super().__init__(min_history_months=WARMUP_MONTHS + 1, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.equity = tickers["equity"]
        self.leveraged = tickers["leveraged"]
        self.mode = mode
        self.sleeves = [tickers[role] for role in SLEEVE_ROLES]

        self.all_assets = sorted(set([self.equity] + ([self.leveraged] if self.leveraged else []) + self.sleeves))
        self.investable = self.all_assets
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.all_assets if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        need_months = WARMUP_MONTHS + 1
        valid_dates = []
        for asset in self.all_assets:
            s = prices_daily[asset].dropna()
            monthly = s.dropna(how="all").groupby(s.dropna(how="all").index.to_period("M")).tail(1)
            if len(monthly) < need_months:
                raise ValueError(f"{asset} has only {len(monthly)} monthly observations; {need_months} required.")
            valid_dates.append(monthly.index[need_months - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.all_assets]
        prices_m = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1)

        # IWB drawdown from its running month-end high.
        eq = prices_m[self.equity]
        running_high = eq.expanding().max()
        drawdown = (eq - running_high) / running_high
        trigger = drawdown < -DRAWDOWN_TRIGGER

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        lev_remaining = 0  # months left in a leveraged block

        for i, date in enumerate(prices_m.index):
            if i < WARMUP_MONTHS:
                # Insufficient history: no position (warmup).
                continue

            if self.leveraged is not None:
                if lev_remaining == 0 and trigger.loc[date]:
                    lev_remaining = LEVERAGE_MONTHS
                equity_leg = self.leveraged if lev_remaining > 0 else self.equity
                if lev_remaining > 0:
                    lev_remaining -= 1
            else:
                equity_leg = self.equity

            B.loc[date, equity_leg] = 0.40
            for sleeve in self.sleeves:
                B.loc[date, sleeve] = 0.20

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-6)
        if bad.any():
            raise RuntimeError(f"Monthly DMS Bamboo weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:

        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        # Convention A: B_d[t] = weights decided at close t; the
        # runner's B.shift(1) applies the one-day execution lag. (The
        # pre-2026-10-13 inner .shift(1) double-lagged signals to t+2
        # in the runner.)
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-6)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily DMS Bamboo weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    universe = sorted(set(t for cfg in MODE_REGISTRY.values() for t in cfg["tickers"].values() if t is not None))

    print("Downloading:", universe)
    prices = yf.download(universe, start="2019-01-01", auto_adjust=True)["Close"]
    if isinstance(prices.columns, pd.MultiIndex):
        prices.columns = prices.columns.get_level_values(-1)
    prices = prices.ffill()

    for mode in MODE_REGISTRY:
        print(f"\n>>> Running: {mode}")
        algo = DMSBamboo.from_registry(mode)
        res = algo.run(prices)

        active = res.B.sum(axis=1) > 1e-12
        first_active = active[active].index[0]
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )


if __name__ == "__main__":
    main()
