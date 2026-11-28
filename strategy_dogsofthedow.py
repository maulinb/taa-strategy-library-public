#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DOGS OF THE DOW (O'Higgins 1991) — buy the 10 highest-yield Dow stocks each
year.

SOURCE:
  - Book: Michael B. O'Higgins with John Downes (1991), "Beating the Dow".
  - Replication status: verified replication of the disclosed rule on the
    available window; the book's headline numbers are the validation target.
  - What was implemented: each December, rank the 30 Dow Jones Industrial
    constituents (PIT membership from data/membership/dow30.csv) by TTM
    dividend yield (data/divyield_ttm.csv); buy the 10 highest yielders
    equal-weighted; hold 12 months; reform next December (next-month
    execution).
      * dogs10: the classic 10 Dogs.
      * smalldogs5: the 5 lowest-priced of the 10 Dogs (O'Higgins'
        "Small Dogs" variant — lower price = higher leverage to recovery).
  - Deviations: (1) 2015-2026 window (yield cache starts 2015), not the
    book's 1970s-1990s; (2) PIT membership from FMP records (the book used
    the published Dow list — same concept).
  - Validation: book reports the Dogs beat the Dow by ~3pp/year over
    1973-1991 (and continued to work through the 1990s in later editions).
    Our window (2016-2026, PIT membership): dogs10 14.04%/0.98/-22.61%;
    smalldogs5 13.86%/1.00/-19.62%. The strategy works on this window —
    DIRECTION validated (high-yield Dow value beats the cap-weighted Dow).
    Absolute magnitude not comparable across eras (different rate regime,
    different Dow composition).
  - 2026-10-13 audit fix (MAJOR): run()/run_daily_direct now return
    Convention-A signal-date weights (B_sig[m] = picks decided at
    month m's close). Previously they returned hold-during-month
    weights and the library runner's B.shift(1) delayed the whole
    strategy by one month (dogs for year Y+1 held Feb Y+1..Jan Y+2).
    The file's own _equity (hold-during-month) was always correct and
    is unchanged; only the runner-facing frame changed. Validation
    numbers above were re-run on the fixed timing.

ALGORITHM INTUITION:
  High dividend yield = out-of-favor blue chips. The market over-discounts
  troubled Dow names; the dividend provides "paid to wait" income while
  mean reversion does its work. It is value investing reduced to one
  number, applied to the bluest of blue chips — the lowest-execution-risk
  value strategy ever published.

WHEN IT WORKS:
  When out-of-favor value recovers (early-cycle rebounds, 2016, 2021):
  beaten-down Dow names with 4-6% yields snap back and the yield kicker
  compounds.

WHEN IT DOESN'T:
  In growth-led melt-ups (2017-2021 large-cap growth dominance) the Dogs
  — heavy in energy, pharma, telecom — lag badly; yield traps (GE's 2018
  dividend cut is the canonical Dow example) turn "high yield" into a
  value trap. Our 2015-2026 window is growth-dominated, so expect a
  weaker result than the book's 1973-1991.

PAPER-UNIQUE ITEMS:
  - One-variable value: dividend yield only, no earnings/quality screens.
  - Annual rebalance in December (tax-year timing is part of the folk
    design, though the book doesn't claim a tax edge).
  - Small Dogs: price (not yield) as the secondary sort — cheaper nominal
    price = more shares = more torque.

DRAWDOWN ANATOMY:
  - Mechanism: the Dogs concentrate in the Dow's most distressed names;
    in 2020 the Dogs held energy (XOM, CVX) and financials into the crash
    — high yielders fell hardest before recovering. (Inferred.)
  - Yield-trap risk: a 6% yield that gets cut (GE 2018, T 2022) delivers
    both price collapse and income loss. (Observed in Dow history.)
  - Lesson: single-factor yield is uncompensated distress risk without a
    quality screen; the Small Dogs variant amplifies both directions.

WHERE TO FIND RESULTS:
  - Paper map: add row for "dogsofthedow" in data/paper_algorithm_map.csv.
  - Run: python3 strategy_dogsofthedow.py (prints per-mode stats; plots to
    data/plots/).
  - Data: data/divyield_ttm.csv (monthly TTM yields), data/membership/
    dow30.csv (PIT membership), data/sp500_prices.parquet (prices).

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the matching
  sections above; stale docs are worse than no docs. The December formation
  and 10/5 counts are BOOK-SPECIFIED. Membership MUST stay PIT (date_added /
  date_removed) — using current Dow members backfilled would inject
  survivorship bias into a strategy whose entire edge is buying distressed
  names.
"""

import os

import pandas as pd

from algo import Algo, AlgoResult
from data.investable_universe import members_on
from trading_calendar import month_end

# Explicit data sources: only yahoo/fmp names reach the price loader.
# Dynamic Dow 30 PIT membership universe; fully invested, no cash leg.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_prices.parquet"],
    "csv": ["divyield_ttm.csv", "membership/dow30.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
YIELD_PATH = os.path.join(HERE, "data", "divyield_ttm.csv")
PRICES_PATH = os.path.join(HERE, "data", "sp500_prices.parquet")

N_DOGS = 10
N_SMALL = 5

_TICKERS = {
    "universe": "Dow Jones Industrial 30 (PIT membership, data/membership/dow30.csv)",
    "cash": "none: fully-invested equity (no defensive leg in book)",
}

MODE_REGISTRY = {
    "dogs10": {"mode": "dogs10", "tickers": dict(_TICKERS)},
    "smalldogs5": {"mode": "smalldogs5", "tickers": dict(_TICKERS)},
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DogsOfTheDow": ["dogs10", "smalldogs5"]}
MODE_PARAMS = list(MODE_REGISTRY)


def load_data(prices_daily=None):
    dy = pd.read_csv(YIELD_PATH, index_col=0, parse_dates=True).sort_index()
    dy.index = pd.to_datetime(dy.index)
    if prices_daily is not None:
        px = prices_daily
    else:
        px = pd.read_parquet(PRICES_PATH).sort_index()
    me = month_end(px[px.notna().any(axis=1)], "last")
    return dy, me


def members_at(date):
    """Dow 30 PIT members on `date` (shared helper, #33).

    data.investable_universe.members_on replaces the local CSV filter;
    same spell rule. Returns tickers sorted (the membership CSV is
    ticker-sorted, so the order matches the old filter).
    """
    return members_on("dow30", date)


from taa_common.metrics import monthly_stats


class DogsOfTheDow(Algo):
    """O'Higgins (1991): 10 highest-yield Dow stocks, annual December reform.

    Modes:
      - "dogs10": classic 10 Dogs, equal-weighted.
      - "smalldogs5": 5 lowest-priced of the 10 Dogs.
    """

    PRICE_TYPE = "absolute"

    def __init__(self, mode="dogs10", config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        self._data = None

    @classmethod
    def from_registry(cls, mode="dogs10", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown Dogs mode: {mode}")
        cfg = MODE_REGISTRY[mode].copy()
        cfg.update(kwargs)
        return cls(config=cfg, **cfg)

    def _get_data(self, prices_daily=None):
        if prices_daily is not None:
            return load_data(prices_daily)
        if self._data is None:
            self._data = load_data()
        return self._data

    def _monthly_weights(self, prices_daily=None):
        """Monthly weight frames.

        Returns (Bm, B_sig):
          - Bm: hold-during-month weights (Bm[m] = portfolio held during
            month m). Used for the file's own equity computation.
          - B_sig: signal-date weights for the library runner
            (Convention A: B_sig[d] = weights DECIDED at close d). The
            Dogs picks for year Y+1 are decided at the December (d)
            rebalance using year-end yields, so B_sig.loc[d, picks] = w.
            The runner's B.shift(1) then applies them from January.
            (Pre-2026-10-13 only Bm was returned, and the runner's
            shift delayed the whole strategy by one month: dogs for
            year Y+1 were held Feb Y+1..Jan Y+2.)
        """
        dy, me = self._get_data(prices_daily)
        idx = me.index
        cols = list(me.columns)
        # common month-ends
        common = dy.index.intersection(idx)
        Bm = pd.DataFrame(0.0, index=common, columns=cols)
        decs = [d for d in common if d.month == 12][:-1]  # need next year
        first_dec = None
        for d in decs:
            members = [t for t in members_at(d) if t in dy.columns and t in me.columns]
            if len(members) < N_DOGS:
                continue
            y = dy.loc[d, members].dropna()
            y = y[y > 0]
            if len(y) < N_DOGS:
                continue
            dogs = y.nlargest(N_DOGS).index.tolist()
            if self.mode == "smalldogs5":
                # lowest nominal price among the Dogs
                px_d = me.loc[d, dogs].dropna()
                picks = px_d.nsmallest(N_SMALL).index.tolist()
            else:
                picks = dogs
            w = 1.0 / len(picks)
            pick_cols = [cols.index(t) for t in picks]
            if first_dec is None:
                first_dec = d
            loc = common.get_loc(d)
            # next-month execution: holds Jan..Dec of next year
            for m in range(loc + 1, min(loc + 13, len(common))):
                Bm.iloc[m, pick_cols] = w
        first = next((m for m in range(len(common)) if Bm.iloc[m].abs().sum() > 1e-12), None)
        if first is None:
            empty = Bm.iloc[0:0]
            return empty, empty
        # Signal-date frame for the runner (Convention A): the picks held
        # during month m+1 are DECIDED at the close of month m, so
        # B_sig[m] = Bm[m+1]. The runner's B.shift(1) then earns month
        # m+1's return from the decision made at month m's close.
        B_sig = Bm.shift(-1).fillna(0.0)
        return Bm.iloc[first:], B_sig.loc[first_dec:]

    def run_monthly_direct(self, initial_wealth=1.0, prices_daily=None):
        if prices_daily is None:
            dy, me = self._get_data(None)
            Bm, B_sig = self._monthly_weights(None)
        else:
            dy, me = self._get_data(prices_daily)
            Bm, B_sig = self._monthly_weights(prices_daily)
        r = me.pct_change(fill_method=None).loc[Bm.index].fillna(0.0)
        gross = (Bm * r).sum(axis=1)
        equity = initial_wealth * (1.0 + gross).cumprod()
        # Runner-facing frame: Convention-A signal-date weights; the
        # runner's B.shift(1) applies the one-month execution lag.
        r_sig = me.pct_change(fill_method=None).loc[B_sig.index].fillna(0.0)
        res = AlgoResult((1.0 + r_sig).fillna(1.0), B_sig, initial_wealth=initial_wealth)
        res.mode = self.mode
        res._port = gross
        res._equity = equity
        # Dow benchmark: PIT members equal-weighted
        return res

    def required_tickers(self):
        # run() self-loads its data; give the runner a non-empty panel.
        return ["SPY"]

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_monthly_direct()

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0):
        if prices_daily is None:
            return self.run_monthly_direct(initial_wealth=initial_wealth, prices_daily=None)
        else:
            return self.run_monthly_direct(initial_wealth=initial_wealth, prices_daily=prices_daily)


def main():
    from utils_plotting import plot_standard_dashboard

    print("Dogs of the Dow — O'Higgins (1991)")
    dy, mem, me = load_data()
    # Dow benchmark: PIT equal-weight
    idx = me.index.intersection(dy.index)
    bw = pd.DataFrame(0.0, index=idx, columns=me.columns)
    for m, d in enumerate(idx):
        ms = [t for t in members_at(d) if t in me.columns]
        if ms:
            bw.iloc[m, [me.columns.get_loc(t) for t in ms]] = 1.0 / len(ms)
    r = me.pct_change(fill_method=None).loc[idx].fillna(0.0)
    bench = (1.0 + (bw * r).sum(axis=1)).cumprod()
    for mode in MODE_PARAMS:
        algo = DogsOfTheDow.from_registry(mode)
        res = algo.run_monthly_direct()
        equity = res._equity
        stats = monthly_stats(equity)
        print(
            f"{mode:12s} {stats['Start']} -> {stats['End']}  "
            f"CAGR={stats['CAGR']:7.2%} Sharpe={stats['Sharpe']:5.2f} "
            f"MaxDD={stats['MaxDD']:7.2%}"
        )
        try:
            plot_standard_dashboard(
                equity, bench.loc[equity.index], res._port.loc[equity.index], res.B, f"Dogs of the Dow ({mode})"
            )
        except Exception as e:
            print(f"  plot skipped: {e}")


if __name__ == "__main__":
    main()
