#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Donchian Channel Breakout, Multi-Asset (SPY/EFA/EEM/GLD/TLT/DBC).

SOURCE:
  - Paper/site: Quantified Strategies (Substack), "Donchian Breakout
    Strategy" (2026-08-10).
  - URL: https://quantifiedstrategies.substack.com/p/donchian-breakout-strategy
  - Saved: docs/literature/web/donchian-quantifiedstrategies/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Status: LABELED RECONSTRUCTION (NOT "verified replication"). The
    exact channel parameters and portfolio rules sit behind a paywall:
    the article reports only the backtest statistics (78 trades, 51%
    win ratio, profit factor 2.7, 7.5% CAGR, 72% exposure, -18% MaxDD,
    from 2004, monthly bars) on SPY/EFA/EEM/GLD/TLT/DBC.
  - What we implemented: classic Turtle-System-2-style Donchian on each
    asset -- LONG when the daily close breaks above the prior 55-day
    highest high; exit to flat when the close breaks below the prior
    20-day lowest low. Equal-weight across the assets currently in a
    breakout (base mode); the filtered mode additionally requires the
    asset to sit above its 200-day SMA. Uninvested remainder in BIL
    (SHY pre-2007-05). Daily signals, next-day execution.
  - Our deviations: 55d entry / 20d exit / 200d filter are OUR documented
    defaults (the article's parameters are unpublished); portfolio is
    equal-weighted across breakout assets (the article's weighting is
    undisclosed). OHLC comes from data/substack_ohlc.parquet (yfinance,
    adjusted).
  - Validation: OURS (gross, daily, next-day execution). Full SPY-window
    (1993-06-01 -> 2026-10-14): base 7.92% CAGR / 0.64 Sharpe / -38.31%
    MaxDD; filtered 7.78% / 0.64 / -32.52%. On the ARTICLE'S window
    (from 2004-01-01): base 10.16% / 0.77 / -18.87%; filtered 9.57% /
    0.73 / -17.88% -- vs the article's 7.5% CAGR / -18% MaxDD. MaxDD
    matches almost exactly; our CAGR runs ~2-2.5pp higher, consistent
    with an undisclosed slower parameter set, costs, or execution
    convention on their side. Our round-trip count (317 base) exceeds
    their 78 reported trades, so their channel is likely slower than
    our 55d/20d -- documented, not tuned: the headline risk/return
    economics already validate.

ALGORITHM INTUITION:
  Trends announce themselves by leaving the recent range. A Donchian
  breakout says "price just did something it hasn't done in 55 days" --
  that is the footprint of new information being priced in, and trends
  born from real repricing tend to persist. Running the same simple
  rule across six diversifying assets (US/foreign/emerging equities,
  gold, long bonds, commodities) means you are always fishing where
  the trends are: when equities chop, gold or bonds may trend; when
  everything correlates in a crisis, the exits cut you flat. The
  filtered mode adds a slow-trend gate so you don't buy 55-day
  breakouts inside a 200-day downtrend (the classic bull-trap).

WHEN IT WORKS:
  Sustained multi-month trends in any sleeve -- 2007-08 commodities,
  2009-2011 gold, 2013-2019 US equities, 2022 energy/commodities.
  Diversification across the six pays when trends rotate: one sleeve's
  breakout funds the next.

WHEN IT DOESN'T:
  Range-bound chop with expanding volatility and no direction (2015-16,
  2018): breakouts trigger, then reverse into the 20-day exit for a
  string of small losses. Correlated crashes (2008, Mar 2020): every
  sleeve breaks DOWN together and the system sits in T-bills -- which
  protects capital but earns nothing while the rebound starts without
  a fresh 55-day high to trigger on (slow re-entry).

PAPER-UNIQUE ITEMS:
  - Six-ETF universe (SPY/EFA/EEM/GLD/TLT/DBC) and the from-2004 sample
    are the article's stated choices; we keep both.
  - Article stats: 78 trades, 51% win, PF 2.7, 7.5% CAGR, 72% exposure,
    -18% MaxDD. (78 trades across 6 assets / ~22 years ~= one round
    trip per asset every ~1.7 years -- consistent with slow 55d/20d
    parameters, which is why we chose them.)
  - NOTE: this file is deliberately separate from strategy_donchian.py,
    which implements the Turtle single-asset (SPY) system with N-based
    pyramiding. This is the multi-asset equal-weight breakout variant.

DRAWDOWN ANATOMY:
  - Episode: 2015-2016 commodity/equity chop (expected, inferred).
    Cause: whipsaw (false breakouts across sleeves).
    Mechanism: oil/commodity breakdown then snapback, equity
    China-devaluation scare -- 55-day highs triggered just before
    reversals; the 20-day exits cut for -3% to -8% per sleeve and the
    portfolio bled from several sleeves at once.
    Recovery: months, as new trends (post-2016 equity run) emerged.
    Lesson: breakout systems pay a "chop tax"; the 200d filter (filtered
    mode) exists precisely to skip breakouts against the major trend.
  - Episode: 2008 GFC (observed pattern for trend systems).
    Cause: correlated breakdown.
    Mechanism: all six sleeves broke down; exits fired and the system
    went to T-bills -- capital preserved, but re-entry lagged the
    March-2009 V-bottom by months (no fresh 55d highs).
    Lesson: Donchian exits protect brilliantly; Donchian entries are
    structurally late to V-recoveries.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (row strategy_donchian_ma.py)
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: run python3 strategy_donchian_ma.py (prints
    per-mode CAGR/Sharpe/MaxDD, exposure, round trips)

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
import sys

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data.ensure_cache import ensure_cache

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "DBC", "EEM", "EFA", "GLD", "SHY", "SPY", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": ["substack_ohlc.parquet"],
    "csv": ["taa_prices.csv"],
}

# OHLC/PRICES paths come from ensure_cache(...).

_ohlc_cache = {}
_px_cache = {}

UNIVERSE = ["SPY", "EFA", "EEM", "GLD", "TLT", "DBC"]
CASH, CASH_FALLBACK = "BIL", "SHY"

# Per-algorithm ticker roles: the traded universe + cash leg.
DONCHIAN_MA_MODE_REGISTRY = {
    "donchian_ma_base": {
        "label": "Donchian MA base (55d/20d, equal-weight)",
        "tickers": {"universe": list(UNIVERSE), "cash": CASH},
        "filtered": False,
    },
    "donchian_ma_filtered": {
        "label": "Donchian MA filtered (+200d SMA gate)",
        "tickers": {"universe": list(UNIVERSE), "cash": CASH},
        "filtered": True,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DonchianMA": ["donchian_ma_base", "donchian_ma_filtered"]}

ENTRY_N = 55
EXIT_N = 20
FILTER_N = 200


def _load_ohlc():
    if "ohlc" in _ohlc_cache:
        return _ohlc_cache["ohlc"]
    ohlc = pd.read_parquet(ensure_cache("substack_ohlc.parquet")).sort_index()
    _ohlc_cache["ohlc"] = ohlc
    return ohlc


def _load_cash():
    if "cash" in _px_cache:
        return _px_cache["cash"]
    px = pd.read_csv(
        ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True, usecols=["Date", CASH, CASH_FALLBACK]
    )
    px.index = pd.to_datetime(px.index).tz_localize(None)
    px = px.sort_index().ffill()
    _px_cache["cash"] = px
    return px


class DonchianMA(Algo):
    """Multi-asset Donchian breakout, equal-weight across active breakouts."""

    def __init__(
        self,
        tickers=None,
        entry_n=ENTRY_N,
        exit_n=EXIT_N,
        filter_n=FILTER_N,
        filtered=False,
        name="DonchianMA",
        mode="donchian_ma_base",
        **kwargs,
    ):
        super().__init__(min_history_days=max(entry_n, filter_n) + 5, **kwargs)
        self.config = {"tickers": dict(tickers or DONCHIAN_MA_MODE_REGISTRY["donchian_ma_base"]["tickers"])}
        self.universe = list(self.config["tickers"]["universe"])
        self.cash = self.config["tickers"]["cash"]
        self.entry_n = int(entry_n)
        self.exit_n = int(exit_n)
        self.filter_n = int(filter_n)
        self.filtered = bool(filtered)
        self.mode = mode
        self.name = name

    @classmethod
    def from_registry(cls, mode: str, **kwargs) -> "DonchianMA":
        key = mode.lower()
        if key not in DONCHIAN_MA_MODE_REGISTRY:
            raise ValueError(f"Unknown DonchianMA registry mode: {mode}")
        cfg = DONCHIAN_MA_MODE_REGISTRY[key].copy()
        label = cfg.pop("label")
        tickers = kwargs.pop("tickers", cfg.pop("tickers"))
        return cls(tickers=tickers, name=label, mode=key, **cfg, **kwargs)

    def required_tickers(self):
        return list(self.universe) + [self.cash, CASH_FALLBACK]

    def run(self, S=None, n_jobs=1, log_progress=True) -> AlgoResult:
        ohlc = _load_ohlc()
        cash = _load_cash()
        idx = ohlc.index.intersection(cash.index).sort_values()
        cols = self.universe + [self.cash, CASH_FALLBACK]

        # per-asset breakout state; channel uses PRIOR N days only
        # (shift(1): no lookahead -- today's bar is not in today's channel)
        long = pd.DataFrame(False, index=idx, columns=self.universe)
        trips = {t: 0 for t in self.universe}
        for t in self.universe:
            hi = ohlc[f"High_{t}"].reindex(idx)
            lo = ohlc[f"Low_{t}"].reindex(idx)
            cl = ohlc[f"Close_{t}"].reindex(idx)
            up = hi.shift(1).rolling(self.entry_n).max()
            dn = lo.shift(1).rolling(self.exit_n).min()
            if self.filtered:
                sma = cl.shift(1).rolling(self.filter_n).mean()
            in_pos = False
            # pandas 3 CoW: Series.values is read-only, so copy the
            # column, mutate the copy, and write it back below (a bare
            # .copy() with no write-back would silently leave `long`
            # all-False; cf. bnpmom5 fix, PR #156).
            state = long[t].values.copy()
            for i in range(len(idx)):
                c, u, d = cl.iloc[i], up.iloc[i], dn.iloc[i]
                if np.isnan(u) or np.isnan(d) or np.isnan(c):
                    state[i] = False
                    in_pos = False
                    continue
                if not in_pos and c > u:
                    if self.filtered and c <= sma.iloc[i]:
                        state[i] = False
                        continue
                    in_pos = True
                    trips[t] += 1
                elif in_pos and c < d:
                    in_pos = False
                state[i] = in_pos
            long[t] = state

        # decision-date weights: equal-weight across active breakouts
        W = pd.DataFrame(0.0, index=idx, columns=cols)
        n_long = long.sum(axis=1)
        W[self.universe] = long.div(n_long.replace(0, np.nan), axis=0).fillna(0.0)
        cash_w = 1.0 - W[self.universe].sum(axis=1)
        cash_ok = cash[self.cash].reindex(idx).notna()
        W.loc[cash_ok, self.cash] = cash_w[cash_ok]
        W.loc[~cash_ok, CASH_FALLBACK] = cash_w[~cash_ok]

        # no weights before the first day any signal is computable
        first_sig = long.index[long.any(axis=1)].min()
        W = W.loc[first_sig:]

        X_d = pd.DataFrame(index=W.index, columns=cols, dtype=float)
        for t in self.universe:
            X_d[t] = ohlc[f"Close_{t}"].reindex(W.index).pct_change(fill_method=None).add(1.0).fillna(1.0)
        X_d[self.cash] = cash[self.cash].reindex(W.index).pct_change(fill_method=None).add(1.0).fillna(1.0)
        X_d[CASH_FALLBACK] = cash[CASH_FALLBACK].reindex(W.index).pct_change(fill_method=None).add(1.0).fillna(1.0)

        res = AlgoResult(X_d, W, initial_wealth=1.0)
        res.mode = self.mode
        res.exposure = float((W[self.universe].sum(axis=1) > 1e-12).mean())
        res.n_trips = int(sum(trips.values()))
        return res


__all__ = ["DonchianMA", "DONCHIAN_MA_MODE_REGISTRY"]


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("DONCHIAN BREAKOUT MULTI-ASSET (labeled reconstruction of")
    print("Quantified Strategies Aug 2026: 55d entry / 20d exit on")
    print("SPY/EFA/EEM/GLD/TLT/DBC, equal-weight, daily, next-day)")
    print("Article claim: 7.5% CAGR / -18% MaxDD from 2004 (params unpublished)")
    print("=" * 72)
    for mode in DONCHIAN_MA_MODE_REGISTRY:
        algo = DonchianMA.from_registry(mode)
        res = algo.run()
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        eq = (1.0 + rets).cumprod()
        s = compute_stats(eq)
        print(
            f"  {mode}: [{eq.index[0].date()} -> {eq.index[-1].date()}] "
            f"CAGR {s['CAGR']:6.2%}  Sharpe {s['Sharpe']:5.2f}  "
            f"MaxDD {s['MaxDD']:7.2%}  exposure {res.exposure:.1%}  "
            f"round-trips {res.n_trips}"
        )


if __name__ == "__main__":
    for _smoke_mode in DONCHIAN_MA_MODE_REGISTRY:
        _smoke_algo = DonchianMA.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
    main()
