#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Oct  9 2026

@author: maulin

FRED PIARD'S "ANNUAL SEASONALITY" (AllocateSmartly implementation)
-----------------------------------------------------------------
Two of Piard's country-specific "Sell in May"-style seasonality rules,
50% of the portfolio in each sleeve. Monthly rebalance at the last
trading day's close; the month-end signal applies to the FOLLOWING
calendar month (no lookahead), consistent with library convention.

Held-month schedule (weights active DURING calendar month m):
  m in {Nov, Dec}: 25% EWS + 25% EWZ + 50% EWG
  m in {Jan, Feb}: 25% EWS + 25% EWZ + 50% BIL (cash)
  m in {Mar, Apr}: 25% EWS + 25% EWZ + 50% EWG
  m in {May..Sep}: 100% BIL (cash)
  m in {Oct}:      50% EWG + 50% BIL (cash)

Sleeve 1 (50%): Nov-Apr holds 25% Singapore (EWS) + 25% Brazil (EWZ);
  May-Oct sits in cash (BIL).
Sleeve 2 (50%): Oct-Dec AND Mar-Apr holds 50% Germany (EWG);
  Jan-Feb and May-Sep sits in cash (BIL).

CITATIONS:
  - AllocateSmartly, "Piard's Annual Seasonality":
    https://allocatesmartly.com/piards-annual-seasonality/
  - Fred Piard, "Investing for a Lifetime" (Wiley) — the country
    seasonality research underlying the rules. Rules above are
    AllocateSmartly's two-sleeve combination as described on the page.

NOTES:
  - Month-end (last trading day) signals apply to the following
    calendar month via the library's ffill+shift(1) daily mapping.
  - No weights are emitted before the first common-valid month-end.
  - The strategy is pure-calendar: no price-momentum warmup is needed
    beyond common data validity.

ASSUMPTIONS (flagged):
  - A1: Piard tested entering at the open of the first trading day;
    AllocateSmartly expects no material difference, so this
    implementation uses the month-end close (last trading day),
    consistent with the rest of the library.
  - A2: Pre-1988, Piard's rule sends the whole 50% EWS/EWZ sleeve to
    EWS (no EWZ data). With real ETF data this is moot (EWS starts
    1996, EWZ 2000 — the backtest starts when all tickers are valid);
    the fallback is implemented anyway: if EWZ is absent, sleeve 1
    holds 50% EWS during its active months.
SOURCE:
  - Paper/site: AllocateSmartly, "Piard's Annual Seasonality"
    - URL: https://allocatesmartly.com/ (seasonality archive)
    - Status: verified replication (rules fully specified)
    - What we implemented: sleeve 1 = Nov-Apr 25% EWS + 25% EWZ (else
      cash); sleeve 2 = Oct-Dec & Mar-Apr 50% EWG (else cash); monthly.
    - Our deviations: month-end close execution (Piard tested entering at
      the open of the first trading day; AS expects no material
      difference); pre-1988 EWZ fallback (moot with real ETF data).
    - Validation: see WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  Pure calendar seasonality: international equities (EWS/EWZ) are
    held Nov-Apr, German equities (EWG) Oct-Dec & Mar-Apr. Bets the
    documented seasonal patterns persist; no price signal involved.

WHEN IT WORKS:
  Years when seasonal patterns hold (year-end rallies, weak summers).

WHEN IT DOESN'T:
  Regime breaks in seasonality; May-Sep the book is 50-100% cash
    and earns nothing in strong summers.

PAPER-UNIQUE ITEMS:
  - Two sleeves, calendar-only: no price warmup needed.
    - Signal at month-end M applies to month M+1 (held_month =
      (date.month % 12) + 1).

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
  - piardseasonality_standard_ext: BIL cash leg -> synthetic DTB3-accrued TBILL. Stress throttle 0.5 inherited from the original (Oct-10 test; same signals, DTB3 cash leg). Signals, thresholds and allocations identical to the original. Full-window 9.31%/0.7685/-28.23% (2000-08-01->2026-11-23). Overlap vs original: +0.05pp CAGR. Throttle 0.5 inherited; decomposition reproduces runner curve to 0.0 max|diff|.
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
from trading_calendar import month_end_rows

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "EWG", "EWS", "EWZ"],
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
# PIARD SEASONALITY MODE REGISTRY
# ============================================================
PIARDSEASONALITY_MODE_REGISTRY = {
    "piardseasonality_standard": {
        "tickers": {
            "sleeve1_a": "EWS",
            "sleeve1_b": "EWZ",
            "sleeve2": "EWG",
            "cash": "BIL",
        },
        "label": "Piard Annual Seasonality (AllocateSmartly, 2 sleeves)",
        "sleeve1": ["EWS", "EWZ"],  # Nov-Apr, 25%/25%; else cash
        "sleeve2": ["EWG"],  # Oct-Dec + Mar-Apr, 50%; else cash
        "citation": (
            "AllocateSmartly 'Piard's Annual Seasonality': sleeve 1 "
            "Nov-Apr 25% EWS + 25% EWZ else cash; sleeve 2 Oct-Dec & "
            "Mar-Apr 50% EWG else cash; monthly rebalance"
        ),
    },
    # _ext mode (low-drawdown extension, Nov 25 2026, batch D2): the held
    # BIL cash leg (100% May-Sep, 50% Jan-Feb/Oct) is the synthetic
    # DTB3-accrued T-bill series ("TBILL", built in run() from FRED
    # DTB3 — same construction as strategy_shu_jump.py), so the track
    # record extends to EWZ inception (2000-07-31) with no duration
    # change. Sleeves, schedule, and calendar are identical to the
    # original; only the cash leg's return series changes (DTB3 ≈ BIL +
    # ~0.13pp/yr, the fund's expense ratio — measured overlap cost in
    # the docstring). Throttle 0.5 locked in (same as the original —
    # see data/stress_throttle_map.csv).
    "piardseasonality_standard_ext": {
        "tickers": {
            "sleeve1_a": "EWS",
            "sleeve1_b": "EWZ",
            "sleeve2": "EWG",
            "cash": "TBILL",
        },
        "label": "Piard Annual Seasonality, extended (DTB3 cash)",
        "sleeve1": ["EWS", "EWZ"],
        "sleeve2": ["EWG"],
        "fred": ["DTB3"],
        "citation": (
            "AllocateSmartly 'Piard's Annual Seasonality': sleeve 1 "
            "Nov-Apr 25% EWS + 25% EWZ else cash; sleeve 2 Oct-Dec & "
            "Mar-Apr 50% EWG else cash; monthly rebalance. _ext: held "
            "cash is the DTB3-accrued synthetic T-bill series, not the "
            "BIL fund."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"PiardSeasonality": ["piardseasonality_standard", "piardseasonality_standard_ext"]}


def _monthly_last_trading_day(prices: pd.DataFrame) -> pd.DataFrame:
    """Actual last trading-day observation of each calendar month."""
    return month_end_rows(prices.sort_index().dropna(how="all"))


def _weights_for_held_month(held_month: int, has_ewz: bool, tickers: dict) -> dict:
    """Target weights active DURING calendar month `held_month` (1-12)."""
    if held_month in (11, 12):  # Nov-Dec
        w = {tickers["sleeve2"]: 0.50}
        if has_ewz:
            w[tickers["sleeve1_a"]] = 0.25
            w[tickers["sleeve1_b"]] = 0.25
        else:
            w[tickers["sleeve1_a"]] = 0.50  # A2: pre-1988 fallback
    elif held_month in (1, 2):  # Jan-Feb
        w = {tickers["cash"]: 0.50}
        if has_ewz:
            w[tickers["sleeve1_a"]] = 0.25
            w[tickers["sleeve1_b"]] = 0.25
        else:
            w[tickers["sleeve1_a"]] = 0.50
    elif held_month in (3, 4):  # Mar-Apr
        w = {tickers["sleeve2"]: 0.50}
        if has_ewz:
            w[tickers["sleeve1_a"]] = 0.25
            w[tickers["sleeve1_b"]] = 0.25
        else:
            w[tickers["sleeve1_a"]] = 0.50
    elif held_month in (5, 6, 7, 8, 9):  # May-Sep: 100% cash
        w = {tickers["cash"]: 1.00}
    else:  # Oct
        w = {tickers["sleeve2"]: 0.50, tickers["cash"]: 0.50}
    return w


# ============================================================
# PIARD SEASONALITY
# ============================================================
class PiardSeasonality(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "PiardSeasonality":
        key = mode.lower()

        if key not in PIARDSEASONALITY_MODE_REGISTRY:
            raise ValueError(f"Unknown PiardSeasonality registry mode: {mode}")

        cfg = PIARDSEASONALITY_MODE_REGISTRY[key].copy()

        return PiardSeasonality(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="piardseasonality_standard", config=None, **kwargs):
        # Pure-calendar strategy: no price-history warmup beyond the
        # common-validity trimming done in run().
        super().__init__(min_history_months=0, **kwargs)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.mode = mode
        self.required = [tickers["sleeve1_a"], tickers["sleeve2"], tickers["cash"]]
        self.optional = [tickers["sleeve1_b"]]  # A2 fallback if absent
        self._start_date = None

    def _universe(self, prices: pd.DataFrame):
        missing = [t for t in self.required if t not in prices.columns]
        if missing:
            raise ValueError(f"Missing required ticker(s): {missing}")
        has_ewz = self.config["tickers"]["sleeve1_b"] in prices.columns
        cols = list(self.required) + ([self.config["tickers"]["sleeve1_b"]] if has_ewz else [])
        return cols, has_ewz

    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        cols, has_ewz = self._universe(prices_daily)
        monthly = _monthly_last_trading_day(prices_daily[cols])

        B = pd.DataFrame(0.0, index=monthly.index, columns=cols)

        for date in monthly.index:
            # The signal computed at month-end M applies to the
            # FOLLOWING calendar month (ffill+shift(1) daily mapping).
            held_month = (date.month % 12) + 1
            w = _weights_for_held_month(held_month, has_ewz, self.config["tickers"])
            for ticker, weight in w.items():
                B.loc[date, ticker] = weight

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly PiardSeasonality weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
        return B, cols

    def run_daily_direct(
        self,
        prices_daily: pd.DataFrame,
        initial_wealth: float = 1.0,
    ) -> AlgoResult:
        monthly_weights, cols = self._compute_monthly_weights(prices_daily)

        S_clean, first_valid = self.strip_until_all_tickers_valid(prices_daily[cols])
        self._start_date = first_valid

        px = S_clean.sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        B_d = monthly_weights.reindex(combined_index).ffill().shift(1).reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=cols)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily PiardSeasonality weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        if self.config["tickers"]["cash"] == "TBILL":
            # _ext mode: the held cash leg is the synthetic DTB3-accrued
            # T-bill series, built here over the handed panel's index.
            # Originals (cash == "BIL") are untouched.
            S = S.copy()
            S["TBILL"] = _synthetic_tbill_prices(S.index, _load_dtb3())
        res = self.run_daily_direct(S)
        self._last_result = res
        return res


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    cfg = PIARDSEASONALITY_MODE_REGISTRY["piardseasonality_standard"]
    tickers = list(dict.fromkeys(cfg["tickers"].values()))

    print("\nDownloading: " + ", ".join(tickers))
    prices = yf.download(tickers, start="1995-01-01", auto_adjust=True)["Close"]
    if isinstance(prices.columns, pd.MultiIndex):
        prices.columns = prices.columns.get_level_values(-1)
    prices = prices.ffill()

    algo = PiardSeasonality.from_registry("piardseasonality_standard")
    res = algo.run(prices)

    # ---------------------------------------------------------
    # Verification: import/registry/weight-sum checks.
    # ---------------------------------------------------------
    first_active = res.B.index[res.B.abs().sum(axis=1) > 0][0]
    print(f"\nFirst active position: {first_active.date()} (sum={res.B.loc[first_active].sum():.6f})")

    # ---------------------------------------------------------
    # Schedule audit: print one full year of monthly weights and
    # confirm May-Sep is ~100% cash.
    # ---------------------------------------------------------
    monthly_w, _ = algo._compute_monthly_weights(prices)
    # Row at month-end M applies to month M+1; label accordingly.
    audit = monthly_w.copy()
    audit.index = audit.index.map(lambda d: d + pd.offsets.MonthEnd(0))
    audit_year = audit[audit.index.year == 2024].copy()
    audit_year.index = audit_year.index.map(
        lambda d: f"{(d.month % 12) + 1:02d} ({pd.Timestamp(2024, (d.month % 12) + 1, 1).strftime('%b')})"
    )
    print("\n=== Schedule audit: weight rows by HELD month (2024) ===")
    print(audit_year.round(2).to_string())

    held_months = [(d.month % 12) + 1 for d in monthly_w.index]
    may_sep = monthly_w[[m in (5, 6, 7, 8, 9) for m in held_months]]
    print(f"\nMay-Sep rows: {len(may_sep)}, avg BIL weight: {may_sep[cfg['tickers']['cash']].mean():.4f}")

    # ---------------------------------------------------------
    # Performance.
    # ---------------------------------------------------------
    rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
    rets = rets.loc[res.B.sum(axis=1).shift(1).fillna(0) > 1e-12]
    equity = (1 + rets).cumprod()
    stats = compute_stats(equity)
    print("\n=== Piard Annual Seasonality (piardseasonality_standard) ===")
    print(
        f"Window: {stats['Start']} -> {stats['End']} | "
        f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
        f"MaxDD: {stats['MaxDD']:.2%}"
    )


if __name__ == "__main__":
    main()
