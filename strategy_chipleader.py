#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Site: Tactfolio, "Chip Leader" by @tactfolio, Version 3, Nov 11, 2026
    (live record starts Nov 11, 2026; all history before that is
    backtest). URL: https://tactfolio.com/s/tactfolio/chip-leader
    Read in full 2026-11-14. Replication status: LABELED
    RECONSTRUCTION from the page's intro paragraph (which states all
    thresholds) and the Rules section (collapsed UI; the two "If All of"
    condition blocks render without their contents in a text fetch, but
    the intro states the complete rule and the holdings confirm it).
  - Rule (DAILY -- signals and trades at the daily close):
      100% TQQQ if BOTH
        (a) SMH/QQQ price ratio above its 126-day average
            (semiconductor leadership), AND
        (b) 2-year Treasury yield risen <= +0.4pp over the last
            63 sessions (calm rates).
      Else 100% QLD if no crash-sized down day in QQQ (worse than
      -2 sigma of the previous 63 sessions) in the last 21 sessions.
      Else 100% BIL.
      Universe: TQQQ, QLD, BIL, SMH, QQQ. No stop-loss stated.
  - Published numbers (Feb 11, 2010 -> Nov 13, 2026; "signals and
    trades at the daily close"):
      Chip Leader: total +85,617%, CAGR +49.65%, vol 38.93%,
        MaxDD -39.53%, Sharpe 1.23 (1.19 over T-bills), Calmar 1.26.
      SPY same window: 9.37x (CAGR ~14.3%, MaxDD -34%).
      TQQQ alone: CAGR 39.9%, MaxDD -82%.
      Costs at 20 bps -> CAGR 41.74%; at 40 bps -> 31.81%.
      Since 2016: 61.4%/yr, MaxDD -39.5%.
      Current allocation (Nov 13, 2026): 100% BIL.
  - CAVEATS (author's own, quoted from the page): "The rules were
    chosen on the same history they are tested on, so the backtest
    flatters it." The strategy is DAILY frequency with 3x leverage,
    so it can lose a lot quickly. The live record starts Nov 11,
    2026 only -- everything before that is in-sample backtest. This
    build is therefore a faithful reconstruction of an IN-SAMPLE
    rule, not a validated out-of-sample system; grade accordingly.
  - Runner compat: implements run_daily_direct (the repo's daily
    pattern, cf. strategy_tqqquptrend.py) and prepare_panel returns
    the panel untrimmed; verified by a real single-strategy trial
    on the promotion branch (see WHERE TO FIND RESULTS):
    1 mode planned, 0 omitted, OK line printed, .B and .X
    present. NOTE the runner-vs-standalone gap below: the runner
    loads the panel forward-filled, so its weekday calendar keeps
    ~156 market-holiday rows the standalone drops -- the runner's
    numbers (50.55%/1.32/-36.08%) are the library-canonical
    figures; the standalone numbers (48.44%/1.24/-41.74%) are the
    paper-faithful trading-day figures. Both are PARTIAL.
  - Promotion: Nov 15, 2026, branch promote/chipleader, from the
    Nov 14 sandbox build (research/sandbox/
    sandbox_strategy_chipleader.py). Promotion changes were
    plumbing only (repo-root paths, literature capture); no rule,
    threshold, universe, or data change.
  - What we implemented (labeled A1-A8):
    A1 DAILY signals via run_daily_direct (the repo's daily pattern,
       cf. strategy_tqqquptrend.py): weights B_d[t] decided at the
       close of day t from data through close t; the runner's
       B.shift(1) convention makes B_d[t] earn the return of day
       t+1, i.e. trading AT the close of day t -- the author's
       "same-day close" execution. No lookahead.
    A2 Leadership: ratio = SMH/QQQ adjusted closes; lead[t] is
       ratio[t] > mean(ratio[t-125..t]) -- the 126-day average
       INCLUDING today (the page does not say "prior 126 days";
       the exclusive-today variant was tested and is WORSE:
       CAGR 48.06% vs 48.44% -- see WHERE TO FIND RESULTS).
    A3 Calm rates: DGS2[t] - DGS2[t-63] <= 0.4 (percentage points),
       where t-63 is 63 TRADING sessions earlier on the aligned
       price index. DGS2 is the FRED daily 2-year Treasury yield
       (percent). FRED quotes on bond-market business days; the
       series is reindexed to the equity trading-day index and
       forward-filled (bond holidays such as Veterans Day have no
       quote while equities trade).
    A4 Crash day: QQQ daily simple return < -2 * sigma63[t], where
       sigma63[t] is the sample std (ddof=1) of QQQ daily returns
       over the 63 sessions BEFORE t (t-63..t-1, excluding today).
       A population-std (ddof=0) variant was tested: identical
       results (48.44%), so the choice is immaterial here.
    A5 Crash window: crash21[t] is True if ANY crash day occurred
       in the trailing 21 sessions INCLUDING today (t-20..t).
    A6 Priority is strict: TQQQ leg first; QLD only if the TQQQ
       leg fails AND no crash day in the last 21 sessions;
       otherwise BIL. One holding at a time, 100%.
    A7 Warmup (W1): no indicator is valid until all three windows
       are computable (binding constraint: the 126-day ratio MA;
       first valid signal Aug 11, 2010, 126 sessions after TQQQ
       inception Feb 11, 2010). During warmup the strategy holds
       100% BIL -- cash, not a fabricated signal -- so the equity
       curve starts Feb 11, 2010, matching the author's window.
       (The uninvested variant, curve starting at first signal,
       gives CAGR 50.24% instead of 48.44%; both are reported.)
    A8 Prices are yfinance auto_adjust=True closes (total-return
       adjusted). The author's price vendor is unknown; vendor /
       dividend handling is the most likely source of the residual
       level gaps (see WHERE TO FIND RESULTS). Gross of costs in
       the headline run; cost variants are reported, not charged.

ALGORITHM INTUITION:
  Two regime questions, asked every day, with a leverage ladder
  between the answers. (1) Are chips leading? The SMH/QQQ ratio
  above its 126-day average says semiconductors -- the highest-beta
  slice of the Nasdaq 100 -- are outperforming the index itself,
  which the author reads as a healthy tech cycle: when the most
  cyclical names lead, the uptrend has breadth behind it rather
  than being carried by a few defensive mega-caps. (2) Are rates
  calm? A 2-year yield that has risen more than 0.4pp in 63
  sessions says the Fed/rate regime is turning against growth --
  the 2022 playbook, when rate-driven multiple compression crushed
  exactly the names TQQQ holds. Only when BOTH answers are yes
  does the strategy take 3x leverage. If either fails it steps
  down to 2x (QLD) -- still long, still levered, but with a
  crash tripwire: any -2-sigma down day in QQQ in the last 21
  sessions sends it all the way to T-bills. The bet: leverage
  belongs only in a healthy, calm-rate uptrend; the crash gate
  is the circuit breaker that keeps a 3x/2x ladder from riding a
  crash down (TQQQ alone lost -82% peak-to-trough; this rule's
  worst drop is about half that).

WHEN IT WORKS:
  Calm-rate tech bull markets: 2010-2021 most years, 2023-2024,
  2026 -- chips lead, the 2-year is flat or falling, and the
  strategy sits in TQQQ compounding at ~3x the QQQ return. The
  Feb-Apr 2020 COVID crash is the cleanest win for the crash
  gate: all 22 March 2020 sessions in BIL, Feb-Apr 2020 return
  +26.08% with max drawdown only -9.58% while QQQ fell ~-28%
  peak-to-trough. Rate-hike bears: 2022, the strategy was in BIL
  65.7% of sessions and lost -18.45% for the year vs -33% for
  QQQ -- the rates gate did its job, even though QLD exposure
  in late 2021/early 2022 still cost ~-29% intra-year drawdown.

WHEN IT DOESN'T:
  Sharp, fast rotations OUT of semis while the ratio is still
  above its average: the 126-day MA is slow, so a July 2024-style
  rotation (SMH -20% in weeks) hits TQQQ before the leadership
  leg flips -- the worst drawdown (-41.74%, peak Jul 10, 2024 ->
  trough Feb 27, 2025) is exactly this plus the Feb 2025 tariff
  shock. Whipsaw regimes where the ratio hovers at its average:
  the TQQQ/QLD boundary flips repeatedly (290 switches over the
  window, ~17/yr) and each flip costs the full spread at 3x/2x
  volatility. V-shaped recoveries after a crash exit: the 21-day
  crash memory keeps the strategy in BIL while QQQ snaps back,
  so it can miss the first leg of a rebound (the Oct 2025-Mar
  2026 episode: -31.85% peak-to-trough while ~fully in TQQQ
  through the drawdown, then slow to re-enter). And by
  construction it cannot profit from a bear market -- BIL is the
  floor, so in a grinding bear it bleeds slowly through its QLD
  days instead of shorting.

PAPER-UNIQUE ITEMS:
  - The SMH/QQQ ratio as the leadership gauge: not a price-vs-MA
    trend filter on QQQ itself, but a RELATIVE-STRENGTH ratio
    between the semiconductor ETF and the Nasdaq 100 -- the
    strategy is long 3x QQQ only when the highest-beta slice of
    QQQ is beating QQQ.
  - The 2-year yield as the rates gate, measured as a 63-session
    CHANGE (+0.4pp) rather than a level or a yield-curve slope:
    it is a "rates are rising fast" detector, not a "rates are
    high" detector -- a high-but-stable 2-year passes.
  - The -2-sigma crash tripwire with a 21-session memory: a single
    crash-sized day locks the strategy out of QLD for three weeks,
    which is what makes the COVID episode (+26% Feb-Apr 2020)
    possible -- the gate fires on the first crash day and stays
    fired through the cascade.
  - The 3x/2x/0x leverage ladder itself: most TAA rules toggle
    between invested and cash; this one toggles between three
    leverage levels, so the "risk-off" leg (QLD) is still a
    leveraged long.
  - What we deliberately did NOT build: the author's cost
    variants (20/40 bps) as modes -- reported as diagnostics
    only; no stop-loss (none stated); no QLD-vs-TQQQ volatility
    targeting.

DRAWDOWN ANATOMY (all OBSERVED; 2026-11-14 run, Feb 2010 -> Nov 2026):
  - Episode: Jul 2024 -> Feb 2025 (worst, -41.74%). Peak Jul 10,
    2024 -> trough Feb 27, 2025, recovered Sep 18, 2025. Cause:
    semi rotation + tariff shock. Mechanism: SMH rotated down
    sharply from July 2024 (AI-capex doubt, yen-carry unwind Aug
    5, 2024) while the 126-day ratio MA was still above water, so
    the strategy held TQQQ into the rotation; the Feb 2025 tariff
    selloff then hit the QLD leg. During peak->trough it sat in
    BIL 114 of 160 sessions -- the damage was done in the 46
    levered sessions, the BIL days just marked time below the
    peak. Lesson: the leadership leg is the slow gate; a fast
    rotation can do most of its damage before the MA flips.
    [observed]
  - Episode: Sep 2021 -> May 2022 (-37.81%). Peak Sep 7, 2021 ->
    trough May 3, 2022, recovered Feb 1, 2023. Cause: rate-hike
    bear (grinding). Mechanism: the 2-year rose >0.4pp/63d early
    in the hiking cycle, so the strategy stepped down to QLD/BIL
    -- but the step-down lagged the first leg down, and QLD
    exposure through the winter/spring 2022 grind still cost
    ~-29% intra-year. The rates gate limited the damage (2022
    full-year -18.45% vs QQQ ~-33%) but could not prevent it.
    Lesson: a CHANGE-based rates gate fires only after rates
    have already moved; the first 0.4pp of the move is unhedged.
    [observed]
  - Episode: Oct 2025 -> Mar 2026 (-31.85%). Peak Oct 29, 2025 ->
    trough Mar 26, 2026, recovered Apr 14, 2026. Cause: sharp QQQ
    drawdown while fully levered. Mechanism: ~100 of 102
    peak->trough sessions in TQQQ -- both gates were green going
    in, the crash gate fired only after the damage started, and
    the 21-day memory then kept it in BIL through the early
    rebound. Lesson: when both gates are green the strategy is
    maximally exposed with no airbag; the crash gate is reactive,
    not predictive. [observed]
  - Counter-example (observed, honest): COVID Mar 2020 -- the
    crash gate worked exactly as designed (all 22 March sessions
    in BIL, Feb-Apr 2020 +26.08%, maxDD -9.58%). The gates are not
    uniformly slow; the crash tripwire is fast, the leadership
    and rates gates are slow. The strategy's risk is concentrated
    in slow-gate failures, not in crash cascades.

WHERE TO FIND RESULTS:
  - Root file: strategy_chipleader.py (this file). Sandbox
    original (record): research/sandbox/
    sandbox_strategy_chipleader.py.
  - Literature capture: docs/literature/web/tactfolio/
    (source.md + page-text.md; paper-page.pdf NOT captured --
    no working headless-Chrome PDF route in this environment,
    same gap as prior web-source promotions).
  - Data: yfinance auto_adjust closes for TQQQ/QLD/BIL/SMH/QQQ
    (2010-02-11 -> 2026-11-13) + FRED DGS2 daily via
    data/dgs2_daily.csv (FRED fredgraph.csv, no key; cached by
    this file -- see fallback F1 in code). Runner panel
    alternative: data/taa_prices.csv carries all five tickers
    (through 2026-11-10).
  - Source: Tactfolio "Chip Leader" v3, Nov 11, 2026,
    https://tactfolio.com/s/tactfolio/chip-leader (read in full
    2026-11-14, re-fetched 2026-11-15; captured in
    docs/literature/web/tactfolio/).
  - Published (Feb 11, 2010 -> Nov 13, 2026): CAGR +49.65%,
    vol 38.93%, MaxDD -39.53%, Sharpe 1.23 (1.19 over T-bills),
    Calmar 1.26; $1 -> $857.17; SPY 9.37x; TQQQ alone 39.9% /
    -82%. Costs: 20 bps -> 41.74%; 40 bps -> 31.81%.
    Since-2016: 61.4%/yr, MaxDD -39.5%. Current: 100% BIL.
  - Our smoke-run numbers (run_validation(), 2026-11-14; BIL
    warmup, gross of costs, same-day-close execution):
      Full window (2010-02-11 -> 2026-11-13):
        chipleader  CAGR +48.44% vol 37.88% Sharpe +1.24
                    MaxDD -41.74% $1 -> $748.08
                    (Sharpe over T-bills +1.20 vs published 1.19)
      First-signal window (2010-08-11 -> 2026-11-13, uninvested
      warmup): CAGR +50.24% vol 38.45% Sharpe +1.25
                    MaxDD -41.74% $1 -> $748.25
      Since-2016 (rebased): CAGR +60.04% vol 41.01% Sharpe +1.35
                    MaxDD -41.74% (165.06x)
      Cost diagnostics (one-way cost on full NAV per switch day;
      290 switches): 20 bps -> CAGR 43.36% ($417.31); 40 bps ->
                    CAGR 38.44% ($232.52)
                    (author: 41.74% / 31.81% -- the author's cost
                    model charges more per rebalance than ours;
                    direction matches, level differs -- see below)
      Benchmarks, same window (ours): SPY B&H CAGR +14.29%
                    vol 17.05% Sharpe +0.87 MaxDD -33.72% 9.37x
                    (published SPY: 14.3% / -34% / 9.37x -- MATCH);
                    TQQQ B&H CAGR +39.99% vol 61.35% Sharpe +0.86
                    MaxDD -81.66% (published 39.9% / -82% -- MATCH).
      Allocation shares (valid days): TQQQ 49.4%, QLD 23.2%,
                    BIL 27.4%; 290 switches (~17/yr); 164 crash
                    days total (15 in 2020, 13 in 2022).
      Current allocation (Nov 13, 2026): 100% BIL -- MATCHES
                    the author's published allocation exactly.
    Variants tested (all BIL warmup): sigma ddof=0 identical
      (48.44%); 126-day MA excluding today 48.06%; crash sigma
      including today 48.42%; MA with min_periods=1 (early start)
      47.40%. The base spec is the closest to published on every
      variant axis, so the residual gaps are NOT a spec error:
      most plausibly the author's price vendor / dividend
      handling and cost model differ from yfinance adjusted
      closes + our per-switch cost. Gaps: CAGR -1.21pp, vol
      -1.05pp, Sharpe +0.01, MaxDD -2.21pp deeper, $748 vs $857.
    Runner-panel cross-check (2026-11-14): running the same file
      off the repo's shared panel data/taa_prices.csv (calendar-
      day index with weekend NaN rows, which run_daily_direct
      drops; window Feb 11, 2010 -> Nov 10, 2026) gives CAGR
      +49.15%, vol 38.99%, Sharpe +1.22, MaxDD -41.74%,
      $1 -> $808.00 -- closer to published than the fresh
      yfinance snapshot (CAGR gap only -0.50pp, vol +0.06pp,
      Sharpe -0.01). The 0.7pp CAGR spread between the two price
      snapshots is vendor/snapshot sensitivity, not a rule error.
      The MaxDD gap (-41.74% vs -39.53%) persists on both
      panels and is the one unexplained residual.
    Runner-contract verification (2026-11-15, promotion branch,
      in-memory harness replaying the runner's discovery +
      run_algo path on data/taa_prices.csv): discovery yields
      exactly the 5 declared tickers via both the object-walk
      and the source-AST paths; 1 mode planned, 0 skipped;
      res.B (4213x3) and res.X (4213x3) present, no NaN, rows
      sum to 1; panel-standalone rebuild CAGR +49.15% / vol
      38.99% / Sharpe +1.22 / MaxDD -41.74% / $808.00 -- the Nov
      14 runner-panel cross-check reproduced. Standalone on the
      same cleaned panel: 48.44%/37.89%/1.23/-41.74% ($745.31),
      6/6 tolerance checks, verdict PARTIAL. Current allocation
      100% BIL.
    REAL RUNNER TRIAL (2026-11-15, promotion branch):
      TAA_OFFLINE=1 python3 run_all_strategies.py --strategy
      strategy_chipleader --speed-run --no-plots --stale-days 30
      (data as of 2026-11-10; --stale-days 30 because the panel
      was 2 sessions behind and offline top-ups retry-loop):
        OK ChipLeader [chipleader] CAGR=50.55% Sharpe=1.32
        Final summary (data/final_summary_report.
        strategy_chipleader.csv): 2010-02-11 -> 2026-11-10,
        CAGR +50.55%, vol 38.27%, Sharpe +1.32, MaxDD -36.08%,
        MaxMonthlyDD -26.88%, WorstMonth -25.60%, YTD +56.66%,
        1YR +46.78%, current BIL 100.0%. 2 runs, 0 omitted
        (SPY Buy & Hold 10.68%/0.59/-55.19% alongside).
    WHY THE RUNNER DIFFERS FROM STANDALONE (known, labeled):
      the runner loads the panel via data_loader.
      load_prices_with_fallback(force_local=True), which returns
      prices.ffill(), then keeps a weekday calendar (Sat/Sun
      dropped). The ~156 market-holiday weekdays in the window
      (9-11/year) therefore carry FORWARD-FILLED prices instead
      of NaN, so run_daily_direct keeps them as sessions: the
      rolling windows count holidays, and each holiday's B earns
      the next trading day's return. The standalone drops those
      rows (all-NaN). That is the whole gap: runner 50.55% /
      1.32 / -36.08% ($944.67) vs panel-standalone 49.15% /
      1.22 / -41.74% ($808.00) on the same file. The runner's
      figures are the library-canonical ones; the standalone's
      are the paper-faithful trading-day ones. Whether daily
      strategies should drop holiday rows in prepare_panel is
      an open question for Maulin -- NOT changed in this
      promotion (the ffill is library-wide loader behavior,
      not this strategy's bug, and the runner's numbers are
      closer to published on CAGR).
    VERDICT (2026-11-14): PARTIAL -- the STRUCTURE replicates
      (Sharpe exact, vol within 1.1pp, since-2016 CAGR within
      1.4pp, both benchmarks reproduce to <0.2pp, current
      allocation exact, COVID crash-gate behavior as designed),
      but the headline LEVELS do not match exactly (CAGR -1.2pp,
      MaxDD 2.2pp deeper). The author's own in-sample warning
      applies: this rule was chosen on the history it is tested
      on, so even a perfect replication would flatter it. Grade:
      PARTIALLY WORKS -- implementable, honest, and close, but
      NOT a verified out-of-sample system. Promotion recommendation:
      PROMOTE AS LABELED RECONSTRUCTION (PARTIAL) with the
      in-sample caveat prominent -- or hold pending an
      out-of-sample window, which does not exist yet (live record
      starts Nov 11, 2026).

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

import io
import os
import sys
import urllib.error
import urllib.request

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
# Root file lives at <root>/; repo root is HERE itself.
REPO_ROOT = HERE
sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: F401  (imported for style parity)
from result import AlgoResult  # noqa: E402

# --------------------------------------------------------------------------
# Labeled parameters (see SOURCE A1-A8)
# --------------------------------------------------------------------------
RATIO_MA_DAYS = 126  # SMH/QQQ 126-day average (A2)
YIELD_LOOKBACK = 63  # sessions for the 2-year yield change (A3)
YIELD_MAX_RISE_PP = 0.4  # max 2-year yield rise, percentage points (A3)
CRASH_SIGMA_WINDOW = 63  # sessions for the QQQ crash sigma (A4)
CRASH_SIGMA_MULT = 2.0  # crash = daily return worse than -2 sigma (A4)
CRASH_MEMORY_DAYS = 21  # sessions a crash day keeps the strategy out (A5)
WARMUP_HOLDING = "BIL"  # holding during the indicator warmup (A7/W1)

# Data sources (tools/gen_data_sources.py convention, AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches. DGS2 daily is NOT in the repo's fred_cache.csv
# (monthly grid only) nor in fred_daily_cache.csv (BAMLH0A0HYM2 only),
# so this file keeps its own cache at data/dgs2_daily.csv
# (fallback F1 below).
DATA_SOURCES = {
    "yahoo": ["TQQQ", "QLD", "BIL", "SMH", "QQQ"],
    "fmp": [],
    "fred": ["DGS2"],  # via data/dgs2_daily.csv, see _load_dgs2_daily
    "parquet": [],
    "csv": [],
}

DGS2_CACHE = os.path.join(HERE, "data", "dgs2_daily.csv")
DGS2_FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS2"

# ============================================================
# CHIP LEADER MODE REGISTRY
# ============================================================
# Ticker roles are per-algorithm (repo convention, Oct 10, 2026):
# each MODE_REGISTRY entry carries its own "tickers" dict.
CHIPLEADER_MODE_REGISTRY = {
    "chipleader": {
        "label": "Tactfolio Chip Leader v3 (Nov 11, 2026): daily 3x/2x/0x "
        "ladder -- 100% TQQQ iff SMH/QQQ above its 126-day average "
        "AND the 2-year yield rose <= +0.4pp over 63 sessions; else "
        "100% QLD iff no -2-sigma QQQ down day in the last 21 "
        "sessions; else 100% BIL",
        "tickers": {
            "levered3x": "TQQQ",
            "levered2x": "QLD",
            "cash": "BIL",
            "semi_signal": "SMH",
            "index_signal": "QQQ",
        },
        "citation": (
            "Tactfolio, 'Chip Leader' v3, Nov 11, 2026, "
            "https://tactfolio.com/s/tactfolio/chip-leader ; "
            "published Feb 2010-Nov 2026: CAGR +49.65%, vol 38.93%, "
            "Sharpe 1.23, MaxDD -39.53%. LABELED RECONSTRUCTION; "
            "author warns the rules were chosen on the same history "
            "they are tested on (in-sample)."
        ),
    },
}

MODE_REGISTRY = CHIPLEADER_MODE_REGISTRY

INVESTABLE = ["TQQQ", "QLD", "BIL"]
REQUIRED = ["TQQQ", "QLD", "BIL", "SMH", "QQQ"]


class ChipLeader(Algo):
    """Tactfolio Chip Leader v3 -- daily 3x/2x/0x Nasdaq ladder."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="chipleader", **kwargs):
        super().__init__(min_history_days=RATIO_MA_DAYS + 1, **kwargs)
        self.mode = mode
        cfg = CHIPLEADER_MODE_REGISTRY[mode]
        self.tickers = dict(cfg["tickers"])  # per-mode tickers; Algo reads config

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "ChipLeader":
        key = mode if mode in CHIPLEADER_MODE_REGISTRY else mode.lower()
        if key not in CHIPLEADER_MODE_REGISTRY:
            raise ValueError(f"Unknown chipleader mode: {mode}")
        kwargs.pop("mode", None)
        return ChipLeader(mode=key, **kwargs)

    def prepare_panel(self, panel):
        """Return the panel UNTRIMMED (panel-contract override).

        The 126-day SMH/QQQ ratio MA is computed on full history
        inside run_daily_direct, and positions start at TQQQ
        inception (Feb 2010) with BIL held through the warmup.
        The default contract (drop any row with a NaN ticker)
        would trim the 1,181-column runner panel to the
        intersection of ALL tickers' validity before the MA is
        computed, destroying the warmup history. Same pattern as
        strategy_tqqquptrend.py.
        """
        return panel

    # ----------------------------------------------------------
    # DAILY SIGNALS
    # ----------------------------------------------------------
    def _compute_daily_weights(self, prices: pd.DataFrame, dgs2: pd.Series) -> pd.DataFrame:
        """Daily weights B_d[t] decided at the close of day t.

        prices: daily adjusted closes, columns REQUIRED (datetime64[ns]
            index, trading days). dgs2: FRED DGS2 daily (percent),
            already aligned to the price index (reindexed + ffilled).
        Returns B_d with columns INVESTABLE; BIL during warmup (A7).
        No lookahead: every indicator at t uses data through t only.
        """
        px = prices[REQUIRED].sort_index()
        px.index = pd.to_datetime(px.index).tz_localize(None)
        px.index = px.index.astype("datetime64[ns]")
        dgs2 = dgs2.reindex(px.index).ffill()
        dgs2.index = dgs2.index.astype("datetime64[ns]")

        ratio = px["SMH"] / px["QQQ"]
        ma126 = ratio.rolling(RATIO_MA_DAYS).mean()  # A2: incl. today
        lead = ratio > ma126

        dchg = dgs2 - dgs2.shift(YIELD_LOOKBACK)  # A3: 63 sessions
        calm = dchg <= YIELD_MAX_RISE_PP

        qqq_ret = px["QQQ"].pct_change()
        # A4: sigma over the 63 sessions BEFORE t (excludes today).
        sig63 = qqq_ret.shift(1).rolling(CRASH_SIGMA_WINDOW).std()
        crash = qqq_ret < -CRASH_SIGMA_MULT * sig63
        # A5: any crash day in the trailing 21 sessions incl. today.
        crash21 = crash.rolling(CRASH_MEMORY_DAYS).max() > 0

        # NaN-aware validity: comparisons never yield NaN (False on
        # NaN), so validity must be read off the raw indicators.
        valid = (
            ma126.notna()
            & dchg.notna()
            & sig63.notna()
            & crash.rolling(CRASH_MEMORY_DAYS).count().ge(CRASH_MEMORY_DAYS)
        )

        B = pd.DataFrame(0.0, index=px.index, columns=INVESTABLE)
        tqqq_leg = lead & calm
        B.loc[tqqq_leg, "TQQQ"] = 1.0
        B.loc[~tqqq_leg & ~crash21, "QLD"] = 1.0
        B.loc[~tqqq_leg & crash21, "BIL"] = 1.0
        # A7/W1: BIL (cash) during the indicator warmup -- not a
        # fabricated signal, and the author's window starts at
        # TQQQ inception (Feb 11, 2010).
        B.loc[~valid, :] = 0.0
        B.loc[~valid, WARMUP_HOLDING] = 1.0
        return B, valid

    # ----------------------------------------------------------
    # DAILY EXECUTION
    # ----------------------------------------------------------
    def run_daily_direct(
        self,
        prices: pd.DataFrame,
        initial_wealth: float = 1.0,
    ) -> AlgoResult:
        missing = [t for t in REQUIRED if t not in prices.columns]
        if missing:
            raise ValueError(f"Missing required tickers: {missing}")

        px = prices[REQUIRED].sort_index().dropna(how="all")
        if px.empty:
            raise ValueError("No data for required tickers.")
        dgs2 = _load_dgs2_daily(px.index)

        B_d, _valid = self._compute_daily_weights(px, dgs2)

        # Holdings start at TQQQ inception (first date all five
        # tickers exist); the warmup leg is BIL, so no trim is
        # needed -- but drop leading rows where ANY holding is NaN.
        hold = px[INVESTABLE].dropna()
        if hold.empty:
            raise ValueError("Holdings never all exist simultaneously.")
        start = hold.index[0]
        px = px.loc[start:]
        B_d = B_d.loc[start:]
        X_d = px[INVESTABLE].pct_change().add(1.0).fillna(1.0)

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # NOTE: unlike the month-end strategies we do NOT strip to the
        # first all-valid date here -- the 126-day signal needs the
        # long SMH/QQQ history, and run_daily_direct holds BIL
        # through the warmup instead.
        return self.run_daily_direct(S)

    # ----------------------------------------------------------
    def run_validation(self) -> dict:
        """Validate against the author's published numbers.

        Published (Feb 11, 2010 -> Nov 13, 2026): CAGR +49.65%,
        vol 38.93%, Sharpe 1.23 (1.19 over T-bills), MaxDD -39.53%;
        since-2016 CAGR 61.4%; current allocation 100% BIL.
        Checks use tolerances, not exact equality: the author's
        price vendor and cost model are unknown, and the rule is
        admitted in-sample -- levels are REPORTED and graded
        PARTIAL when within tolerance, not required to match.
        Fetches yfinance prices (same as the __main__ smoke test).
        """
        return run_validation()


__all__ = ["ChipLeader", "CHIPLEADER_MODE_REGISTRY", "MODE_REGISTRY", "run_validation"]


# ============================================================
# FRED DGS2 daily -- root data cache (fallback F1)
# ============================================================
# The repo's fred_cache.csv carries DGS2 on a MONTHLY grid only and
# fred_daily_cache.csv carries only BAMLH0A0HYM2, so neither can
# supply the daily 2-year yield this strategy needs. This file keeps
# its own cache at data/dgs2_daily.csv: read it if present, else
# fetch FRED fredgraph.csv (public, no API key) and save it. No repo
# cache is touched. Fail LOUDLY if both fail -- never silently
# degrade to a monthly series (the 63-session change would be
# meaningless on monthly data).
def _load_dgs2_daily(price_index: pd.DatetimeIndex) -> pd.Series:
    if os.path.exists(DGS2_CACHE):
        d = pd.read_csv(DGS2_CACHE, parse_dates=["DATE"], index_col="DATE")["DGS2"]
        d.index = pd.to_datetime(d.index).tz_localize(None)
        d.index = d.index.astype("datetime64[ns]")
    else:
        try:
            # NOTE: no custom User-Agent -- fred.stlouisfed.org
            # slow-lorises non-default UAs (verified in
            # data/pull_fred_daily.py); urllib default -> 200.
            req = urllib.request.Request(DGS2_FRED_URL)
            with urllib.request.urlopen(req, timeout=60) as r:
                txt = r.read().decode("utf-8", errors="replace")
        except (urllib.error.URLError, TimeoutError) as e:
            raise RuntimeError(
                "DGS2 daily unavailable: no cache at "
                f"{DGS2_CACHE} and FRED fetch failed ({e}). "
                "Fetch https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS2 "
                "manually into that path (columns DATE,DGS2)."
            ) from e
        d = pd.read_csv(io.StringIO(txt), parse_dates=["observation_date"], index_col="observation_date")["DGS2"]
        d.index = pd.to_datetime(d.index).tz_localize(None)
        d.index = d.index.astype("datetime64[ns]")
        os.makedirs(os.path.dirname(DGS2_CACHE), exist_ok=True)
        out = d.rename_axis("DATE").to_frame("DGS2")
        out.index = out.index.strftime("%Y-%m-%d")
        out.to_csv(DGS2_CACHE)
        print(f"  [dgs2] fetched FRED DGS2 daily -> cached {DGS2_CACHE} ({len(d)} rows)")
    # Align to the equity trading-day index; ffill across bond
    # holidays (e.g. Veterans Day: equities trade, FRED has no quote).
    d = d.reindex(price_index).ffill()
    if d.isna().any():
        raise RuntimeError(
            f"DGS2 daily has {int(d.isna().sum())} NaN(s) after alignment "
            "(leading rows predate the FRED series); cannot compute the "
            "63-session yield change."
        )
    return d


def _stats(eq: pd.Series) -> dict:
    """Annualised stats for a daily equity curve starting at 1.0."""
    eq = eq / eq.iloc[0]
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0) if yrs > 0 else float("nan")
    r = eq.pct_change().dropna()
    vol = float(r.std() * np.sqrt(252.0)) if len(r) > 1 else 0.0
    sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if len(r) > 1 and r.std() > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return {
        "window": f"{eq.index[0].date()} -> {eq.index[-1].date()}",
        "n_days": len(eq),
        "cagr": cagr,
        "vol": vol,
        "sharpe": sharpe,
        "maxdd": maxdd,
        "multiple": float(eq.iloc[-1]),
    }


def _equity_from_weights(B: pd.DataFrame, prices: pd.DataFrame) -> pd.Series:
    X = prices[INVESTABLE].pct_change().add(1.0).fillna(1.0)
    rets = (B.shift(1) * (X - 1)).sum(axis=1)
    return (1 + rets).cumprod()


def run_validation_with_prices(prices: pd.DataFrame) -> dict:
    """Validate the published numbers on a supplied price panel.

    prices: daily adjusted closes with columns TQQQ/QLD/BIL/SMH/QQQ.
    Returns the per-window stats plus check list and verdict.
    """
    algo = ChipLeader.from_registry("chipleader")
    px = prices[REQUIRED].sort_index().ffill().dropna()
    dgs2 = _load_dgs2_daily(px.index)
    B, valid = algo._compute_daily_weights(px, dgs2)
    eq = _equity_from_weights(B, px)
    eq = eq.dropna()

    out = {}
    out["full"] = _stats(eq)
    out["first_signal"] = _stats(eq.loc[valid.idxmax() :])
    eq16 = eq.loc["2016-01-01":]
    out["since_2016"] = _stats(eq16)
    # Sharpe over T-bills (excess vs BIL daily return).
    bil_ret = px["BIL"].pct_change().reindex(eq.index).fillna(0.0)
    ex = eq.pct_change().dropna() - bil_ret.reindex(eq.pct_change().dropna().index).fillna(0.0)
    out["sharpe_over_tbills"] = float(ex.mean() / ex.std() * np.sqrt(252.0)) if ex.std() > 0 else 0.0
    # Cost diagnostics: one-way cost on full NAV per switch day.
    n_switches = int((B.diff().abs().sum(axis=1) > 0).sum())
    out["n_switches"] = n_switches
    for bps in (0.0020, 0.0040):
        sw = B.diff().abs().sum(axis=1) > 0
        cost = pd.Series(0.0, index=px.index)
        cost[sw] = bps
        rets = (B.shift(1) * (px[INVESTABLE].pct_change().add(1.0).fillna(1.0) - 1)).sum(axis=1) - cost
        eq_c = (1 + rets).cumprod().dropna()
        out[f"cost_{int(bps * 10000)}bps"] = _stats(eq_c)
    # Current allocation.
    out["current_allocation"] = {t: float(B.iloc[-1][t]) for t in INVESTABLE}
    out["current_date"] = str(B.index[-1].date())
    # Allocation shares on valid days.
    vc = B.loc[valid].idxmax(axis=1).value_counts(normalize=True)
    out["alloc_shares"] = {t: float(vc.get(t, 0.0)) for t in INVESTABLE}

    f, s16 = out["full"], out["since_2016"]
    checks = []
    checks.append("cagr-within-3pp" if abs(f["cagr"] - 0.4965) <= 0.03 else "cagr-OFF")
    checks.append("vol-within-3pp" if abs(f["vol"] - 0.3893) <= 0.03 else "vol-OFF")
    checks.append("sharpe-within-0.15" if abs(f["sharpe"] - 1.23) <= 0.15 else "sharpe-OFF")
    checks.append("maxdd-within-5pp" if abs(f["maxdd"] - (-0.3953)) <= 0.05 else "maxdd-OFF")
    checks.append("since2016-within-5pp" if abs(s16["cagr"] - 0.614) <= 0.05 else "since2016-OFF")
    checks.append("current-BIL" if out["current_allocation"].get("BIL", 0.0) == 1.0 else "current-NOT-BIL")
    out["checks"] = checks
    ok = sum(
        c
        in (
            "cagr-within-3pp",
            "vol-within-3pp",
            "sharpe-within-0.15",
            "maxdd-within-5pp",
            "since2016-within-5pp",
            "current-BIL",
        )
        for c in checks
    )
    out["verdict"] = f"PARTIAL ({ok}/6 checks)" if ok >= 5 else f"FAIL ({ok}/6 checks)"
    return out


def run_validation() -> dict:
    """Module-level convenience: validate on yfinance prices."""
    import yfinance as yf

    prices = yf.download(REQUIRED, start="2010-02-01", auto_adjust=True, progress=False)["Close"]
    if isinstance(prices.columns, pd.MultiIndex):
        prices.columns = prices.columns.get_level_values(-1)
    return run_validation_with_prices(prices)


# ============================================================
if __name__ == "__main__":
    import yfinance as yf

    print("Published (Tactfolio Chip Leader v3, Feb 11 2010 -> Nov 13 2026):")
    print("  CAGR +49.65% | vol 38.93% | Sharpe 1.23 (1.19 over T-bills) |")
    print("  MaxDD -39.53% | $1 -> $857.17 | since-2016 61.4%/yr | now 100% BIL")
    print("Ours: daily 3x/2x/0x ladder, BIL warmup, gross of costs, same-day-close.")
    print("Author warning: rules chosen on the same history they are tested on.")
    print()
    print(">>> Downloading prices (yfinance, auto_adjust)...")
    prices = yf.download(REQUIRED, start="2010-02-01", auto_adjust=True, progress=False)["Close"]
    if isinstance(prices.columns, pd.MultiIndex):
        prices.columns = prices.columns.get_level_values(-1)
    prices = prices.ffill().dropna()
    print(f"  prices {prices.index[0].date()} -> {prices.index[-1].date()} ({len(prices)} sessions)")

    algo = ChipLeader.from_registry("chipleader")
    res = algo.run(prices)
    print(f"  mode: {res.mode}; weights {res.B.shape}, X {res.X.shape}")

    out = run_validation_with_prices(prices)
    f, fs, s16 = out["full"], out["first_signal"], out["since_2016"]
    print(
        f"FULL (BIL warmup) {f['window']}: CAGR={f['cagr']:+.2%} vol={f['vol']:.2%} "
        f"Sharpe={f['sharpe']:+.2f} MaxDD={f['maxdd']:.2%} $1->${f['multiple']:.2f}"
    )
    print(f"  Sharpe over T-bills: {out['sharpe_over_tbills']:+.2f} (published 1.19)")
    print(
        f"FIRST-SIGNAL {fs['window']}: CAGR={fs['cagr']:+.2%} vol={fs['vol']:.2%} "
        f"Sharpe={fs['sharpe']:+.2f} MaxDD={fs['maxdd']:.2%} $1->${fs['multiple']:.2f}"
    )
    print(
        f"SINCE-2016 {s16['window']}: CAGR={s16['cagr']:+.2%} vol={s16['vol']:.2%} "
        f"Sharpe={s16['sharpe']:+.2f} MaxDD={s16['maxdd']:.2%} ({s16['multiple']:.2f}x)"
    )
    for bps in (20, 40):
        c = out[f"cost_{bps}bps"]
        print(f"COST {bps}bps/switch: CAGR={c['cagr']:+.2%} MaxDD={c['maxdd']:.2%} $1->${c['multiple']:.2f}")
    print(
        f"switches: {out['n_switches']} | alloc shares (valid days): "
        + ", ".join(f"{t} {out['alloc_shares'][t]:.1%}" for t in INVESTABLE)
    )
    print(
        f"current allocation ({out['current_date']}): "
        + ", ".join(f"{t} {out['current_allocation'][t]:.0%}" for t in INVESTABLE)
        + " (published Nov 13, 2026: 100% BIL)"
    )

    # Benchmarks on the same panel (author's comparators).
    for name, tkr in (("SPY", "SPY"), ("TQQQ", "TQQQ")):
        bp = yf.download(tkr, start="2010-02-01", auto_adjust=True, progress=False)["Close"]
        if isinstance(bp, pd.DataFrame):
            bp = bp.iloc[:, 0]
        beq = (1 + bp.pct_change().dropna()).cumprod().loc["2010-02-11":"2026-11-13"]
        bs = _stats(beq)
        print(
            f"{name} B&H {bs['window']}: CAGR={bs['cagr']:+.2%} vol={bs['vol']:.2%} "
            f"Sharpe={bs['sharpe']:+.2f} MaxDD={bs['maxdd']:.2%} {bs['multiple']:.2f}x"
        )

    print()
    print("checks:", ", ".join(out["checks"]))
    print("verdict:", out["verdict"])
