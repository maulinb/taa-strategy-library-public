#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
NAAIM REGIME RULE -- active-manager exposure as a defensive switch.

SOURCE:
  - Paper/site: Aggregators lane candidate spec (2026). Rule: the
    weekly NAAIM Exposure Index (survey of active-manager equity
    exposure, published by the National Association of Active
    Investment Managers) dropping below 20 -> defensive (T-bills/bonds);
    otherwise follow the baseline equity allocation.
  - URL: https://www.naaim.org/programs/naaim-exposure-index/
  - Replication status: ORIGINAL IMPLEMENTATION of the specified rule.
    No published CAGR/Sharpe/MaxDD exists for this exact rule to
    validate against -- the spec is the rule itself. Data is official
    NAAIM (weekly, Wednesdays, 2006-07-05 -> 2026-08-05; see
    data/pull_naaim.py for provenance). NOTE: the public NAAIM series
    ends 2026-08-05 -- the index's public feed has published nothing
    after that date (verified Nov 15, 2026: the live chart embed's last
    reading is 2026-08-05; the last reading is carried forward).
    Refreshed Nov 15, 2026 (#28): the automated pull's CDX lookup works
    but web.archive.org 429-rate-limited the archived-xlsx download, so
    the build used the documented manual path (the official xlsx
    downloaded from naaim.org, saved as
    data/naaim_exposure_manual.xlsx) plus the live chart extension,
    which added exactly one week (2026-08-05, 82.55). The backtest
    window is set by BIL inception: 2007-05-30 -> 2026-11-10.
  - What we implemented: weekly signal. NAAIM Number < 20 -> 100% BIL;
    else 100% SPY. B is signal-dated per the house convention (B[t] =
    the decision made at day t's close from the latest reading
    published by t); the runner and main() apply B.shift(1), so a reading
    dated Wednesday (published Thursday) is usable from the Thursday
    close and executed at the Friday open (Convention A, no lookahead --
    see the shift(1) after ffill() in _compute_daily_weights). The survey
    is taken at Wednesday market close but published the next day; treating
    the Wednesday-dated value as known at Wednesday's close would credit
    Thursday's full close-to-close return, including the unimplementable
    overnight gap.
  - Validation: run `python3 strategy_naaim.py`; per-mode CSV at
    data/naaim_validation.csv. Runner trial Nov 15, 2026 (un-quarantine,
    #28): mode `naaim` CAGR 9.81%, Sharpe 0.60, MaxDD -35.85%
    (2007-05-30 -> 2026-11-10; SPY B&H 10.68%/0.59/-55.19% same window);
    standalone main() 9.78%/0.59/-36.22% (runner-vs-standalone gap is
    fill-aware-X accounting). Earlier post publication-lag fix
    (2026-10-13): 10.06%/0.61/-36.22% (2007-05-30 -> 2026-10-13).
  - Our deviations: none from the spec. Defensive leg = BIL (T-bills)
    per the repo's per-algorithm ticker-role convention; baseline
    equity allocation = 100% SPY (the index surveys US equity
    exposure).

ALGORITHM INTUITION:
  The NAAIM Exposure Index measures what active managers are actually
  doing, not what they say. When the average manager's equity exposure
  collapses below 20 (near-cash), the "smart money" has de-risked --
  following them into T-bills sidesteps the drawdown they are
  positioning for. When exposure is normal, stay with the equity
  baseline. It is a positioning regime filter, not a valuation signal:
  it bets that coordinated professional de-risking is informative about
  near-term downside.

WHEN IT WORKS:
  Fast, consensus-recognized stress where managers cut exposure ahead
  of or early in the drawdown -- 2008 (index printed -2.97 in Oct 2008;
  defensive 2008-09-18 -> 2008-12-24 saved ~25pp vs SPY), Mar 2020
  (10.65; two-week defensive spell cut the window loss to one-third of
  SPY's). Works when the de-risking is early enough that T-bills avoid
  the bulk of the fall.
  [observed: 2008, 2020 -- see DRAWDOWN ANATOMY]

WHEN IT DOESN'T:
  Slow grinds where managers stay invested while equities bleed; false
  positives where exposure dips below 20 on a scare that reverses
  (whipsaw: sell into the dip, rebuy higher). 2022: the rate-driven
  grind kept exposure above 20 most of the year, and four one-week
  defensive spells each missed a relief rally -- strategy -23.20% vs
  SPY -18.18% for the year. The rule also exits at capitulation
  bottoms (Mar 2009, Oct 2011, Oct 2015 spells all missed sharp
  bounces). Shocks faster than the weekly survey cadence get no
  signal at all.
  [observed: 2022, 2009/2011/2015 whipsaws -- see DRAWDOWN ANATOMY]

PAPER-UNIQUE ITEMS:
  - The < 20 threshold is the spec's number (near the historical left
    tail: readings below 20 are rare -- 2008, 2020, 2022 episodes).
  - Weekly signal on the survey date; the survey is taken at the
    Wednesday close and published Thursday, so the reading is usable in
    the Thursday-close decision (ffill + shift(1)) and applied at the
    Friday open -- no lookahead.
  - Binary switch (100% SPY / 100% BIL); no partial exposure states.

DRAWDOWN ANATOMY (observed, run `python3 strategy_naaim.py`):
  - Episode: 2008 GFC -- the rule's showcase. Defensive 2008-09-18 ->
    2008-12-24 (NAAIM printed -2.97 in Oct 2008): strategy +0.04% vs
    SPY -26.82% over the spell. Peak-to-trough 2007-10-09 -> 2009-03-30:
    strategy -36.22% vs SPY -47.79%.
    Cause: systemic deleveraging; managers cut exposure early and the
    weekly survey caught it.
    Mechanism: binary switch to BIL for the quarter when manager
    exposure collapsed; re-entered SPY for the 2009 recovery.
    Recovery: back to the Oct 2007 peak well ahead of SPY.
    Lesson: the rule earns its keep in slow, consensus-recognized
    bears where the survey leads the drawdown.
  - Episode: Mar 2020 COVID crash -- defensive signal 2020-03-12 ->
    2020-03-25 (reading 16.59 on 2020-03-11), executed 2020-03-13 ->
    2020-03-26 (the Thursday publication lag shifts both the entry and
    the exit one trading day): over the executed spell strategy +0.02%
    vs SPY -2.44%; but the full 2020-02-19 -> 2020-04-30 window is
    strategy -18.41% vs SPY -13.64%. The lagged entry eats 3/12's
    -9.57% crash day and the lagged re-entry misses 3/13's +8.55% and
    3/26's +5.84% bounces -- the weekly survey cadence plus the
    publication lag cannot catch a shock this fast.
    Cause: flash crash (rule worked, but only on the executed spell).
    Mechanism: weekly survey caught the panic de-risking, a day late;
    re-entry was fast as exposure normalized.
    Lesson: in flash crashes the publication lag turns the showcase
    hedge into whipsaw: you eat the first crash day and miss the first
    bounce days. Keep expectations modest for sub-week shocks.
  - Episode: 2022 bear market -- the rule HURT. Strategy -23.20% vs SPY
    -18.18% for 2022. Four brief defensive spells (May/Jun/Sep/Oct,
    ~1 week each) sat in BIL while SPY bounced (+1.4% to +3.4% per
    spell); the 2022 drawdown was a rate-driven grind, not a
    manager-panic event, so exposure rarely stayed below 20.
    Cause: whipsaw + regime mismatch.
    Mechanism: threshold fired on transient scares, then re-entered
    into down-trend; missed relief rallies.
    Lesson: the < 20 trigger is a panic detector, not a bear-market
    timer. In grinding rate-shock bears it adds whipsaw cost without
    the 2008-style payoff.
  - Whipsaw pattern (observed across spells): 2009-02-26 -> 2009-03-25
    defensive through the Mar 9 2009 bottom (strategy +0.12% vs SPY
    +8.48%); 2011-09-29 -> 2011-10-19 (+0.00% vs +4.38%); 2015-10-01 ->
    2015-10-07 (-0.02% vs +3.79%). The rule repeatedly exits at or
    near local bottoms when manager capitulation marks the low.
    [observed in validation]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "naaim")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/naaim_validation.csv (written by __main__)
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

import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
# Paths for CSV reads come from ensure_cache(...) so TAA_DATA_DIR is honored.
TAA_PRICES = ensure_cache("taa_prices.csv")
NAAIM_CSV = ensure_cache("naaim_exposure.csv")

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files. Added Nov 15, 2026 (#28):
# the file had no declaration, so the runner's declare-then-use gate
# refused it ("missing DATA_SOURCES declaration") on the un-quarantine
# trial. Prices come from the runner panel (SPY/BIL in taa_prices.csv);
# the weekly signal is read from naaim_exposure.csv (builder
# data/pull_naaim.py); naaim_validation.csv is written by main().
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["naaim_exposure.csv", "naaim_validation.csv", "taa_prices.csv"],
}

# Per-algorithm ticker roles.
_TICKERS = {
    "equity": "SPY",  # baseline equity allocation
    "cash": "BIL",  # defensive leg (T-bills)
}

NAAIM_DEFENSIVE_BELOW = 20.0  # spec threshold

NAAIM_MODE_REGISTRY = {
    "naaim": {
        "tickers": dict(_TICKERS),
        "label": "NAAIM regime rule: NAAIM < 20 -> BIL, else SPY",
        "citation": (
            "Aggregators lane spec (2026): weekly NAAIM Exposure Index "
            "below 20 -> defensive (T-bills); otherwise baseline equity."
        ),
    },
}
MODE_REGISTRY = NAAIM_MODE_REGISTRY


def _load_naaim():
    df = pd.read_csv(NAAIM_CSV, parse_dates=["date"])
    df = df.sort_values("date").dropna(subset=["exposure"])
    return df.set_index("date")["exposure"].astype(float)


class NaaimRegime(Algo):
    """NAAIM Exposure Index regime switch: < 20 -> BIL, else SPY."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "NaaimRegime":
        key = mode.lower()
        if key not in NAAIM_MODE_REGISTRY:
            raise ValueError(f"Unknown NaaimRegime mode: {mode}")
        cfg = NAAIM_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return NaaimRegime(tickers=tickers, mode=key, **kwargs)

    def __init__(self, tickers, mode="naaim", threshold=NAAIM_DEFENSIVE_BELOW, **kwargs):
        super().__init__(**kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.threshold = float(threshold)
        self.equity = self.tickers["equity"]
        self.cash = self.tickers["cash"]
        self.investable = [self.equity, self.cash]
        self._naaim = None

    def _compute_daily_weights(self, prices_daily: pd.DataFrame):
        if self._naaim is None:
            self._naaim = _load_naaim()
        px = prices_daily[self.investable].sort_index()
        # B is SIGNAL-dated (house convention): B[t] is the decision made
        # at day t's close using the latest survey reading published by t.
        # The NAAIM reading is DATED Wednesday (survey taken at the
        # Wednesday market close) but PUBLISHED Thursday, so it is only
        # known at Thursday's close: ffill() the dated series, then
        # shift(1) so Wednesday's reading enters decisions from Thursday
        # onward. The runner (and main() below) applies B.shift(1), so the
        # position executes at the next trading day's open (Convention A):
        # the Wednesday reading first moves the book at Friday's open.
        # No lookahead: using it at Wednesday's close would credit
        # Thursday's full close-to-close return, including the
        # unimplementable overnight gap.
        known = self._naaim.reindex(px.index).ffill().shift(1)
        defensive = known < self.threshold
        B = pd.DataFrame(0.0, index=px.index, columns=self.investable)
        B.loc[defensive, self.cash] = 1.0
        B.loc[~defensive, self.equity] = 1.0
        # Before the first survey reading: no signal -> stay in cash
        # (never invent a position without data).
        no_signal = known.isna()
        B.loc[no_signal, self.equity] = 0.0
        B.loc[no_signal, self.cash] = 1.0
        return B, px

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        B_d, px = self._compute_daily_weights(prices_daily)
        # First day with an actual survey-driven signal.
        known = self._naaim.reindex(px.index).ffill()
        start = known.first_valid_index()
        px = px.loc[start:]
        B_d = B_d.loc[start:]
        X_d = px.pct_change().add(1.0).fillna(1.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


def _load_prices():
    df = pd.read_csv(TAA_PRICES, parse_dates=["Date"])
    df = df.set_index("Date").sort_index()
    return df


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("NAAIM REGIME RULE validation")
    print("=" * 72)
    prices = _load_prices()
    rows = []
    for mode in NAAIM_MODE_REGISTRY:
        algo = NaaimRegime.from_registry(mode)
        print(f"\n>>> Running: {mode}")
        # Mirror the runner: weekday-only frame (taa_prices.csv carries
        # weekend rows that are NaN for SPY/BIL; the runner dropna's them
        # before calling run()).
        px = prices[algo.investable].dropna(axis=0, how="any")
        res = algo.run(px)
        # Runner convention: B is signal-dated (decision at day t's close),
        # so positions are executed with B.shift(1) -- the Wednesday NAAIM
        # reading drives the position from the next trading day's open.
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        n_def = int((res.B[algo.cash] > 0.5).sum())
        n_days = len(res.B)
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | "
            f"defensive {n_def}/{n_days} days ({n_def / n_days:.1%})"
        )
        # Baseline: buy-and-hold SPY over the same weekday window.
        bh = (1 + px[algo.equity].pct_change().fillna(0.0)).cumprod()
        bh_stats = compute_stats(bh)
        print(
            f"Baseline B&H {algo.equity}: CAGR {bh_stats['CAGR']:.2%} | "
            f"Sharpe {bh_stats['Sharpe']:.2f} | "
            f"MaxDD {bh_stats['MaxDD']:.2%}"
        )
        rows.append(
            {
                "mode": mode,
                "CAGR": stats["CAGR"],
                "Sharpe": stats["Sharpe"],
                "MaxDD": stats["MaxDD"],
                "start": str(equity.index[0].date()),
                "end": str(equity.index[-1].date()),
                "defensive_frac": n_def / n_days,
                "bh_spy_CAGR": bh_stats["CAGR"],
                "bh_spy_Sharpe": bh_stats["Sharpe"],
                "bh_spy_MaxDD": bh_stats["MaxDD"],
            }
        )
    pd.DataFrame(rows).to_csv(os.path.join(DATA, "naaim_validation.csv"), index=False)
    print("\nWrote data/naaim_validation.csv")


if __name__ == "__main__":
    main()
