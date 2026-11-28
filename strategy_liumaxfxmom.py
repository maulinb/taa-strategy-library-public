#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Yi Liu, "How to Maximize Momentum Returns in Foreign
    Exchange Markets?", Journal of International Money and Finance
    164(C), 2026, article 103566. DOI: 10.1016/j.jimonfin.2026.
    103566. PII: S0261560626000513. Affiliation: Southwestern
    University of Finance and Economics, Chengdu, China.
  - Working-paper version READ AND VALIDATED AGAINST HERE: SSRN
    5321067, posted 26 Jun 2025, 45 pages (PDF verified complete:
    pdfinfo 45 pages, 436,596 bytes; pdftotext extracts all 45
    pages including Tables 1-9 and Internet Appendix Tables A1-A3;
    saved as docs/literature/liu_maximize_fx_momentum_2026/
    ssrn-5321067.pdf). The preprint states on its title page "This
    preprint research paper has not been peer reviewed."
  - Replication status: LABELED RECONSTRUCTION (subset, see
    deviations D1-D8 below). No Bloomberg forwards, no 42-currency
    panel, no transaction-cost data in the repo.
  - Paper spec (extracted from the SSRN full text, NOT the abstract):
    * Universe/sample: 42 countries vs USD, January 2000 to
      December 2024, Bloomberg spot + 1-month forward + interest
      rates, end-of-month figures. The 42: Australia, Austria,
      Belgium, Bulgaria, Canada, Croatia, Cyprus, Czech Republic,
      Denmark, Euro area, Finland, France, Germany, Greece, Hong
      Kong, Hungary, Ireland, Israel, Italy, Iceland, Japan, Kuwait,
      Malaysia, Mexico, Netherlands, New Zealand, Norway,
      Philippines, Poland, Portugal, Russia, Saudi Arabia,
      Singapore, Slovakia, Slovenia, South Africa, South Korea,
      Spain, Sweden, Switzerland, Thailand, United Kingdom.
    * Currency excess return (paper Eqs. 2-3, covered-interest-
      parity form): rx_{t+k} = f_{t,t+k} - s_{t+k}, i.e. the forward
      discount minus the realised spot move; approximately the
      interest differential minus spot depreciation. Sorting
      variable: average excess return over the past p months
      (p = 1, 3, 6, 12 tested; p = 6 adopted as primary).
    * Baseline MOM: each month-end, sort currencies into TERTILES
      on past-6-month excess returns (T1 = Losers, T3 = Winners,
      "one-third of all available currencies in a given month");
      equal-weighted tertile legs; MOM = Winners - Losers;
      portfolios re-balanced monthly; holding periods h = 1, 3, 6,
      12, 18, 24 months examined. Headline holding window: months
      1-6 after formation, then months 7-12 (reversal window).
    * Double sort (paper Sec. 3.2): each month, winners/losers from
      the 6-month sort; WITHIN each group, a second sort on a
      characteristic (realized volatility, skewness, kurtosis,
      idiosyncratic volatility), median split into Low (bottom
      half) / High (top half). The traded double-sorted portfolio
      is Winner_High MINUS Loser_Low (paper p. 15-16 and every
      Table 5/8/9 caption agree on this direction: long the
      high-characteristic winners, short the low-characteristic
      losers). All characteristics are computed from DAILY excess
      returns. Idiosyncratic volatility = std of residuals from a
      Fama-French three-factor model on daily excess returns.
      Realized volatility (paper Eq. 4, Della Corte et al. 2016):
      prose says "the square root of the sum of squared daily
      excess returns over the past month" while the printed
      equation omits the square root; the two rank identically,
      so the sort is unaffected (this build uses sqrt of the sum,
      per the prose).
    * Realized-momentum / contrarian decomposition (Conrad &
      Yavuz 2016 method, paper Sec. 3.1): past winners/losers that
      stay in extreme tertiles over months 1-6 form the "realized
      momentum" portfolio; those that flip form the "contrarian"
      portfolio. Table 3: 52% of past winners stay winners and 52%
      of past losers stay losers in months 7-12 (vs a 50% random
      benchmark); among realized-momentum pairs only 46% reverse
      in months 7-12 vs 53% among contrarian pairs -- momentum and
      reversal come from DISTINCT subsets, not the same pairs.
    * Recessions (paper Sec. 4, NBER dates): Mar 2001-Nov 2001,
      Dec 2007-Jun 2009, Feb 2020-Apr 2020.
    * Costs: NONE stated anywhere in the paper (no bid-ask, no
      transaction-cost adjustment; grep of the full text finds no
      cost discussion). All paper numbers are therefore GROSS.
    * Headline published numbers (SSRN text; means in % per month;
      t-stats Newey-West; "Sharp Ratio" as PRINTED -- see the
      Sharpe-convention warning below):
      - Table 2, baseline MOM, 6-month formation: h=1: 0.115
        (t 1.060); h=3: 0.094 (t 1.540); h=6: 0.134*** (t 2.985,
        std 0.759, printed Sharpe 2.111); h=12: 0.062** (t 2.037);
        h=18: 0.020 (t 1.489); h=24: -0.015 (t -1.301). Formation
        p=1 and p=12 give NO significant returns; p=3 resembles
        p=6 with lower profitability (Internet App. A1-A3).
      - Table 5, double sorts, months 1-6 / months 7-12:
        ivol 0.147** (t 2.601) / -0.038; skewness 0.188*** (t 3.148)
        / 0.012; kurtosis 0.195*** (t 2.999) / 0.034; realized vol
        0.147** (t 2.264) / 0.063. Text: vol/ivol offer "limited
        improvements" over the 0.134 baseline; skew/kurt are "the
        highest" and cut the months 7-12 reversal to ~zero.
      - Table 4, realized-momentum legs, months 1-6: future
        winners +0.733*** (t 13.715), future losers -0.416***
        (t -6.801); months 7-12: +0.357*** / -0.002 (n.s.).
      - Tables 8-9, recessions: 2001 strong (standard MOM months
        1-6: +0.764***; ivol double sort +1.048***); 2007-09 ~zero
        for every variant (standard +0.030, n.s.); 2020 negative
        for every variant (standard -0.241***; kurtosis double
        sort -0.684**; skew sort "pronounced drawdowns" in 2020
        per the text). Double sorts do NOT rescue recessions.
    * SHARPE-CONVENTION WARNING (verified arithmetically from
      Tables 2 and 5): the paper's printed "Sharp Ratio" equals
      12 x mean / std, NOT sqrt(12) x mean / std. Check: Table 2
      h=6: 12 x 0.134 / 0.759 = 2.118 ~= printed 2.111 (rounding);
      Table 5 skewness: 12 x 0.188 / 1.002 = 2.251 ~= printed
      2.254. The conventional annualized Sharpe is therefore the
      printed figure divided by sqrt(12): baseline MOM 2.111 /
      3.464 = 0.61; skewness 2.254 / 3.464 = 0.65; kurtosis 2.147 /
      3.464 = 0.62. This build reports BOTH: "paper_sharpe"
      (12 x mean/std, comparable to the paper) and "sharpe"
      (sqrt(12) x mean/std, comparable to the rest of the
      library). Anyone quoting the paper's 2.11 as an annualized
      Sharpe is overstating it ~3.5x.
    * VERSION DISCREPANCY -- READ THIS BEFORE QUOTING THE
      RECESSION CLAIM: the SSRN abstract and SSRN full text (§4,
      Tables 8-9) say recession performance is INCONSISTENT and
      double sorts give NO reliable improvement in recessions
      ("no improvement from strategy adjustments"; "do not
      consistently outperform the standard momentum portfolio
      during recessions"). The PUBLISHED JIMF abstract (RePEc)
      says the OPPOSITE: double-sorted strategies show
      "consistent performance during recessions, with robust
      improvement no matter when investors form their
      portfolios." The published version presumably supersedes,
      but this build validates ONLY against the SSRN text actually
      read (the SSRN recession finding: inconsistent, no rescue).
      Do NOT cite this build as evidence for the published
      abstract's recession claim -- the two versions contradict
      each other and only the SSRN one was verified here.
  - Our deviations (LABELED RECONSTRUCTION, all loud):
    D1 SUBSET: 10 G10 currencies (AUD, CAD, CHF, DKK, EUR, GBP,
       JPY, NOK, NZD, SEK vs USD) instead of 42. Tertiles of 10 =
       3 losers / 4 middle / 3 winners; double-sort legs hold 2
       names each (median-inclusive halves of 3, see D5). The
       paper's mechanism (avoiding reversal-prone names) is
       breadth-hungry, so our levels are expected BELOW the
       paper's and our t-stats weaker; the testable claim on this
       subset is the ORDERING (skew/kurt double sorts >= baseline
       MOM in months 1-6, and months 7-12 nearer zero than the
       baseline's reversal) plus the vol-control failure.
    D2 FORWARDS -> CIP PROXY: no forward history is freely
       available. Forward discount f - s is proxied by the FRED
       3-month interbank rate differential (foreign - US, monthly),
       exactly as in root strategy_fxcondmom.py and sandbox
       fxmvfactors: monthly carry accrual = (i_f - i_US) / 100 /
       12, using rates at the PRIOR month-end (paper timing:
       rx_t = f_{t-1} - s_t). CIP deviations (post-GFC basis) add
       noise to rx and to the sort.
    D3 SPOT: FRED DEX daily (USD per foreign unit), not Bloomberg.
       Monthly spot = last daily observation of the month.
    D4 COSTS: GROSS, as in the paper (no cost data either side) --
       but note our monthly-rebalanced overlapping book turns over
       far more than a single 6-month hold, so gross flatters us
       relative to any net implementation.
    D5 MEDIAN-INCLUSIVE HALVES: with 3-name winner/loser groups, a
       strict median split is undefined. Winner_High = winners
       with characteristic >= the winners' median (2 of 3);
       Loser_Low = losers with characteristic <= the losers'
       median (2 of 3). For even-sized groups this is exactly the
       paper's halves. The median currency is INCLUDED in the
       traded leg on its side, never double-counted (legs are
       disjoint: winners vs losers).
    D6 CHARACTERISTIC WINDOW (the paper's one genuine gap): the
       text prints a window ONLY for realized volatility ("over
       the past month") and says only "all factors are calculated
       using daily excess returns" for the rest. PRIMARY modes use
       the past-calendar-month daily window for ALL four
       characteristics (the parallel reading: one estimation
       window, the only one printed). SENSITIVITY modes mom_skew6m
       / mom_kurt6m use trailing 126 trading days (~6 months) for
       skew/kurt, to test whether the result is a window artefact.
       Kurtosis on ~21 daily observations is extremely noisy; if
       the paper in fact used a longer window, the primary kurt
       mode understates the paper's estimator quality.
    D7 IVOL PROXY: Fama-French daily factors are not in the repo
       cache, so ivol = std of residuals from an OLS of each
       currency's daily excess returns on the cross-sectional
       mean daily excess return (the dollar-factor analogue) over
       the same window. Labeled proxy, not the paper's FF3 ivol.
    D8 SAMPLE WINDOW: the panel is restricted to the paper's Jan
       2000-Dec 2024 sample (caches reach further back, but those
       years are excluded). JPY 3-month rates start Apr 2002 in
       the FRED cache, so JPY is unavailable before then: first
       formation month-end is Jun 2000 on 9 currencies, JPY joins
       formations ending Oct 2002. Paper-style validation uses
       formations whose full holding window lies inside Dec 2024
       (mom1_6 formations to Jun 2024, mom7_12 to Dec 2023).
  - Validation: run_validation() tests the paper's central claims
    on the paper-style series (formation-month average monthly
    return over holding months 1-6 and 7-12): (i) baseline MOM
    months 1-6 mean > 0; (ii) skew/kurt double sorts beat baseline
    in months 1-6; (iii) skew/kurt months 7-12 nearer zero than
    baseline; (iv) vol double sort does NOT beat baseline by a
    comparable margin (the paper's failing control). Levels are
    NOT expected to match (10 vs 42 currencies, CIP proxy). See
    WHERE TO FIND RESULTS for measured numbers.
  - Runner contract: run() returns an AlgoResult with monthly
    price relatives X = exp(monthly log excess return) per G10
    currency and overlapping-book weights B decided at each
    month-end (mean across the 6 cohorts formed in the prior 6
    months, longs +1/n, shorts -1/n, dollar-neutral). Returns
    rebuilt from B/X via (B.shift(1) * (X - 1)).sum(axis=1) match
    the mode's own returns (see WHERE TO FIND RESULTS for the
    per-mode B/X check). The mom_vol mode is KEPT in the registry
    as the paper's control even though it fails on this subset --
    it is labeled as failing, not dropped silently.

ALGORITHM INTUITION:
  Currency momentum is a cross-sectional trend: past-6-month
  winners keep winning for about six more months, then the trade
  decays into reversal. The paper's twist is that momentum and
  reversal are NOT the same trade unwinding -- they live in
  different currencies. So instead of timing the exit, FILTER the
  entry: within winners, keep only the high-skewness /
  high-kurtosis names (fat right tails, crash-prone upside -- the
  names whose trends are driven by persistent, jumpy moves rather
  than smooth drift), and within losers, short only the
  low-skewness / low-kurtosis names (the names with no crash
  optionality left). The bet: higher moments proxy for the
  behavioural/liquidity substrate that sustains a trend (or its
  absence), so conditioning on them keeps the momentum names that
  persist and drops the ones that mean-revert. Volatility, by
  contrast, is too blunt -- it tags both persistent trends and
  imminent unwinds -- which is why the vol double sort fails to
  improve on baseline in the paper.

WHEN IT WORKS:
  Trending FX regimes with dispersed cross-sections: the paper's
  2000-2008 segment, and the 2001 recession (narrow, tech-driven
  -- momentum actually strengthened). Any window where 6-month
  trends persist and the skew/kurt cross-section separates
  persistent from reversal-prone names.

WHEN IT DOESN'T:
  Systemic crises: 2007-09 (~zero for every variant) and 2020
  (negative for every variant; the skew sort drew down hard in
  COVID per the paper's text) -- double sorts do NOT rescue
  recessions in the SSRN version. Post-2008 generally: the paper's
  own Figure 3 shows momentum profits weakening and months 7-12
  reversals becoming near-permanent in 2010-2020. On a 10-name G10
  subset the filter has almost nothing to chew on (2-name legs),
  so expect the ordering to be fragile and the t-stats weak.

PAPER-UNIQUE ITEMS:
  - Tertile (not quintile, not median) momentum sort on past-6m
    excess returns, equal-weighted, monthly rebalance.
  - Double sort is SEQUENTIAL (within momentum groups) with a
    MEDIAN split, and the traded portfolio is Winner_High minus
    Loser_Low -- an asymmetric construction (it discards
    Winner_Low and Loser_High entirely rather than trading all
    four cells).
  - Characteristics from DAILY excess returns (not monthly), with
    realized vol defined over the past month (Eq. 4).
  - The momentum-vs-reversal SUBSET result (Conrad-Yavuz
    decomposition): reversals concentrate in pairs that never
    showed momentum -- the justification for filtering by
    characteristic instead of by timing.
  - Paper Sharpe = 12 x mean / std (see SOURCE warning); the
    headline 2.11 is a 0.61 conventional Sharpe.
  - No transaction costs anywhere in the paper.

DRAWDOWN ANATOMY (all OBSERVED in our subset run, overlapping
book, Jul 2000-Dec 2024, gross of costs):
  - Baseline MOM, the 2000s grind: -18.66% (peak Dec 2002 ->
    trough Nov 2007). Not a crash but a five-year bleed: G10
    momentum earned nothing while the dollar trended, and the
    overlapping book kept re-forming into the same flat
    cross-section. Worst month Mar 2009 -5.74% (GFC unwind month:
    winners/losers flipped as funding stress peaked).
  - Skew double sort, GFC whipsaw: -16.16% (peak Jan 2009 ->
    trough Nov 2009), worst month Mar 2009 -5.98% -- the shallowest
    MaxDD of the headline modes, consistent with the paper's
    claim that the skew filter trims the worst names, but the
    episode is still a momentum crash: the filter did not avoid
    the March 2009 reversal, it only softened it.
  - Kurt double sort, same grind as baseline: -18.63% (Dec 2002
    -> Aug 2007), worst month Aug 2007 -5.88% (quant-quake month).
    Mechanism note: the kurt filter's legs are 2 names chosen on
    ~21 noisy daily observations -- selection noise dominates any
    signal, so its drawdown path tracks baseline almost exactly.
  - Structural: every mode's MaxDD sits in the -16% to -23% band
    (ivol worst, -23.13%) on a book whose CAGR is only +0.5% to
    +1.2% -- the return-to-drawdown ratio is poor on this subset
    even where the paper-style ordering passes. Lesson: on 10
    names the strategy is a low-Sharpe grind punctuated by
    momentum-crash months, not a smooth premium.

WHERE TO FIND RESULTS:
  - Root file: strategy_liumaxfxmom.py (promoted Nov 11, 2026,
    branch promote/nov11-five; sandbox source
    research/sandbox/sandbox_strategy_liumaxfxmom.py).
  - Spec: docs/specs/liumaxfxmom.md
  - Literature: docs/literature/liu_maximize_fx_momentum_2026/
    ssrn-5321067.pdf + source.md (extraction checklist resolved
    from the full text; recession version discrepancy recorded).
  - Data: data/fx_g10_spot_daily.csv + data/fx_g10_rates3m.csv
    (repo caches, ensure_cache-registered, builder
    data/pull_fx_g10.py). No new cache registered.
  - Our run (2026-10-24 sandbox; RE-VERIFIED 2026-11-11 from the
    sandbox AND from this root file -- paper-style series
    identical to the last digit; overlapping book recomputed from
    this file's AlgoResult B/X price-relative series, see note
    below; paper-style series, formations to Jun 2024 for m1-6 /
    Dec 2023 for m7-12; overlapping book Jul 2000-Dec 2024;
    GROSS of costs):
      mode        paper m1-6 / m7-12      ours m1-6 (NW t) / m7-12
      mom         0.134*** (2.985) / n/a   +0.055 (0.75) / -0.093
      mom_skew    0.188*** (3.148) / 0.012  +0.081 (1.04) / -0.073
      mom_kurt    0.195*** (2.999) / 0.034  +0.049 (0.64) / -0.115
      mom_vol     0.147**  (2.264) / 0.063  +0.075 (0.97) / -0.089
      mom_ivol    0.147**  (2.601) / -0.038 +0.036 (0.51) / -0.108
      mom_skew6m  (sensitivity)            +0.100 (1.08) / -0.041
      mom_kurt6m  (sensitivity)            +0.036 (0.56) / -0.107
      Overlapping book, B/X series (CAGR/vol/conv Sharpe/MaxDD/terminal):
      mom      +0.67% / 5.61% / +0.15 / -18.66% / $1.18
      mom_skew +1.01% / 5.70% / +0.20 / -16.16% / $1.28
      mom_kurt +0.55% / 5.94% / +0.12 / -18.63% / $1.14
      mom_vol  +1.07% / 6.15% / +0.20 / -18.01% / $1.30
      mom_ivol +0.63% / 5.72% / +0.14 / -23.13% / $1.16
      mom_skew6m +1.20% / 6.21% / +0.22 / -17.46% / $1.34
      mom_kurt6m +0.48% / 5.97% / +0.11 / -16.74% / $1.12
    NOTE: the sandbox's overlapping book used log returns directly
    (mom +0.60%/-18.52%, skew +0.92%/-16.55%, kurt +0.50%/-18.32%,
    vol +0.91%/-17.78%, ivol +0.46%/-22.97%, skew6m +1.10%/-17.85%,
    kurt6m +0.40%/-16.45%). The root file's book uses price
    relatives exp(rx)-1, as the runner requires; the shift is
    second-order (Jensen, <=0.17pp CAGR, <=0.4pp MaxDD) and does
    not change any claim check or the verdict.
    Claim checks: 4/6 pass (baseline m1-6 > 0; skew beats
    baseline m1-6; skew m7-12 nearer zero; vol gain below skew
    gain -- the last by only 0.006pp). Kurtosis checks FAIL both
    windows. No ours t-stat exceeds 1.1 (paper: 2.3-3.1).
    The mom_vol control FAILS as a clean control on this subset:
    it nearly ties skew (+0.075 vs +0.081 m1-6) instead of
    clearly lagging it; it is kept in the registry as the paper's
    control and labeled as failing -- see SOURCE.
  - B/X runner-compatibility check (2026-11-11, standalone,
    per-mode): each mode's AlgoResult exposes .B and .X; returns
    rebuilt from B/X via (B.shift(1) * (X - 1)).sum(axis=1) match
    the mode's own returns to floating-point epsilon (max abs
    diff 1.1e-16) for all 7 modes. Full runner trial is the
    coordinator's job.
  - VERDICT (2026-10-24, re-verified 2026-11-11): PARTIAL /
    LABELED RECONSTRUCTION. The momentum-reversal STRUCTURE
    replicates in sign (positive months 1-6, negative months 7-12
    for every mode) and the skewness filter directionally helps
    on both windows, but the paper's headline kurtosis result
    does NOT survive the G10 subset (it trails baseline on both
    windows, at either daily window), the vol control does not
    cleanly fail (it nearly ties skew), and nothing is
    statistically significant. The gap mechanism is breadth +
    noise: 14-name paper legs become 3-name tertiles and 2-name
    double-sort legs, the EM/high-carry currencies where the
    premia concentrate are absent, and kurtosis estimated on ~21
    daily observations is mostly sampling noise. Do not promote
    further (no broader panel); revisit only if a broad (30+)
    currency spot/forward panel ever lands, and re-check the
    recession claim against the PUBLISHED JIMF text before
    quoting it -- the SSRN and published abstracts contradict
    each other on recessions.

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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402

# Both caches are already ensure_cache-registered (builder
# data/pull_fx_g10.py). If either is missing/empty, ensure_cache runs
# the builder once; caches with no builder would fail loudly here
# rather than silently degrading -- see data/ensure_cache.py.
ensure_cache("fx_g10_spot_daily.csv")
ensure_cache("fx_g10_rates3m.csv")

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, "data")

# ---------------------------------------------------------------------------
# Universe / paper parameters
# ---------------------------------------------------------------------------
CURR = ["AUD", "CAD", "CHF", "DKK", "EUR", "GBP", "JPY", "NOK", "NZD", "SEK"]
FORM_M = 6  # paper: 6-month formation (primary)
HOLD_M = 6  # paper: headline holding window months 1-6
MIN_DAILY_1M = 15  # min daily obs for a past-month characteristic
MIN_DAILY_6M = 100  # min daily obs for a 6-month characteristic
TRADING_DAYS_6M = 126


# ============================================================
# MODE REGISTRY -- modes are NEVER collapsed: one row per mode.
# ============================================================
def _mode(label, char, window):
    return {
        "label": label,
        "char": char,  # None = baseline MOM; else skew|kurt|vol|ivol
        "window": window,  # "1m" (paper-parallel) | "6m" (sensitivity)
        "tickers": {"spot": "fx_g10_spot_daily", "rates": "fx_g10_rates3m", "base": "USD"},
        "citation": (
            "Liu (2026), JIMF 164, 103566 / SSRN 5321067: 6m tertile "
            "FX momentum"
            + ("" if char is None else f", double-sorted on {char} ({window} daily)")
            + ". Labeled reconstruction on 10 G10 currencies, CIP "
            "forward proxy, gross of costs."
        ),
    }


LIUMAXFXMOM_MODE_REGISTRY = {
    "mom": _mode("Baseline: 6m tertile MOM, EW legs (paper Table 2)", None, "1m"),
    "mom_skew": _mode(
        "Double sort: Winner_High(skew) - Loser_Low(skew), skew from past-month daily rx (paper Table 5B)", "skew", "1m"
    ),
    "mom_kurt": _mode(
        "Double sort: Winner_High(kurt) - Loser_Low(kurt), kurt from past-month daily rx (paper Table 5C)", "kurt", "1m"
    ),
    "mom_vol": _mode("Double sort on realized vol (paper Table 5D: the FAILING control)", "vol", "1m"),
    "mom_ivol": _mode(
        "Double sort on idiosyncratic vol proxy "
        "(paper Table 5A; FF3 replaced by dollar-factor "
        "residual proxy, deviation D7)",
        "ivol",
        "1m",
    ),
    "mom_skew6m": _mode("SENSITIVITY (not paper): skew from trailing 126 trading days", "skew", "6m"),
    "mom_kurt6m": _mode("SENSITIVITY (not paper): kurt from trailing 126 trading days", "kurt", "6m"),
}

MODE_REGISTRY = LIUMAXFXMOM_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"LiuMaxFxMom": ["mom", "mom_skew", "mom_kurt", "mom_vol", "mom_ivol", "mom_skew6m", "mom_kurt6m"]}


# ---------------------------------------------------------------------------
# Data panel: monthly + daily excess returns vs USD
# ---------------------------------------------------------------------------
def _get_panel():
    """Build monthly/daily excess-return panels from the repo FX caches.

    Monthly rx_t = carry_t - dlogS_t, carry_t = (i_f - i_US)/100/12
    using rates at the PRIOR month-end (paper timing rx_t = f_{t-1}
    - s_t). Daily rx_d = -dlogS_d + carry_daily, carry_daily =
    prior-month-end rate differential / 100 / 252. Rates are
    forward-filled up to 2 months (repairs the single USA 2020-04
    gap); JPY's leading NaN block (before Apr 2002) is NOT filled,
    so JPY is simply unavailable in those months (paper: sorts use
    "all available currencies in a given month").
    """
    spot = pd.read_csv(os.path.join(DATA_DIR, "fx_g10_spot_daily.csv"), index_col=0, parse_dates=True)
    spot = spot[CURR].sort_index()
    rates = pd.read_csv(os.path.join(DATA_DIR, "fx_g10_rates3m.csv"), index_col=0, parse_dates=True)
    rates = rates.sort_index()

    log_s = np.log(spot)
    # Monthly spot: last daily observation of each calendar month.
    m_log_s = log_s.resample("ME").last()
    m_log_s.index = m_log_s.index.to_period("M")
    dlog_m = m_log_s.diff()

    # Monthly rates at month-end; ffill small gaps only.
    m_rates = rates.resample("ME").last()
    m_rates.index = m_rates.index.to_period("M")
    m_rates = m_rates[CURR + ["USA"]].ffill(limit=2)
    diff_m = (m_rates[CURR].sub(m_rates["USA"], axis=0)) / 100.0
    carry_m = diff_m.shift(1) / 12.0  # prior-month-end differential
    rx_m = carry_m.sub(dlog_m, fill_value=np.nan)
    rx_m = rx_m.where(carry_m.notna() & dlog_m.notna())

    # Daily: prior-month-end differential spread over trading days.
    diff_daily = pd.DataFrame(index=log_s.index, columns=CURR, dtype=float)
    for c in CURR:
        s = diff_m.shift(1)[c]
        # map each trading day to its month's (prior-month) differential
        per = pd.PeriodIndex(log_s.index, freq="M")
        diff_daily[c] = s.reindex(per).values
    carry_d = diff_daily / 100.0 / 252.0
    rx_d = carry_d.sub(log_s.diff(), fill_value=np.nan)
    rx_d = rx_d.where(carry_d.notna() & log_s.diff().notna())
    # Paper sample window (deviation D8): the caches reach back to
    # 1971 (spot) / 1956 (rates), but the paper's sample is Jan 2000
    # - Dec 2024. Restrict AFTER computing rx so Jan-2000 carry still
    # uses Dec-1999 rates. Formations then start Jun 2000 (9
    # currencies; JPY joins Oct 2002 when its rates begin).
    rx_m = rx_m[rx_m.index >= pd.Period("2000-01", freq="M")]
    rx_d = rx_d[rx_d.index >= "2000-01-01"]
    return {"rx_m": rx_m, "rx_d": rx_d, "months": rx_m.index}


def _characteristics(rx_d: pd.DataFrame, t_end: pd.Timestamp, window: str) -> pd.DataFrame:
    """Characteristics at month-end t_end from trailing daily rx.

    window "1m": daily rx within the calendar month ending at t_end
    (the paper's printed window for realized vol, applied to all
    four characteristics in primary modes -- deviation D6).
    window "6m": trailing 126 trading days (sensitivity modes).
    Returns a frame indexed by currency with columns skew/kurt/vol/
    ivol. ivol = std of residuals from OLS on the cross-sectional
    mean daily rx (dollar-factor proxy, deviation D7).
    """
    if window == "1m":
        win = rx_d[(rx_d.index.year == t_end.year) & (rx_d.index.month == t_end.month)]
        min_n = MIN_DAILY_1M
    else:
        win = rx_d.loc[:t_end].tail(TRADING_DAYS_6M)
        min_n = MIN_DAILY_6M
    out = pd.DataFrame(index=CURR, columns=["skew", "kurt", "vol", "ivol"], dtype=float)
    if len(win) < min_n:
        return out
    mkt = win.mean(axis=1)  # dollar-factor proxy (cross-sectional mean)
    for c in CURR:
        s = win[c].dropna()
        if len(s) < min_n:
            continue
        out.loc[c, "skew"] = float(s.skew())
        out.loc[c, "kurt"] = float(s.kurt())
        # Paper Eq. 4 prose: sqrt of sum of squared daily rx.
        out.loc[c, "vol"] = float(np.sqrt((s**2).sum()))
        paired = pd.DataFrame({"y": s, "m": mkt.loc[s.index]}).dropna()
        if len(paired) < min_n:
            continue
        x = paired["m"].values
        y = paired["y"].values
        if np.std(x) == 0:
            continue
        beta, alpha = np.polyfit(x, y, 1)
        resid = y - (alpha + beta * x)
        out.loc[c, "ivol"] = float(np.std(resid, ddof=1))
    return out


def _legs(formation: pd.Series, chars: pd.DataFrame, char: str | None) -> tuple[list, list] | tuple[None, None]:
    """Tertile winners/losers, then (for double sorts) median halves.

    Tertiles of n available: losers = bottom n//3, winners = top
    n//3 (n=10 -> 3/4/3). Double sort: Winner_High = winners with
    char >= winners' median; Loser_Low = losers with char <=
    losers' median (median-inclusive halves, deviation D5).
    """
    s = formation.dropna().sort_values()
    n = len(s)
    if n < 6:
        return None, None
    k = n // 3
    losers = list(s.index[:k])
    winners = list(s.index[n - k :])
    if char is None:
        return winners, losers
    if chars is None or char not in chars.columns:
        return None, None
    wc = chars.loc[winners, char].dropna()
    lc = chars.loc[losers, char].dropna()
    if len(wc) == 0 or len(lc) == 0:
        return None, None
    w_high = [c for c in winners if c in wc.index and wc[c] >= wc.median()]
    l_low = [c for c in losers if c in lc.index and lc[c] <= lc.median()]
    if not w_high or not l_low:
        return None, None
    return w_high, l_low


def _formations(panel: dict, char: str | None, window: str) -> dict:
    """All formation month-ends -> (longs, shorts) fixed legs."""
    rx_m, rx_d = panel["rx_m"], panel["rx_d"]
    months = panel["months"]
    out = {}
    for i, t in enumerate(months):
        if i < FORM_M - 1:
            continue
        form = rx_m.iloc[i - FORM_M + 1 : i + 1].sum(min_count=FORM_M)
        form = form.where(rx_m.iloc[i - FORM_M + 1 : i + 1].notna().all())
        chars = None
        if char is not None:
            t_end = t.to_timestamp("M")
            chars = _characteristics(rx_d, t_end, window)
        longs, shorts = _legs(form, chars, char)
        if longs is None:
            continue
        out[t] = (longs, shorts)
    return out


def _paper_series(panel: dict, legs: dict) -> pd.DataFrame:
    """Paper-style series: per formation month, average monthly LS
    return over holding months 1-6 and 7-12 (paper Tables 2/5)."""
    rx_m = panel["rx_m"]
    rows = {}
    for t, (longs, shorts) in legs.items():
        idx = rx_m.index.get_loc(t)
        vals = {}
        for label, sl in (("mom1_6", slice(idx + 1, idx + 7)), ("mom7_12", slice(idx + 7, idx + 13))):
            window = rx_m.iloc[sl]
            if len(window) < 4:
                vals[label] = np.nan
                continue
            lr = window[longs].mean(axis=1)
            sr = window[shorts].mean(axis=1)
            vals[label] = float((lr - sr).mean())
        rows[t] = vals
    df = pd.DataFrame(rows).T
    df.index = pd.PeriodIndex(df.index, freq="M")
    return df.sort_index()


def _monthly_weights(panel: dict, legs: dict) -> pd.DataFrame:
    """Overlapping-book weights decided at each month-end t.

    B[t] = mean across the cohorts formed at t, t-1, ..., t-5 of
    that cohort's leg weights (longs +1/n_long, shorts -1/n_short,
    dollar-neutral). Held during month t+1 (Convention A: the
    runner / AlgoResult rebuilds month t+1's return from B[t]),
    so month m's return uses the cohorts formed m-1..m-6 -- exactly
    the sandbox _overlap_series. No zero-filling through the
    warmup: rows before the first formation are all-zero and are
    trimmed in run().
    """
    months = panel["months"]
    B = pd.DataFrame(0.0, index=months, columns=CURR)
    for j, t in enumerate(months):
        w = pd.Series(0.0, index=CURR)
        n_coh = 0
        for k in range(HOLD_M):
            f = months[j - k] if j - k >= 0 else None
            if f is None or f not in legs:
                continue
            longs, shorts = legs[f]
            w[longs] += 1.0 / len(longs)
            w[shorts] -= 1.0 / len(shorts)
            n_coh += 1
        if n_coh:
            B.loc[t] = w / n_coh
    return B


class LiuMaxFxMom(Algo):
    """Liu (2026) FX momentum with skewness/kurtosis double sorts."""

    PIT_MANAGED_UNIVERSE = True  # self-loads FX panels; ignores price panel

    def __init__(self, char=None, window="1m", mode="mom", **kwargs):
        super().__init__(min_history_months=FORM_M, **kwargs)
        self.char = char
        self.window = window
        self.mode = mode
        self.tickers = dict(LIUMAXFXMOM_MODE_REGISTRY[mode]["tickers"])

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "LiuMaxFxMom":
        key = mode if mode in LIUMAXFXMOM_MODE_REGISTRY else mode.lower()
        if key not in LIUMAXFXMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown liumaxfxmom mode: {mode}")
        cfg = LIUMAXFXMOM_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return LiuMaxFxMom(char=cfg["char"], window=cfg["window"], mode=key, **kwargs)

    def required_tickers(self):
        # run() self-loads its data; give the runner a non-empty panel.
        return ["SPY"]

    def run(self, S=None, n_jobs=1, log_progress=True):
        """Return an AlgoResult: X = monthly price relatives
        exp(rx) per G10 currency, B = overlapping-book weights
        decided at each month-end. Also attaches .paper (paper-style
        formation series, PeriodIndex) and .monthly (B/X-rebuilt
        monthly returns, flat day-0 row dropped) for validation.
        """
        panel = _get_panel()
        legs = _formations(panel, self.char, self.window)
        paper = _paper_series(panel, legs)
        B_m = _monthly_weights(panel, legs)
        X_m = np.exp(panel["rx_m"])
        # AlgoResult / runner work on DatetimeIndex: month-ends.
        B_m.index = B_m.index.to_timestamp("M")
        X_m.index = X_m.index.to_timestamp("M")
        # Trim the warmup: first month with any nonzero weight.
        first = B_m.ne(0).any(axis=1).idxmax()
        X_m, B_m = X_m.loc[first:], B_m.loc[first:]
        res = AlgoResult(X_m, B_m, initial_wealth=1.0)
        res.mode = self.mode
        res.paper = paper
        # Mode's own returns, rebuilt from B/X (Convention A); the
        # leading flat row (no prior position) is dropped for stats.
        res.monthly = pd.DataFrame({"ret": (res.r - 1).iloc[1:]})
        return res


# ============================================================
# Stats / validation
# ============================================================
def _nw_t(x: pd.Series, lags: int = 6) -> float:
    """Newey-West t-stat (Bartlett kernel), matching the paper's
    NW standard errors in spirit (paper lag length unstated)."""
    x = x.dropna().values.astype(float)
    n = len(x)
    if n < 10:
        return float("nan")
    mu = x.mean()
    d = x - mu
    gamma0 = float((d**2).sum() / n)
    s2 = gamma0
    for lag in range(1, lags + 1):
        g = float((d[lag:] * d[:-lag]).sum() / n)
        s2 += 2.0 * (1.0 - lag / (lags + 1.0)) * g
    se = np.sqrt(s2 / n) if s2 > 0 else np.nan
    return float(mu / se) if se and se > 0 else float("nan")


def _paper_stats(s: pd.Series) -> dict:
    """Paper-style stats: mean (%/mo), NW t, paper-Sharpe (12*mean/std)
    and conventional Sharpe (sqrt(12)*mean/std)."""
    s = s.dropna()
    n = len(s)
    if n == 0:
        return {
            "mean_pct": float("nan"),
            "nw_t": float("nan"),
            "paper_sharpe": float("nan"),
            "sharpe": float("nan"),
            "n": 0,
            "first": "-",
            "last": "-",
        }
    mean = float(s.mean())
    std = float(s.std())
    return {
        "mean_pct": mean * 100.0,
        "nw_t": _nw_t(s),
        "paper_sharpe": 12.0 * mean / std if std > 0 else float("nan"),
        "sharpe": np.sqrt(12.0) * mean / std if std > 0 else float("nan"),
        "n": n,
        "first": str(s.index.min()),
        "last": str(s.index.max()),
    }


def _overlap_stats(r: pd.Series) -> dict:
    r = r.dropna()
    n = len(r)
    if n == 0:
        return {
            "ann_ret": float("nan"),
            "ann_vol": float("nan"),
            "sharpe": float("nan"),
            "maxdd": float("nan"),
            "n": 0,
            "first": "-",
            "last": "-",
            "terminal": float("nan"),
        }
    ann_ret = float((1.0 + r).prod() ** (12.0 / n) - 1.0)
    ann_vol = float(r.std() * np.sqrt(12.0)) if n > 1 else 0.0
    sharpe = float(r.mean() / r.std() * np.sqrt(12.0)) if n > 1 and r.std() > 0 else 0.0
    eq = (1.0 + r).cumprod()
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return {
        "ann_ret": ann_ret,
        "ann_vol": ann_vol,
        "sharpe": sharpe,
        "maxdd": maxdd,
        "n": n,
        "first": str(r.index.min()),
        "last": str(r.index.max()),
        "terminal": float(eq.iloc[-1]),
    }


# Paper Tables 2/5 (SSRN text; means in %/mo; Sharpe as PRINTED).
PAPER = {
    "mom": {"m16": 0.134, "t16": 2.985, "ps16": 2.111, "m712": None},
    "mom_skew": {"m16": 0.188, "t16": 3.148, "ps16": 2.254, "m712": 0.012},
    "mom_kurt": {"m16": 0.195, "t16": 2.999, "ps16": 2.147, "m712": 0.034},
    "mom_vol": {"m16": 0.147, "t16": 2.264, "ps16": None, "m712": 0.063},
    "mom_ivol": {"m16": 0.147, "t16": 2.601, "ps16": 1.862, "m712": -0.038},
    "mom_skew6m": {"m16": None, "t16": None, "ps16": None, "m712": None},
    "mom_kurt6m": {"m16": None, "t16": None, "ps16": None, "m712": None},
}
END = pd.Period("2024-12", freq="M")
END_TS = pd.Timestamp("2024-12-31")


def run_validation() -> dict:
    print("=== liumaxfxmom validation -- Liu (2026) SSRN 5321067, Tables 2/5 ===")
    print(
        "ours: 10 G10 currencies, CIP forward proxy, GROSS of costs, "
        "paper-style series truncated at Dec 2024 (paper: 42 ccy, "
        "Bloomberg forwards, Jan 2000-Dec 2024). Validated against "
        "the SSRN text, NOT the published abstract's recession claim. "
        "Overlapping book from this file's AlgoResult B/X series."
    )
    out = {}
    base_paper = None
    for mode in LIUMAXFXMOM_MODE_REGISTRY:
        res = LiuMaxFxMom.from_registry(mode).run()
        paper = res.paper[res.paper.index <= END]
        # Paper-faithful formation cutoffs: a mom1_6 formation needs
        # holding months through Dec 2024 (last formation Jun 2024);
        # a mom7_12 formation needs them through Dec 2024 as well
        # (last formation Dec 2023). Later formations would smuggle
        # post-sample holding returns into the comparison.
        s16 = _paper_stats(paper.loc[paper.index <= pd.Period("2024-06", freq="M"), "mom1_6"])
        s712 = _paper_stats(paper.loc[paper.index <= pd.Period("2023-12", freq="M"), "mom7_12"])
        ov = _overlap_stats(res.monthly.loc[res.monthly.index <= END_TS, "ret"])
        out[mode] = {"paper_m16": s16, "paper_m712": s712, "overlap": ov}
        if mode == "mom":
            base_paper = (s16, s712)
        p = PAPER[mode]
        ps = f"{p['ps16']:.3f}" if p["ps16"] is not None else "n/a"
        print(
            f"\n[{mode}] paper m1-6 {p['m16']} (t {p['t16']}, "
            f"printed Sharpe {ps})" + (f", m7-12 {p['m712']}" if p["m712"] is not None else "")
        )
        print(
            f"  ours  m1-6 {s16['mean_pct']:+.3f}%/mo (NW t "
            f"{s16['nw_t']:+.2f}, paper-Sharpe {s16['paper_sharpe']:+.2f}, "
            f"conv Sharpe {s16['sharpe']:+.2f}) "
            f"({s16['first']}..{s16['last']}, n={s16['n']})"
        )
        print(f"  ours  m7-12 {s712['mean_pct']:+.3f}%/mo (NW t {s712['nw_t']:+.2f})")
        print(
            f"  ours  overlapping book: CAGR {ov['ann_ret']:+.2%} vol "
            f"{ov['ann_vol']:.2%} Sharpe {ov['sharpe']:+.2f} MaxDD "
            f"{ov['maxdd']:.2%} terminal ${ov['terminal']:.2f} "
            f"({ov['first']}..{ov['last']}, n={ov['n']})"
        )
    b16, b712 = base_paper
    print("\n--- claim checks (paper-style series, Dec-2024 trunc) ---")
    checks = {}
    checks["baseline_m16_positive"] = b16["mean_pct"] > 0
    print(f"  baseline MOM m1-6 > 0: {checks['baseline_m16_positive']} ({b16['mean_pct']:+.3f}%/mo)")
    for m in ("mom_skew", "mom_kurt"):
        better = out[m]["paper_m16"]["mean_pct"] > b16["mean_pct"]
        checks[f"{m}_beats_baseline_m16"] = bool(better)
        print(f"  {m} beats baseline m1-6: {better} ({out[m]['paper_m16']['mean_pct']:+.3f} vs {b16['mean_pct']:+.3f})")
    for m in ("mom_skew", "mom_kurt"):
        nearer = abs(out[m]["paper_m712"]["mean_pct"]) < abs(b712["mean_pct"])
        checks[f"{m}_m712_nearer_zero"] = bool(nearer)
        print(
            f"  {m} m7-12 nearer zero than baseline: {nearer} "
            f"({out[m]['paper_m712']['mean_pct']:+.3f} vs "
            f"{b712['mean_pct']:+.3f})"
        )
    vol_gain = out["mom_vol"]["paper_m16"]["mean_pct"] - b16["mean_pct"]
    skew_gain = out["mom_skew"]["paper_m16"]["mean_pct"] - b16["mean_pct"]
    checks["vol_gain_below_skew_gain"] = vol_gain < skew_gain
    print(
        f"  vol-control gain ({vol_gain:+.3f}pp) below skew gain "
        f"({skew_gain:+.3f}pp): {checks['vol_gain_below_skew_gain']}"
    )
    out["checks"] = checks
    n_pass = sum(1 for v in checks.values() if v)
    print(f"\nclaim checks pass: {n_pass}/{len(checks)}")
    return out


__all__ = ["LiuMaxFxMom", "LIUMAXFXMOM_MODE_REGISTRY", "MODE_REGISTRY", "run_validation"]


if __name__ == "__main__":
    run_validation()
