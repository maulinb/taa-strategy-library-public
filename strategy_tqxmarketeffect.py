#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TRADEQUANTIX MARKET-EFFECT MINI-PORTFOLIO (holiday seasonality sleeve).

Calendar-effect systems from the TradeQuantiX "Market Effect Research"
series and the capstone post that combines them into a mini-portfolio:
long gasoline (UGA) into US holidays, short commodity-direct energy the
day(s) after holidays, and long SPY into holidays.

SOURCE:
  - Practitioner: TradeQuantiX ("Systematic Trading with TradeQuantiX"
    newsletter). NOT an academic paper. Three free posts form the
    source set (a fourth, code-bearing post is paywalled — see A6 in
    the code comments):
    1. "Market Effect Research: Holiday Seasonality" (Part 1, ~Feb 2026):
       https://www.tradequantixnewsletter.com/p/market-effect-research-holiday-seasonality
       Rule as published in text: "The 10 trading days leading up to a
       US federal holiday produce, on average, about 2x the daily return
       of any random window of the same length" (SPY, 1993-2026). The
       author measured this window in CALENDAR days (see A7).
    2. "Market Effect Research: Holiday Seasonality - Part 2"
       (2026-06-01):
       https://www.tradequantixnewsletter.com/p/market-effect-research-holiday-seasonality-8fd
       Energy extension (USO, UGA, XLE, XOP). Published findings used
       here, verbatim from the text:
         - "the best time to buy pre-holiday is around 8 market days
            before the holiday" (UGA; cumulative return rises days 1-8,
            flatlines after).
         - "being long pre-holiday about 6-10 days out from the holiday
            works on all four energy ETFs."
         - Post-holiday: "Day +1, the first trading day after the
            holiday, is the most negative bar in the entire chart"
            (UGA); the give-back is concentrated on day +1 for USO/XOP
            too.
         - "being short post-holiday seems to only work on the
            commodity-direct names (USO, UGA, XOP). Being short after
            the holiday does not appear to work well on XLE. And if
            you're going to be short you should only be short for a day
            or two after the holiday."
    3. "Building the Market Effect Mini-Portfolio" (~2026-07-06):
       https://www.tradequantixnewsletter.com/p/building-the-market-effect-mini-portfolio
       Combines FIVE systems (holiday equities, holiday energy, energy
       post-holiday short, turn-of-the-month, Turnaround Tuesday) into
       one mini-portfolio. Published facts used here:
         - "roughly 30 to 60 trade opportunities a year across five
            systems".
         - Standalone mini-portfolio example: "CAGR around 3.3%, a max
            drawdown of 2.35%, and a volatility of 1.96%" with an
            inverse-volatility allocation "such that max exposure caps
            out around 30%".
       The article does NOT publish the scale-in schedules or the
       exact wrapper sizing — those live in chart images and the
       paywalled code (see A1, A4, A6 in the code comments).
  - Replication status: LABELED RECONSTRUCTION (PARTIAL). Of the
    author's five systems, three are reconstructible from the published
    text (the two energy-holiday systems are new to this library; the
    SPY-holiday system is a 10-calendar-day-window sibling of the
    author's rule, distinct from the library's 1-day Ariel rule in
    strategy_preholiday.py). The turn-of-the-month and Turnaround
    Tuesday systems are NOT rebuilt here: their scale-in parameters
    are image-only, and the library already carries rule replications
    of both effects (strategy_turnmonth.py, strategy_turntuesday.py).
    The wrapper sizing is simplified (A4).
  - Literature: docs/literature/web/tqx-market-effect-miniportfolio/
    (source.md + paper-page.md + the three source PDFs).
  - Dedup (checked 2026-10-22 against root strategy_*.py and
    data/paper_algorithm_map.csv): NO existing root file implements
    the TradeQuantiX Market Effect rule set. Root holiday-adjacent
    files are different rules: strategy_preholiday.py (Ariel 1990,
    1 trading day before a holiday, SPY only), strategy_jetsholiday.py
    (Pauchlyova/Quantpedia, JETS airlines D-4..D-1 / D-4..D+8 and a
    JETS-USO spread), strategy_sellinmay.py (Halloween indicator,
    Nov-Apr vs May-Oct), strategy_electiondrift.py (election-cycle
    drift), strategy_commseas.py (monthly commodity seasonality, not
    holiday-anchored). Other TradeQuantiX root files
    (strategy_tqxdiversifier.py, strategy_tqxminimom.py,
    strategy_turntuesday.py) implement different TradeQuantiX series
    (momentum mini-portfolio / Turnaround Tuesday), not the holiday
    Market Effect posts. The promotion core — the energy-holiday pair
    (long UGA pre-holiday; short USO/UGA/XOP post-holiday, XLE
    excluded) — has no in-library equivalent.
  - Validation: see WHERE TO FIND RESULTS. Verdict:
    VALIDATED-STRUCTURAL — every published research fact the author
    states in text reproduces on our data (UGA day +1 most negative;
    pre-holiday lift multiples; SPY ~2x in calendar days). No
    system-level P&L is published by the source, so absolute mode
    levels are ours alone.
  - PROMOTION (2026-10-22, at Maulin's direction — the
    promote-genuinely-work follow-up set): promoted from
    research/sandbox/sandbox_strategy_tqxmarketeffect.py to this root
    file. Promotion changes are plumbing only — no rule, threshold,
    window, or universe changes:
    (1) REPO_ROOT now resolves from this file's own directory (the
        sandbox file resolved three levels up);
    (2) DATA_SOURCES declared and SELF_LOADING = True: the strategy
        self-loads its panel (taa_prices.csv + French daily RF via
        ensure_cache, UGA via Yahoo — D1) and the NYSE holiday
        calendar via ensure_cache; run_daily_direct now IGNORES a
        supplied panel that lacks any required column (the runner's
        per-mode panel has no UGA and no RF) and self-loads instead,
        and a run() override always self-loads — the sandbox code
        path is otherwise byte-identical in logic;
    (3) the holiday calendar is read via
        ensure_cache("nyse_scheduled_holidays.csv") instead of a
        direct path join (same file, same bytes; ensure_cache has
        only a MANUAL_STEPS entry for it — no builder);
    (4) from_registry copies the registry entry and its nested
        "tickers" dict (.copy(), AGENT_PROCEDURES S2.6) and the
        instance keeps the copy as self.config / self.tickers; the
        sandbox aliased nothing (it read only the mode name) — this
        is hygiene, not a behavior change;
    (5) standalone entry point: run_validation() is kept and is also
        this file's __main__.

ALGORITHM INTUITION:
  Two calendar mechanisms. (1) Pre-holiday lift: travel demand forces
  gasoline buying ahead of US holidays (people drive long distances;
  demand is planned and price-inelastic), and a behavioral bid lifts
  equities into market closures — so being long the 6-10 trading days
  before a holiday harvests a repeatable drift the author measures at
  ~2x a random window on SPY and ~3x on UGA at the 8-day window.
  (2) Post-holiday give-back: once the holiday passes, excess gasoline
  demand dissipates and prices revert — day +1 after the holiday is the
  single most negative day in the author's UGA chart — so a 1-2 day
  short on the commodity-direct energy names harvests the reversion.
  The mini-portfolio wrapper exists because each system fires only
  ~30-60 times a year with low individual Sharpe; combined, the
  windows rarely overlap, so a handful of percent CAGR arrives at
  very low time-in-market and very shallow drawdowns. The bet: these
  are undesirable-to-institutions scraps (few opportunities, long holds,
  unhedged beta) that retail can still harvest.

WHEN IT WORKS:
  Regimes where the calendar flows still dominate the noise: normal
  holiday travel seasons with intact demand (the pre-holiday lift held
  across the author's three eras on UGA, 2008-2026), and mean-reverting
  energy markets where the post-holiday give-back is not swamped by a
  supply shock. Low-volatility grinds, where a few basis points of
  daily edge compound without being erased by gap risk.

WHEN IT DOESN'T:
  Structural breaks in the mechanism: 2020-style demand collapses (no
  travel -> no pre-holiday gasoline bid; USO's negative-oil episode
  sits inside the energy backtest), holidays adjacent to real news
  (OPEC meetings, CPI prints inside the window), and regime decay via
  front-running — the author's own stated decay mode for calendar
  effects. Crude-supply shocks (2022) overwhelm the holiday pattern on
  the short leg: being short energy into a supply-driven spike is the
  structural killer. Overlapping holiday windows (Thanksgiving ->
  Christmas) can leave the long and short legs on simultaneously and
  net to cash.

PAPER-UNIQUE ITEMS:
  - The energy-holiday pair (long UGA pre-holiday / short USO+UGA+XOP
    post-holiday) has no in-library equivalent: strategy_preholiday.py
    is the 1-day Ariel (1990) rule on SPY; strategy_commseas.py is
    monthly commodity seasonality, not holiday-anchored; nothing in the
    library trades gasoline around holidays.
  - The author's exact windows: 8 trading days pre-holiday on energy
    (not 10, not 5; the 10-trading-day energy mode is our sensitivity
    variant, A2), 10 CALENDAR days pre-holiday on SPY per the Part-1
    definition (A7; the calendar- and trading-day definitions are not
    interchangeable), 1-2 days post-holiday on the short side, XLE
    explicitly excluded from the short.
  - Daily cadence with an ex-ante NYSE scheduled-holiday calendar:
    holiday dates are known years in advance, so anchoring windows
    to a future holiday is point-in-time correct — no lookahead.
  - The mini-portfolio wrapper concept itself (calendar-effect systems
    as a low-exposure return stream stacked on a base portfolio) is the
    author's framing; this file reconstructs it with the three
    text-extractable systems, equal 1/3 slots (A4).

DRAWDOWN ANATOMY:
  (No published system-level drawdowns exist — the source publishes
  research charts, not P&L. Episodes below are OBSERVED in our runs,
  2026-10-22, gross of costs except the labeled 1%/yr short borrow.)
  - Episode 1 (tqx_holgas_long8, worst): -28.35% (peak 2022-06-09 ->
    trough 2022-11-18). Cause: trending bear in the underlying.
    Mechanism: the pre-holiday long windows kept buying UGA into the
    H2-2022 crude collapse ($120 -> $80); the holiday lift was
    overwhelmed by a directional regime against the position.
    Recovery: not dated in the sandbox record. Lesson: calendar edges
    do not survive a directional regime against the position.
    [observed]
  - Episode 2 (tqx_holenergy_short, worst): -33.81% (peak 2008-12-01 ->
    trough 2012-02-21 — a 3+ year grind). Cause: trending commodity
    bull. Mechanism: shorting energy post-holiday through the
    2009-2011 commodity bull recovery from the 2008 crash; the
    give-back days kept squeezing as the whole complex re-rated
    upward. Lesson: the short leg's structural fragility is
    mean-reversion shorts bleeding in trending bull regimes.
    [observed]
  - Episode 3 (tqx_minifolio, worst): -10.41% (peak 2008-09-30 ->
    trough 2008-11-20). Cause: GFC demand collapse. Mechanism: UGA
    pre-holiday longs into the September-October 2008 demand collapse
    at 1/3 weight. Second-worst (-10.41%, 2009-06-29 -> 2010-07-07)
    is the short-leg bleed of Episode 2 transmitted at 1/3 weight.
    Lesson: the wrapper diversifies timing but cannot hedge a
    mechanism break shared by two of its three systems. [observed]

WHERE TO FIND RESULTS:
  - Code: strategy_tqxmarketeffect.py (root; promoted 2026-10-22).
    Sandbox original kept as record:
    research/sandbox/sandbox_strategy_tqxmarketeffect.py.
  - Spec: docs/specs/strategy_tqxmarketeffect.md (builder-grade,
    per-mode parameter tables for all 5 modes). CI test:
    tests/test_tqxmarketeffect.py.
  - Source: TradeQuantiX (2026), three posts listed in SOURCE above.
    Literature: docs/literature/web/tqx-market-effect-miniportfolio/
    (source.md + paper-page.md + market-effect-part1.pdf +
    market-effect-part2.pdf + market-effect-miniportfolio.pdf).
  - Paper map: data/paper_algorithm_map.csv — one row per mode
    (tqx_holgas_long8, tqx_holgas_long10, tqx_holenergy_short,
    tqx_holspy_long10, tqx_minifolio); rows are added by the
    coordinator on the promotion commit (this file's author does not
    edit the map).
  - Data: data/taa_prices.csv (USO, XOP, SPY; ensure_cache-registered,
    builder data/pull_taa_prices.py) + French daily RF
    (data/french_rf_daily.parquet; registered, builder
    data/pull_french_industry_daily.py) via data/ensure_cache.py;
    data/nyse_scheduled_holidays.csv (repo calendar, 1990-2030;
    ensure_cache MANUAL_STEPS only — no builder, fails loudly naming
    the manual rebuild if missing); UGA from Yahoo adjusted closes
    (D1, not in the repo panel and NOT ensure_cache-backed — a
    coordinator follow-up could add a UGA daily-cache builder +
    registration, e.g. data/pull_tqxmarketeffect_uga.py ->
    "tqxmarketeffect_UGA_daily.csv"; until then every load downloads
    UGA live via yfinance, exactly as the validated sandbox did).
  - Validation (run_validation(), sandbox 2026-10-22 and root build
    re-run the same day; daily cadence, Convention A, gross of costs
    except the labeled 1%/yr short borrow; stats via
    utils_plotting.compute_stats — runner convention):
      Research-fact replication (the author's published charts):
        UGA  day+1 after holiday: -0.5421%/d — the single most
          negative offset bar, exactly as published ("Day +1 ... is
          the most negative bar in the entire chart").
        UGA  pre-holiday 8d: +0.2431%/d vs base +0.0485%/d = 5.0x
          (author: ~3x a random window at the 8-day window).
        USO  day+1: -0.3585%/d; XOP day+1: -0.2535%/d — post-holiday
          give-back confirmed on both commodity-direct names.
        SPY  pre-holiday 10 CALENDAR days: +0.1044%/d vs base
          +0.0504%/d = 2.07x — the author's "~2x a random window"
          reproduces almost exactly (in trading-day units the same
          window is 0.92x: the definition matters, A7).
      Mode backtests (sandbox validation, through 2026-10-21):
        tqx_holgas_long8:   2008-02-28 -> 2026-10-21: 16.24% CAGR /
          0.93 Sharpe / -28.35% MaxDD (vol 17.54%; 340 signal-days).
        tqx_holgas_long10:  2008-02-28 -> 2026-10-21: 14.39% / 0.75 /
          -34.49% (vol 19.19%).
        tqx_holenergy_short: 2008-02-28 -> 2026-10-21: 5.15% / 0.53 /
          -33.81% (vol 9.77%; 339 signal-days; net of 1%/yr borrow).
        tqx_holspy_long10:  1993-01-29 -> 2026-10-21: 5.90% / 0.75 /
          -24.11% (vol 7.86%; 540 signal-days).
        tqx_minifolio:      2008-02-28 -> 2026-10-21: 9.77% / 1.24 /
          -10.41% (vol 7.90%; 639 signal-days).
      Root build re-run (2026-10-22, one trading day later — the two
      UGA-long modes extend to 2026-10-22): holgas_long8 16.25% /
      0.93 / -28.35%, holgas_long10 14.40% / 0.75 / -34.49%, and the
      other three modes unchanged to 2dp — i.e. the +0.01pp on the
      two UGA modes is the extra day's data vintage, not a logic
      difference (the code diff vs the sandbox is plumbing only).
      Runner validation (run_all_strategies.py --strategy
      strategy_tqxmarketeffect, 2026-10-22, exit 0, all 5 modes OK,
      0 omitted): runner numbers identical to the root standalone
      numbers on every mode.
      Spec review (independent, §4.4): first pass FAIL on one
      blocking ambiguity — the closest-holiday tie-break was
      unspecified (60 real tie days flip pre-window holdings);
      fixed by stating the rule in the spec (earlier holiday wins
      ties, strict-< update in chronological file order), plus a
      stale 1.71x label in this file corrected to the validated
      2.07x — documentation only, no logic change. PASS after fix.
      vs the author's mini-portfolio example (~3.3% CAGR / -2.35%
      MaxDD / 1.96% vol, FIVE systems, inverse-vol sizing, ~30% max
      exposure): levels are NOT comparable — different construction
      (3 systems, equal 1/3 slots; A4, A6). Direction and risk profile
      (positive, shallow drawdown, low time-in-market) match.
    VERDICT: VALIDATED-STRUCTURAL. Two real defects were found and
    fixed during the sandbox build: (1) RF cash leg priced via
    pct_change of the rate level (now 1+rate, per the turntuesday
    convention); (2) post-holiday offsets off by one (first trading
    day after the holiday mapped to 0 instead of +1) — the author's
    day+1 claim only reproduced after the fix. Both fixes are carried
    into this root file unchanged.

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

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import numpy as np
import pandas as pd

from algo import Algo, AlgoResult  # noqa: E402,F401
from data.ensure_cache import ensure_cache  # noqa: E402
from utils_plotting import compute_stats  # noqa: E402

# Explicit data sources (declare-then-use): the strategy self-loads the
# repo panel (USO, XOP, SPY) and the French daily RF via ensure_cache,
# the NYSE scheduled-holiday calendar via ensure_cache (MANUAL_STEPS
# only -- no builder), and UGA via a live Yahoo download (D1; UGA is
# not in taa_prices.csv and has no ensure_cache cache yet -- see WHERE
# TO FIND RESULTS). SELF_LOADING (declare-then-use exempt); the
# runner's panel is ignored (it carries neither UGA nor RF).
DATA_SOURCES = {
    "yahoo": ["UGA", "USO", "XOP", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["french_rf_daily.parquet"],
    "csv": ["taa_prices.csv", "nyse_scheduled_holidays.csv"],
}

# ---------------------------------------------------------------------------
# MODE REGISTRY (ticker roles are per-algorithm, per the standing convention)
# ---------------------------------------------------------------------------
CASH_ANN = "RF"  # French daily risk-free, repo convention (cf. turntuesday)

TQXME_MODE_REGISTRY = {
    "tqx_holgas_long8": {
        "label": "TQX holiday energy, headline: long UGA the 8 trading "
        "days before each NYSE scheduled holiday (author: 'the "
        "best time to buy pre-holiday is around 8 market days "
        "before the holiday'); RF cash otherwise.",
        "tickers": {"gasoline": "UGA", "cash": CASH_ANN},
        "kind": "long_pre",
        "window": 8,
        "legs": ("gasoline",),
        "citation": ("TradeQuantiX, 'Market Effect Research: Holiday Seasonality - Part 2' (2026-06-01)."),
    },
    "tqx_holgas_long10": {
        "label": "TQX holiday energy, sensitivity: long UGA the 10 "
        "trading days before each holiday (matches the SPY "
        "10-day rule; author finds 6-10 days work on all four "
        "energy ETFs); RF cash otherwise.",
        "tickers": {"gasoline": "UGA", "cash": CASH_ANN},
        "kind": "long_pre",
        "window": 10,
        "legs": ("gasoline",),
        "citation": ("TradeQuantiX, 'Market Effect Research: Holiday Seasonality - Part 2' (2026-06-01)."),
    },
    "tqx_holenergy_short": {
        "label": "TQX post-holiday energy short: short USO/UGA/XOP "
        "equal-weight on the first 2 trading days after each "
        "holiday (author: day +1 is the most negative; short "
        "'a day or two'; XLE excluded — 'does not appear to "
        "work well on XLE'); cash (2.0 weight) otherwise.",
        "tickers": {"crude": "USO", "gasoline": "UGA", "energy_eq": "XOP", "cash": CASH_ANN},
        "kind": "short_post",
        "window": 2,
        "legs": ("crude", "gasoline", "energy_eq"),
        "citation": ("TradeQuantiX, 'Market Effect Research: Holiday Seasonality - Part 2' (2026-06-01)."),
    },
    "tqx_holspy_long10": {
        "label": "TQX holiday equities: long SPY on trading days falling "
        "within the 10 CALENDAR days before each holiday (Part 1 "
        "rule as published — the author measured it in calendar "
        "days: ~2x a random window; our replication 2.07x); RF "
        "cash otherwise. Distinct from the library's 1-day Ariel "
        "rule (strategy_preholiday.py).",
        "tickers": {"equity": "SPY", "cash": CASH_ANN},
        "kind": "long_pre_cal",
        "window": 10,
        "legs": ("equity",),
        "citation": ("TradeQuantiX, 'Market Effect Research: Holiday Seasonality' (Part 1, ~Feb 2026)."),
    },
    "tqx_minifolio": {
        "label": "TQX market-effect mini-portfolio (labeled partial "
        "reconstruction): equal 1/3 capital slots across the "
        "three text-extractable systems (holgas_long8, "
        "holenergy_short, holspy_long10) when their windows "
        "fire; RF cash otherwise. The author's TOM and "
        "Turnaround Tuesday systems are excluded (scale-in "
        "parameters are image-only; A6), and his inverse-vol "
        "sizing is simplified (A4).",
        "tickers": {"gasoline": "UGA", "crude": "USO", "energy_eq": "XOP", "equity": "SPY", "cash": CASH_ANN},
        "kind": "minifolio",
        "citation": ("TradeQuantiX, 'Building the Market Effect Mini-Portfolio' (~2026-07-06)."),
    },
}

MODE_REGISTRY = TQXME_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "TqxMarketEffect": [
        "tqx_holgas_long8",
        "tqx_holgas_long10",
        "tqx_holenergy_short",
        "tqx_holspy_long10",
        "tqx_minifolio",
    ],
}

BORROW_ANN = 0.01  # A5: 1%/yr borrow drag on short legs (cf. gayedvix2 DN)
UGA_START = "2008-01-01"

# ---------------------------------------------------------------------------
# LABELED ASSUMPTIONS (each flagged; none silently guessed)
# ---------------------------------------------------------------------------
# A1 (scale-in): the author scales into each trade over the window and
#     across "a diversified set of parameter sets" — both image-only.
#     We implement binary in/out at the published window edges.
# A2 (8-day window): "around 8 market days" is the author's point
#     estimate from the cumulative-return chart; 10-day is our
#     sensitivity variant (matches his SPY rule).
# A3 (short construction): the author publishes the day-+1/+2 timing
#     and the leg selection (USO/UGA/XOP, no XLE) but not the short
#     system's sizing; equal thirds is ours, labeled.
# A4 (wrapper sizing): the author's inverse-volatility allocation with
#     a ~30% max-exposure cap is not reproducible from the text; the
#     minifolio mode uses equal 1/3 capital slots per active system.
# A5 (borrow): 1%/yr borrow drag on short legs, folded into X.
# A6 (excluded systems): the author's TOM and Turnaround Tuesday
#     scale-in systems are excluded — their exact parameters are
#     image-only and the full code is paywalled; the library already
#     carries rule replications of both effects.
# A7 (calendar vs trading days): the SPY Part-1 rule is implemented in
#     CALENDAR days exactly as the author measured it ("from calendar
#     day ~11 right up until 1 calendar day before the holiday"); the
#     energy Part-2 systems use TRADING-day offsets as the author did
#     ("trading-day offsets from -10 to +10"). The two definitions are
#     not interchangeable — SPY's ~2x claim reproduces at 2.07x in
#     calendar days but vanishes (0.92x) in trading days.
# D1 (data): UGA is not in data/taa_prices.csv; pulled from Yahoo
#     adjusted closes (cf. sandbox_strategy_buythedip.py SQQQ).
# D2 (calendar): repo NYSE scheduled-holiday file used for the author's
#     "federal holidays" (includes Good Friday etc.).

_px_cache = {}


def _load_panel():
    """Daily closes: repo panel (USO, XOP, SPY) + RF + UGA via Yahoo."""
    if "px" in _px_cache:
        return _px_cache["px"]
    need = ["USO", "XOP", "SPY"]
    px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True, usecols=["Date"] + need)
    px.index = pd.to_datetime(px.index).tz_localize(None)
    px.index = px.index.as_unit("ns")  # datetime-resolution convention
    px = px[~px.index.duplicated(keep="first")].sort_index()
    rf = pd.read_parquet(ensure_cache("french_rf_daily.parquet"))["RF"] / 100.0
    rf.index = pd.to_datetime(rf.index).tz_localize(None)
    rf.index = rf.index.as_unit("ns")
    px[CASH_ANN] = rf
    import yfinance as yf  # D1

    uga = yf.download("UGA", start=UGA_START, auto_adjust=True, progress=False)["Close"]
    if isinstance(uga, pd.DataFrame):
        uga = uga.iloc[:, 0]
    uga.index = pd.to_datetime(uga.index).tz_localize(None)
    uga.index = uga.index.as_unit("ns")
    px["UGA"] = uga
    px = px.replace(0, np.nan)
    _px_cache["px"] = px
    return px


def _holiday_offsets(dates):
    """For each trading day, the min trading-day offset to any scheduled
    holiday (negative = before, positive = after). Ex-ante calendar —
    no lookahead (cf. strategy_turnmonth.py)."""
    hols = _holiday_dates()
    dates = pd.DatetimeIndex(dates)
    pos = np.arange(len(dates))
    off = pd.Series(np.nan, index=dates, dtype=float)
    for h in hols["date"].values:
        h = pd.Timestamp(h)
        ins = int(np.searchsorted(dates.values, np.datetime64(h)))
        # Trading-day offset of each nearby trading day vs the holiday.
        # The holiday itself is a non-trading day, so there is no offset
        # 0: the trading day just before it is -1, the one just after is
        # +1. (An earlier version mapped the first post-holiday trading
        # day to 0 — fixed 2026-10-22 after the author's "day +1 is the
        # most negative bar" failed to reproduce.)
        d = pos - ins
        d = np.where(d >= 0, d + 1, d)
        near = np.abs(d) <= 12
        cand = pd.Series(np.where(near, d.astype(float), np.nan), index=dates)
        # keep the closest holiday's offset
        better = cand.notna() & (off.isna() | (cand.abs() < off.abs()))
        off = off.where(~better, cand)
    return off


def _calendar_pre10_mask(dates, hols):
    """Part-1 (SPY) definition: the author measured the SPY holiday
    effect in CALENDAR days ('from calendar day ~11 right up until 1
    calendar day before the holiday'). Returns True for trading days
    falling within the 10 calendar days before any scheduled holiday."""
    dates = pd.DatetimeIndex(dates)
    mask = pd.Series(False, index=dates)
    for h in hols["date"].values:
        h = pd.Timestamp(h)
        mask = mask | ((dates > h - pd.Timedelta(days=10)) & (dates < h))
    return mask


def _holiday_dates():
    # Via ensure_cache (promotion plumbing; same file/bytes the sandbox
    # read by path). MANUAL_STEPS only -- no builder; a missing file
    # fails loudly naming the manual rebuild.
    hols = pd.read_csv(ensure_cache("nyse_scheduled_holidays.csv"), parse_dates=["date"])
    hols["date"] = pd.to_datetime(hols["date"]).dt.tz_localize(None)
    hols["date"] = hols["date"].dt.as_unit("ns")
    return hols


def _exposure_masks(off):
    """Boolean exposure masks on the target (holding) days."""
    return {
        "pre8": (off >= -8) & (off <= -1),
        "pre10": (off >= -10) & (off <= -1),
        "post2": (off >= 1) & (off <= 2),
    }


class TqxMarketEffect(Algo):
    """TradeQuantiX holiday-seasonality systems + mini-portfolio wrapper."""

    PRICE_TYPE = "absolute"

    # Self-loading: run_daily_direct ignores any supplied panel that
    # lacks a required column and loads its own panel via
    # ensure_cache + Yahoo UGA (see DATA_SOURCES); the runner's
    # per-mode panel carries neither UGA nor the RF cash leg.
    SELF_LOADING = True

    def __init__(self, mode="tqx_holgas_long8", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        # Per-instance COPY of the registry entry (S2.6 hygiene).
        cfg = TQXME_MODE_REGISTRY[mode].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        self.config = cfg
        self.tickers = cfg["tickers"]

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TqxMarketEffect":
        key = mode.lower()
        if key not in TQXME_MODE_REGISTRY:
            raise ValueError(f"Unknown tqxmarketeffect mode: {mode}")
        kwargs.pop("mode", None)
        return TqxMarketEffect(mode=key, **kwargs)

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        cfg = TQXME_MODE_REGISTRY[self.mode]
        tk = cfg["tickers"]
        # Runner-contract fix (promotion plumbing, no logic change):
        # the runner's per-mode panel lacks UGA and the RF cash leg,
        # so a supplied panel that is missing ANY required column is
        # ignored and the validated self-loaded panel is used instead
        # (exactly the sandbox's prices_daily=None path).
        if prices_daily is None or not set(tk.values()).issubset(prices_daily.columns):
            px = _load_panel()
        else:
            px = prices_daily
        cols = [c for c in tk.values() if c in px.columns]
        px = px[cols].copy()
        # Trading-day calendar: the repo panel is calendar-daily (weekends
        # and market holidays are NaN rows). Restrict to rows where every
        # needed leg has a price — offsets below are then trading-day
        # units. No zero-fill through warmup (UGA binds from 2008).
        need = [tk[k] for k in cfg["tickers"] if k != "cash"]
        td = px[need].dropna().index
        px = px.loc[td]
        dates = px.index

        off = _holiday_offsets(dates)
        m = _exposure_masks(off)
        m_cal = _calendar_pre10_mask(dates, _holiday_dates())

        # X: price relatives. The RF column is a RATE (per-day decimal),
        # so its relative is 1 + rate — never pct_change of the rate.
        X = pd.DataFrame(index=dates)
        for c in px.columns:
            if c == CASH_ANN:
                X[c] = 1.0 + px[c].fillna(0.0)
            else:
                X[c] = 1.0 + px[c].pct_change(fill_method=None)
        if cfg["kind"] == "short_post":
            b = BORROW_ANN / 252.0
            for role in cfg["legs"]:
                c = tk[role]
                X[c] = X[c] * (1.0 + b)

        # B: weights set on day d-1 so the runner's shift(1) lands the
        # exposure on day d (Convention A; cf. strategy_turntuesday.py).
        risky = [tk[k] for k in tk if k != "cash"]
        B = pd.DataFrame(0.0, index=dates, columns=risky + [CASH_ANN])
        B[CASH_ANN] = 1.0

        def set_window(mask, weights):
            idx = np.where(mask.fillna(False).values)[0]
            for i in idx:
                if i >= 1:
                    for c, w in weights.items():
                        B.iloc[i - 1, B.columns.get_loc(c)] = w

        if cfg["kind"] == "long_pre":
            w = {tk[role]: 1.0 for role in cfg["legs"]}
            w[CASH_ANN] = 0.0
            set_window(m["pre8"] if cfg["window"] == 8 else m["pre10"], w)
        elif cfg["kind"] == "long_pre_cal":
            # Part-1 SPY rule measured in CALENDAR days (A7).
            w = {tk[role]: 1.0 for role in cfg["legs"]}
            w[CASH_ANN] = 0.0
            set_window(m_cal, w)
        elif cfg["kind"] == "short_post":
            n = len(cfg["legs"])
            w = {tk[role]: -1.0 / n for role in cfg["legs"]}
            w[CASH_ANN] = 2.0  # short proceeds sit in cash; sums to 1
            set_window(m["post2"], w)
        elif cfg["kind"] == "minifolio":
            slot = 1.0 / 3.0
            w_long_uga = {tk["gasoline"]: slot, CASH_ANN: 1.0 - slot}
            n = 3
            w_short = {
                tk["crude"]: -slot / n,
                tk["gasoline"]: -slot / n,
                tk["energy_eq"]: -slot / n,
                CASH_ANN: 1.0 + slot,
            }
            w_long_spy = {tk["equity"]: slot, CASH_ANN: 1.0 - slot}
            # systems fire independently; overlapping days net out
            set_window(m["pre8"], w_long_uga)
            set_window(m["post2"], w_short)
            set_window(m_cal, w_long_spy)
            # fix overlaps: recompute cash as 1 - sum(risky) day by day
            risky_sum = B[risky].sum(axis=1)
            B[CASH_ANN] = 1.0 - risky_sum

        res = AlgoResult(X[[c for c in B.columns if c in X.columns]].copy(), B, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S=None, n_jobs=1, log_progress=True):
        """Runner entry point: always self-load (SELF_LOADING)."""
        return self.run_daily_direct()


__all__ = ["TqxMarketEffect", "TQXME_MODE_REGISTRY", "MODE_REGISTRY", "run_validation"]


def _window_edge_stats():
    """Directional check of the published research facts on our data."""
    px = _load_panel()
    # trading-day calendar (panel is calendar-daily; drop NaN-price rows)
    td = px[["USO", "XOP", "SPY"]].dropna().index
    px = px.loc[td]
    dates = px.index
    off = _holiday_offsets(dates)
    m = _exposure_masks(off)
    m_cal = _calendar_pre10_mask(dates, _holiday_dates())  # A7: SPY rule
    out = {}
    for name in ("UGA", "USO", "XOP", "SPY"):
        series = px[name].pct_change(fill_method=None).dropna()
        idx = series.index
        pre8 = series[m["pre8"].reindex(idx).fillna(False)].mean()
        pre10 = series[m["pre10"].reindex(idx).fillna(False)].mean()
        post1 = series[((off >= 1) & (off <= 1)).reindex(idx).fillna(False)].mean()
        base = series.mean()
        if name == "SPY":
            # Part-1 claim is calendar-day based (A7)
            precal = series[m_cal.reindex(idx).fillna(False)].mean()
            out[name] = {
                "pre8/day": pre8,
                "pre10/day": pre10,
                "pre_cal10/day": precal,
                "day+1": post1,
                "base/day": base,
            }
        else:
            out[name] = {
                "pre8/day": pre8,
                "pre10/day": pre10,
                "day+1": post1,
                "base/day": base,
                "pre8/base": pre8 / base if base else float("nan"),
            }
    print(
        "Holiday-window mean daily returns vs base (energy: trading-day "
        "offsets per Part 2; SPY: calendar-day window per Part 1, A7):"
    )
    for k, v in out.items():
        extra = f" | pre_cal10 {v['pre_cal10/day'] * 100:+.4f}%/d" if "pre_cal10/day" in v else ""
        print(
            f"  {k}: pre8 {v['pre8/day'] * 100:+.4f}%/d | pre10 "
            f"{v['pre10/day'] * 100:+.4f}%/d{extra} | day+1 "
            f"{v['day+1'] * 100:+.4f}%/d | base {v['base/day'] * 100:+.4f}%/d"
        )
    return out


def run_validation():
    """Smoke backtest of every mode; stats via the runner convention
    (utils_plotting.compute_stats: calendar-year CAGR, Sharpe=CAGR/vol)."""
    print("=" * 72)
    print("TQX MARKET-EFFECT MINI-PORTFOLIO — validation (labeled reconstruction)")
    print("=" * 72)
    _window_edge_stats()
    print("-" * 72)
    out = {}
    for mode in TQXME_MODE_REGISTRY:
        res = TqxMarketEffect.from_registry(mode).run_daily_direct()
        eq = pd.Series(res.equity.values, index=res.B.index).dropna()
        s = compute_stats(eq)
        out[mode] = s
        n_trades = int((res.B.diff().abs().sum(axis=1) > 1e-8).sum())
        print(
            f"{mode}: {s['Start']} -> {s['End']}: CAGR {s['CAGR']:.2%} / "
            f"Sharpe {s['Sharpe']:.2f} / MaxDD {s['MaxDD']:.2%} "
            f"(vol {s['Vol']:.2%}; signal-days {n_trades})"
        )
    print("-" * 72)
    print(
        "Published reference: standalone mini-portfolio ~3.3% CAGR / "
        "-2.35% MaxDD / 1.96% vol (author's inverse-vol sizing, ~30% "
        "max exposure, FIVE systems incl. TOM + Turnaround Tuesday)."
    )
    print(
        "Ours is a 3-system equal-slot labeled reconstruction (A4, A6) "
        "— compare direction and order of magnitude, not levels."
    )
    return out


if __name__ == "__main__":
    run_validation()
