#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Source: DelphiAlpha (2026-10-13), "How Market Feedback Loops Affect
    Alpha", https://delphicalpha.substack.com/p/research-how-market-feedback-loops
    (Sourced via the Working-paper/data lane dossier, 2026-10-20.
    Literature capture: docs/literature/web/delphialpha-feedback-loops/
    source.md. Practitioner newsletter post — no PDF exists; the post
    text is the source of record.)
  - Status: LABELED RECONSTRUCTION (practitioner newsletter, not
    peer-reviewed; Part 2 walk-forward comparison announced, not yet
    published at build time). Grade: PARTIAL-positive (see Validation).
  - What we implemented (from the post):
    * WEEKLY overlay (not standalone): each week, zero any momentum
      position that "pushed" further in the trend's direction while
      liquidity was low.
    * Strong trend = 20-day return large relative to the asset's own
      volatility.
    * Low liquidity = average of two ranks — (a) price impact per
      dollar traded (|daily ret| / dollar volume, Amihud), (b) daily
      trading range ((High-Low)/Close) — each ranked vs the asset's
      own trailing year; average rank in the top third.
    * Push = the week moved further in the trend's direction
      (sign(week ret) == sign(20d trend)); else "pause".
    * Base strategies (paper): three weekly vol-scaled momentum
      variants — 20-day; 20/60/120/250-day multi-lookback; three-speed
      MA crossover. We implement the multi-lookback (paper's headline).
    * 10 bps round-trip costs in the paper's net numbers.
  - Our deviations / labeled choices:
    (a) Universe: 786-ticker PIT S&P 500 panel (paper: current S&P 500
        members — author-disclosed survivorship, noted not corrected).
    (b) "Large" trend/vol: |20d ret| / 20d vol > 1.0 (labeled).
    (c) Liquidity ranks vs trailing 252d; top-third = avg rank > 2/3
        (labeled per the paper's "top third").
    (d) Weekly rebalance on Fridays; vol-scaled (20d vol, 15% target).
    (e) 0 bps in the headline run; cost sensitivity measured (paper:
        10 bps — see Validation; costs cut AGAINST us, not for us).
    (f) PIT bad-print filter (|daily ret| > 50% trailing 252d) and
        gross-return clip [0.5, 1.5] in the accounting frame X.
    (g) After zeroing filtered names, each side is renormalized back
        to 0.5 gross; the paper says "everything else is unchanged".
        Measured no-renorm filtered: 2.84% / 0.32 / -23.26% at 10.5%
        vol (vs 3.34% / 0.34 / -24.12% renormalized) — immaterial.
        KEPT at promotion, still labeled.
    (h) Base construction detail the post never specifies (decile
        tails, 0.5/0.5 gross, ±5% single-name clip on the raw
        vol-scaled weights before ranking) — all labeled choices;
        the companion construction post is paywalled (checked
        2026-10-23).
  - Published results: S&P 500 stocks 2006–2026 — multi-lookback net
    Sharpe 0.34 → 0.49 (crossover 0.21 → 0.35), positive in 14–17 of
    20 years, t-stats 1.5–2.4. ETFs: no effect. Futures/currencies:
    worse. Next-week shortfall after push-under-low-liquidity ≈
    36–41 bps (stocks/ETFs) vs 7 bps (futures) — mechanism = temporary
    price impact. The post publishes NO CAGR or MaxDD — Sharpe only.
  - Validation checks: (1) filtered Sharpe > base Sharpe (paper:
    0.34→0.49); (2) filter fires selectively (not every week);
    (3) the shortfall mechanism: filtered-out positions underperform
    next week (paper: 36–41 bps).
  - Measured standalone (786-ticker PIT panel, 2016-01 -> 2026-10-09,
    0 bps; sandbox build, reproduced exactly by this root file):
      base      1.72% / 0.20 / -27.62%
      filtered  3.34% / 0.34 / -24.12%  (filter_rate 8.6%)
    Check (1) PASSES directionally (+0.14 Sharpe, vs paper's +0.15);
    check (2) PASSES (8.6% selective); check (3) RUN 2026-10-23:
    filtered-out positions earn -16.1 bps the next week (signed) vs
    +2.5 bps for kept positions — an 18.7 bps shortfall, same sign
    as the paper's 36-41 bps at roughly half strength (n=6,611
    filtered events).
    SECOND-LOOK AUDIT (2026-10-23; Maulin flagged the levels as
    "seem low"): line-by-line re-audit against the post's text found
    NO coding bug — T+1 execution (Friday signal, next session's
    return), 0.5/0.5 gross weights, filter conditions as specified;
    the baseline reproduces exactly. The level gap (ours 0.20/0.34
    GROSS vs the paper's 0.34/0.49 NET) is explained by:
    (i) WINDOW — our panel starts 2015, so we hold 2016-2026 only.
        Base Sharpe is -0.06 in 2016-2020 vs +0.45 in 2021-2026;
        the paper's 2006-2026 window spans a stronger momentum
        decade our data cannot test.
    (ii) UNIVERSE — the paper uses CURRENT S&P 500 members
        (author-disclosed survivorship, inflates levels); ours PIT.
    (iii) CONSTRUCTION — the post never specifies decile vs quintile
        vs per-name sizing, a vol target, or a trend threshold.
        Variants measured on 2016-2026 (base/filtered Sharpe):
        raw-sum ranking 0.22/0.29; quintile tails 0.11/0.19;
        per-name vol-scaled continuous 0.21/0.30; no bad-print
        filter 0.14/0.28; smoothed liquidity ranks (filtered) 0.27.
        No reading of the post approaches its levels on this window.
    Costs cut AGAINST us: at the paper's 10 bps round-trip, ours
    fall to base 0.48% / 0.10 and filtered 1.64% / 0.20. (An earlier
    sandbox draft blamed "cost differences" for the level gap —
    wrong-signed; corrected by the audit.)
    Verdict: PARTIAL-positive — the filter's delta and mechanism
    replicate at reduced strength; the base's low level on
    2016-2026 is real, not a build error. The overlay (not the
    base) is the novel contribution. Do NOT claim the paper's
    levels for this implementation.
  - PROMOTION (2026-10-23, at Maulin's approval after the second-look
    audit): plumbing only, logic byte-identical to the sandbox build
    (research/sandbox/sandbox_strategy_feedbackfilter.py, kept as a
    record): (1) data loads via ensure_cache("sp500_ohlcv.parquet")
    (already registered in data/ensure_cache.py, builder
    data/pull_ohlcv.py); (2) SELF_LOADING + DATA_SOURCES declared;
    (3) index normalized to datetime64[ns] at load (repo convention);
    (4) registry entries carry "tickers" and from_registry copies
    config (S2.6); (5) WHERE TO FIND RESULTS rewritten for the root
    locations. Standalone root run reproduces the sandbox numbers
    exactly (see WHERE TO FIND RESULTS for the runner figures).

ALGORITHM INTUITION:
  Momentum works because trends persist — but some of the "trend" is
  just your own footprints. When a stock has a strong 20-day run AND
  liquidity is thin (high price impact, wide ranges), the marginal
  buyer pushes the price further than fundamentals warrant; the
  impact is temporary and reverses the next week (~36–41 bps
  shortfall). The filter identifies exactly this configuration —
  strong trend + low liquidity + this week pushed further — and steps
  aside for a week, sidestepping the reversal. The bet: part of
  momentum's return is compensation for providing liquidity, and part
  is an illusion created by demanding it; the filter keeps the
  former and skips the latter. It does nothing for ETFs (deep
  liquidity, no impact) and hurts in futures (different
  microstructure) — the effect is stock-specific.

WHEN IT WORKS:
  Thin-liquidity momentum episodes: small/mid-cap runs where price
  impact is high. Works when the 20-day trend is driven by steady
  buying pressure rather than a single news jump (the "push" needs a
  week of follow-through to identify). On our window the overlay's
  edge concentrated in 2021-2026 (base Sharpe +0.45 there) — the
  filter can only harvest what the base generates.

WHEN IT DOESN'T:
  Deep-liquidity large caps (no price impact to reverse); futures/
  currencies (paper: worse); news-driven gaps (the filter sees a
  "push" but the move is permanent repricing, not temporary impact —
  stepping aside misses the drift). And when cross-sectional
  momentum itself is dead (our 2016-2020: base Sharpe -0.06), the
  overlay has nothing to refine — the filtered book still earned
  only ~breakeven-to-low over that half of the window.

PAPER-UNIQUE ITEMS:
  - The "push vs pause" distinction: only weeks that EXTEND the trend
    under low liquidity are filtered; consolidating weeks are kept.
  - Liquidity as the average of two ranks (Amihud + range), each vs
    the asset's own history — cross-sectionally adaptive.
  - The 36–41 bps next-week shortfall as the mechanism test.
  - Explicit non-result: no effect on ETFs, negative on futures.

DRAWDOWN ANATOMY:
  - Observed (root build, 2016-01-08 -> 2026-10-09): worst episode
    for BOTH books is the COVID momentum reversal — peak 2020-03-18
    -> trough 2020-06-08, base -27.62% / filtered -24.12%. The
    filter shaves ~3.5pp off the depth but not the duration: the
    base did not regain its 2020 peak until 2026-05-11, the filtered
    book until 2025-06-02 — a six-year underwater grind, because the
    base earned ~nothing over 2016-2020 (Sharpe -0.06) and the
    recovery had to wait for the 2021+ momentum regime. Cause: a
    grinding factor reversal, not a single crash day — the long/
    short book bled on both legs as leadership inverted.
  - Observed: next-largest episode -9.81% (base) / -9.99%
    (filtered), peak 2026-06-22 -> trough 2026-07-29 — routine
    momentum chop; the filter did not help here (marginally deeper),
    consistent with it trimming only push-weeks, not reversals.
  - Episode class: momentum crashes (2009 in the paper's window).
    The filter is long/short momentum — it inherits momentum's
    crash risk; the filter only trims the push-weeks, it doesn't
    hedge factor reversal. [inferred]
  - Episode class: 2022-style thin-liquidity selloffs — the filter
    may over-trigger on the short side (push down under low
    liquidity), muting the profitable short-momentum leg. [inferred]
  - Lesson: this is a refinement, not a hedge — expect +0.1–0.15
    Sharpe, not crash protection.

WHERE TO FIND RESULTS:
  - Root file: strategy_feedbackfilter.py (this file); modes
    feedbackfilter_base / feedbackfilter_filtered.
  - Sandbox record: research/sandbox/sandbox_strategy_feedbackfilter.py
    (kept; its standalone numbers are identical to the root build's).
  - Standalone (this file, 2016-01 -> 2026-10-09, 0 bps):
    base 1.72% / 0.20 / -27.62%; filtered 3.34% / 0.34 / -24.12%.
  - Runner (run_all_strategies.py --strategy strategy_feedbackfilter):
    see docs/specs/strategy_feedbackfilter.md Sec. 9 for the recorded
    run; runner Sharpe is the runner convention (CAGR / vol, CAGR by
    calendar years — utils_plotting.compute_stats), NOT the
    standalone mean/std Sharpe, when the two differ.
  - Paper map: data/paper_algorithm_map.csv rows
    feedbackfilter_base / feedbackfilter_filtered.
  - Spec: docs/specs/strategy_feedbackfilter.md.
  - Source capture: docs/literature/web/delphialpha-feedback-loops/
    source.md (post text excerpts + what the post does not specify).
  - CI test: tests/test_feedbackfilter.py.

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
from dataclasses import dataclass

import numpy as np
import pandas as pd

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: F401

# Explicit data sources (declare-then-use): the strategy self-loads
# the 786-ticker S&P 500 OHLCV panel (data/sp500_ohlcv.parquet,
# builder data/pull_ohlcv.py, already registered in
# data/ensure_cache.py). SELF_LOADING (declare-then-use exempt); the
# runner's panel is ignored.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_ohlcv.parquet"],
    "csv": [],
}

# ---- Labeled parameters (see SOURCE) ----
LOOKBACKS = [20, 60, 120, 250]  # multi-lookback (paper's headline)
TREND_WIN = 20
TREND_TSTAT = 1.0  # (b) |20d ret|/vol > 1.0 = "strong"
LIQ_WIN = 252  # (c) liquidity ranks vs trailing year
LIQ_TOP_THIRD = 2.0 / 3.0
PUSH_WIN = 5  # week = 5 trading days
VOL_TARGET = 0.15  # vol scaling target
SPIKE_CAP = 0.50  # (f) bad-print filter


def _load_data():
    px = pd.read_parquet(ensure_cache("sp500_ohlcv.parquet"))
    closes = px["Close"].astype(float).sort_index()
    highs = px["High"].astype(float).sort_index()
    lows = px["Low"].astype(float).sort_index()
    vols = px["Volume"].astype(float).sort_index()
    # Datetime-resolution convention: normalize to datetime64[ns].
    for frame in (closes, highs, lows, vols):
        frame.index = pd.to_datetime(frame.index).tz_localize(None).as_unit("ns")
    return closes, highs, lows, vols


# ============================================================
# FEEDBACK-FILTER MODE REGISTRY (2 modes)
# ============================================================
FEEDBACK_MODE_REGISTRY = {
    "feedbackfilter_base": {
        "label": "Multi-lookback weekly momentum, no filter (control)",
        "tickers": {"universe_panel": "sp500_ohlcv.parquet"},
        "filtered": False,
        "citation": ("DelphiAlpha (2026-10-13), control."),
    },
    "feedbackfilter_filtered": {
        "label": "Multi-lookback + feedback-loop filter (paper)",
        "tickers": {"universe_panel": "sp500_ohlcv.parquet"},
        "filtered": True,
        "citation": ("DelphiAlpha (2026-10-13), filtered."),
    },
}

MODE_REGISTRY = FEEDBACK_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"FeedbackFilter": ["feedbackfilter_base", "feedbackfilter_filtered"]}


@dataclass
class FeedbackResults:
    B: pd.DataFrame
    X: pd.DataFrame
    equity: pd.Series


class FeedbackFilter(Algo):
    """DelphiAlpha (2026) market-feedback-loop filter on weekly
    multi-lookback momentum: zero push-under-low-liquidity positions."""

    # Self-loading: run() ignores the runner's panel and loads its own
    # OHLCV panel via ensure_cache (see DATA_SOURCES).
    SELF_LOADING = True

    def __init__(self, filtered=True, mode="feedbackfilter_filtered", **kwargs):
        super().__init__(min_history_days=LIQ_WIN + 30, **kwargs)
        self.filtered = filtered
        self.mode = mode
        self.config = FEEDBACK_MODE_REGISTRY[mode].copy()
        self.tickers = dict(self.config["tickers"])

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "FeedbackFilter":
        key = mode.lower()
        if key not in FEEDBACK_MODE_REGISTRY:
            raise ValueError(f"Unknown feedbackfilter mode: {mode}")
        cfg = FEEDBACK_MODE_REGISTRY[key].copy()
        cfg["tickers"] = dict(cfg["tickers"])  # copy nested dicts too (S2.6)
        kwargs.pop("mode", None)
        return FeedbackFilter(filtered=cfg["filtered"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> FeedbackResults:
        closes, highs, lows, vols = _load_data()
        idx = closes.index
        tickers = list(closes.columns)

        # (f) PIT bad-print filter.
        rets_d = closes.pct_change()
        bad = (rets_d.abs() > SPIKE_CAP).rolling(252, min_periods=252).max()

        # Multi-lookback momentum signal (sum of standardized trailing
        # returns), vol-scaled.
        mom = sum(closes / closes.shift(lb) - 1.0 for lb in LOOKBACKS)
        vol20 = rets_d.rolling(TREND_WIN).std() * np.sqrt(252)
        raw_w = mom / LOOKBACKS[0] / vol20.replace(0, np.nan) * VOL_TARGET
        raw_w = raw_w.clip(-0.05, 0.05)  # single-name cap (labeled)
        raw_w[bad > 0] = np.nan

        # Weekly rebalance dates (Fridays).
        fridays = idx[idx.dayofweek == 4]
        rdates = fridays[fridays >= idx[LIQ_WIN]]

        weekly_w = pd.DataFrame(0.0, index=rdates, columns=tickers)
        n_filtered = 0
        n_total = 0
        if self.filtered:
            # Liquidity ranks: Amihud + range, each vs trailing 252d.
            dvol = vols * closes
            amihud = rets_d.abs() / dvol.replace(0, np.nan)
            trange = (highs - lows) / closes.replace(0, np.nan)
            amihud_rank = amihud.rolling(LIQ_WIN).rank(pct=True)
            range_rank = trange.rolling(LIQ_WIN).rank(pct=True)
            liq_score = (amihud_rank + range_rank) / 2.0
            # Trend t-stat and push.
            ret20 = closes / closes.shift(TREND_WIN) - 1.0
            tstat = ret20 / (rets_d.rolling(TREND_WIN).std() * np.sqrt(TREND_WIN)).replace(0, np.nan)
            ret5 = closes / closes.shift(PUSH_WIN) - 1.0

        for T in rdates:
            w = raw_w.loc[T].dropna()
            # Decile long/short on the momentum signal.
            if len(w) < 50:
                continue
            lo, hi = w.quantile(0.1), w.quantile(0.9)
            longs = w[w >= hi].index
            shorts = w[w <= lo].index
            wl = pd.Series(0.0, index=tickers)
            wl[longs] = 0.5 / max(len(longs), 1)
            wl[shorts] = -0.5 / max(len(shorts), 1)
            if self.filtered:
                strong = tstat.loc[T].abs() > TREND_TSTAT
                lowliq = liq_score.loc[T] > LIQ_TOP_THIRD
                push = np.sign(ret5.loc[T]) == np.sign(ret20.loc[T])
                filt = (strong & lowliq & push).reindex(tickers).fillna(False)
                n_total += int((wl != 0).sum())
                n_filtered += int((filt & (wl != 0)).sum())
                wl[filt] = 0.0
                # Renormalize to keep 0.5/0.5 gross (deviation (g)).
                lp, sp = wl[wl > 0].sum(), wl[wl < 0].sum()
                if lp > 0:
                    wl[wl > 0] *= 0.5 / lp
                if sp < 0:
                    wl[wl < 0] *= -0.5 / sp
            weekly_w.loc[T] = wl

        self._filter_rate = n_filtered / n_total if n_total else 0.0

        B = weekly_w.reindex(idx, method="ffill").fillna(0.0)
        first = rdates[0]
        B = B.loc[B.index >= first]
        Xg = closes.pct_change().add(1.0).fillna(1.0).loc[B.index]
        Xg = Xg.clip(lower=0.5, upper=1.5)  # (f) cap bad prints
        port = (B.shift(1) * (Xg - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return FeedbackResults(B=B, X=Xg, equity=equity)


__all__ = ["FeedbackFilter", "FEEDBACK_MODE_REGISTRY", "FeedbackResults", "MODE_REGISTRY"]


# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        cagr = float(eq.iloc[-1] ** (252.0 / n) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd

    for _smoke_mode in FEEDBACK_MODE_REGISTRY:
        _smoke_algo = FeedbackFilter.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _c, _s, _d = _stats(_res.equity)
        _fr = getattr(_smoke_algo, "_filter_rate", 0.0)
        print(
            f"{_smoke_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} filter_rate={_fr:.1%} (n={len(_res.equity)})",
            flush=True,
        )
    print("paper: multi-lookback net Sharpe 0.34 -> 0.49 (10bps).")
