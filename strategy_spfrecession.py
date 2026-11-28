#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Oct  9 2026

@author: maulin

SPF RECESSION PROBABILITY — AllocateSmartly test of Sun's survey-based
recession-indicator strategy (SSRN "Navigating Economic Downturns:
Insights from Survey-Based Recession Indicators")
----------------------------------------------------------------------------
Trades entirely on quarterly Survey of Professional Forecasters (SPF) data.
Signals update only at the close on the last trading day of months 2, 5, 8
and 11; positions are held between updates.

Rules (AllocateSmartly's public specification — FULLY SPECIFIED):
  1. SPF results are assumed released in the 2nd month of each quarter
     (Q1 by end of Feb, Q2 by end of May, Q3 by end of Aug, Q4 by end of
     Nov).
  2. At the close on the last trading day of months 2, 5, 8 and 11:
     - risk_on = avg(RECESS2, RECESS3, RECESS4) this quarter
                <= avg(RECESS3, RECESS4, RECESS5) last quarter.
       (This quarter's recession expectations for the next 1-3 quarters
       vs last quarter's expectations for those same 3 quarters.)
     - If risk_on: hold 60% SPY / 40% Treasuries-or-cash;
       else: hold 100% Treasuries-or-cash.
  3. Treasuries-or-cash leg ("bond leg"):
     - From Q1 1992: avg(TBOND3, TBOND4, TBOND5) this quarter
       <= avg(TBOND4, TBOND5, TBOND6) last quarter -> IEF, else cash.
     - From Q3 1981 to Q4 1991: same comparison on TBILL fields.
     - Before Q3 1981: always IEF.
  4. All positions executed at the close on the last trading day of the
     month; rebalance monthly even with no position change.

CITATIONS:
  - AllocateSmartly, "Navigating Economic Downturns with Survey-Based
    Recession Indicators":
    https://allocatesmartly.com/navigating-economic-downturns-with-survey-based-recession-indicators/
    (reinterpretation of Yulong Sun's SSRN paper; the TBOND/TBILL bond
    leg is AllocateSmartly's own addition)
  - Survey of Professional Forecasters, Federal Reserve Bank of
    Philadelphia:
    https://www.philadelphiafed.org/surveys-and-data/real-time-data-research/survey-of-professional-forecasters
  - SPF mean probability fields (RECESS2..5): "Probability Variables"
    workbook (prob.xlsx):
    https://www.philadelphiafed.org/surveys-and-data/real-time-data-research/probability-variables
  - SPF mean 10Y/3M Treasury expectations (TBOND3..6, TBILL3..6): "Mean
    Forecast Data for Levels" workbook (meanLevel.xlsx):
    https://www.philadelphiafed.org/surveys-and-data/real-time-data-research/mean-forecasts

NOTES:
  - Month-end signals apply to the following month (no lookahead); this
    is identical to AllocateSmartly's "executed at the close on the last
    trading day of the month".
  - SPF inputs are bundled in data/spf_recession_tbond.csv (1968Q4 to
    2026Q3, built from the two Philly Fed workbooks above). Refresh by
    re-downloading prob.xlsx and meanLevel.xlsx and rebuilding the CSV
    (YEAR, QUARTER, RECESS2..5, TBOND3..6, TBILL3..6); the strategy reads
    the bundled file, never the network.
  - Signals hold between quarterly updates; if a quarterly comparison
    cannot be computed (missing SPF fields), the previous signal is
    held.
  - No weights are emitted before the first computable quarterly signal.
  - AllocateSmartly's results are net of transaction costs; this
    implementation is gross (signal cadence is quarterly, so the
    difference is negligible).
  - AllocateSmartly charts results from 1970 to 05/2025 (strategy chart
    only; no tabular CAGR/Sharpe published).

ASSUMPTIONS (flagged):
  - A1: SPF MEAN responses are used throughout. The article names the
    fields but not mean vs median; mean is the Philly Fed's headline
    series for these files.
  - A2: In the Q3 1981-Q4 1991 TBILL era, the bond-leg comparison uses
    TBILL3..5 vs lagged TBILL4..6 (same horizon structure as the TBOND
    rule; the article only says "TBILL survey results were used").
  - A3: "Cash" = BIL (1-3 month T-bill ETF), the library's standard cash
    proxy.
  - A4: Missing quarterly comparisons (RECESS5 absent in 1969Q1, 1969Q3,
    1970Q1, 1974Q3) hold the previous signal; no lookahead fill.
  - A5: The pre-Q3-1981 "always IEF" rule also seeds the initial bond-leg
    state, so the first TBILL/TBOND comparisons transition from IEF.
  - A6: The framework applies target weights to daily returns (continuous
    rebalancing); AllocateSmartly rebalances monthly. Immaterial at
    quarterly signal cadence.
  - A7: Weight history starts at the first computable signal (end of Feb
    1969); AllocateSmartly's chart starts 1970.
SOURCE:
  - Paper/site: AllocateSmartly reinterpretation of Sun (SSRN) SPF
      recession indicator; data: Philly Fed Survey of Professional
      Forecasters
    - Status: verified replication (rules)
    - What we implemented: quarterly avg(RECESS2..4) vs lagged
      avg(RECESS3..5); risk-on = 60% SPY / 40% bond leg, else 100% bond
      leg; bond leg = IEF iff avg(TBOND3..5) <= lagged avg(TBOND4..6)
      (TBILL 1981Q3-1991Q4, always IEF before).
    - Our deviations: none material.
    - Validation: see WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  Survey-based cycle timing: professional forecasters' recession
    odds lead the market. Risk-on 60/40 when recession odds fall, full
    bond leg when they rise; the bond leg itself is timed by rate
    expectations.

WHEN IT WORKS:
  Clean cycle turns where survey expectations lead markets.

WHEN IT DOESN'T:
  False positives (surveys panic early); the IEF-vs-BIL bond-leg
    call can mistime duration (2022-style).

PAPER-UNIQUE ITEMS:
  - SPF survey assumed released in month 2 of each quarter
      (SIGNAL_QUARTER map).
    - SPF data is point-in-time survey data (not revised).
    - Bond-leg rule with the 1981Q3-1991Q4 TBILL exception.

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
  - spf_recession_ext: BIL cash leg -> synthetic DTB3-accrued TBILL. Stress throttle 0.5 inherited from the original (Oct-10 test; same signals, DTB3 cash leg). Signals, thresholds and allocations identical to the original. Full-window 6.38%/0.9367/-12.79% (2002-09-02->2026-11-23). Overlap vs original: +0.05pp CAGR. Throttle 0.5 inherited; decomposition reproduces runner curve to 0.0 max|diff|.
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

# ============================================================
# SPF RECESSION MODE REGISTRY
# ============================================================
SPF_MODE_REGISTRY = {
    "spf_recession": {
        "tickers": {"equity": "SPY", "bond": "IEF", "cash": "BIL"},
        "label": "SPF Recession Probability (AllocateSmartly)",
        "citation": (
            "AllocateSmartly reinterpretation of Sun (SSRN) SPF recession "
            "indicator: quarterly avg(RECESS2..4) vs lagged avg(RECESS3..5); "
            "risk-on = 60% SPY / 40% bond leg, else 100% bond leg; bond leg "
            "= IEF iff avg(TBOND3..5) <= lagged avg(TBOND4..6) (TBILL "
            "1981Q3-1991Q4, always IEF before), else BIL cash"
        ),
    },
    # _ext mode (low-drawdown extension, Nov 25 2026, batch D2): the held
    # BIL cash leg (bond leg when rate expectations rise; 100% of the
    # portfolio when risk-off AND the bond leg is cash) is the synthetic
    # DTB3-accrued T-bill series ("TBILL", built in run() from FRED
    # DTB3 — same construction as strategy_shu_jump.py), so the track
    # record extends to IEF inception (2002-07-30; first computable
    # signal Aug 2002, graded window from 2002-09-01) with no duration
    # change. SPF signals, the 60/40 split, and the bond-leg rule are
    # identical to the original; only the cash leg's return series
    # changes (DTB3 ≈ BIL + ~0.13pp/yr, the fund's expense ratio —
    # measured overlap cost in the docstring). Throttle 0.5 locked in
    # (same as the original — see data/stress_throttle_map.csv).
    "spf_recession_ext": {
        "tickers": {"equity": "SPY", "bond": "IEF", "cash": "TBILL"},
        "label": "SPF Recession Probability, extended (DTB3 cash)",
        "fred": ["DTB3"],
        "citation": (
            "AllocateSmartly reinterpretation of Sun (SSRN) SPF recession "
            "indicator: quarterly avg(RECESS2..4) vs lagged avg(RECESS3..5); "
            "risk-on = 60% SPY / 40% bond leg, else 100% bond leg; bond leg "
            "= IEF iff avg(TBOND3..5) <= lagged avg(TBOND4..6) (TBILL "
            "1981Q3-1991Q4, always IEF before), else TBILL cash. _ext: held "
            "cash is the DTB3-accrued synthetic T-bill series, not the BIL fund."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"SPFRecession": ["spf_recession", "spf_recession_ext"]}

# Signal months -> SPF quarter (AS: survey assumed released in month 2 of
# each quarter).
SIGNAL_QUARTER = {2: 1, 5: 2, 8: 3, 11: 4}


# Explicit data sources (§8.10): only yahoo/fmp names reach the price
# loader. The SPF recession signal is a survey-based CSV
# (spf_recession_tbond.csv), not a FRED series.
DATA_SOURCES = {
    "yahoo": ["BIL", "IEF", "SPY"],
    "fmp": [],
    "fred": ["DTB3"],
    "parquet": [],
    "csv": ["spf_recession_tbond.csv"],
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
# SPF RECESSION PROBABILITY
# ============================================================
class SPFRecession(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def _load_spf_frame():
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "spf_recession_tbond.csv")
        df = pd.read_csv(path)
        df = df.sort_values(["YEAR", "QUARTER"]).reset_index(drop=True)
        df["YEAR"] = df["YEAR"].astype(int)
        df["QUARTER"] = df["QUARTER"].astype(int)
        return df.set_index(["YEAR", "QUARTER"])

    @staticmethod
    def from_registry(mode: str, spf_frame=None, **kwargs) -> "SPFRecession":
        key = mode.lower()

        if key not in SPF_MODE_REGISTRY:
            raise ValueError(f"Unknown SPF registry mode: {mode}")

        cfg = SPF_MODE_REGISTRY[key].copy()

        if spf_frame is None:
            try:
                spf_frame = SPFRecession._load_spf_frame()
            except Exception as e:
                raise ValueError(f"SPF Recession needs SPF data: {e}") from e

        return SPFRecession(
            mode=key,
            config=cfg,
            spf_frame=spf_frame,
            **kwargs,
        )

    def __init__(self, mode="spf_recession", spf_frame=None, config=None, **kwargs):
        super().__init__(min_history_months=1, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.equity = tickers["equity"]
        self.bond = tickers["bond"]
        self.cash = tickers["cash"]
        self.mode = mode
        self.spf = spf_frame

        self.all_assets = [self.equity, self.bond, self.cash]
        self.investable = list(self.all_assets)
        self._start_date = None
        self._last_signal_month = None

    # --------------------------------------------------------
    # HELPERS
    # --------------------------------------------------------
    @staticmethod
    def _prev_quarter(year: int, quarter: int):
        return (year - 1, 4) if quarter == 1 else (year, quarter - 1)

    def _qavg(self, year, quarter, fields):
        """Mean of SPF fields for a survey quarter; nan if any missing."""
        try:
            row = self.spf.loc[(year, quarter), fields]
        except KeyError:
            return np.nan
        vals = pd.to_numeric(row, errors="coerce").to_numpy(dtype=float)
        if np.isnan(vals).any():
            return np.nan
        return float(vals.mean())

    def _risk_signal(self, year: int, quarter: int):
        """True=risk-on, False=risk-off, None=not computable."""
        cur = self._qavg(year, quarter, ["RECESS2", "RECESS3", "RECESS4"])
        py, pq = self._prev_quarter(year, quarter)
        prev = self._qavg(py, pq, ["RECESS3", "RECESS4", "RECESS5"])
        if np.isnan(cur) or np.isnan(prev):
            return None
        return cur <= prev

    def _bond_signal(self, year: int, quarter: int):
        """True=hold IEF, False=hold cash, None=not computable (hold prior)."""
        if (year, quarter) >= (1992, 1):
            prefix = "TBOND"
        elif (year, quarter) >= (1981, 3):
            prefix = "TBILL"  # (A2)
        else:
            return True  # pre-Q3-1981: always Treasuries
        cur = self._qavg(year, quarter, [f"{prefix}3", f"{prefix}4", f"{prefix}5"])
        py, pq = self._prev_quarter(year, quarter)
        prev = self._qavg(py, pq, [f"{prefix}4", f"{prefix}5", f"{prefix}6"])
        if np.isnan(cur) or np.isnan(prev):
            return None
        return cur <= prev

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.all_assets if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        if self.spf is None:
            raise ValueError("SPF Recession missing SPF data")

        px = prices_daily[self.all_assets]
        prices_m = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1)

        for date in prices_m.index:
            ts = pd.Timestamp(date)
            if ts.month not in SIGNAL_QUARTER:
                continue
            q = SIGNAL_QUARTER[ts.month]
            if self._risk_signal(ts.year, q) is not None:
                # Signal at month-end T applies to month T+1.
                return (ts + pd.offsets.MonthBegin(1)).normalize()
        raise ValueError("No computable SPF quarterly signal in price window.")

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.all_assets]
        prices_m = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        risk_on = None
        bond_ief = True  # (A5) pre-Q3-1981 rule seeds the bond-leg state
        last_signal_month = None

        for date in prices_m.index:
            ts = pd.Timestamp(date)
            if ts.month in SIGNAL_QUARTER:
                q = SIGNAL_QUARTER[ts.month]
                r = self._risk_signal(ts.year, q)
                if r is not None:
                    risk_on = r
                    last_signal_month = ts  # (A4) hold prior if None
                b = self._bond_signal(ts.year, q)
                if b is not None:
                    bond_ief = b
            if risk_on is None:
                continue  # warmup: no signal yet, no weights (never zero-fill)

            bond_ticker = self.bond if bond_ief else self.cash
            row = pd.Series(0.0, index=self.investable)
            if risk_on:
                row[self.equity] = 0.6
                row[bond_ticker] = 0.4
            else:
                row[bond_ticker] = 1.0
            B.loc[date] = row

        self._last_signal_month = last_signal_month
        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:

        monthly_weights = self._compute_monthly_weights(prices_daily)

        sig_nonzero = monthly_weights.sum(axis=1) > 1e-12
        if not sig_nonzero.any():
            raise ValueError("SPF Recession produced no valid monthly signals.")

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        # Trailing stale-data guard: the last quarterly signal holds through
        # the end of its 3rd holding month; do not ffill past that.
        if self._last_signal_month is not None:
            valid_end = self._last_signal_month + pd.offsets.MonthEnd(3)
        else:
            valid_end = prices_daily.index[-1]

        px = prices_daily[self.investable].loc[start_date:valid_end].sort_index()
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
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-6)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily SPF Recession weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        if self.cash == "TBILL":
            # _ext mode: the held cash leg is the synthetic DTB3-accrued
            # T-bill series, built here over the handed panel's index.
            # Select equity+bond first, so run()'s strip below cannot
            # re-bind the mode to the BIL fund's 2007 inception.
            # Originals (cash == "BIL") are untouched.
            S = S[[self.equity, self.bond]].copy()
            S[self.cash] = _synthetic_tbill_prices(S.index, _load_dtb3())
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    for mode in SPF_MODE_REGISTRY:
        cfg = SPF_MODE_REGISTRY[mode]
        tk = cfg["tickers"]
        universe = [tk["equity"], tk["bond"], tk["cash"]]

        print(f"\n>>> Running: {mode}")
        prices = yf.download(universe, start="2005-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = SPFRecession.from_registry(mode)
        res = algo.run(prices)

        active = res.B.sum(axis=1) > 1e-12
        first_active = active[active].index[0]
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | Vol: {stats['Vol']:.2%}"
        )
        w = res.B.loc[first_active:]
        eq = tk["equity"]
        print(
            f"Avg {eq} weight: {w[eq].mean():.1%} | "
            f"time risk-on: {(w[eq] > 0).mean():.1%} | "
            f"avg bond-leg IEF share of non-equity: "
            f"{(w[tk['bond']] / w[[tk['bond'], tk['cash']]].sum(axis=1).replace(0, np.nan)).mean():.1%}"
        )


if __name__ == "__main__":
    main()
