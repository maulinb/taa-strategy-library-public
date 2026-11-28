#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LONG-TERM REVERSAL (De Bondt & Thaler 1985) — buy 3-year losers.

SOURCE:
  - Paper: Werner F.M. De Bondt & Richard Thaler (1985), "Does the Stock
    Market Overreact?", Journal of Finance, Vol. 40, No. 3, pp. 793-805.
  - Replication status: labeled reconstruction with a documented
    survivorship caveat (see below). The paper's formation/holding structure
    is followed exactly; the investable annual-reform mode is our adaptation.
  - What was implemented: rank S&P 500 stocks by trailing 36-month cumulative
    return at each formation date; buy the bottom decile ("losers").
      * ltr_losers_36h (paper-faithful): 36m formation, 36m hold,
        non-overlapping cohorts formed every 3rd December (paper used 35-stock
        winner/loser portfolios; deciles adapt this to the S&P 500).
      * ltr_losers (investable): 36m formation, reformed every December,
        12-month holding, next-month execution.
      * ltr_ls (long-short): long bottom decile / short top decile,
        36m formation, annual reform, 12m hold.
  - Deviations: (1) S&P 500 large-cap universe, not the paper's CRSP
    all-stock universe; (2) deciles, not fixed 35-stock portfolios;
    (3) ltr_losers/ltr_ls use overlapping 12m holds for investability —
    the paper's 36m non-overlapping hold is preserved in ltr_losers_36h.
  - Validation: paper (1930-1977, CRSP): losers beat winners by 24.6% over
    the next 3 years; losers beat the market by 19.6%. Our window
    (1999-2026, S&P 500, survivorship-biased — see caveat, POST-FIX Oct 12
    2026: formation window corrected to a true 36 monthly returns):
    ltr_losers_36h (paper-faithful) 20.67%/0.95/-53.37%; ltr_losers
    (investable) 22.96%/0.95/-56.09%; ltr_ls (long-short spread)
    3.58%/0.27/-66.45%.
    DIRECTION validated (losers > winners, LS positive) but MAGNITUDE does
    not replicate — the long-short premium is nearly dead on post-2000
    large caps, consistent with the size-effect explanation (the original
    premium was concentrated in small-cap losers). Absolute long-only
    returns are UPPER BOUNDS per the survivorship caveat.
    SURVIVORSHIP CAVEAT: data/sp500_prices.parquet holds current
    constituents backfilled — bankrupt/delisted past losers are missing,
    which flatters the loser leg (dead stocks can't be bought). Treat
    absolute returns as upper bounds; the winner-vs-loser SPREAD is the
    honest signal.

ALGORITHM INTUITION:
  Investors overreact to sustained bad news, pushing long-term losers below
  fundamental value; over 3-5 years prices revert as the overreaction
  unwinds. Buying the most-hated stocks harvests this behavioral premium.
  It is the mirror image of momentum: where momentum rides 6-12m trends,
  long-term reversal bets those trends eventually snap back.

WHEN IT WORKS:
  After prolonged drawdowns in out-of-favor cohorts (post-bubble value
  troughs, sector busts). The paper finds a large share of the reversal
  arrives in January (tax-loss rebound + risk repricing), so January
  contributes disproportionately.

WHEN IT DOESN'T:
  In sustained momentum regimes where losers keep losing (e.g., structural
  decliners — the strategy buys value traps alongside recoveries).
  Post-2000 the large-cap long-term reversal has weakened vs the paper's
  1930-1977 CRSP result (size effect: much of the original premium was
  small-cap losers, largely absent from the S&P 500).

PAPER-UNIQUE ITEMS:
  - 36-month formation AND 36-month test window (not 12m/1m like momentum).
  - Cumulative EXCESS returns in the paper (vs market); we rank on raw
    cumulative returns (documented simplification — ranking is nearly
    identical since the market leg is common).
  - Winner-minus-loser framing: the paper's headline is the spread; our
    ltr_ls mode mirrors it.
  - January concentration: paper documents that a large proportion of the
    loser outperformance lands in January.

DRAWDOWN ANATOMY:
  - Mechanism: the loser portfolio is, by construction, full of stocks in
    freefall at formation; if the thesis is early (secular decline, fraud,
    disruption), losers keep falling and the portfolio compounds losses
    before any reversion. (Inferred from construction.)
  - 2008-2009: financial-stock losers bought at end-2008 kept collapsing
    into March 2009 before the snapback — the classic "catching a falling
    knife" episode for this strategy. (Inferred; verify in the tear sheet.)
  - 2020: energy/cruise-line losers formed Dec 2019 were obliterated in
    March 2020; partial recovery after. (Inferred.)
  - Lesson: long-term reversal is a "get paid to suffer" premium — expect
    the portfolio to look worst right before it works.

WHERE TO FIND RESULTS:
  - Paper map: add row for "longterm_reversal" in data/paper_algorithm_map.csv.
  - Run: python3 strategy_longterm_reversal.py (prints per-mode stats;
    plots to data/plots/).
  - Data: data/sp500_prices.parquet (daily closes, 1995+, current
    constituents — survivorship caveat above).

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the matching
  sections above; stale docs are worse than no docs. The 36-month formation
  is PAPER-SPECIFIED. The survivorship caveat is LOAD-BEARING — do not
  present absolute returns without it; if PIT/delisted data becomes
  available, rebuild and re-validate.
"""

import os

import numpy as np
import pandas as pd

from algo import Algo, AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_prices.parquet"],
    "csv": [],
}

HERE = os.path.dirname(os.path.abspath(__file__))
PRICES_PATH = os.path.join(HERE, "data", "sp500_prices.parquet")

FORM_MONTHS = 36  # paper: 36-month formation
HOLD_36 = 36  # paper: 36-month holding (non-overlapping)
HOLD_12 = 12  # investable variant: 12-month holding, annual reform
DECILE = 0.10

_TICKERS = {
    "universe": "S&P 500 daily closes (data/sp500_prices.parquet, 1995+; current constituents)",
    "cash": "none: fully-invested equity portfolios (no defensive leg in paper)",
}

MODE_REGISTRY = {
    "ltr_losers_36h": {"mode": "ltr_losers_36h", "tickers": dict(_TICKERS)},
    "ltr_losers": {"mode": "ltr_losers", "tickers": dict(_TICKERS)},
    "ltr_ls": {"mode": "ltr_ls", "tickers": dict(_TICKERS)},
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"LongTermReversal": ["ltr_losers_36h", "ltr_losers", "ltr_ls"]}
MODE_PARAMS = list(MODE_REGISTRY)


def load_monthly(prices_daily=None):
    if prices_daily is not None:
        px = prices_daily.sort_index()
    else:
        px = pd.read_parquet(PRICES_PATH).sort_index()
    me = month_end(px[px.notna().any(axis=1)], "last")
    return me


from taa_common.metrics import monthly_stats


class LongTermReversal(Algo):
    """De Bondt & Thaler (1985): buy 3-year losers.

    Modes:
      - "ltr_losers_36h": paper-faithful, 36m formation / 36m hold,
        non-overlapping December cohorts.
      - "ltr_losers": investable, 36m formation, annual reform, 12m hold.
      - "ltr_ls": long losers / short winners, annual reform, 12m hold.
    """

    PIT_MANAGED_UNIVERSE = True  # #25: loads own panel; runner supplies minimal frame

    PRICE_TYPE = "absolute"

    def __init__(self, mode="ltr_losers", config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        self._panel = None

    @classmethod
    def from_registry(cls, mode="ltr_losers", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown LongTermReversal mode: {mode}")
        cfg = MODE_REGISTRY[mode].copy()
        cfg.update(kwargs)
        return cls(config=cfg, **cfg)

    def _panel_data(self, prices_daily=None):
        if prices_daily is not None:
            return load_monthly(prices_daily)
        if self._panel is None:
            self._panel = load_monthly()
        return self._panel

    def _formation_dates(self, idx):
        """December month-ends with >=36m history."""
        decs = [d for d in idx if d.month == 12]
        return [d for d in decs if idx.get_loc(d) >= FORM_MONTHS]

    def _rank_at(self, me, fdate):
        """Bottom/top decile by 36m cumulative return at formation date."""
        loc = me.index.get_loc(fdate)
        # FIX (2026-10-12): 36-month formation = 36 monthly returns =
        # P(t)/P(t-36)-1, which needs 37 closes. Was iloc[loc-35:loc+1]
        # (36 closes = 35 monthly returns) — one month short of the
        # paper's 36-month formation window.
        window = me.iloc[loc - FORM_MONTHS : loc + 1]
        valid = ~window.isna().any()
        cols = [c for c in me.columns if valid[c]]
        if len(cols) < 20:
            return [], []
        cum = (1.0 + window[cols].pct_change().fillna(0.0)).prod() - 1.0
        # cumulative from price ratio is exact:
        cum = window[cols].iloc[-1] / window[cols].iloc[0] - 1.0
        order = np.argsort(cum.values)
        nq = max(1, int(len(cols) * DECILE))
        losers = [cols[i] for i in order[:nq]]
        winners = [cols[i] for i in order[-nq:]]
        return losers, winners

    def _monthly_weights(self, me):
        idx = me.index
        cols = list(me.columns)
        Bm = pd.DataFrame(0.0, index=idx, columns=cols)
        fdates = self._formation_dates(idx)
        if self.mode == "ltr_losers_36h":
            # non-overlapping 36m holds: form every 3rd December only
            fdates_36 = fdates[0::3]
            for f in fdates_36:
                losers, _ = self._rank_at(me, f)
                if not losers:
                    continue
                loc = idx.get_loc(f)
                # next-month execution: earns from loc+1
                start = loc + 1
                end = min(loc + 1 + HOLD_36, len(idx))
                w = 1.0 / len(losers)
                for m in range(start, end):
                    Bm.iloc[m, [cols.index(c) for c in losers]] = w
        else:
            # annual reform, 12m hold, next-month execution
            for f in fdates:
                losers, winners = self._rank_at(me, f)
                if not losers:
                    continue
                loc = idx.get_loc(f)
                start = loc + 1
                end = min(loc + 1 + HOLD_12, len(idx))
                if self.mode == "ltr_ls":
                    wl, ww = 1.0 / len(losers), -1.0 / len(winners)
                    for m in range(start, end):
                        Bm.iloc[m, [cols.index(c) for c in losers]] = wl
                        Bm.iloc[m, [cols.index(c) for c in winners]] = ww
                else:
                    w = 1.0 / len(losers)
                    for m in range(start, end):
                        Bm.iloc[m, [cols.index(c) for c in losers]] = w
        # trim pre-first-allocation
        first = next((m for m in range(len(idx)) if Bm.iloc[m].abs().sum() > 1e-12), None)
        if first is None:
            return Bm.iloc[0:0]
        return Bm.iloc[first:]

    def run_monthly_direct(self, initial_wealth=1.0, prices_daily=None):
        if prices_daily is None:
            me = self._panel_data(None)
        else:
            me = self._panel_data(prices_daily)
        Bm = self._monthly_weights(me)
        r = me.pct_change(fill_method=None).loc[Bm.index].fillna(0.0)
        gross = (Bm * r).sum(axis=1)
        equity = initial_wealth * (1.0 + gross).cumprod()
        X = (1.0 + r).fillna(1.0)
        res = AlgoResult(X, Bm, initial_wealth=initial_wealth)
        res.mode = self.mode
        res._port = gross
        res._equity = equity
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_monthly_direct()

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0):
        if prices_daily is None:
            return self.run_monthly_direct(initial_wealth=initial_wealth, prices_daily=None)
        else:
            return self.run_monthly_direct(initial_wealth=initial_wealth, prices_daily=prices_daily)


def main():
    from utils_plotting import plot_standard_dashboard

    print("Long-Term Reversal — De Bondt & Thaler (1985), S&P 500")
    me = load_monthly()
    bench = (me.pct_change().mean(axis=1).fillna(0.0) + 1.0).cumprod()
    for mode in MODE_PARAMS:
        algo = LongTermReversal.from_registry(mode)
        res = algo.run_monthly_direct()
        equity = res._equity
        stats = monthly_stats(equity)
        print(
            f"{mode:16s} {stats['Start']} -> {stats['End']}  "
            f"CAGR={stats['CAGR']:7.2%} Sharpe={stats['Sharpe']:5.2f} "
            f"MaxDD={stats['MaxDD']:7.2%}"
        )
        try:
            plot_standard_dashboard(
                equity, bench.loc[equity.index], res._port.loc[equity.index], res.B, f"Long-Term Reversal ({mode})"
            )
        except Exception as e:
            print(f"  plot skipped: {e}")


if __name__ == "__main__":
    main()
