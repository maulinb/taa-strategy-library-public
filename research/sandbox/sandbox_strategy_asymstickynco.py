#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper: Supriadi, "Mitigating Return Drag and Regime Whipsaws in Sector
    Rotation: An Asymmetric Downside-Aware Nested Clustered Optimization
    Framework", arXiv:2611.05310, submitted Nov 3, 2026.
    https://arxiv.org/abs/2611.05310
  - PDF archived at docs/literature/supriadi_2026_asymnco.pdf
    (author_year_shorttitle). The earlier copy
    docs/literature/arxiv-2611_05310_strategy_asymstickynco.pdf was
    byte-identical (sha256 cc5cbb560d56825b...) and was removed.
  - ML-gate exception: the 17 October 2026 ML gate is overridden for
    this Asym-Sticky-NCO strategy only. Approved by the President on
    2026-11-08. The gate is not changed for any other strategy.
  - Status: published paper with full methodology and performance tables
    (Tables I-V); implemented faithfully from the full text (v1), not the
    abstract. All core parameters are published in the paper (see
    PAPER-UNIQUE ITEMS). Four points the paper leaves unspecified are
    labeled ASSUMPTION A1-A4 below and in code.
  - What we implemented: the complete Algorithm 1 walk-forward framework —
    Bawa-Lindenberg downside semi-covariance (eqs 2-4), downside-correlation
    distance + Ward agglomerative clustering into K=3 clusters, sticky
    2-state Gaussian HMM on [SPY return, z-scored VIX] with kappa=0.30 and
    confidence threshold delta=0.65 (eqs 7-8), dual-regime objectives
    (eqs 9-10) with turnover penalty lambda_turn=0.015 intra-cluster only,
    and two-stage Lopez de Prado NCO (intra-cluster, then inter-cluster
    without turnover penalty, final w = w_intra (x) w_inter renormalized).
    The paper leaves the sticky-prior placement and the cluster-return
    aggregation open. Both are modes (see A2/A4 and the research note).
    paper_author is the repository the PDF cites: kappa after EM,
    intra-cluster weights, filtered posterior, diagonal HMM, seed 42.
    That mode reproduces Table I. The library modes are the other
    reading and do not. Plain NCO is both an equal-weight library mode
    and plain_nco_paper (intra-cluster, symmetric covariance, no HMM).
  - Universe: all 11 GICS sector SPDR ETFs (XLK, XLF, XLV, XLE, XLI, XLY,
    XLP, XLU, XLB, XLRE, XLC). Data Aug 2018-Dec 2025 (89 months);
    out-of-sample walk-forward 65 months Aug 2020-Dec 2025, 0 bps costs.
    Monthly closes from Yahoo Finance (yfinance); ^IRX 13-week T-bill
    yield / 12 is the monthly risk-free rate and the semi-covariance
    target tau_t.
  - Validation targets (paper Table I, 65 OOS months, 0 bps):
      asym_sticky_nco: CAGR 13.41%, Ann Vol 17.71%, Sharpe 0.63,
        Sortino 1.07, MaxDD -14.22%, Calmar 0.94, Total Ret 97.74%,
        Turnover 30.48%/mo, 4 regime switches.
      plain_nco: CAGR 10.65%, Ann Vol 14.03%, Sharpe 0.58, Sortino 0.97,
        MaxDD -14.48%, Calmar 0.74, Total Ret 72.99%, Turnover 26.99%/mo.
      S&P 500 (SPY) same window: 16.36% / 0.86 / -23.93% (sanity anchor —
        the strategy is NOT expected to beat SPY on CAGR; it wins on
        MaxDD/Calmar).
  - Measured 2026-11-10, pinned panel, BLAS pinned to 1 thread before
    NumPy loads, Sharpe = mean(excess)/std(portfolio)*sqrt(12), the
    paper's definition. Full grid and the old 14.74% vs 13.87% split:
    docs/research/asymnco_implementation_diff.md.
      paper_author (the reproducing code, decision-month rf): 13.3124% /
        0.628 / -14.2223%, vol 17.70%, 4 switches. Table I is 13.41% /
        0.63 / -14.22%, 4 switches. On the author's own monthly file the
        same function prints 13.4135% / 0.633 / -14.2222%.
      plain_nco_paper: 10.5080% / 0.571 / -14.4819% vs Table I 10.65% /
        0.58 / -14.48%.
      asym_sticky_nco (library engine, kappa inside EM, equal-weight
        clusters): 15.5906% / 0.856 / -15.6562%, 4 switches. This replaces
        the 2026-11-08 print of 14.74% / 0.81 / -15.85%, which was not
        repeatable across machines. See the research note for the
        intermediate BLAS-thread values.
      plain_nco (library, equal-weight): 10.1007% / 0.551 / -11.6367%.
        The 2026-11-08 print was 10.10% / 0.55 / -11.64%.
      SPY, same pinned months: 16.21% / 0.85 / -23.93% vs published
        16.36% / 0.86 / -23.93%.

ALGORITHM INTUITION:
  Two defects of classical sector rotation, fixed at once. (1) Symmetric
  covariance treats upside dispersion as risk, so a min-variance optimizer
  underweights the very growth sectors that drive bull markets — the
  "return drag" (Plain NCO: only 10.65% CAGR vs SPY's 16.36%). Replacing
  covariance with downside semi-covariance stops penalizing upside jumps
  and clusters sectors by joint downside (crash) behaviour instead.
  (2) Naive regime models whipsaw: an unregularized 1D HMM flips 16 times
  in 65 months, churning the portfolio (Baseline Regime-NCO turnover
  60.78%/mo). A sticky self-transition prior (kappa=0.30) plus a
  confidence threshold (delta=0.65, hold the previous regime inside the
  [0.35, 0.65] uncertainty band) cuts switches to 4 in 65 months. The
  regime then selects the objective: Sortino-style return-seeking in Bull
  (0.5*w'Sigma-*w - gamma*(w'mu - rf), gamma=1.2), pure minimum downside
  variance in Bear. Nested clustered optimization (intra-cluster, then
  inter-cluster on collapsed cluster returns) stabilizes the covariance
  inversion that makes plain Markowitz fragile. The bet: crash risk is
  asymmetric and regimes are persistent, so downside-aware clustering
  plus sticky regime conditioning buys most of the bull return at a
  fraction of the bear drawdown.

WHEN IT WORKS:
  Persistent regimes with clear sector leadership: sustained bull phases
  (late 2020-2021, 2023-2025) where the Bull objective loads growth
  sectors (XLK, XLC) without the variance penalty; sharp, identifiable
  bear regimes (2022 Fed tightening) where the Bear objective pivots to
  defensive anchors (XLU, XLP, XLV) and the downside clustering isolates
  non-correlated safe havens. Works when downside co-movement is the
  binding risk (crashes are correlated; upside is idiosyncratic).

WHEN IT DOESN'T:
  Choppy, range-bound markets with no persistent regime: the sticky HMM
  holds the wrong regime through the turn (the confidence band delays
  switches by design) and the Bull objective keeps chasing momentum into
  a reversal. V-shaped reversals whipsaw the Bear->Bull transition
  (the threshold requires pbull >= 0.65, so re-entry lags the bottom).
  Sector rotations driven by upside dispersion the semi-covariance
  deliberately ignores — if the crash never comes, the downside focus
  adds nothing over plain momentum. The 2022 episode still cost
  -14.22%: regime conditioning mitigates, it does not eliminate, bear
  drawdowns.

PAPER-UNIQUE ITEMS:
  - Downside semi-covariance (Bawa-Lindenberg) used for BOTH the
    clustering distance and the optimization objectives — not just as a
    risk measure bolted onto a symmetric optimizer.
  - Distance d_ij = sqrt(0.5*(1-rho-_ij)) from downside semi-correlation,
    Ward linkage, cut into K=3 clusters.
  - Sticky 2-state Gaussian HMM: Dirichlet-style self-transition prior
    kappa=0.30 applied to the fitted transition matrix per eq (7), and a
    confidence threshold delta=0.65 with hold-previous-regime inside the
    uncertainty band (Algorithm 1 steps 6-12). Baseline 1D-HMM: 16
    switches; sticky 2D-HMM: 4 switches (75% reduction).
  - Dual-regime objectives: Bull = Sortino utility over downside
    semi-covariance (gamma=1.2); Bear = minimum downside variance
    (no 0.5 factor, no return term). Turnover penalty lambda_turn=0.015
    intra-cluster only; inter-cluster stage unregularized.
  - Rolling 24-month window for semi-covariance and expected returns;
    EXPANDING window for the HMM. Monthly rebalancing, strictly
    non-anticipative (weights decided at month-end t-1 from data through
    t-1, applied to month t).
  - Replication status: faithful implementation of a fully specified
    paper. LABELED ASSUMPTIONS where the paper is silent:
    (A1) zVIX standardization window: the paper says "standardized VIX
      level" without stating the window; we z-score over the EXPANDING
      window (same window the HMM is fit on).
    (A2) Two HMM readings, both modes of this file. The library modes
      split by the SPY-return median, start from [[0.9, 0.1], [0.1, 0.9]],
      and stop on a scaled log-likelihood tolerance. kappa_place "inside"
      runs the E-step under eq (7); "after" fits the raw transition and
      applies eq (7) once. The posterior is one-step (Algorithm 1) or
      filtered (eq 8). The paper_author mode is the other reading, taken
      from the repository the PDF cites: hmmlearn GaussianHMM, diagonal
      covariance, random_state=42, 60 iterations, tol=1e-2, eq (7) after
      EM, filtered posterior. That reading is the one that reproduces
      Table I. The earlier note that a post-fit eq (7) "flips 28 times"
      was about the library HMM only. It does not describe paper_author.
    (A3) Expected returns mu: the paper says the 24-month window
      "estimates expected returns" without a formula; we use the 24-month
      rolling sample mean of sector monthly returns.
    (A4) "Aggregate cluster returns" is not defined in the text. The
      library modes expose both readings: cluster_agg "equal" and "intra".
      The reproducing code uses the intra-cluster book (Lopez de Prado
      NCO). Equal-weight does not reproduce Table I once the HMM matches
      that code. See the research note for the 2x2.
    (A5) Turnover accounting: the paper defines turnover as mean
      ||w_t - w_{t-1}||_1 over the 65 rebalances; w_0 = 1/N (Algorithm 1
      step 1) is the previous weight for the first OOS month, so the
      first month's turnover is measured against equal weight. The smoke
      test prints both the 65-term and the 64-term (consecutive-only)
      figures so a mismatch can be diagnosed.
  - Overfitting diagnostic (the authors' own, Section V — do not hide):
    PBO 0.85 (HIGH — the identity of the in-sample best configuration is
    not stable out-of-sample). The authors' mitigation: the Table IV
    kappa/delta grid forms a two-level plateau — 6 of 9 configurations
    produce identical trajectories — so mis-selection among plateau
    configs is economically immaterial; DSR 0.9976 (K=15) and PSR > 0.999
    for all strategies. The defensible claim is plateau-level robustness,
    not the point estimate of any single (kappa, delta) pair.

DRAWDOWN ANATOMY:
  - Episode: 2022 Fed-tightening bear. Model MaxDD -14.22% vs S&P 500
    -23.93% (971 bps reduction) [observed, paper Table I / Fig. 2].
    Mechanism: the sticky HMM switched to Bear and the objective became
    pure minimum downside variance, pivoting into defensive anchors
    (XLU, XLP, XLV); downside clustering had already isolated the
    non-correlated safe havens. Recovery followed the 2023 regime switch
    back to Bull. Lesson: regime conditioning plus downside clustering
    mitigates the bear leg; it does not eliminate it (-14.22% is still
    the strategy's worst drawdown).
  - Episode: downside-only NCO without the regime (ablation, Table II).
    MaxDD deepens to -20.32% (from Plain NCO's -14.48%) even as CAGR
    rises 10.65% -> 11.09% [observed, paper Table II]. Mechanism:
    downside-only minimum variance concentrates on high-upside momentum
    names (upside is not penalized), so when the crash comes the
    portfolio is loaded in the sectors that fall hardest; without the
    Bear-regime pivot there is no defensive escape valve. Lesson: the
    semi-covariance alone is not enough — the regime switch is what
    converts the extra return into a better Calmar (0.55 ablation vs
    0.94 headline).
  - Episode: 4 regime switches in 65 months (6.2% switching frequency)
    vs 16 for the baseline 1D-HMM [observed, paper Fig. 3]. The sticky
    prior + confidence threshold is the mechanism that prevents the
    whipsaw drawdowns the baseline suffers (its MaxDD is -21.81% with
    60.78%/mo turnover) [observed]. Lesson [inferred]: in a choppy
    market the threshold band would delay the Bear switch and the model
    would ride the first leg down in Bull mode — the price of stickiness.

WHERE TO FIND RESULTS:
  - This file: research/sandbox/sandbox_strategy_asymstickynco.py.
    Not promoted. The other implementation of the same paper is
    research/sandbox/sandbox_strategy_asymnco.py (spec
    docs/specs/strategy_asymnco.md). It is not this engine. On the
    paper window that copy printed 10.39% CAGR / vol 14.62% / excess
    Sharpe 0.55 / MaxDD -15.63%. Its runner print through 2026-10-15
    was 8.94% / 0.47 / -23.18%, and through 2026-11-06 it was 7.54% /
    0.39. On the pinned month-end file that copy is 10.34% / 0.54 /
    -15.56% (2026-11-10, thread-pinned, unchanged by the pin). This
    file's paper_author mode on the same panel is 13.3124% / 0.628 /
    -14.2223%, 4 switches. The library mode asym_sticky_nco is
    15.5906% / 0.856 / -15.6562% after the determinism fix. The
    2026-11-08 print of 14.74% / 0.81 / -15.85% is retired.
  - Algorithm Strat spec: docs/specs/strategy_asymstickynco.md.
  - Paper-map row: data/paper_algorithm_map.csv, file
    research/sandbox/sandbox_strategy_asymstickynco.py (sandbox, not
    a root strategy).
  - Source paper PDF: docs/literature/supriadi_2026_asymnco.pdf
    (arXiv:2611.05310).
  - Pinned monthly panel (90 month-end closes, Jul 2018-Dec 2025):
    data/asymstickynco_monthly.csv — rebuilt from the shared
    data/taa_prices.csv cache by data/pull_asymstickynco_inputs.py
    (registered in data/ensure_cache.py; the strategy loads it via
    ensure_cache()). Set ASYMSTICKYNCO_REFRESH=1 to re-download from
    yfinance and rewrite the cache. Reruns against the pinned panel are
    bit-identical (verified: two consecutive smoke runs identical).
    NOTE: a rebuild from taa_prices.csv reproduces the pinned values
    only to ~1e-6 relative (same Yahoo Adj Close data, float
    representation), and the NCO QPs are sensitive at that level — so a
    rebuilt panel may move the headline figures by ~0.5pp (see the QP
    SENSITIVITY note in SOURCE). Quote the pinned numbers below.
  - Smoke output: run
    `python3 research/sandbox/sandbox_strategy_asymstickynco.py`
    from the repo root. Quote the 2026-11-10 pinned numbers in SOURCE.
    The write-up is docs/research/asymnco_implementation_diff.md.
  - CI test: tests/test_asymstickynco.py (prints ALL TESTS PASSED).

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the matching
  sections; stale docs are worse than no docs; mark "needs review" over wrong.
  Specifically: any change to kappa/delta/gamma/lambda_turn/K/window ->
  PAPER-UNIQUE ITEMS + SOURCE validation targets + WHERE TO FIND RESULTS;
  any change to the HMM (initialization, standardization window, sticky
  application point, filtered vs predicted posterior) -> assumptions A1/A2
  + ALGORITHM INTUITION; any change to the cluster-return aggregation
  (equal- vs intra-weighted) -> assumption A4 + SOURCE validation targets;
  any change to the objective forms -> PAPER-UNIQUE ITEMS + the solver
  docstrings; new validation run -> WHERE TO FIND RESULTS (replace the
  measured-numbers lines with the new run's figures, do not delete the
  published targets). Data refresh (ASYMSTICKYNCO_REFRESH=1) re-downloads
  the monthly panel and can move measured figures by ~0.5pp via the QP
  sensitivity noted in SOURCE — re-run the smoke test and update the
  measured numbers whenever the pinned panel changes.
"""

import copy
import ctypes
import logging
import math
import os
import sys
import warnings

# Must precede numpy/scipy. OpenBLAS picks its GEMM kernel from the
# thread count it sees at load time. Setting it later with
# openblas_set_num_threads changes the pool size but not that kernel,
# and SLSQP's internal LAPACK then lands in a different book.
# A process started with the default pool and a process started with
# *_NUM_THREADS=1 were 14.17% vs a different path on the same panel
# until this line moved above the imports (2026-11-10).
for _thr_key in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "RAYON_NUM_THREADS",
):
    os.environ[_thr_key] = "1"

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.optimize import minimize
from scipy.spatial.distance import squareform

HERE = os.path.dirname(os.path.abspath(__file__))
# Sandbox file lives at research/sandbox/; repo root is two levels up.
# Same resolution the root copy used (REPO pointed at the repo root), so
# the pinned panel path is unchanged.
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, REPO)

from algo import Algo  # noqa: E402  (style parity with library strategies)
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402

# Explicit data sources (declare-then-use): the strategy self-loads the
# pinned monthly panel data/asymstickynco_monthly.csv (11 sector ETFs +
# SPY + ^VIX + ^IRX, Yahoo Adj Close month-ends via data/taa_prices.csv;
# see data/pull_asymstickynco_inputs.py). SELF_LOADING is True: run()
# ignores the runner panel.
DATA_SOURCES = {
    "yahoo": [
        "SPY",
        "XLB",
        "XLC",
        "XLE",
        "XLF",
        "XLI",
        "XLK",
        "XLP",
        "XLRE",
        "XLU",
        "XLV",
        "XLY",
        "^IRX",
        "^VIX",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv", "asymstickynco_monthly.csv"],
}

# ---------------------------------------------------------------------------
# MODE REGISTRY — ticker roles are per-algorithm; logic reads config, never
# literals. Variants are modes of this file (§4.1), not new files.
# ---------------------------------------------------------------------------
_SECTORS = ["XLK", "XLF", "XLV", "XLE", "XLI", "XLY", "XLP", "XLU", "XLB", "XLRE", "XLC"]


def _mode(label, citation, **flags):
    cfg = {
        "label": label,
        "tickers": {
            "sectors": list(_SECTORS),
            "benchmark": "SPY",
            "vol": "^VIX",
            "risk_free": "^IRX",
        },
        "lookback": 24,
        "n_clusters": 3,
        "kappa": 0.30,
        "delta": 0.65,
        "gamma": 1.2,
        "lambda_turn": 0.015,
        # library = the original full-covariance EM and smooth-L1 SLSQP.
        # paper = the reproducing repository's diagonal HMM and raw-L1 SLSQP.
        "engine": "library",
        "kappa_place": "inside",
        "cluster_agg": "equal",
        "posterior": "onestep",
        "covariance": "downside",
        "citation": citation,
    }
    cfg.update(flags)
    return cfg


_CITE = (
    "Supriadi (2026), arXiv:2611.05310, Table I, Aug 2020-Dec 2025. "
    "Published Asym-Sticky-NCO 13.41%/0.63/-14.22%; Plain NCO 10.65%/0.58/-14.48%."
)

ASYMSTICKYNCO_MODE_REGISTRY = {
    # Historical sandbox reading. Kappa inside EM, equal-weight clusters,
    # one-step posterior. This is one cell of the 2x2, not the Table I match.
    "asym_sticky_nco": _mode(
        "Library reading: kappa inside EM, equal-weight clusters",
        _CITE,
    ),
    "kappa_in_em_intra": _mode(
        "Library reading: kappa inside EM, intra-cluster NCO weights",
        _CITE,
        cluster_agg="intra",
    ),
    "kappa_after_em_equal": _mode(
        "Library reading: kappa after EM, equal-weight clusters",
        _CITE,
        kappa_place="after",
    ),
    "kappa_after_em_intra": _mode(
        "Library reading: kappa after EM, intra-cluster NCO weights",
        _CITE,
        kappa_place="after",
        cluster_agg="intra",
    ),
    # The combination the paper's own code runs. Decision-month rf.
    "paper_author": _mode(
        "Paper code: kappa after EM, intra-cluster weights, filtered posterior",
        _CITE,
        engine="paper",
        kappa_place="after",
        cluster_agg="intra",
        posterior="filtered",
    ),
    "plain_nco": _mode(
        "Library plain NCO: symmetric covariance, equal-weight clusters, no regime",
        _CITE,
        kappa=0.0,
        gamma=0.0,
        lambda_turn=0.01,
        kappa_place="none",
        cluster_agg="equal",
        covariance="symmetric",
    ),
    "plain_nco_paper": _mode(
        "Paper plain NCO: symmetric covariance, intra-cluster weights, no regime",
        _CITE,
        engine="paper",
        kappa=0.0,
        gamma=0.0,
        lambda_turn=0.01,
        kappa_place="none",
        cluster_agg="intra",
        covariance="symmetric",
    ),
}

MODE_REGISTRY = ASYMSTICKYNCO_MODE_REGISTRY

SECTORS = MODE_REGISTRY["asym_sticky_nco"]["tickers"]["sectors"]
N_SECTORS = len(SECTORS)
RIDGE_EPS = 1e-6  # eq (4) spectral ridge epsilon
HMM_TOL = 1e-6
HMM_MAX_ITER = 100
# Paper-code HMM (the reproducing repository's hmmlearn settings).
# Seed 42, diagonal covariance, 60 iterations, absolute log-likelihood
# gain tolerance 1e-2. See docs/research/asymnco_implementation_diff.md.
HMM_PAPER_SEED = 42
HMM_PAPER_ITER = 60
HMM_PAPER_TOL = 1e-2
HMM_PAPER_MIN_COVAR = 1e-3
# SciPy 1.18.1 SLSQP defaults, written out so a later SciPy default
# change cannot move the paper-code path. eps is sqrt(machine epsilon).
_SLSQP_EPS = float(np.sqrt(np.finfo(np.float64).eps))
SLSQP_PAPER = {"maxiter": 100, "ftol": 1e-6, "eps": _SLSQP_EPS, "disp": False}
# Library engine: tighter than the 2026-11-08 ftol=1e-10, and serial.
SLSQP_LIBRARY = {"maxiter": 500, "ftol": 1e-12, "eps": _SLSQP_EPS, "disp": False}
# 8 decimal places kills the ~1e-9 SLSQP jitter without moving CAGR
# at the printed Table I precision. Applied to the paper-code path only.
PAPER_WEIGHT_DECIMALS = 8
DATA_START = "2018-07-01"  # one extra month so Aug 2018 returns exist
DATA_END = "2026-01-01"  # data through Dec 2025
# Pinned monthly panel (see _load_monthly): yfinance serves month-end
# closes that differ by ~1e-6 relative across fetches, and the NCO QPs
# below are sensitive to that noise (nearly-singular inter-cluster
# covariance, unregularized per the paper), so unpinned reruns move
# plain-NCO CAGR by ~0.6pp. The cache makes reruns bit-identical.
# It lives at data/asymstickynco_monthly.csv and is linked in
# data/ensure_cache.py to its builder data/pull_asymstickynco_inputs.py
# (rebuilds it from data/taa_prices.csv); _load_monthly() resolves it
# via ensure_cache(), which builds it once if missing and fails loudly
# if no builder is registered — never a silent degrade.
MONTHLY_CACHE = os.path.join(REPO, "data", "asymstickynco_monthly.csv")


def _pin_blas_threads(n=1):
    """Force every loaded BLAS/OpenMP runtime to ``n`` threads.

    OpenBLAS is built DYNAMIC_ARCH and the SLSQP objective evaluates
    ``w' Sigma w`` through GEMM. A different thread count, or a different
    CPU kernel, changes the reduction order. On this downside-covariance
    QP that ulp noise is enough to move MaxDD by about a point and CAGR
    by a few basis points (13.865% at the default thread pool versus
    13.880% at 1 thread, same code, same pinned panel, 2026-11-10).
    Repeat runs at a fixed thread count already matched. Pinning the
    pool inside the process makes the env-var thread count irrelevant.
    The library engine also avoids GEMM (see ``_dot`` / ``_jacobi_eig``).
    """
    n = int(n)
    os.environ["OMP_NUM_THREADS"] = str(n)
    os.environ["OPENBLAS_NUM_THREADS"] = str(n)
    os.environ["MKL_NUM_THREADS"] = str(n)
    os.environ["NUMEXPR_NUM_THREADS"] = str(n)
    os.environ["VECLIB_MAXIMUM_THREADS"] = str(n)
    os.environ["RAYON_NUM_THREADS"] = str(n)
    try:
        lines = open("/proc/self/maps", encoding="utf-8", errors="ignore").read().splitlines()
    except OSError:
        return
    seen = set()
    for line in lines:
        parts = line.split()
        if len(parts) < 6:
            continue
        path = parts[-1]
        if path in seen or not path.startswith("/"):
            continue
        low = path.lower()
        if "blas" not in low and "gomp" not in low and "mkl" not in low and "iomp" not in low:
            continue
        seen.add(path)
        try:
            dll = ctypes.CDLL(path)
        except OSError:
            continue
        for name in ("openblas_set_num_threads", "mkl_set_num_threads", "omp_set_num_threads"):
            fn = getattr(dll, name, None)
            if fn is None:
                continue
            fn.argtypes = [ctypes.c_int]
            fn.restype = None
            fn(n)


_pin_blas_threads(1)


def _dot(a, b):
    """Serial dot. CPython float add/mul is IEEE and does not contract FMA."""
    s = 0.0
    for i in range(len(a)):
        s += float(a[i]) * float(b[i])
    return s


def _matvec(a, x):
    n = len(x)
    out = np.empty(n)
    for i in range(n):
        s = 0.0
        row = a[i]
        for j in range(n):
            s += float(row[j]) * float(x[j])
        out[i] = s
    return out


def _quad(x, a):
    return _dot(x, _matvec(a, x))


def _sample_cov(x):
    """Sample covariance, rows are observations, ddof=1. Serial."""
    t, n = x.shape
    mean = [0.0] * n
    for i in range(t):
        for j in range(n):
            mean[j] += float(x[i, j])
    inv_t = 1.0 / t
    for j in range(n):
        mean[j] *= inv_t
    acc = [[0.0] * n for _ in range(n)]
    for i in range(t):
        d = [float(x[i, j]) - mean[j] for j in range(n)]
        for r in range(n):
            if d[r] == 0.0:
                continue
            for c in range(r, n):
                acc[r][c] += d[r] * d[c]
    denom = float(t - 1 if t > 1 else 1)
    out = np.zeros((n, n))
    for r in range(n):
        for c in range(r, n):
            v = acc[r][c] / denom
            out[r, c] = v
            out[c, r] = v
    return out


def _jacobi_eig(a, sweeps=80):
    """Eigenvalues of a symmetric matrix by classical Jacobi. Serial.

    Used only for the eq (4) ridge. Same sweeps and the same pivot rule
    on every machine, so the ridge decision does not depend on LAPACK.
    """
    n = a.shape[0]
    m = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            m[i][j] = 0.5 * (float(a[i, j]) + float(a[j, i]))
    for _ in range(sweeps):
        p = q = 0
        mx = 0.0
        for i in range(n):
            for j in range(i + 1, n):
                v = abs(m[i][j])
                if v > mx:
                    mx = v
                    p, q = i, j
        if mx < 1e-18:
            break
        app, aqq, apq = m[p][p], m[q][q], m[p][q]
        if apq == 0.0:
            continue
        tau = (aqq - app) / (2.0 * apq)
        if tau >= 0.0:
            tt = 1.0 / (tau + math.sqrt(1.0 + tau * tau))
        else:
            tt = -1.0 / (-tau + math.sqrt(1.0 + tau * tau))
        cc = 1.0 / math.sqrt(1.0 + tt * tt)
        ss = tt * cc
        for k in range(n):
            if k == p or k == q:
                continue
            mkp, mkq = m[k][p], m[k][q]
            m[k][p] = m[p][k] = cc * mkp - ss * mkq
            m[k][q] = m[q][k] = ss * mkp + cc * mkq
        m[p][p] = cc * cc * app - 2.0 * ss * cc * apq + ss * ss * aqq
        m[q][q] = ss * ss * app + 2.0 * ss * cc * apq + cc * cc * aqq
        m[p][q] = m[q][p] = 0.0
    return np.array([m[i][i] for i in range(n)])


def _solve_linear(cov, diff):
    """Serial Gaussian elimination. Raises LinAlgError on a zero pivot."""
    n = len(diff)
    a = [[float(cov[i, j]) for j in range(n)] for i in range(n)]
    b = [float(v) for v in diff]
    for k in range(n):
        piv = max(range(k, n), key=lambda i: abs(a[i][k]))
        if abs(a[piv][k]) < 1e-18:
            raise np.linalg.LinAlgError("singular covariance")
        if piv != k:
            a[k], a[piv] = a[piv], a[k]
            b[k], b[piv] = b[piv], b[k]
        for i in range(k + 1, n):
            f = a[i][k] / a[k][k]
            for j in range(k, n):
                a[i][j] -= f * a[k][j]
            b[i] -= f * b[k]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        s = b[i]
        for j in range(i + 1, n):
            s -= a[i][j] * x[j]
        x[i] = s / a[i][i]
    return x


def _slogdet_sym(cov):
    """Sign and log-abs-det via the same elimination, no LAPACK."""
    n = cov.shape[0]
    a = [[float(cov[i, j]) for j in range(n)] for i in range(n)]
    sign = 1.0
    logdet = 0.0
    for k in range(n):
        piv = max(range(k, n), key=lambda i: abs(a[i][k]))
        if abs(a[piv][k]) < 1e-18:
            return 0.0, -np.inf
        if piv != k:
            a[k], a[piv] = a[piv], a[k]
            sign = -sign
        diag = a[k][k]
        if diag < 0.0:
            sign = -sign
        logdet += math.log(abs(diag))
        for i in range(k + 1, n):
            f = a[i][k] / a[k][k]
            for j in range(k, n):
                a[i][j] -= f * a[k][j]
    return sign, logdet


def _snap_simplex(w, decimals=PAPER_WEIGHT_DECIMALS):
    """Round then renormalize. Identical inputs give identical books."""
    w = np.round(np.maximum(np.asarray(w, dtype=float), 0.0), decimals)
    s = float(w.sum())
    if s <= 0.0:
        return np.full(len(w), 1.0 / len(w))
    return w / s


# ---------------------------------------------------------------------------
# Data loading (yfinance; pinned monthly cache; labeled taa_prices fallback)
# ---------------------------------------------------------------------------
def _download_monthly():
    """Monthly closes for the 11 sector ETFs + SPY + ^VIX + ^IRX via
    yfinance (Adj Close), resampled to month-end. Falls back to the
    repo's shared data/taa_prices.csv cache (same Yahoo Finance data)
    if the download fails or comes back empty."""
    tickers = SECTORS + ["SPY", "^VIX", "^IRX"]
    px = None
    try:
        import yfinance as yf

        raw = yf.download(tickers, start=DATA_START, end=DATA_END, progress=False, auto_adjust=False)
        if raw is not None and len(raw) > 0:
            adj = raw["Adj Close"] if "Adj Close" in raw else raw["Close"]
            px = adj.tz_localize(None) if hasattr(adj.index, "tz_localize") else adj
    except Exception as exc:  # noqa: BLE001 - network failure -> labeled fallback
        print(f"  [asymstickynco] yfinance download failed ({exc}); using taa_prices.csv fallback.")
        px = None
    if px is None or len(px) == 0:
        cache = os.path.join(REPO, "data", "taa_prices.csv")
        df = pd.read_csv(cache, index_col=0, parse_dates=True, usecols=["Date"] + tickers)
        df.index = pd.to_datetime(df.index, errors="coerce")
        df = df[~df.index.isna()].sort_index()
        df.index = df.index.tz_localize(None)
        px = df.loc[DATA_START:DATA_END]
    m = px.resample("ME").last()
    m.index = m.index.tz_localize(None)
    # Drop any all-NaN trailing bin: the taa_prices.csv fallback slices
    # the daily frame to 2026-01-01 first, and that file carries a
    # 2026-01-01 calendar row, which leaves an empty Jan-2026 bin.
    m = m.dropna(how="all")
    return m


def _load_monthly():
    """Monthly closes -> (ret, vix_level, rf_monthly).

    Returns start Aug 2018 (89 months through Dec 2025). The monthly
    panel is PINNED to data/asymstickynco_monthly.csv, resolved via
    ensure_cache() (registered builder data/pull_asymstickynco_inputs.py
    rebuilds it from data/taa_prices.csv if missing). Set
    ASYMSTICKYNCO_REFRESH=1 to re-download from yfinance and rewrite
    the cache: yfinance month-end closes differ by ~1e-6 relative across
    fetches, and the NCO QPs are sensitive to that noise (see
    MONTHLY_CACHE note), so unpinned reruns are not reproducible.
    Monthly risk-free rates are ^IRX yield / 100 / 12, reindexed to
    the return months so tau_t is the SAME month's rf (paper eq 2).
    """
    if os.environ.get("ASYMSTICKYNCO_REFRESH") == "1":
        m = _download_monthly()
        os.makedirs(os.path.dirname(MONTHLY_CACHE), exist_ok=True)
        m.to_csv(MONTHLY_CACHE)
    else:
        cache_path = ensure_cache("asymstickynco_monthly.csv")
        if cache_path is None or not os.path.exists(cache_path):
            raise RuntimeError(
                "[asymstickynco] data/asymstickynco_monthly.csv is missing "
                "and could not be rebuilt. Rebuild it with "
                "python3 data/pull_asymstickynco_inputs.py (from "
                "data/taa_prices.csv) or set ASYMSTICKYNCO_REFRESH=1 to "
                "re-download from yfinance."
            )
        m = pd.read_csv(cache_path, index_col=0, parse_dates=True)
        m.index = pd.to_datetime(m.index)
    ret = m.pct_change(fill_method=None)
    # First return month is Aug 2018 (needs the Jul 2018 close).
    ret = ret.loc["2018-08-31":]
    vix_level = m["^VIX"]
    rf_monthly = m["^IRX"] / 100.0 / 12.0
    # Align rf to the RETURN months BY DATE: ret has 89 rows (Aug 2018-
    # Dec 2025) while rf_monthly has 90 (Jul 2018-Dec 2025), so the old
    # positional slices in run() paired each return month with the
    # PREVIOUS month's rf. Reindexing here makes every tau_t the SAME
    # month's rf, as the paper's eq (2) requires (tau_t alongside
    # R_{i,t}, "the prevailing risk-free rate"). _stats() already
    # reindexed by date, so only the semi-covariance target changes.
    rf_monthly = rf_monthly.reindex(ret.index)
    return ret, vix_level, rf_monthly


# ---------------------------------------------------------------------------
# Downside semi-covariance (eqs 2-4)
# ---------------------------------------------------------------------------
def downside_semi_cov(ret_win, rf_win):
    """Bawa-Lindenberg downside semi-covariance with spectral ridge (eq 4).

    ret_win: (T, N) monthly returns; rf_win: (T,) monthly risk-free rates
    (the target tau_t). Returns the PSD-regularized (N, N) matrix.
    """
    # Serial outer product. ``neg.T @ neg`` is a GEMM and was one of the
    # two places a thread-count change moved the book (the other is SLSQP).
    values = ret_win.to_numpy(dtype=float)
    tau = rf_win.to_numpy(dtype=float)
    t, n = values.shape
    sigma = np.zeros((n, n))
    for i in range(t):
        row = values[i]
        thr = float(tau[i])
        neg = [min(float(row[j]) - thr, 0.0) for j in range(n)]
        for r in range(n):
            if neg[r] == 0.0:
                continue
            for c in range(r, n):
                sigma[r, c] += neg[r] * neg[c]
    inv_t = 1.0 / t
    for r in range(n):
        for c in range(r, n):
            v = sigma[r, c] * inv_t
            sigma[r, c] = v
            sigma[c, r] = v
    lam_min = float(np.min(_jacobi_eig(sigma)))
    shift = max(0.0, RIDGE_EPS - lam_min)
    if shift:
        for i in range(n):
            sigma[i, i] += shift
    return sigma


def _distance_from_cov(sigma):
    """Downside semi-correlation distance d_ij = sqrt(0.5*(1-rho-_ij))."""
    d = np.sqrt(np.diag(sigma))
    rho = sigma / np.outer(d, d)
    rho = np.clip(rho, -1.0, 1.0)
    dist = np.sqrt(0.5 * (1.0 - rho))
    np.fill_diagonal(dist, 0.0)
    return dist


def _cluster_labels(dist, n_clusters):
    """Agglomerative Ward clustering on the condensed distance, K clusters."""
    condensed = squareform(dist, checks=False)
    z = linkage(condensed, method="ward")
    labels = fcluster(z, t=n_clusters, criterion="maxclust")
    return labels - 1  # 0-based cluster ids


# ---------------------------------------------------------------------------
# QP solver (SLSQP with auxiliary L1 variables — smooth reformulation)
# ---------------------------------------------------------------------------
def _solve_objective(sigma, mu, rf, quad_coef, gamma, lam_turn, w_prev):
    """Minimize quad_coef * w'Sigma w - gamma*(w'mu - rf) + lam*||w-w_prev||_1
    over the simplex (w >= 0, sum w = 1).

    quad_coef=0.5, gamma=1.2 -> Bull eq (9); quad_coef=1.0, gamma=0 ->
    Bear eq (10) / Plain NCO min-variance. The rf term is constant and is
    dropped. Variables z = [w (n), u (n)] with u >= |w - w_prev| elementwise.
    Falls back to equal weights if SLSQP fails.
    """
    n = len(w_prev)
    sigma = np.asarray(sigma, dtype=float)
    mu = np.zeros(n) if mu is None else np.asarray(mu, dtype=float)
    w_prev = np.asarray(w_prev, dtype=float)

    def obj(z):
        w, u = z[:n], z[n:]
        # Serial quadratic form. The BLAS gemv/gemm path is what made
        # default-thread and 1-thread SLSQP land in different books.
        return quad_coef * _quad(w, sigma) - gamma * _dot(w, mu) + lam_turn * float(np.sum(u))

    def grad(z):
        w = z[:n]
        g = np.empty(2 * n)
        g[:n] = 2.0 * quad_coef * _matvec(sigma, w) - gamma * mu
        g[n:] = lam_turn
        return g

    # u >= w - w_prev  and  u >= w_prev - w
    cons = [
        {"type": "eq", "fun": lambda z: z[:n].sum() - 1.0, "jac": lambda z: np.r_[np.ones(n), np.zeros(n)]},
        {
            "type": "ineq",
            "fun": lambda z: z[n:] - (z[:n] - w_prev),
            "jac": lambda z: np.c_[-np.eye(n), np.eye(n)],
        },
        {
            "type": "ineq",
            "fun": lambda z: z[n:] + (z[:n] - w_prev),
            "jac": lambda z: np.c_[np.eye(n), np.eye(n)],
        },
    ]
    z0 = np.r_[w_prev, np.zeros(n)]
    bounds = [(0.0, 1.0)] * n + [(0.0, 1.0)] * n
    res = minimize(
        obj,
        z0,
        jac=grad,
        bounds=bounds,
        constraints=cons,
        method="SLSQP",
        options=dict(SLSQP_LIBRARY),
        tol=SLSQP_LIBRARY["ftol"],
    )
    if not res.success:
        # One retry from equal weights before giving up.
        z0 = np.r_[np.full(n, 1.0 / n), np.abs(np.full(n, 1.0 / n) - w_prev)]
        res = minimize(
            obj,
            z0,
            jac=grad,
            bounds=bounds,
            constraints=cons,
            method="SLSQP",
            options=dict(SLSQP_LIBRARY),
            tol=SLSQP_LIBRARY["ftol"],
        )
    if not res.success:
        return np.full(n, 1.0 / n)
    w = np.clip(res.x[:n], 0.0, None)
    s = w.sum()
    return w / s if s > 0 else np.full(n, 1.0 / n)


# ---------------------------------------------------------------------------
# Sticky 2-state Gaussian HMM (numpy EM; hmmlearn is not installed)
# ---------------------------------------------------------------------------
def _forward_filter(pi, trans, means, covs, x):
    """Scaled forward filter; returns filtered probs (T, 2) and loglik."""
    t, d = x.shape
    alpha = np.zeros((t, 2))
    scale = np.zeros(t)
    for k in range(2):
        alpha[0, k] = pi[k] * _gauss_pdf(x[0], means[k], covs[k])
    scale[0] = alpha[0].sum()
    if scale[0] <= 0:
        return np.full((t, 2), 0.5), -np.inf
    alpha[0] /= scale[0]
    for i in range(1, t):
        for k in range(2):
            pred = alpha[i - 1] @ trans[:, k]
            alpha[i, k] = pred * _gauss_pdf(x[i], means[k], covs[k])
        scale[i] = alpha[i].sum()
        if scale[i] <= 0:
            alpha[i] = alpha[i - 1]
            scale[i] = 1.0
        else:
            alpha[i] /= scale[i]
    return alpha, float(np.log(scale).sum())


def _gauss_pdf(x, mean, cov):
    d = len(mean)
    try:
        sign, logdet = _slogdet_sym(cov)
        if sign <= 0 or not np.isfinite(logdet):
            return 1e-300
        diff = [float(x[i]) - float(mean[i]) for i in range(d)]
        solved = _solve_linear(cov, diff)
        maha = 0.0
        for i in range(d):
            maha += diff[i] * solved[i]
        return float(np.exp(-0.5 * (maha + logdet + d * np.log(2 * np.pi))))
    except np.linalg.LinAlgError:
        return 1e-300


def _fit_hmm_2state(x, kappa=0.30, place="inside"):
    """Sticky 2-state Gaussian HMM EM (ASSUMPTION A2).

    Deterministic initialization: split observations by the SPY-return
    median — above-median months initialize Bull (state 0), below-median
    Bear (state 1); transition matrix [[0.9, 0.1], [0.1, 0.9]]; pi from
    the empirical state share; scaled tolerance HMM_TOL=1e-6
    (converged when |ll - prev_ll| < HMM_TOL * (|prev_ll| + 1.0)),
    max 100 iterations. hmmlearn is
    not installed, so the EM (forward-backward) is implemented in numpy.

    STICKY FITTING: the sticky prior enters the Baum-Welch fitting
    itself — the E-step (forward-backward) runs under the sticky-adjusted
    transition matrix A~ from eq (7), and the M-step updates the base A
    from the resulting expected counts. This is the paper's "constrained
    Baum-Welch" (Sec. II-B: the baseline flaw is "unconstrained
    Baum-Welch EM"). A post-fit-only eq (7) transform was tested and
    REJECTED: with transient MLE states (fitted a_Bear,Bear ~ 0.2-0.4)
    the filtered posterior is ~0 or ~1 every month and the regime flips
    28 times in 65 months. The sticky EM converges to persistent states
    and, with the one-step-ahead posterior below, gives exactly the
    paper's 4 switches. Returns (pi, trans, means, covs) with the Bull
    state (higher fitted mean SPY return) as state 0; the caller applies
    eq (7) once more for the final filter.
    """
    # ``inside``: E-step runs under the eq (7) matrix (historical reading).
    # ``after``: EM sees the raw transition; the caller applies eq (7) once
    # to the fitted matrix. ``none``: no sticky map at all.
    fit_kappa = float(kappa) if place == "inside" else 0.0
    t, d = x.shape
    spy = x[:, 0]
    bull_mask = spy >= np.median(spy)
    if bull_mask.all() or (~bull_mask).all():
        bull_mask = spy >= spy.mean()
    pi = np.array([bull_mask.mean(), 1.0 - bull_mask.mean()])
    trans = np.array([[0.9, 0.1], [0.1, 0.9]])
    means = np.zeros((2, d))
    covs = np.zeros((2, d, d))
    for k, mask in enumerate([bull_mask, ~bull_mask]):
        means[k] = x[mask].mean(axis=0)
        c = _sample_cov(x[mask]) if int(mask.sum()) > 1 else np.eye(d)
        covs[k] = np.atleast_2d(c) + 1e-6 * np.eye(d)
    prev_ll = -np.inf
    for _ in range(HMM_MAX_ITER):
        trans_s = _sticky_transition(trans, fit_kappa)
        alpha, ll = _forward_filter(pi, trans_s, means, covs, x)
        if not np.isfinite(ll):
            break
        # Backward pass (scaled).
        beta = np.zeros((t, 2))
        beta[-1] = 1.0
        for i in range(t - 2, -1, -1):
            for j in range(2):
                emit = np.array([_gauss_pdf(x[i + 1], means[k], covs[k]) for k in range(2)])
                beta[i, j] = np.sum(trans_s[j, :] * emit * beta[i + 1, :])
            s = beta[i].sum()
            beta[i] /= s if s > 0 else 1.0
        gamma = alpha * beta
        gamma /= gamma.sum(axis=1, keepdims=True).clip(min=1e-300)
        # M-step (expected counts under the sticky E-step).
        pi = gamma[0].copy()
        xi_sum = np.zeros((2, 2))
        for i in range(t - 1):
            emit = np.array([_gauss_pdf(x[i + 1], means[k], covs[k]) for k in range(2)])
            xi = trans_s * np.outer(alpha[i], emit * beta[i + 1])
            xi /= xi.sum().clip(min=1e-300)
            xi_sum += xi
        trans = xi_sum / xi_sum.sum(axis=1, keepdims=True).clip(min=1e-300)
        for k in range(2):
            gk = gamma[:, k]
            denom = gk.sum()
            if denom < 1e-8:  # empty state: keep previous params
                continue
            means[k] = (gk[:, None] * x).sum(axis=0) / denom
            diff = x - means[k]
            covs[k] = (diff * gk[:, None]).T @ diff / denom + 1e-6 * np.eye(d)
        if abs(ll - prev_ll) < HMM_TOL * (abs(prev_ll) + 1.0):
            prev_ll = ll
            break
        prev_ll = ll
    # Label state 0 = Bull (higher fitted mean SPY return).
    if means[1, 0] > means[0, 0]:
        order = [1, 0]
        pi = pi[order]
        trans = trans[np.ix_(order, order)]
        means = means[order]
        covs = covs[order]
    return pi, trans, means, covs


def _sticky_transition(trans, kappa):
    """Eq (7): a~_jj = (a_jj + kappa)/(1+kappa), a~_jk = a_jk/(1+kappa)."""
    out = trans.copy()
    out[0, 0] = (trans[0, 0] + kappa) / (1.0 + kappa)
    out[0, 1] = trans[0, 1] / (1.0 + kappa)
    out[1, 1] = (trans[1, 1] + kappa) / (1.0 + kappa)
    out[1, 0] = trans[1, 0] / (1.0 + kappa)
    return out


# ---------------------------------------------------------------------------
# Two-stage NCO for one rebalance
# ---------------------------------------------------------------------------
def _nco_weights(ret_win, rf_win, regime, cfg, w_prev):
    """One monthly rebalance: cluster, intra-cluster optimize, inter-cluster
    optimize, combine. Returns the (N,) final weight vector.

    regime: "Bull"/"Bear" (ignored for plain_nco — min-variance always).
    cfg: mode config. w_prev: previous decision weights (N,).
    """
    sectors = cfg["tickers"]["sectors"]
    n = len(sectors)
    lam = cfg["lambda_turn"]
    if cfg.get("gamma", 0.0) and regime == "Bull":
        quad_coef, gamma = 0.5, cfg["gamma"]
    else:
        quad_coef, gamma = 1.0, 0.0
    cov_kind = cfg.get("covariance")
    if cov_kind is None:
        cov_kind = "symmetric" if cfg["gamma"] == 0.0 else "downside"
    symmetric = cov_kind == "symmetric"
    if symmetric:
        sigma = _sample_cov(ret_win[sectors].to_numpy(dtype=float))
    else:
        sigma = downside_semi_cov(ret_win[sectors], rf_win)
    mu = ret_win[sectors].mean(axis=0).to_numpy()  # ASSUMPTION A3
    labels = _cluster_labels(_distance_from_cov(sigma), cfg["n_clusters"])
    rf_last = float(rf_win.iloc[-1])

    # (a) Intra-cluster optimization per cluster.
    w_intra = np.zeros((n, cfg["n_clusters"]))
    for k in range(cfg["n_clusters"]):
        idx = np.where(labels == k)[0]
        if len(idx) == 0:
            continue
        sig_k = sigma[np.ix_(idx, idx)]
        mu_k = mu[idx]
        prev_k = w_prev[idx]
        prev_k = prev_k / prev_k.sum() if prev_k.sum() > 0 else np.full(len(idx), 1.0 / len(idx))
        w_intra[idx, k] = _solve_objective(sig_k, mu_k, rf_last, quad_coef, gamma, lam, prev_k)

    # (b) Cluster-return series over the window; inter-cluster optimization
    #     (same regime objective, NO turnover penalty). The cluster returns
    #     are the EQUAL-WEIGHTED mean of member monthly returns (revised
    #     ASSUMPTION A4 — see docstring): the paper says "aggregate cluster
    #     returns" without specifying the aggregation, and equal-weighting
    #     is what reproduces the paper's Plain NCO benchmark (10.65%/0.58;
    #     intra-optimal-weighted cluster returns give 8.0%/0.42 instead).
    # Equal-weight is assumption A4 of the original sandbox reading.
    # Intra-cluster is Lopez de Prado's NCO and the paper's reproducing
    # code (cluster return = member returns times the intra book).
    agg = cfg.get("cluster_agg", "equal")
    if agg == "intra":
        cl_w = w_intra
    else:
        cl_w = np.zeros((n, cfg["n_clusters"]))
        for k in range(cfg["n_clusters"]):
            idx = np.where(labels == k)[0]
            if len(idx) == 0:
                continue
            cl_w[idx, k] = 1.0 / len(idx)
    member = ret_win[sectors].to_numpy(dtype=float)
    cl_ret = np.zeros((member.shape[0], cfg["n_clusters"]))
    for t in range(member.shape[0]):
        for k in range(cfg["n_clusters"]):
            cl_ret[t, k] = _dot(member[t], cl_w[:, k])
    cl_ret_df = pd.DataFrame(cl_ret, index=ret_win.index)
    if symmetric:
        sig_cl = _sample_cov(cl_ret)
    else:
        sig_cl = downside_semi_cov(cl_ret_df, rf_win)
    mu_cl = cl_ret.mean(axis=0)
    w_inter = _solve_objective(
        sig_cl, mu_cl, rf_last, quad_coef, gamma, 0.0, np.full(cfg["n_clusters"], 1.0 / cfg["n_clusters"])
    )

    # (c) Final weights = intra (x) inter, renormalized to the simplex.
    w = np.zeros(n)
    for i in range(n):
        s = 0.0
        for k in range(cfg["n_clusters"]):
            s += float(w_intra[i, k]) * float(w_inter[k])
        w[i] = s if s > 0.0 else 0.0
    total = float(w.sum())
    return w / total if total > 0.0 else np.full(n, 1.0 / n)


# ---------------------------------------------------------------------------
# Paper-code engine
# ---------------------------------------------------------------------------
# This is the walk-forward in the paper's own repository
# (github.com/obo-cloud/sp500-asymmetric-nco, src/asymmetric_nco.py and
# src/run_backtest_robust.py), which is the code the PDF cites under
# "Data and Code Availability". It is a different engine from the
# library reading above: diagonal hmmlearn HMM with seed 42, eq (7)
# applied after EM, filtered posterior, intra-cluster NCO weights,
# the author's ridge (eigenvalue < 1e-8), and SLSQP on the raw L1.
# The one deliberate deviation is the risk-free target: the script uses
# the holding month's ^IRX, which is not known at the decision close.
# This engine uses the decision month's ^IRX. On the author's file that
# changes CAGR by 0.07bp and does not change MaxDD or the switch count.


def _paper_downside(returns_matrix, target):
    """Author ridge, not eq (4). ``target`` is a scalar monthly rf."""
    t, k = returns_matrix.shape
    short = np.minimum(returns_matrix - target, 0.0)
    semicov = (short.T @ short) / max(t, 1)
    semicov = 0.5 * (semicov + semicov.T)
    min_eig = float(np.min(np.linalg.eigvalsh(semicov)))
    if min_eig < 1e-8:
        semicov = semicov + (abs(min_eig) + RIDGE_EPS) * np.eye(k)
    return semicov


def _paper_optimize(mu, cov, obj_type, rf, w_prev, lam, gamma):
    """Author SLSQP. No analytic gradient. No equal-weight fallback.

    A failed solve raises (§8.6). Weights are snapped to 8 decimals so
    the ~1e-9 SLSQP jitter cannot change the next month's start point.
    """
    k = int(cov.shape[0])
    if w_prev is None:
        w0 = np.full(k, 1.0 / k)
    else:
        w0 = np.asarray(w_prev, dtype=float).copy()
    bounds = [(0.0, 1.0) for _ in range(k)]
    constraints = [{"type": "eq", "fun": lambda w: float(np.sum(w)) - 1.0}]

    def obj_func(w):
        var = float(w @ cov @ w)
        if obj_type == "max_sortino":
            cost = 0.5 * var - gamma * (float(w @ mu) - rf)
        else:
            cost = var
        if w_prev is not None and lam > 0.0:
            cost += lam * float(np.sum(np.abs(w - w_prev)))
        return cost

    res = minimize(obj_func, w0, method="SLSQP", bounds=bounds, constraints=constraints, options=dict(SLSQP_PAPER))
    if not res.success or res.x is None or not np.isfinite(res.x).all():
        raise RuntimeError(f"paper-code SLSQP failed ({obj_type}, n={k}): {res.message}")
    return _snap_simplex(res.x)


def _paper_nco(ret_vals, downside, obj, rf, w_prev, lam, agg, gamma, n_clusters=3):
    k = ret_vals.shape[1]
    if downside:
        cov = _paper_downside(ret_vals, rf)
        diag = np.sqrt(np.diag(cov))
        outer = np.outer(diag, diag)
        outer = np.where(outer == 0.0, 1e-12, outer)
        corr = np.clip(cov / outer, -1.0, 1.0)
    else:
        cov = np.cov(ret_vals, rowvar=False)
        corr = np.corrcoef(ret_vals, rowvar=False)
    dist = np.sqrt(0.5 * np.maximum(1.0 - corr, 0.0))
    np.fill_diagonal(dist, 0.0)
    condensed = squareform(dist, checks=False)
    labels = fcluster(linkage(condensed, method="ward"), t=n_clusters, criterion="maxclust")
    clusters = np.unique(labels)
    w_intra = np.zeros(k)
    for c in clusters:
        idx = np.where(labels == c)[0]
        prev_c = None if w_prev is None else w_prev[idx]
        w_intra[idx] = _paper_optimize(
            ret_vals[:, idx].mean(axis=0), cov[np.ix_(idx, idx)], obj, rf, prev_c, lam, gamma
        )
    pieces = []
    for c in clusters:
        idx = np.where(labels == c)[0]
        if agg == "equal":
            pieces.append(ret_vals[:, idx].mean(axis=1))
        else:
            pieces.append(ret_vals[:, idx] @ w_intra[idx])
    cret = np.column_stack(pieces)
    if downside:
        cov_i = _paper_downside(cret, rf)
    else:
        cov_i = np.cov(cret, rowvar=False)
    w_inter = _paper_optimize(cret.mean(axis=0), cov_i, obj, rf, None, 0.0, gamma)
    w = np.zeros(k)
    for i, c in enumerate(clusters):
        idx = np.where(labels == c)[0]
        w[idx] = w_intra[idx] * float(w_inter[i])
    return _snap_simplex(w)


def _paper_p_bull(x, kappa):
    """Diagonal Gaussian HMM, sticky map after EM, filtered bull probability.

    hmmlearn's non-monotonic log-likelihood warning is the same message
    the author's script hides by redirecting stderr. The fit still
    returns; a real failure still raises.
    """
    from hmmlearn.hmm import GaussianHMM

    log = logging.getLogger("hmmlearn")
    prev = log.level
    log.setLevel(logging.ERROR)
    # hmmlearn 0.3.3 sets ndarray.shape, which NumPy 2.5 warns about.
    # The warning is in that package, not in the fit result.
    try:
        with warnings.catch_warnings():
            warnings.filterwarnings(
                "ignore",
                message="Setting the shape on a NumPy array",
                category=DeprecationWarning,
            )
            model = GaussianHMM(
                n_components=2,
                covariance_type="diag",
                n_iter=HMM_PAPER_ITER,
                tol=HMM_PAPER_TOL,
                min_covar=HMM_PAPER_MIN_COVAR,
                random_state=HMM_PAPER_SEED,
                init_params="stmc",
                params="stmc",
            )
            model.fit(x)
            means = np.array(model.means_, dtype=float, copy=True)
            trans = np.array(model.transmat_, dtype=float, copy=True)
            for i in range(2):
                trans[i, i] += kappa
                trans[i, :] /= trans[i].sum()
            model.transmat_ = trans
            bull = int(np.argmax(means[:, 0]))
            posterior = model.predict_proba(x)[-1]
    finally:
        log.setLevel(prev)
    return float(posterior[bull])


def _paper_walk(sector_ret, spy_ret, vix_level, rf_monthly, cfg):
    """Decision-date weights for the paper-code engine. No lookahead."""
    _pin_blas_threads(1)
    sectors = list(cfg["tickers"]["sectors"])
    lookback = int(cfg["lookback"])
    df = sector_ret[sectors].astype(float)
    rf = rf_monthly.reindex(df.index).astype(float)
    spy = spy_ret.reindex(df.index).astype(float)
    vix = vix_level.reindex(df.index).astype(float)
    vix_sd = vix.expanding(min_periods=12).std().replace(0.0, 1e-6)
    vix_z = ((vix - vix.expanding(min_periods=12).mean()) / vix_sd).fillna(0.0)
    downside = cfg.get("covariance", "downside") != "symmetric"
    use_hmm = downside and cfg.get("kappa_place", "after") != "none"
    lam = float(cfg["lambda_turn"])
    gamma = float(cfg["gamma"])
    kappa = float(cfg["kappa"])
    delta = float(cfg["delta"])
    agg = cfg.get("cluster_agg", "intra")
    prev = np.full(len(sectors), 1.0 / len(sectors))
    state = 1
    switches = 0
    weights_rows = []
    regime_rows = []
    port_rows = []
    for i in range(lookback, len(df)):
        window = df.iloc[i - lookback : i].to_numpy(dtype=float)
        curr_rf = float(rf.iloc[i - 1])
        if use_hmm:
            hist = np.column_stack([spy.iloc[:i].to_numpy(dtype=float), vix_z.iloc[:i].to_numpy(dtype=float)])
            p_bull = _paper_p_bull(hist, kappa)
            if state == 1 and (1.0 - p_bull) >= delta:
                new_state = 0
            elif state == 0 and p_bull >= delta:
                new_state = 1
            else:
                new_state = state
            if new_state != state:
                switches += 1
            state = new_state
        bull = state == 1
        obj = "max_sortino" if downside and bull and gamma > 0.0 else "min_variance"
        w = _paper_nco(window, downside, obj, curr_rf, prev, lam, agg, gamma, cfg["n_clusters"])
        dec = df.index[i - 1]
        hold = df.index[i]
        weights_rows.append(pd.Series(w, index=sectors, name=dec))
        regime_rows.append(pd.Series({"regime": "Bull" if bull else "Bear"}, name=dec))
        port_rows.append(pd.Series({"ret": _dot(w, df.iloc[i].to_numpy(dtype=float))}, name=hold))
        prev = w
    weights = pd.DataFrame(weights_rows)
    regimes = pd.DataFrame(regime_rows)["regime"]
    port_ret = pd.DataFrame(port_rows)["ret"]
    return weights, regimes, port_ret, switches


# ---------------------------------------------------------------------------
# Algo
# ---------------------------------------------------------------------------
class AsymStickyNCO(Algo):
    """Supriadi (2026) Asymmetric Sticky NCO sector rotation.

    Monthly walk-forward per Algorithm 1. See module docstring for the
    full spec and the labeled assumptions A1-A5.
    """

    SELF_LOADING = True

    def __init__(self, mode="asym_sticky_nco", config=None, **kwargs):
        super().__init__(min_history_months=24, **kwargs)
        self.mode = mode.lower()
        if self.mode not in ASYMSTICKYNCO_MODE_REGISTRY:
            raise ValueError(f"Unknown AsymStickyNCO mode: {mode}")
        # Deep-copy the registry config so per-instance mutation can never
        # alias the shared registry (#193/#194).
        self.config = copy.deepcopy(config if config is not None else ASYMSTICKYNCO_MODE_REGISTRY[self.mode])

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "AsymStickyNCO":
        key = mode.lower()
        if key not in ASYMSTICKYNCO_MODE_REGISTRY:
            raise ValueError(f"Unknown AsymStickyNCO mode: {mode}")
        kwargs.pop("mode", None)
        # Copy the registry config (including the nested tickers dict) so
        # the instance never aliases the shared registry (#193/#194).
        cfg = ASYMSTICKYNCO_MODE_REGISTRY[key].copy()
        cfg["tickers"] = dict(cfg["tickers"])
        return AsymStickyNCO(mode=key, config=cfg, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> AlgoResult:
        _pin_blas_threads(1)
        cfg = self.config
        sectors = cfg["tickers"]["sectors"]
        lookback = cfg["lookback"]
        ret, vix_level, rf_monthly = _load_monthly()
        spy_ret = ret["SPY"]
        if cfg.get("engine") == "paper":
            weights, regimes, port_ret, n_switches = _paper_walk(ret, spy_ret, vix_level, rf_monthly, cfg)
            return self._pack(weights, regimes, port_ret, n_switches)
        # HMM features x_t = [SPY monthly return, z-scored VIX level]
        # (ASSUMPTION A1: z-score over the expanding window, recomputed at
        # each rebalance from data through t-1 only — no lookahead).
        feats = pd.DataFrame({"spy": spy_ret, "vix": vix_level}, index=ret.index)

        w_prev = np.full(N_SECTORS, 1.0 / N_SECTORS)  # w_0 = 1/N (Alg. 1)
        regime_prev = "Bull"  # S_0 = Bull (Alg. 1)
        n_switches = 0
        weights_rows = []
        regime_rows = []
        port_rows = []
        # OOS months: first return month with a full 24m window behind it.
        for i in range(lookback, len(ret)):
            t = ret.index[i]  # return month the weights apply to
            dec = ret.index[i - 1]  # decision month-end (t-1)
            ret_win = ret.iloc[i - lookback : i]
            rf_win = rf_monthly.iloc[i - lookback : i]
            regime = regime_prev
            if cfg.get("kappa_place", "inside") != "none":
                hist = feats.iloc[:i].copy()
                z = (hist["vix"] - hist["vix"].mean()) / hist["vix"].std()
                x = np.column_stack([hist["spy"].to_numpy(), z.to_numpy()])
                place = cfg.get("kappa_place", "inside")
                pi, trans, means, covs = _fit_hmm_2state(x, kappa=cfg["kappa"], place=place)
                k_filter = 0.0 if place == "none" else cfg["kappa"]
                trans_s = _sticky_transition(trans, k_filter)
                alpha, _ = _forward_filter(pi, trans_s, means, covs, x)
                # One-step is Algorithm 1 step 5 written as a prediction.
                # Filtered is eq (8) at the decision month, which is what
                # the reproducing code stores in predict_proba()[-1].
                if cfg.get("posterior", "onestep") == "filtered":
                    p_bull = float(alpha[-1, 0])
                else:
                    p_bull = float(_dot(alpha[-1], trans_s[:, 0]))
                delta = cfg["delta"]
                if regime_prev == "Bull" and (1.0 - p_bull) >= delta:
                    regime = "Bear"
                elif regime_prev == "Bear" and p_bull >= delta:
                    regime = "Bull"
                else:
                    regime = regime_prev
                if regime != regime_prev:
                    n_switches += 1
            w = _nco_weights(ret_win, rf_win, regime, cfg, w_prev)
            weights_rows.append(pd.Series(w, index=sectors, name=dec))
            regime_rows.append(pd.Series({"regime": regime}, name=dec))
            port_rows.append(pd.Series({"ret": _dot(w, ret.iloc[i][sectors].to_numpy(dtype=float))}, name=t))
            w_prev = w
            regime_prev = regime

        weights = pd.DataFrame(weights_rows)
        regimes = pd.DataFrame(regime_rows)["regime"]
        port_ret = pd.DataFrame(port_rows)["ret"]
        return self._pack(weights, regimes, port_ret, n_switches)

    def _pack(self, weights, regimes, port_ret, n_switches):
        equity = (1.0 + port_ret).cumprod()

        # RUNNER ENCODING (trinitypub / etfrot precedent): the runner
        # recomputes returns from B/X with no cost term, so run() returns a
        # synthetic single-column B/X (B = 1.0 on the mode column, X = 1 +
        # net monthly return). A leading flat row at the last pre-OOS
        # month-end (Jul 2020) makes AlgoResult's B.shift(1) reproduce the
        # standalone equity exactly (first-row return is 0: no position
        # held yet). The real per-name decision-date-aligned weights are in
        # res.decision_weights; regimes in res.regimes. 0 bps costs, so gross = net.
        col = self.mode.upper()
        first_dec = weights.index[0]
        x_idx = pd.Index([first_dec]).append(port_ret.index)
        x_vals = np.r_[1.0, (1.0 + port_ret).to_numpy()]
        X_r = pd.DataFrame({col: x_vals}, index=x_idx)
        B_r = pd.DataFrame(1.0, index=x_idx, columns=[col])
        res = AlgoResult(X_r, B_r, initial_wealth=1.0)
        res.decision_weights = weights
        res.regimes = regimes
        res.port_ret = port_ret
        res.n_switches = n_switches
        res.equity_curve = equity
        self._last_result = res
        return res


__all__ = ["AsymStickyNCO", "ASYMSTICKYNCO_MODE_REGISTRY", "MODE_REGISTRY"]


# ---------------------------------------------------------------------------
# Smoke test
# ---------------------------------------------------------------------------
def _stats(port_ret, rf_monthly):
    """Paper definitions (Sec. III-B): Sharpe on monthly excess over ^IRX;
    Sortino with MAR 0; Calmar = CAGR/|MaxDD|; turnover = mean ||w_t-w_{t-1}||_1."""
    n = len(port_ret)
    eq = (1.0 + port_ret).cumprod()
    cagr = float(eq.iloc[-1] ** (12.0 / n) - 1.0)
    rf = rf_monthly.reindex(port_ret.index)
    exc = port_ret - rf
    vol = float(port_ret.std() * np.sqrt(12.0))
    sharpe = float(exc.mean() / exc.std() * np.sqrt(12.0)) if exc.std() > 0 else 0.0
    dd = np.minimum(port_ret.to_numpy(), 0.0)
    downside_vol = float(np.sqrt((dd**2).mean()) * np.sqrt(12.0))
    sortino = float(exc.mean() * 12.0 / downside_vol) if downside_vol > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    calmar = cagr / abs(maxdd) if maxdd < 0 else float("nan")
    return {
        "n": n,
        "cagr": cagr,
        "vol": vol,
        "sharpe": sharpe,
        "sortino": sortino,
        "maxdd": maxdd,
        "calmar": calmar,
        "total": float(eq.iloc[-1] - 1.0),
        "final": float(eq.iloc[-1]),
    }


if __name__ == "__main__":
    PUBLISHED = {
        "asym_sticky_nco": {
            "cagr": 0.1341,
            "vol": 0.1771,
            "sharpe": 0.63,
            "sortino": 1.07,
            "maxdd": -0.1422,
            "calmar": 0.94,
            "total": 0.9774,
            "turnover": 0.3048,
            "switches": 4,
        },
        "plain_nco": {
            "cagr": 0.1065,
            "vol": 0.1403,
            "sharpe": 0.58,
            "sortino": 0.97,
            "maxdd": -0.1448,
            "calmar": 0.74,
            "total": 0.7299,
            "turnover": 0.2699,
            "switches": 0,
        },
    }
    SPY_PUBLISHED = {"cagr": 0.1636, "sharpe": 0.86, "maxdd": -0.2393}

    _, _, rf_m = _load_monthly()
    print("Supriadi (2026) Asym-Sticky-NCO — smoke test (65 OOS months, Aug 2020-Dec 2025, 0 bps)")
    print("Sharpe below is excess / excess-vol. Table I uses excess / total-vol.")
    for _mode in ASYMSTICKYNCO_MODE_REGISTRY:
        _algo = AsymStickyNCO.from_registry(_mode)
        _res = _algo.run()
        _st = _stats(_res.port_ret, rf_m)
        _w = _res.decision_weights
        _w0 = pd.Series(1.0 / N_SECTORS, index=_w.columns)
        _diffs = _w.diff().fillna(0.0)
        _diffs.iloc[0] = _w.iloc[0] - _w0
        _to65 = float(_diffs.abs().sum(axis=1).mean())
        _to64 = float(_w.diff().abs().sum(axis=1).mean())
        _pub_key = _mode if _mode in PUBLISHED else ("plain_nco" if _algo.config["gamma"] == 0.0 else "asym_sticky_nco")
        _pub = PUBLISHED[_pub_key]
        _w0d = _res.port_ret.index[0].date()
        _w1d = _res.port_ret.index[-1].date()
        print(f"\n{_mode}  window {_w0d} -> {_w1d} (n={_st['n']}m)")
        print(
            f"  ours     : CAGR={_st['cagr']:6.2%} Vol={_st['vol']:5.2%} Sharpe={_st['sharpe']:5.2f} "
            f"Sortino={_st['sortino']:5.2f} MaxDD={_st['maxdd']:7.2%} Calmar={_st['calmar']:4.2f} "
            f"Total={_st['total']:6.2%}"
        )
        print(
            f"  published: CAGR={_pub['cagr']:6.2%} Vol={_pub['vol']:5.2%} Sharpe={_pub['sharpe']:5.2f} "
            f"Sortino={_pub['sortino']:5.2f} MaxDD={_pub['maxdd']:7.2%} Calmar={_pub['calmar']:4.2f} "
            f"Total={_pub['total']:6.2%}"
        )
        print(
            f"  turnover : ours(65-term, vs w0=1/N)={_to65:5.2%}  ours(64-term, consecutive)={_to64:5.2%}  "
            f"published={_pub['turnover']:5.2%}"
        )
        print(f"  switches : ours={_res.n_switches}  published={_pub['switches']}")
        print(
            f"  equity check: AlgoResult final={_res.equity.iloc[-1]:.4f} vs standalone={_st['final']:.4f} (must match)"
        )
        print(f"  regimes: {_res.regimes.value_counts().to_dict()}")
    # SPY anchor over the same window.
    _ret, _, _ = _load_monthly()
    _spy = _ret["SPY"].loc["2020-08-31":"2025-12-31"]
    _ss = _stats(_spy, rf_m)
    print(
        f"\nSPY anchor: CAGR={_ss['cagr']:6.2%} Sharpe={_ss['sharpe']:5.2f} MaxDD={_ss['maxdd']:7.2%} "
        f"| published 16.36%/0.86/-23.93%"
    )
    print("Note: Sharpe is excess over monthly ^IRX; Sortino uses MAR 0.")
