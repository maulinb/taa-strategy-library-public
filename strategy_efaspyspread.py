#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EFA-SPY spread momentum (time-series momentum on the dollar-neutral
EFA/SPY relative-strength spread).

SOURCE:
  - Saved: docs/literature/web/efaspyspread-quantpedia/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Practitioner blog: Quantpedia, early 2026. Spread-momentum research
    in the same family: (1) "Why Do US Stocks Outperform EM and EAFE
    Regions?" -- tests simple trend-following rules on SPY-vs-theme
    spreads (SPY vs IWM/IVE/EFA/EEM) with lags of 6 months to 3 years;
    rule: if the past X months of spread performance is positive, go long
    the spread next month (long SPY, short the theme ETF), else short the
    spread. SPY-vs-EM and SPY-vs-EAFE are the most trending spreads,
    especially at longer horizons; the flagged weakness is very high
    drawdown in all trend variants. (2) "Systematic Allocation in
    International Equity Regimes" -- time-series momentum on the EFA-SPY
    spread: pre-1990 multi-year trends, post-1990 a persistent
    long-SPY/short-EFA regime; intermediate lookbacks of 12-24 months
    give the best signal-responsiveness/noise balance (6M whipsaws, 36M
    lags regime turns).
  - Replication status: LABELED RECONSTRUCTION. The exact Quantpedia
    article text for the ROC/SMA spread-momentum piece was not
    retrievable at build time (quantpedia.com fetches timed out
    2026-10-13). This file implements the build spec: momentum on the
    dollar-neutral EFA-SPY spread, ROC and SMA variants, long the spread
    (long EFA / short SPY, 100%/-100% dollar-neutral) when spread momentum
    is positive and short the spread (short EFA / long SPY) otherwise.
    Signal lookback 12 months follows the related pieces' 12-24 month
    optimal window. Signal SERIES choice (EFA/SPY price ratio) and the
    monthly-rebalance convention are spec decisions, not paper quotes.
  - What we implemented: at each month-end, compute the spread value
    S_t = EFA_t / SPY_t (the value of a month-end-rebalanced
    dollar-neutral long-EFA/short-SPY book). ROC variant: signal = sign
    of the 12-month rate of change of S. SMA variant: signal = sign of
    (S_t - trailing 12-month SMA of S). Signal +1 -> {EFA: +1.0,
    SPY: -1.0}; signal -1 -> {EFA: -1.0, SPY: +1.0}. Positions held for
    the next month.
  - Deviations from the source family: (1) The related Quantpedia pieces
    frame the spread as long-SPY/short-EFA; our spec frames it as
    EFA-minus-SPY and goes long when EFA momentum leads -- the two are
    the same trade with flipped sign, documented here so the sign
    convention is unambiguous. (2) Sample is EFA-inception-bound
    (2001-08-27 ->) vs the posts' multi-decade windows; pre-2001
    multi-year EAFE trends are not in our sample. (3) Single 12M
    lookback per variant rather than the posts' lookback batteries.
  - Validation: no published per-variant numbers to replicate (source
    articles report lookback batteries, not this exact spec); see
    data/efaspy_spread_validation.csv for our measured figures.
    MEASURED (2026-10-13, 2002-08->2026-10-13): efaspy_roc +0.92% CAGR /
    0.11 Sharpe / -36.05% MaxDD; efaspy_sma +0.73% CAGR / 0.08 Sharpe /
    -28.03% MaxDD. Weak absolute returns with very large drawdowns --
    consistent with the source pieces' explicit warning that spread
    trend variants carry very high drawdowns, and with the post-1990
    regime being persistently long-SPY/short-EFA (the EFA-SPY spread
    drifts down for most of our sample, so the +1/long-spread side
    fights the secular trend).

ALGORITHM INTUITION:
  Relative strength between US and developed-ex-US equities trends in
  multi-year regimes (US secular leadership post-2008; EAFE leadership
  in the 1970s-80s and the 2003-2007 USD-weak phase). A dollar-neutral
  spread book isolates that relative trend from market beta: the trade
  is a pure bet on WHICH region leads, not on whether equities rise.
  Time-series momentum on the spread rides the prevailing leadership
  regime and flips at leadership turnarounds, which is when the
  cross-region rotation payoff is largest.

WHEN IT WORKS:
  Sustained leadership regimes -- the long post-2008 US-leadership run
  (strategy sits long SPY/short EFA, i.e. short the EFA-SPY spread, and
  harvests the drift), the 2003-2007 EAFE-leadership phase, the
  1970s-80s EAFE cycles in the longer source sample. Works when the
  leadership gap is wide and persistent so the 12M filter stays on the
  right side.
  [regime reasoning consistent with the source pieces]

WHEN IT DOESN'T:
  Leadership whipsaws: the spread reverses faster than the 12M filter
  (e.g. sharp V-reversals at regime turns), where the rule flips late
  and eats the reversal both ways. Flat/mean-reverting spread periods
  where neither region leads produce churn around zero. The source
  pieces explicitly flag very high drawdowns in all trend variants.
  [from the related source pieces]

PAPER-UNIQUE ITEMS:
  - Spread is defined EFA-minus-SPY (long EFA/short SPY when spread
    momentum positive); the Quantpedia "why do US stocks outperform"
    piece frames the mirror image (long SPY/short EFA on positive
    momentum). Same trade, flipped sign -- do not "fix" the sign to
    match that piece.
  - "Dollar-neutral" here means equal 100%/-100% dollar legs, NOT
    currency hedging.
  - Two variants share the spread series but differ in filter: ROC-12M
    (pure 12M return sign) vs SMA-12M (level vs trailing mean). The SMA
    variant is slower to flip after long trends because the mean must
    catch up to the level.
  - No absolute-momentum filter and no cash leg: the book is always
    200% gross invested (100% long / 100% short), matching the
    spec's "long spread ... and vice versa" (never flat).

DRAWDOWN ANATOMY:
  - Episode: 2008-2009 GFC leadership flip (observed in our backtest:
    worst drawdown peak 2008-10-27 -> trough 2013-10-31, -36.05% ROC /
    -28.03% SMA).
    Cause: violent leadership reversal -- EAFE collapsed harder than
    the US into the 2008 trough, then the 2009 rebound favored the US;
    the 12M filter was caught on the wrong side of the turn.
    Mechanism: spread momentum stayed negative (pro-EFA signal) into a
    period where US equities led the rebound; the -100%/+100% gross
    book amplifies the mistimed regime bet ~2x vs a 100% book.
    Lesson: the spread book has no market hedge -- at leadership turns
    it behaves like 2x the wrong region.
    [observed in our sample; dated from the validation CSV]
  - Episode: source pieces' warning (paraphrased): trend variants on
    these spreads carry very high drawdowns across all lookbacks --
    expect the worst episodes at secular leadership turnarounds.
    [from the related source pieces]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NOT edited by this build;
    add a row via the maintainer's process)
  - Full library run: data/final_summary_report.csv (after next full run)
  - Strategy-specific: data/efaspy_spread_validation.csv (written by __main__)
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
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["EFA", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["efaspy_spread_validation.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

# ============================================================
# EFA-SPY SPREAD MOMENTUM MODE REGISTRY
# ============================================================
EFASPY_MODE_REGISTRY = {
    "efaspy_roc": {
        "label": "EFA-SPY spread momentum, 12M ROC, dollar-neutral long/short",
        "tickers": {
            "efa": "EFA",
            "spy": "SPY",
        },
        "variant": "roc",
        "lookback_months": 12,
        "citation": (
            "Quantpedia (early 2026) spread-momentum family: 12-24M "
            "lookbacks optimal on the EFA-SPY spread; rule = long spread "
            "on positive trailing spread momentum, short spread otherwise."
        ),
    },
    "efaspy_sma": {
        "label": "EFA-SPY spread momentum, 12M SMA crossover, dollar-neutral long/short",
        "tickers": {
            "efa": "EFA",
            "spy": "SPY",
        },
        "variant": "sma",
        "lookback_months": 12,
        "citation": (
            "Quantpedia (early 2026) spread-momentum family, SMA variant: "
            "long the EFA-SPY spread when its level exceeds its trailing "
            "12M average, short otherwise."
        ),
    },
}

MODE_REGISTRY = EFASPY_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"EFASpySpread": ["efaspy_roc", "efaspy_sma"]}


class EFASpySpread(Algo):
    """Time-series momentum on the dollar-neutral EFA/SPY spread.

    Long/short book by design (see module docstring): the strategy is
    NEVER flat -- signal +1 holds {EFA: +1, SPY: -1}, signal -1 holds
    {EFA: -1, SPY: +1}. The library is generally long-only; this file
    documents the exception explicitly per the build spec.
    """

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "EFASpySpread":
        key = mode.lower()
        if key not in EFASPY_MODE_REGISTRY:
            raise ValueError(f"Unknown EFA-SPY spread mode: {mode}")
        cfg = EFASPY_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return EFASpySpread(
            tickers=tickers,
            mode=key,
            variant=kwargs.pop("variant", cfg.get("variant", "roc")),
            lookback_months=kwargs.pop("lookback_months", cfg.get("lookback_months", 12)),
            **kwargs,
        )

    def __init__(self, tickers, mode="efaspy_roc", variant="roc", lookback_months=12, **kwargs):
        # W+1 month-end observations: W for the filter plus one to anchor it.
        super().__init__(min_history_months=lookback_months + 1, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.variant = variant
        self.lookback_months = int(lookback_months)
        self.efa = self.tickers["efa"]
        self.spy = self.tickers["spy"]
        self.universe = [self.efa, self.spy]
        self.investable = sorted(set(self.universe))

    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.universe]
        # Month-end closes (paper convention: end-of-month observations).
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).ffill()
        # Spread value: EFA/SPY price ratio == value of a month-end
        # rebalanced dollar-neutral long-EFA/short-SPY book.
        spread = prices_m[self.efa] / prices_m[self.spy]
        W = self.lookback_months

        cols = self.investable
        B = pd.DataFrame(0.0, index=prices_m.index, columns=cols)

        if self.variant == "roc":
            # 12M rate of change of the spread value; needs W+1 points.
            mom = spread / spread.shift(W) - 1.0
            for i, date in enumerate(prices_m.index):
                if i < W or pd.isna(mom.iloc[i]):
                    continue  # warmup: not enough spread history
                sig = 1.0 if mom.iloc[i] > 0 else -1.0
                B.loc[date, self.efa] = sig * 1.0
                B.loc[date, self.spy] = -sig * 1.0
        elif self.variant == "sma":
            # Spread level vs its trailing W-month simple moving average.
            sma = spread.rolling(W, min_periods=W).mean()
            for i, date in enumerate(prices_m.index):
                if i < W - 1 or pd.isna(sma.iloc[i]):
                    continue  # warmup
                sig = 1.0 if spread.iloc[i] > sma.iloc[i] else -1.0
                B.loc[date, self.efa] = sig * 1.0
                B.loc[date, self.spy] = -sig * 1.0
        else:
            raise ValueError(f"Unknown variant: {self.variant}")
        return B

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)
        first_sig = monthly_weights.index[monthly_weights.abs().sum(axis=1) > 1e-12]
        if len(first_sig) == 0:
            raise ValueError("No valid signals -- insufficient history")
        start_date = first_sig[0]
        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        combined = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined).ffill().reindex(px.index).fillna(0.0).reindex(columns=self.investable)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    cfg = EFASPY_MODE_REGISTRY["efaspy_roc"]
    universe = list(cfg["tickers"].values())
    print("Loading TAA prices for", universe, flush=True)
    px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).sort_index()
    prices = px[universe]

    rows = []
    for mode in EFASPY_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = EFASpySpread.from_registry(mode)
            res = algo.run(prices)
            # Convention A: B_d[t] holds the month-end-t decision; the
            # runner applies the 1-day execution lag via shift(1). Using
            # res.equity directly would earn the signal day's own return
            # (1-day lookahead).
            port = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
            equity = (1 + port).cumprod()
            s = compute_stats(equity)
            # Worst drawdown episode dating (for DRAWDOWN ANATOMY).
            roll_max = equity.cummax()
            dd = equity / roll_max - 1.0
            trough = dd.idxmin()
            peak = equity.loc[:trough].idxmax()
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  ({s['Start']} -> {s['End']})"
            )
            print(f"  worst DD: peak {peak.date()} -> trough {trough.date()} ({dd.min():.2%})")
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "start": str(s["Start"]),
                    "end": str(s["End"]),
                    "dd_peak": str(peak.date()),
                    "dd_trough": str(trough.date()),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "Sharpe": None, "MaxDD": None, "error": str(e)})
    out_path = os.path.join(DATA, "efaspy_spread_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
