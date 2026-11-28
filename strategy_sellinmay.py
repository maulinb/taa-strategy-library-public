#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Oct  9 2026

@author: maulin

SELL IN MAY / HALLOWEEN INDICATOR — AllocateSmartly bottom-up batch
----------------------------------------------------------------------
The classic seasonal strategy: hold stocks through the strong
November–April window, sit in cash through the weak May–October
window. Two trades per year, monthly month-end execution.

Rules (textbook Halloween Indicator, AllocateSmartly's monthly
implementation — FULLY SPECIFIED):
  At the close on the last trading day of October: buy US stocks (SPY).
  At the close on the last trading day of April: sell to cash (BIL).
  Holdings: 100% SPY for November, December, January, February, March,
  April; 100% BIL for May, June, July, August, September, October.
  Signals apply to the following month (no lookahead).

CITATIONS:
  - AllocateSmartly seasonality archive (references adding "Sell in
    May and go away (aka the Halloween Indicator)" to the platform):
    https://allocatesmartly.com/category/taa-analysis/seasonality/
  - Bouman & Jacobsen (2002): Halloween effect in 36 of 37 countries.
  - Wikipedia, "Sell in May": https://en.wikipedia.org/wiki/Sell_in_May

NOTES:
  - Pure calendar rule: no data warmup beyond price history.
  - AllocateSmartly's exact member-page variant is gated; this is the
    textbook monthly implementation their description matches.

ASSUMPTIONS (flagged):
  - A1: equity leg = SPY, cash leg = BIL (AllocateSmartly's standard
    tickers for this strategy family).
  - A2: month-end execution (Oct/Apr month-end switches), consistent
    with AllocateSmartly's monthly trading convention.
SOURCE:
  - Paper/site: Bouman & Jacobsen (2002) Halloween effect;
      AllocateSmartly seasonality archive (textbook monthly
      implementation)
    - URL: https://allocatesmartly.com/category/taa-analysis/seasonality/
    - Status: needs review (AS member-page variant is gated; this is the
      textbook version their description matches)
    - What we implemented: 100% SPY Nov-Apr, 100% BIL May-Oct; switches
      at Oct/Apr month-end closes.
    - Our deviations: A1/A2 — SPY/BIL legs, month-end execution.
    - Validation: see WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  The Halloween indicator: equities seasonally weak May-Oct. Two trades a year; bets the seasonal pattern persists.

WHEN IT WORKS:
  Years when the seasonal pattern holds — historically equities have been weaker May–Oct; the rule sidesteps that stretch with two trades a year.

WHEN IT DOESN'T:
  Years when seasonality breaks — strong summers (e.g., 2019, 2021) are missed entirely while the book sits in T-bills; the edge has decayed as the pattern became well-known.

PAPER-UNIQUE ITEMS:
  - Pure calendar rule; no data warmup beyond price history.
    - Signal at month-end M applies to month M+1.

DRAWDOWN ANATOMY:
  needs review — populate from a validation run.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
  - Plots: plots/ (dashboard PNGs named by strategy)

_ext MODES (Nov 25, 2026 - low-drawdown batch D2):
  - sellinmay_standard_ext: BIL cash leg -> synthetic DTB3-accrued TBILL. Stress throttle 0.5 inherited from the original (Oct-10 test; same signals, DTB3 cash leg). Signals, thresholds and allocations identical to the original. Full-window 7.09%/0.7042/-27.58% (1993-01-29->2026-11-23). Overlap vs original: +0.06pp CAGR. Throttle 0.5 inherited; decomposition reproduces runner curve to 0.0 max|diff|.
  Cash leg construction (all _ext modes): synthetic DTB3-accrued T-bill
  series (TBILL) built from FRED DTB3 via load_fred_with_fallback
  (force_local=True), monthly rate DTB3%/12 spread geometrically across
  trading days, accruing at the prior month-end rate (PIT-fixed; same
  construction as strategy_shu_jump.py). Standalone check 2007-05-30 to
  2026-11-23: TBILL 1.52% vs BIL 1.41%/yr (+0.11pp, expense-ratio level).
  Originals untouched by construction.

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

import os
from functools import lru_cache

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": ["DTB3"],
    "parquet": [],
    "csv": [],
}


def _repo_data_path(*parts):
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", *parts)


@lru_cache(maxsize=1)
def _load_dtb3():
    """Daily 3-month T-bill rate (annualized %, FRED DTB3), local cache."""
    from data_loader import load_fred_with_fallback

    dtb3 = load_fred_with_fallback("DTB3", csv_path=_repo_data_path("fred_cache.csv"), force_local=True)
    if dtb3 is None or dtb3.dropna().empty:
        raise ValueError("FRED DTB3 unavailable — cannot build T-bill leg.")
    return dtb3.ffill()


def _synthetic_tbill_prices(dates: pd.DatetimeIndex, dtb3: pd.Series) -> pd.Series:
    """Daily synthetic T-bill total-return price series.

    Same PIT-fixed construction as strategy_shu_jump.py: monthly simple
    return = (DTB3 annualized %) / 12, spread evenly (geometric) across
    the month's trading days, accruing at the rate observed at the end of
    month m-1 — the rate actually known when month m begins. Validated
    Nov 2026: 1.52% CAGR vs BIL's 1.39% over 2007-05-30→2026-11-10
    (gap ≈ BIL's expense ratio; the synthetic series carries no fund fee).
    """
    dtb3 = dtb3.reindex(dates).ffill().bfill()
    me = dtb3.dropna(how="all").groupby(dtb3.dropna(how="all").index.to_period("M")).tail(1)
    me.index = pd.DatetimeIndex(me.index).to_period("M").to_timestamp("M")
    monthly_ret = me / 100.0 / 12.0
    # Shift by one month: month m's accrual uses month m-1's month-end
    # rate. The first month has no prior rate; the bfill below covers
    # that single edge month.
    monthly_ret = monthly_ret.set_axis(monthly_ret.index.to_period("M")).shift(1)
    monthly_ret.index = monthly_ret.index.to_timestamp("M")
    month_end = dates.to_period("M").to_timestamp("M")
    months = pd.DatetimeIndex(sorted(set(month_end)))
    r_m = monthly_ret.reindex(months).ffill().bfill()
    n_days = month_end.value_counts()
    r_m_day = r_m.reindex(month_end).to_numpy()
    n_day = n_days.reindex(month_end).to_numpy()
    r_d = (1.0 + r_m_day) ** (1.0 / n_day) - 1.0
    return pd.Series(1.0 + r_d, index=dates).cumprod()


# ============================================================
# SELL IN MAY MODE REGISTRY
# ============================================================
SELLINMAY_MODE_REGISTRY = {
    "sellinmay_standard": {
        "tickers": {"equity": "SPY", "cash": "BIL"},
        "label": "Sell in May / Halloween (standard)",
        # Holding months for the equity leg (Nov-Apr)
        "equity_months": [11, 12, 1, 2, 3, 4],
        "citation": ("Halloween Indicator: 100% SPY Nov-Apr, 100% BIL May-Oct; switches at Oct/Apr month-end"),
    },
    # _ext mode (low-drawdown extension, Nov 25 2026, batch D2): the held
    # BIL cash leg (100% May-Oct) is the synthetic DTB3-accrued T-bill
    # series ("TBILL", built in run() from FRED DTB3 — same construction
    # as strategy_shu_jump.py), so the track record extends to SPY
    # inception (1993-01-29) with no duration change. The calendar rule
    # (100% SPY Nov-Apr, 100% cash May-Oct) is identical to the original;
    # only the cash leg's return series changes (DTB3 ≈ BIL + ~0.13pp/yr,
    # the fund's expense ratio — measured overlap cost in the docstring).
    # Throttle 0.5 locked in (same as the original — see
    # data/stress_throttle_map.csv).
    "sellinmay_standard_ext": {
        "tickers": {"equity": "SPY", "cash": "TBILL"},
        "label": "Sell in May / Halloween, extended (DTB3 cash)",
        "equity_months": [11, 12, 1, 2, 3, 4],
        "fred": ["DTB3"],
        "citation": (
            "Halloween Indicator: 100% SPY Nov-Apr, 100% TBILL May-Oct; switches at Oct/Apr month-end. "
            "_ext: held cash is the DTB3-accrued synthetic T-bill series, not the BIL fund."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"SellInMay": ["sellinmay_standard", "sellinmay_standard_ext"]}


# ============================================================
# SELL IN MAY
# ============================================================
class SellInMay(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "SellInMay":
        key = mode.lower()

        if key not in SELLINMAY_MODE_REGISTRY:
            raise ValueError(f"Unknown SellInMay registry mode: {mode}")

        cfg = SELLINMAY_MODE_REGISTRY[key].copy()

        return SellInMay(
            mode=key,
            config=cfg,
            equity_months=cfg["equity_months"],
            **kwargs,
        )

    def __init__(
        self,
        equity_months=(11, 12, 1, 2, 3, 4),
        mode="sellinmay_standard",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=3, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.equity = tickers["equity"]
        self.cash = tickers["cash"]
        self.equity_months = set(equity_months)
        self.mode = mode

        self.all_assets = [self.equity, self.cash]
        self.investable = sorted(set(self.all_assets))
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.all_assets if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        valid_dates = []
        for asset in self.all_assets:
            s = prices_daily[asset].dropna()
            if len(s) < 63:
                raise ValueError(f"{asset} has only {len(s)} daily observations; roughly 63 required.")
            valid_dates.append(s.index[0])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.all_assets]
        prices_m = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            # Signal at month-end M applies to holding month M+1.
            holding_month = (date + pd.offsets.MonthBegin(1)).month
            row = pd.Series(0.0, index=self.investable)
            if holding_month in self.equity_months:
                row[self.equity] = 1.0
            else:
                row[self.cash] = 1.0
            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly SellInMay weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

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

        # Convention A: B_d[t] = decision at t; the runner's B.shift(1)
        # applies the one-day execution lag. (Fixed Oct 13 2026: was
        # pre-shifted, which the runner then shifted a second day.)
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily SellInMay weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        if self.cash == "TBILL":
            # _ext mode: the held cash leg is the synthetic DTB3-accrued
            # T-bill series, built here over the handed panel's index.
            # Select the equity column only first, so run()'s strip below
            # cannot re-bind the mode to the BIL fund's 2007 inception.
            # Originals (cash == "BIL") are untouched.
            S = S[[self.equity]].copy()
            S[self.cash] = _synthetic_tbill_prices(S.index, _load_dtb3())
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    for mode in ["sellinmay_standard"]:
        cfg = SELLINMAY_MODE_REGISTRY[mode]
        tickers = sorted({cfg["tickers"]["equity"], cfg["tickers"]["cash"]})

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2007-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = SellInMay.from_registry(mode)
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
