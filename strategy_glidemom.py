#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WINNERS GLIDE, LOSERS STUMBLE — Wen & Feng (2026) reversal-tilted momentum.

Signal: at each month-end t, classic 12-1 momentum
    M = P_{t-1} / P_{t-12} - 1         (skips the most recent month)
and the paper's parameter-free tilted factor
    B = (1 + r) * M,   r = P_t / P_{t-1} - 1   (most recent month's return).
Sort the cross-section into deciles on B (paper mode) or on M (control),
equal-weight LONG the top decile / SHORT the bottom decile, held one
month, monthly rebalance. S&P 500 PIT universe (labeled reconstruction).

SOURCE:
  - Paper: Juncheng Wen (HKUST) & Taiyang Feng (HK PolyU), "Winners
    Glide, Losers Stumble: A Behavioral Reversal Tilt to Momentum."
    Working paper, this version June 2026 (dated June 29, 2026);
    SSRN 7019599, posted 10 Jul 2026, rev. 18 Jul 2026.
    https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7019599
  - Full text READ (29 pp., author-hosted PDF, saved to
    docs/literature/wen_feng_winners_glide_2026.pdf). This is an
    implementation of the paper's stated construction (Sec. 2-3),
    not an abstract-only reconstruction.
  - Exact construction (paper Sec. 2, verified from the PDF):
      * Universe: CRSP U.S. common stocks (sharetype NS / EQTY / COM,
        domestic), Jan 1926-Dec 2025; total-return index from daily
        returns incl. dividends and delisting returns; NO price screen;
        drop the smallest 0.1% by month-end capitalization each month;
        drop months with < 100 eligible stocks; a stock needs the 12
        months of history the signals require. Resulting factor series
        1927-2025, 1,187 monthly cross-sections.
      * Signals (month-end t, only information through close of t):
        M = P_{t-1}/P_{t-12} - 1, r = P_t/P_{t-1} - 1, and
        B = (P_t/P_{t-12} - 1) - (P_t/P_{t-1} - 1) = (1 + r) * M
        (an exact algebraic identity in simple returns, Sec. 3.1; the
        paper verifies max |B - (1+r)M| = 1.4e-14 in double precision;
        our run_validation() re-checks the identity on our panel).
        B keeps momentum's skip: the recent month enters ONLY
        multiplicatively; the standalone r term is discarded (Sec. 3.2).
      * Portfolios: decile sort on the signal, equal-weighted
        top-minus-bottom (winner-minus-loser), held one month, monthly
        rebalance. Primary spec uses full-universe breakpoints (no NYSE
        breakpoints); NYSE-breakpoint / size-floored variants are
        robustness in Sec. 8.
  - Published numbers (U.S., 1927-2025, EW decile L/S, Table 2):
      classic momentum M:  ann. return 11.1%, vol 29.2%, Sharpe 0.38,
                           t(return) 3.83
      reversal-tilted B:   ann. return 18.8%, vol 24.1%, Sharpe 0.78,
                           t(return) 7.76
      B - M increment:     Sharpe 0.81; FF5+UMD+STR alpha 8.51%/yr
                           (t = 5.96; short leg alone 8.44%, t = 6.52)
      legs (Table 4):      long-leg Sharpe M 0.82 vs B 0.79 (a wash);
                           short-leg Sharpe M -0.25 vs B -0.05 -- the
                           ENTIRE improvement is on the short leg.
      tails (Table 7):     skewness -3.68 (M) -> -2.73 (B); B loses less
                           in all 10 of M's worst months; 1st-percentile
                           month -27.6% -> -22.5%.
      size (Sec. 8):       the premium concentrates in small caps
                           (within-tercile B-M alpha: small 5.68%/yr
                           t=4.5, mid 0.40%, large 0.35%); value-weighted
                           it collapses (alpha 1.5%, t=1.2, n.s.). In
                           ex-ante size-floored universes (Table 10)
                           the B-M short-leg alpha is 2.14%/yr at
                           >= NYSE 20th pct, 1.25%/yr even at >= NYSE
                           60th pct (1927-2025), but over 2000-2025 only
                           the NYSE-20th short leg stays significant
                           (0.98%, t=2.1). Size-floored Sharpe (Table 8):
                           >= NYSE 40th: M 0.52 -> B 0.62; >= NYSE 60th:
                           M 0.48 -> B 0.58. AUTHORS' HONEST BOUND: the
                           tradable premium is ~1-2%/yr in the shortable
                           small-to-mid-cap range, less in recent decades.
  - Our deviations / labeled assumptions (A1-A6):
      A1 — Universe: S&P 500 PIT members (data/investable_universe
           members_on) on the repo sp500_prices.parquet panel, 1996+
           signals, instead of the full CRSP universe 1927-2025. The
           S&P 500 is approximately the paper's >= NYSE 60th-percentile
           slice -- the segment where the paper itself says the premium
           is thinnest (large-cap within-tercile alpha 0.35%/yr). The
           paper's +0.40 Sharpe uplift is therefore NOT the expectation
           here; its size-floored uplift (+0.10) and its 1-2%/yr
           tradable bound are.
      A2 — Panel coverage / survivorship (inherited from the repo panel,
           same caveat as sandbox_strategy_smad.py): sp500_prices has a
           fixed later-vintage column set, so early PIT cross-sections
           are thin and survivor-tilted -- eligible names (PIT members
           with a valid 12m signal) number ~143 of 471 members in
           Jul 1996, ~253/487 in Jul 2008, ~491/506 in Jul 2026 (mean
           ~300/month). Delisted/bankrupt members are largely missing,
           which dodges some of the worst losers and flatters BOTH legs;
           the B-vs-M comparison on the identical eligible set is the
           honest test, not either leg's level.
      A3 — No capitalization data in the price panel, so the paper's
           "drop smallest 0.1% by cap" screen is not applied (it removes
           ~0-1 names/month in an index universe; immaterial here). The
           paper's <100-eligible-months drop IS applied (never binds:
           minimum eligible month is ~140 names).
      A4 — Returns are from the panel's adjusted daily closes (dividends
           reinvested via the adjustment; delisting returns absent --
           see A2). Paper uses CRSP total returns incl. delisting.
      A5 — Execution: month-end-close signal, weights held from the next
           trading day (repo AlgoResult shift-1 convention), gross of
           costs/borrow fees. The paper is also month-end-close,
           one-month hold, gross; its Sec. 8.3 notes B's incremental
           turnover vs M is small (~64%/yr one-way in small caps;
           break-even ~880bp one-way), and the B-M increment is nearly
           borrow-neutral because both books short the same loser decile.
      A6 — Long-only mode (glidemom_longonly) is a DIAGNOSTIC of the
           paper's long leg, not a paper portfolio: the paper's claim is
           that the long leg is a wash (Sharpe 0.82 vs 0.79), so this
           mode should track a plain top-decile momentum long book.
  - Validation design: the paper's claim is RELATIVE (B vs M on the
    identical universe), so run_validation() tests, on our universe:
    (1) B-M increment mean / Sharpe / t (paper full-universe: Sharpe
        0.81; investable-range alphas 1.25-2.14%/yr);
    (2) Sharpe uplift B vs M (paper: +0.40 full, +0.10 at >=NYSE 60th);
    (3) leg decomposition -- gain must sit on the short leg, long legs
        near-identical (paper: long 0.82 vs 0.79);
    (4) tail shape -- skewness less negative for B, B loses less in
        M's worst months (paper: 10/10), crash windows 2009/2020/2022.
  - PROMOTION (2026-10-22, at Maulin's direction — the
    promote-genuinely-work follow-on set): promoted from
    research/sandbox/sandbox_strategy_glidemom.py to this root file
    after the sandbox validation was re-run on 2026-10-22 and
    reproduced the sandbox numbers EXACTLY (see WHERE TO FIND
    RESULTS). Promotion changes are plumbing only — no signal,
    threshold, universe, cadence, or execution-lag changes:
    (1) SELF_LOADING = True added alongside the sandbox's
        PIT_MANAGED_UNIVERSE = True (the class self-loads its panel
        via ensure_cache and ignores the runner's panel — the same
        declaration pair as strategy_smad.py, the root file this
        strategy's structure follows; declare-then-use handling in
        the runner treats the pair as exempt and supplies an SPY
        placeholder panel, which run() ignores);
    (2) from_registry now copies the nested "tickers" dict as well
        as the top-level registry dict (AGENT_PROCEDURES S2.6 — the
        sandbox copied only the top level);
    (3) run() signature default S=None (root-file pattern; the
        runner's algo.run(sub) call is unaffected);
    (4) repo-root path resolution (the sandbox resolved REPO_ROOT
        two directories up from research/sandbox/; this file resolves
        it as its own directory) and an __all__ export list;
    (5) import block sorted to the root files' order (ruff I001 —
        the sandbox is not linted, the root is);
    (6) the MAINTENANCE NOTE below now carries the standard root-file
        wording (copied from strategy_finlabmombreadth.py) in place
        of the sandbox's custom note, and WHERE TO FIND RESULTS was
        rewritten for the root locations. The sandbox's load-bearing
        warnings from its custom note (the exact B = (1 + r) * M
        identity is the strategy; verdicts are B-vs-M relative, never
        levels) are preserved in SOURCE / PAPER-UNIQUE ITEMS above.

ALGORITHM INTUITION:
  Winners climb smoothly; losers fall in fits and starts, punctuated by
  sharp technical rebounds that revert (disposition effect: investors
  cling to losers and bid them up on any hint of good news; the rebound
  fades as the bad news resurfaces). Classic momentum's short leg is
  therefore its weak, crash-prone side: it shorts losers indiscriminately,
  including the ones mid-rebound and the ones yet to rebound. Multiplying
  momentum by the gross recent return, (1 + r), re-ranks ONLY through
  the interaction r*M: for a loser (M < 0) that has rebounded (r > 0),
  B is MORE negative -- short it harder, fade the rebound; for a loser
  still falling (r < 0), B is less negative -- short it less, which is
  also exactly the name that detonates a momentum crash when the bear
  market turns. For winners the multiplier barely re-ranks. The bet is
  parameter-free: conditional reversal, harvested only inside the
  momentum ranking and only where reversal is >3x stronger (among past
  losers), beats unconditional short-term reversal (the STR factor) --
  the paper's spanning tests keep an 8.5%/yr alpha after STR.

WHEN IT WORKS:
  Choppy declines and bear-market turns, where loser rebounds are
  frequent and revert: the tilt shorts the rebounds and underweights
  the not-yet-rebounded losers that lead crashes, so B should lose
  less in momentum-crash months (paper: less in 10/10 worst months;
  1932-08 -85.5% -> -52.3%, 2001-01 -80.0% -> -42.9%) and show a
  thinner left tail (skew -3.68 -> -2.73). Our window's test episodes:
  the 2009 rebound crash, the 2020 COVID rebound, the 2000-2002 unwind.

WHEN IT DOESN'T:
  Large-cap / value-weighted / recent-decade implementations: the
  premium lives where reversal escapes arbitrage (small, illiquid,
  costly-to-borrow names); the paper's own VW alpha is insignificant
  and its 2000-2025 large-cap short-leg alpha fades to 0.11% (t=0.3).
  Our S&P 500 universe is exactly that hostile segment, so a small or
  null B-M here does NOT falsify the paper -- and a large one should
  be suspected. Also: when momentum itself has no premium in the
  universe/period (our panel's decile momentum is weak post-2008, as
  is French UMD 2009-2018), a tilt on top of it cannot manufacture
  one; B can only re-rank M's book, not rescue it.

PAPER-UNIQUE ITEMS:
  - The exact multiplicative form B = (1 + r) * M -- equivalently
    (Pt/Pt-12 - 1) - (Pt/Pt-1 - 1) in simple returns -- and the fact
    that it is NOT 11-month momentum: under simple returns the
    subtraction does not cancel the recent month, it scales M by it
    (under log returns B collapses to plain M; the whole effect is a
    simple-returns interaction).
  - The skip is kept, not dropped: B discards the standalone r (the
    microstructure-contaminated level) and keeps only r*M.
  - 100% short-leg locus: long legs are statistically identical
    (0.82 vs 0.79); every basis point of the gain is the short leg.
  - Crash relief by composition, not by timing/vol-scaling: B holds
    less of the not-yet-rebounded losers before a crash arrives, so
    the tail improvement survives even in large-cap universes where
    the return premium does not (Table 8: skew nearly halved and
    MaxDD ~15pp shallower at both NYSE 40th/60th floors).
  - No estimated parameters, no thresholds, no vol target: the only
    "parameter" is the canonical 12-1 formation itself.

DRAWDOWN ANATOMY (all OBSERVED in our 1996-2026 run, 2026-10-22,
  unless marked inferred; monthly-factor = paper Table-2 style,
  Algo = daily equity of the 0.5/-0.5 modes):
  - Episode 1: the two-decade bleed (structural). Both L/S books peak
    in Mar 2000 and never recover: Algo glidemom_ls peak 2000-03-07 ->
    trough 2024-01-02, -67.48%, unrecovered at 2026-10-09; the control
    is worse on every dimension (peak 2000-03-10 -> trough 2024-01-02,
    -75.96%). Monthly-factor MaxDD: M -96.04% vs B -92.67% (compounded
    decile spreads; the paper's size-floored factor MaxDDs are also
    -80% to -96% by construction). Mechanism: decile momentum on this
    large-cap survivor-tilted panel is a negative-carry factor after
    2000 (subperiod Sharpe 2009-2018: M -0.40), so the "drawdown" is
    mostly the base factor's lost decades, not a single crash — and
    the tilt shaves ~8.5pp off it without changing its shape. Lesson:
    B is a re-ranking of M's book, not a rescue of it. [observed]
  - Episode 2: GFC rebound crash, holding months Mar-Jun 2009.
    Monthly LS cum: M -68.51% vs B -57.61%. The single worst holding
    month for both is Apr 2009 (distressed financials rebounding:
    e.g. the Feb-2009 loser decile's names rose +27% on average in
    Mar 2009 and harder in April): M -53.46% vs B -46.45%. Mechanism:
    exactly the paper's — B came in short LESS of the not-yet-rebounded
    losers (their r < 0 shrank their B) and short MORE of the already-
    rebounding ones, so the crash still hits (the tilt cannot dodge a
    rebound it is designed to fade once the rebound is market-wide)
    but ~11pp less hard over the window. B loses less in 8 of M's 10
    worst months overall (paper: 10/10). [observed]
  - Episode 3: dot-com unwind, holding months 2000-2002. Cum LS:
    M -26.73% vs B -16.18% — the tilt's largest window-level gain in
    our sample, same rebound-fading mechanism as Episode 2 operating
    over a slower, choppier decline (the regime the paper's story
    fits best). [observed] By contrast the fast V-shaped episodes
    help less dramatically but still positively: COVID Feb-May 2020
    cum M +1.55% vs B +8.65%; 2022 bear cum M +12.37% vs B +16.66%
    (in 2022 the short leg PAID — falling losers kept falling — and
    B's underweight of still-falling losers cost it nothing because
    its overweight of rebounders, which kept failing, paid). [observed]
  - Long-leg note: glidemom_longonly's worst episode is the plain
    equity crash — peak 2007-12-10 -> trough 2009-03-09, -54.98%,
    recovered 2013-01-25. The long leg is beta with a momentum tilt;
    the paper never claims otherwise (long legs 0.82 vs 0.79). [observed]
  - The paper's 1932/1939 episodes (M -85% months) are outside our
    window (inferred context only, not observed here).

WHERE TO FIND RESULTS:
  - Code: strategy_glidemom.py (root; promoted 2026-10-22).
    Sandbox original kept as record:
    research/sandbox/sandbox_strategy_glidemom.py.
  - Spec: docs/specs/strategy_glidemom.md (builder-grade, per-mode
    parameter tables). CI test: tests/test_glidemom.py.
  - Paper: docs/literature/wen_feng_winners_glide_2026.pdf (29 pp.,
    author-hosted via residualinertia.com; SSRN 7019599).
  - Paper map: data/paper_algorithm_map.csv — one row per mode
    (glidemom_ls, glidemom_mom_ls, glidemom_longonly); rows to be
    added by the coordinator on the promotion commit (this file's
    author does not edit the map).
  - Data: data/sp500_prices.parquet (builder
    data/pull_sp500_prices.py) + data/membership/sp500.csv (PIT
    membership, via data/investable_universe.members_on; builder
    data/pull_membership.py) — both ALREADY registered in
    data/ensure_cache.py, no new registrations needed; French
    FF5/UMD caches (french_ff5_monthly.parquet /
    french_mom_monthly.parquet, also already registered) for the
    spanning diagnostic in run_validation().
  - Validation: the __main__ block below (run_validation()); the
    sandbox validation was re-run on 2026-10-22 at promotion and
    reproduced every number below exactly. Library runner numbers
    will land in data/final_summary_report.strategy_glidemom.csv
    (gitignored, regenerated by scoped runs).
  - Our run (2026-10-22; signals Jan 1996-Oct 2026; monthly-factor
    holding months Feb 1996-Sep 2026, 368 months, avg 299 eligible):
      identity check: max |B - (1+r)M| identity error 3.6e-15
        (paper: 1.4e-14) — construction verified.
      Monthly factor (paper Table-2 style, EW decile L/S):
        M control: ann -2.02%, vol 27.19%, Sharpe -0.07 (t -0.41),
                   skew -1.05, MaxDD -96.04%, worst month -53.46%
        B tilted:  ann -0.51%, vol 26.44%, Sharpe -0.02 (t -0.11),
                   skew -0.62, MaxDD -92.67%, worst month -46.45%
        B - M:     ann +1.52%, vol 4.17%, Sharpe +0.36, t +2.01;
                   FF3+UMD alpha (OLS, no STR in repo caches) +1.25%/yr
                   (t +1.67). Paper: B-M Sharpe 0.81 EW / 0.23 VW;
                   FF5+UMD+STR alpha 8.51% (full CRSP universe).
      Algo modes (daily equity, repo compute_stats convention —
      CAGR by calendar years, Sharpe = CAGR/vol; gross):
        glidemom_ls:      CAGR -0.92%, Sharpe -0.07, MaxDD -67.48%
        glidemom_mom_ls:  CAGR -1.84%, Sharpe -0.14, MaxDD -75.96%
        glidemom_longonly: CAGR +17.14%, Sharpe +0.72, MaxDD -54.98%
        (long-only is flattered by the A2 survivor panel and is a
        long-leg diagnostic only — the L/S numbers are the headline.)
      Runner validation (run_all_strategies.py --strategy
      strategy_glidemom, 2026-10-22, exit 0, all 3 modes OK,
      0 omitted): runner numbers IDENTICAL to the standalone Algo
      numbers above on all three modes (the Algo stats already use
      the repo compute_stats convention). Equity ends 2026-10-09 —
      the sp500_prices.parquet PIT panel end, as for the other
      PIT strategies (e.g. smad).
      Relative-claim checks vs the paper: 6/6 PASS —
        (1) increment +1.52%/yr (t 2.01), inside the authors' own
            1-2%/yr tradable bound and their investable-range alphas
            (1.25-2.14%/yr at NYSE 20th-60th floors);
        (2) Sharpe uplift +0.06 (paper +0.40 full universe, +0.10 at
            >=NYSE 60th — ours is the same sign, somewhat smaller);
        (3) legs: long Sharpe 0.86 vs 0.86 (paper 0.82 vs 0.79 — a
            wash, as claimed); B-M gain split 87% short leg
            (paper ~100%);
        (4) tails: skew -1.05 -> -0.62 (paper -3.68 -> -2.73);
            B loses less in 8/10 of M's worst months (paper 10/10);
            B beats M cumulatively in the 2009 rebound, COVID, 2022
            and 2000-02 windows (see DRAWDOWN ANATOMY).
        Subperiod B-M: +0.11%/yr (1996-2007), +2.28%/yr (2009-2018),
            +3.03%/yr (2020-2026) — the increment GROWS in recent
            decades here, against the paper's large-cap fade; treat
            as a small-sample feature of this panel, not a refutation.
        Turnover: B 29.7%/mo one-way vs M 29.2%/mo (increment ~6%/yr)
            — the tilt is nearly turnover-neutral, as the paper claims
            (their small-cap increment is ~64%/yr; ours is lower
            because large-cap deciles are stickier).
      What does NOT replicate: the LEVELS. Both M (-0.07) and B
      (-0.02) have negative Sharpe on this universe/window vs the
      paper's 0.38/0.78 (1927-2025 CRSP) and 0.48/0.58 (>=NYSE 60th).
      Base decile momentum itself lost money in S&P 500 names over
      1996-2026 (French UMD over the same span is only +0.23 Sharpe
      and -0.18 over 2009-2018) — the tilt improves a weak base, it
      does not create a premium.
    VERDICT (2026-10-22): VALIDATED (structural / relative claim) as a
    LABELED RECONSTRUCTION — the paper's mechanism (short-leg re-ranking
    by (1+r), crash/skew relief, ~1-2%/yr increment in a large-cap
    universe) replicates on our panel with 6/6 checks passing, while
    the factor's absolute levels are NEGATIVE here because the base
    momentum factor is. Promotion-worthy as a tilt specification;
    NOT evidence for a standalone S&P 500 momentum book.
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

import logging
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = HERE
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
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files. The strategy self-loads
# the S&P 500 daily-close panel via ensure_cache (ALREADY registered in
# data/ensure_cache.py -> builder data/pull_sp500_prices.py); PIT
# membership comes from data.investable_universe (membership/sp500.csv,
# builder data/pull_membership.py, also already registered). No new
# ensure_cache registrations are needed for this strategy.
# PIT_MANAGED_UNIVERSE + SELF_LOADING (declare-then-use exempt); the
# runner's panel is ignored.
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
GLIDEMOM_MODE_REGISTRY = {
    "glidemom_ls": {
        "label": "Wen & Feng (2026) tilted factor B=(1+r)*M, decile L/S "
        "(top decile long / bottom decile short, EW, monthly)",
        "tickers": {"cash": "BIL"},
        "citation": (
            "Wen & Feng (2026) 'Winners Glide, Losers Stumble', SSRN "
            "7019599: B = (1 + r_lastmonth) * M(12-1), decile long-short, "
            "equal-weighted. Paper (CRSP 1927-2025): Sharpe 0.38 -> 0.78 "
            "vs plain momentum; tradable bound ~1-2%/yr in small/mid "
            "caps. Labeled reconstruction, S&P 500 PIT."
        ),
        "signal": "B",
        "long_only": False,
    },
    "glidemom_mom_ls": {
        "label": "Control: classic 12-1 momentum M decile L/S on the "
        "identical universe (the paper's relative claim needs it)",
        "tickers": {"cash": "BIL"},
        "citation": (
            "Control leg for Wen & Feng (2026): plain M = "
            "P_{t-1}/P_{t-12} - 1 decile long-short, same eligible set, "
            "same deciles, same execution as glidemom_ls."
        ),
        "signal": "M",
        "long_only": False,
    },
    "glidemom_longonly": {
        "label": "Diagnostic: B top decile long-only (paper's long leg; "
        "expected to be a wash vs plain momentum's long leg)",
        "tickers": {"cash": "BIL"},
        "citation": (
            "Long-leg diagnostic for Wen & Feng (2026): paper Table 4 "
            "long-leg Sharpe M 0.82 vs B 0.79 — the tilt does nothing "
            "on the long side by construction. Not a paper portfolio."
        ),
        "signal": "B",
        "long_only": True,
    },
}

MODE_REGISTRY = GLIDEMOM_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"GlideMom": ["glidemom_ls", "glidemom_mom_ls", "glidemom_longonly"]}

MIN_ELIGIBLE = 100  # paper: drop months with < 100 eligible stocks


# ============================================================
# DATA LOADING
# ============================================================
_panel_cache = {}


def _load_panel():
    if "px" in _panel_cache:
        return _panel_cache["px"]
    px = pd.read_parquet(ensure_cache("sp500_prices.parquet")).sort_index()
    # normalize BOTH sides of any datetime merge to datetime64[ns] (repo
    # convention, Oct 17 2026): parquet index is already ns, tz-naive.
    px.index = pd.to_datetime(px.index).tz_localize(None)
    px.columns = [c.replace(".", "-") for c in px.columns]
    _panel_cache["px"] = px
    return px


def _month_end_prices(px):
    """Last trading day of each calendar month (trading-day labels, so
    signals never land on non-trading days) and the month-end close
    panel on those dates."""
    any_px = px[px.notna().any(axis=1)]
    sig_dates = any_px.groupby(any_px.index.to_period("M")).tail(1).index
    sig_dates = pd.DatetimeIndex(sorted(sig_dates.unique()))
    sig_dates = pd.to_datetime(sig_dates).tz_localize(None)  # ns, naive
    return sig_dates, px.reindex(sig_dates)


def _signals(me):
    """Paper signals on month-end closes (Sec. 2):
    r = P_t/P_{t-1} - 1;  M = P_{t-1}/P_{t-12} - 1;  B = (1 + r) * M."""
    r = me / me.shift(1) - 1.0
    M = me.shift(1) / me.shift(12) - 1.0
    B = (1.0 + r) * M
    return r, M, B


# ============================================================
# STRATEGY
# ============================================================
class GlideMom(Algo):
    PIT_MANAGED_UNIVERSE = True  # loads own panel; runner supplies minimal frame
    SELF_LOADING = True  # self-loads via ensure_cache; runner panel ignored
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "GlideMom":
        key = mode.lower()
        if key not in GLIDEMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown glidemom mode: {mode}")
        cfg = GLIDEMOM_MODE_REGISTRY[key].copy()
        cfg["tickers"] = dict(cfg["tickers"])  # copy nested dicts too (S2.6)
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return GlideMom(
            mode=key,
            tickers=tickers,
            signal=kwargs.pop("signal", cfg["signal"]),
            long_only=kwargs.pop("long_only", cfg["long_only"]),
            **kwargs,
        )

    def __init__(self, mode="glidemom_ls", tickers=None, signal="B", long_only=False, index="sp500", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        # Ticker ROLES live in config; logic never uses ticker literals.
        self.tickers = dict(tickers) if tickers else {}
        self.signal = signal
        self.long_only = bool(long_only)
        self.index = index
        self.investable = []
        self._picks = {}  # month -> {"long": [...], "short": [...]}

    # --------------------------------------------------------
    def _compute_monthly_weights(self, px_daily):
        px = px_daily
        sig_dates, me = _month_end_prices(px)
        _r, M, B = _signals(me)
        sig_panel = B if self.signal == "B" else M

        tickers = list(px.columns)
        self.investable = tickers
        W = pd.DataFrame(0.0, index=sig_dates, columns=tickers)

        for T in sig_dates:
            s = sig_panel.loc[T].dropna()
            if len(s) < MIN_ELIGIBLE:
                continue  # paper: drop months with < 100 eligible stocks
            try:
                pit = set(members_on(self.index, T.date().isoformat()))
            except FileNotFoundError as e:
                raise RuntimeError(str(e)) from e
            cand = s.index[s.index.isin(pit)]
            if len(cand) < MIN_ELIGIBLE:
                continue
            ranked = s.loc[cand].sort_values()  # ascending: losers first
            n = len(ranked)
            d = max(1, n // 10)
            longs = ranked.index[-d:].tolist()
            shorts = ranked.index[:d].tolist()
            self._picks[T] = {"long": longs, "short": shorts}
            if self.long_only:
                W.loc[T, longs] = 1.0 / len(longs)
            else:
                W.loc[T, longs] = 0.5 / len(longs)
                W.loc[T, shorts] = -0.5 / len(shorts)
        # Drop skipped (all-zero) signal rows — never trade to cash by accident.
        W = W.loc[W.abs().sum(axis=1) > 1e-12]
        self._monthly_W = W  # monthly weights (turnover accounting)
        # No zero-filling through the warmup: the first valid signal needs
        # P_{t-12} (12 months of month-end prices), so rows before the
        # first signal simply do not exist.
        self._first_signal = W.index[0] if len(W) else None
        return W

    def compute_valid_start_date(self, prices_daily):
        if getattr(self, "_first_signal", None) is not None:
            return self._first_signal
        return prices_daily.index[0]

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        if prices_daily is None:
            prices_daily = _load_panel()
        W_m = self._compute_monthly_weights(prices_daily)
        if W_m.empty:
            raise ValueError("No valid glidemom signals in sample.")
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        # AlgoResult shifts W by 1 day internally: decision-month labels,
        # weights held from the next trading day (no lookahead).
        W_d = W_m.reindex(px.index).ffill().fillna(0.0).reindex(columns=self.investable)
        res = AlgoResult(X_d, W_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S=None, n_jobs=1, log_progress=True):
        # Single-stock sleeve: load the constituent panel internally
        # (PIT_MANAGED_UNIVERSE / SELF_LOADING — the runner's panel,
        # passed as S, is ignored).
        px = _load_panel()
        return self.run_daily_direct(px)


__all__ = ["GlideMom", "GLIDEMOM_MODE_REGISTRY", "MODE_REGISTRY"]


# ============================================================
# PAPER-STYLE MONTHLY FACTOR RETURNS (Table-2 methodology)
# ============================================================
def _monthly_factor():
    """Monthly EW decile returns for M and B on the identical eligible
    set: LS = mean(top decile next-month return) - mean(bottom decile),
    plus the two legs. Holding months are the months AFTER each signal
    month-end. The final partial month in the panel (data ends
    mid-month) is excluded: a signal whose holding month is incomplete
    is dropped, as is the stub signal date itself."""
    px = _load_panel()
    sig_dates, me = _month_end_prices(px)
    # Drop a trailing stub month-end (panel ends mid-month: day < 28).
    if len(sig_dates) and sig_dates[-1].day < 28:
        me = me.iloc[:-1]
        sig_dates = me.index
    _r, M, B = _signals(me)
    nextret = me.shift(-1) / me - 1.0
    rows = []
    for T in me.index[:-1]:  # last signal has no holding month
        nr = nextret.loc[T]
        for name, sigdf in (("M", M), ("B", B)):
            s = sigdf.loc[T].dropna()
            s = s[nr.notna()]
            if len(s) < MIN_ELIGIBLE:
                continue
            pit = set(members_on("sp500", T.date().isoformat()))
            cand = s.index[s.index.isin(pit)]
            if len(cand) < MIN_ELIGIBLE:
                continue
            ranked = s.loc[cand].sort_values()
            n = len(ranked)
            d = max(1, n // 10)
            longs = ranked.index[-d:]
            shorts = ranked.index[:d]
            rows.append(
                {
                    "hold_month": me.index[me.index.get_loc(T) + 1],
                    "signal": name,
                    "ls": float(nr.loc[longs].mean() - nr.loc[shorts].mean()),
                    "long": float(nr.loc[longs].mean()),
                    "short": float(-nr.loc[shorts].mean()),
                    "n": n,
                }
            )
    df = pd.DataFrame(rows)
    return df, me, M, B


def _fstats(x: pd.Series) -> dict:
    """Paper Table-2 style stats on a monthly return series: ann. return
    = 12 * mean, ann. vol = sqrt(12) * std, Sharpe = ratio, raw-moment
    skewness, plus the compounded factor equity's MaxDD."""
    x = x.dropna()
    ann = float(x.mean() * 12.0)
    vol = float(x.std() * np.sqrt(12.0))
    sharpe = ann / vol if vol > 0 else float("nan")
    m = x.mean()
    skew = float(((x - m) ** 3).mean() / x.std() ** 3) if x.std() > 0 else float("nan")
    eq = (1.0 + x).cumprod()
    maxdd = float((eq / eq.cummax() - 1.0).min()) if len(x) else float("nan")
    t_stat = float(x.mean() / (x.std() / np.sqrt(len(x)))) if x.std() > 0 else float("nan")
    return {
        "ann_ret": ann,
        "ann_vol": vol,
        "sharpe": sharpe,
        "skew": skew,
        "maxdd": maxdd,
        "t": t_stat,
        "worst": float(x.min()),
        "p1": float(x.quantile(0.01)),
        "p5": float(x.quantile(0.05)),
        "n": len(x),
    }


# ============================================================
# VALIDATION
# ============================================================
def run_validation():
    """Paper-relative validation (see SOURCE): (1) B-M increment,
    (2) Sharpe uplift, (3) leg decomposition, (4) tail/crash shape,
    plus the Algo-mode daily stats in repo convention."""
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    print("=" * 72)
    print("GLIDEMOM — validation (Wen & Feng 2026, labeled reconstruction)")
    print("paper (CRSP EW, 1927-2025): M Sharpe 0.38 -> B Sharpe 0.78; B-M Sharpe 0.81;")
    print("  FF5+UMD+STR alpha 8.51%/yr (t=5.96); skew -3.68 -> -2.73; long legs 0.82 vs 0.79;")
    print("  size-floored >=NYSE60th: Sharpe 0.48 -> 0.58; tradable bound ~1-2%/yr (small/mid caps)")
    print("ours: S&P 500 PIT on sp500_prices.parquet (A1/A2 caveats)")
    print("=" * 72)

    # --- Identity check (paper Sec. 3.1: max |B - (1+r)M| = 1.4e-14) ---
    px = _load_panel()
    _sd, me_all = _month_end_prices(px)
    r_all, M_all, B_all = _signals(me_all)
    alt = (me_all / me_all.shift(12) - 1.0) - (me_all / me_all.shift(1) - 1.0)
    ident_err = float((B_all - alt).abs().max().max())
    print(f"\nidentity check: max |B - [(Pt/Pt-12 -1) - (Pt/Pt-1 -1)]| = {ident_err:.2e} (paper: 1.4e-14)")

    # --- Algo modes, daily equity, repo compute_stats convention ---
    results = {}
    print("\n--- Algo modes (daily equity, 0.5/-0.5 L/S scaling, gross) ---")
    for mode in GLIDEMOM_MODE_REGISTRY:
        algo = GlideMom.from_registry(mode)
        res = algo.run(None)
        eq = res.equity
        st = compute_stats(eq)
        # Turnover from the MONTHLY weight frame (res.B is daily and
        # would dilute the mean by ~21x).
        W_m = algo._monthly_W
        to_ann = float((W_m.diff().abs().sum(axis=1).iloc[1:].mean() / 2.0) * 12.0)
        avg_names = np.mean([len(v["long"]) + len(v["short"]) for v in algo._picks.values()]) if algo._picks else 0
        print(
            f"  {mode}: {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {st['CAGR']:.2%}  Sharpe {st['Sharpe']:.2f}  "
            f"MaxDD {st['MaxDD']:.2%}"
        )
        print(
            f"    signals {len(algo._picks)}  avg names/signal {avg_names:.0f}  annual one-way turnover {to_ann:.2f}x"
        )
        results[mode] = {"CAGR": st["CAGR"], "Sharpe": st["Sharpe"], "MaxDD": st["MaxDD"], "turnover_ann": to_ann}

    # --- Paper-style monthly factor table ---
    df, me, M, B = _monthly_factor()
    piv = df.pivot(index="hold_month", columns="signal", values="ls")
    legs = {nm: df[df.signal == nm].set_index("hold_month") for nm in ("M", "B")}
    print(
        f"\n--- Monthly factor (paper Table-2 style; holding months "
        f"{piv.index.min().date()} -> {piv.index.max().date()}, "
        f"avg eligible {df.groupby('signal')['n'].mean()['M']:.0f}) ---"
    )
    sM, sB = _fstats(piv["M"]), _fstats(piv["B"])
    for nm, s in (("M (control)", sM), ("B (tilted)", sB)):
        print(
            f"  {nm:<12} ann {s['ann_ret']:+.2%}  vol {s['ann_vol']:.2%}  "
            f"Sharpe {s['sharpe']:+.2f}  t {s['t']:+.2f}  skew "
            f"{s['skew']:+.2f}  MaxDD {s['maxdd']:.2%}  worst "
            f"{s['worst']:.2%}  p1 {s['p1']:.2%}"
        )
    diff = (piv["B"] - piv["M"]).dropna()
    sD = _fstats(diff)
    print(
        f"  {'B - M':<12} ann {sD['ann_ret']:+.2%}  vol {sD['ann_vol']:.2%}  "
        f"Sharpe {sD['sharpe']:+.2f}  t {sD['t']:+.2f}  "
        f"(paper full-universe: Sharpe 0.81, alpha 8.51%/yr)"
    )

    print(
        "\n(1) B-M INCREMENT: "
        + (
            f"POSITIVE {sD['ann_ret']:+.2%}/yr, t={sD['t']:+.2f} — inside "
            "the paper's 1-2%/yr tradable bound / investable-range "
            "alphas (1.25-2.14%/yr)"
            if 0 < sD["ann_ret"] <= 0.03 and sD["t"] > 1.5
            else f"{sD['ann_ret']:+.2%}/yr, t={sD['t']:+.2f} — judge vs the paper's 1-2%/yr tradable bound"
        )
    )
    print(
        f"(2) SHARPE UPLIFT: {sM['sharpe']:+.2f} -> {sB['sharpe']:+.2f} "
        f"({sB['sharpe'] - sM['sharpe']:+.2f}; paper: +0.40 full "
        f"universe, +0.10 at >=NYSE 60th pct)"
    )

    # (3) Leg decomposition
    print("\n(3) LEG DECOMPOSITION (Sharpe of each leg; short = -bottom decile):")
    leg_stats = {}
    for nm in ("M", "B"):
        for leg in ("long", "short"):
            leg_stats[(nm, leg)] = _fstats(legs[nm][leg])
            s = leg_stats[(nm, leg)]
            print(f"    {nm} {leg:<5} ann {s['ann_ret']:+.2%}  Sharpe {s['sharpe']:+.2f}")
    long_gain = (legs["B"]["long"].mean() - legs["M"]["long"].mean()) * 12
    short_gain = (legs["B"]["short"].mean() - legs["M"]["short"].mean()) * 12
    tot = long_gain + short_gain
    share = short_gain / tot if tot != 0 else float("nan")
    print(
        f"    B-M gain split: long {long_gain:+.2%}/yr, short "
        f"{short_gain:+.2%}/yr -> short-leg share {share:.0%} "
        f"(paper: ~100%)"
    )

    # (4) Tails / crashes
    worst10 = piv["M"].nsmallest(10)
    n_less = int((piv.loc[worst10.index, "B"] > piv.loc[worst10.index, "M"]).sum())
    print(
        f"\n(4) TAILS: skew M {sM['skew']:+.2f} -> B {sB['skew']:+.2f} "
        f"(paper -3.68 -> -2.73); B loses less in {n_less}/10 of M's "
        f"worst months (paper 10/10)"
    )
    for lab, a, b in (
        ("GFC rebound 2009-03..06", "2009-03-01", "2009-06-30"),
        ("COVID 2020-02..05", "2020-02-01", "2020-05-31"),
        ("2022 bear", "2022-01-01", "2022-12-31"),
        ("dot-com unwind 2000..02", "2000-01-01", "2002-12-31"),
    ):
        sub = piv[(piv.index >= a) & (piv.index <= b)]
        if len(sub):
            cm = float((1 + sub["M"]).prod() - 1)
            cb = float((1 + sub["B"]).prod() - 1)
            print(f"    {lab:<26} cum LS  M {cm:+.2%}   B {cb:+.2%}")

    # Subperiods (paper: premium thins in recent decades at large caps)
    print("\n    subperiod Sharpe (M -> B):")
    for a, b in ((1996, 2008), (2009, 2019), (2020, 2027)):
        sub = piv[(piv.index.year >= a) & (piv.index.year < b)]
        if len(sub) >= 12:
            print(
                f"      {a}-{b - 1}: {_fstats(sub['M'])['sharpe']:+.2f} "
                f"-> {_fstats(sub['B'])['sharpe']:+.2f}  "
                f"(B-M {float((sub['B'] - sub['M']).mean() * 12):+.2%}/yr)"
            )

    # Spanning diagnostic vs French FF3+UMD (STR not in repo caches —
    # labeled; the paper's headline alpha adds STR and survives it).
    try:
        ensure_cache("french_ff5_monthly.parquet")
        ensure_cache("french_mom_monthly.parquet")
        ff = pd.read_parquet(os.path.join(REPO_ROOT, "data", "french_ff5_monthly.parquet")) / 100.0
        umd = pd.read_parquet(os.path.join(REPO_ROOT, "data", "french_mom_monthly.parquet")) / 100.0
        ff.index = pd.to_datetime(ff.index).tz_localize(None).astype("datetime64[ns]")
        umd.index = pd.to_datetime(umd.index).tz_localize(None).astype("datetime64[ns]")
        y = diff.copy()
        y.index = y.index.to_period("M").to_timestamp("M")
        X = pd.DataFrame({"MKT": ff["Mkt-RF"], "SMB": ff["SMB"], "HML": ff["HML"], "UMD": umd["Mom"]})
        X.index = X.index.to_period("M").to_timestamp("M")
        j = y.index.intersection(X.index)
        yv = y.loc[j].to_numpy()
        Xv = np.column_stack([np.ones(len(j)), X.loc[j].to_numpy()])
        beta, *_ = np.linalg.lstsq(Xv, yv, rcond=None)
        resid = yv - Xv @ beta
        dof = len(j) - Xv.shape[1]
        s2 = float(resid @ resid / dof)
        cov = s2 * np.linalg.inv(Xv.T @ Xv)
        t_alpha = float(beta[0] / np.sqrt(cov[0, 0]))
        print(
            f"\n    spanning (OLS, no STR in repo caches): B-M alpha vs "
            f"FF3+UMD = {beta[0] * 12:+.2%}/yr (t={t_alpha:+.2f}, "
            f"n={len(j)}; paper FF5+UMD+STR: 8.51%/yr t=5.96 on the "
            f"full CRSP universe)"
        )
        results["ff3umd_alpha"] = {"alpha_ann": float(beta[0] * 12), "t": t_alpha, "n": len(j)}
    except Exception as e:
        print(f"\n    spanning diagnostic failed: {type(e).__name__}: {e}")

    results["monthly"] = {
        "M": sM,
        "B": sB,
        "BminusM": sD,
        "sharpe_uplift": sB["sharpe"] - sM["sharpe"],
        "short_leg_share": share,
        "n_less_in_worst10": n_less,
    }
    checks = [
        ("increment-positive-t>1.5", sD["ann_ret"] > 0 and sD["t"] > 1.5),
        ("sharpe-uplift-positive", sB["sharpe"] > sM["sharpe"]),
        ("short-leg-share>70%", share > 0.7),
        (
            "long-legs-near-identical",
            abs(leg_stats[("B", "long")]["sharpe"] - leg_stats[("M", "long")]["sharpe"]) < 0.15,
        ),
        ("skew-less-negative", sB["skew"] > sM["skew"]),
        ("B-loses-less-in-majority-of-M-worst10", n_less >= 6),
    ]
    print("\nchecks:", ", ".join(f"{k}={'PASS' if v else 'FAIL'}" for k, v in checks))
    n_pass = sum(v for _k, v in checks)
    print(
        f"verdict inputs: {n_pass}/6 relative-claim checks pass; "
        f"absolute M/B Sharpe on this universe: {sM['sharpe']:+.2f} / "
        f"{sB['sharpe']:+.2f} (paper full-universe 0.38 / 0.78 — levels "
        f"are NOT the test on an S&P 500 survivor-tilted panel, A1/A2)"
    )
    results["checks"] = dict(checks)
    return results


def main():
    run_validation()


if __name__ == "__main__":
    main()
