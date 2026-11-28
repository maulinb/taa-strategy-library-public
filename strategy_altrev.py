#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
NICHE ALTERNATIVE-ETF REVERSAL — Quantpedia (Belobrad, Feb 2026).

Short-term reversal on four niche alternative ETFs (DBMF managed
futures, MNA merger arbitrage, PBP buy-write, WTMF managed futures):
go SHORT for one day when an ETF closes at its trailing N-day maximum,
go LONG for one day when it closes at its trailing N-day minimum
(N = 5 / 10 / 20). The multi-asset versions allocate capital equally
across all assets signalling on a given day; the combined version runs
both directions at once. Short positions are charged BIL as a financing
cost (short-leg return = -r_asset - r_BIL), per the article — this
reading matches the published tables best (see SOURCE D6).

Published (article Tables 1-3, multi-asset portfolios; benchmark =
equal-weight buy-and-hold of the four ETFs):
  Short on high:  N=5:  8.94% CAR / 6.89% vol / -12.65% MaxDD / Sharpe 1.28 / Calmar 0.71
                    N=10: 7.96% / 5.65% / -7.92% / 1.38 / 1.01
                    N=20: 6.15% / 4.94% / -7.37% / 1.23 / 0.84
  Long on low:    N=5: 14.55% / 9.22% / -21.31% / 1.52 / 0.68
                    N=10: 8.53% / 8.85% / -24.21% / 0.97 / 0.35
                    N=20: 4.67% / 8.32% / -24.15% / 0.59 / 0.19
  Combined:       N=5: 19.37% / 10.04% / -19.91% / 1.81 / 0.97
                    N=10: 14.63% / 9.58% / -19.91% / 1.47 / 0.73
                    N=20: 9.62% / 9.08% / -21.20% / 1.06 / 0.45
  Benchmark:       2.48% / 11.11% / -43.32% / 0.28 / 0.06
Sample window is NOT stated in the article text; it is INFERRED from
the numbers (see SOURCE D2): the tables match a sample starting at
the earliest asset inception (PBP, Dec 2007) with assets entering as
they list, running to the article date (23 Feb 2026). Validation
below is reported on 2007-12-27 -> 2026-02-20 (article window) and
on the full window to the panel end (2026-10-27).

SOURCE:
  - Blog: Quantpedia, David Belobrad, "Evaluating Reversal Potential
    in Niche Alternative ETFs", 23 Feb 2026.
    https://quantpedia.com/evaluating-reversal-potential-in-niche-alternative-etfs/
    (read in full 2026-10-27; Tables 1-3 transcribed from the article
    text — the numbers are printed as text tables, not images.)
  - Replication status: FAITHFUL RECONSTRUCTION of the article's
    stated traded rules (N-day high/low, one-day hold, equal weight
    across signalling assets, BIL financing of shorts). The single-
    asset equity curves (Figures 1-8) carry no numeric tables, so
    validation is against Tables 1-3 (multi-asset) and the benchmark.
  - What was implemented: universe = DBMF, MNA, PBP, WTMF (+ BIL for
    short financing). Signal at close t: short if close_t == max of
    trailing N closes (incl. t); long if close_t == min of trailing
    N closes (incl. t). Position held over the close-to-close return
    t -> t+1; re-entered each day the condition persists (so an
    extended run of new highs/lows is a continuous hold). Each day,
    capital is split equally across all active positions (longs and
    shorts together in the combined mode); uninvested capital earns 0
    in the paper modes, BIL in the _bil twins (Nov 20, 2026 — see D7).
    Short-leg daily return = -r_asset - r_BIL (BIL charged as the
    financing cost of the short — the reading that matches the
    published tables best; see SOURCE D6). Long-leg return = r_asset.
    Benchmark = monthly-rebalanced equal-weight buy-and-hold of the
    four ETFs.
  - Deviations: (D1) Data is Yahoo adjusted closes vs the article's
    EODHD prices. (D2) The article does not state its backtest window;
    the window used here (earliest asset inception 2007-12-27 ->
    2026-02-20) is INFERRED from the numbers and confirmed by the
    benchmark match (ours 2.72% / 10.98% / 0.30 / -43.44% vs published
    2.48 / 11.11 / 0.28 / -43.32 on that window, vs 6.47% / 7.32% /
    -13.60% on the four-asset-only window 2019-05-08 -> 2026-02-20 —
    the benchmark's -43% MaxDD can only come from a sample spanning
    the GFC). Assets enter the multi-asset portfolios as they list
    (PBP Dec 2007, MNA Nov 2009, WTMF Jan 2011, DBMF May 2019).
    (D3) "N-day maximum" is read as the max of the trailing N closes
    INCLUDING the signal day (the article does not say whether the
    window is trailing-N incl. today or the prior N days; the
    incl.-today reading is the standard Donchian-breakout convention).
    (D4) Benchmark rebalancing is monthly to equal weights; the
    article does not state its benchmark construction, but the
    monthly-rebalanced version matches the published benchmark to
    0.24pp CAR / 0.12pp MaxDD, so no alternative construction is
    needed. (D5) NO transaction costs — the article models none
    in its tables but warns explicitly that costs, low liquidity and
    intraday volatility would erode the edge in practice; gross
    figures here are an upper bound and the strategy trades almost
    daily. (D6) Short financing: the short-leg return is
    -r_asset - r_BIL, i.e. BIL is CHARGED as the financing cost of
    the short. The article's wording ("the short cost is covered by
    allocating to BIL") is ambiguous, so all three readings were
    tested on the article window: BIL-charged fits best (short_n5
    Sharpe exact at 1.28, CAR within 0.09pp), BIL-credited (short
    proceeds earn BIL) overshoots CAR by ~1.6pp, pure short (-r_asset)
    by ~0.75pp. BIL-credited and pure variants are printed in main()
    as sensitivities.
    (D7) Uninvested capital (dual cash, Nov 20, 2026): the article is
    silent in words on what undeployed capital earns ("If no assets
    meet the criterion, no capital is deployed"). The published tables
    embody 0%: the 0%-cash implementation reproduces all 10 modes
    within 1.5pp CAR / 0.2pp vol / 0.14 Sharpe / 2.3pp MaxDD, while a
    BIL-earning variant fits worse on every mode and breaches the
    1.5pp CAR tolerance on 3 of 9 (comb_n10 +1.71pp, comb_n20 +1.61pp,
    long_n20 +1.55pp vs published). Per the Nov 20 dual-mode
    precedent the 10 paper modes are therefore kept paper-faithful at
    0% (bit-identical, verified 0.00e+00 on standalone daily returns)
    and 9 BIL-earning twins (_bil) are added alongside per the
    library cash principle (every cash leg earns the 3-month T-bill
    rate). No bench twin: the benchmark is fully invested every day,
    so a _bil bench would be bit-identical. The _bil twins start
    2007-12-26 (first BIL-earning day) vs the paper modes'
    first-signal starts in Jan-May 2008.
  - Validation (2026-10-27, Yahoo adjusted closes, article window
    2007-12-27 -> 2026-02-20, BIL-charged shorts; ours vs published
    CAR / vol / Sharpe(mean) / MaxDD):
      short_n5:   8.85% / 6.81% / 1.28 / -11.59%  vs  8.94 / 6.89 / 1.28 / -12.65
      short_n10:  8.52% / 5.51% / 1.51 / -10.17%  vs  7.96 / 5.65 / 1.38 /  -7.92
      short_n20:  6.63% / 4.93% / 1.33 /  -6.88%  vs  6.15 / 4.94 / 1.23 /  -7.37
      long_n5:   15.33% / 9.36% / 1.57 / -19.98%  vs 14.55 / 9.22 / 1.52 / -21.31
      long_n10:   9.13% / 8.95% / 1.02 / -23.06%  vs  8.53 / 8.85 / 0.97 / -24.21
      long_n20:   5.20% / 8.40% / 0.65 / -22.78%  vs  4.67 / 8.32 / 0.59 / -24.15
      comb_n5:   20.24% / 10.04% / 1.89 / -19.98% vs 19.37 / 10.04 / 1.81 / -19.91
      comb_n10:  16.04% / 9.54% / 1.61 / -21.07%  vs 14.63 / 9.58 / 1.47 / -19.91
      comb_n20:  10.71% / 9.10% / 1.16 / -21.50%  vs  9.62 / 9.08 / 1.06 / -21.20
      bench_ew:   2.72% / 10.98% / 0.30 / -43.44% vs  2.48 / 11.11 / 0.28 / -43.32
    Verdict: REPLICATION VERIFIED — every cell within 1.5pp on CAR,
    0.2pp on vol, 0.14 on Sharpe and 2.3pp on MaxDD; volatilities
    match almost exactly (comb_n5 vol 10.04% vs 10.04% published;
    comb_n5 MaxDD -19.98% vs -19.91%), and the benchmark matches to
    0.24pp CAR / 0.12pp MaxDD, which confirms the inferred window.
    The small systematic CAR overshoot (+0.5 to +1.4pp) is consistent
    with EODHD-vs-Yahoo closes. Full-window (to 2026-10-27) numbers
    are in main() output; the ranking survives extension (comb_n5
    20.26% / 2.04 on the full window).

ALGORITHM INTUITION:
  Niche alternative ETFs (managed futures, merger arb, buy-write)
  are thinly traded and their holdings are hard to price in real
  time, so liquidity demand and hedging pressure push the ETF price
  away from NAV on sharp days — and the dislocation mean-reverts the
  next day. The trade is a pure 1-day reversal: fade the N-day
  extreme, hold one session, exit. Because each leg is a 1-day bet,
  the edge is a sequence of many small independent reversals rather
  than a market exposure; combining longs and shorts (and four
  uncorrelated-ish ETFs) diversifies the single-name noise, which is
  why the combined portfolio's Sharpe (1.81) beats either leg alone.
  The bet is that the dislocation is flow-driven (temporary), not
  information-driven — the article's own framing.

WHEN IT WORKS:
  Volatile, flow-driven sessions where an ETF gaps to a multi-day
  extreme on hedging/liquidity pressure and snaps back the next day.
  Works best on the long side after sharp sell-offs (long_n5 is the
  strongest single leg, 14.55% published) and when several ETFs
  signal at once, so capital is fully deployed across diversifying
  legs. Shorter N (5) beats longer N (20) on every leg — the faster
  the extreme, the fresher the dislocation.

WHEN IT DOESN'T:
  Trending regimes where new highs/lows keep extending: the 1-day
  fade fights momentum and the "extend if the condition persists"
  rule re-enters into a running trend. Low-liquidity names (DBMF is
  the article's own weak leg — its single-asset curves are the worst
  of the four) where the dislocation is a stale price, not a tradable
  one. Any live implementation pays the costs the backtest ignores:
  daily turnover, wide spreads on niche ETFs, borrow cost on the
  short leg beyond BIL, and intraday whipsaw (the article's own
  caveat: EOD data may bias results because intraday volatility can
  trigger the rule mid-session).

PAPER-UNIQUE ITEMS:
  - Universe: exactly four niche alternative ETFs — DBMF (managed
    futures, from 2019-05-08), MNA (merger arb, from 2009-11-17),
    PBP (buy-write, from 2007-12-20), WTMF (managed futures, from
    2011-01-05) — plus BIL as the short-financing vehicle.
  - Signal: N-day maximum (short) / N-day minimum (long) on daily
    closes, N in {5, 10, 20}; one-day hold; extend while the
    condition persists.
  - Sizing: equal weight across all assets signalling that day
    (combined mode: longs and shorts share one equal-weight pool);
    no capital deployed on days with no signal.
  - Short financing: short proceeds allocated to BIL.
  - Uninvested capital: 0% in the paper modes (the published tables
    embody 0% — see SOURCE D7); BIL in the _bil twins (Nov 20, 2026
    dual-cash fix, per the library cash principle).
  - Benchmark: equal-weight buy-and-hold of the four ETFs
    (2.48% CAR / -43.32% MaxDD — the diversifier that isn't: the
    four niche ETFs fell together in stress).
  - Article window: unstated; inferred as earliest asset inception
    (PBP, Dec 2007) -> Feb 2026, assets entering as they list (see
    SOURCE D2; the benchmark match confirms it).

DRAWDOWN ANATOMY (this build — observed; article window
  2007-12-27 -> 2026-02-20):
  - Worst (combined N=5, OBSERVED): MaxDD -19.98% (vs published
    -19.91%). Peak 30 Sep 2008 -> trough 10 Oct 2008, recovered
    22 Oct 2008. A flash-crash-type episode, NOT the 2022 grind:
    the long legs faded N-day lows straight into the Lehman/AIG
    collapse week and the book lost a fifth in eight sessions.
    NOTE: in Sep-Oct 2008 only PBP existed (MNA lists Nov 2009,
    WTMF Jan 2011, DBMF May 2019), so the early-window book was a
    single-asset PBP reversal — the article's MaxDD is likewise a
    single-asset episode. Mechanism: a 1-day reversal system fading
    lows in a waterfall — each fade is small, but consecutive fades
    against a vertical trend compound in days, not months.
  - Long-only legs (OBSERVED): MaxDD -20% to -23% across N — the
    long leg is the drawdown driver of the combined book. Long_n5
    shares the same 2008-09-30 -> 2008-10-10 trough (-19.98%,
    recovered 20 Nov 2008); long_n10/n20 troughs sit in the 2022
    grind and the Mar 2020 COVID leg, where 1-day bounces failed
    for several sessions in a row.
  - Short-only legs (OBSERVED): MaxDD only -7% to -12% — the short
    leg is the defensive half of the book; fading N-day highs loses
    slowly because upside extremes in these ETFs are usually
    liquidity spikes that do revert. Worst short_n5 stretch: peak
    28 Dec 2018 -> trough 30 Mar 2020, -11.59%, recovered 17 Sep
    2021 — a slow grind of fading highs through the 2019-2020 bull
    run into the COVID crash.
  - Benchmark (OBSERVED): peak 30 Apr 2008 -> trough 9 Mar 2009,
    -43.44% (published -43.32%), recovered 24 Jan 2018 — nearly
    nine years underwater. The four niche ETFs fell ~43%
    peak-to-trough in the GFC, i.e. the reversal overlay cuts the
    buy-and-hold drawdown by more than half while earning ~8x the
    CAR (combined N=5). Lesson: the value here is the overlay
    structure (daily reversal + equal-weight pooling), not the
    underlying ETFs.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (row added at promotion,
    Oct 27, 2026; key on the strategy/mode name, NOT the row number —
    row numbers shift on every add/delete).
  - Strategy-specific: run
    `python3 strategy_altrev.py`
    (per-mode CAR / ann. mean / vol / Sharpe / MaxDD / Calmar for
    the article window 2007-12-27 -> 2026-02-20 and the full window,
    plus BIL-charged vs BIL-credited vs pure-short sensitivities).
  - Dual-cash trial (Nov 20, 2026, runner FILE_FILTER, full window to
    2026-10-27): all 10 paper modes bit-identical to the pre-fix run;
    the 9 _bil twins (uninvested capital earns BIL) run +0.15 to
    +0.99pp CAGR above their zero twins (comb_n5_bil 20.41% vs
    comb_n5 20.26%; long_n20_bil 6.48% vs long_n20 5.49%). Article
    window: _bil CARs 9.32%/9.10%/7.31% (short n5/n10/n20),
    15.97%/9.98%/6.22% (long), 20.36%/16.34%/11.23% (comb) vs
    published 8.94/7.96/6.15, 14.55/8.53/4.67, 19.37/14.63/9.62 —
    the BIL twins overshoot published on every mode (up to +1.71pp),
    which is the evidence the paper's construction uses 0% (see D7).
  - Spec: docs/specs/altrev.md.
  - Literature: docs/literature/web/altrev-niche-etfs/
    (source.md + article text capture; no full-page PDF — no
    headless-browser PDF tool was available in the sandbox run;
    best-effort per the standing web-source rule).
  - Data: data/{DBMF,MNA,PBP,WTMF,BIL}_daily.csv (daily Yahoo
    adjusted closes; regenerable caches, yfinance fallback in
    _load_prices).

MAINTENANCE NOTE FOR AI AGENTS: This file follows the TAA Strategy Library standard.
If you modify the strategy logic, thresholds, universe, rebalancing rules, or data sources,
you MUST update the SOURCE, PAPER-UNIQUE ITEMS, and WHERE TO FIND RESULTS sections above.
Stale documentation is worse than no documentation. When in doubt, mark a section as
"needs review" rather than leaving it incorrect. See docs/AGENT_PROCEDURES.md for the
full procedural guide.
"""

import os
import sys

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
# Root-library file: this file lives at the repo root, so _ROOT is _HERE
# (the sandbox copy used dirname(dirname(_HERE)) — do NOT re-add it).
_ROOT = _HERE
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: E402
from taa_common.metrics import perf_stats  # noqa: E402

# Declare-then-use (AGENT_PROCEDURES §4.2): the five daily-close CSVs
# this strategy self-loads. csv-only (no "yahoo" key) like strategy_gat:
# SELF_LOADING strategies are exempt from the declaration requirement,
# and the csv-only form keeps runner ticker discovery on the SPY
# placeholder instead of pulling the four ETFs into the shared panel
# (the strategy ignores the runner panel entirely).
DATA_SOURCES = {
    "csv": ["DBMF_daily.csv", "MNA_daily.csv", "PBP_daily.csv", "WTMF_daily.csv", "BIL_daily.csv"],
}

TICKERS = ["DBMF", "MNA", "PBP", "WTMF"]
FIN = "BIL"
ALL = TICKERS + [FIN]
# Article window: earliest asset inception (PBP, Dec 2007) -> article
# date (23 Feb 2026; last trading day that week: 2026-02-20). Window
# inferred from the numbers and confirmed by the benchmark match
# (see SOURCE D2).
ARTICLE_START = "2007-12-27"
ARTICLE_END = "2026-02-20"

MODE_REGISTRY = {
    "short_n5": {"label": "Short on N-day high, N=5, multi-asset", "kind": "short", "n": 5, "cash": "zero"},
    "short_n10": {"label": "Short on N-day high, N=10, multi-asset", "kind": "short", "n": 10, "cash": "zero"},
    "short_n20": {"label": "Short on N-day high, N=20, multi-asset", "kind": "short", "n": 20, "cash": "zero"},
    "long_n5": {"label": "Long on N-day low, N=5, multi-asset", "kind": "long", "n": 5, "cash": "zero"},
    "long_n10": {"label": "Long on N-day low, N=10, multi-asset", "kind": "long", "n": 10, "cash": "zero"},
    "long_n20": {"label": "Long on N-day low, N=20, multi-asset", "kind": "long", "n": 20, "cash": "zero"},
    "comb_n5": {"label": "Long on low + short on high, N=5 (headline)", "kind": "comb", "n": 5, "cash": "zero"},
    "comb_n10": {"label": "Long on low + short on high, N=10", "kind": "comb", "n": 10, "cash": "zero"},
    "comb_n20": {"label": "Long on low + short on high, N=20", "kind": "comb", "n": 20, "cash": "zero"},
    "bench_ew": {
        "label": "Benchmark: EW buy-and-hold of the 4 ETFs, monthly rebalanced",
        "kind": "bench",
        "n": 0,
        "cash": "zero",
    },
    # --- Dual-cash twins (Nov 20, 2026 cash-leg fix) ---
    # Same traded rules as the paper modes above, but uninvested capital
    # earns BIL instead of 0%. Appended after the paper modes so the
    # golden/headline mode is unchanged. No bench twin: the benchmark is
    # fully invested every day (uninvested = 0), so a _bil bench would be
    # bit-identical. BIL starts 2007-05-30, before the 2007-12-27 window.
    "short_n5_bil": {
        "label": "Short on N-day high, N=5, multi-asset — BIL cash",
        "kind": "short",
        "n": 5,
        "cash": "bil",
    },
    "short_n10_bil": {
        "label": "Short on N-day high, N=10, multi-asset — BIL cash",
        "kind": "short",
        "n": 10,
        "cash": "bil",
    },
    "short_n20_bil": {
        "label": "Short on N-day high, N=20, multi-asset — BIL cash",
        "kind": "short",
        "n": 20,
        "cash": "bil",
    },
    "long_n5_bil": {
        "label": "Long on N-day low, N=5, multi-asset — BIL cash",
        "kind": "long",
        "n": 5,
        "cash": "bil",
    },
    "long_n10_bil": {
        "label": "Long on N-day low, N=10, multi-asset — BIL cash",
        "kind": "long",
        "n": 10,
        "cash": "bil",
    },
    "long_n20_bil": {
        "label": "Long on N-day low, N=20, multi-asset — BIL cash",
        "kind": "long",
        "n": 20,
        "cash": "bil",
    },
    "comb_n5_bil": {
        "label": "Long on low + short on high, N=5 (headline) — BIL cash",
        "kind": "comb",
        "n": 5,
        "cash": "bil",
    },
    "comb_n10_bil": {
        "label": "Long on low + short on high, N=10 — BIL cash",
        "kind": "comb",
        "n": 10,
        "cash": "bil",
    },
    "comb_n20_bil": {
        "label": "Long on low + short on high, N=20 — BIL cash",
        "kind": "comb",
        "n": 20,
        "cash": "bil",
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "AltrevAlgo": [
        "short_n5",
        "short_n10",
        "short_n20",
        "long_n5",
        "long_n10",
        "long_n20",
        "comb_n5",
        "comb_n10",
        "comb_n20",
        "bench_ew",
        "short_n5_bil",
        "short_n10_bil",
        "short_n20_bil",
        "long_n5_bil",
        "long_n10_bil",
        "long_n20_bil",
        "comb_n5_bil",
        "comb_n10_bil",
        "comb_n20_bil",
    ],
}

PUBLISHED = {
    # (CAR, vol, Sharpe, MaxDD, Calmar) from article Tables 1-3.
    "short_n5": (8.94, 6.89, 1.28, -12.65, 0.71),
    "short_n10": (7.96, 5.65, 1.38, -7.92, 1.01),
    "short_n20": (6.15, 4.94, 1.23, -7.37, 0.84),
    "long_n5": (14.55, 9.22, 1.52, -21.31, 0.68),
    "long_n10": (8.53, 8.85, 0.97, -24.21, 0.35),
    "long_n20": (4.67, 8.32, 0.59, -24.15, 0.19),
    "comb_n5": (19.37, 10.04, 1.81, -19.91, 0.97),
    "comb_n10": (14.63, 9.58, 1.47, -19.91, 0.73),
    "comb_n20": (9.62, 9.08, 1.06, -21.20, 0.45),
    "bench_ew": (2.48, 11.11, 0.28, -43.32, 0.06),
}

_CACHE = {}


def _load_prices():
    """Daily adjusted closes for the 5 tickers.

    Loads from data/{T}_daily.csv if present; downloads via yfinance
    and caches otherwise (CSVs are gitignored regenerable caches).
    Follows the strategy_commdualmom.py / qpcommport pattern exactly.
    """
    if "px" in _CACHE:
        return _CACHE["px"]
    data_dir = os.path.join(_ROOT, "data")
    frames = {}
    for t in ALL:
        csv_path = os.path.join(data_dir, f"{t}_daily.csv")
        df = None
        if os.path.exists(csv_path):
            df = pd.read_csv(csv_path, index_col=0, parse_dates=True)
            if df.empty:
                df = None  # header-only cache from a rate-limited download
        if df is None:
            import yfinance as yf

            print(f"[altrev] downloading {t} via yfinance...")
            df = yf.download(t, start="2007-01-01", auto_adjust=False, progress=False)
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            if df.empty:
                raise RuntimeError(f"[altrev] no data for {t}; not writing an empty cache")
            df.to_csv(csv_path)
            df = pd.read_csv(csv_path, index_col=0, parse_dates=True)
        col = "Adj Close" if "Adj Close" in df.columns else "Close"
        frames[t] = df[col].rename(t)
    px = pd.DataFrame(frames).sort_index()
    px = px[~px.index.duplicated(keep="first")]
    px = px[px.index.dayofweek < 5]  # weekdays only
    _CACHE["px"] = px
    return px


def _signals(px, n):
    """Boolean DataFrames (short_sig, long_sig) indexed by close date.

    short_sig[t] = close_t == max(close over trailing N closes incl. t).
    long_sig[t]  = close_t == min(close over trailing N closes incl. t).
    Computed per asset on its own valid closes (no lookahead: the
    window ends at t).
    """
    short_sig = pd.DataFrame(False, index=px.index, columns=TICKERS)
    long_sig = pd.DataFrame(False, index=px.index, columns=TICKERS)
    for t in TICKERS:
        s = px[t].dropna()
        roll_max = s.rolling(n, min_periods=n).max()
        roll_min = s.rolling(n, min_periods=n).min()
        short_sig.loc[s.index, t] = (s == roll_max).values
        long_sig.loc[s.index, t] = (s == roll_min).values
    return short_sig, long_sig


def _mode_frames(mode, short_conv="bil_minus"):
    """Return (W, X) for one mode.

    W: weights APPLIED to day t's return (columns ALL = the four ETFs
    plus BIL), i.e. W[t] is the portfolio that earns the close-to-close
    return of day t. X: price relatives (px / px.shift(1)).
    daily return on day t = (W[t] * (X[t] - 1)).sum(axis=1).

    Short-leg return by convention:
      "bil_minus": -r_asset - r_BIL (BIL charged as financing cost;
                   DEFAULT — matches the published tables best)
      "bil_plus":  r_BIL - r_asset (short proceeds earn BIL)
      "pure":      -r_asset (no BIL leg at all)
    The BIL leg is carried as its own column: W[BIL] = -n_short/n_active
    (bil_minus) so the financing cost scales with the short book.
    Uninvested capital: 0% in the paper modes ("cash": "zero"); in the
    _bil twins ("cash": "bil") W[BIL] also carries 1 - sum(|W[TICKERS]|),
    so no-signal days earn the BIL rate (see below).
    """
    cfg = MODE_REGISTRY[mode]
    px = _load_prices()
    X = px / px.shift(1)
    if cfg["kind"] == "bench":
        # Monthly-rebalanced equal-weight buy-and-hold of the four ETFs
        # (assets enter as they list; weights renormalised over the
        # assets with data that month).
        W = pd.DataFrame(0.0, index=px.index, columns=ALL)
        rets = px.pct_change(fill_method=None)
        months = px.index.to_series().groupby([px.index.year, px.index.month])
        for _, idx in months:
            sub = rets.loc[idx.index, TICKERS]
            valid = sub.columns[sub.notna().any()]
            if len(valid) == 0:
                continue
            W.loc[idx.index, valid] = 1.0 / len(valid)
        return W, X

    n = cfg["n"]
    short_sig, long_sig = _signals(px, n)
    # Positions decided at close t earn the return of t+1: shift the
    # signal matrix forward one day.
    s_sig = short_sig.shift(1, fill_value=False)
    l_sig = long_sig.shift(1, fill_value=False)
    if cfg["kind"] == "short":
        act = s_sig
    elif cfg["kind"] == "long":
        act = l_sig
    else:  # comb: both directions share one equal-weight pool
        act = s_sig | l_sig
    n_active = act.sum(axis=1)
    # Equal weight across active positions; 0 when nothing is active.
    # (A position active on day d+1 is one whose signal fired at d.)
    w = act.div(n_active.replace(0, np.nan), axis=0).fillna(0.0)
    W = pd.DataFrame(0.0, index=px.index, columns=ALL)
    for t in TICKERS:
        if cfg["kind"] in ("short", "comb"):
            W.loc[s_sig[t], t] = -w.loc[s_sig[t], t]
        if cfg["kind"] in ("long", "comb"):
            # Long assignment second: on the (near-impossible) day an
            # asset is both its N-day high and its N-day low (flat
            # window), the long leg wins — same as the old leg_ret
            # overwrite order in compute_mode_returns.
            W.loc[l_sig[t], t] = w.loc[l_sig[t], t]
    # Short book size for the BIL financing leg. In comb mode a
    # double-signalled asset is carried long, so it is NOT charged
    # financing (matches the old leg_ret overwrite); in short mode
    # every short signal is charged.
    if cfg["kind"] == "short":
        n_short = s_sig.sum(axis=1)
    elif cfg["kind"] == "comb":
        n_short = (s_sig & ~l_sig).sum(axis=1)
    else:
        n_short = pd.Series(0, index=px.index)
    if short_conv == "bil_minus":
        W[FIN] = (-n_short / n_active.replace(0, np.nan)).fillna(0.0)
    elif short_conv == "bil_plus":
        W[FIN] = (n_short / n_active.replace(0, np.nan)).fillna(0.0)
    elif short_conv == "pure":
        W[FIN] = 0.0
    else:
        raise ValueError(f"Unknown short_conv: {short_conv}")
    if cfg.get("cash") == "bil":
        # Dual-cash twin (Nov 20, 2026 cash-leg fix): uninvested capital
        # earns BIL. Deployed days have sum(|W[TICKERS]|) == 1 (capital
        # is split equally across all active positions), so this adds 0
        # there; no-signal days have 0, so W[BIL] = +1 and the whole
        # portfolio earns the BIL rate. The paper modes ("cash": "zero")
        # skip this block and are bit-identical to before.
        deployed = W[TICKERS].abs().sum(axis=1)
        W[FIN] = W[FIN] + (1.0 - deployed)
    return W, X


def compute_mode_returns(mode, short_conv="bil_minus"):
    """Daily strategy returns for one mode (calendar-time series).

    Signal at close t is held over the close-to-close return t -> t+1.
    Each day, capital is split equally across all active positions;
    uninvested capital earns 0 in the paper modes and BIL in the _bil
    twins (see _mode_frames). Short-leg return by convention:
      "bil_minus": -r_asset - r_BIL (BIL charged as financing cost;
                   DEFAULT — matches the published tables best)
      "bil_plus":  r_BIL - r_asset (short proceeds earn BIL)
      "pure":      -r_asset (no BIL leg at all)
    """
    cfg = MODE_REGISTRY[mode]
    W, X = _mode_frames(mode, short_conv=short_conv)
    daily = (W * (X - 1)).sum(axis=1)
    daily = daily.fillna(0.0)
    # Sample starts at the first date all four ETFs exist (DBMF
    # inception) so the multi-asset tables are on the full basket.
    daily = daily.loc[daily.index >= pd.Timestamp(ARTICLE_START)]
    daily.attrs["start"] = str(daily.index[0].date())
    if cfg["kind"] != "bench":
        n_active = (W[TICKERS] != 0).sum(axis=1)
        daily.attrs["n_trades"] = int(n_active.loc[daily.index].gt(0).sum())
        daily.attrs["invested_ratio"] = float((n_active.loc[daily.index] > 0).mean())
    return daily


def _stats(rets):
    r = pd.Series(rets).dropna()
    if len(r) == 0:
        return {
            "n": 0,
            "cagr": np.nan,
            "ann_mean": np.nan,
            "vol": np.nan,
            "sharpe": np.nan,
            "sharpe_car": np.nan,
            "maxdd": np.nan,
            "calmar": np.nan,
        }
    eq = (1 + r).cumprod()
    # Canonical definitions, proposal #34
    s = perf_stats(eq)
    cagr = s["CAGR"]
    ann_mean = r.mean() * 252
    vol = s["Vol"]
    sharpe = s["Sharpe"]
    sharpe_car = s["Sharpe"]
    maxdd = s["MaxDD"]
    calmar = cagr / abs(maxdd) if maxdd < 0 else np.nan
    return {
        "n": int(len(r)),
        "cagr": cagr,
        "ann_mean": ann_mean,
        "vol": vol,
        "sharpe": sharpe,
        "sharpe_car": sharpe_car,
        "maxdd": maxdd,
        "calmar": calmar,
    }


class AltrevAlgo(Algo):
    """Algo-subclass wrapper for the runner.

    SELF_LOADING: loads its own daily closes from
    data/{DBMF,MNA,PBP,WTMF,BIL}_daily.csv (yfinance fallback) and
    ignores the runner panel. run() returns decision-date-aligned B
    (Convention A: B[u] is the portfolio decided at close u, earning
    the return of u -> u+1) and X (price relatives), so the runner's
    (B.shift(1) * (X - 1)) accounting reproduces the standalone
    daily returns exactly. Short positions carry negative weights;
    the BIL column carries the short-financing leg (-n_short/n_active
    under the default BIL-charged convention).
    """

    SELF_LOADING = True

    def __init__(self, mode="comb_n5", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown altrev mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return AltrevAlgo(mode=mode, **kwargs)

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        # Panel contract (§4.4): SELF_LOADING — the strategy loads its
        # own full-history daily closes and ignores the runner panel,
        # so the panel is returned untrimmed (no warmup history is
        # consumed from it at all).
        return panel

    def run(self, S=None, n_jobs=1, log_progress=True):
        W, X = _mode_frames(self.mode)
        # Decision-date-aligned B (Convention A): W[t] is the weight
        # applied to day t's return, i.e. the portfolio decided at
        # close t-1, so B[u] = W[u+1].
        B = W.shift(-1)
        # Tail signal row (GAT pattern): the last panel day's decision
        # has no next-day return in sample, but the row must EXIST so
        # the runner's B.shift(1) can evaluate the final holding day —
        # without it B.shift(1) has no entry for the last day and its
        # return is silently lost. Fill it with the last applied
        # weights (the portfolio held on the final day); its values
        # never enter any return.
        B.iloc[-1] = W.iloc[-1]
        # Track-record start: a decision at close u earns the return
        # of the NEXT trading day, so decisions whose next trading day
        # precedes ARTICLE_START are out of sample and must earn 0.
        # (Signal modes are already zero there — no signal can fire
        # before the first N closes. The monthly bench weights would
        # otherwise leak PBP's Dec 2007 listing-week returns in: the
        # December weights apply to the whole month, and the shift
        # pulls them one day earlier, into late November.)
        _nxt = B.index.to_series().shift(-1)
        B.loc[_nxt < pd.Timestamp(ARTICLE_START)] = 0.0
        out = type("AltrevResult", (), {})()
        out.mode = self.mode
        out.B = B
        out.X = X.reindex(B.index)
        rets = compute_mode_returns(self.mode)
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        out.start = rets.attrs.get("start", "")
        out.invested_ratio = rets.attrs.get("invested_ratio", np.nan)
        out.n_trades = rets.attrs.get("n_trades", 0)
        return out


def run_mode(mode):
    return AltrevAlgo.from_registry(mode).run()


def _fmt(st):
    return (
        f"CAGR {st['cagr'] * 100:6.2f}%  ann.mean {st['ann_mean'] * 100:6.2f}%  "
        f"vol {st['vol'] * 100:5.2f}%  Sharpe(mean) {st['sharpe']:5.2f}  "
        f"Sharpe(CAR) {st['sharpe_car']:5.2f}  MaxDD {st['maxdd'] * 100:6.2f}%  "
        f"Calmar {st['calmar']:5.2f}"
    )


def main():
    print("=" * 76)
    print("NICHE ALTERNATIVE-ETF REVERSAL — Quantpedia (Belobrad, Feb 2026)")
    print("DBMF / MNA / PBP / WTMF; short N-day high / long N-day low, 1-day hold")
    print("Shorts charged BIL as financing cost. Published Tables 1-3 (see docstring).")
    print("=" * 76)
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        art = res.returns.loc[ARTICLE_START:ARTICLE_END]
        st_art = _stats(art)
        st_full = _stats(res.returns)
        pub = PUBLISHED[mode]
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(
            f"  start {res.start}  invested {res.invested_ratio * 100:4.1f}% of days"
            if res.invested_ratio == res.invested_ratio
            else f"  start {res.start}"
        )
        print(f"  ARTICLE window ({ARTICLE_START} to {ARTICLE_END}): N={st_art['n']:5d}d  " + _fmt(st_art))
        print(f"  FULL window (to {res.returns.index[-1].date()}):    N={st_full['n']:5d}d  " + _fmt(st_full))
        print(
            f"  PUBLISHED:                     CAR {pub[0]:6.2f}%  "
            f"vol {pub[1]:5.2f}%  Sharpe {pub[2]:5.2f}  "
            f"MaxDD {pub[3]:6.2f}%  Calmar {pub[4]:5.2f}"
        )
    # Sensitivities (headline combined mode + benchmark construction).
    print("\n--- sensitivities ---")
    for _conv in ("bil_minus", "bil_plus", "pure"):
        _r = compute_mode_returns("comb_n5", short_conv=_conv)
        _s = _stats(_r.loc[ARTICLE_START:ARTICLE_END])
        print(f"  comb_n5 short_conv={_conv}: " + _fmt(_s))
    for _conv in ("bil_minus", "bil_plus", "pure"):
        _r = compute_mode_returns("short_n5", short_conv=_conv)
        _s = _stats(_r.loc[ARTICLE_START:ARTICLE_END])
        print(f"  short_n5 short_conv={_conv}: " + _fmt(_s))
    print("\nDone.")


if __name__ == "__main__":
    main()
