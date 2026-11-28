#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Q-LAMBDA INVERSE-RISK OBJECTIVE (El Khatib & Mukhamedova 2026).

Monthly rebalanced long-only portfolio that maximizes
    Q_lambda(w) = mu_hat' w + lambda / sigma(w)
on the six Ken French 2x3 size/book-to-market portfolios, where mu_hat and
Sigma_hat are estimated from the trailing 60 months of excess (T-bill)
returns. The additive inverse-volatility term penalizes risk more steeply
at low volatility, discouraging the fragile concentration typical of
ratio-based (Max Sharpe) objectives without flattening exposures the way
risk parity does.

SOURCE:
  - El Khatib, Y. & Mukhamedova, F. (2026), "An alternative strategy for
    balancing profit maximization and risk reduction", PLoS ONE 21(5):
    e0348577. DOI: 10.1371/journal.pone.0348577. Published May 15, 2026.
    OPEN ACCESS (CC-BY). PDF saved at
    docs/literature/el_khatib_mukhamedova_2026.pdf (+ .txt extraction).
  - Status: LABELED RECONSTRUCTION. The paper's rule set is fully public
    (objective, universe, estimation window, costs, rebalance, solver
    description); the two closed-form-only choices below are labeled.
  - Exact paper rules (recovered from the full text, not the abstract):
    * Universe: the six Fama-French size-book-to-market portfolios (2x3),
      value-weight, monthly, converted to decimals, in EXCESS of the
      one-month T-bill (RF) for estimation. Backtest returns are total
      returns; costs deducted.
    * At each month t: estimate mu_hat_t and Sigma_hat_t from the
      previous L = 60 months of excess returns.
    * Objective family: Q_lambda(w) = mu_hat_t' w + lambda (w' Sigma_hat_t w)^(-1/2)
      with lambda in {0.5, 1, 2}; "Q (PR + 1/sigma)" denotes lambda = 1
      (headline).
    * Long-only, budget-neutral (w >= 0, sum w = 1). Rebalance monthly.
    * Costs: proportional 25 bps per unit turnover, deducted from the
      next month's return:
        r_net_{t+1} = w_t' r_{t+1} - 0.0025 * sum_i |w_{t,i} - w_{t-1,i}|.
    * Solver: 6,000 feasible simplex vectors sampled each month; the
      maximizer for each objective is selected. Risk Parity uses a
      standard equal-risk-contribution update.
    * Backtest window: January 2000 -> August 2025.
    * Benchmarks: (ii) Max Sharpe max mu'w / sqrt(w'Sigma w);
      (iii) Markowitz (minimize variance subject to a rolling return
      target); (iv) 1/N equal weight; (v) Risk Parity (equal risk
      contributions).
  - Published numbers (paper Table 1, full sample, 25bp costs):
      Q (lambda=1): gross 9.5% / vol 15.2% / Sharpe 0.56 / Sortino 0.24 /
        MaxDD -50.7% / turnover 33.3%/mo / NET 8.5%.
      Q (lambda=0.5): 9.4 / 15.2 / 0.56 / 0.23 / -50.7 / 33.2 / 8.5.
      Q (lambda=2.0): 9.5 / 15.2 / 0.56 / 0.24 / -50.7 / 33.3 / 8.5.
      Max Sharpe:    11.1 / 17.3 / 0.59 / 0.25 / -58.2 / 30.7 / 10.2.
      Markowitz (target mu): 9.5 / 15.5 / 0.55 / 0.23 / -53.2 / 33.5 / 8.5.
      1/N:            9.3 / 18.1 / 0.51 / 0.22 / -55.8 /  0.0 /  9.3.
      Risk Parity:    9.4 / 17.7 / 0.53 / 0.23 / -55.4 /  0.8 / 9.4.
    Net = gross minus 0.0025 * turnover * 12 (e.g. Q: 9.5 - 1.0 = 8.5).
    The three lambda variants are IDENTICAL to one decimal — the return
    term is nearly irrelevant at these scales; the rule behaves as a
    minimum-variance-with-return-tiebreaker portfolio.
  - Labeled assumptions (paper leaves these open):
      A1 (Markowitz control's rolling return target): the paper says only
         "minimize variance subject to a rolling return target". We set the
         target to the equal-weight portfolio's trailing-60m estimated
         excess return (mu_hat' w_ew) — the neutral in-universe benchmark.
      A2 (first rebalance turnover): the cost formula needs w_{t-1} before
         the first rebalance; we seed it at 1/N.
  - Our deviations:
      D1 (solver): the paper's 6,000-draw simplex sampler is replaced by
         scipy SLSQP (deterministic, seed-free). The objective is smooth on
         the simplex interior; SLSQP converges to the same GMV-like
         interior point. Noted, not hidden. CONSEQUENCE (measured, see
         WHERE TO FIND RESULTS): the paper's 33.3%/mo turnover is a
         sampler artifact — a seeded replication of the 6,000-draw
         sampler prints 31.1%/mo vs our SLSQP 7.0%/mo — so our net
         (10.43%) exceeds the paper's net (8.50%) by construction of the
         better optimizer, NOT by a better rule. Do not tune toward the
         paper's lower net; it is optimizer noise.
      D2 (risk parity): "standard equal-risk-contribution update" is
         implemented as Spinu-style cyclic iteration from 1/N to equalize
         w_i (Sigma w)_i across the six names.
      D3 (diagonal jitter): 1e-10 added to Sigma's diagonal for SLSQP
         numerical stability; economically immaterial.
      D4 (window): our French panel runs through 2026-08 (paper ends
         2025-08). Headline validation reports the paper window
         (2000-01 -> 2025-08) plus the extension to 2026-08.
      D5 (paper Sharpe/Sortino): reported exactly as the paper defines
         them (monthly excess/total Sharpe x sqrt(12); Sortino downside
         at 0% on total returns), alongside the repo-standard
         compute_stats figures.
  - PROMOTION (2026-10-22, at Maulin's direction — the daily-sweep
    VALIDATED-STRUCTURAL build): promoted from
    research/sandbox/sandbox_strategy_qlambda.py to this root file.
    Promotion changes are plumbing only — no rule, threshold, solver,
    or universe changes:
    (1) data loads via ensure_cache: the 2x3 panel from
        data/french_6port_2x3_monthly.parquet (builder
        data/pull_french_2x3_monthly.py, ALREADY registered in
        data/ensure_cache.py) and RF from
        data/french_ff5_monthly.parquet (builder
        data/pull_french_panels.py, also already registered);
        SELF_LOADING + DATA_SOURCES declared; per-mode "tickers"
        dicts (the six French portfolios as data roles) were already
        in the sandbox registry and are preserved.
    (2) from_registry copies the registry dict (.copy(), incl. the
        nested tickers dict) and the instance keeps the copy as
        self.config — the sandbox aliased the registry entry.
    (3) Panel indexes were already de-duplicated and normalized to
        datetime64[ns] in the sandbox loader; unchanged.
    (4) RUNNER CONTRACT: run() returns the sandbox's QLambdaResults
        dataclass (B, X, equity, turnover, gross_ret, net_ret) — NOT
        an AlgoResult, the same return signature as
        strategy_volatilityedge.py. B is the decision-date monthly
        weights frame sliced to the held months and X = 1 + total
        returns on the same index, so the runner's
        (B.shift(1) * (X - 1)).sum(axis=1) reproduces the standalone
        GROSS monthly returns exactly from the second held month on
        (asserted in the CI test). Two disclosed consequences: the
        runner's equity is gross of the 25bp turnover costs (the
        standalone equity is net; the gap is ~0.21%/yr at the
        measured 7.0%/mo turnover), and the runner's shift drops the
        first held month. No logic was altered to encode costs into
        B/X — the net series remains the validated one, in
        res.equity / res.net_ret.

ALGORITHM INTUITION:
  Mean-variance utilities penalize variance linearly, so once volatility is
  low the marginal penalty is small and the optimizer happily concentrates
  into the single best estimated risk-adjusted name (the classic Max Sharpe
  fragility: transiently understated vol -> concentrated bet -> deep
  drawdown). The inverse-volatility term lambda/sigma has the opposite
  curvature: its marginal reward for reducing volatility is steepest exactly
  when the portfolio is already calm, so the optimizer keeps diversifying
  even in low-risk regimes. The additive mu'w term keeps the rule return-
  seeking rather than a pure variance minimizer. At the paper's scales
  (mu ~ 0.5%/mo, 1/sigma ~ 20) the second term dominates, so Q_lambda is
  effectively a minimum-variance portfolio with the estimated return vector
  acting as a tiebreaker — which is why lambda in {0.5, 1, 2} changes
  nothing. The bet: estimation error in mu is the dominant enemy, and an
  objective whose risk curvature punishes concentration harder than
  variance does survives out-of-sample better than ratio objectives.

WHEN IT WORKS:
  Equity-factor universes where the cross-section of estimated expected
  returns is mostly noise: the inverse-risk term then does all the work and
  the portfolio sits near the diversified minimum-variance point, clipping
  tail risk (GFC: paper's Q -12.4% window return vs Max Sharpe -9.7% but a
  shallower -45.4% vs -49.5% MaxDD and the best full-sample MaxDD of any
  optimizer). Calm trending markets where the low-vol names grind upward.

WHEN IT DOESN'T:
  It does not chase return: Max Sharpe beat it by +1.7pp/yr net in the
  paper's window (10.2% vs 8.5%) by concentrating into the higher-beta
  small-cap names — in a sustained small/value rally the Q portfolio lags
  structurally. Momentum crashes are not its problem to solve (it holds no
  momentum leg); factor-regime shifts that reprice the whole 2x3 cross-
  section (e.g. the 2022 rates shock) hit it about as hard as the other
  model-based rules (paper Table 2: Q -13.2% vs Max Sharpe -13.6% in 2022).
  The 60-month estimation window adapts slowly to genuine regime changes.

PAPER-UNIQUE ITEMS:
  - The objective itself: mu'w + lambda/sigma(w) maximized on the long-only
    simplex — additive, not a ratio, with the nonlinear inverse-volatility
    curvature. No other library strategy uses an inverse-sigma additive
    objective (strategy_herc.py's "inverse risk" is inverse-volatility risk
    budgeting across clusters — a different rule; verified by grep).
  - The closed-form two-asset solution (Theorem 1) and the axiomatic
    Nakamura (2015) additively-separable MV-preference foundation.
  - The lambda-insensitivity as a published feature: {0.5, 1, 2} all print
    15.2% vol / -50.7% MaxDD / 8.5% net — a fingerprint our replication
    must reproduce.
  - 25bp proportional turnover costs with the explicit next-month formula,
    60-month estimation window, and the 6,000-draw simplex solver protocol
    (replaced by deterministic SLSQP here — deviation D1, disclosed above).

DRAWDOWN ANATOMY:
  (Episodes 1-4 source-reported from the paper's tables; episode 5
  observed in our replication.)
  - Episode 1 (worst, full sample): -50.7% MaxDD (paper Table 1; exact
    dates not published). Mechanism: six equity portfolios, no defensive
    asset — the 2008-09 GFC window alone drew -45.4% with a 34-month
    recovery; the full-sample -50.7% spans the GFC into the early recovery.
    The inverse-risk term kept it 7.5pp shallower than Max Sharpe's -58.2%.
    [source-reported]
  - Episode 2 (GFC window, 2008-2009): window return -12.4%, window MaxDD
    -45.4%, 34-month recovery — Q lost MORE than Max Sharpe in window
    return (-9.7%) but drew down LESS (-49.5% for Max Sharpe). Mechanism:
    the low-vol big-cap names the Q rule favors fell less; Max Sharpe's
    concentration into small caps rebounded faster. [source-reported]
  - Episode 3 (COVID Feb-May 2020): +19.9% window return, 0.0% window MaxDD
    — the rule participated fully in the rebound (paper: "participates
    fully in the COVID rebound"). [source-reported]
  - Episode 4 (2022 rates shock): -13.2% window return, -21.0% window
    MaxDD, 17-month recovery — about even with the other model-based
    rules; the value-tilted names helped, duration exposure was absent.
    [source-reported]
  - Structural note: turnover 33.3%/mo is the strategy's tax in the
    paper — the 60m re-estimated GMV-like weights swing substantially
    month to month, costing ~1.0%/yr at 25bp. The paper's own arithmetic:
    9.5 - 1.0 = 8.5. NOTE (our replication, 2026-10-22): our deterministic
    SLSQP implementation turns over only 7.0%/mo — the paper's 33.3% is a
    sampler artifact (see WHERE TO FIND RESULTS), so the tax in our
    implementation is ~0.2%/yr.
  - Episode 5 (OBSERVED, our replication, paper window): Oct 2007 ->
    Feb 2009, -47.74% peak-to-trough. Mechanism: same as the paper's
    GFC episode — six equity portfolios, no defensive asset; the
    big-value/big-growth low-vol names still fell ~48% peak-to-trough.
    Shallower than Max Sharpe's -57.29% in our replication, matching
    the paper's ordering (Q -50.7% vs Max Sharpe -58.2%). [observed]

WHERE TO FIND RESULTS:
  - Code: strategy_qlambda.py (root; promoted 2026-10-22). Sandbox
    original kept as record: research/sandbox/sandbox_strategy_qlambda.py.
  - Spec: docs/specs/strategy_qlambda.md (builder-grade, per-mode
    parameter tables). CI test: tests/test_qlambda.py.
  - Runner validation (Oct 2026 promotion; data/final_summary_report.
    strategy_qlambda.csv): all 7 modes OK, 0 omitted. Runner stats use
    the full history 1931-07-31 -> 2026-08-31 and are GROSS of the 25bp
    cost (runner convention, see the runner-contract disclosure above):
    qlambda_l1 11.37%/0.66/-71.03%, qlambda_l05 11.37%/0.66/-71.03%,
    qlambda_l2 11.37%/0.66/-71.03% (runner Sharpe = CAGR/vol
    convention), qlambda_maxsharpe 14.07%/0.64/-60.76%,
    qlambda_markowitz 12.11%/0.66/-70.98%, qlambda_ew 12.67%/0.58/
    -67.66%, qlambda_riskparity 12.61%/0.60/-67.64%. The deep MaxDDs
    are Great-Depression-era (1930s) episodes inside the full window;
    the paper-window validation below is the honest comparison.
  - Source: El Khatib & Mukhamedova (2026), PLoS ONE 21(5): e0348577;
    published Table 1: Q(lambda=1) 9.5% gross / 15.2% / 0.56 /
    -50.7% / 8.5% net (2000-01 -> 2025-08, 25bp costs). Literature:
    docs/literature/el_khatib_mukhamedova_2026.pdf (+ .txt).
  - Paper map: data/paper_algorithm_map.csv — one row per mode
    (qlambda_l1, qlambda_l05, qlambda_l2, qlambda_maxsharpe,
    qlambda_markowitz, qlambda_ew, qlambda_riskparity); rows added by
    the coordinator on the promotion commit (this file's author does
    not edit the map).
  - Data: data/french_6port_2x3_monthly.parquet (1926-07-31 ->
    2026-08-31 on the current cache; builder
    data/pull_french_2x3_monthly.py, ALREADY registered in
    data/ensure_cache.py as
    "french_6port_2x3_monthly.parquet": "pull_french_2x3_monthly.py")
    + RF from data/french_ff5_monthly.parquet (builder
    data/pull_french_panels.py, also already registered). The strategy
    calls ensure_cache() for both files. The parquet cache itself is
    regenerable and is NOT committed; the builder script is.
  - Validation (run_validation(), re-confirmed 2026-10-22 on the
    sandbox build and on this root build; Convention A, monthly,
    25bp costs). PAPER WINDOW 2000-01 -> 2025-08 (308 months):
        qlambda_l1:  gross 10.63% / vol 15.13% / Sharpe 0.61 /
                     MaxDD -47.74% / turnover 7.0%/mo / net 10.43%
        qlambda_l05: identical to l1 (10.64 / 15.13 / 0.61 / -47.74 / 7.0)
        qlambda_l2:  identical to l1 (10.63 / 15.13 / 0.61 / -47.74 / 7.0)
        qlambda_maxsharpe: 12.17 / 17.46 / 0.62 / -57.29 / 10.9 / 11.85
        qlambda_markowitz: 10.85 / 15.28 / 0.60 / -49.36 / 14.7 / 10.41
        qlambda_ew:   9.31 / 17.98 / 0.49 / -53.93 / 0.0 / 9.35
        qlambda_riskparity: 9.51 / 17.43 / 0.50 / -53.46 / 0.8 / 9.52
      vs published (gross/vol/Sharpe/MaxDD/turnover/net):
        Q(l=1)  9.50 / 15.20 / 0.56 / -50.70 / 33.3 / 8.50
        MaxSharpe 11.10 / 17.30 / 0.59 / -58.20 / 30.7 / 10.20
        Markowitz 9.50 / 15.50 / 0.55 / -53.20 / 33.5 / 8.50
        1/N       9.30 / 18.10 / 0.51 / -55.80 /  0.0 / 9.30
        RiskPar   9.40 / 17.70 / 0.53 / -55.40 /  0.8 / 9.40
      Repo-standard compute_stats on the qlambda_l1 NET equity, paper
      window: CAGR 10.65% / Vol 15.13% / Sharpe 0.70 / MaxDD -47.74%
      (2000-01-31 -> 2025-08-31) — the Sharpe differs from the paper-
      style 0.61 because compute_stats uses total (not excess) returns
      with the runner's annualization convention.
      EXTENSION 2000-01 -> 2026-08: l1 11.25 / 14.97 / 0.65 / -47.74 /
      6.9 / 11.05 (structure holds out of the paper's window).
    VERDICT: VALIDATED-STRUCTURAL with one disclosed mechanism. The
    harness is proven by the controls: 1/N is near-exact on all six
    stats (9.31/17.98/-53.93/0.0 turnover vs 9.30/18.10/-55.80/0.0) and
    Risk Parity near-exact including turnover (0.8%/mo exact). Q_lambda
    matches on vol (15.13 vs 15.20), MaxDD (-47.7 vs -50.7), Sharpe
    ordering, and the paper's signature lambda-insensitivity (lambda
    in {0.5, 1, 2} near-identical: paper-window stats within 0.01pp;
    full-history max single-weight difference 1.1pp in 3 of 1,142
    months). The systematic gaps — our turnover
    7.0% vs 33.3%, our net 10.43% vs 8.50% — are explained, not chased:
    a same-window replication of the paper's 6,000-draw simplex sampler
    (seeded) prints 31.1%/mo turnover vs our SLSQP 7.0%/mo, recovering
    the paper's 33.3% almost exactly. The sampler's random argmax over a
    nearly-flat objective (and its poor coverage of the sparse optimum —
    Dirichlet(1) rarely draws corners like (0,0,0.13,0.20,0,0.67))
    churns ~4.5x more and under-converges; the deterministic SLSQP
    solution is the better implementation of the paper's own objective.
    Do not tune toward the paper's lower net — it is optimizer noise.
  - Library runner numbers (gross-of-costs per the SOURCE runner-
    contract note) land in
    data/final_summary_report.strategy_qlambda.csv (gitignored,
    regenerated by scoped runs).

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

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import numpy as np
import pandas as pd

from algo import Algo  # noqa: E402,F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402,F401  (imported for style parity)
from utils_plotting import compute_stats  # noqa: E402

# Explicit data sources (declare-then-use): the strategy self-loads the
# French 2x3 monthly panel and the FF5 monthly panel (RF leg) via
# ensure_cache (see _load_panel). Both caches are ALREADY registered in
# data/ensure_cache.py: "french_6port_2x3_monthly.parquet" ->
# data/pull_french_2x3_monthly.py and "french_ff5_monthly.parquet" ->
# data/pull_french_panels.py. SELF_LOADING (declare-then-use exempt);
# the runner's panel is ignored.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["french_6port_2x3_monthly.parquet", "french_ff5_monthly.parquet"],
    "csv": [],
}

# ---------------------------------------------------------------------------
# MODE REGISTRY (ticker roles are per-algorithm, per the standing convention)
# ---------------------------------------------------------------------------
# Roles are the six French 2x3 size/B-M portfolios; the "tickers" are the
# French column names, mapped in _load_panel. Logic never uses literals.
FF23_ROLES = {
    "small_growth": "SMALL LoBM",
    "small_neutral": "ME1 BM2",
    "small_value": "SMALL HiBM",
    "big_growth": "BIG LoBM",
    "big_neutral": "ME2 BM2",
    "big_value": "BIG HiBM",
}

QLAMBDA_MODE_REGISTRY = {
    "qlambda_l1": {
        "label": "Q_lambda headline (lambda=1): max mu'w + 1/sigma(w), long-only, monthly, 60m estimation, 25bp costs.",
        "tickers": dict(FF23_ROLES),
        "objective": "qlambda",
        "lam": 1.0,
        "citation": (
            "El Khatib & Mukhamedova (2026), PLoS ONE 21(5): e0348577, "
            "Table 1: Q(PR+1/sigma) 9.5% gross / 15.2% vol / -50.7% MaxDD / "
            "8.5% net, 2000-01->2025-08, 25bp costs."
        ),
    },
    "qlambda_l05": {
        "label": "Q_lambda lambda=0.5 sensitivity (paper: identical stats).",
        "tickers": dict(FF23_ROLES),
        "objective": "qlambda",
        "lam": 0.5,
        "citation": "El Khatib & Mukhamedova (2026), Table 1: 9.4/15.2/0.56/-50.7/8.5.",
    },
    "qlambda_l2": {
        "label": "Q_lambda lambda=2.0 sensitivity (paper: identical stats).",
        "tickers": dict(FF23_ROLES),
        "objective": "qlambda",
        "lam": 2.0,
        "citation": "El Khatib & Mukhamedova (2026), Table 1: 9.5/15.2/0.56/-50.7/8.5.",
    },
    "qlambda_maxsharpe": {
        "label": "Control: Max Sharpe (paper benchmark ii).",
        "tickers": dict(FF23_ROLES),
        "objective": "maxsharpe",
        "lam": None,
        "citation": "Paper Table 1: 11.1/17.3/0.59/-58.2/10.2.",
    },
    "qlambda_markowitz": {
        "label": "Control: min variance s.t. rolling return target "
        "(paper benchmark iii; A1: target = EW estimated return).",
        "tickers": dict(FF23_ROLES),
        "objective": "markowitz",
        "lam": None,
        "citation": "Paper Table 1: 9.5/15.5/0.55/-53.2/8.5.",
    },
    "qlambda_ew": {
        "label": "Control: 1/N equal weight (paper benchmark iv).",
        "tickers": dict(FF23_ROLES),
        "objective": "ew",
        "lam": None,
        "citation": "Paper Table 1: 9.3/18.1/0.51/-55.8/9.3.",
    },
    "qlambda_riskparity": {
        "label": "Control: equal risk contributions (paper benchmark v; D2 Spinu iteration from 1/N).",
        "tickers": dict(FF23_ROLES),
        "objective": "riskparity",
        "lam": None,
        "citation": "Paper Table 1: 9.4/17.7/0.53/-55.4/9.4.",
    },
}

MODE_REGISTRY = QLAMBDA_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "QLambda": [
        "qlambda_l1",
        "qlambda_l05",
        "qlambda_l2",
        "qlambda_maxsharpe",
        "qlambda_markowitz",
        "qlambda_ew",
        "qlambda_riskparity",
    ],
}

EST_WINDOW = 60  # trailing months for mu/Sigma estimation (paper L=60)
COST_BPS = 0.0025  # proportional turnover cost (paper 25 bps)
JITTER = 1e-10  # diagonal jitter for SLSQP stability (D3)

PUBLISHED = {
    "window": "2000-01 -> 2025-08",
    "qlambda_l1": {
        "gross": 0.095,
        "vol": 0.152,
        "sharpe": 0.56,
        "sortino": 0.24,
        "maxdd": -0.507,
        "turnover": 0.333,
        "net": 0.085,
    },
    "qlambda_maxsharpe": {
        "gross": 0.111,
        "vol": 0.173,
        "sharpe": 0.59,
        "maxdd": -0.582,
        "turnover": 0.307,
        "net": 0.102,
    },
    "qlambda_markowitz": {
        "gross": 0.095,
        "vol": 0.155,
        "sharpe": 0.55,
        "maxdd": -0.532,
        "turnover": 0.335,
        "net": 0.085,
    },
    "qlambda_ew": {"gross": 0.093, "vol": 0.181, "sharpe": 0.51, "maxdd": -0.558, "turnover": 0.000, "net": 0.093},
    "qlambda_riskparity": {
        "gross": 0.094,
        "vol": 0.177,
        "sharpe": 0.53,
        "maxdd": -0.554,
        "turnover": 0.008,
        "net": 0.094,
    },
}


@dataclass
class QLambdaResults:
    B: pd.DataFrame  # month-end signal-date weights (Convention A)
    X: pd.DataFrame  # gross total-return legs (1 + r) per held month
    equity: pd.Series  # net of 25bp turnover costs
    turnover: pd.Series  # per-rebalance turnover charged to next month
    gross_ret: pd.Series  # gross monthly portfolio returns (held months)
    net_ret: pd.Series  # net monthly portfolio returns


def _load_panel(tk: dict):
    """French 2x3 monthly panel + monthly RF, both normalized to
    datetime64[ns] (datetime-resolution convention). Returns total-return
    panel (month-end index) and RF series."""
    p = ensure_cache("french_6port_2x3_monthly.parquet")
    df = pd.read_parquet(p)
    df.index = pd.to_datetime(df.index).as_unit("ns").normalize()
    df = df[~df.index.duplicated(keep="last")].sort_index()
    cols = [tk[r] for r in ("small_growth", "small_neutral", "small_value", "big_growth", "big_neutral", "big_value")]
    R = df[cols]
    pf = ensure_cache("french_ff5_monthly.parquet")
    ff = pd.read_parquet(pf)
    # ff5-monthly cache: month-START labels, values in PERCENT.
    ff.index = (pd.to_datetime(ff.index).as_unit("ns") + pd.offsets.MonthEnd(0)).normalize()
    ff = ff[~ff.index.duplicated(keep="last")].sort_index()
    # RF in decimals; RF history starts 1963-07, so pre-1963 excess
    # estimation uses RF = 0 (labeled; validation window is 2000+).
    rf = (ff["RF"] / 100.0).reindex(R.index).ffill().fillna(0.0)
    return R, rf


def _slsqp(obj, n, extra_cons=()):
    """Long-only simplex maximization via SLSQP from an equal start."""
    from scipy.optimize import minimize

    cons = [{"type": "eq", "fun": lambda w: np.sum(w) - 1.0}]
    cons.extend(extra_cons)
    res = minimize(
        lambda w: -obj(w),
        np.ones(n) / n,
        method="SLSQP",
        bounds=[(0.0, 1.0)] * n,
        constraints=cons,
        options={"maxiter": 1000, "ftol": 1e-12},
    )
    w = np.clip(res.x, 0.0, 1.0)
    s = w.sum()
    return w / s if s > 0 else np.ones(n) / n


def _qlambda_weights(mu, Sigma, lam):
    Sig = Sigma + JITTER * np.eye(len(mu))  # D3
    vol = lambda w: float(np.sqrt(max(w @ Sig @ w, 1e-16)))
    return _slsqp(lambda w: float(mu @ w) + lam / vol(w), len(mu))


def _maxsharpe_weights(mu, Sigma):
    Sig = Sigma + JITTER * np.eye(len(mu))  # D3
    return _slsqp(lambda w: float(mu @ w) / float(np.sqrt(max(w @ Sig @ w, 1e-16))), len(mu))


def _markowitz_weights(mu, Sigma):
    """Min variance s.t. mu'w >= target; A1: target = EW estimated return."""
    Sig = Sigma + JITTER * np.eye(len(mu))  # D3
    target = float(mu.mean())
    return _slsqp(
        lambda w: -float(w @ Sig @ w), len(mu), extra_cons=[{"type": "ineq", "fun": lambda w: float(mu @ w) - target}]
    )


def _riskparity_weights(Sigma, iters=500):
    """Equal risk contributions via Spinu-style iteration (D2)."""
    n = Sigma.shape[0]
    w = np.ones(n) / n
    for _ in range(iters):
        sig = Sigma @ w
        rc = w * sig
        tgt = float(w @ sig) / n
        with np.errstate(divide="ignore", invalid="ignore"):
            w = w * np.sqrt(np.where(rc > 0, tgt / rc, 0.0))
        s = w.sum()
        w = w / s if s > 0 else np.ones(n) / n
    return w


class QLambda(Algo):
    """El Khatib & Mukhamedova (2026): Q_lambda inverse-risk objective."""

    # Self-loading: run() ignores the runner's panel and loads its own
    # monthly French panels via ensure_cache (see DATA_SOURCES).
    SELF_LOADING = True

    def __init__(
        self, objective: str = "qlambda", lam: float = 1.0, mode: str = "qlambda_l1", config: dict = None, **kwargs
    ):
        super().__init__(min_history_days=EST_WINDOW * 31, **kwargs)
        self.objective = objective
        self.lam = lam
        self.mode = mode
        # Registry hygiene (AGENT_PROCEDURES S2.6): keep a COPY of the
        # mode config (incl. the nested tickers dict); never alias the
        # shared QLAMBDA_MODE_REGISTRY entry (the sandbox aliased it).
        if config is None:
            config = QLAMBDA_MODE_REGISTRY[mode].copy()
            config["tickers"] = config["tickers"].copy()
        self.config = config
        self.tickers = config["tickers"]

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "QLambda":
        key = mode.lower()
        if key not in QLAMBDA_MODE_REGISTRY:
            raise ValueError(f"Unknown qlambda mode: {mode}")
        cfg = QLAMBDA_MODE_REGISTRY[key].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        kwargs.pop("mode", None)
        kwargs.pop("config", None)
        return QLambda(objective=cfg["objective"], lam=cfg["lam"] or 1.0, mode=key, config=cfg, **kwargs)

    def _weights(self, mu: np.ndarray, Sigma: np.ndarray) -> np.ndarray:
        if self.objective == "qlambda":
            return _qlambda_weights(mu, Sigma, self.lam)
        if self.objective == "maxsharpe":
            return _maxsharpe_weights(mu, Sigma)
        if self.objective == "markowitz":
            return _markowitz_weights(mu, Sigma)
        if self.objective == "ew":
            return np.ones(len(mu)) / len(mu)
        if self.objective == "riskparity":
            return _riskparity_weights(Sigma)
        raise ValueError(self.objective)

    def run(self, price_df: pd.DataFrame = None) -> QLambdaResults:
        cfg = self.config
        R, rf = _load_panel(cfg["tickers"])
        Rex = R.sub(rf, axis=0)  # estimation in excess returns
        n = R.shape[1]
        # Rebalance dates: month-ends with a full 60m estimation window.
        dates = R.index[EST_WINDOW - 1 :]
        B = pd.DataFrame(0.0, index=dates, columns=R.columns)
        to = pd.Series(0.0, index=dates)
        w_prev = np.ones(n) / n  # A2: first-rebalance turnover seed
        for t in dates:
            win = Rex.loc[:t].iloc[-EST_WINDOW:]
            mu = win.mean().to_numpy()
            Sigma = win.cov().to_numpy()
            w = self._weights(mu, Sigma)
            B.loc[t] = w
            to.loc[t] = float(np.abs(w - w_prev).sum())
            w_prev = w
        # Convention A: weights decided at month-end t are held over t+1.
        # Cost of the t-rebalance is deducted from the t+1 held return
        # (paper's r_net formula).
        B1 = B.shift(1)
        held = B1.dropna().index  # first held month
        B1 = B1.loc[held]
        Rh = R.loc[held]
        cost = COST_BPS * to.shift(1).loc[held]
        gross = (B1 * Rh).sum(axis=1)
        net = gross - cost
        X = 1.0 + Rh
        equity = (1.0 + net).cumprod()
        return QLambdaResults(B=B.loc[held], X=X, equity=equity, turnover=to.loc[held], gross_ret=gross, net_ret=net)


__all__ = ["QLambda", "QLAMBDA_MODE_REGISTRY", "MODE_REGISTRY", "QLambdaResults", "run_validation"]


def _paper_style_stats(net_ret: pd.Series, gross_ret: pd.Series, rf: pd.Series, turnover: pd.Series) -> dict:
    """Paper's definitions: monthly excess Sharpe x sqrt(12); Sortino with
    downside at 0% on total returns; geometric ann. return/vol; MaxDD on
    the net equity; mean monthly turnover.

    PAPER-CONVENTION (proposal #34), not the library canonical definitions
    (taa_common.metrics.perf_stats). Kept deliberately: it replicates the
    paper's reported figures.
    """
    rf_m = rf.reindex(net_ret.index).ffill()
    ex = net_ret - rf_m
    sharpe = float(ex.mean() / ex.std() * np.sqrt(12)) if ex.std() > 0 else 0.0
    downside = gross_ret.clip(upper=0.0)
    dvol = float(downside.std() * np.sqrt(12))
    sortino = float(gross_ret.mean() * 12 / dvol) if dvol > 0 else 0.0
    eq = (1.0 + net_ret).cumprod()
    yrs = (net_ret.index[-1] - net_ret.index[0]).days / 365.25
    gross_cagr = float(((1.0 + gross_ret).prod()) ** (12.0 / len(gross_ret)) - 1.0)
    net_cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0) if yrs > 0 else 0.0
    vol = float(gross_ret.std() * np.sqrt(12))
    dd = float((eq / eq.cummax() - 1.0).min())
    return {
        "gross": gross_cagr,
        "net": net_cagr,
        "vol": vol,
        "sharpe": sharpe,
        "sortino": sortino,
        "maxdd": dd,
        "turnover": float(turnover.mean()),
        "start": net_ret.index[0].date(),
        "end": net_ret.index[-1].date(),
    }


def run_validation() -> dict:
    """Paper window (2000-01->2025-08) + extension (2000-01->2026-08)
    vs published Table 1."""
    print("=" * 76)
    print("Q-LAMBDA — validation vs El Khatib & Mukhamedova (2026), Table 1")
    print(f"published window {PUBLISHED['window']}, 25bp costs")
    print("=" * 76)
    cfg = QLAMBDA_MODE_REGISTRY["qlambda_l1"]
    R, rf = _load_panel(cfg["tickers"])
    paper_start = pd.Timestamp("2000-01-31")
    paper_end = pd.Timestamp("2025-08-31")
    out = {}
    for label, end in (("paper-window", paper_end), ("extension", R.index[-1])):
        print(f"--- {label}: 2000-01 -> {end.date()} ---")
        for mode in QLAMBDA_MODE_REGISTRY:
            res = QLambda.from_registry(mode).run()
            m = (res.net_ret.index >= paper_start) & (res.net_ret.index <= end)
            nr, gr, to = res.net_ret[m], res.gross_ret[m], res.turnover[m]
            s = _paper_style_stats(nr, gr, rf, to)
            out[(mode, label)] = s
            pub = PUBLISHED.get(mode)
            line = (
                f"{mode:22s} gross {s['gross']:.2%} / vol {s['vol']:.2%} / "
                f"Sharpe {s['sharpe']:.2f} / MaxDD {s['maxdd']:.2%} / "
                f"to {s['turnover']:.1%}/mo / net {s['net']:.2%}"
            )
            if pub is not None:
                line += (
                    f"   || published: gross {pub['gross']:.2%} / "
                    f"vol {pub['vol']:.2%} / Sharpe {pub['sharpe']:.2f} / "
                    f"MaxDD {pub['maxdd']:.2%} / to {pub['turnover']:.1%}/mo / "
                    f"net {pub['net']:.2%}"
                )
            print(line)
            if label == "paper-window" and mode == "qlambda_l1":
                cs = compute_stats(res.equity[m])
                print(
                    f"  repo-standard compute_stats (net equity, paper "
                    f"window): CAGR {cs['CAGR']:.2%} / Vol {cs['Vol']:.2%} / "
                    f"Sharpe {cs['Sharpe']:.2f} / MaxDD {cs['MaxDD']:.2%} "
                    f"({cs['Start']} -> {cs['End']})"
                )
    return out


if __name__ == "__main__":
    run_validation()
