#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Positivity / long-lasting momentum — Chen, Jingjing & Jiang, George J.
& Liu, Chenye & Zhu, Dongming (2026), Journal of Empirical Finance 87,
art. 101694, DOI 10.1016/j.jempfin.2026.101694.

A cross-sectional stock momentum signal that counts HOW OFTEN a stock
goes up, not how much: POS = the percentage of trading days with
non-negative returns over the past 3 / 6 / 12 months, skipping the most
recent month. Each month, sort stocks into quintiles on POS; long the
top-POS quintile, short the bottom-POS quintile; hold 3 / 6 / 12 / 36 /
60 months in Jegadeesh-Titman overlapping portfolios. The paper's claim
is that this "positivity momentum" predicts returns over horizons up to
five years — far longer than conventional return momentum, which reverses
over 3-5 years.

SOURCE:
  - Chen, Jingjing & Jiang, George J. & Liu, Chenye & Zhu, Dongming,
    "Positivity and long-lasting momentum", Journal of Empirical Finance
    87 (2026), art. 101694. DOI 10.1016/j.jempfin.2026.101694.
    https://www.sciencedirect.com/science/article/abs/pii/S0927539826000095
    (abstract + introduction + section snippets read 2026-10-26; full
    text is paywalled — everything below is either VERIFIED from those
    readable excerpts or explicitly labeled as a standard-convention
    choice, never inferred from the paywalled tables).
  - VERIFIED from the abstract / introduction / section snippets:
    * POS definition: "the percentage of trading days with non-negative
      returns over the past three- to 12-month period."
    * Sorts: "Sorting stocks on POS over the past 3-, 6-, and 12-month
      (skipping the most recent month), we show that stocks in the top
      POS quintile earn significantly higher returns than those in the
      bottom POS quintile over 3-, 6-, 12-, 36-, and 60-month holding
      periods."
    * Formation windows (section snippet): "stocks are sorted into
      quintile portfolios based on POS during months t-3 to t-2, months
      t-6 to t-2 and months t-12 to t-2, namely POS t-3:t-2, POS t-6:t-2,
      and POS t-12:t-2" — i.e. the formation window ENDS two months
      before the holding month starts and spans k-1 calendar months for
      a "k-month" label (the standard Jegadeesh-Titman 12-1 convention).
    * Headline numbers (12-month POS, top-minus-bottom, monthly FF5
      alpha): 0.90% / 0.86% / 0.75% / 0.52% / 0.36% over 3- / 6- /
      12- / 36- / 60-month holding periods. No CAGR is published — this
      build validates against the FF5-alpha spreads, not a CAGR.
    * Overlapping portfolios (introduction): "Over a five-year holding
      period with 60 overlapping portfolios, only one out of the total
      60 portfolios (1.67%) is rebalanced monthly, whereas one out of
      the 12 portfolios (8.33%) needs rebalanced on a monthly basis
      when holding period is 12 months." This CONFIRMS the standard
      Jegadeesh-Titman overlapping-cohort construction: each month one
      new cohort is formed and held for h months, so h cohorts are
      live at any time.
    * Universe: "Our sample includes common stocks traded on the NYSE,
      AMEX, and NASDAQ. Monthly and daily stock returns and firm
      characteristics are obtained from CRSP and Compustat. Stock
      returns are adjusted for delisting to avoid survivorship bias,
      following Shumway (1997)." Risk-free rate and FF factors from
      Kenneth French's data library.
    * Robustness (verified): results consistent including/excluding
      stocks with price below $1; robust controlling for past returns,
      daily return consistency, and other firm characteristics; "POS
      exhibits a stronger predictive power for stock returns over recent
      sample period post 2001"; not subsumed by industry momentum,
      monthly return consistency (Grinblatt-Moskowitz), information
      discreteness (Da et al.), continuing overreaction (Byun et al.),
      or idiosyncratic momentum (Blitz et al.).
    * High-POS characterisation (verified): "high POS stocks are young
      small-medium firms with high book-to-market ratio... lower daily
      turnover... significantly higher earnings growth rate... robust
      financial performance, as measured by ROE and ROA... lower
      institutional ownership and mutual fund ownership... higher
      ownership by long-term investors and lower ownership by
      short-term investors... significantly lower short interest."
    * Cross-market: positivity momentum significant in China over 3-,
      6-, 12-month holdings despite no conventional momentum there; no
      evidence in Japan; significant across asset classes (US/global
      equity, US/global bond, commodity, digital currency) over 3-, 6-,
      12-, 60-month holdings.
    * Seasonality: unlike conventional momentum, high-POS stocks earn
      HIGHER returns than low-POS stocks in January; strongest
      outperformance in February and September, and in Q1/Q3.
  - CORRIGENDUM (checked 2026-10-26): "Corrigendum to 'Positivity and
    Long-Lasting Momentum' [Journal of Empirical Finance, volume 87
    (2026)/101694]", Journal of Empirical Finance 88 (2026), DOI
    10.1016/j.jempfin.2026.101744, RePEc handle
    eee:empfin:v:88:y:2026:i:c:s0927539826000587. NO abstract is
    available and the text is paywalled, so its content could NOT be
    verified: it is UNKNOWN whether it corrects the POS definition,
    a table, or only a typo. This build implements the definition as
    published in the original article's abstract/introduction. If the
    corrigendum changes the definition, this file's SOURCE and signal
    must be updated — flagged here rather than assumed away.
  - NOT VERIFIABLE from readable sources (labeled assumptions, see D1-D5
    below): the paper's sample period; whether portfolios are
    equal- or value-weighted; the exact quintile-breakpoint convention
    (all-stock vs NYSE breakpoints); whether cohorts are buy-and-hold
    (weights drift) or rebalanced monthly within the cohort.
  - What we implemented (LABELED RECONSTRUCTION / PROXY — not the
    paper's universe): the paper's universe is the full CRSP universe
    of NYSE/AMEX/NASDAQ common stocks. The repo has no CRSP access, so
    this build uses the repo's point-in-time S&P 500 panel as a LABELED
    PROXY universe: data/sp500_prices.parquet (current members,
    1995->) overlaid with data/sp500_pit_prices.parquet (removed
    members, 2021->) via taa_common.loaders.main_plus_pit_panel, with
    the universe at each signal month restricted to index members as
    of that month (data/membership/sp500.csv, date_added /
    date_removed). This is a LARGE-CAP-ONLY proxy: the paper's own
    characterisation says high-POS stocks are "young small-medium
    firms" — precisely the stocks the S&P 500 proxy EXCLUDES. Any
    attenuation of the published alphas in our run must be read
    against that universe gap first, before concluding the signal is
    weak. Backtest window is 2022-01 -> 2026-09 (58 holding months):
    the PIT panel is only complete from 2021, so earlier signal months
    would be survivor-only (current members with 1995-> history) and
    are excluded by construction (first signal month 2021-12).
      D1 (weighting): the readable excerpts do not state equal- vs
         value-weighting. Baseline is EQUAL-WEIGHT within each
         quintile — the repo convention for stock quintile sorts
         (research/sandbox/strategy_stockmom.py) and the natural
         reading of a quintile-sort paper that reports FF5 alphas.
         If the paper value-weights, our alphas are not directly
         comparable; the direction of any gap is unknown.
      D2 (breakpoints): quintiles are formed on the cross-section of
         the available (PIT S&P 500) universe each month, with
         breakpoints at the 20/40/60/80 percentiles of POS and a
         stock assigned by its POS value relative to those
         breakpoints (ties at a breakpoint fall in the lower group).
         The paper does not state its breakpoint convention in the
         readable excerpts; NYSE breakpoints on the full CRSP
         universe would differ.
      D3 (cohorts): each cohort is BUY-AND-HOLD — weights drift with
         returns within the holding period, and only the expiring
         cohort is replaced each month. This follows the paper's own
         words ("earned from a passive buy-and-hold strategy... only
         one out of the total 60 portfolios (1.67%) is rebalanced
         monthly"). The strategy return in a month is the equal
         average of the live cohorts' returns that month.
      D4 (prices): the repo panels are split-adjusted CLOSES, NOT
         dividend-adjusted (FMP EOD close; dividend ex-dates show
         as small negative overnight gaps). A dividend ex-date
         therefore counts as a negative-return day in POS, slightly
         depressing POS for high-dividend stocks relative to the
         paper's CRSP total-return data. No adjustment is possible
         from the panel; the bias is small (one day per quarter per
         payer) and disclosed here.
      D5 (delisting): the paper adjusts returns for delisting
         (Shumway 1997). The repo panel has no delisting returns: a
         stock that disappears mid-holding simply stops having
         returns and is dropped from its cohort with weights
         renormalised over survivors. This is a mild survivorship
         tilt inside cohorts, disclosed here.
      D6 (coverage): a stock enters a month's sort only if it has
         daily returns on >= 80% of the trading days in its
         formation window (no zero-filling). Membership coverage is
         reported per signal month in the validation output.
      D7 (60-month holding): the backtest window (58 holding months)
         is SHORTER than the 60-month holding period, so NO cohort
         ever completes a 60-month hold in our run; the pos12_h60
         series is the average of partially-aged cohorts only. Its
         FF5 alpha is reported for completeness against the
         published 0.36% but is NOT a like-for-like validation.
  - Our numbers: see WHERE TO FIND RESULTS (filled by the validation
    run below).

ALGORITHM INTUITION:
  Conventional momentum bets on the SIZE of past returns: a stock that
  rose 40% keeps rising. Positivity bets on the STEADINESS of past
  returns: a stock that went up on 70% of days — even by small amounts
  — keeps rising. The bet is that steady daily gains mark a stock whose
  good news arrives gradually and whose investor base is patient:
  low-turnover, long-horizon holders who do not flip the stock, and
  little attention from speculative short-term traders or short
  sellers. Such a stock's price grinds up day after day instead of
  jumping on a few news days, and the paper's mechanism is that this
  grind reflects robust, persistent fundamentals (higher earnings and
  sales growth, higher ROE/ROA) rather than mispricing — which is why
  the predictability lasts up to five years instead of reversing after
  a year like ordinary momentum. In short: POS is a daily-frequency
  consistency filter on the momentum idea, and consistency is what
  makes the signal long-lasting.

WHEN IT WORKS:
  The paper's headline regime is the post-2001 sample, where POS is
  stronger — decimalisation lowered transaction costs and improved
  market quality, so the slow grind is not eaten by spreads. Steady,
  low-attention value regimes: high-POS stocks are young small-medium
  value firms with robust fundamentals, so the signal should work best
  when value is not in a drawdown and when small/mid-cap fundamentals
  are rewarded. January is a POS-positive month (unlike conventional
  momentum, which loses in January), and February/September and Q1/Q3
  are the strongest windows. Long holding periods are the point: the
  36- and 60-month alphas (0.52% / 0.36% monthly) are earned passively
  with almost no turnover — one cohort in 60 replaced per month — so
  the strategy survives transaction costs that kill monthly-rebalanced
  momentum.

WHEN IT DOESN'T:
  Fast, news-driven regimes where a few big up-days matter more than
  daily steadiness: POS ignores magnitude, so a stock that jumps 30%
  on two earnings days and drifts down the rest of the quarter scores
  LOW on POS and is missed (or shorted) even though its momentum is
  real. Momentum crashes: the paper says POS strategies are "less
  susceptible to momentum crashes" than conventional momentum, not
  immune — a sharp reversal still hits the top quintile first, and
  the long holding periods mean a bad cohort cannot be exited for up
  to 60 months. Growth/glamour regimes: high-POS stocks are the
  opposite of volatile glamorous growth (Campbell et al.), so a
  growth-led market leaves the long leg behind. Japan: the paper
  finds NO positivity momentum there — the effect is not universal.
  And in our proxy universe the failure mode is structural: the S&P
  500 excludes the young small-medium firms where the paper locates
  the effect, so the signal's edge may be muted or absent here even
  if it is real in CRSP.

PAPER-UNIQUE ITEMS:
  - POS itself: the percentage of trading days with NON-NEGATIVE
    returns (zero counts as positive). It extends the monthly
    consistency indicator of Grinblatt & Moskowitz (2004) to daily
    granularity, and shares the spirit of the information-discreteness
    measure of Da et al. (2014) — steady dissemination of positive
    information in daily prices. No other library file implements a
    percent-of-up-days signal: strategy_stockmom.py is 12-1 return
    momentum, strategy_secmom.py is sector-neutral return momentum,
    and the consistency-style signals elsewhere are monthly, not
    daily.
  - The 3/6/12-month formation with the most recent month skipped,
    crossed with 3/6/12/36/60-month holdings, in overlapping
    cohorts: the 60-month holding with 1/60th monthly turnover is
    the paper's economic point (a passive buy-and-hold momentum
    strategy with no tax implications and minimal rebalancing cost).
  - The long horizon is the claim: 0.90% -> 0.36% monthly FF5 alpha
    decaying slowly from 3 to 60 months, vs conventional momentum
    which reverses to negative over 3-5 years. The alpha decay curve
    (not a single number) is the validation target.
  - January seasonality runs OPPOSITE to conventional momentum
    (high-POS beats low-POS in January), and the strongest months are
    February and September.

DRAWDOWN ANATOMY:
  (All OBSERVED on the 2022-01 -> 2026-09 PIT S&P 500 proxy window,
  57 holding months; long-only top-quintile leg unless noted.)
  - Worst episode (pos12_h12): peak 2022-03-31 -> trough 2022-09-30,
    -17.01% in six months. The 2022 rate-shock bear: the Fed hiked
    into a growth scare and the top-POS quintile — steady large-cap
    value-ish names — fell with the market. POS offers no defensive
    trigger (no absolute filter, no cash leg), so the long leg rides
    the bear down; the short leg does not offset it because the
    bottom quintile fell less in the first half of 2022. Mechanism:
    POS is a relative sort with no market-timing component — it
    cannot step aside. [observed]
  - Second episode (pos12_h12): the same 2022-03-31 peak, trough
    2023-05-31 at -10.38% — a grinding non-recovery: after the Sep
    2022 low the top quintile recovered only partially, then sagged
    again into spring 2023 (regional-bank stress) before the rally
    took hold. The 2022 drawdown is a grind with a failed recovery,
    not a V. [observed]
  - Third episode (pos12_h12): peak 2022-03-31 -> trough 2023-10-31,
    -9.27% — the same peak again; the top quintile spent 19 months
    below its March 2022 high. [observed]
  - Worst spread months (pos12_h12): Jan 2023 -8.87%, Jan 2022
    -8.47%, Dec 2023 -5.20%. Jan 2023 is the signature failure: the
    market rallied sharply in January 2023 and the LOW-POS quintile
    (beaten-down names) bounced hardest — the classic January
    reversal — so the short leg lost heavily while the long leg
    gained little. The paper claims high-POS BEATS low-POS in
    January; in our five Januarys the spread averaged -2.73%/mo
    (pos12_h12, rank-based diagnostic) — the seasonality is REVERSED
    in this window. Five Januarys is a small sample, but the sign
    flip is the opposite of the paper's claim, not noise around it.
    [observed]
  - Long-hold reversal (pos12_h36 / pos12_h60): at 36- and
    60-month holds the spread's FF5 alpha is significantly NEGATIVE
    (alpha -0.36%/-0.31% per month, Newey-West t -2.97/-2.91): the
    bottom quintile beat the top quintile outright (rank-based
    diagnostic, h36: bottom CAGR 9.30% vs top 6.54%). Cohorts formed
    in the 2022 bear hold stale "steady" winners for three-plus
    years while beaten-down value mean-reverts upward — the
    long-lasting momentum becomes long-lasting mean reversion in
    this window. [observed]
  - The top quintile's own drawdown is unremarkable vs the market:
    MaxDD -13.90% (pos3_h12) to -17.01% (pos12_h12/h36/h60) against
    the 2022 bear; no momentum-crash-style single-month collapse in
    the long leg itself. The damage is in the SPREAD (short leg
    squeezes), not in the long leg. [observed]

WHERE TO FIND RESULTS:
  - This file, run standalone: python3
    research/sandbox/sandbox_strategy_positivitymom.py
  - Literature: docs/literature/web/positivity-long-lasting-momentum/
  - Spec: docs/specs/positivitymom.md
  - Our numbers (validation run 2026-10-26; PIT S&P 500 proxy
    universe, 57 holding months 2022-01 -> 2026-09, ~506 members /
    ~501 eligible per signal month; FF5 alpha from OLS on the
    overlapping long-short spread vs french_ff5_monthly.parquet,
    Newey-West t with Bartlett lag = holding months):
      12-month POS, value-based quintile breakpoints (primary spec):
        pos12_h3:  spread mean +0.38%/mo | FF5 alpha +0.02%/mo
          (t_ols +0.05, t_nw +0.05, R2 0.19, n=56) vs published
          0.90%/mo — gap -0.88pp. Top-quintile long-only 9.72% CAGR /
          0.66 Sharpe / -15.26% MaxDD.
        pos12_h6:  spread mean +0.29%/mo | FF5 alpha -0.05%/mo
          (t_ols -0.12, t_nw -0.15, R2 0.17) vs published 0.86%/mo —
          gap -0.91pp. Long-only 9.64% / 0.65 / -16.51%.
        pos12_h12: spread mean +0.07%/mo | FF5 alpha -0.13%/mo
          (t_ols -0.34, t_nw -0.47, R2 0.20) vs published 0.75%/mo —
          gap -0.88pp. Long-only 8.73% / 0.62 / -17.01%.
        pos12_h36: spread mean -0.29%/mo | FF5 alpha -0.36%/mo
          (t_ols -1.14, t_nw -2.97, R2 0.30) vs published 0.52%/mo —
          gap -0.88pp; the alpha is significantly NEGATIVE on the
          Newey-West test. Long-only 6.31% / 0.48 / -17.01%.
        pos12_h60: spread mean -0.29%/mo | FF5 alpha -0.31%/mo
          (t_ols -1.00, t_nw -2.91, R2 0.34) vs published 0.36%/mo —
          gap -0.67pp; also significantly negative (NW). No cohort
          completes 60 months in the 58-month window (D7). Long-only
          6.41% / 0.49 / -17.01%.
        pos6_h12:  spread mean +0.16%/mo | FF5 alpha -0.10%/mo
          (t_ols -0.27, t_nw -0.43) — no published alpha in the
          verified excerpts. Long-only 9.18% / 0.64 / -15.15%.
        pos3_h12:  spread mean +0.10%/mo | FF5 alpha -0.18%/mo
          (t_ols -0.64, t_nw -1.08) — no published alpha in the
          verified excerpts. Long-only 9.66% / 0.68 / -13.90%.
      Robustness diagnostic (rank-based equal-count quintiles,
      /tmp scratch, same engine otherwise): pos12_h3 alpha +0.10%/mo
        (t +0.21), pos12_h12 -0.07%/mo (t -0.18), pos12_h36 -0.33%/mo
        (t_nw -2.72) — same conclusion: alphas ~0 at short holds,
        negative at long holds. The verdict does not depend on the
        quintile convention (D2).
      Manual check: AAPL POS over Jan-Nov 2021 (12m formation,
        signal Dec 2021) = 0.5391 on 230 valid trading days —
        verified by hand against the daily panel.
      January seasonality (rank-based diagnostic): January spread
        mean -2.01% (h3) / -2.73% (h12) / -3.33% (h36) per month over
        5 Januarys — REVERSED vs the paper's positive-January claim.
    VERDICT: HONEST NEGATIVE on the proxy universe. The published
    FF5 alphas (0.90/0.86/0.75/0.52/0.36% per month) do NOT
    replicate in the PIT S&P 500 over 2022-2026: measured alphas
    are +0.02/-0.05/-0.13/-0.36/-0.31% per month, i.e. ~0.9pp below
    published at every holding, and significantly negative at 36-
    and 60-month holds. The raw top-minus-bottom return is positive
    at short holds (top CAGR beats bottom by ~2-6pp) but is fully
    explained by FF5 factor loadings (R2 0.17-0.34) — in large caps
    POS behaves as a value proxy, not an independent alpha. The
    January seasonality is reversed. This falsifies the LARGE-CAP
    PROXY implementation, not the paper itself: the paper locates
    the effect in young small-medium firms that the S&P 500 proxy
    excludes by construction, and the 57-month window is one regime
    (2022 bear + 2023-25 rally). A CRSP-based test would be needed
    to falsify the paper. PROMOTION RECOMMENDATION: HOLD — do not
    promote; keep in sandbox. Revisit only if a broader (small-cap
    inclusive) universe becomes available.

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
  - New validation run -> update WHERE TO FIND RESULTS with new file paths
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
  - Source correction -> update SOURCE block and paper_algorithm_map.csv
  - Corrigendum (JEF 88, DOI 10.1016/j.jempfin.2026.101744) content is
    UNVERIFIED: if its text becomes readable and it changes the POS
    definition or any table, update SOURCE and the signal accordingly
    and re-validate; do not assume it is a typo fix.
  Do not leave stale documentation. A file whose docs contradict its code
  is worse than a file with no docs. When in doubt, mark a section
  "needs review" rather than leaving it wrong.
"""

import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from algo import Algo  # noqa: E402,F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402
from taa_common.loaders import main_plus_pit_panel  # noqa: E402

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DATA_DIR = os.path.join(REPO_ROOT, "data")

# ============================================================
# POSITIVITY MOMENTUM MODE REGISTRY
# ============================================================
POS_MODE_REGISTRY = {
    # Headline formation (12-month POS) x all five published holdings.
    "pos12_h3": {
        "label": "POS-12m, 3m hold (published FF5 alpha 0.90%/mo)",
        "formation": 12,
        "holding": 3,
    },
    "pos12_h6": {
        "label": "POS-12m, 6m hold (published FF5 alpha 0.86%/mo)",
        "formation": 12,
        "holding": 6,
    },
    "pos12_h12": {
        "label": "POS-12m, 12m hold (published FF5 alpha 0.75%/mo)",
        "formation": 12,
        "holding": 12,
    },
    "pos12_h36": {
        "label": "POS-12m, 36m hold (published FF5 alpha 0.52%/mo)",
        "formation": 12,
        "holding": 36,
    },
    "pos12_h60": {
        "label": "POS-12m, 60m hold (published FF5 alpha 0.36%/mo; no cohort completes 60m in our 58m window — D7)",
        "formation": 12,
        "holding": 60,
    },
    # Formation sensitivity at the 12-month holding.
    "pos6_h12": {
        "label": "POS-6m, 12m hold (no published alpha in verified excerpts)",
        "formation": 6,
        "holding": 12,
    },
    "pos3_h12": {
        "label": "POS-3m, 12m hold (no published alpha in verified excerpts)",
        "formation": 3,
        "holding": 12,
    },
}
MODE_REGISTRY = POS_MODE_REGISTRY

# Published 12-month-POS monthly FF5 alphas by holding period (%, from
# the paper's abstract/introduction). Used only for the validation table.
PUBLISHED_ALPHA_PCT = {3: 0.90, 6: 0.86, 12: 0.75, 36: 0.52, 60: 0.36}

# First signal month (month-end). The PIT price panel is complete only
# from 2021, so earlier signal months would be survivor-only; all modes
# start here so every formation window lies inside the PIT era.
FIRST_SIGNAL = pd.Timestamp("2021-12-31")
# A stock must have daily returns on >= this share of the formation
# window's trading days to enter a sort (D6).
MIN_COVERAGE = 0.80

_PANEL = None
_MEMBERSHIP = None


def _load_panel() -> pd.DataFrame:
    """PIT S&P 500 daily closes (LABELED PROXY universe): current
    members (1995->) overlaid with removed members (2021->)."""
    global _PANEL
    if _PANEL is None:
        _PANEL = main_plus_pit_panel(ensure_cache("sp500_prices.parquet"), ensure_cache("sp500_pit_prices.parquet"))
        _PANEL = _PANEL.sort_index()
        _PANEL.index = pd.to_datetime(_PANEL.index).tz_localize(None)
        _PANEL.index = _PANEL.index.as_unit("ns")
        _PANEL = _PANEL[~_PANEL.index.duplicated(keep="first")]
    return _PANEL


def _load_membership() -> pd.DataFrame:
    """S&P 500 membership spells (ticker, date_added, date_removed)."""
    global _MEMBERSHIP
    if _MEMBERSHIP is None:
        mem = pd.read_csv(os.path.join(DATA_DIR, "membership", "sp500.csv"))
        mem["date_added"] = pd.to_datetime(mem["date_added"]).dt.as_unit("ns")
        mem["date_removed"] = pd.to_datetime(mem["date_removed"], errors="coerce").dt.as_unit("ns")
        _MEMBERSHIP = mem
    return _MEMBERSHIP


def _members_asof(m: pd.Timestamp) -> set:
    """Tickers that are index members as of month-end m (PIT)."""
    mem = _load_membership()
    added = mem["date_added"] <= m
    not_removed = mem["date_removed"].isna() | (mem["date_removed"] > m)
    return set(mem.loc[added & not_removed, "ticker"])


def _month_ends(px: pd.DataFrame) -> pd.DatetimeIndex:
    """Last trading day of each calendar month, dropping a trailing
    incomplete month (data ends mid-month)."""
    s = px.index.to_series()
    me = s.groupby(px.index.to_period("M")).max()
    me = pd.DatetimeIndex(me.values).as_unit("ns")
    # Drop the final month-end if it is not a plausible month-end and
    # no later month exists (partial month at the end of the panel).
    if len(me) >= 2 and me[-1].day < 28:
        me = me[:-1]
    return me


def _quintile_masks(pos: pd.Series):
    """Top/bottom quintile masks by POS value vs the cross-sectional
    20/40/60/80 percentiles (D2). Ties at a breakpoint fall in the
    lower group."""
    bps = np.percentile(pos.values, [20, 40, 60, 80])
    q = np.zeros(len(pos), dtype=int)
    for bp in bps:
        q += (pos.values > bp).astype(int)
    top = pos.index[q == 4]
    bot = pos.index[q == 0]
    return list(top), list(bot)


class PositivityResults:
    def __init__(self, B, B_short, X, equity, long_equity, spread, top_ret, bot_ret, picks, coverage, ff5):
        self.B = B  # long-only top-quintile holdings (avg of live cohorts)
        self.B_short = B_short  # short-leg holdings (avg of live cohorts)
        self.X = X  # gross returns (1 + monthly returns)
        self.equity = equity  # long-short spread equity (academic convention)
        self.long_equity = long_equity  # top-quintile long-only equity
        self.spread = spread  # monthly top-minus-bottom return
        self.top_ret = top_ret
        self.bot_ret = bot_ret
        self.picks = picks  # signal month -> (top tickers, bottom tickers)
        self.coverage = coverage  # signal month -> (n_members, n_eligible, n_top, n_bot)
        self.ff5 = ff5  # FF5 alpha dict (see _ff5_alpha)


class PositivityMom(Algo):
    """Positivity / long-lasting momentum (Chen, Jiang, Liu & Zhu 2026):
    quintile sorts on the share of up-days over the past k months
    (skipping the most recent month), overlapping h-month holds."""

    SELF_LOADING = True

    def __init__(self, formation: int = 12, holding: int = 12, mode: str = "pos12_h12", **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.formation = int(formation)
        self.holding = int(holding)
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "PositivityMom":
        key = mode.lower()
        if key not in POS_MODE_REGISTRY:
            raise ValueError(f"Unknown positivity-mom mode: {mode}")
        cfg = POS_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return PositivityMom(formation=cfg["formation"], holding=cfg["holding"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> PositivityResults:
        px = _load_panel()
        k, h = self.formation, self.holding
        dr = px.pct_change(fill_method=None)
        me = _month_ends(px)
        px_me = px.loc[me]
        mr = px_me.pct_change(fill_method=None)  # monthly returns, month-end index
        X = 1.0 + mr.fillna(0.0)

        # Signal months: formation window [m-k+1, m-1] in calendar months.
        sig_months = [m for m in me if m >= FIRST_SIGNAL]
        picks, coverage = {}, {}
        # cohorts: list of dicts with live weight Series for top/bottom legs.
        live = []  # each: {"top_w": Series, "bot_w": Series, "born": m, "dies": m+h}
        B_rows, Bs_rows = {}, {}
        spread, top_ret, bot_ret = {}, {}, {}
        for m in sig_months:
            # --- formation: POS over calendar months [m-k+1, m-1] ---
            # Paper windows t-k:t-2 with the sort at end of t-1 == our
            # signal month m: months m-k+1 .. m-1 (k-1 calendar months).
            start_per = (m - pd.DateOffset(months=k - 1)).to_period("M")
            end_per = (m - pd.DateOffset(months=1)).to_period("M")
            mask = (dr.index.to_period("M") >= start_per) & (dr.index.to_period("M") <= end_per)
            win = dr[mask]
            n_days = len(win)
            members = _members_asof(m)
            cand = [t for t in members if t in px.columns]
            pos_vals = {}
            for t in cand:
                col = win[t]
                valid = col.notna()
                if valid.sum() >= MIN_COVERAGE * n_days and valid.sum() > 0:
                    pos_vals[t] = float((col[valid] >= 0).mean())
            pos = pd.Series(pos_vals)
            if len(pos) < 50:
                continue
            top, bot = _quintile_masks(pos)
            picks[m] = (top, bot)
            coverage[m] = (len(members), len(pos), len(top), len(bot))
            if top and bot:
                live.append(
                    {
                        "top_w": pd.Series(1.0 / len(top), index=top),
                        "bot_w": pd.Series(1.0 / len(bot), index=bot),
                        "born": m,
                        "dies": m + pd.DateOffset(months=h),
                    }
                )
            # --- holding month m+1 is priced below in the holding loop;
            #     cohorts are stepped month by month after all signals
            #     are known. We accumulate holdings per holding month
            #     here by stepping `live` through the months that
            #     follow this signal month. To keep the loop simple and
            #     exact, the stepping happens in a second pass below.
        # --- second pass: step live cohorts through holding months ---
        hold_months = [m for m in me if m > FIRST_SIGNAL]
        for t in hold_months:
            active = [c for c in live if c["born"] < t <= c["dies"]]
            if not active:
                continue
            r = mr.loc[t]
            bl = pd.Series(0.0, index=px.columns)
            bs = pd.Series(0.0, index=px.columns)
            tr = br = 0.0
            for c in active:
                for leg, wkey in (("top", "top_w"), ("bot", "bot_w")):
                    w = c[wkey]
                    rr = r.reindex(w.index)
                    valid = rr.notna()
                    if not valid.any():
                        continue
                    wv = w[valid] / w[valid].sum()
                    leg_ret = float((wv * rr[valid]).sum())
                    if leg == "top":
                        tr += leg_ret / len(active)
                        bl = bl.add(wv / len(active), fill_value=0.0)
                    else:
                        br += leg_ret / len(active)
                        bs = bs.add(wv / len(active), fill_value=0.0)
                    # Drift weights to end of month (D3 buy-and-hold).
                    w_new = wv * (1.0 + rr[valid])
                    c[wkey] = w_new / w_new.sum()
            B_rows[t] = bl
            Bs_rows[t] = bs
            top_ret[t] = tr
            bot_ret[t] = br
            spread[t] = tr - br
        B = pd.DataFrame(B_rows).T.sort_index()
        B_short = pd.DataFrame(Bs_rows).T.sort_index()
        spread_s = pd.Series(spread).sort_index()
        top_s = pd.Series(top_ret).sort_index()
        bot_s = pd.Series(bot_ret).sort_index()
        equity = (1.0 + spread_s).cumprod()
        long_equity = (1.0 + top_s).cumprod()
        ff5 = _ff5_alpha(spread_s, h)
        return PositivityResults(
            B=B,
            B_short=B_short,
            X=X,
            equity=equity,
            long_equity=long_equity,
            spread=spread_s,
            top_ret=top_s,
            bot_ret=bot_s,
            picks=picks,
            coverage=coverage,
            ff5=ff5,
        )


__all__ = ["PositivityMom", "POS_MODE_REGISTRY", "MODE_REGISTRY", "PositivityResults"]


# ============================================================
# FF5 alpha of the long-short spread + validation helpers
# ============================================================


def _ff5_alpha(spread: pd.Series, holding: int) -> dict:
    """OLS of (spread - RF) on the Fama-French 5 factors (monthly,
    Kenneth French library via the repo cache). Returns alpha in
    %/month plus OLS and Newey-West t-stats (Bartlett, lag = holding).
    Alignment is by calendar month (FF5 index is month-start)."""
    ff5 = pd.read_parquet(ensure_cache("french_ff5_monthly.parquet"))
    ff5.index = pd.to_datetime(ff5.index).tz_localize(None).as_unit("ns")
    ff5 = ff5 / 100.0
    ff5.index = ff5.index.to_period("M")
    y = spread.copy()
    y.index = y.index.to_period("M")
    df = pd.DataFrame({"y": y - ff5["RF"].reindex(y.index)})
    for c in ("Mkt-RF", "SMB", "HML", "RMW", "CMA"):
        df[c] = ff5[c].reindex(y.index)
    df = df.dropna()
    if len(df) < 24:
        return {
            "alpha_pct": float("nan"),
            "t_ols": float("nan"),
            "t_nw": float("nan"),
            "n": len(df),
            "r2": float("nan"),
            "mean_pct": float(spread.mean() * 100),
        }
    X = np.column_stack([np.ones(len(df)), df[["Mkt-RF", "SMB", "HML", "RMW", "CMA"]].values])
    yv = df["y"].values
    beta, *_ = np.linalg.lstsq(X, yv, rcond=None)
    resid = yv - X @ beta
    n, k = X.shape
    s2 = float(resid @ resid / (n - k))
    cov_ols = s2 * np.linalg.inv(X.T @ X)
    se_ols = float(np.sqrt(cov_ols[0, 0]))
    # Newey-West (Bartlett weights, lag = holding months).
    lag = int(holding)
    meat = X.T @ X * 0.0
    for j in range(len(df)):
        meat += np.outer(X[j], X[j]) * resid[j] ** 2
    for lag_j in range(1, lag + 1):
        w = 1.0 - lag_j / (lag + 1.0)
        for j in range(lag_j, len(df)):
            meat += w * resid[j] * resid[j - lag_j] * (np.outer(X[j], X[j - lag_j]) + np.outer(X[j - lag_j], X[j]))
    cov_nw = np.linalg.inv(X.T @ X) @ meat @ np.linalg.inv(X.T @ X)
    se_nw = float(np.sqrt(cov_nw[0, 0]))
    ss_tot = float(((yv - yv.mean()) ** 2).sum())
    return {
        "alpha_pct": float(beta[0] * 100),
        "t_ols": float(beta[0] / se_ols) if se_ols > 0 else float("nan"),
        "t_nw": float(beta[0] / se_nw) if se_nw > 0 else float("nan"),
        "n": n,
        "r2": float(1.0 - (resid @ resid) / ss_tot) if ss_tot > 0 else float("nan"),
        "mean_pct": float(spread.mean() * 100),
    }


def _stats_longonly(r: pd.Series) -> dict:
    """CAGR / Sharpe (rf=0) / vol / MaxDD of a monthly return series."""
    r = r.dropna()
    eq = (1.0 + r).cumprod()
    n = len(r)
    cagr = float(eq.iloc[-1] ** (12.0 / n) - 1.0) if n > 0 else 0.0
    vol = float(r.std() * np.sqrt(12))
    sharpe = float(r.mean() / r.std() * np.sqrt(12)) if r.std() > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return {
        "cagr": cagr,
        "sharpe": sharpe,
        "vol": vol,
        "maxdd": maxdd,
        "n": n,
        "start": eq.index[0],
        "end": eq.index[-1],
    }


def _worst_episodes(equity: pd.Series, top: int = 3):
    dd = equity / equity.cummax() - 1.0
    out, work = [], dd.copy()
    for _ in range(top):
        tr = work.idxmin()
        if work.min() >= -0.005:
            break
        pk = equity.loc[:tr].idxmax()
        out.append((pk, tr, float(work.min())))
        work.loc[pk:tr] = 0.0
    return out


if __name__ == "__main__":
    print("Positivity / long-lasting momentum (Chen, Jiang, Liu & Zhu 2026)")
    print("Proxy universe: PIT S&P 500 (current + removed members), members as of signal month")
    print(
        "Published (12m POS, monthly FF5 alpha, top-minus-bottom): "
        "h3 0.90% / h6 0.86% / h12 0.75% / h36 0.52% / h60 0.36%"
    )
    print()
    for _mode in POS_MODE_REGISTRY:
        _algo = PositivityMom.from_registry(_mode)
        _res = _algo.run()
        _f = _algo.formation
        _h = _algo.holding
        _ff = _res.ff5
        _pub = PUBLISHED_ALPHA_PCT.get(_h) if _f == 12 else None
        _pub_s = f"published {_pub:.2f}%/mo" if _pub is not None else "no published alpha (verified excerpts)"
        _gap = f"gap {_ff['alpha_pct'] - _pub:+.2f}pp" if _pub is not None else ""
        _st = _stats_longonly(_res.top_ret)
        _cov = list(_res.coverage.values())
        _nmem = float(np.mean([c[0] for c in _cov])) if _cov else 0
        _nelig = float(np.mean([c[1] for c in _cov])) if _cov else 0
        print(
            f"{_mode} (POS-{_f}m, hold {_h}m): "
            f"{_res.spread.index[0].date()} -> "
            f"{_res.spread.index[-1].date()} (n={len(_res.spread)}m)",
            flush=True,
        )
        print(
            f"   spread mean {_ff['mean_pct']:+.2f}%/mo | FF5 alpha "
            f"{_ff['alpha_pct']:+.2f}%/mo (t_ols={_ff['t_ols']:+.2f}, "
            f"t_nw(lag={_h})={_ff['t_nw']:+.2f}, R2={_ff['r2']:.2f}, "
            f"n={_ff['n']}) | {_pub_s} {_gap}",
            flush=True,
        )
        print(
            f"   top-quintile long-only: CAGR={_st['cagr']:+.2%} "
            f"Sharpe={_st['sharpe']:+.2f} Vol={_st['vol']:.2%} "
            f"MaxDD={_st['maxdd']:.2%}",
            flush=True,
        )
        print(
            f"   coverage/signal month: members~{_nmem:.0f} "
            f"eligible~{_nelig:.0f} top/bot~"
            f"{np.mean([c[2] for c in _cov]):.0f}/"
            f"{np.mean([c[3] for c in _cov]):.0f}",
            flush=True,
        )
        for _pk, _tr, _dd in _worst_episodes(_res.long_equity):
            print(f"   long-only worst episode: peak {_pk.date()} -> trough {_tr.date()} ({_dd:.2%})", flush=True)
        _worst_spread = _res.spread.nsmallest(3)
        for _d, _v in _worst_spread.items():
            print(f"   worst spread month: {_d.date()} {_v:+.2%}", flush=True)
        print(flush=True)
