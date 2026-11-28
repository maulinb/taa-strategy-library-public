#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Ariel (1990) pre-holiday effect.

SOURCE:
  - Paper: Ariel, R. A. (1990). "High Stock Returns before Holidays:
    Existence and Evidence on Possible Causes." Journal of Finance
    45(5), 1611-1626.
  - URL: https://doi.org/10.1111/j.1540-6261.1990.tb03731.x
  - Status: RULE REPLICATION on a different sample. Ariel's rule is
    the trading day before a market holiday; he tests NYSE value- and
    equal-weighted indices 1963-1982, we test SPY 1993-2026. The
    comparison is directional (are pre-holiday means a multiple of
    normal days, as Ariel found?).
  - What we implemented:
      prehol_spy       - hold SPY during pre-holiday trading days,
                         cash (French daily RF) otherwise.
      prehol_spy_zero  - same, uninvested (0) outside pre-holidays:
                         isolates the window's return contribution.
  - Our deviations: (1) SPY 1993+ vs Ariel's NYSE indices 1963-1982.
    (2) Scheduled NYSE holidays from data/nyse_scheduled_holidays.csv
    (364 dates 1990-2030; one-off closures like 9/11/2001 and Hurricane
    Sandy excluded -- Ariel's effect is about scheduled holidays).
    (3) Long/flat tradable version; the paper reports day-class means.
  - Validation: Ariel's headline -- mean pre-holiday return 0.365% on
    the value-weighted index vs 0.026% on other days (ratio > 14:1),
    1963-1982; pre-holidays account for ~1/3 of the annual return.
    Lakonishok & Smidt (1988) on the 90-year DJIA: 0.219% vs 0.0094%
    (ratio > 23:1); 51% of DJIA capital gains on ~10 pre-holidays/year.
    We report the same pre- vs normal-day statistics on SPY 1993-2026.

ALGORITHM INTUITION:
  The oldest calendar anomaly in the book: investors' reluctance to
  carry short positions (or eagerness to be long) into a market closure
  bids up prices on the day before the holiday. The effect is a pure
  time-rental -- hold the market for the ~9 pre-holiday days a year and
  sit in cash for the other 243.

WHEN IT WORKS:
  When the behavioral bid into holidays persists -- it has been one of
  the more durable calendar effects in the literature (still detected
  in international markets into the 2000s). Time-out-of-market also
  mechanically cuts crash exposure: invested ~3.6% of days, the GFC
  and 2020 barely register.

WHEN IT DOESN'T:
  Raging bull markets: harvesting ~9 days a year while missing 243
  means trailing buy-and-hold by roughly the full equity premium. The
  strategy's CAGR is essentially "9 days of drift + T-bill carry" --
  a low-volatility return stream, not a wealth compounder. If the
  effect were ever arbitraged away, the strategy collapses to T-bills.

PAPER-UNIQUE ITEMS:
  - Pre-holiday = the last trading day before a scheduled NYSE holiday
    (data/nyse_scheduled_holidays.csv). No lookahead: the holiday
    calendar is known years in advance; the position for pre-holiday
    day T is set at close T-1.
  - Special one-off closures (9/11/2001, Sandy 2012, national days of
    mourning) are excluded from the holiday list -- the anomaly is
    about scheduled holidays, and surprise closures have no
    pre-holiday trading day by construction.
  - What distinguishes this file: the ONLY library file trading the
    pre-holiday effect (strategy_turnmonth.py covers turn-of-month;
    strategy_sellinmay.py covers Halloween; neither is pre-holiday).

DRAWDOWN ANATOMY (observed, 1993-2026):
  - Episode 1 (prehol_spy): peak 2015-04-02, trough 2016-01-15, -5.08%,
    recovered 2018-05-02. Cause: a run of weak pre-holidays around the
    2015-2016 growth scare (including negative Christmas/New Year
    pre-holidays). Mechanism: with only ~9 event days a year, a few
    negative prints dominate the year. [observed]
  - Episode 2 (prehol_spy_zero): peak 2000-12-22, trough 2002-05-24,
    -7.86%, recovered 2007-08-31. Cause: dot-com-era pre-holidays
    skewed negative; without the T-bill carry the bleed lasted years.
    [observed]
  Lesson: the anomaly harvest is a low-volatility return stream, not
  a compounder -- prehol_spy_zero earned 0.88% CAGR over 33 years.
  The strategy's value (if any) is as a diversifier sleeve, and the
  attenuated 2.3:1 ratio says even that is thin.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for
    strategy_preholiday.py -- has our result vs the source's claimed
    result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window; after next full run)
  - Strategy-specific: run `python3 strategy_preholiday.py` (prints
    pre- vs normal-day diagnostics vs Ariel's 0.365%/0.026%)
  - Holiday dates: data/nyse_scheduled_holidays.csv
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

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult
from taa_common.loaders import spy_with_rf

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["french_rf_daily.parquet"],
    "csv": ["nyse_scheduled_holidays.csv", "taa_prices.csv"],
}

# Paths come from ensure_cache(...) so TAA_DATA_DIR / offline sync is honored.


CASH_ANN = "RF"


# ============================================================
# MODE REGISTRY
# ============================================================
PREHOLIDAY_MODE_REGISTRY = {
    "prehol_spy": {
        "label": "Pre-holiday: hold SPY on pre-holiday trading days, cash (RF) otherwise",
        "citation": "Ariel (1990), JF: pre-holiday mean 0.365% vs 0.026% normal days (value-weighted, 1963-1982).",
        "cash_mode": "rf",
        "tickers": {"risky": "SPY", "cash": CASH_ANN},
    },
    "prehol_spy_zero": {
        "label": "Pre-holiday: hold SPY on pre-holiday days, uninvested "
        "(0) otherwise -- isolates the window's contribution",
        "citation": "Ablation: window return without the T-bill carry.",
        "cash_mode": "zero",
        "tickers": {"risky": "SPY", "cash": None},
    },
}


# ============================================================
# DATA
# ============================================================
_px_cache = {}


def _load_prices():
    if "px" in _px_cache:
        return _px_cache["px"]
    px = spy_with_rf(ensure_cache("taa_prices.csv"), ensure_cache("french_rf_daily.parquet"), CASH_ANN)
    _px_cache["px"] = px
    return px


def _load_holidays():
    return pd.DatetimeIndex(
        pd.read_csv(ensure_cache("nyse_scheduled_holidays.csv"), parse_dates=["date"])["date"].values
    )


def _prehol_mask(dates):
    """Boolean mask: True on trading days immediately before a holiday.

    The pre-holiday day T is known at close T-1 (the calendar is fixed
    years ahead) -- no lookahead.
    """
    hols = _load_holidays()
    dates = pd.DatetimeIndex(dates)
    # pre-holiday = trading day whose NEXT trading day is a holiday.
    # Since holidays are non-trading days, this is: the trading day
    # immediately preceding each holiday in calendar terms.
    prehol = pd.Series(False, index=dates)
    for h in hols:
        # last trading day strictly before the holiday
        prev = dates[dates < h]
        if len(prev):
            prehol.loc[prev[-1]] = True
    return prehol


# ============================================================
# STRATEGY
# ============================================================
class PreHoliday(Algo):
    """Ariel (1990) pre-holiday effect on SPY."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "PreHoliday":
        key = mode.lower()
        if key not in PREHOLIDAY_MODE_REGISTRY:
            raise ValueError(f"Unknown PreHoliday mode: {mode}")
        cfg = PREHOLIDAY_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        return PreHoliday(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(self, mode="prehol_spy", tickers=None, cash_mode="rf", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = dict(tickers) if tickers else {}
        self.risky = self.tickers.get("risky", "SPY")
        self.cash = self.tickers.get("cash", CASH_ANN)
        self.cash_mode = cash_mode

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily[[self.risky]].dropna()
        close = px[self.risky]
        hold = _prehol_mask(close.index)
        # Convention A (library standard): B[t] is the target decided at
        # close t; the runner holds it from t+1 via B.shift(1). The
        # holiday calendar is known years ahead, so the decision to hold
        # during pre-holiday day T is encoded at close T-1 (mask shifted
        # back one). Marking the holding days directly would make the
        # runner hold T+1 and miss the pre-holiday window.
        dec = hold.shift(-1, fill_value=False)
        X_d = pd.DataFrame(index=close.index)
        X_d[self.risky] = close.pct_change(fill_method=None).add(1.0).fillna(1.0)
        cols = [self.risky]
        if self.cash_mode == "rf":
            # Prefer the supplied panel's RF column; fall back to disk.
            if CASH_ANN in prices_daily.columns:
                rf = prices_daily[CASH_ANN].reindex(close.index).fillna(0.0)
            else:
                rf = _load_prices()[CASH_ANN].reindex(close.index).fillna(0.0)
            X_d[self.cash] = 1.0 + rf
            cols.append(self.cash)
        B = pd.DataFrame(0.0, index=close.index, columns=cols)
        B[self.risky] = dec.values.astype(float)
        if self.cash_mode == "rf":
            B[self.cash] = 1.0 - dec.values.astype(float)
        B = B.astype(float)  # bool weights poison AlgoResult's row sums
        res = AlgoResult(X_d, B, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.event_frac = float(hold.mean())
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(_load_prices())


def _diagnostics():
    """Ariel's test: pre-holiday vs normal-day mean returns."""
    px = _load_prices()
    close = px["SPY"].dropna()
    r = close.pct_change(fill_method=None)
    hold = _prehol_mask(r.index)
    rp = r[hold.values].dropna()
    rn = r[~hold.values].dropna()
    lr = np.log1p(r.fillna(0))
    frac = lr[hold.values].sum() / lr.sum()
    t = (rp.mean() - rn.mean()) / np.sqrt(rp.var() / len(rp) + rn.var() / len(rn))
    return {
        "n": len(rp),
        "pre_bps": float(rp.mean() * 1e4),
        "normal_bps": float(rn.mean() * 1e4),
        "ratio": float(rp.mean() / rn.mean()) if rn.mean() != 0 else np.nan,
        "t": float(t),
        "frac_days": float(hold.mean()),
        "frac_cumret": float(frac),
        "start": r.index[0].date(),
        "end": r.index[-1].date(),
    }


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("PRE-HOLIDAY EFFECT -- vs Ariel (1990)")
    print("Paper (1963-1982): pre-holiday 0.365% vs normal 0.026% (VW).")
    print("=" * 72)
    d = _diagnostics()
    print(f"  SPY {d['start']} -> {d['end']}: {d['n']} pre-holidays ({d['frac_days']:.2%} of days)")
    print(
        f"  pre-holiday mean {d['pre_bps']:.1f}bps/d vs normal "
        f"{d['normal_bps']:.1f}bps/d  (ratio {d['ratio']:.1f}:1, "
        f"t={d['t']:.2f})"
    )
    print(f"  fraction of SPY cumulative log-return on pre-holidays: {d['frac_cumret']:.1%}")
    print()
    px = _load_prices()
    for mode in PREHOLIDAY_MODE_REGISTRY:
        algo = PreHoliday.from_registry(mode)
        res = algo.run_daily_direct(px)
        # Runner-convention equity (B[t] = decision at close t, held from
        # t+1) — captures the pre-holiday day, matching the documented rule.
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        s = compute_stats((1.0 + rets).cumprod())
        print(
            f"  {mode:16s} CAGR {s['CAGR']:6.2%}  Sharpe {s['Sharpe']:5.2f}  "
            f"MaxDD {s['MaxDD']:7.2%}  invested {res.event_frac:.2%}",
            flush=True,
        )


if __name__ == "__main__":
    main()
