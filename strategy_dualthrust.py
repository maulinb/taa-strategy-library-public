#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QUARANTINED MODES (Oct 31, 2026): dualthrust_spy moved to research/sandbox/sandbox_strategy_dualthrust.py — see QUARANTINE.md. Kept modes of this file stay in the root library.

Dual Thrust intraday range-breakout system, daily-bar adaptation.

A staple of the Chinese quant retail community (交易开拓者 TradeBlazer /
文华财经 formula stock; popularized in print by 丁鹏《量化投资—策略与技术》,
"Quantitative Investment: Strategies and Techniques"). Developed by
Michael Chalek; the canonical Chinese TB implementation is:

    N  = 4,  Ks = 0.6 (or 0.5),  Kx = 0.6 (or 0.5)
    HH = HHV(HIGH, N);  HC = HHV(CLOSE, N)
    LC = LLV(CLOSE, N); LL = LLV(LOW, N)
    Range   = MAX(HH - LC, HC - LL)
    BuyLine  = OPEN + Ks * Range      (intraday, next day's open)
    SellLine = OPEN - Kx * Range
    Buy when price crosses above BuyLine; sell short when price crosses
    below SellLine; flat at the close (day-trade system, no separate stop).

SOURCE:
  - Origin: Michael Chalek, Dual Thrust (1990s, via Futures Truth).
  - Chinese popularization: standard built-in formula on 交易开拓者 (TB)
    and 文华财经 (Wenhua Finance) platforms; 丁鹏 (Ding Peng),
    《量化投资—策略与技术》(电子工业出版社), strategy chapter with
    MATLAB backtest code; FMZ Quant (发明者量化) community
    implementations, e.g. https://steemit.com/fmz/@fmz.com/implementation-of-dual-thrust-trading-algorithm-by-using-mylanguage-on-fmz-quant-platform
  - Replication status: LABELED RECONSTRUCTION + DAILY-BAR ADAPTATION.
    The published rule is exact and implemented verbatim for the Range
    and the two trigger lines. Two documented adaptations: (1) the
    library has daily bars only, so the intraday breakout is proxied by
    the daily close: at close t, lines are built from Open_t and the
    N-day Range through t; Close_t above BuyLine_t (below SellLine_t)
    is the long (short) trigger -- the standard 日线级别 (daily-level)
    backtest approximation used in Chinese community posts; (2) the
    classic exits flat at each day's close, which is not executable from
    daily bars without intraday data, so the adaptation runs it as a
    reversal system: the position is held from next open until the
    opposite trigger flips it (no separate stop-loss, matching the
    classic's "reverse system" character). Returns are open-to-open on
    holding days, exact for next-open execution.
  - What was implemented:
      Range_t   = max(HHV(H,N) - LLV(C,N), HHV(C,N) - LLV(L,N)), window
                  t-N+1..t, N = 4
      BuyLine_t  = Open_t + Ks * Range_t,  Ks = 0.5
      SellLine_t = Open_t - Kx * Range_t,  Kx = 0.5
      signal known at close t; position for day t+1 executed at open t+1:
        LS mode: Close_t > BuyLine_t -> +1; Close_t < SellLine_t -> -1;
                 else hold prior (reversal system)
        LF mode: Close_t > BuyLine_t -> +1; Close_t < SellLine_t -> 0;
                 else hold prior
      O/H/L/C are dividend-adjusted via the AdjClose/Close factor so
      price relatives are total-return; cash leg is the French daily
      risk-free rate.
  - Validation: no published return figure is replicated (community
    strategy; reported results are platform- and market-specific). The
    mechanism check is the trigger hit-rate and the LS-vs-LF spread.
  - Our deviations: daily-bar close proxy for the intraday trigger;
    reversal-system holding instead of flat-at-close day trades;
    dividend adjustment of OHLC (raw opens would drop dividends).
  - 2026-10-13 audit fix (MAJOR): run_daily_direct returned B_d
    indexed by holding day while X_d used forward open-to-open
    relatives; the library runner's B.shift(1) then credited every
    position with the NEXT day's open-to-open return (B/X
    misalignment). B_d is now signal-date indexed (Convention A:
    B_d[d] = position decided at close d), so the runner pairs each
    position with its own day's open-to-open return; main() now uses
    the runner convention too. Validation numbers below were
    re-run on the fixed timing.

ALGORITHM INTUITION:
  The day's true volatility range (the larger of the high-minus-prior-low
  and prior-high-minus-low excursions) sets a self-scaling breakout band
  around the open. A close beyond the band means the day's directional
  conviction overwhelmed its own noise envelope -- order flow big enough
  to push through the recent range usually carries into the next session
  (overnight/short-term momentum). The dual construction (max of the two
  one-sided ranges) makes the band robust to whether the range was built
  by closes or by wicks. The bet is on next-day continuation after a
  volatility-scaled range expansion, sized identically in both
  directions (K1 = K2).

WHEN IT WORKS:
  Trending / directional regimes with expanding daily ranges: 2008-09,
  2020, 2022 -- days that close through the band cluster and the
  reversal-system holding rides the multi-day move. Works when
  volatility expansions are directional rather than two-sided.
WHEN IT DOESN'T:
  Mean-reverting chop and V-shaped reversals: the band is symmetric, so
  a violent up-close through BuyLine followed by an immediate reversal
  whipsaws (long at the top, flipped short at the bottom). Quiet
  low-range markets where the band hugs the open and the close crosses
  it on noise -- the trigger fires on ~50/50 days and churns. Overnight
  gaps against the position are unprotected (no stop in the classic).

PAPER-UNIQUE ITEMS:
  - The Range primitive max(HH-LC, HC-LL): not ATR, not N-day high-low.
    Taking the max of the two close-anchored one-sided ranges is the
    "dual thrust" -- the band adapts to whichever side built the range.
  - Lines anchored to the OPEN (not the prior close): the trigger is an
    intraday excursion from today's open, so overnight gaps don't
    pre-trigger the system.
  - Reversal system with no separate stop-loss: the opposite trigger is
    the exit. Distinct from Donchian/turtle channel breakouts (which use
    close-vs-N-day-extreme and separate exits).
  - Canonical Chinese parameters N=4, Ks=Kx=0.5/0.6 (TB/文华 defaults).

DRAWDOWN ANATOMY (all [observed], SPY LS mode, 1993-02->2026-10):
  - Apr 1993 -> Apr 2025 (trough): -90.0%, never recovered in-sample.
    Cause: the strategy never compounded -- it is one continuous bleed,
    not an episode. Mechanism: the short leg fights the equity risk
    premium (short 54.7% of days over a 33-year bull market), and the
    daily-bar close proxy fires the breakout trigger on noise days that
    the intraday classic would never have entered (no intraday
    confirmation). The long/flat mode (+4.30%/0.38/-38.2%) shows the
    long-breakout leg alone carries modest positive expectancy; adding
    the symmetric short leg destroys it.
  - Lesson: the Dual Thrust edge, if any, lives in the intraday
    entry/exit (flat at close); the daily-bar reversal-system adaptation
    does not preserve it. Kept as a documented negative -- the mechanism
    (volatility-scaled range breakout) is genuinely absent from the
    library, and the negative transfer result is itself informative.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename)
  - Full library run: data/final_summary_report.csv
  - Hunt log: research/china_hunt_20261012.md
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
    "yahoo": ["EFA", "GLD", "SPY", "TLT", "USO", "VNQ"],
    "fmp": [],
    "fred": [],
    "parquet": ["french_rf_daily.parquet", "turtle_etf_ohlc.parquet"],
    "csv": [],
}

# ---------------------------------------------------------------------------
# Canonical Chinese TB/文华 parameters (Michael Chalek Dual Thrust)
# ---------------------------------------------------------------------------
N = 4  # Range lookback, days
KS = 0.5  # BuyLine multiplier
KX = 0.5  # SellLine multiplier
CASH = "CASH"


ETF6 = ["SPY", "EFA", "GLD", "TLT", "USO", "VNQ"]  # OHLC parquet coverage

# Per-mode ticker roles (the config; Algo logic reads these, never literals).
MODE_PARAMS = {
    "dualthrust_spy_lf": {
        "tickers": {"etfs": ["SPY"], "cash": "CASH"},
        "long_short": False,
    },
    "dualthrust_6etf": {
        "tickers": {"etfs": ["SPY", "EFA", "GLD", "TLT", "USO", "VNQ"], "cash": "CASH"},
        "long_short": True,
    },
}

_cache = {}


def _load_ohlc():
    if "ohlc" in _cache:
        return _cache["ohlc"]
    from data.ensure_cache import ensure_cache

    ohlc = pd.read_parquet(ensure_cache("turtle_etf_ohlc.parquet"))
    _cache["ohlc"] = ohlc
    return ohlc


def _load_rf():
    if "rf" in _cache:
        return _cache["rf"]
    rf = read_french_rf(ensure_cache("french_rf_daily.parquet"))
    _cache["rf"] = rf
    return rf


def _adj_ohlc(o, t):
    """Dividend-adjusted OHLC via the AdjClose/Close factor (total-return
    consistent; raw opens would silently drop dividends)."""
    cl = o[(t, "Close")].astype(float)
    ac = o[(t, "Adj Close")].astype(float)
    f = (ac / cl).replace([np.inf, -np.inf], np.nan).ffill().fillna(1.0)
    out = {}
    for fld in ("Open", "High", "Low", "Close"):
        out[fld] = o[(t, fld)].astype(float) * f
    return pd.DataFrame(out)


def _dual_thrust_position(op, hi, lo, cl, long_short=True):
    """Daily-bar Dual Thrust signals.

    At close t: Range over t-N+1..t; lines from Open_t; trigger on
    Close_t. Returns position series indexed by HOLDING day (position
    for day t+1 decided at close t; caller executes at open t+1).
    """
    hh = hi.rolling(N).max()
    hc = cl.rolling(N).max()
    lc = cl.rolling(N).min()
    ll = lo.rolling(N).min()
    rng = pd.concat([hh - lc, hc - ll], axis=1).max(axis=1)
    buy_line = op + KS * rng
    sell_line = op - KX * rng
    trig_long = (cl > buy_line).fillna(False)
    trig_short = (cl < sell_line).fillna(False)

    pos = pd.Series(0.0, index=cl.index)  # position HELD during day d
    cur = 0.0
    # iterate signal days; position applies to the NEXT day
    for i in range(len(cl) - 1):
        if trig_long.iloc[i]:
            cur = 1.0
        elif trig_short.iloc[i]:
            cur = -1.0 if long_short else 0.0
        # else: hold prior (reversal system)
        pos.iloc[i + 1] = cur
    return pos


class DualThrust(Algo):
    """Dual Thrust range-breakout, daily-bar adaptation."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode='dualthrust_spy_lf', tickers=None, long_short=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        if tickers is not None:
            t = dict(tickers)
            self._etfs = list(t["etfs"])
            self.cash = t["cash"]
            self.tickers = self._etfs + [self.cash]
        elif mode in ("dualthrust_spy", "dualthrust_spy_lf"):
            self.tickers = ["SPY", CASH]
            self._etfs = ["SPY"]
            self.cash = CASH
        elif mode == "dualthrust_6etf":
            self.tickers = list(ETF6) + [CASH]
            self._etfs = list(ETF6)
            self.cash = CASH
        else:
            raise ValueError(f"Unknown DualThrust mode: {mode}")
        self.long_short = long_short if long_short is not None else mode != "dualthrust_spy_lf"
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode='dualthrust_spy_lf', **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown DualThrust mode: {mode}")
        cfg = MODE_PARAMS[mode]
        return cls(
            mode=mode,
            tickers=kwargs.pop("tickers", cfg["tickers"]),
            long_short=kwargs.pop("long_short", cfg["long_short"]),
            **kwargs,
        )

    def run_daily_direct(self, ohlc=None, initial_wealth=1.0):
        o = _load_ohlc() if ohlc is None else ohlc
        rf = _load_rf()

        # common trading calendar: intersection of ETF closes
        idx = None
        frames = {}
        for t in self._etfs:
            d = _adj_ohlc(o, t).dropna()
            frames[t] = d
            idx = d.index if idx is None else idx.intersection(d.index)
        idx = idx.sort_values()

        n = len(self._etfs)
        X_d = pd.DataFrame(index=idx)
        B_d = pd.DataFrame(0.0, index=idx, columns=self.tickers)
        for t in self._etfs:
            d = frames[t].reindex(idx)
            op, cl = d["Open"], d["Close"]
            pos = _dual_thrust_position(op, d["High"], d["Low"], cl, long_short=self.long_short)
            # FORWARD open-to-open relatives: the position held during
            # day d is entered at open d (signal from close d-1) and
            # marked at open d+1, so X[d] = O_{d+1} / O_d. The backward
            # ratio O_d / O_{d-1} would credit the pre-entry overnight
            # gap -- a one-day lookahead (caught Oct 12 2026: it printed
            # Sharpe > 3). Last bar has no next open -> 1.0.
            x_oo = (op.shift(-1) / op).fillna(1.0)
            X_d[t] = x_oo.values
            # Convention A: B_d[d] = weights decided at close d.
            # _dual_thrust_position returns pos indexed by HOLDING day
            # (pos[d] = position held during day d, decided at close
            # d-1), so shift(-1): B_d[d] = pos[d+1] = the position
            # decided at close d. The runner computes
            # ret[d] = B_d[d-1] * (X_d[d]-1)
            #       = pos[d] * (O_{d+1}/O_d - 1):
            # the position held during day d earns day d's open-to-open
            # return. (Pre-2026-10-13 the holding-day-indexed B_d was
            # misaligned by the runner's shift: each position was
            # credited with the NEXT day's open-to-open return.)
            B_d[t] = (pos.shift(-1).fillna(0.0) / n).values
        rf_d = rf.reindex(idx).fillna(0.0)
        X_d[self.cash] = 1.0 + rf_d.values
        B_d[self.cash] = 1.0 - B_d[self._etfs].abs().sum(axis=1).values

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct()


MODE_REGISTRY = {
    "dualthrust_spy_lf": DualThrust,  # SPY, long/flat
    "dualthrust_6etf": DualThrust,  # EW SPY/EFA/GLD/TLT/USO/VNQ, long/short
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DualThrust": ["dualthrust_spy_lf", "dualthrust_6etf"]}


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("DUAL THRUST (Chalek; Chinese TB/文华 canonical N=4 Ks=Kx=0.5)")
    print("Daily-bar adaptation: close-vs-line trigger at close t,")
    print("position from open t+1, reversal system, open-to-open returns.")
    print("=" * 72)
    for mode in MODE_REGISTRY:
        algo = DualThrust.from_registry(mode)
        res = algo.run_daily_direct()
        # Runner convention: B_d[t] = weights decided at close t, so the
        # one-day execution lag applies via shift(1). (res.equity pairs
        # B_d[t] with X_d[t] directly, which misaligns the forward
        # open-to-open X; fixed 2026-10-13.)
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        s = compute_stats(equity)
        b = res.B[algo._etfs].abs().sum(axis=1)
        print(
            f"  {mode:16s} {res.equity.index[0].date()} -> "
            f"{res.equity.index[-1].date()}  CAGR {s['CAGR']:6.2%}  "
            f"Sharpe {s['Sharpe']:5.2f}  MaxDD {s['MaxDD']:7.2%}  "
            f"days-in {100.0 * (b > 1e-9).mean():4.1f}%"
        )


if __name__ == "__main__":
    main()
