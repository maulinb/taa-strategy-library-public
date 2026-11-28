#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GAT — Momentum, Breadth, and Correlation in Tactical Asset Allocation:
A Rule-by-Rule Attribution.

A monthly tactical allocation rule on 15 ETFs: rank by multi-horizon
momentum, keep only names above an absolute 2% floor, and from the
survivors hold the least-correlated triplet. When fewer than three
names clear the floor, fall back to duration (TLT/IEF) or cash (BIL).
The paper's case is drawdown control, not Sharpe dominance.

SOURCE:
  - Garcia Martin, Mases Campos & Prior Sanz (IQS / Universitat Ramon
    Llull), "Momentum, Breadth, and Correlation in Tactical Asset
    Allocation: A Rule-by-Rule Attribution" (manuscript + full
    replication code, updated Oct 19, 2026).
    https://github.com/ignasigarciamartine-arch/systematic-taa-paper
    (manuscript main.tex + sections/ + code/ + data/prices/).
    Surfaced via the community lane, Oct 25, 2026.
  - The published rule (from code/lib.py + code/config.py +
    sections/03_methodology.tex — complete, no reconstruction):
    * Universe: 15 ETFs — SPY, QQQ, VGK, EWJ, SCZ, EEM, VNQ, REM, GLD,
      IEF, TLT, TIP, DBC, BWX, RWX; cash BIL. Monthly, 2004-02 ->
      2025-12 (263 months; 2003 is momentum warmup).
    * R1 signal 13612U: per asset, mean of 1/3/6/12-month returns.
    * R2: rank top 7 by signal. R3: eligible only if signal >=
      THETA = 0.02.
    * If fewer than 3 eligible: defensive branch — hold the mean of
      TLT/IEF that month if the higher of their signals >= 0, else BIL.
    * R4: from eligible assets pick the minimum-average-correlation
      triplet (K = 3) using trailing 12-month monthly-return
      correlations; hold equal-weight for the next month.
    * Nested protocol: TRAIN 2004-2015 (derive), VAL 2016-2020
      (select), TEST 2021-2025 (frozen, evaluated once). Crash
      filter R5 eliminated in v2.
  - Published numbers (sections/04_results.tex, Sharpe over 3-month
    T-bill):
    * Locked TEST 2021-2025 (60m, primary claim): GAT 11.42% CAGR /
      9.25% vol / 0.873 Sharpe / -7.06% MaxDD vs 1/N 5.09% / 0.206 /
      -23.79%, 60/40 6.88% / 0.367 / -21.05%, Faber 5.32% / 0.364 /
      -5.12%, SPY 12.77% / 0.659 / -24.80%.
    * FULL 2004-2025 (263m): GAT 11.00% / 10.44% / 0.892 / -11.86%
      vs 1/N 6.18% / 0.436 / -38.3%, 60/40 6.75% / 0.585 / -30.6%,
      Faber 5.37% / 0.624 / -7.4%, SPY 8.53% / 0.519 / -52.2%.
    * Authors' own caveat: TEST Sharpe-difference vs 1/N p = 0.079
      (marginal), vs 60/40 p = 0.205, vs SPY p = 0.630 — the case is
      risk control (MaxDD ~1/3 of benchmarks), not Sharpe dominance.
      Spanning alpha vs 1/N is the significant leg.
  - Frozen params: the post-validation parameter set lives in the
    source repo's GENERATED file data/outputs/val_selected_params.csv
    (not committed). CONFIRMED by re-running the authors' own
    protocol (code/01_derive_train.py + code/02_validate_val.py,
    Oct 25, 2026): TRAIN coordinate-descent optimum = literature set
    {signal 13612U, top_n 7, theta 0.02, k 3} (every rule's argmax
    equals the literature value, or is statistically indistinguishable
    from it), and VAL selection is trivially the same set
    ("train_opt = literatura; nada que decidir"). Frozen set used
    here: TOP_N=7 / THETA=0.02 / K=3. The one rule the protocol does
    NOT optimise is theta: it is fixed ex ante at 2% (Antonacci
    theta ~= risk-free rate) because the train profile is dented and
    its maximum sits higher (~5%); chasing it would be data-snooping.
  - What we implemented: a faithful port of lib.gat() (same signal,
    ranking, threshold, defensive branch, correlation window, and
    triplet search — see D1-D6 below). No rule was changed.
      D1 (data): the source repo's vendored price file is copied
         verbatim into data/gat_dataset_extended.csv (monthly
         month-end prices, 2003-01 -> 2025-12), with the per-ticker
         provenance table in data/gat_dataset_metadata.csv; both are
         re-downloadable via data/pull_gat_inputs.py (registered in
         data/ensure_cache.py; --force reproduces the vendored bytes
         exactly). We do NOT rebuild from repo taa_prices.csv: the
         vendored file is the paper's own dataset and is the only way
         to reproduce its numbers. The sandbox record keeps its own
         copies at research/sandbox/data/. Provenance caveat (from the
         source repo's dataset_metadata.csv, disclosed in the paper): several
         tickers have NO real ETF history before their inception, so
         the pre-ETF months are proxy/underlying-index fills —
         SCZ (MSCI EAFE Small Cap index to 2007-01), VGK (country-ETF
         combo to 2005-03), DBC (S&P GSCI TR to 2006-02), BWX (RPIBX
         fund to 2007-10), REM (mREIT basket/index to 2007-04), RWX
         (DJ Global ex-US RESI to 2006-12), VNQ (MSCI US REIT to
         2004-09), GLD (gold futures to 2004-11), TIP (real-yield
         formula to 2003-11, R2 = 0.40 — the weakest proxy), EEM
         (MSCI EM price index, 2 months only). The 12-month momentum
         warmup year (2003) is therefore largely proxy data; the
         backtest window itself (2004-02+) is mostly real ETF prices
         except SCZ/VGK/DBC/BWX/REM/RWX early years. BIL before
         2007-05 is FRED TB3MS/12, i.e. the T-bill rate itself.
      D2 (risk-free rate for Sharpe): the paper's Sharpe is excess
         over the 3-month T-bill (FRED TB3MS via API). We use the
         BIL column's own monthly return as the risk-free rate —
         BIL IS the 1-3 month T-bill ETF (pre-2007 it is TB3MS/12
         by construction), so this is the same rate to within
         basis points, with no API key needed.
      D3 (correlation window): the source uses
         mr.iloc[max(0, ip-12):ip+1] — the 13 monthly-return rows
         ending AT the signal month (12 trailing months plus the
         signal month itself). Ported exactly; the window therefore
         includes the signal month's return, which is known at the
         signal date, so there is no look-ahead.
      D4 (defensive branch timing): the TLT/IEF-vs-BIL decision
         uses the momentum signals AT the signal month (t), never
         the holding month (t+1) — the source code carries an
         explicit comment that this look-ahead was found and
         corrected. Ported exactly.
      D5 (weights convention): B[t] holds the weights decided at
         month-end t and earns the return of month t+1 (repo
         Convention A). B is indexed by signal month; equity is
         computed from B shifted by one month. No weights are
         emitted for months without sufficient data (no zero-filling
         through the warmup): the first holding month is 2004-02,
         exactly the paper's window start. Promotion change: B
         carries one tail row, the 2025-12 signal, whose holding
         month (Jan 2026) is out of sample — without it the runner's
         B.shift(1) accounting would drop the final holding month
         (2025-12) from its equity. The tail row adds no holding
         month and no return to the standalone track record
         (picks/W/equity identical to the sandbox run); it exists
         only so runner accounting reproduces standalone equity.
      D6 (modes): gat_main is the frozen strategy. gat_topk
         (min_corr=False) and gat_theta0 (theta=0) are the paper's
         own R4/R3 ablations, used in its attribution section;
         gat_k5 (k=5) is the train-scan co-argmax the protocol
         considered and rejected in favour of k=3 (identical train
         Sharpe, literature value preferred). No mode was tuned by
         us after seeing results.
  - Our numbers: see WHERE TO FIND RESULTS (filled by the validation
    run below).

ALGORITHM INTUITION:
  Momentum tells you what has been working; the absolute 2% floor
  tells you whether anything is working at all; correlation tells
  you whether the winners are all the same bet. GAT stacks the
  three: rank 15 ETFs by a slow multi-horizon momentum signal, throw
  out anything below the cash rate (no expected premium, no hold),
  and from what is left pick the three names that have moved least
  together over the last year — so the portfolio is not three
  versions of "long US growth". When fewer than three names clear
  the floor, the market is telling you breadth has collapsed, and
  the rule steps aside into duration (or cash if even bonds have
  negative momentum). The edge is not picking better winners — it
  is refusing to hold correlated winners and refusing to hold
  anything when breadth fails. That is why the paper's headline is
  a drawdown number, not a return number.

WHEN IT WORKS:
  Trending regimes with broad participation: the momentum rank finds
  real leaders, the floor keeps the portfolio invested, and the
  min-correlation triplet diversifies across the leaders (the paper's
  TEST block 2021-2025 is the showcase: 11.42% CAGR with a -7.06%
  drawdown while SPY drew down -24.80%). Sharp, short crashes where
  breadth collapses fast: the floor fires, the defensive branch
  steps into TLT/IEF or cash, and the strategy sidesteps the leg
  (the paper notes defensive activations cluster around 2008-09,
  2015-16, 2020, and 2022).

WHEN IT DOESN'T:
  Slow, grinding bears where momentum decays gradually: names stay
  above the 2% floor on stale 12-month returns while they are
  already falling, so the rule holds losers into the drawdown — the
  full-period MaxDD of -11.86% sits inside the 2008-09 crisis, and
  the paper's own train window (2004-2015) carries that drawdown.
  Choppy, range-bound markets where the 12-month signal whipsaws:
  the triplet rotates monthly into names whose momentum is about to
  reverse, and the correlation screen cannot help because the
  problem is signal noise, not concentration. Bond-equity joint
  sell-offs (2022): the defensive branch's TLT/IEF leg itself
  loses, so the only protection is the BIL fallback, which requires
  both bond signals to be negative — a high bar that fires late.

PAPER-UNIQUE ITEMS:
  - The 13612U signal (unweighted mean of 1/3/6/12-month returns)
    is Keller's naming, but the stack built on it is the paper's:
    top-7 rank + 2% absolute floor + minimum-average-correlation
    triplet from the eligible set. No other library file selects a
    triplet by minimum trailing correlation from a momentum-ranked,
    threshold-screened set: strategy_correlation.py is Varadi MCA /
    ERC / MaxDiv weighting schemes (no momentum ranking, no triplet
    selection); the "13612" matches in HAA files are Keller's signal
    naming, not this rule.
  - The 2% threshold is deliberately NOT optimised: fixed ex ante
    at the risk-free rate (Antonacci), because the train Sharpe
    profile in theta is flat-to-noisy and peaks higher (~5%). The
    paper treats theta as a risk floor (tail control), not a
    selection parameter — lowering it below ~1.5% roughly triples
    the validation-window MaxDD (from -6.9% at 2% to -23.30% at 0%,
    the COVID drawdown the filter otherwise sidesteps). (The paper's
    methodology text says -21% at theta=0%; the authors' own engine
    lib.gat(theta=0) gives -23.30% on the VAL window, so the prose
    figure is approximate/stale — the number here follows the
    engine, verified 2026-10-26.)
  - The nested 60/20/20 protocol (TRAIN derive / VAL select / TEST
    evaluate-once) with the frozen parameter set is itself part of
    the claim: the TEST numbers are the only ones the paper treats
    as inferential; FULL is reported as corroboration and explicitly
    includes in-sample data.

DRAWDOWN ANATOMY:
  (All OBSERVED in our 2004-02 -> 2025-12 run, gat_main.)
  - Worst episode: peak 2004-03-31 -> trough 2004-04-30, -11.86% in a
    SINGLE month (April 2004). The triplet held into April was
    VNQ/REM/EWJ (picked at end-March). April 2004 was the rate-scare
    month (strong jobs data repriced Fed tightening): VNQ and REM,
    both rate-sensitive real estate, fell together with EWJ. The
    mechanism: the min-correlation screen uses TRAILING 12-month
    correlations, which had not flagged VNQ/REM as correlated — the
    two names share a rate factor the backward-looking screen could
    not see. The drawdown is one month, not a grind: May recovered
    +1.43%. Lesson: trailing correlation diversifies realised
    co-movement, not shared factor exposure; a triplet can still be
    one factor bet. [observed]
  - Second episode: peak 2015-01-31 -> trough 2016-01-31, -10.72%
    (grinding). Twelve months of slow rotation through EWJ/SPY/SCZ/
    QQQ triplets as the 2015-16 global growth scare ground equities
    down; the momentum signal decayed too slowly to trigger the
    defensive branch until Sep-Oct 2015 (TLT/IEF) and Feb 2016
    (BIL), by which time most of the drawdown had already happened.
    The floor fires on breadth collapse, not on slow decay — the
    failure mode the paper's WHEN IT DOESN'T section describes.
    [observed]
  - COVID (Feb-Apr 2020) was NOT a worst episode: Feb -3.29% (TLT/
    REM/SPY triplet), Mar +0.88% (TLT/IEF/QQQ), Apr +3.47% (IEF/GLD/
    TIP). The rule stayed invested through the crash and recovered
    inside three months — the momentum rank had already rotated
    into duration and gold before the worst month. [observed]
  - 2022 rate shock: the defensive branch fired for 8 straight
    months (May-Dec 2022, all BIL) — the longest defensive stretch
    in the sample — because the TLT/IEF signals were negative too,
    so the rule sat in cash while both stocks and bonds fell. That
    is the defensive branch working exactly as designed; the 2022
    drawdown for the strategy is small because it was out, not
    because it timed the bottom. [observed]
  - Defensive-branch tally (gat_main, 263 months): 17 defensive
    months — 11 in BIL, 6 in TLT/IEF (50/50). Clusters: 2008-10 to
    2008-12 (GFC), 2015-09/10 + 2016-02, 2018-11/12, 2022-05 to
    2022-12 (8 months, BIL), 2023-03. [observed]
  - Ablation evidence for the floor (gat_theta0, theta=0): FULL
    MaxDD -23.30% vs -11.86% for gat_main, and VAL MaxDD -23.30%
    vs -6.86% — the 2% floor is doing the tail work the paper
    claims (its worst episode is the COVID crash, peak 2018-08-31
    -> trough 2020-03-31). [observed]
  - Ablation evidence for the correlation step (gat_topk, top-3 by
    momentum rank, no min-corr): FULL CAGR 12.16% / Sharpe 0.912 /
    MaxDD -15.99% vs gat_main 11.00% / 0.906 / -11.86% — dropping
    the correlation step BUYS return (+1.16pp CAGR, TEST 14.93%
    vs 11.42%) and PAYS in drawdown (-4.1pp deeper). The paper's
    claim that min-corr sacrifices Sharpe for drawdown compression
    holds in our run: same Sharpe, shallower drawdown. [observed]

WHERE TO FIND RESULTS:
  - This file, run standalone: python3 strategy_gat.py
  - Promoted 2026-10-26 from
    research/sandbox/sandbox_strategy_gat.py (kept as the record);
    promotion moved the vendored dataset to data/ with builder
    data/pull_gat_inputs.py (sandbox copies untouched).
  - Literature: docs/literature/web/gat-tactical-allocation/
  - Spec: docs/specs/gat.md
  - Our numbers (run 2026-10-25; monthly returns match the authors'
    own engine to machine precision on all 263 months — max abs
    monthly-return difference 1.4e-17 vs code/lib.py gat(); the only
    pre-fix gaps were two dropped months in our own equity build,
    fixed before this run):
      gat_main (frozen 13612U / top-7 / theta 2% / k=3):
        FULL 2004-02->2025-12: 11.00% CAGR / 0.906 Sharpe
          (paper-style, rf=BIL) / 10.44% vol / -11.86% MaxDD
          vs published 11.00% / 0.892 / 10.44% / -11.86% —
          CAGR, vol and MaxDD EXACT; Sharpe +0.014 (rf proxy:
          BIL monthly return vs the paper's FRED TB3MS).
        TEST 2021-01->2025-12 (locked, primary claim): 11.42% /
          0.920 / 9.25% / -7.06% vs published 11.42% / 0.873 /
          9.25% / -7.06% — CAGR, vol and MaxDD EXACT; Sharpe
          +0.047 (same rf-proxy note; BIL runs slightly below
          TB3MS in 2021-2025).
        VAL 2016-01->2020-12: 9.86% / 1.064 / 8.29% / -6.86%
          (matches the authors' protocol run exactly on CAGR/vol/
          MaxDD; Sharpe 1.179 in their rf=0 run is not comparable).
        TRAIN 2004-02->2015-12: 11.30% / 0.867 / 11.70% /
          -11.86% vs published 11.30% / 0.865 / -11.86% — exact
          on CAGR and MaxDD.
        Runner-style Sharpe (CAGR/vol): FULL 1.053, TEST 1.235.
        Benchmarks on the same windows (paper-style Sharpe; ours
          use BIL as the risk-free proxy, published use FRED
          TB3MS — same proxy gap as the GAT table above):
          FULL — 1/N 6.18% / 0.449 / -38.34%; 60/40 6.75% /
          0.601 / -30.62%; SPY 8.53% / 0.528 / -52.20% (CAGR
          and MaxDD match the paper's tables; published Sharpes
          0.436 / 0.585 / 0.519, i.e. ours read +0.009..+0.016
          high). TEST — 1/N 5.09% / 0.235 / -23.79%; 60/40
          6.88% / 0.399 / -21.05%; SPY 12.77% / 0.684 / -24.80%
          (CAGR and MaxDD match; published Sharpes 0.206 /
          0.367 / 0.659, i.e. ours read +0.025..+0.032 high).
      gat_topk (no min-corr): FULL 12.16% / 0.912 / -15.99%;
        TEST 14.93% / 1.198 / -8.30%.
      gat_k5: FULL 10.01% / 0.839 / -14.59%; TEST 9.55% /
        0.703 / -9.89% — worse than k=3 on every window, which
        supports the protocol's choice of k=3 over its co-argmax.
      gat_theta0 (no floor): FULL 9.33% / 0.720 / -23.30%;
        TEST 11.00% / 0.897 / -7.06%; VAL 5.30% / 0.403 /
        -23.30% — the floor's value is entirely in the VAL
        window (COVID), where it cuts MaxDD by 16.4pp.
      Runner validation (2026-10-26, throwaway branch,
        --strategy strategy_gat, TAA_SKIP_TAX_STATS=1,
        --no-plots; exit 0): 4 planned runs, 4 modes OK + SPY
        Buy & Hold benchmark, 0 omitted (RUN COMPLETENESS 5 ran,
        0 UNEXPECTED). Runner-style numbers (calendar-year CAGR /
        CAGR-vol Sharpe), FULL 2004-01-31->2025-12-31: gat_main
        11.00% / 1.053 / -11.86%; gat_topk 12.16% / 1.038 /
        -15.99%; gat_k5 10.01% / 0.986 / -14.59%; gat_theta0
        9.33% / 0.836 / -23.30%. CAGR and MaxDD identical to
        standalone on every mode (Sharpe differs by convention
        only: runner Sharpe = CAGR/vol, standalone Sharpe =
        excess-mean/std — §7.1 runner-stats convention).
    VERDICT: GENUINELY WORKS (verified replication). The frozen
    strategy reproduces the published TEST and FULL numbers
    exactly on CAGR/vol/MaxDD; the only deviation is Sharpe
    (+0.014 FULL, +0.047 TEST), fully explained by the disclosed
    rf proxy (BIL vs FRED TB3MS). The authors' own caveat stands:
    TEST Sharpe-difference vs 1/N is marginal (p=0.079 in the
    paper) — the case is risk control, not Sharpe dominance.

MAINTENANCE NOTE FOR AI AGENTS: This file follows the TAA Strategy Library standard.
If you modify the strategy logic, thresholds, universe, rebalancing rules, or data sources,
you MUST update the SOURCE, PAPER-UNIQUE ITEMS, and WHERE TO FIND RESULTS sections above.
Stale documentation is worse than no documentation. When in doubt, mark a section as
"needs review" rather than leaving it incorrect. See docs/AGENT_PROCEDURES.md for the
full procedural guide.
"""

import os
import sys
from itertools import combinations

import numpy as np
import pandas as pd

# Promotion fix (2026-10-26): at root, the repo root IS this file's
# directory. The sandbox version went up three levels (research/
# sandbox/) and would have pointed outside the repo after promotion.
REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: E402,F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402,F401

# Explicit data sources (declare-then-use): the strategy self-loads the
# source repo's vendored monthly price file (data/gat_dataset_extended.csv,
# builder data/pull_gat_inputs.py) plus its provenance metadata
# (data/gat_dataset_metadata.csv). SELF_LOADING: the runner's panel is
# ignored by run().
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["gat_dataset_extended.csv", "gat_dataset_metadata.csv"],
}

DATA_DIR = os.path.join(REPO_ROOT, "data")

# ============================================================
# GAT MODE REGISTRY
# ============================================================
GAT_MODE_REGISTRY = {
    "gat_main": {
        "label": "GAT frozen (13612U, top-7, theta 2%, min-corr triplet k=3)",
        "signal": "13612U",
        "top_n": 7,
        "theta": 0.02,
        "k": 3,
        "min_corr": True,
        # Ticker roles are per-algorithm (§2.5): the 15-ETF universe in
        # the paper's canonical order (dict order IS the engine order —
        # ranking ties and the triplet search follow it), plus cash.
        "tickers": {
            "us_large": "SPY",
            "us_growth": "QQQ",
            "europe": "VGK",
            "japan": "EWJ",
            "intl_small": "SCZ",
            "emerging": "EEM",
            "us_reit": "VNQ",
            "mortgage_reit": "REM",
            "gold": "GLD",
            "bonds_intermediate": "IEF",
            "bonds_long": "TLT",
            "tips": "TIP",
            "commodities": "DBC",
            "intl_bonds": "BWX",
            "global_reit": "RWX",
            "cash": "BIL",
        },
    },
    "gat_topk": {
        "label": "GAT R4 ablation: top-3 by momentum rank, no correlation step",
        "signal": "13612U",
        "top_n": 7,
        "theta": 0.02,
        "k": 3,
        "min_corr": False,
        "tickers": {
            "us_large": "SPY",
            "us_growth": "QQQ",
            "europe": "VGK",
            "japan": "EWJ",
            "intl_small": "SCZ",
            "emerging": "EEM",
            "us_reit": "VNQ",
            "mortgage_reit": "REM",
            "gold": "GLD",
            "bonds_intermediate": "IEF",
            "bonds_long": "TLT",
            "tips": "TIP",
            "commodities": "DBC",
            "intl_bonds": "BWX",
            "global_reit": "RWX",
            "cash": "BIL",
        },
    },
    "gat_k5": {
        "label": "GAT k=5 (train-scan co-argmax; protocol kept k=3)",
        "signal": "13612U",
        "top_n": 7,
        "theta": 0.02,
        "k": 5,
        "min_corr": True,
        "tickers": {
            "us_large": "SPY",
            "us_growth": "QQQ",
            "europe": "VGK",
            "japan": "EWJ",
            "intl_small": "SCZ",
            "emerging": "EEM",
            "us_reit": "VNQ",
            "mortgage_reit": "REM",
            "gold": "GLD",
            "bonds_intermediate": "IEF",
            "bonds_long": "TLT",
            "tips": "TIP",
            "commodities": "DBC",
            "intl_bonds": "BWX",
            "global_reit": "RWX",
            "cash": "BIL",
        },
    },
    "gat_theta0": {
        "label": "GAT R3 ablation: theta=0 (no absolute floor)",
        "signal": "13612U",
        "top_n": 7,
        "theta": 0.0,
        "k": 3,
        "min_corr": True,
        "tickers": {
            "us_large": "SPY",
            "us_growth": "QQQ",
            "europe": "VGK",
            "japan": "EWJ",
            "intl_small": "SCZ",
            "emerging": "EEM",
            "us_reit": "VNQ",
            "mortgage_reit": "REM",
            "gold": "GLD",
            "bonds_intermediate": "IEF",
            "bonds_long": "TLT",
            "tips": "TIP",
            "commodities": "DBC",
            "intl_bonds": "BWX",
            "global_reit": "RWX",
            "cash": "BIL",
        },
    },
}
MODE_REGISTRY = GAT_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"Gat": ["gat_main", "gat_topk", "gat_k5", "gat_theta0"]}


def _universe(tickers: dict):
    """(risky, cash, duration) from a mode's tickers dict (§2.5).

    Risky order is the dict's insertion order — the paper's canonical
    order, which the ranking ties and the triplet search follow. The
    duration pair is the defensive branch's TLT/IEF leg.
    """
    risky = [v for k, v in tickers.items() if k != "cash"]
    return risky, tickers["cash"], (tickers["bonds_long"], tickers["bonds_intermediate"])


def _load_prices() -> pd.DataFrame:
    """Vendored source-repo price file (D1): monthly month-end prices,
    2003-01 -> 2025-12, 15 ETFs + BIL. Resolved via ensure_cache
    (data/gat_dataset_extended.csv, builder data/pull_gat_inputs.py);
    fails loudly if the cache is missing and cannot be rebuilt."""
    path = ensure_cache("gat_dataset_extended.csv")
    px = pd.read_csv(path, index_col="Date", parse_dates=True)
    px.index = pd.to_datetime(px.index).tz_localize(None).as_unit("ns")
    return px.sort_index()


def _momentum(px: pd.DataFrame, risky, signal: str = "13612U") -> pd.DataFrame:
    """R1 signal. 13612U (the frozen signal): mean of 1/3/6/12-month
    returns per risky asset. The registry's `signal` field is read
    here — an unrecognised value fails loudly rather than silently
    falling back to 13612U (a mode changing `signal` must not be a
    no-op). Only 13612U is implemented; the authors' other signal
    variants (13612W, 1m/3m/6m/12m, 612, 3612 in code/lib.py) are
    not shipped as modes."""
    if signal != "13612U":
        raise ValueError(f"Unknown GAT signal: {signal}")

    def r(n):
        return px.pct_change(n)

    return pd.DataFrame({c: (r(1)[c] + r(3)[c] + r(6)[c] + r(12)[c]) / 4.0 for c in risky})


def _min_corr_triplet(a, corr: pd.DataFrame, k: int = 3):
    """R4: the k-subset of `a` with the lowest mean pairwise correlation."""
    if len(a) <= k:
        return list(a)
    best, best_r = list(a[:k]), np.inf
    for s in combinations(a, k):
        rbar = np.nanmean([corr.loc[i, j] for i, j in combinations(s, 2)])
        if rbar < best_r:
            best_r, best = rbar, list(s)
    return best


def _gat_engine(
    px: pd.DataFrame,
    risky,
    cash,
    duration,
    signal: str = "13612U",
    top_n: int = 7,
    theta: float = 0.02,
    k: int = 3,
    min_corr: bool = True,
):
    """Faithful port of the source repo's lib.gat().

    Returns (B, picks, defensive_months):
      B — monthly weights DataFrame indexed by SIGNAL month (D5);
          B[t] earns the return of month t+1.
      picks — {holding month: (triplet or defensive label, weights)}.
      defensive_months — list of holding months the defensive branch
          fired (fewer than 3 eligible).
    """
    tlt, ief = duration
    mr = px.pct_change(fill_method=None)
    months = mr.index.tolist()
    mom = _momentum(px, risky, signal)
    cols = risky + [cash]
    B = pd.DataFrame(0.0, index=mr.index, columns=cols)
    picks = {}
    defensive_months = []
    for i, t in enumerate(months):
        # t1 is the holding month for the signal at t. For the final
        # signal month there is no t1 in-sample (Jan 2026 is out of
        # sample) — but the decision at t still belongs in B: the
        # runner evaluates B.shift(1), so without this tail row the
        # previous signal's final holding month (2025-12) would be
        # dropped from the runner's equity. The tail row adds no
        # holding month and no return to the standalone track record
        # (picks/W below are unchanged).
        t1 = months[i + 1] if i + 1 < len(months) else None
        if t not in mom.index:
            continue
        sig = mom.loc[t, risky].dropna()
        if len(sig) == 0:
            continue
        ranked = sig.sort_values(ascending=False, kind="stable").head(top_n)
        elig = ranked[ranked >= theta].index.tolist()
        if len(elig) < 3:
            # Defensive branch (D4): decision from signals at t.
            mt, mi = mom.loc[t, tlt], mom.loc[t, ief]
            if pd.notna(mt) and pd.notna(mi) and max(mt, mi) >= 0:
                B.loc[t, [tlt, ief]] = 0.5
                if t1 is not None:
                    defensive_months.append(t1)
                    picks[t1] = (f"DEF_{tlt}_{ief}", {tlt: 0.5, ief: 0.5})
            else:
                B.loc[t, cash] = 1.0
                if t1 is not None:
                    defensive_months.append(t1)
                    picks[t1] = (f"DEF_{cash}", {cash: 1.0})
            continue
        if min_corr:
            ip = months.index(t)
            wr = mr.iloc[max(0, ip - 12) : ip + 1][elig].dropna(how="all")
            corr = wr.corr() if len(wr) >= 4 else pd.DataFrame(np.eye(len(elig)), index=elig, columns=elig)
            for x in elig:
                if x not in corr.index:
                    corr.loc[x, :] = 0
                    corr.loc[:, x] = 0
                    corr.loc[x, x] = 1
            corr = corr.reindex(index=elig, columns=elig)
            sel = _min_corr_triplet(elig, corr, k)
        else:
            sel = elig[:k]
        w = 1.0 / len(sel)
        B.loc[t, sel] = w
        if t1 is not None:
            picks[t1] = ("TRIPLET", {s: w for s in sel})
    # Drop signal months with no weights (warmup / last month).
    B = B.loc[B.sum(axis=1) > 0]
    return B, picks, defensive_months


class GatResults:
    def __init__(self, B, X, equity, picks, defensive_months, port_ret=None):
        self.B = B
        self.X = X
        self.equity = equity
        self.picks = picks
        self.defensive_months = defensive_months
        self.port_ret = port_ret


class Gat(Algo):
    """GAT — momentum / breadth / correlation tactical asset allocation
    (Garcia Martin et al.), faithful port of the source replication
    engine."""

    SELF_LOADING = True

    def __init__(
        self,
        signal: str = "13612U",
        top_n: int = 7,
        theta: float = 0.02,
        k: int = 3,
        min_corr: bool = True,
        mode: str = "gat_main",
        config: dict = None,
        **kwargs,
    ):
        super().__init__(min_history_months=12, **kwargs)
        self.signal = signal
        self.top_n = top_n
        self.theta = theta
        self.k = k
        self.min_corr = min_corr
        self.mode = mode
        # Ticker roles come from the mode's registry entry (§2.5) — the
        # engine never reads a ticker literal. `config` is a copy owned
        # by this instance (see from_registry).
        self.config = config
        tickers = (config or {}).get("tickers") or GAT_MODE_REGISTRY[mode]["tickers"]
        self.tickers = dict(tickers)
        self.risky, self.cash, self.duration = _universe(self.tickers)

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Gat":
        key = mode.lower()
        if key not in GAT_MODE_REGISTRY:
            raise ValueError(f"Unknown GAT mode: {mode}")
        cfg = GAT_MODE_REGISTRY[key].copy()  # COPY the dict (§2.6)
        cfg["tickers"] = dict(cfg["tickers"])  # COPY nested dicts too
        kwargs.pop("mode", None)
        return Gat(
            signal=cfg["signal"],
            top_n=cfg["top_n"],
            theta=cfg["theta"],
            k=cfg["k"],
            min_corr=cfg["min_corr"],
            mode=key,
            config=cfg,
            **kwargs,
        )

    def run(self, price_df: pd.DataFrame = None) -> GatResults:
        px = _load_prices()
        # Fail loudly if the vendored dataset ever loses a universe
        # member (a changed source file must never silently shrink
        # the triplet search).
        missing = [t for t in self.risky + [self.cash] if t not in px.columns]
        if missing:
            raise ValueError(
                f"GAT dataset {ensure_cache('gat_dataset_extended.csv')} is missing universe members: {missing}"
            )
        B, picks, defensive_months = _gat_engine(
            px,
            self.risky,
            self.cash,
            self.duration,
            signal=self.signal,
            top_n=self.top_n,
            theta=self.theta,
            k=self.k,
            min_corr=self.min_corr,
        )
        mr = px.pct_change(fill_method=None)
        X = 1.0 + mr.fillna(0.0)
        # D5: B[t] (signal-month weights) earns the return of month t+1.
        # Build the holding-month weight matrix from `picks` so the last
        # signal month's weights are not lost to a shift (a plain
        # B.shift(1) drops them: B has no row for the final holding
        # month). Equity is then the cumprod of holding-month returns.
        W = pd.DataFrame(0.0, index=mr.index, columns=self.risky + [self.cash])
        for t1, (_kind, wts) in picks.items():
            for c, wv in wts.items():
                W.loc[t1, c] = wv
        port_ret = (W * mr).sum(axis=1)
        # First holding month is 2004-02 (paper window start); trim the
        # warmup zeros so the equity curve starts at the first holding.
        first = B.index[0] + pd.DateOffset(months=1)
        port_ret = port_ret.loc[first:]
        equity = (1.0 + port_ret).cumprod()
        return GatResults(B=B, X=X, equity=equity, picks=picks, defensive_months=defensive_months, port_ret=port_ret)


__all__ = ["Gat", "GAT_MODE_REGISTRY", "MODE_REGISTRY", "GatResults"]

# ============================================================
# Validation / smoke test
# ============================================================


def _stats_monthly(r: pd.Series, rf: pd.Series = None) -> dict:
    """Monthly-return stats. Paper-style Sharpe uses excess over rf
    (BIL monthly return, D2); runner-style Sharpe is CAGR/vol."""
    r = r.dropna()
    eq = (1.0 + r).cumprod()
    n = len(r)
    yrs = n / 12.0
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0) if yrs > 0 else 0.0
    vol = float(r.std() * np.sqrt(12))
    if rf is not None:
        e = r - rf.reindex(r.index).fillna(0.0)
        sharpe = float(e.mean() / e.std() * np.sqrt(12)) if e.std() > 0 else 0.0
    else:
        sharpe = float(r.mean() / r.std() * np.sqrt(12)) if r.std() > 0 else 0.0
    runner_sharpe = cagr / vol if vol > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return {
        "cagr": cagr,
        "sharpe": sharpe,
        "runner_sharpe": runner_sharpe,
        "vol": vol,
        "maxdd": maxdd,
        "n": n,
        "start": eq.index[0],
        "end": eq.index[-1],
    }


def _worst_episodes(equity: pd.Series, top: int = 3):
    """Peak->trough drawdown episodes (observed)."""
    dd = equity / equity.cummax() - 1.0
    out = []
    work = dd.copy()
    for _ in range(top):
        tr = work.idxmin()
        if work.min() >= -0.005:
            break
        pk = equity.loc[:tr].idxmax()
        out.append((pk, tr, float(work.min())))
        work.loc[pk:tr] = 0.0
    return out


def _bench_series(px: pd.DataFrame, risky, spy: str, ief: str):
    mr = px.pct_change(fill_method=None)
    return {
        "1/N": mr[risky].mean(axis=1).dropna(),
        "60/40": (0.6 * mr[spy] + 0.4 * mr[ief]).dropna(),
        "SPY": mr[spy].dropna(),
    }


if __name__ == "__main__":
    _px = _load_prices()
    _mr = _px.pct_change(fill_method=None)
    _risky, _cash, _dur = _universe(GAT_MODE_REGISTRY["gat_main"]["tickers"])
    _rf = _mr[_cash]
    _benches = _bench_series(_px, _risky, GAT_MODE_REGISTRY["gat_main"]["tickers"]["us_large"], _dur[1])
    for _mode in ("gat_main", "gat_topk", "gat_k5", "gat_theta0"):
        _algo = Gat.from_registry(_mode)
        _res = _algo.run()
        # True monthly returns: equity starts at 1*(1+r_first), so the
        # first month's return is equity.iloc[0]-1, not pct_change NaN.
        _r = _res.port_ret.copy()
        _r = _r.reindex(_res.equity.index)
        print(
            f"{_mode}: {_res.equity.index[0].date()} -> "
            f"{_res.equity.index[-1].date()} "
            f"({len(_res.equity)}m, "
            f"defensive {len(_res.defensive_months)}m)",
            flush=True,
        )
        for _label, _lo, _hi in (
            ("FULL 2004-02->2025-12", "2004-02-01", "2025-12-31"),
            ("TEST 2021-01->2025-12", "2021-01-01", "2025-12-31"),
            ("VAL  2016-01->2020-12", "2016-01-01", "2020-12-31"),
            ("TRAIN 2004-02->2015-12", "2004-02-01", "2015-12-31"),
        ):
            _st = _stats_monthly(_r.loc[_lo:_hi], _rf)
            print(
                f"   {_label}: n={_st['n']} CAGR={_st['cagr']:.2%} "
                f"Sharpe(paper-style, rf=BIL)={_st['sharpe']:.3f} "
                f"Sharpe(runner CAGR/vol)={_st['runner_sharpe']:.3f} "
                f"Vol={_st['vol']:.2%} MaxDD={_st['maxdd']:.2%}",
                flush=True,
            )
        for _pk, _tr, _dd in _worst_episodes(_res.equity):
            print(f"   worst episode: peak {_pk.date()} -> trough {_tr.date()} ({_dd:.2%})", flush=True)
        # Benchmarks on the same FULL window, paper-style Sharpe.
        for _nm, _b in _benches.items():
            _bst = _stats_monthly(_b.loc["2004-02-01":"2025-12-31"], _rf)
            print(
                f"   bench {_nm} FULL: CAGR={_bst['cagr']:.2%} Sharpe={_bst['sharpe']:.3f} MaxDD={_bst['maxdd']:.2%}",
                flush=True,
            )
        if _mode == "gat_main":
            for _nm, _b in _benches.items():
                _bst = _stats_monthly(_b.loc["2021-01-01":"2025-12-31"], _rf)
                print(
                    f"   bench {_nm} TEST: CAGR={_bst['cagr']:.2%} "
                    f"Sharpe={_bst['sharpe']:.3f} "
                    f"MaxDD={_bst['maxdd']:.2%}",
                    flush=True,
                )
