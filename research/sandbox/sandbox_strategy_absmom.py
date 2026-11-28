#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ABSOLUTE STRENGTH MOMENTUM (AbsMom) — Gulen & Petkova (SSRN 2638004).
=====================================================================
LABELED SHORT-HISTORY VARIANT — READ THIS FIRST.
---------------------------------------------------------------------
This is NOT a replication of Gulen & Petkova's 1965-2016 results and
must never be presented as one. A FAITHFUL build is DATA-BLOCKED: the
paper's breakpoints are deciles of the pooled distribution of all prior
(same-calendar-month) 11-month cumulative returns using CRSP data back
to 1927, burning in 1927-1964 (38 years). The repo daily panel starts
2015-01-02, so this variant estimates its pooled breakpoints from the
panel start with only a ~2-year burn-in — its cutoffs rest on roughly
1/20th of the paper's history. The first faithful (classified) month is
only after that burn-in, and the paper's 1965-2016 validation targets
CANNOT be checked on the repo window: only 2017-2026 overlaps. Every
number below is the VARIANT's own window figure. The paper's figures
are quoted for context only, and any comparison is directional, against
the paper's 2000-2016 subperiod (and the brief-supplied German
replication) — with the window mismatch stated every time.

SOURCE:
  - Paper: Huseyin Gulen (Purdue) & Ralitsa Petkova (Case Western),
    "Absolute Strength: Exploring Momentum in Stock Returns", SSRN
    abstract 2638004, first posted Aug 2015; version read here is the
    July 2018 draft (73 pp). Abstract:
    https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2638004
  - Full text verified against the retrieved July 2018 text (search-
    index mirror, assets.super.so, crawled 2026-06-26; retrieved
    2026-10-28). The SSRN PDF itself could NOT be downloaded from this
    environment: the cookie-jar Delivery.cfm trick now 302-redirects
    to the abstract page, the Delivery.cfm/<id>.pdf form 404s, and the
    mirror URL returns S3 AccessDenied (signed URL expired). The
    literature folder therefore holds source.md + the verified key
    excerpts (paper-extract.md) + the abstract page, NOT the PDF —
    see docs/literature/gulen_petkova_absolute_strength_2015/source.md.
    A logged-in SSRN download can replace the excerpts with the PDF.
  - Replication status: LABELED SHORT-HISTORY VARIANT (see banner).
    The RULE is implemented faithfully (11-1-1, pooled same-calendar-
    month decile breakpoints, value-weighted legs, KS-D gate, min-30
    appendix variant); the HISTORY behind the breakpoints is not the
    paper's (see deviations D0-D8).
  - What was implemented: monthly month-end formation; 11-mo
    cumulative returns t-12 to t-2 (skip 1 month, hold 1 month);
    winners/losers = top/bottom decile of the pooled distribution of
    all PRIOR same-calendar-month 11-mo cumulative returns, recursively
    updated; value-weighted legs (market cap = month-end close x
    latest PIT diluted shares outstanding); long P10 / short P1,
    dollar-neutral; KS-D gate (absmom) / no gate (absmom_nogate) /
    >=30-stocks-per-leg rule (absmom_min30, paper §2.5 + Table A1);
    T-bill months earn the BIL monthly return (1-mo T-bill proxy).
  - Published figures (CONTEXT ONLY — not validation targets here):
    Table 1, AbsMom (KS-D gate), value-weighted, 1965-2016: raw
    +2.27%/mo (t 8.58), vol 6.61%/mo, FF3 alpha +2.50%/mo (t 9.37),
    alpha-vs-RelMom +1.20%/mo (t 6.30), monthly Sharpe 0.34, market
    beta -0.20; P10 +1.71%/mo, P1 -0.51%/mo. 2000-2016: raw +1.69%/mo
    (t 2.86), vol 8.43%, FF3 alpha +1.86%/mo (t 3.23), Sharpe 0.20,
    beta -0.59. Breakpoints average +63.80% winner / -43.12% loser
    (1965-2016); +67.11% / -48.34% (2000-2016). $1 (1965) -> $317,194
    vs RelMom $5,853. RelMom for comparison: +1.79%/mo, Sharpe 0.21
    (1965-2016); +0.69%/mo, Sharpe 0.06 (2000-2016). German
    replication (per build brief, NOT re-verified against the July
    2018 text — the international Table 13 there covers UK / cont.
    Europe / Japan / Canada, no standalone Germany table): mean
    2.17%/mo, 3-factor alpha 1.79% (t 3.51), monthly Sharpe 0.20.
  - Deviations / labeled assumptions (all load-bearing — read them):
    (D0) SHORT HISTORY (the variant's defining limit). Paper
    breakpoints pool 38y of prior same-calendar-month returns
    (1927-1964 burn-in, then expanding to 2016). Ours pool at most
    10 prior same-month formations by 2026 (first classified
    formation Jan 2017 pools a single prior January, ~500 stocks).
    Early cutoffs are therefore noisy and drift as the pool grows;
    the variant's first ~3 years are effectively a warm-up of the
    breakpoint estimator, not a test of the rule.
    (D1) UNIVERSE: PIT S&P 500 constituents
    (data/membership/sp500.csv, ~505-508 stocks/month) instead of
    CRSP common stocks NYSE/AMEX/NASDAQ (paper avg ~3,000+/month
    incl. small/micro caps). Large-cap-only: the paper's edge is
    weaker in big stocks (Table 6: big-cap AbsWin-AbsLos spread is
    smaller than small-cap), so expect attenuation. PIT membership
    is the survivorship control (puremomentum precedent).
    (D2) PRICE-ONLY: repo panel has no dividends; paper uses CRSP
    total returns. Level drag ~1.5-2pp/yr on each leg; the spread is
    roughly intact but the winner cutoff (+63.8% paper) is measured
    on price-only returns here.
    (D3) WINDOW: held months Feb 2017-Sep 2026 (116 months) vs
    1965-2016 (624 months). The 2009 momentum crash — the paper's
    central KS-D success story — is OUTSIDE our window; the gate
    cannot be validated on the episode that motivates it. The 2020
    COVID crash/rebound and the 2022 bear market are inside.
    (D4) MARKET CAP: paper value-weights on CRSP shares outstanding
    at formation. Ours: month-end close x latest PIT diluted shares
    outstanding (weightedAverageShsOutDil, fundamentals_pit_q.csv,
    acceptedDate <= formation month-end). Diluted shares is the
    closest PIT field available; ~3% of members lack shares data in
    2017 (490/507 covered) vs ~0.2% by 2024 (504/505). Stocks without
    shares data stay in the breakpoint/KS pools but are EXCLUDED from
    legs (they cannot be value-weighted) — labeled, counted in main().
    (D5) NO delisting returns (paper has CRSP delisting returns);
    stocks missing the holding-month-end price are dropped from that
    month's leg with weights renormalized.
    (D6) T-BILL PROXY: BIL ETF monthly return stands in for the
    paper's 1-month T-bill (Fama-French RF). BIL exists since 2007,
    so the whole window is covered; ETF tracking vs RF is <5bp/mo.
    (D7) KS-D HISTORY: paper classifies months into D-quintiles
    "using information available up to a given month" over 1927-2016.
    Ours uses the expanding history of D on this panel and requires
    >=12 prior D values before the gate can arm (KS_MIN_HIST=12);
    before that (formations Jan 2017-Dec 2017) absmom behaves as
    nogate — labeled in the diagnostics (ks_armed flag).
    (D8) EXECUTION: month-end closes (house convention — the paper
    forms "at the beginning of month t" without specifying close vs
    next open). Gross of transaction costs, as in the paper's Table 1.
    No costs are modeled; the short leg in particular would cost
    more to run (borrow + turnover) than the long leg.
  - Validation (this build — variant window, Feb 2017-Sep 2026, 116
    held months, PIT S&P 500, price-only, value-weighted, gross):
      absmom (KS-D gate):   mean +0.70%/mo (t 1.00), vol 7.51%,
        monthly Sharpe 0.09, FF3 alpha +0.35%/mo (t 0.54, n=115),
        CAGR +5.22%, MaxDD -58.85%, final 1.64x. T-bill 17.2% (20/116).
      absmom_nogate:        mean +1.39%/mo (t 1.89), vol 7.94%,
        Sharpe 0.18, FF3 alpha +1.01%/mo (t 1.48), CAGR +13.81%,
        MaxDD -40.10%, final 3.49x. T-bill 0.9% (1/116, leg-empty).
      absmom_min30:         mean +0.30%/mo (t 0.67), vol 4.87%,
        Sharpe 0.06, FF3 alpha -0.03%/mo (t -0.06), CAGR +2.23%,
        MaxDD -34.82%, final 1.24x. T-bill 60.3% (70/116).
      RelMom analog (same universe/window, no gate): +0.90%/mo
        (t 1.20), Sharpe 0.11, FF3 alpha +0.53%/mo (t 0.75),
        CAGR +7.10%, MaxDD -55.55%, final 1.94x. SPY same window:
        CAGR +15.12%, MaxDD -23.93%, final 3.90x.
      Structural checks that PASS: cutoffs always positive/negative
      (avg winner +40.3%, loser -21.7% — far below the paper's
      +63.8%/-43.1%: large-cap-only + short-history + bull-market
      pool, D0/D1/D2 — the variant's "absolute" bar is much lower);
      cutoffs drift up as the pool grows (winner 33.7% 2017-19 ->
      44.8% 2024-26); legs unequal by construction (avg 72.7 winners
      / 57.2 losers); absolute beats relative directionally on the
      same window (nogate +1.39% vs RelMom +0.90%/mo, alpha +1.01%
      vs +0.53%) — the paper's core claim, at ~1/3 the paper's
      1965-2016 spread and statistically insignificant (t 1.89).
      Checks that FAIL in-window: the KS-D gate — in its 20 gated
      months the hedge would have earned +4.35%/mo on average
      (positive 16/20), so the gate cost -0.69pp/mo vs nogate and
      DEEPENED the MaxDD (-58.85% vs -40.10%). In this window the
      distribution shift signaled continuation, not reversal (gated
      months cluster Apr-Nov 2021, the reopening rally). The min-30
      rule is near-always-off in a ~500-stock universe (70/116
      months in T-bills; the hedge earned +2.01%/mo in the months it
      sat out) — a threshold calibrated on CRSP's ~3,000 stocks does
      not transfer to 500 stocks (30 = 6% of the universe here vs 1%
      in the paper). VERDICT: MIXED — the absolute-breakpoint
      classification validates structurally and beats relative
      momentum directionally, but the paper's headline KS-D gate
      backfires in-window, the min-30 variant is mostly cash, all
      alphas are insignificant, and no mode comes close to the
      paper's 1965-2016 magnitudes (+2.27%/mo, SR 0.34). The 2009
      crash episode that motivates the gate is outside the window,
      so the gate is neither validated nor refuted in general — it
      is refuted ON THIS WINDOW. Re-run reproduces these numbers
      exactly (deterministic).

ALGORITHM INTUITION:
  Relative momentum always buys the top decile and shorts the bottom
  decile of last year's returns — even in months when the WHOLE cross
  section fell 40%, so its "winners" are stocks that merely fell
  least. Absolute strength asks a different question: is this stock's
  11-month move large by HISTORICAL standards? The benchmark is the
  pooled distribution of all prior same-calendar-month 11-month
  returns — a long-run anchor that barely moves month to month, so
  the winner cutoff stays near +64% and the loser cutoff near -43%
  for decades (paper Fig. 1 / Table 1). A stock only qualifies as a
  winner if it rose ~two-thirds in 11 months; a loser only if it
  nearly halved. The bet is behavioral: investors chase absolute
  price trends (extrapolative beliefs, disposition effect), so
  genuinely large moves continue for one more month, while stocks
  with no significant move — the middle 80% — carry no signal and
  are ignored. The KS-D gate is the crash brake: when the current
  ranking distribution has shifted far from its historical anchor
  (top quintile of KS distance), the extreme portfolios are lopsided
  (e.g. Feb 2009: 27 winners vs 1,625 losers) and the next month is
  a reversal month, not a continuation month — so the strategy steps
  aside into T-bills instead of holding a 27-stock long leg against
  a 1,625-stock short leg into a market rebound.

WHEN IT WORKS:
  Slow, broad trends where a decent number of stocks clear the
  historical cutoffs on both sides (balanced legs, KS-D low): the
  paper's 1965-2016 run, and 2000-2016 including the GFC — AbsMom
  stayed profitable (+1.69%/mo) while RelMom went insignificant
  (+0.69%/mo, t 0.88). Post-crash rebounds are the showcase: Mar-Apr
  2009, RelMom lost -40%/-46% in single months; AbsMom's KS-D gate
  had it in T-bills (+0.01%/+0.02%). Any regime where the ranking
  distribution looks like its historical self (KS-D in its lower
  four quintiles) and both legs are well populated.

WHEN IT DOESN'T:
  Market-rebound months after severe declines when the gate does NOT
  fire: Jan 2001, RelMom -48.71% and AbsMom -39.02% (KS-D not in its
  top quintile — the gate missed it). The short leg is the danger:
  losers that have halved can snap back +150% in a month (Mar-May
  2009 RelMom losers rose 156% while winners gained 6.5%), and the
  long-short spread inherits that crash beta — AbsMom's beta is
  -0.20 (1965-2016) and -0.59 (2000-2016), i.e. it is structurally
  short the market in rebounds. Whipsaw / V-shaped markets, and any
  month where one leg nearly empties (Feb 2009: 27 winners; Feb 2004:
  23 losers) — the hedge becomes unimplementable and the paper's own
  fix is to not hold it at all. In THIS variant's window the 2020
  COVID rebound and the 2022 bear market are the live tests of that
  failure mode (see DRAWDOWN ANATOMY after the run).

PAPER-UNIQUE ITEMS:
  - Breakpoints are NOT the current cross-section's deciles: they are
    deciles of the POOLED HISTORICAL distribution of nonoverlapping
    11-month returns, same-calendar-month pools (e.g. every January
    formation ranks its Jan-Nov returns against all prior Jan-Nov
    returns), recursively updated. This is the paper's key innovation
    vs Jegadeesh-Titman relative momentum — and the reason the
    cutoffs are stable (+64%/-43%) while relative cutoffs swing from
    -87% to +250%.
  - Legs are UNEQUAL in size by construction: the number of winners
    and losers varies with the market (paper: median 33 winners vs
    1,016 losers when the distribution shifts left; 1,519 vs 31 when
    it shifts right). No equal-number requirement.
  - KS-D gate: D = max |F_ranking - F_historical|, two-sample
    Kolmogorov-Smirnov distance between the current ranking-period
    cross-section and ALL previous 11-month returns (note: the KS-D
    historical pool is all prior windows, NOT the same-calendar-month
    pool used for breakpoints — paper §2.3 vs §2.1). Quintiles of D
    from information available up to that month; top quintile ->
    1-month T-bill. NOTE: two appendix table captions (Tables A2/A3
    in the July 2018 text) state the gate inverted ("buys ... whenever
    D is large"); the main text (§2.4, Table 1 caption, §2.6, Fig. 4)
    is unambiguous the other way — hold T-bills when D is in its
    highest quintile — and that is what is implemented here.
  - Min-30 rule (paper §2.5 + Table A1): both legs >= 30 firms else
    T-bill; avoids 45% of RelMom crash months (< -20%), Sharpe 0.32
    (vs 0.34 KS-D version); varying the minimum 10 -> 100 moves
    crashes-avoided 32% -> 73% and Sharpe 0.30 -> 0.32.
  - Universe filters (paper §2.1): common stocks, price >= $1 at the
    beginning of the holding period, >= 8 return observations in the
    t-12 to t-2 window. 11-1-1: rank t-12 to t-2, skip one month, hold
    one month, monthly rebalance, value-weighted legs.
  - Headline anchors: raw +2.27%/mo (1965-2016) / +1.69%/mo
    (2000-2016); FF3 alpha +2.50/+1.86; Sharpe 0.34/0.20; $1 ->
    $317,194 vs RelMom $5,853.

DRAWDOWN ANATOMY (paper episodes — OBSERVED in the paper, 1965-2016
unless noted; OUR-window episodes TBD after the first run):
  - Mar-May 2009 momentum crash (paper Table 3, OBSERVED): RelMom
    -40.45% (Mar 2009) and -45.71% (Apr 2009); AbsMom +0.02%/+0.01%
    — the KS-D gate had it in T-bills both months (KS-D in its
    highest quintile). Mechanism: ranking distribution had shifted
    far left of its historical anchor (Feb 2009: 27 winners vs 1,625
    losers); the rebound lifted the most-depressed losers +156% over
    Mar-May 2009 while winners gained 6.5%. Lesson: the gate, not the
    ranking, is what saves the strategy in crashes.
  - Jan 2001 (paper Table 3, OBSERVED): RelMom -48.71%, AbsMom
    -39.02% — the gate did NOT fire (KS-D not in top quintile) and
    AbsMom held the hedge into the crash (1,194 losers vs 432
    winners). Mechanism: distribution shift was not extreme enough
    ex ante to trigger the quintile rule. Lesson: the gate is a
    quintile rule, not a crash detector — it misses roughly the
    crashes whose ranking distribution still looks near-historical.
  - Jul-Aug 1932 (paper Table 3, OBSERVED, pre-sample extension to
    1927): RelMom -59.66% / -77.67%; AbsMom +0.03% both months
    (KS-D top quintile; only 2-4 absolute winners). Mechanism: same
    as 2009, Great Depression rebound. Lesson: the pattern is not
    specific to 2009 — every RelMom crash in 1927-2016 coincides
    with a lopsided absolute-strength count.
  - OUR WINDOW (Feb 2017-Sep 2026 — OBSERVED, this build):
    (a) Feb 2021 momentum crash, worst month -21.03% in ALL modes:
    winners -2.48%, losers +18.55% (73 winners / 39 losers at the
    Jan 2021 formation; cutoffs +38.4%/-24.2%). The reopening/value
    rotation lifted the most-depressed losers in one month. KS-D was
    0.074 vs a 0.217 gate threshold — the gate did NOT fire. Same
    failure mode as the paper's Jan 2001 episode (gate misses
    crashes whose ranking distribution still looks near-historical).
    Mechanism: loser-rebound, not winner collapse. Lesson: in this
    window the gate's blind spot, not its trigger, is what hurts.
    (b) The 2020-2023 momentum winter (OBSERVED): nogate peak
    2020-08 -> trough 2021-03 (-40.10%, recovered 2024-06); absmom
    peak 2020-07 -> trough 2023-03 (-58.85%, UNRECOVERED at Sep
    2026). The gated mode fell further because it sat in T-bills
    through the strong hedge months of late 2020-2021 (gated-month
    hedge mean +4.35%) and then held the hedge into the 2022-2023
    loser-rebound/bear-market grind. Lesson: a gate that fires on
    distribution shift alone forfeits continuation when the shift
    is a persistent regime change (post-COVID reopening), not a
    reversal precursor.
    (c) May 2021 leg-empty month (OBSERVED): 288 winners, ZERO
    losers (loser cutoff -30.1%; no S&P stock had fallen 30% over
    the 11 months to Mar 2021). KS-D 0.487 — the highest-gate
    territory. All modes held T-bills. This is the paper's Feb 2004
    pattern (23 losers vs 1,656 winners) reproduced in miniature,
    and it is the one month where the paper's feasibility logic
    (don't hold an unbuildable hedge) is visibly correct.
    (d) Other worst months, all loser-rebound months (OBSERVED):
    Jul 2024 -18.03% (win -4.73%, los +13.30%), Jul 2026 -15.26%
    (win -6.32%, los +8.94%), Nov 2020 -13.95%, Aug 2026 -11.56%.
    Every large loss is the short leg snapping back, never the long
    leg collapsing — consistent with the paper's crash anatomy.
    The 2009 episode CANNOT occur in-window.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_absmom.py
    (this file). Run `python3 research/sandbox/
    sandbox_strategy_absmom.py` (per-mode mean/vol/Sharpe/FF3 alpha/
    CAGR/MaxDD + RelMom analog + SPY on the same window).
  - Spec: docs/specs/absmom.md (per-mode parameter tables).
  - Literature: docs/literature/gulen_petkova_absolute_strength_2015/
    (source.md + paper-extract.md + abstract page; NO PDF — see
    SOURCE on why).
  - Data: data/sp500_ohlcv.parquet (PIT S&P 500 daily closes,
    2015-01-02 -> 2026-10-09) + data/membership/sp500.csv (PIT) +
    data/fundamentals_pit_q.csv (PIT diluted shares) via
    stock_pit.load_symbol_quarters + data/taa_prices.csv (BIL) +
    data/french_ff5_monthly.parquet (FF3 alpha) — all via
    ensure_cache where registered.
  - Paper map: NO row added — sandbox only until promotion is
    approved (coordinator's call).
  - Validation numbers (variant window, Feb 2017-Sep 2026, 116m):
    absmom +0.70%/mo, SR 0.09, FF3 alpha +0.35% (t 0.54),
    CAGR +5.22%, MaxDD -58.85%, 1.64x; absmom_nogate +1.39%/mo,
    SR 0.18, alpha +1.01% (t 1.48), CAGR +13.81%, MaxDD -40.10%,
    3.49x; absmom_min30 +0.30%/mo, SR 0.06, alpha -0.03%,
    CAGR +2.23%, MaxDD -34.82%, 1.24x; RelMom analog +0.90%/mo,
    SR 0.11, alpha +0.53%, CAGR +7.10%, MaxDD -55.55%, 1.94x;
    SPY CAGR +15.12%, MaxDD -23.93%, 3.90x. VERDICT: MIXED.
    CI test: tests/test_absmom.py (exact-number reproduction).
  - REEVALUATION (2026-10-28, genuine second look, auditor
    variants run from /tmp, not committed): the gate backfire
    is robust, not threshold luck. KS-D gate at top decile
    (p90): +1.06%/mo (t 1.47), CAGR +9.60%, MaxDD -49.63%
    (gated months' hedge +3.89%/mo, 9/11 positive); top
    quartile (p75): +0.55%/mo (t 0.82), CAGR +3.64%
    (gated-month hedge +3.92%/mo, 20/27 positive);
    rolling-60m D history, q80: +0.68%/mo (t 0.96), CAGR
    +4.86% (gated-month hedge +4.98%/mo, 15/18 positive).
    Every gate variant still sits out months when the hedge
    earns +3.9-5.0%/mo -- the gate costs money at any
    threshold/history on this window. Breakpoint-pool
    sensitivity (same Feb 2017-Sep 2026 window): all-months
    pooled breakpoints nogate +1.11%/mo (t 1.51), CAGR
    +10.02% vs same-calendar-month +1.39%/mo (t 1.89) --
    the paper's §2.1 same-month pooling is the better
    variant; both insignificant, both beating RelMom
    directionally; gated under the all-months pool +0.34%/mo
    (t 0.50). Paper's fixed cutoffs (+63.8%/-43.1%) nogate:
    +1.14%/mo (t 1.07), vol 12.05%, MaxDD -68.01%, legs
    thin (24.1 winners / 9.3 losers) -- the paper's bar is
    too high for a large-cap window. Min-stocks rescaled to
    universe size (min-5, ~1% of 500, matching the paper's
    30/~3000): +1.14%/mo (t 1.59), CAGR +10.69%, MaxDD
    -48.51%, T-bill 11.2% -- better than min-30 (+0.30%/mo)
    but still below nogate (+1.39%/mo); min-10: +1.04%/mo.
    No code bug found on the line-by-line audit; gate
    construction matches §2.3/§2.4 as written (verified
    against paper-extract.md: same-calendar-month breakpoint
    pools, all-prior KS-D pool, top-quintile -> T-bill,
    11-1-1, >= 8 obs, price >= $1, VW legs). VERDICT MIXED
    STANDS, hardened: the KS-D gate is refuted on this
    window under every threshold, history, and breakpoint
    pool tried.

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

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import stock_pit  # noqa: E402
from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402

# --- Paper constants (Gulen & Petkova §2.1/§2.4; see docstring) ---
LOOKBACK_M = 11  # ranking window t-12 to t-2 (11 monthly returns)
MIN_OBS = 8  # >= 8 return observations in the ranking window
MIN_PRICE = 1.0  # price >= $1 at the beginning of the holding period
MIN_STOCKS = 30  # appendix rule: >= 30 firms in EACH leg else T-bill
KS_MIN_HIST = 12  # (D7) >= 12 prior KS-D values before the gate can arm
KS_TOP_QUINTILE = 80  # gate fires at/above the 80th pct of prior D values

MODE_REGISTRY = {
    "absmom": {
        "label": "AbsMom headline (paper Table 1): long P10 / short P1, "
        "KS-D gate — T-bill when KS-D is in its highest quintile",
        "gate": "ksd",
        "tickers": {
            "panel": "sp500_ohlcv.parquet",
            "membership": "sp500.csv",
            "tbill": "BIL",
            "tbill_panel": "taa_prices.csv",
            "factors": "french_ff5_monthly.parquet",
        },
    },
    "absmom_nogate": {
        "label": "AbsMom without any gate: long P10 / short P1 every "
        "month (T-bill only if a leg is empty — feasibility)",
        "gate": "none",
        "tickers": {
            "panel": "sp500_ohlcv.parquet",
            "membership": "sp500.csv",
            "tbill": "BIL",
            "tbill_panel": "taa_prices.csv",
            "factors": "french_ff5_monthly.parquet",
        },
    },
    "absmom_min30": {
        "label": "AbsMom appendix variant (paper §2.5 + Table A1): "
        "long P10 / short P1 only when BOTH legs have >= 30 "
        "firms, else T-bill",
        "gate": "min30",
        "tickers": {
            "panel": "sp500_ohlcv.parquet",
            "membership": "sp500.csv",
            "tbill": "BIL",
            "tbill_panel": "taa_prices.csv",
            "factors": "french_ff5_monthly.parquet",
        },
    },
}

DATA_SOURCES = (
    "sp500_ohlcv.parquet",
    "membership/sp500.csv",
    "fundamentals_pit_q.csv",
    "taa_prices.csv",
    "french_ff5_monthly.parquet",
)

_CACHE = {}


def _load():
    """Month-end closes + PIT membership + PIT shares + BIL + FF factors.

    Returns dict with: m (month-end closes, datetime64[ns] index),
    members (membership frame), shares (month-end PIT diluted shares),
    bil_mret (BIL monthly returns), ff (monthly FF factors, % units).
    The final partial month-end is dropped: resample('ME').last()
    labels the bin by calendar month-end even when the panel's last
    daily observation is mid-month (panel ends 2026-10-09).
    """
    if "d" in _CACHE:
        return _CACHE["d"]
    cfg = MODE_REGISTRY["absmom"]["tickers"]

    # --- S&P 500 PIT daily closes -> month-end closes ---
    path = ensure_cache(cfg["panel"])
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        raise RuntimeError(
            "[absmom] data/sp500_ohlcv.parquet is missing or empty.\n"
            "Manual step: rebuild it via python3 data/pull_ohlcv.py, "
            "then re-run this strategy."
        )
    df = pd.read_parquet(path)
    px = df["Close"].sort_index()
    px = px[~px.index.duplicated(keep="first")]
    px.index = pd.to_datetime(px.index).tz_localize(None)
    m = px.resample("ME").last()
    m.index = m.index.astype("datetime64[ns]")
    if px.index[-1] < m.index[-1]:
        m = m.iloc[:-1]  # drop partial final month-end (Oct 2026)
    m = m.sort_index()

    # --- PIT membership ---
    mem_path = os.path.join(_ROOT, "data", "membership", cfg["membership"])
    mem = pd.read_csv(mem_path)
    mem["date_added"] = pd.to_datetime(mem["date_added"], errors="coerce")
    mem["date_removed"] = pd.to_datetime(mem["date_removed"], errors="coerce")

    # --- PIT diluted shares (month-end, acceptedDate <= month-end) ---
    # Built locally from stock_pit.load_symbol_quarters() so the shared
    # stock_pit_panels.pkl cache is NOT touched (build_panels would
    # overwrite it with a different spec key).
    symq = stock_pit.load_symbol_quarters()
    months = pd.DataFrame({"T": m.index})
    shares = {}
    for sym, q in symq.items():
        s = q["weightedAverageShsOutDil"].astype(float)
        ok = s.notna() & ~np.isnat(q["avail"].values)
        if ok.sum() == 0:
            continue
        qs = pd.DataFrame({"avail": q["avail"].values[ok.values], "v": s.values[ok.values]}).sort_values("avail")
        mg = pd.merge_asof(months.sort_values("T"), qs, left_on="T", right_on="avail", direction="backward")
        shares[sym] = mg.set_index("T")["v"].values
    shares = pd.DataFrame(shares, index=m.index).sort_index(axis=1)
    shares.index = shares.index.astype("datetime64[ns]")

    # --- BIL monthly returns (1-mo T-bill proxy, D6) + SPY (benchmark;
    # SPY is NOT in the PIT stock panel, so it comes from taa_prices) ---
    tpath = ensure_cache(cfg["tbill_panel"])
    tb = pd.read_csv(tpath, usecols=["Date", cfg["tbill"], "SPY"], parse_dates=["Date"])
    tb = tb.set_index("Date").sort_index()
    bil_m = tb[cfg["tbill"]].resample("ME").last()
    bil_m.index = bil_m.index.astype("datetime64[ns]")
    bil_mret = bil_m.pct_change(fill_method=None)
    spy_m = tb["SPY"].resample("ME").last()
    spy_m.index = spy_m.index.astype("datetime64[ns]")
    spy_mret = spy_m.pct_change(fill_method=None)

    # --- Fama-French monthly factors (%, month-start index) ---
    fpath = ensure_cache(cfg["factors"])
    ff = pd.read_parquet(fpath)
    ff.index = pd.to_datetime(ff.index).tz_localize(None)

    out = {
        "m": m,
        "mem": mem,
        "shares": shares,
        "bil_mret": bil_mret,
        "spy_mret": spy_mret,
        "ff": ff,
        "panel_last_daily": px.index[-1],
    }
    _CACHE["d"] = out
    return out


def _pit_members(mem, t):
    sub = mem[(mem["date_added"] <= t) & (mem["date_removed"].isna() | (mem["date_removed"] > t))]
    return sub["ticker"].unique().tolist()


def _ks_d(cur, hist):
    """Two-sample KS distance between ECDFs of cur and hist."""
    cur = np.sort(np.asarray(cur, dtype=float))
    hist = np.sort(np.asarray(hist, dtype=float))
    xs = np.unique(np.concatenate([cur, hist]))
    f1 = np.searchsorted(cur, xs, side="right") / len(cur)
    f2 = np.searchsorted(hist, xs, side="right") / len(hist)
    return float(np.max(np.abs(f1 - f2)))


def _run_monthly(mode):
    """Formation loop. Returns dict with monthly series + diagnostics.

    Formation month-end F = end of the skipped month (t-1 in paper
    indexing). Ranking window = the 11 monthly returns ending at F-1,
    i.e. r11 = close(F-1)/close(F-12) - 1, computed as the product of
    the available monthly returns in that window (>= 8 required).
    Holding month = the calendar month after F; its return uses
    close(F+1)/close(F) - 1. Breakpoint pools and the KS-D pool hold
    PRIOR formations only — the current formation is appended to the
    pools only after its classification is done (no lookahead).
    """
    cfg = MODE_REGISTRY[mode]
    d = _load()
    m, mem, shares, bil_mret = d["m"], d["mem"], d["shares"], d["bil_mret"]
    # fill_method=None: a return spanning a missing month-end is NaN,
    # never fabricated from a padded price (the old pad default would
    # have counted gap-spanning returns as valid observations).
    mret = m.pct_change(fill_method=None)
    mcap = m * shares.reindex(columns=m.columns)  # NaN where no shares

    hist_by_month = {}  # calendar month -> list of prior eligible r11
    hist_all = []  # all prior eligible r11 (any calendar month)
    prior_d = []  # prior KS-D values (gate history)
    rows, rets, rel_rets = [], [], []
    n_no_shares = []  # leg candidates excluded for missing shares

    for k in range(LOOKBACK_M + 1, len(m) - 1):
        F = m.index[k]
        H = m.index[k + 1]
        members = set(_pit_members(mem, F))
        # 11 monthly returns ending at F-1 (rows k-11 .. k-1).
        win = mret.iloc[k - LOOKBACK_M : k]
        valid = win.notna()
        n_obs = valid.sum(axis=0)
        # Cumulative from available monthly returns (NaN -> factor 1).
        gross = np.where(valid.values, 1.0 + win.values, 1.0)
        r11 = pd.Series(gross.prod(axis=0) - 1.0, index=m.columns)
        price_f = m.iloc[k]
        elig = (n_obs >= MIN_OBS) & (price_f >= MIN_PRICE) & (price_f.notna())
        elig = elig & pd.Series(m.columns.isin(members), index=m.columns)
        r11e = r11[elig]
        if len(r11e) == 0:
            continue
        pool_same = np.concatenate(hist_by_month.get(F.month, [])) if hist_by_month.get(F.month) else None
        pool_all = np.concatenate(hist_all) if hist_all else None
        if pool_same is None or len(pool_same) == 0:
            # Burn-in: no prior same-calendar-month pool yet. Record
            # this formation's returns for future pools, classify
            # nothing, hold nothing.
            hist_by_month.setdefault(F.month, []).append(r11e.values)
            hist_all.append(r11e.values)
            continue
        cut_lo, cut_hi = np.percentile(pool_same, [10, 90])
        is_win = r11e.values >= cut_hi
        is_los = r11e.values <= cut_lo
        win_tk = r11e.index[is_win].tolist()
        los_tk = r11e.index[is_los].tolist()
        # KS-D vs ALL prior 11-mo returns (paper §2.3, not the
        # same-calendar-month pool used for breakpoints).
        ks = _ks_d(r11e.values, pool_all) if pool_all is not None else np.nan
        armed = len(prior_d) >= KS_MIN_HIST
        if armed and np.isfinite(ks):
            thr = float(np.percentile(prior_d, KS_TOP_QUINTILE))
            gated = bool(ks >= thr)
        else:
            thr, gated = np.nan, False
        if np.isfinite(ks):
            prior_d.append(ks)
        # Pools update AFTER classification (no lookahead).
        hist_by_month.setdefault(F.month, []).append(r11e.values)
        hist_all.append(r11e.values)

        # --- legs: value-weighted on mcap at F; drop members with no
        # shares data (D4) or no holding-month price (D5) ---
        mc = mcap.iloc[k]
        rh = m.iloc[k + 1] / m.iloc[k] - 1.0

        def _leg_ret(tickers):
            tk = [t for t in tickers if pd.notna(mc.get(t)) and pd.notna(rh.get(t))]
            if not tk:
                return np.nan, 0, len(tickers)
            w = mc[tk].values.astype(float)
            w = w / w.sum()
            return float((w * rh[tk].values).sum()), len(tk), len(tickers)

        r_win, n_win, n_win_raw = _leg_ret(win_tk)
        r_los, n_los, n_los_raw = _leg_ret(los_tk)
        n_no_shares.append((n_win_raw - n_win) + (n_los_raw - n_los))
        legs_ok = np.isfinite(r_win) and np.isfinite(r_los)

        # --- mode decision ---
        gate = cfg["gate"]
        if not legs_ok:
            hold_tbill = True
            why = "leg_empty"
        elif gate == "ksd" and gated:
            hold_tbill, why = True, "ksd_q5"
        elif gate == "min30" and min(n_win, n_los) < MIN_STOCKS:
            hold_tbill, why = True, "min30"
        else:
            hold_tbill, why = False, "hedge"
        tb = float(bil_mret.get(H, np.nan))
        if hold_tbill:
            ret = tb if np.isfinite(tb) else 0.0
        else:
            ret = r_win - r_los
        rets.append(ret)
        rows.append(
            {
                "F": F,
                "H": H,
                "n_elig": int(len(r11e)),
                "n_win": int(n_win),
                "n_los": int(n_los),
                "n_win_raw": int(n_win_raw),
                "n_los_raw": int(n_los_raw),
                "cut_lo": float(cut_lo),
                "cut_hi": float(cut_hi),
                "ks_d": float(ks) if np.isfinite(ks) else np.nan,
                "ks_thr": thr,
                "ks_armed": bool(armed),
                "ks_gated": bool(gated),
                "tbill": bool(hold_tbill),
                "why": why,
                "r_win": r_win,
                "r_los": r_los,
                "r_hedge": (r_win - r_los) if legs_ok else np.nan,
                "r_tbill": tb,
            }
        )

        # --- RelMom analog (same universe/window, for main() context):
        # top/bottom decile of the CURRENT cross-section, VW, no gate.
        q_lo, q_hi = np.percentile(r11e.values, [10, 90])
        rw, _, _ = _leg_ret(r11e.index[r11e.values >= q_hi].tolist())
        rl, _, _ = _leg_ret(r11e.index[r11e.values <= q_lo].tolist())
        rel_rets.append((rw - rl) if (np.isfinite(rw) and np.isfinite(rl)) else np.nan)

    diag = pd.DataFrame(rows).set_index("H")
    rets = pd.Series(rets, index=diag.index, dtype=float)
    rel = pd.Series(rel_rets, index=diag.index, dtype=float)
    return {
        "rets": rets,
        "relmom": rel,
        "diag": diag,
        "n_no_shares_total": int(np.sum(n_no_shares)),
        "panel_last_daily": d["panel_last_daily"],
    }


def _ff3_alpha(rets, bil_mret, ff):
    """FF3 alpha (%/mo) + t-stat of strategy excess over the T-bill.

    Excess = strategy - RF (FF RF column, %). Regression on Mkt-RF,
    SMB, HML (all %). Months without FF data (FF panel ends Aug 2026)
    are excluded from the regression only. Returns (alpha, t, n).
    """
    r = pd.Series(rets).dropna()
    per = r.index.to_period("M")
    f = ff.copy()
    f.index = pd.to_datetime(f.index).to_period("M")
    f = f[~f.index.duplicated(keep="last")]
    common = per.intersection(f.index)
    if len(common) < 24:
        return np.nan, np.nan, int(len(common))
    y = r.loc[per.isin(common)].values - f.loc[common, "RF"].values / 100.0
    X = np.column_stack([np.ones(len(common)), f.loc[common, ["Mkt-RF", "SMB", "HML"]].values / 100.0])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    dof = max(len(y) - X.shape[1], 1)
    s2 = float((resid**2).sum() / dof)
    cov = s2 * np.linalg.inv(X.T @ X)
    se = np.sqrt(max(cov[0, 0], 0.0))
    tstat = float(beta[0] / se) if se > 0 else np.nan
    return float(beta[0] * 100.0), tstat, int(len(common))


def _stats(rets, bil_mret, ff):
    r = pd.Series(rets).dropna()
    eq = (1 + r).cumprod()
    yrs = len(r) / 12
    cagr = float(eq.iloc[-1] ** (1 / yrs) - 1) if yrs > 0 else np.nan
    dd = eq / eq.cummax() - 1
    trough = dd.idxmin()
    peak = eq.loc[:trough].idxmax()
    rec = eq.loc[trough:]
    rec = rec[rec >= eq.loc[peak]]
    rec_date = rec.index[0] if len(rec) else pd.NaT
    alpha, alpha_t, n_alpha = _ff3_alpha(r, bil_mret, ff)
    return {
        "n": int(len(r)),
        "mean_mo": float(r.mean() * 100),
        "t_mean": float(r.mean() / (r.std(ddof=1) / np.sqrt(len(r)))) if len(r) > 1 and r.std(ddof=1) > 0 else np.nan,
        "vol_mo": float(r.std(ddof=1) * 100),
        "sharpe_mo": float(r.mean() / r.std(ddof=1)) if r.std(ddof=1) > 0 else np.nan,
        "cagr": cagr,
        "maxdd": float(dd.min()),
        "final_equity": float(eq.iloc[-1]),
        "dd_peak": peak,
        "dd_trough": trough,
        "dd_recover": rec_date,
        "worst_mo": float(r.min() * 100),
        "worst_mo_date": r.idxmin(),
        "alpha_ff3": alpha,
        "alpha_ff3_t": alpha_t,
        "n_alpha": n_alpha,
        "eq": eq,
    }


class AbsMomAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True
    DATA_SOURCES = DATA_SOURCES

    def __init__(self, mode="absmom", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown absmom mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return AbsMomAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        out = _run_monthly(self.mode)
        res = type("AbsMomResult", (), {})()
        res.mode = self.mode
        res.returns = out["rets"]
        res.relmom = out["relmom"]
        res.equity = (1 + out["rets"]).cumprod()
        res.months = out["diag"].index
        res.diag = out["diag"]
        res.n_no_shares_total = out["n_no_shares_total"]
        return res


def run_mode(mode):
    return AbsMomAlgo.from_registry(mode).run()


def main():
    print("=" * 76)
    print("ABSOLUTE STRENGTH MOMENTUM — Gulen & Petkova (SSRN 2638004)")
    print("*** LABELED SHORT-HISTORY VARIANT *** — NOT a replication of")
    print("the paper's 1965-2016 results. Breakpoints pooled from panel")
    print("start (2015) with ~2y burn-in, vs the paper's 1927-1964 burn-in.")
    print("First classified formation Jan 2017; held Feb 2017-Sep 2026.")
    print("Paper targets (+2.27%/mo raw, +2.50%/mo FF3 alpha, SR 0.34,")
    print("$1 -> $317,194, 1965-2016) CANNOT be checked on this window.")
    print("=" * 76)
    d = _load()
    print(
        f"Panel: S&P 500 PIT closes {d['m'].index[0].date()} -> "
        f"{d['m'].index[-1].date()} ({len(d['m'])} month-ends, "
        f"{d['m'].shape[1]} tickers); last daily close "
        f"{d['panel_last_daily'].date()}."
    )
    results = {}
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        st = _stats(res.returns, d["bil_mret"], d["ff"])
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        dg = res.diag
        tb_frac = float(dg["tbill"].mean())
        results[mode] = (res, st)
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(
            f"  held {dg.index[0].date()}–{dg.index[-1].date()}  "
            f"N={st['n']:3d}m  mean {st['mean_mo']:+6.2f}%/mo "
            f"(t {st['t_mean']:5.2f})  vol {st['vol_mo']:5.2f}%  "
            f"Sharpe(mo) {st['sharpe_mo']:+5.2f}"
        )
        print(
            f"  FF3 alpha {st['alpha_ff3']:+6.2f}%/mo (t "
            f"{st['alpha_ff3_t']:5.2f}, n={st['n_alpha']})  "
            f"CAGR {st['cagr'] * 100:+6.2f}%  MaxDD "
            f"{st['maxdd'] * 100:6.2f}%  final {st['final_equity']:.2f}x"
        )
        print(
            f"  worst month {st['worst_mo']:+6.2f}% "
            f"({st['worst_mo_date'].strftime('%Y-%m')})  worst DD peak "
            f"{st['dd_peak'].strftime('%Y-%m')} trough "
            f"{st['dd_trough'].strftime('%Y-%m')} recover "
            f"{st['dd_recover'] if pd.isna(st['dd_recover']) else st['dd_recover'].strftime('%Y-%m')}"
        )
        print(
            f"  T-bill months {tb_frac * 100:4.1f}% "
            f"({int(dg['tbill'].sum())}/{len(dg)})  "
            f"avg winner cutoff {dg['cut_hi'].mean() * 100:5.1f}%  "
            f"avg loser cutoff {dg['cut_lo'].mean() * 100:6.1f}%  "
            f"(paper avg +63.8% / -43.1%)"
        )
        print(
            f"  avg leg sizes: winners {dg['n_win'].mean():5.1f}  "
            f"losers {dg['n_los'].mean():5.1f}  avg eligible "
            f"{dg['n_elig'].mean():5.1f}  KS-D gated months "
            f"{int(dg['ks_gated'].sum())}  KS-D armed from "
            f"{dg[dg['ks_armed']].index[0].strftime('%Y-%m') if dg['ks_armed'].any() else 'never'}"
        )
        if mode == "absmom":
            print(f"  leg candidates excluded for missing shares data (D4, all formations): {res.n_no_shares_total}")
    # RelMom analog + SPY on the same window (context, not a mode).
    res0, _ = results["absmom"]
    rst = _stats(res0.relmom, d["bil_mret"], d["ff"])
    print("\n--- RelMom analog, same universe/window (context) ---")
    print(
        f"  N={rst['n']:3d}m  mean {rst['mean_mo']:+6.2f}%/mo "
        f"(t {rst['t_mean']:5.2f})  vol {rst['vol_mo']:5.2f}%  "
        f"Sharpe(mo) {rst['sharpe_mo']:+5.2f}  FF3 alpha "
        f"{rst['alpha_ff3']:+6.2f}%/mo (t {rst['alpha_ff3_t']:5.2f})  "
        f"CAGR {rst['cagr'] * 100:+6.2f}%  MaxDD {rst['maxdd'] * 100:6.2f}%  "
        f"final {rst['final_equity']:.2f}x"
    )
    print(
        "  (Paper RelMom 1965-2016: +1.79%/mo, SR 0.21; 2000-2016: "
        "+0.69%/mo, SR 0.06 — different window, directional only.)"
    )
    spy = d["spy_mret"].loc[res0.months]
    spy_eq = (1 + spy.fillna(0)).cumprod()
    spy_dd = (spy_eq / spy_eq.cummax() - 1).min()
    spy_cagr = spy_eq.iloc[-1] ** (1 / (len(spy) / 12)) - 1
    print("\n--- SPY buy-and-hold, same window ---")
    print(f"  CAGR {spy_cagr * 100:6.2f}%  MaxDD {spy_dd * 100:6.2f}%  final {spy_eq.iloc[-1]:.2f}x")
    print("\nDone. Re-run reproduces these numbers exactly (deterministic; no randomness).")


if __name__ == "__main__":
    main()
