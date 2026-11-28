#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RTRC Valuation Timing — Peláez (2021) Relative Total Return CAPE.

SOURCE:
  - Paper: Peláez, Rolando F. (2021), "Tactical Asset Allocation with the
    Relative Total Return CAPE", Journal of Portfolio Management 47(4),
    Multi-Asset Special Issue, 180-191. DOI: 10.3905/jpm.2021.1.206.
  - URL: https://www.pm-research.com/content/iijpormgmt/47/4/180
  - Replication status: LABELED RECONSTRUCTION. The paper is paywalled;
    the exact RTRC formula and the exact "RTRC filters" could not be
    recovered from open summaries. Reconstructed from the published
    concept, and validated against the paper's two checkable claims
    (see Validation).
  - What we implemented:
      TRCAPE_t = W_t / mean_{120m}( E_s * C_s )        (Shiller/Bunn-Shiller
      RTRC_t   = TRCAPE_t / expanding_mean(TRCAPE_t)    Total Return CAPE,
                                                       "Relative" leg)
    where W_t = total-return wealth from $1 in 1871-01 (dividends
    reinvested) and C_s = W_s / (P_s / P_1876-01) is Shiller's
    dividend-correction coefficient. Monthly RTRC cache:
    data/rtrc_cache.csv, built by data/build_rtrc_cache.py (registered in
    data/ensure_cache.py). The cache uses Shiller's published TR CAPE
    column (ie_data.xls, 1881-01 -> 2023-09) where available and our
    monthly reimplementation (corr 0.94 to Shiller's column), ratio-
    spliced, thereafter.
    Tradable filter (mode `rtrc`), evaluated at month-end with a 1-month
    publication lag (A1, same convention as strategy_equity_pct):
      RTRC > 1.5 -> 100% IEF (10y Treasury proxy)
      RTRC < 1.0 -> 100% SPY
      otherwise  -> hold previous allocation (hysteresis band)
  - Our deviations from the paper:
      * RTRC formula approximated (see above); the paper's exact
        construction is paywalled.
      * Filter thresholds (1.5/1.0) are our reading of "expensive ->
        Treasuries, cheap -> equities"; the paper's exact filters
        ("several RTRC filters") are paywalled.
      * Treasury leg is the IEF ETF (paper: 10y Treasury notes); equity
        leg is SPY (paper: S&P 500).
      * Monthly signals (paper: quarterly, 1901Q1-2019Q4).
      * Library backtest covers the ETF era (2002-07-30 -> present);
        the paper's 1901-2019 window is reproduced only as a diagnostic.
  - Validation:
      * Paper's time-series claim REPRODUCED: ADF test on our RTRC gives
        p ~= 0.01 (level-stationary) vs p ~= 0.10 for raw CAPE (unit
        root) — matching "the RTRC is indistinguishable from a level
        stationary series, whereas the CAPE appears to have a unit root."
      * Paper: +79% terminal wealth vs buy-and-hold, 1901Q1-2019Q4. Our
        1901Q1-2019Q4 diagnostic (quarterly signals, S&P TR vs 10y
        Treasury TR built from Shiller GS10, 1m lag): the primary
        1.5/1.0 hysteresis filter yields ~0.96x terminal wealth vs B&H
        (about breakeven) — directionally consistent but NOT the paper's
        +79%. Neighboring filters give 1.12x (1.6/1.0) to 3.33x
        (1.75/1.0): the signal has the paper's sign; the exact magnitude
        depends on the unrecoverable filter choice and our approximated
        Treasury total-return leg.
      * RTRC median 1.06 over 1891-2026; expensive episodes flagged:
        1929, 1987, 1999-2000, 2007 (1.45), 2019-2021 (2.0+); cheap:
        1932, 1982, 2002, 2009 (0.73). Current (2026-10): 2.16.

ALGORITHM INTUITION:
  Raw CAPE drifts upward over time as dividend payout ratios fall (part
  of why it looks like it has a unit root): a CAPE of 25 meant something
  different in 1950 than in 2020. The Total Return CAPE fixes the payout
  drift by putting total-return wealth (dividends reinvested) in the
  numerator and payout-corrected earnings in the denominator. Dividing by
  its own expanding long-run mean ("Relative") removes the remaining
  level drift, leaving a stationary valuation gauge centered near 1.0
  (ADF-verified). When stocks are very expensive relative to their own
  history (RTRC > 1.5), the strategy hides in 10-year Treasuries; when
  valuation normalizes (RTRC < 1.0), it buys back into equities. The
  hysteresis band avoids whipsaw around the boundary, and the expanding
  (all-history) mean gives the signal long valuation memory — so a
  post-bubble period like 2007 still reads as expensive, where a
  trailing-10y-relative version would not.

WHEN IT WORKS:
  Major valuation-driven bear markets where the exit precedes most of the
  decline and the re-entry catches the rebound: 1929-32 (exited Dec-1928
  in the long diagnostic), 2000-02 and 2008-09 (in Treasuries 1996-2008).
  The filter is selective — in Treasuries only ~17-22% of the time — so
  long equity compounding is mostly preserved. [1901-2019 diagnostic,
  observed]
  In the ETF era (2002-07-30 -> 2026-10-13, SPY/IEF): the rule sat in
  Treasuries from the late-1990s expensive print through early 2009, so
  it dodged the worst of the 2008 crash (+13.2% in calendar 2008 vs SPY
  -37%) and re-entered equities for +26.4% in 2009; it then held equities
  2009-2016 before rotating back to Treasuries in Jan-2017, where it
  remains (RTRC 2.16 as of 2026-10). Full window: 6.81% CAGR / 0.58
  Sharpe / -27.13% MaxDD vs SPY buy-and-hold 11.28% / 0.60 / -55.19%.
  [library backtest, observed 2026-10-14 — see data/rtrc_validation.csv;
  figures move with data revisions]

WHEN IT DOESN'T:
  Secular bull markets that run "expensive" for years: the filter sat in
  Treasuries 1995/1996-2008, missing the 1995-2000 melt-up and the
  2003-2007 bull market; in the ETF era it sat in Treasuries Jan-2017 ->
  present (RTRC 2.16 as of 2026-10), missing the 2017-2021 equity bull
  (~+18%/yr) — the classic valuation-timer's tracking-error pain, and
  the reason the ETF-era CAGR (6.81%) trails buy-and-hold (11.28%).
  [observed]
  Fast V-shaped crashes (1987, 2020): a monthly valuation signal cannot
  react in time. [mechanism]
  2022: both legs fell (stocks and bonds); hiding in IEF (-14.7% in 2022)
  was only a partial hedge — valuation timing cannot hedge a joint
  stock/bond selloff. [library backtest, observed]

PAPER-UNIQUE ITEMS:
  - RTRC itself: to our knowledge the only TAA signal in the library
    built on Shiller/Bunn-Shiller Total Return CAPE relativized to its
    own expanding history (cf. strategy_capevalue.py = Faber country
    value; strategy_equity_pct.py = raw CAPE timing — both use price
    CAPE).
  - Level-stationarity as a design criterion, ADF-verified (p ~= 0.01
    vs CAPE p ~= 0.10) — reproduces the paper's time-series claim.
  - Expanding (all-history) mean for the "Relative" leg rather than a
    trailing window: long valuation memory.
  - Hysteresis band (1.5/1.0) instead of a single threshold: 2-4
    round-trips per century in the diagnostic.
  - 1-month publication lag on the RTRC signal (A1, same as
    strategy_equity_pct).
  - Trading-day month grid (data hygiene, fixed 2026-10-13): month-ends
    are the last TRADING day (taa_prices.csv carries weekend rows, and
    groupby(...).tail(1) on the unfiltered panel stamped 42/562
    month-ends on weekends; those rows were silently dropped by
    B_m.reindex(px.index), delaying any switch decided in a
    weekend-ending month by ~4 weeks via ffill). The signal itself is
    still built on the calendar grid (cache-indexed) and mapped per
    calendar month, so the 1-month publication lag is exact — verified
    decision-identical to the old grid on all 292 overlapping months.

DRAWDOWN ANATOMY (ETF-era library backtest, 2002-07-31 -> 2026-10-13,
SPY/IEF, observed 2026-10-14 — see data/rtrc_validation.csv):
  - Episode: 2008 GFC (+13.2% calendar year vs SPY -37.0%). RTRC had read
    expensive since the late 1990s, so the strategy was in IEF going into
    the crash and sidestepped the worst of SPY's -55% drawdown; it
    re-entered equities when RTRC fell below 1.0 in early 2009 and made
    +26.4% that year — but re-entered just before the March-2009 bottom,
    so the strategy's own MaxDD (-27.13%) troughs on 2009-03-09.
    Cause: valuation exit years before the crash; slightly early
    re-entry.
    Lesson: the signal's value is in avoiding the big one, not in
    precision timing — but multi-year early exits are the price.
  - Episode: 2017-2021 opportunity-cost drawdown (relative, not absolute).
    RTRC crossed 1.5 in late 2016, rotating the rule to Treasuries in
    Jan-2017, where it remains (RTRC 2.16 as of 2026-10); it missed the
    2017-2021 equity bull market (~+18%/yr for SPY) and printed +10.0% in
    2020 (in Treasuries through the COVID crash) and -15.2% in 2022.
    Cause/mechanism: slow valuation signal parked at "expensive" through
    a momentum-driven bull market; hysteresis never triggered a re-entry
    (RTRC never fell below 1.0).
    Lesson: RTRC timing is a cycle play, not a decade play — size it as a
    tactical overlay, never the whole book.
  - Episode: 2022-2023 rate shock. In IEF (-14.7% in 2022); the "safe"
    leg offered no refuge as rates spiked.
    Cause: the rule only chooses BETWEEN stocks and bonds; it cannot go
    to cash, so a duration shock is unhedgeable inside the rule.
    Lesson: pair with a cash/duration overlay if 2022-type regimes are a
    concern.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "rtrc")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/rtrc_validation.csv (written by __main__)
  - Signal cache: data/rtrc_cache.csv (builder: data/build_rtrc_cache.py)
  - Plots: plots/ (dashboard PNGs)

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

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
# Build (or reuse) the monthly RTRC cache at import.
RTRC_CSV = ensure_cache("rtrc_cache.csv")

# Per-algorithm ticker roles.
_TICKERS = {
    "equity": "SPY",  # risk-on asset (paper: S&P 500)
    "treasury": "IEF",  # 7-10y Treasury ETF (paper: 10y Treasury notes)
}

# Tradable filter (labeled approximation R1 of the paper's "RTRC filters").
RTRC_ENTRY = 1.5  # RTRC above -> expensive -> 100% Treasuries
RTRC_EXIT = 1.0  # RTRC below -> cheap -> 100% equities
# else: hold previous allocation (hysteresis).

# Explicit data sources (§8.10): only yahoo/fmp names reach the price
# loader. RTRC is a COMPUTED series, not a Yahoo ticker — it is read
# from rtrc_cache.csv; only the tradable legs (SPY/IEF) are declared.
DATA_SOURCES = {
    "yahoo": ["IEF", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["rtrc_cache.csv", "taa_prices.csv"],
}


# ============================================================
# RTRC VALUATION TIMING MODE REGISTRY
# ============================================================
RTRC_MODE_REGISTRY = {
    "rtrc": {
        "tickers": _TICKERS,
        "label": "RTRC valuation timing: RTRC>1.5 -> IEF, RTRC<1.0 -> SPY",
        "entry": RTRC_ENTRY,
        "exit": RTRC_EXIT,
        "citation": (
            "Peláez (2021): tactically shift S&P 500 <-> 10y "
            "Treasuries on the Relative Total Return CAPE. "
            "Labeled reconstruction — paper paywalled; RTRC "
            "construction and filter thresholds approximated."
        ),
    },
}

MODE_REGISTRY = RTRC_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"RTRCTiming": ["rtrc"]}


class RTRCTiming(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "RTRCTiming":
        key = mode.lower()
        if key not in RTRC_MODE_REGISTRY:
            raise ValueError(f"Unknown RTRCTiming mode: {mode}")
        cfg = RTRC_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return RTRCTiming(
            tickers=tickers,
            mode=key,
            entry=kwargs.pop("entry", cfg["entry"]),
            exit=kwargs.pop("exit", cfg["exit"]),
            **kwargs,
        )

    def __init__(self, tickers, mode="rtrc", entry=RTRC_ENTRY, exit=RTRC_EXIT, **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.entry = entry
        self.exit = exit
        self.equity = self.tickers["equity"]
        self.treasury = self.tickers["treasury"]
        self.investable = []

    def _load_signal(self):
        rtrc = pd.read_csv(RTRC_CSV, index_col=0, parse_dates=True)["RTRC"]
        rtrc = rtrc[~rtrc.index.duplicated(keep="last")].sort_index()
        # Drop any partial current-month row: no signal may read a month
        # that has not finished.
        first_of_this_month = pd.Timestamp.today().normalize().replace(day=1)
        rtrc = rtrc[rtrc.index < first_of_this_month]
        return rtrc

    def _load_prices(self):
        px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True).astype(float)
        px = px.sort_index()
        needed = [self.equity, self.treasury]
        missing = [t for t in needed if t not in px.columns]
        if missing:
            raise ValueError(f"taa_prices.csv missing: {missing}")
        return px

    def _compute_monthly_weights(self, px_daily):
        rtrc = self._load_signal()
        # Trading-day filter FIRST: taa_prices.csv carries weekend rows (NaN
        # for our tickers), so groupby(...).tail(1) on the unfiltered panel
        # stamps 42/562 month-ends on weekends. run_daily_direct drops those
        # weekend rows from px (notna() filter), so B_m.reindex(px.index)
        # silently dropped the weekend-stamped decision rows and ffill
        # carried the PREVIOUS month's allocation an extra month (~4-week
        # delay on any switch decided in a weekend-ending month).
        # (Fixed 2026-10-13.)
        px_td = px_daily[px_daily[[self.equity, self.treasury]].notna().all(axis=1)]
        months = px_td.groupby(px_td.index.to_period("M")).tail(1).index  # last TRADING day
        cols = sorted({self.equity, self.treasury})
        B = pd.DataFrame(0.0, index=months, columns=cols)
        self.investable = cols

        # 1-month publication lag: signal at end of m uses RTRC of m-1
        # (A1, same convention as strategy_equity_pct).
        # The RTRC cache is calendar-month-end indexed, so the lag is built
        # on the calendar grid FIRST (bit-identical to the old
        # reindex(months).ffill().shift(1) per calendar month), then stamped
        # onto the trading-day month-ends. A naive
        # rtrc.reindex(months).ffill().shift(1) on trading-day months would
        # ffill the calendar value onto the Friday row and then shift one
        # position too far -- a 2-month lag (e.g. the Jan-2017 defensive
        # switch, RTRC(Dec-2016)=1.516>1.5, would slip to Feb-2017).
        months_cal = px_daily.groupby(px_daily.index.to_period("M")).tail(1).index
        sig_cal = rtrc.reindex(months_cal).ffill().shift(1)
        sig_by_cal = pd.Series(sig_cal.values, index=months_cal.to_period("M"))
        sig = pd.Series(sig_by_cal.reindex(months.to_period("M")).values, index=months)

        first_valid = sig.dropna().index.min()
        if pd.isna(first_valid):
            return B

        # Hysteresis: expensive -> Treasuries, cheap -> equities, else hold.
        # Initial position: 100% equities (the paper's B&H baseline).
        state = 0.0  # 0 = equities, 1 = treasuries
        for rdate in months:
            if rdate < first_valid:
                continue
            v = sig.loc[rdate]
            if not np.isfinite(v):
                continue
            if v > self.entry:
                state = 1.0
            elif v < self.exit:
                state = 0.0
            if state >= 0.5:
                B.loc[rdate, self.treasury] = 1.0
            else:
                B.loc[rdate, self.equity] = 1.0

        # Trim pre-history: no weights before first valid signal
        active = B.sum(axis=1) > 1e-12
        if not active.any():
            return B
        first_r = B.index[active][0]
        B = B.loc[first_r:].reindex(months).ffill().fillna(0.0)

        sums = B.sum(axis=1)
        bad = active & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"RTRCTiming weights do not sum to 1.0. First bad: {B.index[bad][0]}")
        return B

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily if prices_daily is not None else self._load_prices()
        B_m = self._compute_monthly_weights(px)
        keep = [c for c in self.investable if c in px.columns]
        # Tradable start: first day ALL legs have prices (SPY 1993, IEF 2002).
        px = px.loc[px[keep].notna().all(axis=1)].sort_index()
        first_w = B_m[B_m.sum(axis=1) > 1e-12].index.min()
        start = max(first_w, px.index.min())
        px = px.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        X_d, B_m = X_d[keep], B_m[keep]
        # Convention A: B_d[t] = weights decided at close t (no lookahead);
        # the runner's B.shift(1) applies the one-day execution lag.
        B_d = B_m.reindex(px.index).ffill().fillna(0.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    for mode in RTRC_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = RTRCTiming.from_registry(mode)
            res = algo.run(None)
            s = compute_stats((1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod())
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  "
                f"({s['Start']} -> {s['End']})"
            )
            w = res.B.shift(1).fillna(0.0)
            in_tsy = float((w[algo.treasury] > 0.5).mean())
            n_switch = int((w[algo.treasury].diff().abs() > 0.5).sum() // 2)
            print(f"  in Treasuries {in_tsy:.1%} of days, {n_switch} round-trips")
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "in_treasuries": in_tsy,
                    "roundtrips": n_switch,
                    "start": str(s["Start"]),
                    "end": str(s["End"]),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "error": str(e)})
    out_path = os.path.join(DATA, "rtrc_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
