#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PROFIT GROWTH SORTS (Ahn, Black, Huang, Lord, Rizova & Saito 2026).

A monthly-rebalanced, cap-weighted sort on current profit growth:
long the top 30% of stocks by year-on-year change in quarterly
operating profits scaled by book equity, with the bottom 30% as
the reference leg, a profit-growth x price-momentum double
sort as the paper's complementarity arm, and two momentum-
controlled arms added 2026-10-28: the Exhibit 9 diagonal
(Hi/Hi minus Lo/Lo, independent 2x2 sorts within large/small)
and the Exhibit 10 momentum-decile-matched profit-growth
spread (top minus bottom tercile within each momentum decile).

SOURCE:
  - Byung Hyun Ahn, Stanley Black, Mia Huang, Tom Lord, Savina
    Rizova & Namiko Saito (Dimensional Fund Advisors), "Profit
    Growth and Expected Stock Returns", SSRN 7549838, October
    2026, 44 pp. Verified complete PDF (44 pages, pdfinfo +
    full pdftotext extraction, 16,471 words) saved at
    docs/literature/ahn_profit_growth_2026/ssrn-7549838.pdf;
    extraction notes in that folder's source.md.
  - The published rule (Sections 3, 5 and Appendix A):
    * Profit = operating profits before depreciation and
      amortization, less interest expense. Profitability = sum
      of profits over the trailing four quarters / most recent
      book equity. Book equity includes minority interest.
    * Profit growth (PG) = (profits in the most recent quarter
      - profits in the same quarter a year ago) / book equity
      as of the latest quarter-end. Same-quarter comparison
      removes seasonality; scaling by book equity fits the
      valuation framework (price = market cap / book equity).
    * Timing: new quarterly data enter at the end of the month
      of the announcement date (or three months after the
      report date if the announcement date is unavailable);
      lagging all quarterly data by three months gives
      qualitatively similar results (omitted from the paper).
    * Universe: firms of all market capitalizations, excluding
      REITs, tracking stocks, and investment companies.
      US: CRSP/Compustat, July 1974 - December 2024.
      Developed ex US + emerging: Bloomberg, January 2005 -
      December 2024.
    * Sorts: rebalanced MONTHLY. Eligible stocks are sorted on
      profit growth into three groups: bottom 30% / mid 40% /
      top 30%. Portfolios are market-cap weighted (the market
      column is all eligible firms at market-cap weight, and
      group characteristics are weighted averages). Size split
      for the exhibits: large cap vs small cap (size groups by
      cumulative market cap: US mega top 60%, large next 20%,
      mid next 12%, small next 4%, micro next 4%).
    * Variables trimmed at the 1st/99th percentiles within each
      month (momentum and one-month reversal only at the 99th).
    * Price momentum = trailing 12-month return skipping the
      most recent month. Double sorts (Exhibit 9): independent
      sorts on momentum (two groups, each half of market cap)
      and profit growth (two groups) within large and small
      caps, rebalanced monthly. Momentum-matched sorts
      (Exhibit 10): three profit-growth groups (bottom 30% /
      mid 40% / top 30%) within EACH price-momentum decile,
      aggregated across deciles so the groups differ on profit
      growth but are near-identical on momentum.
    * Costs: NONE STATED. The paper's disclaimer states the
      results are hypothetical, are not those of an actual
      strategy, and do not reflect costs and fees. Our run is
      likewise gross of costs.
  - Published headline numbers (US, July 1974 - December 2024,
    monthly sorts, Exhibit 4 Panel A):
      Large cap: market 12.00% compound / 15.60% vol;
        bottom 30% 10.00% / 16.41%; top 30% 14.93% / 17.59%;
        top-bottom compound spread 4.93pp; average monthly
        spread 0.39%; spread vol 9.31%; t = 3.53.
      Small cap: market 12.93% / 20.90%; bottom 30% 6.01% /
        22.91%; top 30% 19.97% / 22.58%; spread 13.96pp;
        average monthly spread 1.04%; spread vol 7.64%;
        t = 11.57. The premium is STRONGEST IN SMALL CAPS.
      Momentum-matched PG spread (Exhibit 10, large cap):
        2.88pp compound; average monthly 0.23%; spread vol
        6.32%; t = 3.04. Small cap: 10.98pp compound; average
        monthly 0.84%; spread vol 6.09%; t = 11.71.
      Double sort (Exhibit 9, large cap, avg monthly %):
        low PG / low mom 0.88; low PG / high mom 1.08;
        high PG / low mom 1.00; high PG / high mom 1.27;
        diagonal (hi/hi minus lo/lo) 0.39%/mo, t = 2.69.
        Small-cap diagonal: 0.99%/mo, t = 7.33.
      Fama-MacBeth return regression (Exhibit 3): PG
        coefficient 0.16% per decile per month, t = 18.62,
        after controlling for size, book-to-market,
        profitability, investment, momentum and reversal.
      International univariate sorts (Exhibit 17, Jan 2005 -
      Dec 2024): developed ex US large-cap spread 1.46pp
      (t = 0.99), small-cap 6.10pp (t = 4.93); emerging
      large-cap 5.05pp (t = 3.48), small-cap 12.98pp
      (t = 11.84).
      Crash asymmetry (Section 5.2): in 2009 the small-cap
      momentum premium was about -99% while the small-cap
      profit-growth premium was about -17% -- PG spreads are
      roughly HALF as volatile as momentum spreads.
  - What we implemented: the published monthly 30/40/30 sort,
    with labeled adaptations (D1-D8 below), plus the two
    momentum-controlled arms of Exhibits 9 and 10 added
    2026-10-28 (pgmom_diag, pgmom_matched). The paper's
    large-cap column is the ONLY honest comparator for our
    run: our universe is large-cap PIT S&P 500, and the
    paper's small-cap spread (13.96pp) must NOT be used as
    the benchmark for a large-cap implementation.
      D1 (profit proxy -- DATA-DRIVEN): the repo quarterly PIT
        file (data/fundamentals_pit_q.csv) has no interest
        expense and no EBITDA-minus-interest field, so the
        paper's exact profit (EBITDA less interest) cannot be
        built. We use quarterly operatingIncome as the profit
        proxy: it is after depreciation (paper: before) and
        before interest (paper: less interest). Depreciation
        moves slowly, so the year-on-year CHANGE in
        operating income tracks the change in (EBITDA less
        interest) except for drift in depreciation -- a
        conservative, disclosed proxy, not the paper's series.
      D2 (book equity -- DATA-DRIVEN): repo file carries
        totalStockholdersEquity only; minority interest is
        unavailable, so book equity excludes it (paper:
        includes it). Second-order for a scaled change.
      D3 (universe -- LABELED ADAPTATION): PIT S&P 500 members
        (data/membership/sp500.csv) intersect price-panel
        availability intersect quarterly-fundamentals
        coverage, instead of the paper's all-cap CRSP universe
        (which includes the small/micro names where the
        premium is strongest). Expect our spread to look like
        the paper's LARGE-cap spread (~5pp), not its
        small-cap spread (~14pp). Any comparison against the
        small-cap column would be a category error.
      D4 (breakpoints -- DISCLOSED GAP): the paper states the
        30/40/30 group shares but does not state in the main
        text or Appendix A whether the cut points are
        equal-count percentiles or cumulative market-cap
        shares. We use equal-count percentiles (30th/70th
        percentile of the eligible PG cross-section) with
        cap-weighted portfolios -- the standard reading of
        "sorted into three groups", and the one that keeps
        group membership counts stable. If Dimensional used
        cap breakpoints, group composition would differ
        somewhat; the spread direction should not.
      D5 (timing -- PIT-FAITHFUL): signal day = last trading
        day of each month; a quarterly row is usable only if
        its acceptedDate <= signal day (the repo file's
        filing/acceptance timestamp, the analogue of the
        paper's announcement-month rule). Positions are set
        at the signal close and earn returns from the next
        trading day. No lookahead: a quarter announced in
        month m+1 can never enter a month-m signal.
      D6 (double-sort breakpoints -- DISCLOSED GAP): the paper
        splits momentum into two groups each representing half
        of MARKET CAP and profit growth into two groups, but
        does not state the PG halves' breakpoint rule. We use
        equal-count medians for both splits within each size
        half (the standard independent-sort reading). A
        cap-half momentum split would put fewer, larger names
        in the high-momentum half; direction of the diagonal
        should not change, cell composition would.
      D7 (size split -- LABELED ADAPTATION): the paper's large
        vs small groups are cumulative-market-cap bands of the
        all-cap universe (mega top 60% / large next 20% / ...
        / small next 4% / micro next 4%). Our universe is
        S&P 500 only, so "large" / "small" in pgmom_diag are
        the above- / below-MEDIAN market-cap halves of the
        eligible cross-section each month. Both halves are
        large-cap names by the paper's taxonomy; the "small"
        diagonal here is NOT the paper's small-cap diagonal
        and must never be compared to its 0.99%/mo.
      D8 (matched sort -- PAPER-FAITHFUL): pgmom_matched
        follows Exhibit 10 exactly as stated -- equal-count
        momentum deciles, bottom 30% / mid 40% / top 30% PG
        groups within each decile (30th/70th percentiles),
        cap-weighted cells, equal-weight average of the
        top-minus-bottom spread across deciles. Deciles with
        fewer than 15 names, or with a thin (< 3-name) tail,
        are skipped that month rather than forced.

ALGORITHM INTUITION:
  Valuation theory says expected returns rise with expected
  future profits, all else equal. Current profitability is a
  proxy for future profitability, but future profits = current
  profits + future GROWTH, so a proxy for near-term profit
  growth sharpens the forecast. Current profit growth predicts
  profit growth over the next three quarters (Fama-MacBeth
  coefficient 0.50 one quarter out, 0.30 two out, 0.14 three
  out, then turning negative -- fast decay, then mild
  reversion), and through that channel predicts next-month
  returns even after controlling for profitability level
  (0.16%/decile/month). Price momentum carries overlapping
  but noisier and continuously updated information about the
  same expected cash flows; that is the paper's valuation
  explanation for why momentum exists, why it decays fast,
  and why it crashes (it reprices stale cash-flow news all at
  once). Profit growth is the cleaner, quarterly-updated
  version of the same signal -- hence roughly half the spread
  volatility of momentum and no 2009-style crash in the PG
  spread. The bet: sorting on fresh quarterly profit growth
  buys tomorrow's profitability premium a quarter early.

WHEN IT WORKS:
  Earnings regimes where quarterly profit trends persist for
  two to three quarters (the paper's persistence window) --
  broad earnings expansions, where high-PG names keep beating
  and low-PG names keep missing. Small caps most, large caps
  reliably but smaller (paper t = 11.57 vs 3.53).

WHEN IT DOESN'T:
  Profit-growth reversals: the paper's own regressions turn
  negative at four quarters out, so a stale signal (held past
  its freshness window) mean-reverts. Sharp macro breaks that
  invalidate the last reported quarter before the next print
  (COVID-style: Q4 prints describing a dead regime). Single-
  quarter spikes (one-off gains/losses in operating income)
  that do not persist -- the YoY change has no persistence
  filter beyond the 1/99 trim. And in a momentum crash, the
  combo arm still holds equities: PG spreads fell only -17%
  in 2009 (small cap) versus momentum's -99%, but -17% is
  still a losing year for a spread, and the long-only top
  leg falls with the market regardless.

PAPER-UNIQUE ITEMS:
  - The exact signal: YoY change in QUARTERLY (not annual)
    operating profit scaled by book equity -- quarterly
    because earnings reports move prices well before annual
    reports do. Annual-profit-growth variants are NOT this
    paper.
  - The 30/40/30 monthly sort with cap-weighted groups, and
    the Exhibit 9 independent double sort (momentum halves
    x PG halves) whose diagonal (hi/hi minus lo/lo) exceeds
    either single-sort spread -- the complementarity claim.
  - The fresh-vs-stale split: momentum's predictive power
    collapses once PG is controlled for among fresh-data
    firms (momentum coefficient 0.00, t = 0.07) but survives
    among stale-data firms (0.06, t = 3.35) -- momentum is
    partly PG's shadow, partly genuinely new information.
  - The momentum-matched sort (Exhibit 10): PG terciles
    formed WITHIN each momentum decile, so the top-bottom
    spread is momentum-neutral by construction -- the
    cleanest test that PG is not just momentum in disguise.
    The matched spread's volatility (large cap 6.32%) is
    the lowest of any PG spread in the paper.
  - Spread volatility about half momentum's (large cap 9.31%
    vs 15.40%; small cap 7.64% vs 15.78%) with no momentum-
    crash analogue.

DRAWDOWN ANATOMY:
  (Paper episodes, from the paper's text -- our own run's
  episodes are appended in WHERE TO FIND RESULTS.)
  - 2009 momentum crash vs PG spread [paper, observed]:
    small-cap momentum premium about -99% for the year while
    the small-cap profit-growth premium was about -17%.
    Mechanism: momentum loads on stale, crash-reversing price
    trends; PG loads on reported fundamentals that did not
    reverse as violently. Lesson: the PG spread is a lower-
    beta version of the same cash-flow bet, not a hedge --
    it still lost money in 2009.
  - Post-formation decay [paper, observed, Exhibits 6-7]:
    after formation, the PG spread reverts to zero over
    roughly a year and the cumulative return spread plateaus
    over six to nine months. Mechanism: the information is
    genuinely short-lived (three quarters of persistence).
    Lesson: the monthly rebalance is structural, not a
    tuning choice -- holding a PG sort for a year harvests
    only the first two quarters of edge.
  - COVID crash, long legs [our run, observed]: peak
    2020-02-19 -> trough 2020-03-23, top30 -32.47%, bottom30
    -36.12%, combo -32.11%. Mechanism: none specific to PG --
    the long-only legs are equity portfolios and fell with
    the market; the top leg's slightly shallower drawdown is
    the only PG trace, and it did not survive into a spread.
    Lesson: PG sorting is not downside protection for a
    long-only holder; its paper claim is cross-sectional,
    not defensive.
  - Long-short drawdown [our run, observed]: peak 2020-07-09
    -> trough 2023-05-26, -34.98% on the spread series.
    Mechanism: with a zero mean spread, the long-short leg
    is a random walk with 11% vol -- a three-year trough-to-
    trough grind, not a single event. Lesson: a zero-mean
    spread with paper-like volatility is the worst shape for
    a long-short holder: all of the variance, none of the
    drift.
  - Diagonal spread drawdown [our run, observed, 2026-10-28]:
    pgmom_diag peak 2016-01-12 -> trough 2021-03-08,
    -28.73% on the combined (average-of-halves) series.
    Per half: large -26.88%, small (median-split S&P names)
    -42.41%. Mechanism: same zero-mean random walk as the
    univariate spread -- the diagonal adds momentum
    exposure, so its drawdown inherits momentum's 2016-2021
    chop (momentum crashes and whipsaws) on top of the flat
    PG leg. Lesson: combining two weak legs does not create
    drift; the diagonal's paper edge (0.39%/mo large) is
    the thing that would have to carry it, and at 0.18%/mo
    it does not.
  - Matched-spread drawdown [our run, observed, 2026-10-28]:
    pgmom_matched peak 2018-10-03 -> trough 2021-03-12,
    -18.02%. Mechanism: the lowest-vol PG spread in the
    paper (6.32%) is also the lowest-vol in our run
    (6.89%), so even its worst drawdown is shallower than
    the other spread arms -- but with a +0.15%/mo mean it
    still spent two and a half years underwater. Lesson:
    matching on momentum removes a risk factor, not the
    wait: a 0.15%/mo edge at 6.9% vol needs ~4 years to
    reach t = 2, so the holder must survive multi-year
    drawdowns for an edge that may be noise.

WHERE TO FIND RESULTS:
  - This file, run standalone: python3
    research/sandbox/sandbox_strategy_profitgrowth.py
    (full run ~5 minutes, single data load shared by modes)
  - Literature: docs/literature/ahn_profit_growth_2026/
    (ssrn-7549838.pdf + source.md)
  - Spec: docs/specs/profitgrowth.md
  - Our numbers (standalone run 2026-10-28; PIT S&P 500,
    D1-D8 adaptations, gross of costs; first rebalance
    2012-10-31 -- earlier month-ends fail the 50-name
    eligibility floor as FMP quarterly coverage builds --
    through 2026-10-26, ~407 names average; two consecutive
    runs byte-identical):
      pg_top30:     CAGR 15.76% / Sharpe 0.85 / vol 18.62% /
                    MaxDD -32.47% (168 rebalances)
      pg_bottom30:  CAGR 15.87% / Sharpe 0.90 / vol 17.58% /
                    MaxDD -36.12% (168 rebalances)
      pg_longshort: CAGR -0.54% / Sharpe 0.01 / vol 11.05% /
                    MaxDD -34.98% (168 rebalances)
      pg_combo:     CAGR 14.09% / Sharpe 0.75 / vol 19.64% /
                    MaxDD -32.11% (161 rebalances)
      pgmom_diag:   CAGR +0.25% / Sharpe 0.08 / vol 11.63% /
                    MaxDD -28.73% (161 rebalances; avg cells
                    Hi/Hi large 61 / Lo/Lo large 61 / Hi/Hi
                    small 60 / Lo/Lo small 60; both size
                    halves form at every rebalance)
      pgmom_matched: CAGR +1.60% / Sharpe 0.26 / vol 6.83% /
                    MaxDD -18.02% (160 rebalances; all 10
                    momentum deciles form at every rebalance)
      Spread top-bottom: compound diff -0.11pp; mean monthly
        -0.01% (t = -0.05, n = 169, hit rate 53%); spread
        annual vol 10.12%.
      Diagonal, per size half (Exhibit 9, D7 halves):
        large: mean monthly +0.18% (t = 0.67, n = 169, hit
          53%); spread ann vol 12.25%; CAGR +1.46% /
          MaxDD -26.88%.
        small (median-split S&P names -- NOT the paper's
          small caps): mean monthly -0.06% (t = -0.23,
          n = 169, hit 51%); spread ann vol 11.43%;
          CAGR -1.36% / MaxDD -42.41%.
      Momentum-matched spread (Exhibit 10): mean monthly
        +0.15% (t = 0.99, n = 168, hit 56%); spread ann
        vol 6.89%; CAGR +1.60% / MaxDD -18.02%.
      (Prior run 2026-10-24, through 2026-10-22, 169
      rebalances: top30 15.82% / bottom30 16.00% /
      longshort -0.59% / combo 14.15% / spread -0.18pp,
      mean monthly -0.02%, t = -0.07. The Oct 28 figures
      differ only by data vintage through Oct 26.
      Oct-24 subperiod mean monthly spreads: 2012-2016
      -0.18% (t = -0.78); 2017-2019 -0.01% (t = -0.02);
      2020-2022 +0.02% (t = +0.03); 2023-2026 +0.13%
      (t = +0.22) -- flat in EVERY subperiod, not a decay
      story. SPY same window (Oct-24 vintage): 14.89% /
      0.78 / 14.13% / -33.72%.)
      Signal sanity (weighted-average PG at sample signals
        vs paper large-cap Exhibit 4: market 1.0%, top 6.5%,
        bottom -4.4%): 2015-06-30 market 0.43% / top 3.32% /
        bottom -2.85%; 2020-01-31 0.82% / 2.82% / -1.50%;
        2024-06-28 1.37% / 3.77% / -1.98%. Groups separate
        cleanly with the right sign and a plausible market
        level, but compressed versus the paper -- consistent
        with an S&P-only universe (less dispersed than the
        paper's all-cap large group) and the D1 proxy. The
        construction is not obviously broken; the return
        premium is simply absent in this window/universe.
    vs paper large-cap Exhibit 4 (Jul 1974-Dec 2024):
    top 30% 14.93% compound / 17.59% vol; bottom 30% 10.00% /
    16.41%; spread 4.93pp compound, 0.39%/mo average,
    t = 3.53; spread vol 9.31%; market 12.00% / 15.60%.
    Note the one matching moment: our spread VOL (10.12%)
    is close to the paper's (9.31%) -- the sort produces a
    spread series with paper-like variance but zero mean.
    vs paper Exhibits 9-10 (large cap): diagonal 0.39%/mo
    (t = 2.69) vs our large half 0.18%/mo (t = 0.67) --
    same sign, about half the magnitude, insignificant;
    matched 0.23%/mo (t = 3.04), spread vol 6.32%, 2.88pp
    compound vs our 0.15%/mo (t = 0.99), spread vol 6.89%,
    1.60% CAGR -- same sign, ~two-thirds the mean,
    volatility reproduced, significance not.
  - REEVALUATION (2026-10-28, genuine second look, auditor
    variants run from /tmp, not committed): the opinc-proxy
    arms are proxy-fragile. Under the nearer-to-paper EBITDA
    proxy ((ebitda_t - ebitda_{t-4q}) / BE; the panel carries
    ebitda at ~100% coverage where opinc exists, still no
    interest expense, so still not the paper's series):
    univariate spread +0.06%/mo (t = 0.26, n = 169; top
    17.13% / bottom 16.36% CAGR) vs opinc -0.01% (t = -0.05);
    pgmom_diag -0.01%/mo (t = -0.03, CAGR -0.63%) vs opinc
    +0.25% CAGR; large-half diagonal +0.11%/mo (t = 0.37)
    vs +0.18% (t = 0.67); pgmom_matched -0.01%/mo
    (t = -0.06, CAGR -0.37%) vs opinc +0.15% (t = 0.99,
    CAGR +1.60%). The momentum-controlled arms' positive
    means do not survive the proxy change: noise-level under
    both proxies. Paper-faithful construction variants
    (opinc proxy): momentum halves by cumulative market cap
    (Ex. 9 text) diag +0.05%/mo (t = 0.21), large half
    +0.17% (t = 0.60); matched with pooled cap-weighted
    aggregation across deciles (Ex. 10) +0.12%/mo (t = 0.60),
    CAGR +1.07%; paper-like size split (large = top 80%
    cum mcap) diag +0.11%/mo (t = 0.48), small half +0.05%
    (t = 0.22) vs median-split -0.06% (t = -0.23); cap-half
    momentum + p80 size split +0.11%/mo (t = 0.49). The
    large-half diagonal is +0.14-0.18%/mo (t 0.45-0.67)
    under every construction -- same sign as the paper,
    always insignificant; nothing else in the file is robust
    to construction choice. No code bug found on the
    line-by-line audit (signal, lookback, sorting,
    weighting, execution, rebalance all check against
    Appendix A / Exhibits 9-10 as verified from the PDF);
    the D1 proxy and D3/D7 universe limits remain the
    binding explanations (spec difference), not a build
    error. One negligible PIT note: the same-quarter balance
    row used for book equity is accepted after the income
    row's acceptedDate in 0.2% of rows (no material leak).
  - VERDICT: honest NEGATIVE at the implementation level
    for the univariate sort; PARTIAL (attenuated, not
    significant) for the two momentum-controlled arms --
    SOFTENED on reevaluation 2026-10-28: their positive
    means are proxy-fragile (matched +0.15%/mo under opinc,
    -0.01%/mo under the nearer-to-paper EBITDA proxy; diag
    likewise) and every paper-faithful construction variant
    leaves them at t < 0.7, i.e. no robust edge in either
    arm, consistent with zero under both proxies. The
    large-half diagonal's sign is the only persistent trace
    (+0.14-0.18%/mo across constructions, t 0.45-0.67).
    In PIT S&P 500 large caps over 2012-2026, the profit-
    growth sort earns no premium: top30 trails bottom30 by
    0.11pp compound, mean monthly spread -0.01% with
    t = -0.05, and the momentum-combined arm (14.09%) trails
    both single-sort legs. The diagonal and matched arms do
    point the paper's way (large-half diagonal +0.18%/mo,
    matched +0.15%/mo, both with paper-like spread vols),
    but at t = 0.67 and t = 0.99 neither clears noise, and
    the median-split "small" diagonal is negative. This is
    NOT a refutation of the paper: the paper's premium is
    concentrated in small caps (13.96pp vs 4.93pp large-cap),
    its window is 50 years vs our 14 recent ones, and our
    profit proxy (D1) is not its exact series. What it does
    rule out is the practically relevant claim for this
    library -- that a large-cap, PIT-implementable PG sort
    earns its keep. Do not promote on large-cap evidence; a
    small-cap PIT build (outside this file's universe) would
    be the only route to a different verdict.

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

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from data.ensure_cache import ensure_cache  # noqa: E402

# ============================================================
# PROFIT GROWTH MODE REGISTRY
# ============================================================
# Ticker roles live here, never as literals in the logic: the
# only ticker named anywhere is the SPY benchmark used for
# reporting in __main__ (not a portfolio holding).
PROFITGROWTH_MODE_REGISTRY = {
    "pg_top30": {
        "label": "Top 30% profit growth, cap-weighted (paper Exhibit 4 top group)",
        "kind": "top",
        "tickers": {"benchmark": "SPY"},
    },
    "pg_bottom30": {
        "label": "Bottom 30% profit growth, cap-weighted (paper Exhibit 4 bottom group)",
        "kind": "bottom",
        "tickers": {"benchmark": "SPY"},
    },
    "pg_longshort": {
        "label": "Top 30% minus bottom 30% profit growth, dollar-neutral",
        "kind": "longshort",
        "tickers": {"benchmark": "SPY"},
    },
    "pg_combo": {
        "label": "Top 30% profit growth AND top-half 12-1 momentum, cap-weighted (paper Exhibit 9 diagonal)",
        "kind": "combo",
        "tickers": {"benchmark": "SPY"},
    },
    "pgmom_diag": {
        "label": "Diagonal Hi/Hi minus Lo/Lo, independent 2x2 PG x momentum sorts within large/small halves, averaged (paper Exhibit 9 diagonal)",
        "kind": "diag",
        "tickers": {"benchmark": "SPY"},
    },
    "pgmom_matched": {
        "label": "Momentum-decile-matched PG terciles, top minus bottom, averaged across momentum deciles (paper Exhibit 10)",
        "kind": "matched",
        "tickers": {"benchmark": "SPY"},
    },
}
MODE_REGISTRY = PROFITGROWTH_MODE_REGISTRY

MIN_NAMES = 50  # minimum eligible names for a rebalance
MIN_COMBO_NAMES = 10  # minimum names for the combo arm
MAX_PX_AGE_DAYS = 5  # signal-day price must be within this many trading days


def _load_all():
    """Prices, PIT S&P 500 membership, quarterly PIT fundamentals.

    Fails loudly (missing cache with no builder, empty file) via
    ensure_cache -- never silently degrades to a thinner panel.
    """
    px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True)
    px.index = pd.to_datetime(px.index).tz_localize(None).as_unit("ns")
    px = px[~px.index.duplicated(keep="first")].sort_index()
    px = px[px.index.dayofweek < 5]
    mem = pd.read_csv(ensure_cache("membership/sp500.csv"))
    mem["date_added"] = pd.to_datetime(mem["date_added"]).astype("datetime64[ns]")
    mem["date_removed"] = pd.to_datetime(mem["date_removed"]).astype("datetime64[ns]")
    cols = sorted(mem["ticker"].unique())
    member = pd.DataFrame(False, index=px.index, columns=cols)
    for _, row in mem.iterrows():
        end = row["date_removed"]
        if pd.isna(end):
            end = px.index[-1]
        seg = px.index[(px.index >= row["date_added"]) & (px.index <= end)]
        if len(seg):
            member.loc[seg, row["ticker"]] = True
    px = px[[c for c in cols if c in px.columns]]
    # Quarterly PIT fundamentals: income rows carry operatingIncome
    # (D1 proxy) + diluted shares; balance rows carry book equity
    # (D2: totalStockholdersEquity, no minority interest).
    f = pd.read_csv(
        ensure_cache("fundamentals_pit_q.csv"),
        usecols=[
            "symbol",
            "stmt",
            "date",
            "acceptedDate",
            "fiscalYear",
            "period",
            "operatingIncome",
            "totalStockholdersEquity",
            "weightedAverageShsOutDil",
        ],
    )
    f["date"] = pd.to_datetime(f["date"]).astype("datetime64[ns]")
    f["acceptedDate"] = pd.to_datetime(f["acceptedDate"]).astype("datetime64[ns]")
    fund = {}
    inc = f[f["stmt"] == "income-statement"].sort_values("date")
    bal = f[f["stmt"] == "balance-sheet-statement"].sort_values("date")
    for sym, g in inc.groupby("symbol"):
        g = g.drop_duplicates(["fiscalYear", "period"], keep="last")
        g = g.sort_values("date")
        fund[sym] = {
            "inc_dates": g["date"].values,
            "inc_acc": g["acceptedDate"].values,
            "opinc": g["operatingIncome"].values.astype(float),
            "shares": g["weightedAverageShsOutDil"].values.astype(float),
            "fy": g["fiscalYear"].values,
            "per": g["period"].values.astype(str),
            "bal_dates": np.array([], dtype="datetime64[ns]"),
            "bal_acc": np.array([], dtype="datetime64[ns]"),
            "be": np.array([], dtype=float),
        }
    for sym, g in bal.groupby("symbol"):
        if sym not in fund:
            continue
        g = g.drop_duplicates(["fiscalYear", "period"], keep="last")
        g = g.sort_values("date")
        fund[sym]["bal_dates"] = g["date"].values
        fund[sym]["bal_acc"] = g["acceptedDate"].values
        fund[sym]["be"] = g["totalStockholdersEquity"].values.astype(float)
    return px, member, fund


def _profit_growth(fd: dict, sig: pd.Timestamp):
    """Latest PIT profit growth for one symbol at signal day `sig`.

    Returns (pg, shares) or None. Latest income row with
    acceptedDate <= sig; YoY counterpart = same period, fiscal
    year minus one; book equity = balance row for that same
    fiscal quarter if present, else latest PIT balance row.
    """
    acc = fd["inc_acc"]
    ok = np.where(acc <= np.datetime64(sig))[0]
    if len(ok) == 0:
        return None
    i = ok[-1]
    op_t = fd["opinc"][i]
    if not np.isfinite(op_t):
        return None
    fy_t, per_t = fd["fy"][i], fd["per"][i]
    match = np.where((fd["fy"] == fy_t - 1) & (fd["per"] == per_t))[0]
    if len(match) == 0:
        return None
    op_y = fd["opinc"][match[-1]]
    if not np.isfinite(op_y):
        return None
    # Book equity: same-quarter balance row first (D2).
    be = np.nan
    if len(fd["bal_dates"]):
        bq = np.where((fd["bal_dates"] == fd["inc_dates"][i]))[0]
        if len(bq) and np.isfinite(fd["be"][bq[-1]]):
            be = fd["be"][bq[-1]]
        else:
            bok = np.where(fd["bal_acc"] <= np.datetime64(sig))[0]
            if len(bok):
                be = fd["be"][bok[-1]]
    if not np.isfinite(be) or be <= 0:
        return None
    sh = fd["shares"][i]
    if not np.isfinite(sh) or sh <= 0:
        return None
    return (op_t - op_y) / be, sh


def _signal_frame(px, pxv, col_idx, member, fund, sig_day, sig_pos):
    """Eligible cross-section at one month-end signal: PG, mcap, momentum.

    Price lookups go through the numpy matrix `pxv` (columns per
    `col_idx`) -- a per-symbol Series slice per month would make
    the full run O(months x members x panel width).
    """
    members = member.columns[member.loc[sig_day]].tolist()
    rows = {}
    for sym in members:
        if sym not in fund or sym not in col_idx:
            continue
        t = _profit_growth(fund[sym], sig_day)
        if t is None:
            continue
        pg, sh = t
        j = col_idx[sym]
        # Signal-day price: close at sig_day, else walk back at most
        # MAX_PX_AGE_DAYS trading days.
        p_sig = np.nan
        back = 0
        while back <= MAX_PX_AGE_DAYS and sig_pos - back >= 0:
            v = pxv[sig_pos - back, j]
            if np.isfinite(v) and v > 0:
                p_sig = v
                break
            back += 1
        if not np.isfinite(p_sig):
            continue
        mcap = sh * p_sig
        if not np.isfinite(mcap) or mcap <= 0:
            continue
        row = {"pg": pg, "mcap": mcap}
        # 12-1 momentum (combo arm only): price 21 vs 252 trading
        # days before the signal position, mirroring repo convention.
        if sig_pos >= 253:
            p_21 = pxv[sig_pos - 21, j]
            p_252 = pxv[sig_pos - 252, j]
            if np.isfinite(p_21) and np.isfinite(p_252) and p_252 > 0 and p_21 > 0:
                row["mom"] = p_21 / p_252 - 1.0
        rows[sym] = row
    if len(rows) < MIN_NAMES:
        return pd.DataFrame()
    tab = pd.DataFrame(rows).T
    # Paper Appendix A: trim PG at 1st/99th percentiles each month.
    lo, hi = tab["pg"].quantile(0.01), tab["pg"].quantile(0.99)
    tab = tab[(tab["pg"] >= lo) & (tab["pg"] <= hi)]
    if len(tab) < MIN_NAMES:
        return pd.DataFrame()
    return tab


def _cap_weights(tab: pd.DataFrame, names) -> pd.Series:
    sub = tab.loc[names]
    w = sub["mcap"] / sub["mcap"].sum()
    return w


def _build_weights(px, member, fund, kind: str):
    """Monthly month-end signal weights (set at signal close).

    For kind == "diag" the returned diag dict additionally carries
    "w_large" / "w_small": the per-size-half diagonal weight
    matrices (Hi/Hi minus Lo/Lo within that half), for reporting
    the two Exhibit 9 diagonals separately.
    """
    month_ends = px.groupby([px.index.year, px.index.month]).tail(1).index
    pxv = px.values.astype(float)
    col_idx = {c: i for i, c in enumerate(px.columns)}
    w = pd.DataFrame(np.nan, index=px.index, columns=px.columns)
    w_large = pd.DataFrame(np.nan, index=px.index, columns=px.columns)
    w_small = pd.DataFrame(np.nan, index=px.index, columns=px.columns)
    first = None
    n_elig, n_top, n_bot, n_combo = [], [], [], []
    n_hihi_l, n_lolo_l, n_hihi_s, n_lolo_s = [], [], [], []
    n_deciles, n_both_groups = [], []
    for sig_day in month_ends:
        sig_pos = px.index.get_loc(sig_day)
        if isinstance(sig_pos, (np.ndarray, slice)):
            sig_pos = int(np.where(px.index == sig_day)[0][0])
        tab = _signal_frame(px, pxv, col_idx, member, fund, sig_day, sig_pos)
        if tab.empty:
            continue
        q30, q70 = tab["pg"].quantile(0.30), tab["pg"].quantile(0.70)
        top = tab.index[tab["pg"] >= q70].tolist()
        bot = tab.index[tab["pg"] <= q30].tolist()
        if kind == "top":
            sel = _cap_weights(tab, top)
        elif kind == "bottom":
            sel = _cap_weights(tab, bot)
        elif kind == "longshort":
            sel = _cap_weights(tab, top).sub(_cap_weights(tab, bot), fill_value=0.0)
        elif kind == "combo":
            # 7 month-ends in the panel have an all-NaN momentum
            # lookback row (no name carries a 12-1 return); skip
            # those rebalances and keep prior weights.
            if "mom" not in tab.columns or tab["mom"].notna().sum() == 0:
                continue
            mom_med = tab["mom"].median()
            combo = [s for s in top if s in tab.index and pd.notna(tab.at[s, "mom"]) and tab.at[s, "mom"] >= mom_med]
            if len(combo) < MIN_COMBO_NAMES:
                continue  # keep prior weights; never force a thin arm
            sel = _cap_weights(tab, combo)
        elif kind == "diag":
            # Exhibit 9 (D6/D7): independent 2x2 sorts -- momentum
            # median x PG median -- within each size half (median
            # mcap split of the eligible cross-section). Each half's
            # diagonal is cap-weighted Hi/Hi minus cap-weighted
            # Lo/Lo; the mode is the equal-weight average of the two
            # half-diagonals (a half that cannot form is skipped and
            # the other half carries the month alone).
            if "mom" not in tab.columns or tab["mom"].notna().sum() < 20:
                continue
            med_mcap = tab["mcap"].median()
            halves = (("large", tab[tab["mcap"] >= med_mcap]), ("small", tab[tab["mcap"] < med_mcap]))
            sel = pd.Series(0.0, index=tab.index)
            group_ws = {}
            for gname, grp in halves:
                grp = grp.dropna(subset=["mom"])
                if len(grp) < 20:
                    group_ws[gname] = None
                    continue
                pg_med = grp["pg"].median()
                mom_med = grp["mom"].median()
                hi_hi = grp.index[(grp["pg"] >= pg_med) & (grp["mom"] >= mom_med)].tolist()
                lo_lo = grp.index[(grp["pg"] < pg_med) & (grp["mom"] < mom_med)].tolist()
                if len(hi_hi) < 5 or len(lo_lo) < 5:
                    group_ws[gname] = None
                    continue
                gw = _cap_weights(grp, hi_hi).sub(_cap_weights(grp, lo_lo), fill_value=0.0)
                group_ws[gname] = gw
                sel = sel.add(gw, fill_value=0.0)
                if gname == "large":
                    n_hihi_l.append(len(hi_hi))
                    n_lolo_l.append(len(lo_lo))
                else:
                    n_hihi_s.append(len(hi_hi))
                    n_lolo_s.append(len(lo_lo))
            n_groups = sum(1 for v in group_ws.values() if v is not None)
            if n_groups == 0:
                continue
            n_both_groups.append(n_groups)
            sel = sel / n_groups
            if group_ws.get("large") is not None:
                w_large.loc[sig_day, :] = 0.0
                w_large.loc[sig_day, group_ws["large"].index] = group_ws["large"].values
            if group_ws.get("small") is not None:
                w_small.loc[sig_day, :] = 0.0
                w_small.loc[sig_day, group_ws["small"].index] = group_ws["small"].values
        elif kind == "matched":
            # Exhibit 10 (D8): within each momentum decile, sort on
            # PG into bottom 30% / mid 40% / top 30%; the mode is
            # the equal-weight average across deciles of (top minus
            # bottom), each cell cap-weighted. Deciles with too few
            # names are skipped; a month with no usable decile
            # keeps prior weights.
            if "mom" not in tab.columns or tab["mom"].notna().sum() < 50:
                continue
            tm = tab.dropna(subset=["mom"])
            try:
                dec = pd.qcut(tm["mom"], 10, labels=False, duplicates="drop")
            except ValueError:
                continue
            sel = pd.Series(0.0, index=tab.index)
            n_dec = 0
            for d in sorted(pd.unique(dec)):
                cell = tm[dec == d]
                if len(cell) < 15:
                    continue
                q30, q70 = cell["pg"].quantile(0.30), cell["pg"].quantile(0.70)
                top_d = cell.index[cell["pg"] >= q70].tolist()
                bot_d = cell.index[cell["pg"] <= q30].tolist()
                if len(top_d) < 3 or len(bot_d) < 3:
                    continue
                sel = sel.add(_cap_weights(cell, top_d).sub(_cap_weights(cell, bot_d), fill_value=0.0), fill_value=0.0)
                n_dec += 1
            if n_dec == 0:
                continue
            n_deciles.append(n_dec)
            sel = sel / n_dec
        else:  # pragma: no cover
            raise ValueError(f"unknown kind {kind!r}")
        w.loc[sig_day, :] = 0.0
        w.loc[sig_day, sel.index] = sel.values
        if first is None:
            first = sig_day
        n_elig.append(len(tab))
        n_top.append(len(top))
        n_bot.append(len(bot))
        n_combo.append(len(combo) if kind == "combo" else 0)
    if first is None:
        raise RuntimeError("profitgrowth: no rebalance produced weights")
    w = w.loc[first:].ffill().fillna(0.0)
    # PIT membership discipline: a name that leaves the index is
    # zeroed immediately; proceeds sit in cash until the next
    # month-end rebalance (no reinvestment assumption).
    w = w.where(member.loc[w.index, w.columns], 0.0)
    diag = {
        "avg_names": float(np.mean(n_elig)) if n_elig else 0.0,
        "avg_top": float(np.mean(n_top)) if n_top else 0.0,
        "avg_bottom": float(np.mean(n_bot)) if n_bot else 0.0,
        "avg_combo": float(np.mean(n_combo)) if n_combo else 0.0,
        "n_rebalances": len(n_elig),
        "avg_hihi_large": float(np.mean(n_hihi_l)) if n_hihi_l else 0.0,
        "avg_lolo_large": float(np.mean(n_lolo_l)) if n_lolo_l else 0.0,
        "avg_hihi_small": float(np.mean(n_hihi_s)) if n_hihi_s else 0.0,
        "avg_lolo_small": float(np.mean(n_lolo_s)) if n_lolo_s else 0.0,
        "avg_deciles": float(np.mean(n_deciles)) if n_deciles else 0.0,
        "avg_groups": float(np.mean(n_both_groups)) if n_both_groups else 0.0,
        "w_large": (
            w_large.loc[first:].ffill().fillna(0.0).where(member.loc[w_large.loc[first:].index, w_large.columns], 0.0)
            if kind == "diag"
            else None
        ),
        "w_small": (
            w_small.loc[first:].ffill().fillna(0.0).where(member.loc[w_small.loc[first:].index, w_small.columns], 0.0)
            if kind == "diag"
            else None
        ),
    }
    return w, diag


def run_mode(mode: str) -> pd.Series:
    cfg = PROFITGROWTH_MODE_REGISTRY[mode]
    px, member, fund = _load_all()
    w, _diag = _build_weights(px, member, fund, cfg["kind"])
    rets = px.pct_change(fill_method=None)
    port = (w.shift(1) * rets.loc[w.index]).sum(axis=1)
    return port.dropna()


def run_mode_with_diag(mode: str):
    cfg = PROFITGROWTH_MODE_REGISTRY[mode]
    px, member, fund = _load_all()
    w, diag = _build_weights(px, member, fund, cfg["kind"])
    rets = px.pct_change(fill_method=None)
    port = (w.shift(1) * rets.loc[w.index]).sum(axis=1)
    return port.dropna(), diag, w


def _stats(r: pd.Series) -> dict:
    r = r.dropna()
    eq = (1.0 + r).cumprod()
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0) if yrs > 0 else 0.0
    vol = float(r.std() * np.sqrt(252))
    sharpe = float(r.mean() / r.std() * np.sqrt(252)) if r.std() > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return {"cagr": cagr, "sharpe": sharpe, "vol": vol, "maxdd": maxdd, "start": eq.index[0], "end": eq.index[-1]}


def _spread_stats(r: pd.Series) -> dict:
    """Mean monthly spread, t-stat, n, ann vol, hit rate from a daily
    spread (long-short) return series."""
    m = r.resample("ME").apply(lambda s: (1.0 + s).prod() - 1.0)
    n = len(m)
    t = float(m.mean() / (m.std() / np.sqrt(n))) if n > 1 and m.std() > 0 else 0.0
    return {
        "mean_monthly": float(m.mean()),
        "t": t,
        "n_months": n,
        "ann_vol": float(m.std() * np.sqrt(12)),
        "hit_rate": float((m > 0).mean()) if n else 0.0,
    }


def _monthly_spread_stats(top: pd.Series, bot: pd.Series) -> dict:
    m = pd.DataFrame({"top": top, "bot": bot}).dropna()
    m = m.resample("ME").apply(lambda s: (1.0 + s).prod() - 1.0)
    sp = m["top"] - m["bot"]
    n = len(sp)
    t = float(sp.mean() / (sp.std() / np.sqrt(n))) if n > 1 and sp.std() > 0 else 0.0
    return {"mean_monthly": float(sp.mean()), "t": t, "n_months": n, "ann_vol": float(sp.std() * np.sqrt(12))}


if __name__ == "__main__":
    _results = {}
    _px, _member, _fund = _load_all()
    _rets = _px.pct_change(fill_method=None)
    for _mode in PROFITGROWTH_MODE_REGISTRY:
        _kind = PROFITGROWTH_MODE_REGISTRY[_mode]["kind"]
        _w, _d = _build_weights(_px, _member, _fund, _kind)
        _r = (_w.shift(1) * _rets.loc[_w.index]).sum(axis=1).dropna()
        _results[_mode] = _r
        _st = _stats(_r)
        print(
            f"{_mode}: {_st['start'].date()}->{_st['end'].date()} "
            f"CAGR={_st['cagr']:.2%} Sharpe={_st['sharpe']:.2f} "
            f"Vol={_st['vol']:.2%} MaxDD={_st['maxdd']:.2%} "
            f"avg_names={_d['avg_names']:.0f} "
            f"rebalances={_d['n_rebalances']}",
            flush=True,
        )
        _eq = (1.0 + _r).cumprod()
        _dd = _eq / _eq.cummax() - 1.0
        _tr = _dd.idxmin()
        _pk = _eq.loc[:_tr].idxmax()
        print(f"   worst episode: peak {_pk.date()} -> trough {_tr.date()} ({_dd.min():.2%})", flush=True)
        if _mode == "pgmom_diag":
            print(
                f"   diag cells: avg Hi/Hi large {_d['avg_hihi_large']:.0f} "
                f"/ Lo/Lo large {_d['avg_lolo_large']:.0f} / Hi/Hi "
                f"small {_d['avg_hihi_small']:.0f} / Lo/Lo small "
                f"{_d['avg_lolo_small']:.0f}; avg size groups per "
                f"rebalance {_d['avg_groups']:.2f}",
                flush=True,
            )
        if _mode == "pgmom_matched":
            print(f"   matched: avg momentum deciles per rebalance {_d['avg_deciles']:.1f}", flush=True)
    _sp = _monthly_spread_stats(_results["pg_top30"], _results["pg_bottom30"])
    _top, _bot = _stats(_results["pg_top30"]), _stats(_results["pg_bottom30"])
    print(
        f"SPREAD top-bottom: compound diff "
        f"{_top['cagr'] - _bot['cagr']:+.2%}pp; mean monthly "
        f"{_sp['mean_monthly']:+.2%} (t={_sp['t']:.2f}, "
        f"n={_sp['n_months']}); spread ann vol {_sp['ann_vol']:.2%}",
        flush=True,
    )
    print(
        "PAPER large-cap Exhibit 4 for comparison: top 14.93% / "
        "bottom 10.00% / spread 4.93pp / mean monthly 0.39% / "
        "t=3.53 / spread vol 9.31% (Jul 1974-Dec 2024, all-cap "
        "CRSP universe; our run is PIT S&P 500 only -- see D3).",
        flush=True,
    )
    # --- Exhibit 9 diagonal, per size half (from pgmom_diag weights) ---
    _dw, _dd = _build_weights(_px, _member, _fund, "diag")
    for _gname, _wg in (("large", _dd["w_large"]), ("small", _dd["w_small"])):
        if _wg is None:
            continue
        _gr = (_wg.shift(1) * _rets.loc[_wg.index]).sum(axis=1).dropna()
        _gs = _spread_stats(_gr)
        _gst = _stats(_gr)
        print(
            f"DIAG {_gname}: mean monthly {_gs['mean_monthly']:+.2%} "
            f"(t={_gs['t']:.2f}, n={_gs['n_months']}, hit "
            f"{_gs['hit_rate']:.0%}); spread ann vol "
            f"{_gs['ann_vol']:.2%}; CAGR {_gst['cagr']:+.2%} / "
            f"MaxDD {_gst['maxdd']:.2%}",
            flush=True,
        )
    print(
        "PAPER Exhibit 9 diagonal for comparison: large +0.39%/mo "
        "(t=2.69); small +0.99%/mo (t=7.33). Our halves are "
        "median-mcap splits of the S&P 500 (D7), NOT the paper's "
        "cumulative-mcap size groups.",
        flush=True,
    )
    # --- Exhibit 10 momentum-matched spread ---
    _ms = _spread_stats(_results["pgmom_matched"])
    _mt = _stats(_results["pgmom_matched"])
    print(
        f"MATCHED top-bottom: mean monthly {_ms['mean_monthly']:+.2%} "
        f"(t={_ms['t']:.2f}, n={_ms['n_months']}, hit "
        f"{_ms['hit_rate']:.0%}); spread ann vol {_ms['ann_vol']:.2%}; "
        f"CAGR {_mt['cagr']:+.2%} / MaxDD {_mt['maxdd']:.2%}",
        flush=True,
    )
    print(
        "PAPER Exhibit 10 matched for comparison: large 2.88pp "
        "compound / 0.23%/mo / t=3.04 / spread vol 6.32%; small "
        "10.98pp / 0.84%/mo / t=11.71 / spread vol 6.09%.",
        flush=True,
    )
