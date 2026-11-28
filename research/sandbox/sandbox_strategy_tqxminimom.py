#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TradeQuantiX "Momentum Mini-Portfolio" single-stock systems, Parts 1-3.

Implements Parts 1-3 of the TradeQuantiX Momentum Mini-Portfolio series as
sandbox candidates (Part 4, the ETF Diversifier, is already in the library as
strategy_tqxdiversifier.py and is out of scope here):

  - Part 1 (TSX, 2026-07-26): monthly rotational momentum on the TSX with a
    DUAL-FACTOR ranking (high momentum + low volatility), top 15 stocks per
    factor, and a hybrid trend-following exit.
  - Part 2 (USA, 2026-08-20): daily pullback momentum across three US
    sub-universes (S&P 100 / Nasdaq 100 / Russell 1000, 1/3 capital each),
    cross-sectional momentum ranking WITHIN each universe, entry ONLY when a
    high-momentum stock is >=15% below its 252-day high, 5 positions per
    universe (15 total), close-based execution, weekly rebalance on >10%
    drift, trailing stop in the baseline.
  - Part 3 (ASX, 2026-09-16): monthly rotation on ASX large caps AND small
    caps with designated allocations to each, ranked on the author's
    "short-biased ROC blend" factor.

All five modes are DAILY-BAR, CLOSE-EVALUATED systems with SAME-CLOSE
execution (closing-auction convention per the article). The B.shift(1) in
the P&L accounting is Convention-A bookkeeping (B[t] decided at close t
earns over (t, t+1]), NOT an execution lag: entries are recorded at the
same close the signal is computed on (run(): held[c] = px at close.iloc[i]).
OPTIMISTIC-BIAS CAVEAT (F1, 2026-10-19 review): a signal that requires the
closing price cannot be traded in that same closing auction in reality; a
live implementation would need the next session's price. The article states
"close-based evaluation/execution ... closing auction", so same-close is
faithful to the author's stated methodology, but the backtest numbers are
gross of this implementation shortfall.

DATA FEASIBILITY (checked 2026-10-19):
  - data/membership/ has PIT membership only for sp500, nasdaq100, dow30,
    sp600. There is NO S&P 100 (OEX), NO Russell 1000 (RUI), NO TSX and NO
    ASX membership, and no TSX/ASX price panels.
  - Consequence: the TSX-native and ASX-native systems CANNOT be built on
    real repo data, and we do NOT fake universes. They are implemented as
    US-ADAPTED modes (clearly labeled), and the native modes are marked
    infeasible below. The Part 2 US system is built faithfully on feasible
    universes with two documented universe substitutions:
      OEX (S&P 100) -> Dow 30 PIT (mega-cap blue-chip sleeve)
      RUI (Russell 1000) -> S&P 500 PIT (broad large/mid-cap sleeve)
    NDX (Nasdaq 100) uses nasdaq100 PIT directly.

MODES:
  - tqxminimom_us_pullback        Part 2 faithful: 3 sleeves x 5, pullback 15%
  - tqxminimom_us_nopullback      Part 2 no-pullback variant (author trades both)
  - tqxminimom_us_deeppullback    Part 2 deep-pullback variant, 25% (V-recovery sleeve)
  - tqxminimom_tsx_dualfactor_usadapt   Part 1, US-adapted (S&P 500 PIT)
  - tqxminimom_asx_shortroc_usadapt     Part 3, US-adapted (NDX large / SP600 small)

SOURCE:
  - Site: TradeQuantiX newsletter, "Systematic Trading with TradeQuantiX",
    Momentum Mini-Portfolio Development series (2026).
    Part 1 - TSX Momentum (2026-07-26):
      https://www.tradequantixnewsletter.com/p/momentum-mini-portfolio-development
    Part 2 - USA Pullback Momentum (2026-08-20):
      https://www.tradequantixnewsletter.com/p/momentum-mini-portfolio-development-302
    Part 3 - ASX Momentum (2026-09-16):
      https://www.tradequantixnewsletter.com/p/momentum-mini-portfolio-development-80b
    (Part 4 - ETF Diversifier (2026-10-09) is already in the library as
    strategy_tqxdiversifier.py; see sandbox REJECTED.md 2026-10-16.)
  - Replication status: LABELED RECONSTRUCTION of the stated rules.
    Extraction was done from article text (2026-10-19); all performance
    charts in the articles are image-only, so no numeric source targets
    could be read for Parts 2-3. Part 1 published baseline (read from text):
    ROR 17.95% / Sharpe 1.71 / MaxDD -23.24% / vol 9.97% (TSX, ~1990s->2026).
    The TSX/ASX final system code lives in the author's private GitHub and
    was not accessible; rules below follow the article text exactly, and
    every gap is labeled DOCUMENTED INFERENCE or DOCUMENTED DEVIATION.
  - What was implemented:
    Part 2 faithful core: three independent sub-universe sleeves at 1/3
    capital each; cross-sectional 252d-total-return ranking WITHIN each
    sleeve; entry requires (a) rank <= 5, (b) pullback >= 15% from 252-day
    high, (c) 252d momentum factor > 0, (d) uptrend, (e) PIT member at
    signal date, (f) price >= $5; close-based daily evaluation, same-close
    execution (closing-auction convention; see the F1 optimistic-bias caveat
    in the header); trailing stop; weekly rebalance when a position drifts >10%
    (relative) from its ideal size. No-pullback (0%) and deep-pullback (25%)
    variants are the author's own studied variants.
    Part 1 adaptation: month-end rotation; momentum factor (252d ROC) and
    low-volatility factor (252d realized vol) each independently hold their
    top 15 (as stated in the article); 50/50 between factors; hybrid exit =
    month-end rotation PLUS intra-month trend exit (close < 200DMA).
    Part 3 adaptation: month-end rotation; "short-biased ROC blend" ranking;
    designated 50/50 allocation to a large-cap sleeve and a small-cap
    sleeve; low liquidity floor ($1M/day, 20d avg dollar volume).
  - Our deviations / inferences (all labeled in code):
    (a) Momentum factor window: the Part 2 article says only "the factor
        ranking mechanism to be greater than zero" — 252-trading-day total
        return is OUR inference (the 12m standard; matches the author's
        252-day-high pullback framing). NOTE (F2, 2026-10-19 review):
        factor > 0 is also a HOLDING condition, not just an entry filter —
        the exit block liquidates any held stock whose 252d momentum turns
        negative, even with its rank intact (DOCUMENTED EXTENSION;
        consistent with our -6.5% avg loss vs the author's ~-10%).
    (b) "Uptrend" is undefined in the article — implemented as close above
        the 200-day SMA (DOCUMENTED INFERENCE). NOTE (F2): it is also a
        HOLDING condition, not just an entry filter — a held stock is
        exited on a daily close below its 200-day SMA (DOCUMENTED
        EXTENSION).
    (c) Trailing-stop % is never stated — implemented as 15% from the
        trailing peak (DOCUMENTED INFERENCE; consistent with the author's
        "losing trades tend to be around a 10% loss on average" and the 15%
        pullback framing).
    (d) Rotation hold buffer: entry rank <= 5; for the no-pullback variant
        exit when full-universe rank > 7 (DOCUMENTED INFERENCE; the article
        gives no buffer).
    (d2) Entry/exit ranking split (DOCUMENTED INTERPRETATION): the article
        says a stock "must be 15% off the yearly highs TO BE CONSIDERED FOR
        ENTRY" — so the top-5 entry ranking is computed WITHIN the
        pullback-filtered candidate set (a full-universe top-5 gated by the
        pullback would almost never fill, contradicting the author's
        "somewhat high exposure"). Exits use the FULL-universe momentum
        rank so winners can run past new highs (the author's avg winner
        runs ~1.5 months past the highs); the pullback filter is
        entry-only. Because pullback-filtered entries sit at full-universe
        rank ~30 (median, measured on NDX), the exit is "rank falls out of
        the top 50% of the universe" (exit_rank_frac=0.5) — a tight absolute
        buffer churned entries out in ~4 days (measured), contradicting the
        author's published 51-day average winning hold.
    (e) OEX->Dow30 PIT and RUI->S&P500 PIT universe substitutions
        (DOCUMENTED DEVIATION; no OEX/RUI PIT membership or panels exist).
        Sleeves trade independently and MAY hold the same stock (faithful:
        the article's nominal system does this; its "unique universe" study
        was a separate robustness test, not the traded system).
        CONCENTRATION CAVEAT (F5, 2026-10-19 review): the OEX sleeve trades
        top-5 of the 30-stock Dow (16.7% of its universe) vs the article's
        top-5 of the 100-stock S&P 100 (5%) — 3.3x the selectivity, on a
        price-weighted mega-cap index. This weakens the "faithful" claim
        for the OEX sleeve specifically; the NDX sleeve (top-5 of ~100)
        and the S&P 500 sleeve (top-5 of ~500) are much closer to the
        article's selectivity.
    (f) Min price $5 and the Part 3 liquidity floor $1M/day are OUR
        choices (article requires "minimum liquidity, minimum stock price,
        common stock" without thresholds; index PIT membership inherently
        satisfies common-stock/liquidity for Parts 1-2).
    (g) Part 1 "hybrid trend-following exit" mechanics are not specified in
        text — implemented as month-end rotation + daily close<200DMA exit
        (DOCUMENTED INFERENCE).
    (h) Part 3's short-biased ROC blend equation is IMAGE-ONLY in the
        article — implemented as 0.50*ROC(21) + 0.25*ROC(63) + 0.15*ROC(126)
        + 0.10*ROC(252) (DOCUMENTED INFERENCE of "short-biased" weighting).
        Final position counts and the large/small allocation split are also
        unstated — implemented as top 10 per sleeve, 50/50 (INFERENCE).
        The score > 0 screen is applied to Part 3 as well (DOCUMENTED
        EXTENSION; the article states factor > 0 for Part 2 only) — F4.
    (i) Price panels start 2015-01-02 (repo data), so effective start is
        ~2016-01 after the 252d warmup, vs the author's multi-decade
        backtests. Idle cash earns 0%.
    (j) TSX-native and ASX-native modes are INFEASIBLE on repo data
        (no TSX/ASX membership or price panels) — not built; documented here
        instead of faked.

ALGORITHM INTUITION:
  Part 2: pure cross-sectional momentum with a value-flavored entry. Most
  momentum systems buy stocks at all-time highs; this one only buys
  high-momentum stocks trading >=15% below their 252-day high, i.e. it
  buys the pullback inside an intact uptrend. The bet is that the pullback
  entry gets the system green fast (the author shows winners revert to the
  highs within weeks on average) while the momentum + uptrend + trailing
  stop keep the left tail from behaving like naive mean reversion. The
  three-sleeve structure is "luck-net" diversification: ranking is relative
  to each universe, so NDX/OEX/RUI produce different top-5 lists and the
  system harvests the average momentum outcome instead of betting on one
  universe. The no-pullback variant is the same engine without the value
  filter; trading both covers the "buy the highs" and "buy the dip" views.
  Part 1: two independent judges (momentum rank, low-vol rank) each pick 15
  stocks; momentum harvests trend persistence, low-vol harvests the
  low-volatility anomaly's better risk-adjusted returns; the hybrid exit
  lets the trend leg cut losers intra-month instead of waiting for the
  month-end rotation. Part 3: a short-horizon-biased momentum factor (more
  weight on 1-3 month ROC) rotated monthly across BOTH large and small caps
  with designated allocations, because the author's factor research showed
  momentum works across liquidity bands but small caps carry a bigger
  (noisier) premium.

WHEN IT WORKS:
  Sustained trending regimes where leadership rotates but doesn't collapse:
  the pullback entries refill quickly (V-shaped sector rotations, 2020-2021
  and 2023-2026 style AI/mega-cap runs), and the three sleeves take turns
  leading. The TSX dual-factor and ASX blend modes work when monthly
  momentum persists across the broad market (the author's factor work shows
  monotonic decile spreads on 5-50 day horizons).

WHEN IT DOESN'T:
  Fast, deep, non-recovering drawdowns: pullbacks keep getting deeper, the
  trailing stop fires repeatedly, and the system churns (2008, Mar-2020).
  Choppy range-bound years where pullbacks never reach new highs (the TSX
  system's 2018-2023 flat patch). Momentum crashes (2009-style reversals)
  hit all three sleeves at once because they are the same engine on
  overlapping large-cap universes. For the monthly modes, a single bad
  month-end rotation date can dominate a year's outcome (timing luck the
  author explicitly accepts).

PAPER-UNIQUE ITEMS:
  - Entry requires >=15% pullback from the 252-day high for a stock that
    still ranks top-5 on momentum, has positive 252d momentum and sits in an
    uptrend (value entry inside momentum).
  - Three independent sub-universe sleeves (OEX/NDX/RUI) at 1/3 capital
    each, ranked WITHIN universe — overlapping holdings allowed.
  - Weekly rebalance triggered only when a position drifts >10% (relative)
    from its ideal size; rotation otherwise.
  - Part 1: dual independent factors (momentum + low volatility), top 15
    per factor, monthly rotation, hybrid trend exit.
  - Part 3: short-biased ROC blend factor; designated large-cap AND
    small-cap allocations in one system; deliberately LOW liquidity floor
    (author's finding: a floor "removes winners, not just losers").
  - Close-based evaluation with same-close execution (closing-auction
    convention; see the F1 optimistic-bias caveat in the header).

DRAWDOWN ANATOMY:
  (Measured on our 2016-01 -> 2026-10-09 sandbox smoke runs, 2026-10-19;
  author's charts are image-only so no source episodes could be read.
  All episodes observed in OUR runs on US-adapted universes; mechanism
  notes are inferred from the rules. Returns are gross of costs and the
  price panels miss 7-41% of PIT ever-members — see validation caveats.)
  - tqxminimom_us_pullback (16.89% / 0.77 / -31.2%):
    Feb-2020 -> Mar-2020 -> recovered Jul-2020, -31.2% (worst): COVID crash
    — pullback entries kept catching falling knives; trailing stops fired
    across all three sleeves. Jan-2025 -> Apr-2025 (-28.2%, recovered
    Jun-2025): 2025 tariff selloff, same mechanism. Jun-2026 -> Jul-2026
    (-27.4%, not recovered by Oct-2026): momentum unwind into the data end.
  - tqxminimom_us_nopullback (20.92% / 0.82 / -37.5%): same episodes but
    deeper (no pullback cushion): -37.5% Mar-2020, -33.9% Apr-2025, and a
    -31.8% grind Feb-2021 -> Mar-2023 (2022 bear, recovered Jan-2024).
    Consistent with the article: the no-pullback variant has better
    standalone return but worse drawdowns.
  - tqxminimom_us_deeppullback (8.88% / 0.62 / -32.2%): lower return as the
    article predicts for deep pullbacks (more idle cash); still -32.2%
    MaxDD because fractional exits hold through drawdowns.
  - tqxminimom_tsx_dualfactor_usadapt (9.07% / 0.66 / -19.7%): shallowest
    drawdowns (low-vol sleeve ballast): -19.7% Jun-2026 (unrecovered),
    -19.1% Mar-2020, -17.0% Sep-2022 (recovered Feb-2024). MOM sleeve alone
    was 14.32% / -37.77%; LOWVOL sleeve 2.26% / -16.02% — the dual-factor
    diversification thesis holds mechanically.
  - tqxminimom_asx_shortroc_usadapt (31.86% / 0.80 / -44.8%): numbers NOT
    trustworthy — 59-85% panel coverage (no delisted names), no costs on
    ~6x annual turnover, P&L concentrated in a few rockets (SEZL +0.87 of
    equity). Worst: Mar-2018 -> Mar-2020 -> Jun-2020, -44.8%.

WHERE TO FIND RESULTS:
  - Source articles: URLs in SOURCE above; extraction notes in
    docs/literature/web/tradequantix-minimom/source.md + notes.md
    (PDF capture unavailable from this environment; rule text saved).
  - Sandbox: research/sandbox/sandbox_strategy_tqxminimom.py (this file).
  - Smoke-run numbers (2026-10-19, ~2016-01 -> 2026-10-09, repo PIT panels,
    no costs, see DRAWDOWN ANATOMY for episodes):
      tqxminimom_us_pullback:          16.89% CAGR / 0.77 Sharpe / -31.2% MaxDD
      tqxminimom_us_nopullback:        20.92% / 0.82 / -37.5%
      tqxminimom_us_deeppullback:       8.88% / 0.62 / -32.2%
      tqxminimom_tsx_dualfactor_usadapt: 9.07% / 0.66 / -19.7%
      tqxminimom_asx_shortroc_usadapt: 31.86% / 0.80 / -44.8% (unreliable:
        survivorship bias + no costs; see validation notes)
    Raw JSON: /tmp/tqxminimom_smoke3.json (ephemeral); findings file:
    goals/full-strategy-library-run-and-ranked-results/hidden_files/research_2026-10-19.md
  - NOT in the paper map / full library run (sandbox is invisible to the
    runner until promotion).

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
  - New validation run -> update WHERE TO FIND RESULTS with new file paths
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
"""

import os
from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

from algo import Algo

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
DATA = os.path.join(REPO_ROOT, "data")
MEMBERSHIP = os.path.join(DATA, "membership")

DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_ohlcv.parquet", "nasdaq100_ohlcv.parquet", "dow30_ohlcv.parquet", "sp600_ohlcv.parquet"],
    "csv": ["membership/sp500.csv", "membership/nasdaq100.csv", "membership/dow30.csv", "membership/sp600.csv"],
}


# ======================================================================
# MODE REGISTRY
# ======================================================================
TQXMINIMOM_MODE_REGISTRY = {
    "tqxminimom_us_pullback": {
        "label": "TQX US Pullback Momentum (Part 2 faithful, 15% pullback)",
        "tickers": {"universe": ["NDX sleeve", "OEX sleeve", "RUI sleeve"], "cash": None},
        "sleeves": [
            {"panel": "nasdaq100", "capital": 1.0 / 3.0, "name": "NDX"},
            {"panel": "dow30", "capital": 1.0 / 3.0, "name": "OEX~DOW30"},
            {"panel": "sp500", "capital": 1.0 / 3.0, "name": "RUI~SP500"},
        ],
        "factor": "mom252",
        "eval_freq": "daily",
        "top_n": 5,
        "exit_buffer": 2,
        "exit_rank_frac": 0.5,
        "pullback_pct": 0.15,
        "trail_pct": 0.15,  # DOCUMENTED INFERENCE (article: no % given)
        "uptrend_sma": 200,  # DOCUMENTED INFERENCE ("in an uptrend")
        "mom_window": 252,  # DOCUMENTED INFERENCE ("factor ... > 0")
        "min_price": 5.0,  # DOCUMENTED INFERENCE
        "rebalance_every": 5,  # every 5 TRADING days (not calendar-weekly) — F8
        "drift_tol": 0.10,
        "trend_exit": False,
    },
    "tqxminimom_us_nopullback": {
        "label": "TQX US Momentum, no pullback filter (Part 2 variant)",
        "tickers": {"universe": ["NDX sleeve", "OEX sleeve", "RUI sleeve"], "cash": None},
        "sleeves": [
            {"panel": "nasdaq100", "capital": 1.0 / 3.0, "name": "NDX"},
            {"panel": "dow30", "capital": 1.0 / 3.0, "name": "OEX~DOW30"},
            {"panel": "sp500", "capital": 1.0 / 3.0, "name": "RUI~SP500"},
        ],
        "factor": "mom252",
        "eval_freq": "daily",
        "top_n": 5,
        "exit_buffer": 2,
        "pullback_pct": 0.0,
        "trail_pct": 0.15,
        "uptrend_sma": 200,
        "mom_window": 252,
        "min_price": 5.0,
        "rebalance_every": 5,  # every 5 TRADING days (not calendar-weekly) — F8
        "drift_tol": 0.10,
        "trend_exit": False,
    },
    "tqxminimom_us_deeppullback": {
        "label": "TQX US Pullback Momentum, deep 25% pullback (Part 2 variant)",
        "tickers": {"universe": ["NDX sleeve", "OEX sleeve", "RUI sleeve"], "cash": None},
        "sleeves": [
            {"panel": "nasdaq100", "capital": 1.0 / 3.0, "name": "NDX"},
            {"panel": "dow30", "capital": 1.0 / 3.0, "name": "OEX~DOW30"},
            {"panel": "sp500", "capital": 1.0 / 3.0, "name": "RUI~SP500"},
        ],
        "factor": "mom252",
        "eval_freq": "daily",
        "top_n": 5,
        "exit_buffer": 2,
        "exit_rank_frac": 0.5,
        "pullback_pct": 0.25,
        "trail_pct": 0.15,
        "uptrend_sma": 200,
        "mom_window": 252,
        "min_price": 5.0,
        "rebalance_every": 5,  # every 5 TRADING days (not calendar-weekly) — F8
        "drift_tol": 0.10,
        "trend_exit": False,
    },
    "tqxminimom_tsx_dualfactor_usadapt": {
        "label": "TQX TSX dual-factor (Part 1) US-adapted: mom + low-vol, S&P500 PIT",
        "tickers": {"universe": ["S&P 500 PIT (TSX proxy)"], "cash": None},
        "sleeves": [
            {"panel": "sp500", "capital": 0.5, "name": "MOM", "factor": "mom252", "top_n": 15},
            {"panel": "sp500", "capital": 0.5, "name": "LOWVOL", "factor": "lowvol", "top_n": 15},
        ],
        "factor": "dual_tsx",
        "eval_freq": "monthly",
        "exit_buffer": 2,
        "pullback_pct": 0.0,
        "trail_pct": 0.0,
        "uptrend_sma": 200,  # hybrid trend exit (DOCUMENTED INFERENCE).
        # F3: the 200-SMA screen also gates MOM-sleeve
        # ENTRIES (via _sleeve_indicators) — Part 1
        # specifies a trend EXIT only; the entry filter
        # is a DOCUMENTED EXTENSION, labeled 2026-10-19.
        "mom_window": 252,
        "min_price": 5.0,
        "rebalance_every": None,
        "drift_tol": 0.10,
        "trend_exit": True,
    },
    "tqxminimom_asx_shortroc_usadapt": {
        "label": "TQX ASX short-biased ROC blend (Part 3) US-adapted: NDX/SP600",
        "tickers": {"universe": ["Nasdaq100 PIT (large-cap sleeve)", "S&P600 PIT (small-cap sleeve)"], "cash": None},
        "sleeves": [
            {"panel": "nasdaq100", "capital": 0.5, "name": "LARGE", "factor": "shortroc", "top_n": 10},
            {"panel": "sp600", "capital": 0.5, "name": "SMALL", "factor": "shortroc", "top_n": 10},
        ],
        "factor": "shortroc",
        "eval_freq": "monthly",
        "exit_buffer": 2,
        "pullback_pct": 0.0,
        "trail_pct": 0.0,
        "uptrend_sma": 0,
        "mom_window": 252,
        "min_price": 5.0,  # same $5 floor as the other modes (NOT lower;
        # the article gives no threshold) — F7 comment fixed
        "min_dollar_vol": 1_000_000,  # DOCUMENTED INFERENCE (author: low floor)
        "liq_window": 20,
        "rebalance_every": None,
        "drift_tol": 0.10,
        "trend_exit": False,
    },
}
MODE_REGISTRY = TQXMINIMOM_MODE_REGISTRY


@dataclass
class TQXMiniMomResults:
    B: pd.DataFrame
    X: pd.DataFrame
    equity: pd.Series


# ======================================================================
# data loading
# ======================================================================
def _load_panel(which: str) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """(close, volume) DataFrames for a repo OHLCV panel, weekday-filtered."""
    path = os.path.join(DATA, f"{which}_ohlcv.parquet")
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Missing price panel {path}; cannot build TQXMiniMom sleeve '{which}'. Refusing to degrade silently."
        )
    df = pd.read_parquet(path)
    close = df["Close"].copy()
    vol = df["Volume"].copy()
    close.index = pd.to_datetime(close.index).tz_localize(None)
    vol.index = close.index
    # normalize to datetime64[ns] on both sides (repo datetime convention)
    close.index = close.index.as_unit("ns")
    vol.index = vol.index.as_unit("ns")
    mask = close.index.dayofweek < 5
    close = close.loc[mask].sort_index()
    vol = vol.loc[mask].sort_index()
    close = close[~close.index.duplicated(keep="first")]
    vol = vol.reindex(close.index)
    return close, vol


def _load_members(which: str) -> pd.DataFrame:
    path = os.path.join(MEMBERSHIP, f"{which}.csv")
    m = pd.read_csv(path, parse_dates=["date_added", "date_removed"])
    m["date_added"] = pd.to_datetime(m["date_added"]).dt.as_unit("ns")
    m["date_removed"] = pd.to_datetime(m["date_removed"]).dt.as_unit("ns")
    return m


def _member_matrix(idx: pd.DatetimeIndex, m: pd.DataFrame, cols: List[str]) -> pd.DataFrame:
    """PIT membership boolean matrix aligned to the price index."""
    mat = pd.DataFrame(False, index=idx, columns=cols)
    for t in cols:
        spells = m[m["ticker"] == t]
        if spells.empty:
            continue  # ticker in price panel but not in membership -> never eligible
        sel = pd.Series(False, index=idx)
        for _, r in spells.iterrows():
            s = idx >= r["date_added"]
            if pd.notna(r["date_removed"]):
                s &= idx < r["date_removed"]
            sel |= s
        mat[t] = sel.values
    return mat


# ======================================================================
# strategy
# ======================================================================
class TQXMiniMom(Algo):
    """TradeQuantiX Momentum Mini-Portfolio Parts 1-3 (sandbox)."""

    def __init__(self, name="TQXMiniMom", **kwargs):
        cfg = dict(kwargs)
        super().__init__(min_history_days=cfg.get("mom_window", 252) + 5)
        self.cfg = cfg
        self.name = cfg.get("label", name)

    @classmethod
    def from_registry(cls, mode: str, **kwargs) -> "TQXMiniMom":
        key = mode.lower()
        if key not in TQXMINIMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown TQXMiniMom registry mode: {mode}")
        cfg = TQXMINIMOM_MODE_REGISTRY[key].copy()
        label = cfg.get("label", key)
        cfg = {k: v for k, v in cfg.items() if k != "tickers"}
        cfg.update(kwargs)
        return cls(name=label, **cfg)

    # ----------------------------------------------------------
    # indicator engine (vectorized, no lookahead)
    # ----------------------------------------------------------
    def _sleeve_indicators(self, close: pd.DataFrame, vol: pd.DataFrame, members: pd.DataFrame, factor: str):
        w = int(self.cfg.get("mom_window", 252))
        sma_n = int(self.cfg.get("uptrend_sma", 0) or 0)
        pb = float(self.cfg.get("pullback_pct", 0.0))
        min_price = float(self.cfg.get("min_price", 0.0) or 0.0)
        data_ok = close.notna() & (close > 0)

        if factor == "mom252":
            score = close / close.shift(w) - 1.0
            rank_all = score.rank(axis=1, ascending=False, method="min")
            screen_base = data_ok & members & (score > 0)
            if sma_n:
                sma = close.rolling(sma_n).mean()
                screen_base &= close > sma
                data_ok &= sma.notna()
            screen_entry = screen_base.copy()
            if pb > 0:
                hi = close.rolling(w).max()
                screen_entry &= (close / hi - 1.0) <= -pb
                data_ok &= hi.notna()
            screen_entry &= close >= min_price
            screen_base &= close >= min_price
            # entry ranking is computed WITHIN the pullback-filtered set
            # ("must be 15% off the yearly highs TO BE CONSIDERED FOR ENTRY");
            # exit ranking uses the full-universe rank so winners can run
            # past new highs (the author's avg winner runs 1.5 months past
            # the highs). DOCUMENTED INTERPRETATION of the article text.
            rank_entry = score.where(screen_entry).rank(axis=1, ascending=False, method="min")
            return score, rank_all, rank_entry, screen_base, data_ok

        if factor == "lowvol":
            lr = np.log(close / close.shift(1))
            avol = lr.rolling(w).std() * np.sqrt(252.0)
            avol = avol.where(avol > 0)
            score = -avol  # higher score = lower vol
            rank = score.rank(axis=1, ascending=False, method="min")
            screen = data_ok & members & avol.notna() & (close >= min_price)
            return score, rank, rank, screen, data_ok

        if factor == "shortroc":
            # DOCUMENTED INFERENCE: the article's equation is image-only.
            # Short-biased blend of rates of change over 21/63/126/252 days.
            roc = lambda n: close / close.shift(n) - 1.0
            score = 0.50 * roc(21) + 0.25 * roc(63) + 0.15 * roc(126) + 0.10 * roc(252)
            rank = score.rank(axis=1, ascending=False, method="min")
            screen = data_ok & members & score.notna() & (score > 0)
            screen &= close >= min_price
            mdv = self.cfg.get("min_dollar_vol", 0) or 0
            if mdv:
                lw = int(self.cfg.get("liq_window", 20))
                dvol = (close * vol).rolling(lw).mean()
                screen &= dvol >= float(mdv)
                screen &= dvol.notna()
            return score, rank, rank, screen, data_ok

        raise ValueError(f"Unknown factor '{factor}'")

    # ----------------------------------------------------------
    # main loop
    # ----------------------------------------------------------
    def run(self, price_df: pd.DataFrame = None) -> TQXMiniMomResults:
        """Self-loading run: ignores price_df, loads repo panels per sleeve."""
        cfg = self.cfg
        eval_freq = cfg.get("eval_freq", "daily")
        trail = float(cfg.get("trail_pct", 0.0) or 0.0)
        trend_exit = bool(cfg.get("trend_exit", False))
        sma_n = int(cfg.get("uptrend_sma", 0) or 0)
        reb_every = cfg.get("rebalance_every")
        drift_tol = float(cfg.get("drift_tol", 0.10))

        sleeve_books: Dict[str, pd.DataFrame] = {}
        sleeve_closes: Dict[str, pd.DataFrame] = {}

        for s in cfg["sleeves"]:
            panel = s["panel"]
            capital = float(s["capital"])
            top_n = int(s.get("top_n", cfg.get("top_n", 5)))
            buf = int(cfg.get("exit_buffer", 2))
            factor = s.get("factor", cfg.get("factor", "mom252"))

            close, volume = _load_panel(panel)
            members = _load_members(panel)
            cols = [c for c in close.columns if c in set(members["ticker"].unique())]
            if len(cols) < top_n:
                raise ValueError(
                    f"Sleeve '{s['name']}' ({panel}): only {len(cols)} PIT tickers with prices, need >= {top_n}."
                )
            close = close[cols].replace(0, np.nan).ffill()
            volume = volume.reindex(columns=cols)
            mem_mat = _member_matrix(close.index, members, cols)

            # _data_ok is returned for API symmetry; run() does not use it
            # (warmup gating is baked into the screens) — F6 dead code removed.
            score, rank_all, rank_entry, screen, _data_ok = self._sleeve_indicators(close, volume, mem_mat, factor)
            if trend_exit and sma_n:
                sma = close.rolling(sma_n).mean()

            idx = close.index
            rets = close.pct_change(fill_method=None)
            if eval_freq == "monthly":
                se = pd.Series(idx, index=idx)
                me = se.groupby([se.index.year, se.index.month]).max()
                eval_mask = idx.isin(set(me.values))
            else:
                eval_mask = np.ones(len(idx), dtype=bool)

            B = pd.DataFrame(0.0, index=idx, columns=cols)
            held: Dict[str, float] = {}  # ticker -> trailing peak price
            target: Dict[str, float] = {}  # ticker -> target book weight
            w_held = pd.Series(0.0, index=cols)
            tw = capital / top_n  # ideal absolute book weight per position

            for i in range(len(idx)):
                r = rets.iloc[i].fillna(0.0)
                port_r = float((w_held * r).sum())
                w_now = w_held * (1.0 + r) / (1.0 + port_r) if (1.0 + port_r) != 0 else w_held.copy()
                ci = close.iloc[i]
                is_eval = bool(eval_mask[i])

                # update trailing peaks for held positions
                if held:
                    for h in list(held):
                        px = ci.get(h, np.nan)
                        if pd.notna(px):
                            held[h] = max(held[h], float(px))

                # ---- exits ----
                exited = False
                for h in list(held):
                    px = ci.get(h, np.nan)
                    if pd.isna(px):
                        continue
                    if trail and px < held[h] * (1.0 - trail):
                        del held[h]
                        exited = True
                        continue
                    if trend_exit and sma_n:
                        sm = sma.iloc[i].get(h, np.nan)
                        if pd.notna(sm) and px < sm:
                            del held[h]
                            exited = True
                            continue
                    if is_eval:
                        rk = rank_all.iloc[i].get(h, np.nan)
                        ok = bool(screen.iloc[i].get(h, False))
                        if float(cfg.get("pullback_pct", 0.0) or 0.0) > 0:
                            # Pullback modes: entries typically sit at
                            # full-universe rank ~30 (median) because the
                            # pullback filter excludes the very top of the
                            # momentum list. Exit only when momentum truly
                            # decays: rank falls out of the top
                            # exit_rank_frac of the universe. A tight
                            # absolute buffer would churn entries out in
                            # days (measured). DOCUMENTED INFERENCE.
                            n_uni = len(cols)
                            exit_rk = float(cfg.get("exit_rank_frac", 0.5)) * n_uni
                        else:
                            # No pullback filter: entry and exit ranks share
                            # the same basis; classic rotation buffer.
                            exit_rk = top_n + buf
                        if (not ok) or (pd.isna(rk) or rk > exit_rk):
                            del held[h]
                            exited = True

                # ---- entries (evaluation days only) ----
                entered = False
                if is_eval and len(held) < top_n:
                    rk_i = rank_entry.iloc[i]
                    cands = [c for c in cols if c not in held and pd.notna(rk_i.get(c, np.nan)) and rk_i[c] <= top_n]
                    cands.sort(key=lambda c: rk_i[c])
                    for c in cands[: top_n - len(held)]:
                        px = ci.get(c, np.nan)
                        if pd.notna(px):
                            held[c] = float(px)
                            entered = True

                # ---- rebalance / resize ----
                if exited or entered or set(held) != set(target):
                    target = {h: tw for h in held}
                    w_t = pd.Series(0.0, index=cols)
                    for h, wt in target.items():
                        w_t[h] = wt
                    B.iloc[i] = w_t
                elif reb_every and held and i % int(reb_every) == int(reb_every) - 1:
                    tgt = pd.Series(target).reindex(list(held)).fillna(0.0)
                    drift = ((w_now[list(held)] - tgt).abs() / tgt.replace(0, np.nan)).fillna(0.0)
                    if bool((drift > drift_tol).any()):
                        target = {h: tw for h in held}
                        w_t = pd.Series(0.0, index=cols)
                        for h, wt in target.items():
                            w_t[h] = wt
                        B.iloc[i] = w_t
                    else:
                        B.iloc[i] = w_now
                else:
                    B.iloc[i] = w_now
                w_held = B.iloc[i]

            sleeve_books[s["name"]] = B
            sleeve_closes[s["name"]] = close

        # ---- combine sleeves into one book ----
        all_cols: List[str] = []
        for B in sleeve_books.values():
            for c in B.columns:
                if c not in all_cols:
                    all_cols.append(c)
        ref_idx = next(iter(sleeve_books.values())).index
        Bbook = pd.DataFrame(0.0, index=ref_idx, columns=all_cols)
        for B in sleeve_books.values():
            Bbook[B.columns] = Bbook[B.columns].add(B, fill_value=0.0)

        combined_close = pd.concat([df for df in sleeve_closes.values()], axis=1)
        combined_close = combined_close.loc[:, ~combined_close.columns.duplicated()]
        combined_close = combined_close.reindex(columns=all_cols)
        X = combined_close.pct_change(fill_method=None).add(1.0).fillna(1.0)

        # trim leading no-position period (never emit pre-data weights)
        active = Bbook.abs().sum(axis=1) > 1e-12
        if active.any():
            first = active.idxmax()
            Bbook = Bbook.loc[first:]
            X = X.loc[first:]

        port = (Bbook.shift(1) * (X - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        self._last_result = TQXMiniMomResults(B=Bbook, X=X, equity=equity)
        return self._last_result


__all__ = ["TQXMiniMom", "TQXMINIMOM_MODE_REGISTRY", "MODE_REGISTRY", "TQXMiniMomResults"]


def describe_results(res: TQXMiniMomResults) -> Dict[str, float]:
    """CAGR / Sharpe / MaxDD from an equity curve."""
    eq = res.equity.dropna()
    n = len(eq)
    if n < 2:
        return {"cagr": np.nan, "sharpe": np.nan, "maxdd": np.nan, "start": None, "end": None}
    yrs = n / 252.0
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
    dr = eq.pct_change().dropna()
    sharpe = float(dr.mean() / dr.std() * np.sqrt(252.0)) if dr.std() > 0 else np.nan
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return {
        "cagr": cagr,
        "sharpe": sharpe,
        "maxdd": maxdd,
        "start": str(eq.index[0].date()),
        "end": str(eq.index[-1].date()),
        "final": float(eq.iloc[-1]),
    }


if __name__ == "__main__":
    for _mode in TQXMINIMOM_MODE_REGISTRY:
        _algo = TQXMiniMom.from_registry(_mode)
        print(f"constructed OK: {_mode} -> {type(_algo).__name__}")
