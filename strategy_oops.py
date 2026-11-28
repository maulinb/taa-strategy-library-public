#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Larry Williams OOPS (Open into Opposite Price Side) pattern.

SOURCE:
  - Larry Williams, "Long-Term Secrets to Short-Term Trading" (Wiley,
    1999), Chapter on the OOPS pattern; also described in Williams'
    1979 writings on short-term trading methods.
  - URL: https://brameshtechanalysis.com/2012/11/24/oops-trading-system/
    (pattern description); https://ungeracademy.com/blog/we-tested-larry-williams-oops-pattern-the-results-might-surprise-you
    (independent DAX test of the setup)
  - Status: RULE ADAPTATION (intraday -> daily). Williams traded the
    OOPS intraday with stop orders: when the market opens below the
    prior day's low, place a buy stop AT the prior day's low; when it
    opens above the prior day's high, place a sell stop AT the prior
    day's high. The fill captures the gap reversal ("satisfying the
    OOPS"). We do not have intraday data, so we trade the daily
    adaptation: if SPY opens below the prior day's low, go long at
    the open (fading the gap immediately rather than waiting for the
    stop fill -- a slightly worse entry, disclosed); if SPY opens
    above the prior day's high, go short at the open (long-short
    mode) or stand aside (long-only mode). All positions are pure
    day trades, exited at the close the same day.
  - What we implemented:
      oops_long       - long-only: long at open when open < prior low,
                        exit at close; cash otherwise.
      oops_longshort  - long/short: long at open when open < prior low,
                        short at open when open > prior high, exit at
                        close; cash otherwise.
      oops_long_gap   - long-only with a minimum gap filter: only trade
                        when the gap exceeds 0.5% (filters tiny gaps
                        that are mostly noise).
  - Our deviations: (1) daily open-to-close adaptation of an intraday
    stop-order pattern (above). (2) SPY instead of S&P futures
    (tracks the same index). (3) 1-day holding by construction --
    Williams sometimes held longer, but the OOPS is defined as a
    day-trade reversal pattern. (4) No transaction costs modeled;
    with ~2-4% of days traded, costs are small but nonzero.
  - Validation: Williams never published aggregate backtest numbers
    for the OOPS (it is a discretionary pattern, not a system), so
    there is no published figure to replicate. The ungeracademy DAX
    test (2010-present) found the pattern marginal without filters.
    We report hit rate, mean trade return, and t-stat directly --
    the honest test is whether fading gaps has positive expectancy
    on SPY 1993-2026.
  - NOTE 2026-10-13: B now places each day's open-signal one row early (B[t-1]=pos[t]) so the runner's B.shift(1) credits the trade day's open-to-close return (was crediting the next day's unrelated move). main() now uses B.shift(1).

ALGORITHM INTUITION:
  Overnight gaps are usually overreactions -- earnings, macro news,
  or just illiquidGlobex repricing. When the market gaps beyond the
  prior day's entire range and then can't follow through, the
  overreaction snaps back. The OOPS fades the gap: buy the panic
  gap-down, short the euphoric gap-up. It's a bet that the open is
  the emotional extreme of the day, not the start of a new trend.

WHEN IT WORKS:
  In mean-reverting, news-driven chop where gaps fill the same day
  -- e.g. earnings seasons with knee-jerk reactions that reverse by
  the close. Works best when gaps are large (real overreaction) and
  volatility is elevated enough for the snap-back to cover costs.

WHEN IT DOESN'T:
  In trending markets where gaps are breakaways, not overreactions.
  The classic killer: a gap-down on genuinely terrible news (e.g.
  2008, March 2020) that keeps falling all day -- fading it catches
  a falling knife. The pattern also degrades as markets get more
  efficient: Williams himself noted OOPS setups became rarer with
  electronic trading (fewer overnight gaps in the index).

PAPER-UNIQUE ITEMS:
  - Gap defined against the prior day's RANGE (high/low), not just
    the close -- this is the defining OOPS feature vs generic
    gap-fade strategies.
  - Pure day trade: flat every night, no overnight risk.
  - The gap-size filter mode (0.5%) follows the ungeracademy finding
    that tiny gaps are noise.
  - What distinguishes this file: the ONLY library file trading
    overnight gaps as a reversal signal (grep 'oops' across
    strategy_*.py: no other hits).

DRAWDOWN ANATOMY (observed, 1993-2026):
  - Episode 1 (oops_long): peak 2008-10-24, trough 2008-12-01, -17.27%,
    recovered 2011-10-04. Cause: GFC gap-and-go cascade -- repeated
    gap-downs that kept falling intraday instead of snapping back.
    Mechanism: the strategy fades every gap-down; in a crash, gaps
    are breakaways, not overreactions, so it catches falling knives
    day after day. [observed]
  - Episode 2 (oops_longshort): peak 2008-10-24, trough 2022-10-07,
    -36.17%, NOT recovered by 2026-10-12. Cause: the short leg --
    fading gap-ups bleeds in grinding bull markets where gaps follow
    through. The long-short mode never recovered its GFC losses
    because the short side is structurally negative-expectancy on
    SPY (hit rate 48.7% vs 52.7% long-only). [observed]
  Lesson: the OOPS is a knife-catcher by design; position sizing
  (not modeled here) is how Williams survived the gap-and-go days.
  The short leg should be dropped -- long-only dominates on both
  return and drawdown.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for
    strategy_oops.py)
  - Full library run: data/final_summary_report.csv (after next run)
  - Strategy-specific: run `python3 strategy_oops.py`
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
from taa_common.loaders import read_french_rf

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["french_rf_daily.parquet", "turtle_etf_ohlc.parquet"],
    "csv": [],
}


CASH_ANN = "RF"
GAP_FILTER = 0.005  # minimum gap size for the filtered mode


# ============================================================
# MODE REGISTRY
# ============================================================
OOPS_MODE_REGISTRY = {
    "oops_long": {
        "label": "OOPS long-only: long SPY at open when open < prior day's low, exit at close; cash otherwise",
        "citation": "Larry Williams, Long-Term Secrets to Short-Term "
        "Trading (1999): fade the opening gap beyond the "
        "prior day's range.",
        "tickers": {"risky": "SPY", "cash": CASH_ANN},
        "long_short": False,
        "gap_filter": 0.0,
    },
    "oops_longshort": {
        "label": "OOPS long/short: long at open when open < prior low, "
        "short at open when open > prior high, exit at close",
        "citation": "Williams (1999) OOPS, both directions.",
        "tickers": {"risky": "SPY", "cash": CASH_ANN},
        "long_short": True,
        "gap_filter": 0.0,
    },
    "oops_long_gap": {
        "label": "OOPS long-only with 0.5% minimum gap filter",
        "citation": "Williams (1999) + gap-size filter per ungeracademy DAX replication (tiny gaps are noise).",
        "tickers": {"risky": "SPY", "cash": CASH_ANN},
        "long_short": False,
        "gap_filter": GAP_FILTER,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"OOPS": ["oops_long", "oops_longshort", "oops_long_gap"]}


# ============================================================
# DATA
# ============================================================
_cache = {}


def _load_ohlc():
    if "ohlc" in _cache:
        return _cache["ohlc"]
    ohlc = pd.read_parquet(ensure_cache("turtle_etf_ohlc.parquet"))
    _cache["ohlc"] = ohlc
    return ohlc


def _load_rf():
    if "rf" in _cache:
        return _cache["rf"]
    rf = read_french_rf(ensure_cache("french_rf_daily.parquet"), CASH_ANN)
    _cache["rf"] = rf
    return rf


# ============================================================
# STRATEGY
# ============================================================
class OOPS(Algo):
    """Larry Williams OOPS gap-fade day-trade system on SPY."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "OOPS":
        key = mode.lower()
        if key not in OOPS_MODE_REGISTRY:
            raise ValueError(f"Unknown OOPS mode: {mode}")
        cfg = OOPS_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        return OOPS(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(self, mode="oops_long", tickers=None, long_short=False, gap_filter=0.0, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = dict(tickers) if tickers else {}
        self.risky = self.tickers.get("risky", "SPY")
        self.cash = self.tickers.get("cash", CASH_ANN)
        self.long_short = bool(long_short)
        self.gap_filter = float(gap_filter)

    def run_daily_direct(self, ohlc=None, initial_wealth=1.0) -> AlgoResult:
        o = _load_ohlc() if ohlc is None else ohlc
        t = self.risky
        op = o[(t, "Open")].dropna()
        hi = o[(t, "High")].reindex(op.index)
        lo = o[(t, "Low")].reindex(op.index)
        cl = o[(t, "Close")].reindex(op.index)

        prev_low = lo.shift(1)
        prev_high = hi.shift(1)
        prev_close = cl.shift(1)

        # Gap size relative to prior close (for the filter)
        gap_down = (prev_low - op) / prev_close  # >0 when open < prior low
        gap_up = (op - prev_high) / prev_close  # >0 when open > prior high

        buy_sig = (op < prev_low) & (gap_down > self.gap_filter)
        sell_sig = (op > prev_high) & (gap_up > self.gap_filter)

        # Day-trade: position held during day t only (open -> close).
        # Signal known at the open; execution at the open; no lookahead.
        pos = pd.Series(0.0, index=op.index)
        pos[buy_sig] = 1.0
        if self.long_short:
            pos[sell_sig] = -1.0
        # If both somehow trigger (impossible: open can't be both below
        # prior low and above prior high), buy takes precedence -- no-op.

        # Price relatives: open-to-close for the risky leg (day trade),
        # daily RF for cash.
        X_d = pd.DataFrame(index=op.index)
        X_d[self.risky] = (cl / op).fillna(1.0)
        rf = _load_rf().reindex(op.index).fillna(0.0)
        X_d[self.cash] = 1.0 + rf

        # Runner convention (Convention A): the runner applies B.shift(1),
        # so B[t-1] must hold the day-t trade. The OOPS signal is known at
        # day t's OPEN (not the prior close), so place each day's position
        # one row EARLY: B[t-1] = pos[t]. The runner's shift then credits
        # day t's open-to-close return to day t's signal — executable
        # (signal at open, trade at open, exit at close), no lookahead.
        # (B[t] = pos[t] would let the runner credit day t+1's unrelated
        # open-to-close move to day t's signal.)
        pos_aligned = pos.shift(-1).fillna(0.0)
        B = pd.DataFrame(0.0, index=op.index, columns=[self.risky, self.cash])
        B[self.risky] = pos_aligned.values
        # Long-short cash booking: cash = 1 - |w| (capital committed).
        B[self.cash] = 1.0 - pos_aligned.abs().values

        res = AlgoResult(X_d, B, initial_wealth=initial_wealth)
        res.mode = self.mode
        n_trades = int((pos != 0).sum())
        trade_ret = (X_d[self.risky][pos != 0] - 1.0) * pos[pos != 0]
        res.n_trades = n_trades
        res.hit_rate = float((trade_ret > 0).mean()) if n_trades else np.nan
        res.mean_trade_bps = float(trade_ret.mean() * 1e4) if n_trades else np.nan
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct()


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("LARRY WILLIAMS OOPS -- gap-fade day trades on SPY")
    print("Buy at open when open < prior low; short at open when open >")
    print("prior high (long-short mode); exit at close. No published")
    print("aggregate figures -- hit rate / mean trade are the test.")
    print("=" * 72)
    for mode in OOPS_MODE_REGISTRY:
        algo = OOPS.from_registry(mode)
        res = algo.run_daily_direct()
        # Runner convention: B is decision-aligned; shift(1) for next-day
        # execution (same-day would be a 1-day lookahead).
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
        eq = (1 + rets).cumprod()
        s = compute_stats(eq)
        print(
            f"  {mode:16s} {eq.index[0].date()} -> "
            f"{eq.index[-1].date()}  CAGR {s['CAGR']:6.2%}  "
            f"Sharpe {s['Sharpe']:5.2f}  MaxDD {s['MaxDD']:7.2%}  "
            f"trades {res.n_trades:5d}  hit {res.hit_rate:5.1%}  "
            f"mean {res.mean_trade_bps:6.1f}bps",
            flush=True,
        )


if __name__ == "__main__":
    main()
