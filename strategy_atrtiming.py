#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ATR Volatility Timing on SPY/QQQ (enter after 5 days of elevated ATR).

SOURCE:
  - Paper/site: TradeIntel (Substack), "ATR backtests on SPY and QQQ
    worth a look" (2026-10-03).
  - URL: https://tradeintelligent.substack.com/p/atr-backtests-on-spy-and-qqq-worth
  - Saved: docs/literature/web/atrtiming-tradeintelligent/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Status: rule-replicated from the article text (NOT "verified
    replication" of their numbers). The article states the rules in
    words: "Enter only after the average true range has been above its
    own recent average for five days. Exit when ATR falls back and the
    range starts to compress." The ATR period and the "recent average"
    lookback are not specified; the article's own backtest numbers are
    shown only as chart images (85 trades, ~3-month average hold;
    "14 crashes of 10% or more in the SPY since 1994 and this backtest
    only got caught in 3 of them").
  - What we implemented: ATR(14) (Wilder's smoothing) vs its own
    50-day simple moving average. ENTER long at the close when ATR(14)
    has been strictly above its 50-day average for 5 consecutive
    trading days. EXIT to T-bills when ATR(14) falls back below its
    50-day average. Long/flat only; cash = BIL (SHY pre-2007-05,
    0% pre-2002-07). Daily signals, next-day execution.
  - Our deviations: ATR(14) and the 50-day reference average are OUR
    documented defaults (the article gives no numbers). We do NOT
    implement the article's optional VIX filter layer (mentioned as an
    add-on, not the core rule).
  - Validation: OURS (gross, 1993-04-29 -> 2026-10-14, daily, next-day).
    atrtiming_spy: 4.70% CAGR / 0.33 Sharpe / -39.97% MaxDD, 124 trades,
    27d avg hold, 39% exposure; atrtiming_qqq: 3.26% / 0.18 / -46.93%,
    114 trades. Crash diagnostic (our 10%+ SPY peak-to-trough episodes
    since 1994): 15 episodes, strategy clearly caught (held >50% of the
    episode and lost >2%) in 8, partially exposed in 3 more, avoided 4.
    The article's headline -- 85 trades, ~3-month avg hold, caught in
    only 3 of 14 crashes -- does NOT replicate with the rule as stated.
    Sensitivity (documented Oct 14 2026): reference average 100d/200d
    -> 107/92 trades (closer to 85) but WORSE crash avoidance (9/12 of
    15 caught); slower exits (0.9x/0.8x of average) -> 53-81 trades,
    53-108d holds, but 13-15 of 15 crashes caught. Structural reason:
    the stated rule ENTERS after volatility spikes, so it is long INTO
    unfolding crashes by design; avoidance in the article likely comes
    from the undisclosed VIX-filter layer or different parameters.
    Kept as a rule-replicated implementation with a DOCUMENTED
    NEGATIVE validation of the headline claim.

ALGORITHM INTUITION:
  This is a crash-entry timer, not a trend follower. Volatility
  clusters: after a shock, daily ranges stay fat for weeks while the
  market digests the news, and the fattest-range days are usually the
  panic itself. Buying on day one of an ATR spike means catching the
  falling knife mid-crash -- the article's key insight is the 5-day
  wait: by the time ATR has sat above its average for a full week, the
  forced selling is mostly done and you are buying the stabilization,
  not the panic. You then ride the elevated-volatility recovery and
  step aside when ranges compress back to normal (the easy money is
  made). It is long-volatility-regime timing expressed as a simple
  long/flat equity rule.

WHEN IT WORKS:
  Sharp shocks followed by V-shaped or steady recoveries -- 1998 LTCM,
  2010 flash crash, 2011 debt ceiling, 2018 Q4, Mar 2020, 2025 tariff
  flush. Any episode where volatility spikes, stays high for a week+,
  then mean-reverts while prices recover. The rule is flat through
  long calm bull markets only in the sense that it stays LONG (ATR
  below average = no exit trigger... see below).

WHEN IT DOESN'T:
  Grinding bears where volatility stays elevated for months (2000-02,
  2008): the rule enters after the 5-day wait and then sits through a
  slow bleed, because ATR never compresses back below average until
  the bear is over. Also false alarms: a 5-day vol burst with no
  subsequent recovery (e.g., vol spike into a flat market) -- you buy
  the stabilization and earn T-bill-like returns for weeks.

PAPER-UNIQUE ITEMS:
  - The 5-day confirmation wait is the paper's core contribution: it
    converts ATR from a coincident crash indicator into a lagged
    entry timer.
  - Article's sample: 85 trades, ~3-month average hold, 14 SPY 10%+
    crashes since 1994, caught in only 3.
  - The article also mentions layering a VIX filter on top ("most
    versions beat a simple baseline") -- not implemented here.

DRAWDOWN ANATOMY:
  - Episode: 2008 GFC (expected, inferred).
    Cause: volatility stayed elevated for months; the exit never fired.
    Mechanism: ATR spiked in Sep 2008, the rule entered after 5 days
    and rode the market down -40%+ because ATR stayed above its
    50-day average essentially until mid-2009. The "exit when range
    compresses" leg assumes V-shaped vol; in a grinding bear there is
    no compression to exit on.
    Recovery: with the market, from the March 2009 lows.
    Lesson: this rule's crash-avoidance comes from being FLAT before
    shocks (low exposure), not from exiting during them -- once vol
    explodes it is fully exposed by design.
  - Episode: 2000-2002 dot-com bear (same mechanism, inferred).
    Repeated 5-day triggers into a two-year bleed; exits rare.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (row strategy_atrtiming.py)
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: run python3 strategy_atrtiming.py (prints
    CAGR/Sharpe/MaxDD, trades, avg hold, crash-avoidance diagnostic)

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
    "yahoo": ["BIL", "QQQ", "SHY", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["substack_ohlc.parquet", "turtle_etf_ohlc.parquet"],
    "csv": ["taa_prices.csv"],
}

# OHLC/PRICES paths come from ensure_cache(...) (not hardcoded DATA joins).

_ohlc_cache = {}
_px_cache = {}

CASH, CASH_FALLBACK = "BIL", "SHY"

# Per-algorithm ticker roles: timed asset + cash leg.
ATRTIMING_MODE_REGISTRY = {
    "atrtiming_spy": {"label": "ATR timing on SPY", "tickers": {"risky": "SPY", "cash": CASH}},
    "atrtiming_qqq": {"label": "ATR timing on QQQ", "tickers": {"risky": "QQQ", "cash": CASH}},
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ATRTiming": ["atrtiming_spy", "atrtiming_qqq"]}

ATR_PERIOD = 14  # Wilder ATR period (article: unspecified; standard)
REF_N = 50  # "its own recent average" = 50-day SMA of ATR(14)
CONFIRM_DAYS = 5  # enter after ATR > average for this many straight days


def _load_ohlc():
    if "ohlc" in _ohlc_cache:
        return _ohlc_cache["ohlc"]
    ohlc = pd.read_parquet(ensure_cache("substack_ohlc.parquet")).sort_index()
    _ohlc_cache["ohlc"] = ohlc
    return ohlc


def _load_ohlc_ticker(t):
    """Load High/Low/Close for ticker t, falling back to turtle_etf_ohlc.parquet
    (ticker, field) MultiIndex if substack_ohlc.parquet lacks the ticker."""
    ohlc = _load_ohlc()
    need = [f"High_{t}", f"Low_{t}", f"Close_{t}"]
    if all(c in ohlc.columns for c in need):
        return (ohlc[f"High_{t}"], ohlc[f"Low_{t}"], ohlc[f"Close_{t}"])
    # Fallback: turtle_etf_ohlc.parquet has (ticker, field) MultiIndex
    tdf = pd.read_parquet(ensure_cache("turtle_etf_ohlc.parquet")).sort_index()
    hi = tdf[(t, "High")]
    lo = tdf[(t, "Low")]
    cl = tdf[(t, "Close")]
    return hi, lo, cl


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


def _wilder_atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = ATR_PERIOD) -> pd.Series:
    prev_close = close.shift(1)
    tr = pd.concat([high - low, (high - prev_close).abs(), (low - prev_close).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()


class ATRTiming(Algo):
    """Long the index after 5 days of elevated ATR; T-bills on compression."""

    def __init__(
        self,
        tickers=None,
        atr_period=ATR_PERIOD,
        ref_n=REF_N,
        confirm_days=CONFIRM_DAYS,
        name="ATRTiming",
        mode="atrtiming_spy",
        **kwargs,
    ):
        super().__init__(min_history_days=ref_n + atr_period + 10, **kwargs)
        self.config = {"tickers": dict(tickers or ATRTIMING_MODE_REGISTRY["atrtiming_spy"]["tickers"])}
        self.risky = self.config["tickers"]["risky"]
        self.cash = self.config["tickers"]["cash"]
        self.atr_period = int(atr_period)
        self.ref_n = int(ref_n)
        self.confirm_days = int(confirm_days)
        self.mode = mode
        self.name = name

    @classmethod
    def from_registry(cls, mode: str, **kwargs) -> "ATRTiming":
        key = mode.lower()
        if key not in ATRTIMING_MODE_REGISTRY:
            raise ValueError(f"Unknown ATRTiming registry mode: {mode}")
        cfg = ATRTIMING_MODE_REGISTRY[key].copy()
        label = cfg.pop("label")
        tickers = kwargs.pop("tickers", cfg.pop("tickers"))
        return cls(tickers=tickers, name=label, mode=key, **cfg, **kwargs)

    def required_tickers(self):
        return [self.risky, self.cash, CASH_FALLBACK]

    def run(self, S=None, n_jobs=1, log_progress=True) -> AlgoResult:
        cash = _load_cash()
        t = self.risky
        hi, lo, cl = _load_ohlc_ticker(t)
        idx = hi.index.intersection(cl.index).intersection(cash.index).sort_values()
        hi = hi.reindex(idx)
        lo = lo.reindex(idx)
        cl = cl.reindex(idx)
        # trading-days-only: real quotes on the timed asset
        valid = cl.notna()
        idx, hi, lo, cl = idx[valid], hi[valid], lo[valid], cl[valid]

        atr = _wilder_atr(hi, lo, cl, self.atr_period)
        ref = atr.rolling(self.ref_n).mean()
        elevated = atr > ref

        # entry: elevated for `confirm_days` straight days (through today)
        consec = elevated.rolling(self.confirm_days).sum()
        enter = consec == self.confirm_days
        # exit: ATR falls back below its average ("range starts to compress")
        exit_ = atr < ref

        first_sig = ref.dropna().index[0]
        cols = [t, self.cash, CASH_FALLBACK]
        W = pd.DataFrame(0.0, index=idx, columns=cols)
        in_pos = False
        n_trades = 0
        holds = []
        hold = 0
        long = pd.Series(False, index=idx)
        for d in idx:
            if not in_pos and enter.loc[d]:
                in_pos = True
                n_trades += 1
                hold = 0
            elif in_pos and exit_.loc[d]:
                in_pos = False
                holds.append(hold)
            if in_pos:
                hold += 1
            long.loc[d] = in_pos
        W.loc[long, t] = 1.0
        cash_ok = cash[self.cash].reindex(idx).notna()
        W.loc[~long & cash_ok, self.cash] = 1.0
        W.loc[~long & ~cash_ok, CASH_FALLBACK] = 1.0
        W = W.loc[first_sig:]
        long = long.loc[first_sig:]

        # B holds DECISION-date weights; runner's shift(1) executes next day.
        X_d = pd.DataFrame(index=W.index, columns=cols, dtype=float)
        X_d[t] = cl.reindex(W.index).pct_change(fill_method=None).add(1.0).fillna(1.0)
        X_d[self.cash] = cash[self.cash].reindex(W.index).pct_change(fill_method=None).add(1.0).fillna(1.0)
        X_d[CASH_FALLBACK] = cash[CASH_FALLBACK].reindex(W.index).pct_change(fill_method=None).add(1.0).fillna(1.0)

        res = AlgoResult(X_d, W, initial_wealth=1.0)
        res.mode = self.mode
        res.exposure = float(long.mean())
        res.n_trades = n_trades
        res.avg_hold = float(np.mean(holds)) if holds else float("nan")
        res.long = long
        res.close = cl.loc[first_sig:]
        return res


def _crash_episodes(close: pd.Series, thresh=0.10, start="1994-01-01"):
    """Peak-to-trough episodes where close falls >= thresh from trailing peak."""
    close = close.loc[start:]
    episodes = []
    peak = close.iloc[0]
    peak_d = close.index[0]
    in_ep = False
    trough_d = None
    for d, c in close.items():
        if c > peak:
            peak, peak_d = c, d
            in_ep = False
        elif not in_ep and c / peak - 1 <= -thresh:
            in_ep = True
            trough_d = d
        elif in_ep and c < close.loc[trough_d]:
            trough_d = d
        elif in_ep and c / peak - 1 > -thresh / 2:
            episodes.append((peak_d, trough_d))
            in_ep = False
            peak, peak_d = c, d
    if in_ep:
        episodes.append((peak_d, trough_d))
    return episodes


__all__ = ["ATRTiming", "ATRTIMING_MODE_REGISTRY"]


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("ATR VOLATILITY TIMING (rule-replicated from TradeIntel Oct 2026:")
    print("enter after ATR(14) > 50d avg for 5 straight days; exit when")
    print("ATR falls back below average; daily, next-day)")
    print("Article claim: 85 trades, ~3mo avg hold; avoided 11 of 14 SPY")
    print("10%+ crashes since 1994")
    print("=" * 72)
    for mode in ATRTIMING_MODE_REGISTRY:
        algo = ATRTiming.from_registry(mode)
        res = algo.run()
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        eq = (1.0 + rets).cumprod()
        s = compute_stats(eq)
        print(
            f"  {mode}: [{eq.index[0].date()} -> {eq.index[-1].date()}] "
            f"CAGR {s['CAGR']:6.2%}  Sharpe {s['Sharpe']:5.2f}  "
            f"MaxDD {s['MaxDD']:7.2%}  exposure {res.exposure:.1%}  "
            f"trades {res.n_trades}  avg hold {res.avg_hold:.0f}d"
        )
        if mode == "atrtiming_spy":
            # crash-avoidance diagnostic vs the article's "11 of 14"
            eps = _crash_episodes(res.close)
            held = res.B.shift(1)[algo.risky].reindex(res.close.index).fillna(0)
            caught = 0
            for p, tr in eps:
                ep_days = res.close.index[(res.close.index >= p) & (res.close.index <= tr)]
                if len(ep_days) and held.reindex(ep_days).mean() > 0.5:
                    caught += 1
            print(f"    10%+ SPY crashes since 1994: {len(eps)}, caught in {caught} (article: 14 crashes, caught in 3)")


if __name__ == "__main__":
    for _smoke_mode in ATRTIMING_MODE_REGISTRY:
        _smoke_algo = ATRTiming.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
    main()
