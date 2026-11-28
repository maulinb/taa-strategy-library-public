#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CORRELATION ACCELERATION — one-day SPY hedge (Mesicek / Quantpedia, 2026-11-06).

Average the 36 pairwise correlations of the nine Select Sector SPDRs over
20 and 60 trading days. When corr20 > X * corr60 at the close of day t,
the next session's SPY weight in the overlay is 0 (a -1 hedge on a +1
SPY book, not stacked). Otherwise the book is +1 SPY. Cash earns 0 while
flat, matching the article's combined-return identity.

SOURCE:
  - Article: David Mesicek, "Correlation Acceleration: Detecting Market
    Stress Through Rising ETF Correlations", Quantpedia, 6 November 2026.
    https://quantpedia.com/correlation-acceleration-detecting-market-stress-through-rising-etf-correlations/
    (full text read 2026-11-08).
  - Replication status: RULE REPLICATION of the published Sector 20-vs-60
    one-day overlay. Headline threshold is frozen at X=1.15, the midpoint
    of the article's 1.12-1.25 region, chosen before this backtest was
    run. X=1.17 and X=1.19 are the article's strongest cumulative points
    and are NOT the headline.
  - What was implemented: daily Pearson correlations of simple returns on
    XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY. corr20 and corr60 are the
    means of the 36 upper-triangle pairs. Signal at close t sets the SPY
    weight earned on t+1. Overlay: weight 1 or 0. Standalone diagnostic:
    weight -1 or 0. No stacking (the weight is never below -1).
  - Deviations: (D1) Yahoo adjusted closes vs the article's EODHD feed.
    (D2) The article does not state the sample start or end. Ours starts
    on the first day all nine sectors have a finite 60-day correlation
    (sectors begin 1998-12-22) and runs through the cache end. (D3) Flat
    days earn 0, because the article defines
    combined_return = SPY_return + strategy_return with strategy_return
    equal to 0 or -SPY_return. A BIL-flat mode is a separate labeled
    variant. (D4) No borrow fee on the standalone short. (D5) No
    transaction costs (the article's table does not mention costs).
    (D6) If corr60 is negative the inequality is applied as written; no
    sign filter was added.
  - Duplicate check (AGENT_PROCEDURES §4.1 step 6): searched
    data/paper_algorithm_map.csv and strategy_correlation.py. That file
    is Varadi minimum-correlation, Roncalli equal-risk-contribution, and
    Choueifaty maximum-diversification: rank a multi-asset book by
    trailing correlation and hold the low-correlation names. This file
    is a binary SPY overlay. The signal is the mean of the 36 pairwise
    sector correlations over 20 days versus 60 days, compared with a
    frozen threshold. Different paper (Mesicek / Quantpedia, 2026-11-06),
    different portfolio, different holding rule. Not a parameter variant.
    Not folded into strategy_correlation.py.
    strategy_corrregime.py is also a different engine: it gates a
    multi-asset book on the average pairwise correlation of equities
    (systemic above 0.85, calm below 0.55) and then rotates sectors or
    holds 60/40. This file is a one-day SPY hedge when the 20-day sector
    correlation exceeds 1.15 times the 60-day correlation. Not folded.
  - Data helper: research/sandbox/litscan_common.py is the one
    Yahoo-then-FMP path (§8.5, §8.8), not an import of another
    strategy's engine (§4.1 step 6).
  - PDF: the article is an HTML page, not a downloadable paper.
    Citation and URL are in SOURCE. No PDF was committed.
  - Published Sector 20-vs-60 overlay (article table; SPY row and X=1.15):
      SPY cumulative 823.00%, MaxDD -55.08%, vol 18.94%, Sharpe 0.52.
      X=1.15 cumulative 923.97%, MaxDD -39.44%, vol 17.17%, Sharpe 0.58.
  - Validation (Yahoo, 1999-03-23 to 2026-11-06, n=6951):
      overlay X=1.15 CAGR 9.08%, vol 17.38%, Sharpe 0.587, MaxDD -38.12%.
      Published X=1.15: Sharpe 0.58, vol 17.17%, MaxDD -39.44%
      (cumulative 923.97%; dates not stated, so cumulative is not compared).
      SPY on the same dates: Sharpe 0.514, vol 19.19%, MaxDD -55.19%
      vs published 0.52 / 18.94% / -55.08%.
    Verdict: MATCH on Sharpe, volatility, and max drawdown for the
    frozen X=1.15 cell and for SPY. The X=1.12-1.25 region is also
    the better part of our grid, as in the article.

ALGORITHM INTUITION:
  When sectors that usually move differently start moving together faster
  than they have over the last quarter, the market is trading one factor
  instead of nine. The rule steps out of SPY for a single day after that
  acceleration is large. It is a hedge overlay, not a claim that the next
  day will be down.

WHEN IT WORKS:
  Sharp correlation spikes that line up with equity selloffs, so the
  one-day flat skips a down day. The article finds this only once the
  threshold is in the 1.12-1.25 region; lower thresholds hedge too often
  and give up the equity drift.

WHEN IT DOESN'T:
  Correlation also spikes in rallies and around macro prints. A one-day
  flat then misses an up day. Low thresholds (near 1.00) do this
  constantly. The article's own X=1.00 overlay compounds to 118% against
  SPY's 823%.

PAPER-UNIQUE ITEMS:
  - Universe: nine sector ETFs for the signal; SPY for the position.
  - Windows: 20 and 60 trading days. The 10/60 and 60/252 checks in the
    article are not the reported table and are not implemented.
  - Headline threshold: X=1.15, frozen. The full 1.00-1.25 grid is
    printed by main() and is not used to pick a winner.
  - Hold: one session, refreshed if the signal is still true. Cap -1.
  - Flat cash return: 0 in the headline (article identity).
  - Rebalance: every day the signal is evaluated; position changes at
    the next close-to-close return.

DRAWDOWN ANATOMY:
  (observed, overlay X=1.15):
  1. 2007-06-04 to 2009-03-09, -38.12%, recovered 2010-01-05.
     A one-day hedge does not step out of a grinding bear.
  2. 2000-03-24 to 2002-10-09, -36.36%, recovered 2003-12-29.
     Same mechanism at the start of the sample.
  3. 2020-01-17 to 2020-03-23, -33.11%, recovered 2020-08-05.
     The March 2020 crash is faster than a one-day signal can dodge.
  SPY's max drawdown on this window is -55.19%. The overlay cut it
  to -38.12%, in line with the article's -55.08% versus -39.44%.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv, file strategy_corraccel.py
    (key on the name, not the row number).
  - Validation script: python3 strategy_corraccel.py
  - Spec: docs/specs/strategy_corraccel.md
  - Source capture: docs/literature/mesicek_2026_corraccel/source.md
  - Frozen-panel check: tests/test_corraccel.py against
    tests/fixtures/promote_nov9/ (Yahoo adjusted closes through 2026-10-30).

MAINTENANCE NOTE FOR AI AGENTS: This file follows the TAA Strategy Library standard.
If you modify the strategy logic, thresholds, universe, rebalancing rules, or data sources,
you MUST update the SOURCE, PAPER-UNIQUE ITEMS, and WHERE TO FIND RESULTS sections above.
Stale documentation is worse than no documentation. When in doubt, mark a section as
"needs review" rather than leaving it incorrect. See docs/AGENT_PROCEDURES.md for the
full procedural guide.
"""

from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd

_ROOT = os.path.dirname(os.path.abspath(__file__))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
# Shared Yahoo-then-FMP helper. Not an engine import of another strategy.
_SANDBOX = os.path.join(_ROOT, "research", "sandbox")
if _SANDBOX not in sys.path:
    sys.path.insert(0, _SANDBOX)

from litscan_common import (  # noqa: E402
    algo_result_from_weights,
    fmp_report,
    fmt_perf,
    load_etf,
    names_from_tickers,
    perf,
    runner_simple_returns,
)

from algo import Algo  # noqa: E402

SECTORS = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]
HEADLINE_X = 1.15

CORRACCEL_MODE_REGISTRY = {
    "overlay_x115": {
        "tickers": {"spy": "SPY", **{f"s{i}": s for i, s in enumerate(SECTORS)}},
        "params": {"x": HEADLINE_X, "kind": "overlay", "flat": "zero"},
        "description": "SPY overlay, frozen X=1.15, flat earns 0. Headline.",
    },
    "overlay_x112": {
        "tickers": {"spy": "SPY", **{f"s{i}": s for i, s in enumerate(SECTORS)}},
        "params": {"x": 1.12, "kind": "overlay", "flat": "zero"},
        "description": "SPY overlay at the low edge of the article's region, X=1.12.",
    },
    "standalone_x115": {
        "tickers": {"spy": "SPY", **{f"s{i}": s for i, s in enumerate(SECTORS)}},
        "params": {"x": HEADLINE_X, "kind": "standalone", "flat": "zero"},
        "description": "Standalone one-day short diagnostic at X=1.15. Not the hedge.",
    },
    "overlay_x115_bil": {
        "tickers": {"spy": "SPY", "cash": "BIL", **{f"s{i}": s for i, s in enumerate(SECTORS)}},
        "params": {"x": HEADLINE_X, "kind": "overlay", "flat": "bil"},
        "description": "Labeled variant: flat days earn BIL instead of 0.",
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CorrAccel": ["overlay_x115", "overlay_x112", "standalone_x115", "overlay_x115_bil"]}

DATA_SOURCES = {
    "yahoo": ["SPY", "BIL", *SECTORS],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["data/litscan_20261108_prices.csv"],
}


def _pair_mean(rets: pd.DataFrame, window: int) -> pd.Series:
    cols = list(rets.columns)
    acc = None
    n = 0
    for i in range(len(cols)):
        for j in range(i + 1, len(cols)):
            c = rets[cols[i]].rolling(window).corr(rets[cols[j]])
            acc = c if acc is None else acc + c
            n += 1
    if n != 36:
        raise RuntimeError(f"expected 36 pairs, got {n}")
    return acc / n


def signals(prices: pd.DataFrame, x: float) -> pd.Series:
    """True on decision date t when corr20 > x * corr60. Needs all nine sectors."""
    px = prices[SECTORS].dropna(how="any")
    rets = px.pct_change()
    c20 = _pair_mean(rets, 20)
    c60 = _pair_mean(rets, 60)
    # NaN until both windows exist. A False during warmup would look like
    # "hold SPY", which is a decision the signal has not made yet.
    valid = c20.notna() & c60.notna()
    sig = pd.Series(np.where(valid, c20 > x * c60, np.nan), index=c20.index)
    return sig


def decision_weights(prices: pd.DataFrame, x: float, kind: str = "overlay", flat: str = "zero") -> pd.DataFrame:
    """Weights known at the close of day t. The runner shifts once.

    A hedge signal of 1 sets SPY's decision weight to 0 (overlay) or -1
    (standalone) on that same date. NaN until both correlations exist.
    """
    sig = signals(prices, x)
    finite = sig.notna()
    hedge = finite & (sig == 1)
    if kind == "overlay" and flat == "zero":
        spy = pd.Series(np.where(finite, np.where(hedge, 0.0, 1.0), np.nan), index=sig.index)
        return pd.DataFrame({"SPY": spy})
    if kind == "overlay" and flat == "bil":
        spy = pd.Series(np.where(finite, np.where(hedge, 0.0, 1.0), np.nan), index=sig.index)
        bil = pd.Series(np.where(finite, np.where(hedge, 1.0, 0.0), np.nan), index=sig.index)
        return pd.DataFrame({"SPY": spy, "BIL": bil})
    if kind == "standalone":
        spy = pd.Series(np.where(finite, np.where(hedge, -1.0, 0.0), np.nan), index=sig.index)
        return pd.DataFrame({"SPY": spy})
    raise ValueError(f"unknown kind={kind} flat={flat}")


def compute_returns(prices: pd.DataFrame, x: float, kind: str = "overlay", flat: str = "zero") -> pd.Series:
    """Runner returns: one shift of the decision weights. No inner shift."""
    weights = decision_weights(prices, x, kind, flat)
    result = algo_result_from_weights(prices, weights)
    out = runner_simple_returns(result)
    out.name = f"{kind}_x{x:.2f}"
    return out


class CorrAccel(Algo):
    """One-day correlation-acceleration SPY hedge."""

    SELF_LOADING = True

    def __init__(self, mode: str = "overlay_x115"):
        super().__init__()
        if mode not in CORRACCEL_MODE_REGISTRY:
            raise ValueError(f"Unknown corraccel mode: {mode}")
        self.mode = mode
        cfg = CORRACCEL_MODE_REGISTRY[mode]
        self.params = dict(cfg["params"])
        self.tickers = dict(cfg["tickers"])

    @staticmethod
    def from_registry(mode, **kwargs):
        if mode not in CORRACCEL_MODE_REGISTRY:
            raise ValueError(f"Unknown corraccel mode: {mode}")
        cfg = CORRACCEL_MODE_REGISTRY[mode].copy()
        cfg["params"] = cfg["params"].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        for k, v in kwargs.items():
            if k in cfg["params"]:
                cfg["params"][k] = v
        obj = CorrAccel(mode=mode)
        obj.params = cfg["params"]
        obj.tickers = cfg["tickers"]
        return obj

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        if prices_daily is None:
            from data.ensure_cache import ensure_cache

            ensure_cache("litscan_20261108_prices.csv")
            prices_daily = load_etf(names_from_tickers(self.tickers))
        weights = decision_weights(prices_daily, **self.params)
        result = algo_result_from_weights(prices_daily, weights, initial_wealth)
        result.mode = self.mode
        return result

    def run(self, prices: pd.DataFrame | None = None):
        """Runner contract: return the AlgoResult (B/X) from run_daily_direct.

        (2026-11-10) run() used to wrap the result in a bare CorrAccelResult
        object with .returns/.stats but no .B/.X, which the runner reads at
        run_all_strategies.py:1614-1615. The wrapper is gone; main() now
        computes its stats from the AlgoResult instead.
        """
        return self.run_daily_direct(prices)


def main():
    print("=" * 78)
    print("CORRELATION ACCELERATION — Mesicek / Quantpedia, 2026-11-06")
    print("Headline is frozen X=1.15 (midpoint of the published 1.12-1.25 region).")
    print("Published overlay X=1.15: cum 923.97%, MaxDD -39.44%, vol 17.17%, Sharpe 0.58")
    print("Published SPY: cum 823.00%, MaxDD -55.08%, vol 18.94%, Sharpe 0.52")
    print("=" * 78)
    px = load_etf(names_from_tickers(CORRACCEL_MODE_REGISTRY["overlay_x115_bil"]["tickers"]))
    spy = px["SPY"].dropna().pct_change().dropna()
    print("SPY buy-hold on cache: " + fmt_perf(perf(spy)))
    # Common window with the signal, for a fair SPY comparison.
    sig = signals(px, HEADLINE_X)
    spy_w = spy.reindex(sig.index).where(sig.shift(1).notna()).dropna()
    print("SPY on overlay dates:  " + fmt_perf(perf(spy_w)))
    for mode in CORRACCEL_MODE_REGISTRY:
        res = CorrAccel.from_registry(mode).run(px)
        print(f"{mode}: {fmt_perf(perf(runner_simple_returns(res).dropna()))}")
    print("\nOverlay grid X=1.00..1.25 (diagnostic, not a selection):")
    print(f"{'X':>6} {'CAGR':>8} {'MaxDD':>8} {'Sharpe':>8} {'vol':>8} {'time_flat':>10}")
    base = px["SPY"].pct_change()
    for i in range(0, 26):
        x = 1.0 + i * 0.01
        r = compute_returns(px, x, "overlay", "zero")
        st = perf(r)
        flat = float((r.dropna() == 0).mean()) if r.notna().any() else np.nan
        print(
            f"{x:6.2f} {st['cagr'] * 100:8.2f} {st['maxdd'] * 100:8.2f} {st['sharpe']:8.3f} {st['vol'] * 100:8.2f} {flat * 100:9.1f}%"
        )
    # Silence unused in case base is useful for a reader diff.
    _ = base
    filled = fmp_report()
    print("FMP filled:", filled if filled else "none")


if __name__ == "__main__":
    main()
