#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QUARANTINED MODES (Oct 31, 2026): 52wkhigh_longshort moved to research/sandbox/sandbox_strategy_52wkhigh.py — see QUARANTINE.md. Kept modes of this file stay in the root library.

52-WEEK HIGH MOMENTUM (George & Hwang 2004) on S&P 500 point-in-time members.

Academic basis: Thomas J. George & Chuan-Yang Hwang (2004), "The 52-Week
High and Momentum Investing", Journal of Finance 59(5). The paper shows
that a stock's nearness to its 52-week high — the ratio of the current
price to the highest price over the prior 12 months — explains a large
portion of the profits from momentum investing. Near-high decile stocks
outperform far-from-high decile stocks by ~0.45%/month (~5.4%/yr,
long-short) in the paper's 1963-2001 sample; the 52-week-high signal
dominates and improves upon the forecasting power of past returns (both
individual and industry momentum), survives size/BM/industry controls,
and — unlike raw momentum — its forecast returns do NOT reverse in the
long run.

SOURCE:
  - Paper: George & Hwang (2004), "The 52-Week High and Momentum
    Investing", Journal of Finance 59(5), pp. 313-336.
  - Status: verified rules (price / trailing-52-week-max sort; decile
    long/short; 1963-2001 CRSP sample, ex penny stocks).
  - What we implemented: monthly cross-sectional sort of S&P 500 PIT
    members on price / max(close, prior 252 trading days); long-only
    top-decile / top-30 variants plus a dollar-neutral long-short
    (top decile long / bottom decile short), monthly rebalance.
  - Our deviations: (D1) paper holds 6 months (overlapping); we rebalance
    monthly (K=1) for comparability with the library's other stock
    pickers — documented, and the paper's own Table shows the effect is
    not holding-period-sensitive. (D2) Universe is S&P 500 PIT large-caps
    (paper: all CRSP ex <$5 / bottom NYSE-size decile). (D3) No 1-month
    formation skip — the paper's ratio uses the current price with no
    skip, and we follow the paper (documented choice). (D4) Paper is
    gross of costs; ours too.
  - Validation: paper's long-short high-minus-low decile ~0.45%/mo
    (~5.4%/yr, t~4.6) on 1963-2001 CRSP. Ours on S&P 500 PIT
    1996-01-31 -> 2026-10-09: longshort -7.53% / -0.56 / -91.73% CAGR/
    Sharpe/MaxDD; top10 9.06% / 0.53 / -48.12%; top30 9.71% / 0.58 /
    -48.89%. DOCUMENTED NON-REPLICATION of the paper's long-short
    claim on this universe/window — the D10-minus-D1 next-month spread
    is -0.84%/mo in aggregate. BUT the effect is violently
    regime-dependent: pre-publication window 1996-2003 spread -1.29%/mo,
    2004-2012 -3.04%/mo, 2013-2026 +1.94%/mo (D10 +3.59%/mo vs D1
    +1.66%/mo). So the anomaly is DEAD-to-inverted on large-cap PIT
    1996-2012 and STRONGLY alive 2013-2026. Candidate explanations:
    (a) universe mismatch — paper is all-CRSP, ours is S&P 500
    large-caps only; (b) coverage gap — delisted historical
    constituents (the far-from-high names that went to zero) cannot be
    picked or shorted, which flatters the D1 long leg and starves the
    short leg of its best names, biasing the LS spread downward;
    (c) post-publication decay through 2012 followed by re-emergence.
    Kept as an honest negative/conditional result per library policy:
    the long-only modes are the usable construction here.
  - Coverage caveat: the price panel holds ~503 tickers (survivors +
    current members); delisted historical constituents without price
    history cannot be picked, which flatters all stock-picker modes
    (documented data-coverage gap, direction ambiguous but likely upward
    for momentum: missing bankruptcies = dodged losers).

ALGORITHM INTUITION:
  Bets on anchoring bias: investors use the salient 52-week high as a
  reference point and underreact to good news that would push a price
  through it; the underreaction is corrected over subsequent months,
  generating continuation. Unlike raw past-return momentum, the signal
  is a level relative to a personal anchor, so it carries information
  orthogonal to 12-1 momentum and does not mechanically load on
  factor-premium reversals (why the paper finds no long-run reversal).

WHEN IT WORKS:
  2013-2026: the near-high decile earned +3.59%/mo vs +1.66%/mo for the
  far-from-high decile (+1.94%/mo spread) — the anchoring mechanism the
  paper describes, alive and well in the recent large-cap regime.
  News-driven trending markets where underreaction is the binding
  friction; near-high stocks are by construction in uptrends, so the
  long-only variant participates fully in melt-ups.

WHEN IT DOESN'T:
  1996-2012 the spread was inverted (-1.29%/mo pre-2004, -3.04%/mo
  2004-2012): far-from-high large caps rebounded harder than near-high
  names kept grinding. Sharp V-reversals / momentum crashes (2009
  rebound, Mar-2020 snapback) also punish the long-short leg, which
  holds the prior crash's losers short into the snapback. The
  longshort mode is unusable on this universe/window (-7.53% CAGR,
  -91.73% MaxDD) — documented non-replication, kept for honesty.

PAPER-UNIQUE ITEMS:
  - Signal = current price / max price over prior 52 weeks (252 trading
    days) — NOT a past-return sort. This is the whole paper: the ratio
    dominates raw 12-1 momentum in joint sorts.
  - No formation skip in the paper (the ratio is dated at formation);
    we follow the paper (D3).
  - Paper holds 6 months (overlapping); we rebalance monthly (D1).
  - Paper's result is a decile high-minus-low spread; our longshort mode
    is the faithful analog (dollar-neutral, +0.5/-0.5 per decile leg).

DRAWDOWN ANATOMY (top10 long-only, measured 1996-01-31 -> 2026-10-09;
  the longshort mode's -91.73% MaxDD is a strategy-level failure from
  the inverted 1996-2012 spread, not a single episode):
  - Episode 1: peak 2007-10-10, trough 2009-03-09, -48.12%, recovered
    2012-10-04. Cause: GFC — near-high names in Oct-2007 were
    financials/energy at cycle highs; the book rode them down. Mechanism:
    long-only momentum has no hedge; absolute losses accumulated.
    [observed]
  - Episode 2: peak 2020-02-18, trough 2020-03-23, -32.79%, recovered
    2020-07-20. Cause: COVID crash — near-high cyclicals/travel fell
    hardest. Mechanism: whipsaw; monthly rebalance could not rotate.
    [observed]
  Lesson: long-only 52-week-high momentum inherits the index's
  drawdowns at 1:1 — the signal adds no downside protection, only
  selection. The long-short spread's failure 1996-2012 is the deeper
  lesson: the anomaly is regime-conditional on this universe.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: run `python3 strategy_52wkhigh.py` (validation
    output below, incl. decile monotonicity check)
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

import os

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from data.investable_universe import members_on
from result import AlgoResult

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
DATA = os.path.join(HERE, "data")
CLOSE_CACHE = os.path.join(DATA, "sp500_prices.parquet")  # 1995+ daily closes

LOOKBACK_TRADING_DAYS = 252  # 52-week high window (paper: trailing 52 weeks)


# ============================================================
# MODE REGISTRY
# ============================================================
MODE_REGISTRY = {
    "52wkhigh_top10": {
        "label": "52-week-high momentum, long top decile (~50 stocks), monthly rebalance",
        "citation": "George & Hwang (2004), JF 59(5): near-high decile "
        "outperforms far-from-high decile; long leg of the "
        "paper's high-minus-low spread.",
        "tickers": {"cash": None},  # long-only; uninvested weight sits in 0
        "n_long": "decile",
        "longshort": False,
    },
    "52wkhigh_top30": {
        "label": "52-week-high momentum, long top 30 by proximity, monthly rebalance (concentrated long-only)",
        "citation": "George & Hwang (2004): concentrated long leg of the near-high sort.",
        "tickers": {"cash": None},
        "n_long": 30,
        "longshort": False,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"Wk52HighAlgo": ["52wkhigh_top10", "52wkhigh_top30"]}


# ============================================================
# DATA LOADING
# ============================================================
_panel_cache = {}


def _load_panel():
    if "px" not in _panel_cache:
        px = pd.read_parquet(ensure_cache("sp500_prices.parquet")).sort_index()
        px.columns = [c.replace(".", "-") for c in px.columns]
        _panel_cache["px"] = px
    return _panel_cache["px"]


# ============================================================
# STRATEGY
# ============================================================
class Wk52HighAlgo(Algo):
    PRICE_TYPE = "absolute"
    PIT_MANAGED_UNIVERSE = True

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Wk52HighAlgo":
        key = mode.lower()
        if key not in MODE_REGISTRY:
            raise ValueError(f"Unknown 52wkhigh mode: {mode}")
        cfg = MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        return Wk52HighAlgo(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(
        self,
        mode="52wkhigh_top10",
        tickers=None,
        n_long="decile",
        longshort=False,
        index="sp500",
        lookback=LOOKBACK_TRADING_DAYS,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.mode = mode
        # Ticker ROLES live in config; logic never uses ticker literals.
        self.tickers = dict(tickers) if tickers else {}
        self.n_long = n_long
        self.longshort = bool(longshort)
        self.index = index
        self.lookback = int(lookback)
        self.investable = []
        self._diag = {}  # month-end -> dict (n_pit, n_long_names, decile_spread)

    # --------------------------------------------------------
    def _signal(self, px):
        """Price / trailing-252-trading-day max, evaluated at each month-end.

        No lookahead: the rolling max is strictly causal (min_periods =
        lookback, so the warmup is NaN, never zero-filled).
        """
        roll_max = px.rolling(self.lookback, min_periods=self.lookback).max()
        return px / roll_max.replace(0.0, np.nan)

    def _compute_monthly_weights(self, px_daily):
        px = px_daily
        # last-tradable-day labels (values unchanged; signal dates must be trading days)
        _td = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        px_m = px[px.notna().any(axis=1)].resample("ME").last()
        px_m = px_m.set_axis(px_m.index.to_period("M")).reindex(_td.to_period("M"))
        px_m.index = _td
        months = px_m.index
        _sig_m = self._signal(px).resample("ME").last()
        sig_m = _sig_m.set_axis(_sig_m.index.to_period("M")).reindex(_td.to_period("M"))
        sig_m.index = _td
        tickers = list(px.columns)
        self.investable = tickers
        B = pd.DataFrame(0.0, index=months, columns=tickers)

        for t in months:
            pit = set(members_on(self.index, t.date()))
            srow = sig_m.loc[t].dropna()
            cand = [c for c in srow.index if c in pit]
            if not cand:
                continue
            ranked = srow.loc[cand].sort_values(ascending=False)
            if self.n_long == "decile":
                n = max(1, len(ranked) // 10)
            else:
                n = min(int(self.n_long), len(ranked))
            top = ranked.head(n).index.tolist()
            w = pd.Series(0.0, index=tickers)
            if self.longshort:
                bot = ranked.tail(n).index.tolist()
                w.loc[top] = 0.5 / len(top)  # dollar-neutral (pead.py A5)
                w.loc[bot] = -0.5 / len(bot)
                self._diag[t] = {"n_pit": len(cand), "n_long": len(top), "n_short": len(bot)}
            else:
                w.loc[top] = 1.0 / len(top)
                self._diag[t] = {"n_pit": len(cand), "n_long": len(top)}
            B.loc[t] = w
        return B

    def compute_valid_start_date(self, prices_daily):
        # Binding constraint: `lookback` trading days of history before the
        # first scorable month-end, plus one month to trade the first signal.
        px = prices_daily
        sig_d = self._signal(px)
        first_ok = sig_d.notna().any(axis=1)
        first_sig_day = sig_d.index[first_ok][0]
        months = px[px.notna().any(axis=1)].resample("ME").last().index
        # first month-end at/after the first scorable day, then +1 month
        i0 = months.searchsorted(first_sig_day, side="left")
        start_m = months[min(i0 + 1, len(months) - 1)]
        months_d = prices_daily[prices_daily.notna().any(axis=1)].resample("ME").last().index
        return max(start_m, months_d[0])

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        if prices_daily is None:
            prices_daily = _load_panel()
        B_m = self._compute_monthly_weights(prices_daily)
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        # Convention A: B_d[t] = weights decided at close t; the runner's
        # B.shift(1) applies the one-day execution lag.
        B_d = B_m.reindex(px.index).ffill().fillna(0.0).reindex(columns=self.investable)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        px = _load_panel()
        return self.run_daily_direct(px)


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("52-WEEK HIGH MOMENTUM — validation vs George & Hwang (2004)")
    print("Paper: high-minus-low decile ~0.45%/mo (~5.4%/yr), 1963-2001;")
    print("       nearness-to-high dominates raw momentum, no long-run reversal.")
    print("=" * 72)
    for mode in MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        algo = Wk52HighAlgo.from_registry(mode)
        res = algo.run(None)
        # Standalone: lag explicitly (no runner shift).
        eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()
        stats = compute_stats(eq)
        # warmup check: no NaN / nonzero weights before the valid start
        B = res.B
        pre = B.loc[: res.equity.index[0] - pd.Timedelta(days=1)]
        diag = algo._diag
        avg_names = np.mean([d["n_long"] for d in diag.values()]) if diag else float("nan")
        avg_pit = np.mean([d["n_pit"] for d in diag.values()]) if diag else float("nan")
        print(
            f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {stats['CAGR']:.2%}  Sharpe {stats['Sharpe']:.2f}  "
            f"MaxDD {stats['MaxDD']:.2%}  avg pit {avg_pit:.0f}  "
            f"avg longs {avg_names:.1f}  pre-start nonzero wts "
            f"{int((pre.abs().sum(axis=1) > 1e-12).sum())}",
            flush=True,
        )
    # Decile monotonicity diagnostic (paper's core claim): next-month return
    # by proximity decile over the full window.
    print("\nDecile monotonicity check (next-month avg return by signal decile):")
    algo = Wk52HighAlgo.from_registry("52wkhigh_top10")
    px = _load_panel()
    px_m = px[px.notna().any(axis=1)].resample("ME").last()
    sig_m = algo._signal(px).resample("ME").last()
    fwd = px_m.pct_change(fill_method=None).shift(-1)
    dec_rets = []
    for t in sig_m.index[:-1]:
        srow = sig_m.loc[t].dropna()
        pit = set(members_on("sp500", t.date()))
        cand = [c for c in srow.index if c in pit]
        if len(cand) < 50:
            continue
        r = srow.loc[cand].rank(pct=True)
        fr = fwd.loc[t].reindex(cand).dropna()
        r = r.reindex(fr.index)
        dec = (r * 10).clip(1, 10).astype(int)
        dec_rets.append(fr.groupby(dec).mean())
    dec_rets = pd.concat(dec_rets, axis=1)
    means = dec_rets.mean(axis=1).sort_index()
    print("  decile: " + " ".join(f"D{i} {v:+.2%}" for i, v in means.items()))
    print(f"  D10-D1 spread: {(means[10] - means[1]):+.2%}/mo (paper ~+0.45%/mo)")


if __name__ == "__main__":
    main()
