#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Replication: Margaréta Pauchlyová (Quant Analyst, Quantpedia),
    "Refining ETF Asset Momentum Strategy" (Dec 2024).
    https://quantpedia.com/refining-etf-asset-momentum-strategy/
  - Status: RULE REPLICATION of the blog post's final "long-short
    selective hedge" strategy (Table 10 / Figure 10). The post is not a
    peer-reviewed paper; it is a practitioner study by Quantpedia staff,
    built on their earlier pieces (Du & Vojtko 2023 on asset ETF
    momentum; Vojtko & Pauchlyová 2024 on intra-market correlation;
    Beluská & Vojtko 2024 on ETF sector momentum selective shorting).
  - What we implemented:
    Universe: 13 ETFs — SPY, IWM, EFA, EEM, IYR, QQQ (stocks); LQD, IEF,
    TIP (bonds); GLD, USO, DBC (commodities); FXE (currency).
    1. Momentum score per ETF = average of the 3-, 6-, 9-, 12-month
       total returns, measured on month-end closes.
    2. Long leg: top 4 ETFs by score, equal weight (25% each, 100% gross
       long). Always on; no correlation filter on the long leg.
    3. Short leg: single worst ETF by score, 30% weight, ONLY while the
       correlation filter fires: mean 20-day pairwise correlation of
       daily returns across the 13 ETFs > mean 250-day pairwise
       correlation. When the filter is off: no short position; the 30%
       sits in cash earning 0%.
    4. Monthly rebalance; month-end signals, T+1 (next-close) execution.
    5. Costs: 0.1% per trade on full turnover (longs + short); 1%/yr
       short-borrow cost on the short leg, pro-rated daily. Both are OUR
       assumptions — the post says only that it accounts for shorting
       costs, without stating a rate.
  - Our deviations / choices:
    (a) A1 momentum-averaging: the post says both "the average of the
        3, 6, 9, and 12-month momentum periods" and, in the final-strategy
        paragraph, "based on the average of 3, 6, 9, and 12-month
        momentum rankings". We averaged the RETURNS, then ranked once.
        Averaging ranks first would be a different (untested) variant.
    (b) A2 warmup: the post's dataset starts 2006-04-10 (USO inception)
        and reports results from 2006-04, so they must have had pre-2006
        warmup data (or simply started reporting at inception). Our panel
        has no pre-2006-04 data for USO/DBC/FXE-era tickers, and the
        12-month momentum + 250-day correlation need ~1 year of history,
        so we require all 13 ETFs to have a valid score AND both
        correlation windows before the first signal: live from 2007-04-30.
        Our "paper window" comparison therefore covers 2007-04 ->
        2023-02, not 2006-04 -> 2023-02 — an 11-month shorter window
        that skips the early-2007 regime.
    (c) A3 correlation inputs: "correlations among ETFs" — we use daily
        simple returns (close/close - 1) of the 13 ETFs, mean of the 78
        off-diagonal pairwise correlations, min_periods = 90% of each
        window, pairwise-complete. The post phrases the filter as "the
        ratio of 20-day to 250-day correlations"; ratio > 1 is identical
        to our mean20 > mean250 test.
    (d) A4 execution: the post does not state T+0 vs T+1; we use T+1
        next-close execution per the library month-end convention (more
        conservative than T+0).
    (e) A5 borrow cost 1%/yr and 0.1%/trade are stated assumptions, not
        from the post.
    (f) A6 data: US market holidays are NaN rows in data/taa_prices.csv;
        we forward-fill the panel at load so daily returns accrue the
        true multi-day move on the next trading day (equivalent to the
        old pct_change pad default, but explicit and future-proof;
        fill_method=None would silently DROP holiday-weekend moves).
  - Validation: Quantpedia Table 10 (final strategy, 30% short leg,
    2006-04 -> 2023-02): CAR 9.36%, vol 14.25%, MaxDD -27.37%,
    Sharpe 0.66. Our post-fix numbers: see WHERE TO FIND RESULTS
    (paper-window slice 9.52% / 0.65 / -32.59% — CAGR +0.16pp and
    Sharpe -0.01 vs the paper; verdict VALIDATED with documented gaps).
  - DOUBLE-LAG FIX (recalibration Batch D1a, commit 69594a9,
    2026-10-22 — landed in the sandbox BEFORE this promotion, at
    Maulin's direction that qpetfmom promote only after the fix): the
    original exec mapping stamped month-end weights on the NEXT
    trading day (idx[j0 + 1]) and then applied Bd.shift(1) — T+2 in
    effect, contradicting the stated T+1 execution. Fixed: weights
    are stamped at the signal close idx[j0]; the single Bd.shift(1)
    is the only lag. Before -> after (standalone, CAGR / Sharpe /
    MaxDD): hedge full 9.46%/0.66/-33.62% -> 9.78%/0.68/-32.59%;
    hedge paper-window 8.99%/0.62/-33.62% -> 9.52%/0.65/-32.59%
    (paper 9.36%/0.66/-27.37% — the Sharpe gap is now 0.01);
    longonly full 8.96%/0.66/-37.53% -> 9.73%/0.71/-37.57%;
    longonly paper-window 7.54%/0.57 -> 8.40%/0.62. Verdict unchanged:
    VALIDATED with documented gaps; the hedge-vs-longonly edge on the
    paper window is +1.12pp CAGR (was +1.45pp pre-fix). A targeted
    timing assert (2026-10-22) PASSes: on changed signals the new
    weights first appear in the executed frame on the first trading
    day after the signal close.
  - PROMOTION (2026-10-22, at Maulin's direction): promoted from
    research/sandbox/sandbox_strategy_qpetfmom.py to this root file
    (sandbox file kept as record). Promotion changes are plumbing
    only — no rule changes:
    (1) data loads from data/taa_prices.csv via ensure_cache
        (already registered in data/ensure_cache.py ->
        data/pull_taa_prices.py; no new cache or builder needed);
        SELF_LOADING + DATA_SOURCES declared;
    (2) per-mode "tickers" dicts added (universe role);
        from_registry copies the registry entry (.copy(), incl. the
        nested tickers dict);
    (3) panel index normalized to datetime64[ns] at load;
    (4) MONTH-END LABELS (AGENT_PROCEDURES SS2.2): the sandbox built
        month-end bars with panel.resample("ME").last() — CALENDAR
        month-end labels (e.g. 2008-08-31, a Sunday; the final label
        was even 2026-10-31, past the panel end) — and resolved them
        back to trading days via searchsorted in the exec mapping.
        The root file uses trading_calendar.month_end(panel, "last"):
        identical VALUES, labels on the last trading day present in
        each month, so signal dates are trading days by construction.
        Equivalence verified 2026-10-22: sandbox and root equities
        are exactly identical on current data (max abs diff 0.0;
        signal values and correlation series identical, only the
        labels moved — the searchsorted mapping landed on the same
        trading days the helper now labels directly);
    (5) RUNNER ENCODING (both modes): the library runner recomputes
        returns as (B.shift(1) * (X - 1)).sum(axis=1) and has no
        per-day cost term, so returning the real B/X would print the
        GROSS numbers in the runner and hide the modelled costs
        (0.89pp/yr of CAGR for the hedge mode, 0.53pp/yr long-only —
        turnover 0.1%/trade plus, for the hedge, 1%/yr borrow on the
        short). Both modes therefore return a synthetic single-column
        B/X (B = 1.0, X = 1 + net daily return) whose
        runner-recomputed returns reproduce the standalone NET equity
        from day 2 onward (the level differs by the first day's
        ~0.1% entry-turnover cost, which the runner's shift drops)
        (techrot_10bp precedent in this library). The real per-name
        DECISION weights (Convention A, unshifted) are in
        res.weights; runner tax stats are computed on the synthetic
        B and are therefore not meaningful for either mode.
    (6) RUNNER STATS CONVENTION (verified 2026-10-22): the scoped
        runner (data/final_summary_report.strategy_qpetfmom.csv)
        prints qpetfmom_hedge 10.15% CAGR / 0.66 Sharpe and
        qpetfmom_longonly 10.10% / 0.70, vs the standalone net
        figures (9.78% / 0.68 and 9.73% / 0.71), from the SAME net
        equity — MaxDD is identical (-32.59% / -37.57%). The gap is
        purely the stats convention: run_all_strategies.py delegates
        to utils_plotting.compute_stats, which annualizes CAGR over
        calendar years ((last - first).days / 365.25) and sets
        Sharpe = CAGR / vol, whereas the standalone __main__ / test
        stats annualize CAGR over trading days (n / 252) and set
        Sharpe = mean(daily returns) / std(daily returns) x
        sqrt(252). The runner-encoded CAGR is therefore identical
        to standalone only under the standalone stats convention
        (identical equity and MaxDD); the runner's printed CAGR
        differs by the calendar-annualization convention above.

ALGORITHM INTUITION:
  Cross-asset momentum works (winners keep winning across stocks, bonds,
  commodities, FX), but shorting losers unconditionally is a bad trade:
  the post shows the short leg consistently underperforms even the
  benchmark, so a naive long-short momentum book destroys value. The
  correlation filter is the timing device: when short-term (20-day)
  cross-asset correlation exceeds long-term (250-day), assets are
  moving together in a trend — winners and losers are cleanly
  separated, so shorting the single worst ETF pays. When short-term
  correlation is lower, losers are prone to violent snap-backs
  (short squeezes, mean reversion), so the strategy simply does not
  short and holds the cash at 0%. The long leg needs no filter:
  top-tercile momentum is stable on its own. The 30% (not 100%) short
  weight turns the short leg from a return engine into a cheap hedge —
  enough to cushion drawdowns in stress regimes, small enough that a
  short squeeze can't sink the book.

WHEN IT WORKS:
  Trending, high-dispersion regimes where cross-asset correlations spike
  and losers keep losing (2008-style risk-off, 2022-style rate shock):
  the filter fires, the short leg hedges the drawdown, and the long leg
  rotates into the assets holding up. Also works in sustained
  single-asset trends (equity bull markets), where the long leg rides
  the top-4 momentum names. Measured: calendar-2008 the hedge made
  +3.9% while the long-only twin lost -8.7%; calendar-2022 both were
  roughly flat (-0.3% hedge) through the rate shock.

WHEN IT DOESN'T:
  Low-correlation, choppy markets where winners rotate weekly: the
  filter stays off, so it degrades to long-only momentum — fine, but no
  hedge benefit. V-shaped reversals are the danger: if the filter fires
  late into a trend's end, the short is opened just as the worst ETF
  snaps back (the post's Figure 7 / Table 7: shorting when 20d < 250d
  is abysmal; our filter avoids it, but the boundary is noisy).
  Secular bond bull markets also cap the upside: 4 equal-weighted
  longs dilute concentration in the single best asset. The modern
  failure mode is shallow-but-long: the 2022-06 -> 2023-03 drawdown
  was only -19.6% but took until 2025-09 to recover.

PAPER-UNIQUE ITEMS:
  - The selective short: correlation filter gates the short leg only,
    never the long leg (unlike regime filters that gate the whole book).
  - Mean 20-day vs 250-day pairwise correlation across a 13-ETF
    multi-asset universe as the short-timing signal (not a VIX or
    trend signal).
  - Fixed 30% short weight: the "sweet spot" from their 5%-50% weight
    sweep — reduced short exposure as a hedge, not a return driver.
  - Top-4 long (top tercile of 13) + single worst-ETF short, both ranked
    by the same 3/6/9/12-month composite score.

DRAWDOWN ANATOMY (all OBSERVED on the promoted root run, measured
2026-10-22, headline mode qpetfmom_hedge unless noted):
  - Episode 1: 2008-07-14 -> 2008-11-04, -32.59% (the strategy MaxDD);
    recovery 2010-03-10. Cause: GFC grinding bear. Mechanism: the
    correlation filter was OFF for the 2008-06/07/08 signals (month-end
    corr20 0.02-0.09 vs corr250 0.11-0.13), so the July->September leg
    bled unhedged as a long-only book; the filter switched on at the
    2008-09-30 signal (corr20 0.18 > corr250 0.14, rising to 0.30-0.35
    vs 0.22-0.26 through Oct-Dec) and the short then cushioned the
    rest — calendar-2008 finished +3.9% hedged vs -8.7% long-only.
    The long-only twin's same episode: -37.57% (trough 2008-10-27,
    recovery 2010-04-14) — the hedge was worth ~5.0pp of depth.
    Lesson: the filter reacts to correlation AFTER stress arrives;
    it cannot pre-position.
  - Episode 2: 2018-10-03 -> 2020-04-03, -25.20%; recovery 2020-04-27.
    Cause: Q4-2018 selloff and the COVID crash read as one
    peak-to-trough episode (the Oct-2018 peak was never regained in
    between). Mechanism: monthly momentum + a correlation gate that
    needs stress to print before it hedges — both legs of the
    two-year span were ridden mostly long. The recovery, once the
    trough passed, was fast (24 days) as the book rotated into the
    rebound leaders. Long-only twin: -24.90% (trough 2020-03-19) —
    here the hedge added nothing; the short's timing missed COVID.
  - Episode 3: 2022-06-08 -> 2023-03-15, -19.60%; recovery only
    2025-09-03. Cause: rate-shock grind / whipsaw. Mechanism: the
    book rode the commodity-energy spike into mid-2022, then the
    3/6/9/12-month composite kept crediting fading leaders through
    the normalization; calendar-2022 was ~flat (-0.3%) but the
    peak-to-trough path was deep and the climb back took ~2.5 years.
    Lesson: shallow-but-long is the modern failure mode.
  - Reported by source: MaxDD -27.37% over 2006-04 -> 2023-02 for the
    30% short-leg strategy (Table 10). [reported by source] Our
    paper-window MaxDD is deeper (-32.59%): part is structural — the
    paper's window starts 2006-04, so its book had ~13 months of
    pre-crash build-up softening the reported peak-to-trough; ours
    starts 2007-04-30 — and part is our stated costs (0.89pp/yr
    all-in drag on the hedge) and T+1 execution.

WHERE TO FIND RESULTS:
  - Code: strategy_qpetfmom.py (root; promoted 2026-10-22). Sandbox
    original kept as record: research/sandbox/sandbox_strategy_qpetfmom.py
    (with the Batch D1a double-lag fix, commit 69594a9).
  - Spec: docs/specs/strategy_qpetfmom.md (builder-grade, per-mode
    parameter tables). CI test: tests/test_qpetfmom.py.
  - Source: Quantpedia article (URL in SOURCE; practitioner web
    source, no PDF in docs/literature/).
  - Paper map: data/paper_algorithm_map.csv — one row per mode
    (qpetfmom_hedge, qpetfmom_longonly); rows added by the coordinator
    on the promotion commit (this file's author does not edit the map).
  - Data: data/taa_prices.csv (daily, adjusted closes; the 13-ETF
    universe columns; panel on disk spans 1980-01-02 -> 2026-10-22,
    the universe is jointly valid from 2006-04-10, USO inception =
    paper window start). Loaded via ensure_cache("taa_prices.csv"),
    already registered in data/ensure_cache.py ->
    data/pull_taa_prices.py. No new cache or builder needed.
  - Validation: the __main__ block below; library runner numbers in
    data/final_summary_report.strategy_qpetfmom.csv (gitignored,
    regenerated by scoped runs; runner figures are the NET series
    via the PROMOTION note (5) encoding).
  - Measured, ROOT file (repo adjusted closes, T+1, 0.1%/trade +
    1%/yr short borrow, live 2007-04-30 -> 2026-10-22, n=5084d,
    235 signals; standalone run 2026-10-22):
      qpetfmom_hedge full:      CAGR 9.78% / vol 15.46% / Sharpe 0.68
                                / MaxDD -32.59%; short on 105/235
                                signals (44.7%).
      qpetfmom_hedge paper-window slice (2007-04-30 -> 2023-02-28):
                                CAGR 9.52% / vol 15.84% / Sharpe 0.65
                                / MaxDD -32.59%.
      qpetfmom_longonly full:   CAGR 9.73% / vol 14.52% / Sharpe 0.71
                                / MaxDD -37.57%.
      qpetfmom_longonly paper-window slice:
                                CAGR 8.40% / vol 14.73% / Sharpe 0.62
                                / MaxDD -37.57%.
    vs paper (2006-04 -> 2023-02): CAR 9.36% / vol 14.25% /
    Sharpe 0.66 / MaxDD -27.37%. VERDICT: VALIDATED with documented
    gaps. Paper-window CAGR within +0.16pp, Sharpe within 0.01 —
    both essentially on target; vol runs ~1.6pp hotter and MaxDD
    ~5.2pp deeper. The directional claims all replicate: hedge beats
    long-only (+1.12pp CAGR, +0.03 Sharpe on the paper window), the
    filter fires selectively (44.7% of months), and the 20d/250d
    correlation gap visibly widens in stress (month-end corr20
    0.30-0.35 vs corr250 0.22-0.26 in Oct-Dec 2008, from 0.02-0.09
    vs 0.11-0.13 in Jun-Aug). Remaining gaps are attributable to
    documented deviations A1-A5 — none are fudged; see DRAWDOWN
    ANATOMY for the 2008 episode. Cost accounting: gross-of-cost
    hedge CAGR would be 10.67% — the modelled costs + borrow drag
    0.89pp/yr (avg monthly turnover ~58%); long-only drag 0.53pp/yr.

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
from trading_calendar import month_end  # noqa: E402

HERE = REPO_ROOT
DATA_DIR = os.path.join(HERE, "data")

# Explicit data sources (declare-then-use): the strategy self-loads the
# 13-ETF universe columns of the repo price panel data/taa_prices.csv
# via ensure_cache (registered in data/ensure_cache.py -> builder
# data/pull_taa_prices.py). SELF_LOADING (declare-then-use exempt);
# the runner's panel is ignored.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

# Per-algorithm parameters — the single place to update rules.
UNIVERSE = ["SPY", "IWM", "EFA", "EEM", "IYR", "QQQ", "LQD", "IEF", "TIP", "GLD", "USO", "DBC", "FXE"]
MOM_PERIODS = (3, 6, 9, 12)  # composite momentum: mean of these TRs
LONG_N = 4  # top-4 long, equal weight
SHORT_W = 0.30  # single worst-ETF short weight (when filtered)
CORR_FAST = 20  # short-term correlation window (trading days)
CORR_SLOW = 250  # long-term correlation window (trading days)
BORROW_RATE = 0.01  # 1%/yr short-borrow cost on the short leg
COST = 0.001  # 0.1% per trade on turnover


def _load_panel() -> pd.DataFrame:
    """Daily closes for the 13-ETF universe from the repo price panel.

    US market holidays are NaN in the CSV; forward-fill them so daily
    returns accrue the true multi-day move on the next trading day
    (economically correct; avoids the deprecated pct_change pad default).
    """
    df = pd.read_csv(ensure_cache("taa_prices.csv"), usecols=["Date"] + UNIVERSE, parse_dates=["Date"])
    df = df.set_index("Date").sort_index()
    df = df[~df.index.duplicated(keep="first")]
    # Datetime-resolution convention: normalize the panel index to
    # datetime64[ns] (the CSV parses at mixed resolutions).
    df.index = pd.to_datetime(df.index).tz_localize(None).as_unit("ns")
    df = df[df.index.dayofweek < 5]
    return df[UNIVERSE].replace(0, np.nan).ffill()


def _momentum_scores(me: pd.DataFrame, j: int) -> pd.Series:
    """Composite score = mean of 3/6/9/12-month total returns at month-end j.

    me: month-end closes (positional). NaN if any lookback is missing.
    """
    if j - MOM_PERIODS[-1] < 0:
        return pd.Series(np.nan, index=me.columns)
    trx = pd.concat([me.iloc[j] / me.iloc[j - n] - 1.0 for n in MOM_PERIODS], axis=1)
    if trx.isna().any(axis=None):
        return pd.Series(np.nan, index=me.columns)
    return trx.mean(axis=1)


def _mean_pairwise_corr(rets: pd.DataFrame, window: int) -> float:
    """Mean off-diagonal pairwise correlation over the last `window` days."""
    sub = rets.iloc[-window:]
    c = sub.corr(min_periods=max(2, int(0.9 * window)))
    mask = np.triu(np.ones((len(c), len(c)), dtype=bool), k=1)
    vals = c.values[mask]
    vals = vals[np.isfinite(vals)]
    return float(vals.mean()) if len(vals) else np.nan


def _signals(panel: pd.DataFrame) -> pd.DataFrame:
    """Monthly target weights indexed by signal (month-end) date.

    Month-end bars use trading_calendar.month_end: the resample("ME")
    VALUES with labels on the last trading day present in each month
    (AGENT_PROCEDURES SS2.2 — never calendar month-end labels).
    """
    me = month_end(panel, "last")
    rets = panel.pct_change()
    idx = panel.index
    warm_days = CORR_SLOW + 5
    first_signal = idx[warm_days]

    rows = []
    sig_dates = []
    me_idx = me.index
    for k, t in enumerate(me_idx):
        if t < first_signal:
            continue
        score = _momentum_scores(me, k)
        if score.isna().any():
            continue  # not all 13 ETFs scorable yet (warmup)
        sub_rets = rets.loc[:t]
        if len(sub_rets) < CORR_SLOW + 1:
            continue
        c_fast = _mean_pairwise_corr(sub_rets, CORR_FAST)
        c_slow = _mean_pairwise_corr(sub_rets, CORR_SLOW)
        filt = np.isfinite(c_fast) and np.isfinite(c_slow) and c_fast > c_slow
        ranked = score.sort_values(ascending=False)
        longs = ranked.index[:LONG_N].tolist()
        w = {c: 0.0 for c in UNIVERSE}
        for c in longs:
            w[c] = 1.0 / LONG_N
        short_on = False
        if filt:
            worst = ranked.index[-1]
            # Worst ETF cannot be one of the longs by construction
            # (13 ETFs, 4 longs, 1 distinct short).
            w[worst] = -SHORT_W
            short_on = True
        rows.append((w, short_on, filt, c_fast, c_slow))
        sig_dates.append(t)

    W = pd.DataFrame([{c: r[0][c] for c in UNIVERSE} for r in rows], index=pd.DatetimeIndex(sig_dates))
    meta = pd.DataFrame(
        [{"short_on": r[1], "filter": r[2], "corr20": r[3], "corr250": r[4]} for r in rows],
        index=pd.DatetimeIndex(sig_dates),
    )
    return W, meta


# ============================================================
# QPETFMOM MODE REGISTRY (2 modes)
# ============================================================
QPETFMOM_MODE_REGISTRY = {
    "qpetfmom_hedge": {
        "label": "Quantpedia selective hedge: top-4 long + 30% short of "
        "worst ETF when 20d > 250d correlation (headline)",
        "tickers": {"universe": UNIVERSE},
        "short_leg": True,
        "citation": (
            "Pauchlyová (Quantpedia, Dec 2024): long 4 top ETFs by mean "
            "3/6/9/12-month momentum, equal weight; short 1 worst ETF at "
            "30% only when 20-day > 250-day mean pairwise correlation. "
            "Paper Table 10: CAR 9.36%, vol 14.25%, MaxDD -27.37%, "
            "Sharpe 0.66 (2006-04 -> 2023-02)."
        ),
    },
    "qpetfmom_longonly": {
        "label": "Quantpedia momentum long-only: top-4 ETFs, no short leg (comparison mode)",
        "tickers": {"universe": UNIVERSE},
        "short_leg": False,
        "citation": (
            "Same long leg as qpetfmom_hedge; short leg disabled. "
            "Quantpedia found the long leg effective on its own; this "
            "mode measures what the selective hedge adds."
        ),
    },
}

MODE_REGISTRY = QPETFMOM_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"Qpetfmom": ["qpetfmom_hedge", "qpetfmom_longonly"]}


@dataclass
class QpetfmomResults:
    B: pd.DataFrame  # runner-facing synthetic encoding (see run())
    X: pd.DataFrame  # 1 + net daily return, single "QPETFMOM" column
    equity: pd.Series  # standalone NET equity (costs + borrow modelled)
    meta: pd.DataFrame  # per-signal diagnostics (filter, correlations)
    # Real per-name decision weights (Convention A: decided at the
    # signal close, unshifted). The runner-facing B/X above encode the
    # NET return series because the runner cannot model the per-day
    # turnover/borrow costs; per-name attribution lives here.
    weights: pd.DataFrame = None


class Qpetfmom(Algo):
    """Quantpedia Dec-2024 ETF momentum with correlation-filtered selective
    short (Pauchlyová)."""

    # Self-loading: run() ignores the runner's panel and loads the
    # 13-ETF universe from data/taa_prices.csv via ensure_cache.
    SELF_LOADING = True

    def __init__(self, short_leg: bool = True, mode: str = "qpetfmom_hedge", **kwargs):
        super().__init__(min_history_days=CORR_SLOW + 10, **kwargs)
        self.short_leg = short_leg
        self.mode = mode
        _cfg = QPETFMOM_MODE_REGISTRY[mode].copy()
        _cfg["tickers"] = _cfg["tickers"].copy()
        self.config = _cfg

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Qpetfmom":
        key = mode if mode in QPETFMOM_MODE_REGISTRY else mode.lower()
        if key not in QPETFMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown qpetfmom mode: {mode}")
        cfg = QPETFMOM_MODE_REGISTRY[key].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        kwargs.pop("mode", None)
        return Qpetfmom(short_leg=cfg["short_leg"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> QpetfmomResults:
        panel = _load_panel()
        W, meta = _signals(panel)
        if not self.short_leg:
            # Comparison mode: drop the short leg entirely.
            W = W.clip(lower=0.0)
            meta = meta.copy()
            meta["short_on"] = False

        idx = panel.index
        # Convention A: the decision weights are stamped at the signal
        # close idx[j0] (the last trading close at-or-before month-end
        # m — with month_end() labels m IS that trading day); the
        # single Bd.shift(1) in the accounting below is the one lag,
        # so the new weights first earn the return from idx[j0] to
        # the next trading day (T+1). (Batch D1a double-lag fix,
        # commit 69594a9: the pre-fix mapping stamped idx[j0 + 1]
        # AND shifted — T+2.)
        exec_dates = []
        exec_w = []
        for m in W.index:
            j0 = idx.searchsorted(m, side="right") - 1
            if j0 + 1 >= len(idx):
                continue
            exec_dates.append(idx[j0])
            exec_w.append(W.loc[m])
        E = pd.DataFrame(exec_w, index=pd.DatetimeIndex(exec_dates))
        E = E[~E.index.duplicated(keep="last")]

        # Daily decision weights: hold last decided target until the
        # next one. No inner shift on Bd — it is decision-date aligned.
        Bd = E.reindex(idx, method="ffill").fillna(0.0)
        if (Bd.abs().sum(axis=1) > 1e-12).any():
            first = Bd[Bd.abs().sum(axis=1) > 1e-12].index.min()
            Bd = Bd.loc[first:]  # no zero-filling through warmup

        Xg = panel.pct_change().add(1.0).fillna(1.0).loc[Bd.index]
        # Weights set at close d apply to the return from d -> d+1.
        Be = Bd.shift(1).fillna(0.0)
        turnover = (Bd - Bd.shift(1).fillna(0.0)).abs().sum(axis=1)
        short_notional = (-Be.clip(upper=0.0)).sum(axis=1)
        borrow = short_notional * BORROW_RATE / 252.0
        port = (Be * (Xg - 1.0)).sum(axis=1) - turnover * COST - borrow
        port = port.fillna(0.0)
        equity = (1.0 + port).cumprod()

        # Runner-facing synthetic encoding (techrot_10bp precedent):
        # the library runner recomputes returns as
        # (B.shift(1) * (X - 1)).sum(axis=1) and has no per-day cost
        # term, so with the real B/X both modes would print the GROSS
        # numbers in the runner — hiding the modelled turnover cost
        # (both modes) and short borrow (hedge mode), ~0.89pp/yr of
        # CAGR for the hedge. Encode the exact NET daily return
        # series as a single synthetic column with B = 1.0: the runner
        # then reproduces the standalone net RETURNS from day 2
        # onward (the level differs by the first day's ~0.1% entry
        # cost, which its shift drops). The real per-name decision
        # weights are returned in .weights; the runner's tax stats
        # for both modes are therefore not meaningful (constant
        # synthetic B) — disclosed in the spec.
        X_r = (1.0 + port).to_frame("QPETFMOM")
        B_r = pd.DataFrame(1.0, index=port.index, columns=["QPETFMOM"])
        return QpetfmomResults(B=B_r, X=X_r, equity=equity, meta=meta, weights=Bd)


__all__ = ["Qpetfmom", "QPETFMOM_MODE_REGISTRY", "QpetfmomResults", "MODE_REGISTRY"]

# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        yrs = n / 252.0
        cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
        r = eq.pct_change().dropna()
        vol = float(r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, vol, sharpe, maxdd, eq.index.min().date(), eq.index.max().date()

    _PAPER = (
        "Quantpedia Table 10 (final 30% selective-short strategy, "
        "2006-04 -> 2023-02): CAR 9.36%, vol 14.25%, MaxDD -27.37%, "
        "Sharpe 0.66"
    )
    print(_PAPER)
    print(
        "Ours: repo adjusted closes, 1%/yr short-borrow, 0.1%/trade, "
        "T+1 execution; warmup forces live start 2007-04-30 "
        "(paper reports from 2006-04)."
    )
    for _smoke_mode in QPETFMOM_MODE_REGISTRY:
        _smoke_algo = Qpetfmom.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _eq = _res.equity
        _c, _v, _s, _d, _a, _b = _stats(_eq)
        _n_short = int(_res.meta["short_on"].sum())
        _n_sig = len(_res.meta)
        print(
            f"{_smoke_mode}: CAGR={_c:.2%} vol={_v:.2%} Sharpe={_s:.2f} "
            f"MaxDD={_d:.2%} ({_a} -> {_b}); short on "
            f"{_n_short}/{_n_sig} signals"
        )
        # Paper-window slice (first signal >= 2006-04 through 2023-02).
        _pw = _eq[(_eq.index >= "2006-04-01") & (_eq.index <= "2023-02-28")]
        if len(_pw) > 252:
            _pw = _pw / _pw.iloc[0]
            _c2, _v2, _s2, _d2, _a2, _b2 = _stats(_pw)
            print(
                f"  paper-window slice: CAGR={_c2:.2%} vol={_v2:.2%} Sharpe={_s2:.2f} MaxDD={_d2:.2%} ({_a2} -> {_b2})"
            )
