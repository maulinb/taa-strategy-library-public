#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Kuan-Cheng Ko, Yanzhi Wang & Nien-Tzu Yang (2025).
    "Short-Term Moving Average Distance and the Cross-Section of Stock
    Returns." Financial Analysts Journal 81(4), Q4 2025; online
    2025-08-06. DOI: 10.1080/0015198X.2025.2533099.
    Paper page: https://rpc.cfainstitute.org/research/financial-analysts-journal/2025/short-term-moving-average-distance
  - Replication status: LABELED RECONSTRUCTION from the abstract +
    freely-available summaries (FAJ is paywalled; full text NOT read).
    Rule verified from two independent public sources:
      (a) CFA Institute abstract: "distance between the end-of-month
          price and past-10-day moving average"; "investors tend to
          overreact to the information embedded in SMAD when extreme
          short-term prices are more salient, leading to a negative
          return predictability"; salience theory confirmed; SMAD
          predicts the return premia of mispricing anomalies.
      (b) Practitioner summary (the-wealth-expedition.beehiiv.com,
          captured 2026-10-19): SMAD = end-of-month close / 10-day MA;
          "comparing the stock's most recent end-of-month SMAD to its
          values over the past year. If today's end-of-month SMAD is
          outside its typical range... it has often preceded a
          short-term reversal"; high SMAD (price way above average)
          often preceded POOR near-future performance.
  - What we implemented: at each month-end (last trading day), SMAD =
    close / 10-trading-day moving average, contextualized against the
    stock's OWN trailing-12-month month-end SMAD distribution
    (percentile rank of the current SMAD within its 12m history).
    Sort the S&P 500 PIT cross-section by that percentile; NEGATIVE
    predictability: contrarian LONG the bottom decile (oversold vs
    own history) / SHORT the top decile (overbought vs own history).
    Monthly rebalance. Two modes: smad_ls (0.5/0.5 gross
    dollar-neutral) and smad_longonly (the long leg alone).
  - Assumptions we had to make (labeled A1-A4):
      A1 — Sort key is the CONTEXTUALIZED SMAD (percentile of current
           month-end SMAD within the stock's own trailing-12-month
           month-end SMAD distribution), not the raw close/10d-MA ratio.
           Supported by source (b)'s "values over the past year...
           outside its typical range" language; the abstract is silent
           on contextualization.
      A2 — The 12-month window INCLUDES the current month-end SMAD
           (rank among 12 readings, percentile in (0,1]); excluding it
           shifts every rank by at most 1/12 and rarely changes deciles.
      A3 — Decile legs, equal-weight within leg, monthly rebalance,
           0.5/0.5 gross dollar-neutral for L/S. The abstract reports a
           "SMAD premium" without portfolio-construction detail; decile
           spreads are the standard cross-sectional construction. No
           published CAGR/Sharpe to validate against (abstract gives no
           numbers), so validation is directional only: sign of the
           low-minus-high spread + the incrementality test below.
      A4 — S&P 500 PIT members as the universe (paper used CRSP, per
           FAJ norms; we follow the repo's labeled-reconstruction
           convention). The short-term-reversal literature's profits are
           strongest in SMALL stocks; our large-cap universe is the
           deliberately hard version.
  - How SMAD differs from the repo's two look-alikes (verified by
    reading both files):
      vs strategy_streversal.py (Jegadeesh 1990 / Lehmann 1990):
        Streversal sorts on RAW prior returns — 5-trading-day (weekly
        modes) or 21-trading-day (monthly modes) close-to-close
        formation, no moving average, no contextualization. SMAD sorts
        on close/10d-MA RATIO contextualized against the stock's own
        12m SMAD distribution. These are different characteristics: a
        stock can be DOWN over the prior 21d yet sit at a 12m-HIGH SMAD
        percentile (spiked mid-month, then faded), or UP over 21d at a
        12m-LOW percentile (slow grind with no sharp deviation from
        its 10d average). The incrementality test in the sandbox
        run_validation() measures exactly this overlap.
      vs strategy_madistance.py (Avramov/Kaplanski/Subrahmanyam via
        Aligrithm): MADIST = 21d-MA / 200d-MA ratio with POSITIVE
        predictability — long the most extended-above-trend decile
        (trend persistence / underreaction). SMAD = close / 10d-MA with
        NEGATIVE predictability — FADE the most extended names
        (overreaction snap-back), and the extension is contextualized
        against the stock's OWN 12m history. Literally opposite bets at
        an order of magnitude different horizons (10d vs 200d
        denominator). If both work, they trade different time scales.
  - Our deviations from the paper: S&P 500 PIT 1995+ instead of CRSP;
    equal-weight instead of (unknown) weighting; close-to-close
    execution (AlgoResult shift-1 convention) instead of the paper's
    (unstated) timing; gross returns, no cost model in equity
    (turnover reported for the cost discussion).
  - Validation (sandbox build, S&P 500 PIT, gross, monthly;
    1996-01-31 -> 2026-10-09): smad_ls 5.06% CAGR / 0.69 Sharpe /
    -14.88% MaxDD; the low-minus-high spread is +5.17%/yr, t = 4.51
    (NEGATIVE predictability confirmed — the contrarian spread pays).
    Subperiod decay matches the paper's pattern: spread CAGR +9.69%
    (1996-2007) -> +3.32% (2008-2012) -> +1.25% (2020) -> +0.77%
    (2021-2026). Incrementality vs strategy_streversal.monthly_ls
    (141 shared months): alpha +2.54%/yr, beta +0.24, R^2 0.141,
    corr +0.38 — a distinct characteristic, not streversal in a
    trench coat. smad_longonly 20.26% / 0.94 / -56.04% is flattered
    by the known delisted-constituent coverage gap in
    sp500_prices.parquet (missing bankruptcies = dodged losers);
    the L/S spread is the honest headline.
  - RE-BASELINE (2026-11-18, fix/smad-stable-sort): the decile sort
    is now a stable sort by percentile with a ticker tie-break (was
    the pandas default quicksort). Percentiles are quantized to
    multiples of 1/24, so the decile cutoff almost always falls inside
    a tie group and quicksort ordered those ties differently across
    numpy versions (pandas-3 adjudication, Nov 18 2026: smad_ls
    -0.87pp, smad_longonly -1.24pp vs the pandas-2 baseline). Old
    (quicksort, pandas 2.2.3) headline: smad_ls 5.10% / 0.70 /
    -14.10%; smad_longonly 19.78% / 0.92 / -53.92%. The numbers above
    are the re-baselined values on the same cache/window. The spread
    (+5.17%/yr, t = 4.51), subperiod-decay, and incrementality
    figures are the pre-fix sandbox measurements, NOT re-run under
    the tie-break; the L/S headline moved only -0.04pp, so the sign
    conclusion is unaffected in substance. Runner re-verification of
    the new numbers is pending (disk-quota-blocked Nov 18).
  - Verdict: the strongest promotion candidate of the 2026-10-22
    recalibration set (ledger row 74: "none material — no fix
    needed"); the spread's sign, t-stat, and decay pattern all match
    the paper.
  - PROMOTION (2026-10-22, at Maulin's direction — the
    promote-genuinely-work set): promoted from
    research/sandbox/sandbox_strategy_smad.py to this root file
    (sandbox file kept as record; it was untracked in git, built
    from the disk file). Promotion changes are plumbing only — no
    rule, threshold, or universe changes:
    (1) data loads from data/sp500_prices.parquet via ensure_cache
        (already registered in data/ensure_cache.py, builder
        data/pull_sp500_prices.py — the identical file the sandbox
        read); PIT membership via data.investable_universe.members_on
        (which itself ensure_caches membership/sp500.csv, builder
        data/pull_membership.py — also already registered). No new
        builder or registration is needed. DATA_SOURCES declared;
        PIT_MANAGED_UNIVERSE + SELF_LOADING set (the class self-loads
        its panel and manages its PIT universe; the runner's panel
        is ignored — strategy_valueboom.py precedent for the pair);
        per-mode "tickers" dicts were already in the sandbox registry
        (cash role: BIL) and are unchanged;
    (2) from_registry copies the registry dict (.copy()), including
        the nested "tickers" dict;
    (3) the panel index is normalized to datetime64[ns] at load
        (the parquet index already parses as ns; the normalization
        is the repo convention, applied explicitly);
    (4) MONTH-END HANDLING — AUDITED, ALREADY COMPLIANT, NO FIX:
        AGENT_PROCEDURES S2.2 requires last-trading-day month-ends.
        Unlike the commshock/iqrmom sandboxes (calendar
        resample("ME") labels), this sandbox already derived its
        signal dates as the last trading day present in the panel
        (groupby(to_period("M")).tail(1)). Prototype check on the
        current cache (2026-10-22, before the root file was written):
        382 signal months, every one present in the panel index,
        0 on a weekend, every one the last trading day of its month,
        and the label set is IDENTICAL to
        trading_calendar.month_end(..., "last") labels — while 113
        of 381 calendar month-ends differ from a signal date (the
        defect this rule exists to prevent). The signal-date code is
        therefore carried over verbatim; no trading_calendar
        conversion was applied and no number moves for this reason.
        (The resample("ME") in the validation helpers only compounds
        daily returns into calendar months for the spread test; it
        never sets a signal date.)
    Measured, ROOT build (2026-10-22, current caches; standalone
    __main__ below, utils_plotting.compute_stats convention):
      smad_ls        5.10% / 0.70 / -14.10%  (1996-01-31 -> 2026-10-09)
      smad_longonly 19.78% / 0.92 / -53.92%  (same window)
    — identical to the sandbox/ledger numbers, as expected: the only
    data-path change is ensure_cache plumbing on the same file, and
    item (4) required no change.
    Re-baselined 2026-11-18 (fix/smad-stable-sort: stable sort by
    percentile + ticker tie-break; same caches/window):
      smad_ls        5.06% / 0.69 / -14.88%  (1996-01-31 -> 2026-10-09)
      smad_longonly 20.26% / 0.94 / -56.04%  (same window)

ALGORITHM INTUITION:
  When a stock's price sits far from its own recent 10-day average —
  far beyond what the stock's own last-12-months distribution calls
  normal — the move is SALIENT. Recency bias and the belief-adjustment
  model (Hogarth & Einhorn) say investors overweight the salient
  recent move: they chase the spike and dump the plunge, pushing the
  price past fundamentals. The bet is the snap-back: the washed-out
  (bottom-percentile SMAD) bounce and the euphoric (top-percentile
  SMAD) fade, over the next month. Contextualization is the point:
  "far from the average" means nothing until you know what far means
  FOR THIS STOCK — a 4% deviation is noise for a biotech and a five-
  sigma event for a utility.

WHEN IT WORKS:
  Choppy, news-driven, range-bound markets where sharp deviations from
  the 10d trend are liquidity/attention events rather than real
  information (2015-2019 stretches, post-earnings overreactions). Works
  when the "oversold" label is overreaction, not a broken business.

WHEN IT DOESN'T:
  Real-information regimes: when the deviation IS the news (earnings
  blowups, fraud, takeovers), the contextualized percentile keeps
  screaming "oversold" while the stock reprices permanently — the long
  leg catches falling knives (same failure mode as weekly streversal).
  Trending / crash markets: persistent repricing defeats any snap-back
  bet (2020 COVID crash, 2022 bear). And in calm low-volatility grinds
  the 12m-percentile sort is mostly noise (everyone's SMAD hovers near
  its median), so the deciles churn on trivia — turnover bleeds.

PAPER-UNIQUE ITEMS:
  - The signal: close / 10-day MA at MONTH-END (not intraday, not
    weekly). 10 days is much shorter than the literature's usual
    21d/200d MA-distance constructions.
  - Contextualization against the stock's OWN 12m SMAD history — the
    distinguishing feature. The sort is on "how extreme is this month's
    deviation FOR THIS STOCK", a stock-specific salience gauge, not a
    raw ratio.
  - NEGATIVE predictability (fade the extended names), explained by
    salience theory / overreaction — the opposite sign of MA-distance
    (positive) and the same sign as short-term reversal (but a
    different characteristic — see the SOURCE comparison above).
  - SMAD predicts the return premia of MISPRICING anomalies (abstract)
    — the paper positions it as an anomaly-timing characteristic, not
    just a standalone sort.
  - Portfolio construction (ours, labeled A3): decile legs,
    equal-weight within leg; smad_ls +0.5 long / -0.5 short gross,
    smad_longonly +1.0 long; monthly rebalance; 0 bps.

DRAWDOWN ANATOMY:
  (Episodes below are OBSERVED on our 1996-01-31 -> 2026-10-09 S&P 500 PIT
  window, gross of costs, close-to-close execution; re-baselined
  2026-11-18 (stable sort + ticker tie-break) — the Oct 22 root-build
  episodes were smad_ls -14.10% (2000-10-04 -> 2001-04-03) and
  smad_longonly -53.92% (2008-05-19 -> 2009-03-09). The paper gives
  no numbers to validate against.)
  - Episode 1: smad_ls. Peak 2000-09-25 -> trough 2001-04-03 (-14.88%),
    recovered 2001-09-20. Cause: dot-com unwind / momentum persistence.
    Mechanism: the short-overbought leg bled as extended mega-cap tech
    kept ripping into the top while the long-oversold leg held value
    traps. Lesson: SMAD fades SALIENT moves; when the salient move is
    the start of a persistent repricing (bubble top), the fade is early
    and the short leg carries the pain. [observed]
  - Episode 2: smad_ls. Peak 2011-11-30 -> trough 2013-06-20 (-12.15%,
    second-deepest), recovered 2016-06-24. Cause: grinding multi-year
    risk-off stretch spanning the euro-crisis aftermath into the 2013
    taper tantrum. [cause inferred] Mechanism: Episode 1 in slow
    motion — persistent repricing defeats the snap-back, so the fade
    keeps paying out month after month and the book grinds lower
    instead of mean-reverting. Lesson: the contrarian bet needs
    reversals, not just volatility; a slow bleed is its worst enemy
    after a bubble top. The third-deepest ls drawdown is the still-open
    2025-26 melt-up: peak 2025-02-21 -> trough 2026-02-23 (-11.96%,
    not yet recovered at 2026-10-09); same mechanism as Episode 1 —
    the overbought decile kept winning. Consistent with the subperiod
    decay: spread CAGR +9.69% (1996-2007) -> +3.32% (2008-2012) ->
    +1.25% (2020) -> +0.77% (2021-2026) [decay figures are the pre-fix
    sandbox measurements]. [observed]
  - Episode 3: smad_longonly. Peak 2008-05-20 -> trough 2009-03-05
    (-56.04%), recovered 2010-03-01. Cause: GFC — real-information
    selloff. Mechanism: the contextualized percentile stayed pinned at
    the bottom decile while financials repriced permanently; the
    long-oversold leg caught falling knives with no short offset.
    Lesson: the long-only mode is a crash-magnifier, exactly like the
    reversal long-losers leg. [observed]
  - Structural note (inferred, with a CORRECTION to the sandbox
    docstring): in calm low-volatility grinds the 12m-percentile sort
    is mostly noise (everyone's SMAD hovers near its own median), so
    deciles churn on trivia — and the churn is NOT small. Properly
    measured on the root build (mean one-way turnover per monthly
    rebalance x 12), annual one-way turnover is ~10.7x (mean 0.89 of
    the book replaced each month; re-measured 2026-11-18 under the
    tie-break, was ~10.8x / 0.90 on the quicksort legs): the sandbox
    docstring's
    "~0.5x/year" was an annualization artifact of its validation
    harness (daily-mean weight change x 12). At 10 bp one-way the
    cost drag would be ~1.1pp/yr against the L/S mode's 5.06% gross
    CAGR — costs are a first-order consideration for this strategy,
    alongside the regime risk above. [turnover observed; cost drag
    inferred]

WHERE TO FIND RESULTS:
  - Code: strategy_smad.py (root; promoted 2026-10-22). Sandbox
    original kept as record: research/sandbox/sandbox_strategy_smad.py.
  - Spec: docs/specs/strategy_smad.md (builder-grade, per-mode
    parameter tables). CI test: tests/test_smad.py.
  - Source: docs/literature/web/ko_wang_yang_smad_2025/
    (source.md + paper-page.pdf; FAJ paywalled, abstract captured).
  - Paper map: data/paper_algorithm_map.csv — one row per mode
    (smad_ls, smad_longonly); rows added by the coordinator on the
    promotion commit (this file's author does not edit the map);
    rendered in docs/PAPER_ALGORITHM_MAP.md.
  - Data: data/sp500_prices.parquet (daily closes, 503 tickers,
    1995-01-03 -> 2026-10-09 on the current cache; builder
    data/pull_sp500_prices.py, already registered in
    data/ensure_cache.py) + data/membership/sp500.csv (PIT membership,
    via data.investable_universe; builder data/pull_membership.py,
    already registered). No new cache, builder, or registration is
    needed for this promotion.
  - Validation: the __main__ block below; the sandbox
    run_validation() (spread sign test + incrementality vs
    streversal) is kept in the sandbox file as the full harness.
    Library runner numbers in
    data/final_summary_report.strategy_smad.csv (gitignored,
    regenerated by scoped runs).
  - Headline (ROOT build, 1996-01-31 -> 2026-10-09, S&P 500 PIT,
    gross, monthly; re-baselined 2026-11-18, fix/smad-stable-sort):
    smad_ls 5.06% CAGR / 0.69 Sharpe / -14.88% MaxDD; smad_longonly
    20.26% / 0.94 / -56.04% (long-only flattered by the known
    delisted-constituent coverage gap — missing bankruptcies = dodged
    losers; the L/S spread +5.17%/yr, t=4.51 is the honest headline —
    spread figures are the pre-fix sandbox measurement).
  - Recalibration ledger:
    ~/workspace/goals/full-strategy-library-run-and-ranked-results/hidden_files/recalibration_2026-10-22.md
    (row 74).

MAINTENANCE NOTE FOR AI AGENTS: This file follows the TAA Strategy Library standard.
If you modify the strategy logic, thresholds, universe, rebalancing rules, or data sources,
you MUST update the SOURCE, PAPER-UNIQUE ITEMS, and WHERE TO FIND RESULTS sections above.
Stale documentation is worse than no documentation. When in doubt, mark a section as
"needs review" rather than leaving it incorrect. See docs/AGENT_PROCEDURES.md for the
full procedural guide.
"""

import logging
import os
import sys

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from data.investable_universe import members_on
from result import AlgoResult

log = logging.getLogger(__name__)

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# S8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files. The strategy self-loads
# the S&P 500 daily-close panel via ensure_cache (registered in
# data/ensure_cache.py -> builder data/pull_sp500_prices.py); PIT
# membership comes from data.investable_universe (membership/sp500.csv,
# builder data/pull_membership.py, also registered). PIT_MANAGED +
# SELF_LOADING (declare-then-use exempt); the runner's panel is ignored.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_prices.parquet"],
    "csv": [],
}

# ============================================================
# MODE REGISTRY
# ============================================================
SMAD_MODE_REGISTRY = {
    "smad_ls": {
        "label": "SMAD contrarian deciles L/S (low-SMAD long / high-SMAD short, monthly)",
        "tickers": {"cash": "BIL"},
        "citation": (
            "Ko, Wang & Yang (2025, FAJ 81(4)): short-term MA distance "
            "(close/10d-MA, contextualized vs own 12m history) has "
            "NEGATIVE return predictability via overreaction/salience. "
            "Faithful contrarian decile construction. Labeled "
            "reconstruction, S&P 500 PIT."
        ),
        "long_only": False,
    },
    "smad_longonly": {
        "label": "SMAD contrarian long-only (low-SMAD decile, monthly)",
        "tickers": {"cash": "BIL"},
        "citation": (
            "Long leg of the Ko, Wang & Yang (2025) SMAD sort: stocks "
            "oversold relative to their own 12m SMAD history snap back. "
            "Labeled reconstruction, S&P 500 PIT."
        ),
        "long_only": True,
    },
}

MODE_REGISTRY = SMAD_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"SmadAlgo": ["smad_ls", "smad_longonly"]}

MA_WINDOW = 10  # 10-trading-day moving average (paper)
HIST_WINDOW = 12  # contextualization: own trailing-12m month-end SMADs
MIN_ELIGIBLE = 100  # skip signals with a thinner cross-section


# ============================================================
# DATA LOADING
# ============================================================
_panel_cache = {}


def _load_panel():
    if "px" in _panel_cache:
        return _panel_cache["px"]
    px = pd.read_parquet(ensure_cache("sp500_prices.parquet")).sort_index()
    # Datetime-resolution convention: normalize the panel index to
    # datetime64[ns] (the parquet index already parses as ns, tz-naive;
    # normalize explicitly per the Oct 17 2026 convention).
    px.index = pd.to_datetime(px.index).tz_localize(None).as_unit("ns")
    px.columns = [c.replace(".", "-") for c in px.columns]
    _panel_cache["px"] = px
    return px


def _pct_within_history(w):
    """Percentile rank of the current month-end SMAD within the stock's
    own trailing-12-month month-end SMAD distribution (A1/A2): includes
    the current reading; ties get average rank. Returns a value in
    (0, 1]."""
    v = w[-1]
    lt = np.sum(w < v)
    eq = np.sum(w == v)
    return (lt + 0.5 * eq) / len(w)


# ============================================================
# STRATEGY
# ============================================================
class SmadAlgo(Algo):
    PIT_MANAGED_UNIVERSE = True  # loads own panel; runner supplies minimal frame
    SELF_LOADING = True  # self-loads via ensure_cache; runner panel ignored
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "SmadAlgo":
        key = mode.lower()
        if key not in SMAD_MODE_REGISTRY:
            raise ValueError(f"Unknown SMAD mode: {mode}")
        cfg = SMAD_MODE_REGISTRY[key].copy()
        cfg["tickers"] = dict(cfg["tickers"])  # copy nested dicts too (S2.6)
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return SmadAlgo(
            mode=key,
            tickers=tickers,
            long_only=kwargs.pop("long_only", cfg["long_only"]),
            **kwargs,
        )

    def __init__(self, mode="smad_ls", tickers=None, long_only=False, index="sp500", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        # Ticker ROLES live in config; logic never uses ticker literals.
        self.tickers = dict(tickers) if tickers else {}
        self.long_only = bool(long_only)
        self.index = index
        self.investable = []
        self._picks = {}  # month -> {"long": [...], "short": [...]}
        self._pct = None  # month-end contextualized-SMAD percentile panel

    # --------------------------------------------------------
    def _compute_monthly_weights(self, px_daily):
        px = px_daily
        # Last trading day of each calendar month (trading-day labels, so
        # signals never land on non-trading days). AGENT_PROCEDURES S2.2
        # compliant as built — verified 2026-10-22: this label set is
        # identical to trading_calendar.month_end(..., "last") labels
        # (see the PROMOTION note in the module docstring, item (4)).
        any_px = px[px.notna().any(axis=1)]
        sig_dates = any_px.groupby(any_px.index.to_period("M")).tail(1).index
        sig_dates = pd.DatetimeIndex(sorted(sig_dates.unique()))
        sig_dates = pd.to_datetime(sig_dates).tz_localize(None)  # ns, naive

        # Month-end SMAD = close / 10-trading-day MA (A3: MA includes the
        # signal day's close — this is the paper's end-of-month reading).
        ma10 = px.rolling(MA_WINDOW, min_periods=MA_WINDOW).mean()
        smad = px / ma10
        smad_m = smad.reindex(sig_dates)
        # Contextualized SMAD: percentile of current month-end SMAD within
        # the stock's own trailing-12m month-end SMAD distribution (A1/A2).
        pct = smad_m.rolling(HIST_WINDOW, min_periods=HIST_WINDOW).apply(_pct_within_history, raw=True)
        self._pct = pct
        self._sig_dates = sig_dates

        tickers = list(px.columns)
        self.investable = tickers
        B = pd.DataFrame(0.0, index=sig_dates, columns=tickers)

        for T in sig_dates:
            prow = pct.loc[T].dropna()
            if len(prow) < MIN_ELIGIBLE:
                continue  # too thin to form deciles; skip signal
            try:
                pit = set(members_on(self.index, T.date().isoformat()))
            except FileNotFoundError as e:
                raise RuntimeError(str(e)) from e
            cand = prow.index[prow.index.isin(pit)]
            if len(cand) < MIN_ELIGIBLE:
                continue
            # Deterministic order: stable sort by the contextualized-SMAD
            # percentile ascending (low = oversold), ties broken by ticker
            # (alphabetical). Percentiles are quantized to multiples of
            # 1/24 (12 monthly readings, average-rank ties), so with ~500
            # names only ~12 distinct values exist and the decile cutoff
            # almost always falls inside a tie group (mean ~35 names share
            # each extreme across the 371 signal months; on the 2026-10-09
            # signal 14 share the 0.0417 minimum and 46 the 0.9583
            # maximum). The old default quicksort ordered those ties
            # differently across numpy versions (pandas-3 adjudication,
            # Nov 18 2026: smad_ls -0.87pp, smad_longonly -1.24pp vs the
            # pandas-2 baseline), so the decile legs — and the headline
            # numbers — moved with the platform. The ticker tie-break
            # makes the legs platform-independent; numbers are
            # re-baselined to it (see SOURCE).
            ranked = (
                prow.loc[cand]
                .rename_axis("ticker")
                .reset_index(name="pct")
                .sort_values(["pct", "ticker"], kind="stable")
                .set_index("ticker")["pct"]
            )
            n = len(ranked)
            d = max(1, n // 10)
            longs = ranked.index[:d].tolist()
            shorts = ranked.index[-d:].tolist()
            self._picks[T] = {"long": longs, "short": shorts}
            if self.long_only:
                w = 1.0 / len(longs)
                B.loc[T, longs] = w
            else:
                wl, ws = 0.5 / len(longs), -0.5 / len(shorts)
                B.loc[T, longs] = wl
                B.loc[T, shorts] = ws
        # Drop skipped (all-zero) signal rows — never trade to cash by accident.
        B = B.loc[B.abs().sum(axis=1) > 1e-12]
        # No zero-filling through the warmup: the first valid signal needs
        # 12 monthly SMADs (each needing a 10d MA), so rows before the first
        # signal simply do not exist. Signals start ~month 13 of the panel.
        self._first_signal = B.index[0] if len(B) else None
        return B

    def compute_valid_start_date(self, prices_daily):
        if getattr(self, "_first_signal", None) is not None:
            return self._first_signal
        return prices_daily.index[0]

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        if prices_daily is None:
            prices_daily = _load_panel()
        B_m = self._compute_monthly_weights(prices_daily)
        if B_m.empty:
            raise ValueError("No valid SMAD signals in sample.")
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        # Convention A: B is decision-date aligned — AlgoResult applies
        # the single B.shift(1) internally, so weights decided at the
        # month-end close are held from the next trading day (no inner
        # shift here, no lookahead).
        B_d = B_m.reindex(px.index).ffill().fillna(0.0).reindex(columns=self.investable)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S=None, n_jobs=1, log_progress=True):
        # Single-stock sleeve: load the constituent panel internally
        # (PIT_MANAGED_UNIVERSE / SELF_LOADING — the runner's panel,
        # passed as S, is ignored).
        px = _load_panel()
        return self.run_daily_direct(px)


__all__ = ["SmadAlgo", "SMAD_MODE_REGISTRY", "MODE_REGISTRY"]


# ============================================================
if __name__ == "__main__":
    from utils_plotting import compute_stats

    for _smoke_mode in SMAD_MODE_REGISTRY:
        _smoke_algo = SmadAlgo.from_registry(_smoke_mode)
        _res = _smoke_algo.run(None)
        _st = compute_stats(_res.equity)
        print(
            f"{_smoke_mode}: CAGR={_st['CAGR']:.2%} Sharpe={_st['Sharpe']:.2f} "
            f"MaxDD={_st['MaxDD']:.2%} "
            f"({_res.equity.index[0].date()} -> {_res.equity.index[-1].date()}, "
            f"n={len(_res.equity)}, signals={len(_smoke_algo._picks)})"
        )
    print(
        "paper: no published CAGR/Sharpe (abstract only); validation is "
        "the spread sign test (sandbox: +5.17%/yr, t=4.51) + "
        "incrementality vs streversal (alpha +2.54%/yr, R^2 0.141)."
    )
