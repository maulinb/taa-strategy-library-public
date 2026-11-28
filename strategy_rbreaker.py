#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
R-Breaker intraday trend+reversal system, daily-bar adaptation.

A staple of the Chinese futures quant community (文华财经 / 海通期货 formula
stock; standard lesson in Chinese intraday-CTA tutorials). Combines a
trend-following breakout with a reversal ("backhand") overlay on six pivot
levels computed from the prior day's H/L/C:

    pivot  = (H + L + C) / 3
    Bbreak = H + 2*(pivot - L)     突破买入价  (breakout buy)
    Ssetup = pivot + (H - L)       观察卖出价  (observe sell)
    Senter = 2*pivot - L           反转卖出价  (reverse sell)
    Benter = 2*pivot - H           反转买入价  (reverse buy)
    Bsetup = pivot - (H - L)       观察买入价  (observe buy)
    Sbreak = L - 2*(H - pivot)     突破卖出价  (breakout sell)

Classic intraday logic: flat start; price through Bbreak -> long, through
Sbreak -> short (trend). While long, if price first exceeds Ssetup (the
trap is set) and then falls back through Senter -> reverse to short; while
short, mirror via Bsetup/Benter -> reverse to long. The reversal catches
failed breakouts -- trapped momentum traders exiting in the same
direction the system takes.

SOURCE:
  - Origin: R-Breaker intraday system (popularized via Eike Busch /
    futures-trading literature; exact 6-level formulation is the
    community standard).
  - Chinese popularization: standard built-in formula on 文华财经
    (Wenhua Finance) and 海通期货 (Haitong Futures) platforms; ubiquitous
    in Chinese intraday-CTA tutorials and 公众号 (WeChat quant accounts).
    Level formulas verified against the open TradingView/community spec:
    https://medium.com/@emily19980210/r-breaker-for-stocks-forex-and-gold-how-to-turn-real-time-market-data-into-a-scalable-trading-pipeline
    (Pivot=(H+L+C)/3; SetupBuy=Pivot+(H-L); BreakBuy=High+2*(Pivot-Low);
    EnterBuy=2*Pivot-Low; mirror for sells) and the LuxAlgo/blackcat
    R-Breaker indicator docs (trend + reversal rules 1-4).
  - Replication status: LABELED RECONSTRUCTION + DAILY-BAR ADAPTATION.
    The six level formulas are implemented verbatim. Two documented
    adaptations: (1) the library has daily bars only, so the intraday
    sequencing is proxied at the daily level -- levels built from day
    t-1's H/L/C (known at close t-1); day t's high/low/close are tested
    against them at close t: H_t >= Bbreak -> long; L_t <= Sbreak ->
    short; then the reversal overlay (H_t >= Ssetup and C_t < Senter ->
    short; L_t <= Bsetup and C_t > Benter -> long), reversal evaluated
    after trend so a failed breakout flips the position, as in the
    classic; (2) the position is held from open t+1 until the next
    signal (rather than intraday flat-at-close), with open-to-open
    returns, exact for next-open execution. TIMING NOTE (Oct 13 2026
    audit): B encodes the position held during day d at index d-1
    (pos.shift(-1)) so the repo runner's B.shift(1) holds it during day
    d exactly as designed. Before this fix B carried pos[d] at index d
    and the runner held every position one day late -- material on a
    daily breakout system (validated design vs published numbers
    differed: e.g. rbreaker_spy -5.84% vs -3.42% CAGR).
  - Ordering note: Bbreak >
    Ssetup > Senter and Benter > Bsetup > Sbreak always (by algebra), so
    the level stack is consistent.
  - What was implemented: per-ETF state machine above; modes: full
    (trend + reversal), trend-only (Bbreak/Sbreak breakouts), and a
    6-ETF equal-weight sleeve. O/H/L/C dividend-adjusted via the
    AdjClose/Close factor; cash leg is the French daily risk-free rate.
  - Validation: no published return figure is replicated (community
    strategy). Mechanism checks: breakout hit-rate, reversal rescue
    rate (reversals that avoid the subsequent adverse excursion).

ALGORITHM INTUITION:
  Yesterday's range sets today's battleground as six levels. The outer
  pair (Bbreak/Sbreak) assumes a genuine volatility expansion continues
  (trend). The inner structure assumes the opposite: a push past the
  observation level (Ssetup/Bsetup) that fails to hold and closes back
  through the reversal level (Senter/Benter) means the breakout traders
  are trapped -- their forced exit becomes the system's entry. It is a
  bet on both continuation AND on failed-breakout mean reversion,
  sequenced so the failure mode of the trend leg is the entry signal of
  the reversal leg. The pivot-centering makes the levels symmetric and
  self-scaling to recent volatility.

WHEN IT WORKS:
  Days with clean intraday structure proxied at daily scale: strong
  directional days (H_t >> Bbreak with C_t holding high -- trend leg
  rides), and failed-breakout days (spike above Ssetup then weak close
  below Senter -- reversal leg shorts the trap). Works when daily
  extremes are informative about intraday sequencing, i.e. trending or
  trap-and-reverse regimes.
WHEN IT DOESN'T:
  Inside days where neither level is touched: the system sits in the
  prior position and churns on noise. Gap-and-go days: the open gaps
  beyond Bbreak/Sbreak and the daily bar can't distinguish a clean
  breakout from a trap (both H_t and the reversal condition can trigger
  on the same bar -- reversal priority then flips against the gap).
  Prolonged low-volatility grinds where the band compresses and levels
  trigger on noise.

PAPER-UNIQUE ITEMS:
  - Six pivot levels from one (H+L+C)/3 anchor with fixed 1x/2x range
    multiples -- not a generic pivot-point system (no R1/R2/S1/S2 ladder).
  - The observation-then-reversal two-step (Ssetup-then-Senter): the
    reversal requires the trap to be SET (extreme touched) before the
    trigger (close back through) counts. Distinct from simple
    close-vs-pivot reversal rules.
  - Trend and reversal legs share the same levels: the reversal entry
    IS the trend leg's failure exit (Senter/Benter double as the
    backhand trigger).
  - Always-in-the-market character in full mode (flat only before the
    first signal); trend-only mode is the breakout-half control.

DRAWDOWN ANATOMY (all [observed], SPY full mode, 1993-02->2026-10):
  - Jul 1995 -> Feb 2026 (trough): -88.4%, never recovered in-sample.
    Cause: same structural bleed as Dual Thrust -- the symmetric
    long/short reversal system shorts equity indices ~half the time
    across a multi-decade bull market, and the daily bar cannot
    distinguish a clean intraday breakout from a trap (both the trend
    trigger and the reversal condition can fire on the same daily bar;
    reversal priority then flips against gap-and-go days). The
    breakout-only control (-2.99% CAGR) beats the full system (-5.84%),
    i.e. the reversal overlay -- the system's signature feature --
    subtracts value at daily scale [observed]: most "failed breakouts"
    identified from daily H/L/C appear to have been continuations the
    next day [inferred mechanism].
  - Lesson: R-Breaker's edge is intraday sequencing (observe-then-
    reverse within the session); compressed to daily bars the trap
    detection misfires. Documented negative; the six-level mechanism is
    new to the library.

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

CASH = "CASH"


ETF6 = ["SPY", "EFA", "GLD", "TLT", "USO", "VNQ"]  # OHLC parquet coverage

# Per-mode ticker roles (the config; Algo logic reads these, never literals).
MODE_PARAMS = {
    "rbreaker_spy": {"tickers": {"etfs": ["SPY"], "cash": "CASH"}},
    "rbreaker_spy_trend": {"tickers": {"etfs": ["SPY"], "cash": "CASH"}},
    "rbreaker_6etf": {"tickers": {"etfs": ["SPY", "EFA", "GLD", "TLT", "USO", "VNQ"], "cash": "CASH"}},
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
    """Dividend-adjusted OHLC via the AdjClose/Close factor."""
    cl = o[(t, "Close")].astype(float)
    ac = o[(t, "Adj Close")].astype(float)
    f = (ac / cl).replace([np.inf, -np.inf], np.nan).ffill().fillna(1.0)
    out = {}
    for fld in ("Open", "High", "Low", "Close"):
        out[fld] = o[(t, fld)].astype(float) * f
    return pd.DataFrame(out)


def _rbreaker_levels(hi, lo, cl):
    """Six R-Breaker levels from the prior day's H/L/C (classic formulas)."""
    pivot = (hi + lo + cl) / 3.0
    rng = hi - lo
    return {
        "bbreak": hi + 2.0 * (pivot - lo),  # 突破买入价
        "ssetup": pivot + rng,  # 观察卖出价
        "senter": 2.0 * pivot - lo,  # 反转卖出价
        "benter": 2.0 * pivot - hi,  # 反转买入价
        "bsetup": pivot - rng,  # 观察买入价
        "sbreak": lo - 2.0 * (hi - pivot),  # 突破卖出价
    }


def _rbreaker_position(hi, lo, cl, with_reversal=True):
    """Daily-bar R-Breaker state machine.

    Levels from day t-1 (known at close t-1); day t's H/L/C tested at
    close t; resulting position held during day t+1 (caller executes at
    open t+1). Reversal overlay evaluated after trend so a failed
    breakout flips the position, as in the classic.
    """
    lv = _rbreaker_levels(hi.shift(1), lo.shift(1), cl.shift(1))
    pos = pd.Series(0.0, index=cl.index)  # position HELD during day d
    cur = 0.0
    bbreak = lv["bbreak"].values
    ssetup = lv["ssetup"].values
    senter = lv["senter"].values
    benter = lv["benter"].values
    bsetup = lv["bsetup"].values
    sbreak = lv["sbreak"].values
    H = hi.values
    L = lo.values
    C = cl.values
    for i in range(len(cl) - 1):
        if np.isnan(bbreak[i]):
            pos.iloc[i + 1] = cur
            continue
        # --- trend leg ---
        if H[i] >= bbreak[i]:
            cur = 1.0
        elif L[i] <= sbreak[i]:
            cur = -1.0
        # --- reversal overlay (failed-breakout backhand) ---
        if with_reversal:
            if H[i] >= ssetup[i] and C[i] < senter[i]:
                cur = -1.0
            elif L[i] <= bsetup[i] and C[i] > benter[i]:
                cur = 1.0
        pos.iloc[i + 1] = cur
    return pos


class RBreaker(Algo):
    """R-Breaker six-level trend+reversal system, daily-bar adaptation."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="rbreaker_spy", tickers=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        if tickers is not None:
            t = dict(tickers)
            self._etfs = list(t["etfs"])
            self.cash = t["cash"]
            self.tickers = self._etfs + [self.cash]
        elif mode in ("rbreaker_spy", "rbreaker_spy_trend"):
            self.tickers = ["SPY", CASH]
            self._etfs = ["SPY"]
            self.cash = CASH
        elif mode == "rbreaker_6etf":
            self.tickers = list(ETF6) + [CASH]
            self._etfs = list(ETF6)
            self.cash = CASH
        else:
            raise ValueError(f"Unknown RBreaker mode: {mode}")
        self.with_reversal = mode != "rbreaker_spy_trend"
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="rbreaker_spy", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown RBreaker mode: {mode}")
        cfg = MODE_PARAMS[mode]
        return cls(mode=mode, tickers=kwargs.pop("tickers", cfg["tickers"]), **kwargs)

    def run_daily_direct(self, ohlc=None, initial_wealth=1.0):
        o = _load_ohlc() if ohlc is None else ohlc
        rf = _load_rf()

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
            pos = _rbreaker_position(d["High"], d["Low"], cl, with_reversal=self.with_reversal)
            # FORWARD open-to-open relatives: the position held during
            # day d is entered at open d (signal from close d-1) and
            # marked at open d+1, so X[d] = O_{d+1} / O_d. The backward
            # ratio O_d / O_{d-1} would credit the pre-entry overnight
            # gap -- a one-day lookahead (caught Oct 12 2026: it printed
            # Sharpe > 3). Last bar has no next open -> 1.0.
            x_oo = (op.shift(-1) / op).fillna(1.0)
            X_d[t] = x_oo.values
            # Convention A: the repo runner holds B[t-1] during day t's
            # return window (B.shift(1)). pos[d] is the position HELD
            # during day d, so it must be encoded at d-1; otherwise the
            # runner holds every position one day late vs the documented
            # design (caught Oct 13 2026: runner path lagged the validated
            # design by a day on a daily breakout system). Last bar -> 0.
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
    "rbreaker_spy": RBreaker,  # SPY, full: trend + reversal
    "rbreaker_spy_trend": RBreaker,  # SPY, breakout-only (Bbreak/Sbreak)
    "rbreaker_6etf": RBreaker,  # EW SPY/EFA/GLD/TLT/USO/VNQ, full
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"RBreaker": ["rbreaker_spy", "rbreaker_spy_trend", "rbreaker_6etf"]}


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("R-BREAKER (Chinese futures-community 6-level trend+reversal)")
    print("Daily-bar adaptation: levels from day t-1, day-t H/L/C tested")
    print("at close t, position from open t+1, open-to-open returns.")
    print("=" * 72)
    for mode in MODE_REGISTRY:
        algo = RBreaker.from_registry(mode)
        res = algo.run_daily_direct()
        # Runner convention: B[t] is the decision encoded at t (pos for
        # day t+1); the runner holds B.shift(1), so replicate it here.
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        eq = (1 + rets).cumprod()
        s = compute_stats(eq)
        b = res.B[algo._etfs].abs().sum(axis=1)
        print(
            f"  {mode:16s} {eq.index[0].date()} -> "
            f"{eq.index[-1].date()}  CAGR {s['CAGR']:6.2%}  "
            f"Sharpe {s['Sharpe']:5.2f}  MaxDD {s['MaxDD']:7.2%}  "
            f"days-in {100.0 * (b > 1e-9).mean():4.1f}%"
        )


if __name__ == "__main__":
    main()
