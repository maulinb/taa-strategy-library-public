#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Source: Maria-Pia Victoria-Feser, "Robust Portfolio Selection",
    August 17, 2000 (research performed at the London School of
    Economics, 1994-1996). SSRN Electronic Journal, DOI
    10.2139/SSRN.1763322; abstract page
    https://papers.ssrn.com/sol3/papers.cfm?abstract_id=1763322
    (26 pages posted Feb 19, 2011). PDF saved from the author's own
    open-access copy at the University of Geneva archive
    (https://archive-ouverte.unige.ch/unige:5855) to
    docs/literature/victoria-feser-2000-robust-portfolio-selection.pdf
    (521,673 bytes, 26 pages incl. archive cover; 17 numbered pages
    + references). SSRN direct download 403s; no payment was made
    anywhere (the Academia $1 PDF Pack upsell was declined).
  - Status: LABELED RECONSTRUCTION with structural validation only.
    The paper's numbers are NOT reproducible from the paper alone:
    its application uses proprietary TASS CTA data (7 commodity
    trading advisors, Jan 1985-Oct 1994) that is not available, and
    its simulation reports frontiers/weight distributions as figures,
    not tables. Nothing below is presented as a verified replication
    of the paper's TASS figures.
  - What we implemented (paper-faithful core):
      * The Markowitz problem exactly as the paper's eqs (1)-(5):
        maximise R(p) - lambda * S(p), R(p) = mu'p, S(p) = p'Sigma p,
        subject to p >= 0 (long-only) and e'p = 1. lambda traces the
        efficient frontier in the paper; here lambda is fixed per mode.
      * The robust estimator exactly as the paper's eqs (50)-(52):
        from an MVE centre/scale (mu_MVE, Sigma_MVE), weights
        w_t = 1 if (y_t - mu_MVE)' Sigma_MVE^-1 (y_t - mu_MVE)
        <= chi2_{N,0.975} else 0; then mu~ = sum(w_t y_t)/sum(w_t)
        and Sigma~ = sum(w_t (y_t - mu~)(y_t - mu~)')/(sum(w_t) - 1).
        The robust optimizer plugs (mu~, Sigma~) into eqs (1)-(5).
      * The paper's simulation design (Section 2, eqs 9-11): 40 sets
        of 120 observations from a 7-variate normal with
        mu = [3.25, 5.46, 2.27, 6.45, 7.02, 4.44, 6.11] (% monthly),
        sigma = [0.967, 1.435, 0.133, 1.961, 2.001, 1.172, 1.731]
        (% monthly), and the paper's correlation matrix (eq 11); half
        the sets contaminated by multiplying, per series, 1% of
        returns chosen at random by 10. The paper then compares the
        classical (MLE) and robust optimizers at a fixed 6% expected
        return: frontier position, portfolio risk, and the weight
        vectors. We reproduce that comparison numerically in
        _paper_simulation() (see WHERE TO FIND RESULTS).
  - Deviations (labeled, material):
      D1 Universe: the paper's 7 TASS CTAs are not available. We use
         7 liquid ETFs (SPY/EFA/EEM/TLT/GLD/VNQ/DBC) + BIL as the
         risk-free rate only. The strategy is always fully invested
         (weights sum to 1, no cash sleeve) exactly as the paper's
         problem states; BIL never receives weight.
      D2 Initial robust estimator: the paper's MVE comes from the
         S-PLUS routine of its day. No MVE implementation exists in
         this stack, so the initial centre/scale is sklearn's
         MinCovDet (FastMCD, Rousseeuw & Van Driessen 1999) — the
         modern successor to MVE with the same 50% breakdown point
         and the same affine equivariance. The paper's own
         reweighting step (eqs 50-52) is then applied on top, with
         the paper's chi2_{N,0.975} cutoff. (MinCovDet already
         reweights internally at the same cutoff, so the second
         reweighting pass is near-idempotent; the operative
         difference from the paper is MCD-instead-of-MVE as the
         initial estimator.)
      D3 Estimation window: 60 months trailing (builder choice). The
         paper's simulation used 120 observations; a 120-month live
         window would start decisions only in 2016 (DBC starts Feb
         2006) and leave ~128 months. 60 months keeps ~188 months
         of decisions while still exceeding the paper's N=7 by ~8x.
      D4 Risk aversion: lambda = 2.0 (base modes) and 8.0
         (low-risk robust variant) in monthly decimal units. The
         paper traces the whole frontier over lambda; these are two
         points on it, not the frontier.
      D5 Numerical ridge: Sigma gets +1e-8 * trace(Sigma)/N * I
         before optimization (both estimators) for solver stability.
         Immaterial to weights; prevents singular-matrix failures.
      D6 Fallback: if MinCovDet fails or fewer than N+2
         observations survive the chi2 cutoff, the mode falls back
         to classical sample estimates for that month and counts it
         (reported in the smoke test). The paper has no such rule;
         it is a live-implementation guard.
  - Validation (this build, measured 2026-11-11 — see WHERE TO FIND
    RESULTS): (a) paper simulation reproduced structurally —
    contamination moves classical weight dispersion 0.028 -> 0.129,
    risk +12% (0.0082 -> 0.0092) and E[R] 0.0600 -> 0.0575, while
    robust dispersion/risk/E[R] are unchanged (0.038 -> 0.033,
    0.0081 -> 0.0082, 0.0597 -> 0.0600); (b) live backtest of all
    three modes on the ETF universe, 0 bps, Sharpe excess over
    monthly BIL — robust 10.47%/0.62/-26.45% vs classical
    7.12%/0.48/-25.58% over Mar 2011-Oct 2026 (188m), low-risk
    robust 11.72%/0.77/-23.65%; (c) per-mode B/X check:
    max |recon - port_ret| = 1.11e-16 over 188 months for all modes.
    Verdict: PARTIAL (see WHERE TO FIND RESULTS for the numbers and
    the reasoning). The paper's stability property reproduces
    cleanly in the simulation; the live robust edge (+3.35pp CAGR,
    +0.14 Sharpe) rides a heavier SPY tilt (0.663 vs 0.550 mean
    weight) rather than demonstrably cleaner estimation, live
    turnover is no lower for the robust mode (0.217 vs 0.204), and
    both estimators produce the same corner solutions (EFA 0.000
    mean weight).

ALGORITHM INTUITION:
  The classical Markowitz optimizer is an "estimation-error
  maximizer" (Michaud 1989, cited in the paper): it overweights
  whatever the sample says has the highest mean and lowest variance,
  so a handful of extreme returns — one fund's lucky month, one
  asset's crash month — get mistaken for signal and drive the whole
  portfolio. The sample mean and covariance have an unbounded
  influence function: a single observation, made extreme enough,
  moves them arbitrarily far. Victoria-Feser's fix does not change
  the optimizer at all — it changes the inputs. First find the
  minimum-volume ellipsoid covering half the data (MVE): its centre
  and shape are set by the bulk of the observations and cannot be
  dragged around by a few extremes. Then keep only the observations
  inside the chi2_{N,0.975} ellipsoid around that centre and take
  the ordinary mean/covariance of the survivors. The resulting
  (mu~, Sigma~) describe the typical regime, and the optimizer built
  on them stops chasing outliers. The bet: extremes in asset returns
  are noise to be downweighted, not information to be harvested —
  and the cost of downweighting them (slightly less efficient
  estimates when the data really are clean) is small, because on
  clean data the robust and classical estimates nearly coincide.

WHEN IT WORKS:
  Data with a few extreme months per asset — the normal state of
  financial returns. The paper's simulation is the clean case: 1% of
  returns multiplied by 10, and the robust frontier/weights stay
  confounded with the clean-data ones while the classical frontier
  moves far away and the classical weights scatter. The CTA
  application is the real-data case: CTAs 4 and 5 had extreme high
  returns and CTA 7 one extreme low return; the classical optimizer
  overweighted 2/4/5 and underweighted 7, the robust optimizer did
  not. Any regime where one asset prints a handful of outsized
  months (a commodity spike, a crash month, a short squeeze) is
  where the robust mode earns its keep relative to the classical
  control. On genuinely clean, well-behaved data the two modes
  agree, which is itself the point — robustness costs little when
  it is not needed.

WHEN IT DOESN'T:
  When the extremes ARE the signal. A momentum/crash regime where
  the outperforming asset's extreme months persist (e.g. a multi-year
  trend where the winner keeps printing +10% months) gets
  downweighted by the chi2 screen, so the robust mode underweights
  the winner relative to the classical mode and lags in the trend.
  When the whole cross-section moves together (a market-wide crash),
  the ellipsoid screen cannot separate "extreme" from "typical"
  because every observation is far from the centre — the reweighting
  keeps most of the data and the robust mode behaves like the
  classical one, offering no protection. Small estimation windows
  are a second failure mode: with 60 months and 7 assets, a bad
  month can still shift the MCD fit, and the paper's own warning
  applies — the MVE/MCD is an initial estimator, not a finished
  one, and its low efficiency shows up as noisier month-to-month
  weights than a shrinkage estimator would give. Finally, the
  optimizer itself is unchanged: even with robust inputs it is still
  a mean-variance optimizer, so it still concentrates into corner
  solutions when the estimated means differ sharply across assets.

PAPER-UNIQUE ITEMS:
  - The reweighted-MVE estimator, eqs (50)-(52): chi2_{N,0.975}
    cutoff on Mahalanobis distance from the MVE centre; hard 0/1
    weights (not smooth downweighting); reweighted mean and
    covariance with denominator (sum(w) - 1). The paper's exact
    numbers: N = 7 assets, cutoff chi2_{7,0.975} = 16.013.
  - The optimizer, eqs (1)-(5): maximise mu'p - lambda * p'Sigma p,
    p >= 0, e'p = 1. No target-return constraint, no risk-free
    asset in the problem, no turnover penalty, no shrinkage.
  - The contamination design, Section 2: 1% of returns, chosen at
    random per series, multiplied by 10; half of the 40 simulated
    sets contaminated; comparison at a FIXED 6% expected return
    (minimum-variance portfolio subject to mu'w = 6%).
  - The CTA finding, Section 4: classical overweights CTAs 2, 4, 5
    and underweights CTA 7; the robust optimizer does not. The
    mechanism is named in the paper: CTAs 4 and 5 have extreme high
    returns, CTA 7 has one extreme low return.
  - LABELED BUILDER CHOICES (the paper leaves these open or they
    are forced by the data):
    (B1) Estimation window 60 months (see D3).
    (B2) Universe: SPY (US equity), EFA (developed ex-US), EEM
      (emerging), TLT (long Treasuries), GLD (gold), VNQ (REITs),
      DBC (commodities) — 7 assets, mirroring the paper's N = 7.
      BIL is the risk-free rate for Sharpe only.
    (B3) lambda = 2.0 base / 8.0 low-risk variant (see D4).
    (B4) Initial estimator FastMCD (sklearn MinCovDet,
      random_state=0) in place of the paper's S-PLUS MVE (see D2).
    (B5) Numerical ridge 1e-8 * trace/N (see D5) and the
      classical-fallback guard (see D6).
    (B6) No transaction costs (0 bps), monthly month-end signals,
      weights applied to the following month's returns.
  - Replication status: labeled reconstruction (structural
    validation only). The paper's TASS numbers cannot be checked
    without TASS data; the simulation comparison is reproduced
    numerically (see WHERE TO FIND RESULTS).

DRAWDOWN ANATOMY:
  - Episode: 2026 selloff — the worst drawdown [observed, this build].
    Robustmv: peak Feb 2026 -> trough Oct 2026 (end of the data
    window), -26.45%, NOT yet recovered as of Oct 2026. Mechanism:
    a fully-invested portfolio (mean weights SPY 0.663 / GLD 0.193)
    with no cash sleeve and no defensive trigger rides the
    market-wide decline; the robust screen cannot help because the
    whole cross-section falls together — the chi2 cutoff separates
    asset-specific extremes, not market-wide moves. Lesson
    [inferred]: robust inputs protect against idiosyncratic
    outliers, not against beta; a drawdown guard would have to come
    from outside the estimator.
  - Episode: 2022 Fed-tightening / inflation bear [observed, this
    build]. Robustmv: peak Dec 2021 -> trough Sep 2022, -24.95%,
    recovery Mar 2024; calendar 2022 -21.0% (classical -20.6%).
    Mechanism: stocks and bonds fell together while the optimizer
    had crowded into SPY/GLD (TLT mean weight 0.006, EFA 0.000),
    so there was no bond offset, and the 60-month estimation window
    was slow to adapt as the regime changed. Lesson: the optimizer's
    corner solutions mean diversification on paper does not survive
    estimation — in stress the portfolio behaves like a concentrated
    SPY+GLD fund.
  - Episode: COVID crash [observed, this build]. Robustmv: peak Dec
    2019 -> trough Mar 2020, -19.45%, recovery Jul 2020; calendar
    2020 +18.3% (classical +3.8%). Mechanism: a sharp V — the
    crash hit the concentrated equity weight, but the recovery was
    fast and the robust mode held more SPY through it than the
    classical mode. Lesson [inferred]: in a V-shaped crash the
    robust mode's heavier equity tilt (an artifact of its estimates,
    not a design feature) helped on the way back — the same tilt
    that hurt in 2022. Do not read the 2020 outperformance as
    robustness working; it is the SPY tilt cutting both ways.

WHERE TO FIND RESULTS:
  - Root file: strategy_robustmarkowitz.py (promoted 2026-11-11 from
    research/sandbox/sandbox_strategy_robustmarkowitz.py, which is
    kept as the research record; logic unchanged in promotion).
  - Spec: docs/specs/strategy_robustmarkowitz.md (builder-grade;
    per-mode parameter tables; panel contract: SELF_LOADING, runner
    panel ignored).
  - Paper map: data/paper_algorithm_map.csv, rows
    "strategy_robustmarkowitz.py" (one row per mode; key on the file
    name, NOT the row number — row numbers shift on every add/delete).
  - Paper PDF: docs/literature/victoria-feser-2000-robust-portfolio-selection.pdf
    (26 pages, author's UNIGE open-access copy).
  - Pinned panel: data/robustmarkowitz_daily.csv (daily closes
    SPY/EFA/EEM/TLT/GLD/VNQ/DBC/BIL from data/taa_prices.csv, from
    2006-02-01), rebuilt by data/pull_robustmarkowitz_inputs.py and
    registered in data/ensure_cache.py; loaded via ensure_cache().
    Byte-identical to the sandbox pin it was validated on
    (md5 27c19dd07d94e08a1e819124a8c35e5b). Set
    ROBUSTMARKOWITZ_REFRESH=1 to re-read data/taa_prices.csv.
  - Full library run: data/final_summary_report.csv (this file's
    three modes) after the next full run; plots in plots/.
  - Runner trial at promotion (2026-11-11, FILE_FILTER trial with the
    always-on set: 171 runs, 0 omitted, exit 0; window
    2011-02-28 -> 2026-10-31; runner Sharpe = CAGR/vol):
    robustmv 10.47%/0.67/-26.45%, classicalmv 7.11%/0.55/-25.58%,
    robustmv_lowrisk 11.72%/0.84/-23.65%. MaxDD identical to the
    standalone figures above on all three modes (the runner rebuilds
    the same equity curve from B/X); CAGR matches to 0.01pp (calendar-
    year annualization); Sharpe differs by convention only (runner
    CAGR/vol vs standalone excess-over-BIL).
  - Standalone validation: run `python3 strategy_robustmarkowitz.py`
    from the repo root; prints per-mode CAGR/Vol/Sharpe/MaxDD/Calmar,
    the B/X check, mean weights, turnover, fallback counts, and the
    paper-simulation contamination experiment. CI test:
    `python3 tests/test_robustmarkowitz.py`.
  - Measured (first smoke run, 2026-11-11, 0 bps, Sharpe excess over
    monthly BIL; window Mar 2011-Oct 2026, 188 months):
      robustmv: CAGR 10.47%, Vol 15.62%, Sharpe 0.62, MaxDD -26.45%,
        Calmar 0.40, Total +375.88%. Mean weights SPY 0.663 / GLD
        0.193 / VNQ 0.075 / DBC 0.059 / TLT 0.006 / EEM 0.005 /
        EFA 0.000. Turnover (mean monthly sum|dw|) 0.217;
        robust-estimator fallbacks 0; mean n_kept 42.9/60 months.
      classicalmv: CAGR 7.12%, Vol 13.01%, Sharpe 0.48,
        MaxDD -25.58%, Calmar 0.28, Total +193.54%. Mean weights
        SPY 0.550 / GLD 0.238 / TLT 0.107 / VNQ 0.053 / DBC 0.049 /
        EEM 0.003 / EFA 0.000. Turnover 0.204.
      robustmv_lowrisk: CAGR 11.72%, Vol 13.91%, Sharpe 0.77,
        MaxDD -23.65%, Calmar 0.50, Total +467.84%. Mean weights
        SPY 0.619 / GLD 0.177 / TLT 0.098 / DBC 0.058 / VNQ 0.039 /
        EEM 0.010 / EFA 0.000. Turnover 0.170.
      B/X check: max |recon - port_ret| = 1.11e-16 over 188 months
        for all three modes; AlgoResult equity matches the
        standalone equity to 4 decimals.
      Paper Section 2 simulation (40 sets x 120 obs, target 6%;
        true optimal weights [0.07 0.28 0.00 0.27 0.19 0.00 0.18],
        true risk 0.0081/month; correlation matrix min eigenvalue
        0.0969):
        MLE 0%: mean weight dispersion 0.028, true risk 0.0082
          (sd 0.0003), true E[R] 0.0600 (sd 0.0009).
        MLE 1%: dispersion 0.129, true risk 0.0092 (sd 0.0016),
          true E[R] 0.0575 (sd 0.0017); weights shift (asset 4:
          0.27 -> 0.15, asset 6: 0.01 -> 0.11).
        Rob 0%: dispersion 0.038, true risk 0.0081 (sd 0.0004),
          true E[R] 0.0597 (sd 0.0010).
        Rob 1%: dispersion 0.033, true risk 0.0082 (sd 0.0002),
          true E[R] 0.0600 (sd 0.0006) — unchanged by contamination.
    Verdict: PARTIAL. The paper's stability property reproduces
    exactly as claimed in the simulation (contamination moves the
    classical weights 4.6x in dispersion and pushes risk +12% and
    E[R] below target; the robust weights/risk/E[R] are unchanged),
    but the live backtest is a single 188-month window in which the
    robust edge (+3.35pp CAGR, +0.14 Sharpe) rides a heavier SPY
    tilt (0.663 vs 0.550) — not a clean demonstration of the
    mechanism — and live turnover is no lower for the robust mode
    (0.217 vs 0.204). The TASS application itself is unreproduced
    (data unavailable) and cannot be claimed.

MAINTENANCE NOTE FOR AI AGENTS: This file follows the TAA Strategy Library standard.
If you modify the strategy logic, thresholds, universe, rebalancing rules, or data sources,
you MUST update the SOURCE, PAPER-UNIQUE ITEMS, and WHERE TO FIND RESULTS sections above.
Stale documentation is worse than no documentation. When in doubt, mark a section as
"needs review" rather than leaving it incorrect. See docs/AGENT_PROCEDURES.md for the
full procedural guide.
  RobustMarkowitz specifics: any change to the estimator (MVE/MCD, chi2 cutoff,
  reweighting eqs 50-52), lambda values, estimation window (60m), or
  universe -> PAPER-UNIQUE ITEMS (B1-B6) + SOURCE + WHERE TO FIND RESULTS;
  any change to the optimizer (objective, constraints) -> SOURCE (eqs 1-5)
  + ALGORITHM INTUITION; new validation run -> WHERE TO FIND RESULTS +
  DRAWDOWN ANATOMY (replace the measured-numbers lines with the new
  run's figures, do not delete the paper's claim). Data refresh
  (ROBUSTMARKOWITZ_REFRESH=1) re-reads data/taa_prices.csv and can move
  measured figures — re-run the smoke test and update the measured
  numbers whenever the pinned panel changes.
"""

import os
import sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import chi2
from sklearn.covariance import MinCovDet

HERE = os.path.dirname(os.path.abspath(__file__))
# Root file: the repo root is this file's own directory.
REPO = HERE
sys.path.insert(0, REPO)

from algo import Algo  # noqa: E402  (style parity with library strategies)
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402
from taa_common.metrics import stats_monthly_excess as _stats

# Explicit data sources (declare-then-use): the strategy self-loads the
# pinned daily panel data/robustmarkowitz_daily.csv (SPY/EFA/EEM/TLT/
# GLD/VNQ/DBC/BIL from data/taa_prices.csv; see
# data/pull_robustmarkowitz_inputs.py). SELF_LOADING is True: run()
# ignores the runner panel.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["robustmarkowitz_daily.csv"],
}

# ---------------------------------------------------------------------------
# MODE REGISTRY — ticker roles are per-algorithm; logic reads config, never
# literals.
# ---------------------------------------------------------------------------
ROBUSTMARKOWITZ_MODE_REGISTRY = {
    "robustmv": {
        "label": "Victoria-Feser robust Markowitz (reweighted MVE, lambda=2)",
        "tickers": {
            "us_equity": "SPY",
            "intl_equity": "EFA",
            "em_equity": "EEM",
            "long_bonds": "TLT",
            "gold": "GLD",
            "reits": "VNQ",
            "commodities": "DBC",
            "cash": "BIL",
        },
        "estimator": "robust",
        "lam": 2.0,
        "citation": (
            "Victoria-Feser (2000), 'Robust Portfolio Selection', eqs (1)-(5) "
            "optimizer with the reweighted-MVE estimator of eqs (50)-(52); "
            "chi2_{N,0.975} cutoff; 60-month trailing estimation window."
        ),
    },
    "classicalmv": {
        "label": "Classical Markowitz control (sample mean/covariance, lambda=2)",
        "tickers": {
            "us_equity": "SPY",
            "intl_equity": "EFA",
            "em_equity": "EEM",
            "long_bonds": "TLT",
            "gold": "GLD",
            "reits": "VNQ",
            "commodities": "DBC",
            "cash": "BIL",
        },
        "estimator": "classical",
        "lam": 2.0,
        "citation": (
            "Same optimizer/universe/window/lambda as robustmv, but with "
            "classical sample mean and covariance — the paper's MLE "
            "comparator (its 'MLE 0%' / 'MLE 1%' cases)."
        ),
    },
    "robustmv_lowrisk": {
        "label": "Victoria-Feser robust Markowitz, low-risk point (lambda=8)",
        "tickers": {
            "us_equity": "SPY",
            "intl_equity": "EFA",
            "em_equity": "EEM",
            "long_bonds": "TLT",
            "gold": "GLD",
            "reits": "VNQ",
            "commodities": "DBC",
            "cash": "BIL",
        },
        "estimator": "robust",
        "lam": 8.0,
        "citation": (
            "Same robust estimator as robustmv at a second point on the "
            "paper's efficient frontier (higher risk aversion). The paper "
            "traces the frontier over lambda; this is the low-risk point."
        ),
    },
}

MODE_REGISTRY = ROBUSTMARKOWITZ_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"RobustMarkowitz": ["robustmv", "classicalmv", "robustmv_lowrisk"]}

# Pinned daily panel (registered in data/ensure_cache.py; if missing the
# registered builder data/pull_robustmarkowitz_inputs.py rebuilds it from
# data/taa_prices.csv and fails loudly if that panel is absent). Monthly
# closes are derived from this panel (ffill then month-end last).
DAILY_CACHE = ensure_cache("robustmarkowitz_daily.csv")
PANEL_TICKERS = ["SPY", "EFA", "EEM", "TLT", "GLD", "VNQ", "DBC", "BIL"]
DATA_START = "2006-02-01"  # DBC inception (binding constraint)
EST_WINDOW = 60  # trailing months for (mu, Sigma) estimation (B1/D3)
RIDGE = 1e-8  # numerical ridge on Sigma (D5)


# ---------------------------------------------------------------------------
# Data loading (repo panel data/taa_prices.csv; pinned daily cache)
# ---------------------------------------------------------------------------
def _download_daily():
    """Daily closes for the panel tickers from data/taa_prices.csv."""
    df = pd.read_csv(
        os.path.join(REPO, "data", "taa_prices.csv"),
        usecols=["Date"] + PANEL_TICKERS,
        parse_dates=["Date"],
    )
    df = df.set_index("Date").sort_index()
    df = df[~df.index.duplicated(keep="first")]
    df.index = pd.to_datetime(df.index)
    df = df.loc[DATA_START:]
    return df.replace(0, np.nan)


def _load_daily():
    """Pinned daily closes (set ROBUSTMARKOWITZ_REFRESH=1 to re-read the
    repo panel and rewrite the cache)."""
    if os.environ.get("ROBUSTMARKOWITZ_REFRESH") == "1":
        d = _download_daily()
        os.makedirs(os.path.dirname(DAILY_CACHE), exist_ok=True)
        d.to_csv(DAILY_CACHE)
        return d
    d = pd.read_csv(DAILY_CACHE, index_col=0, parse_dates=True)
    d.index = pd.to_datetime(d.index)
    return d


def _load_monthly(daily):
    """Month-end closes: forward-fill (last traded price) then month-end
    last. Drops a trailing PARTIAL month: if the last daily observation
    is more than 2 calendar days before its month-end, that month's
    close is not a month-end close and the row is dropped."""
    m = daily.ffill().resample("ME").last()
    m.index = m.index.tz_localize(None)
    last_day = pd.to_datetime(daily.index.max())
    month_end = m.index[-1]
    if last_day < month_end - pd.Timedelta(days=2):
        m = m.iloc[:-1]
    return m


# ---------------------------------------------------------------------------
# Estimators — paper eqs (50)-(52) vs classical sample estimates
# ---------------------------------------------------------------------------
def _classical_estimates(R):
    """Sample mean / covariance of the (T, N) return matrix R."""
    mu = R.mean(axis=0)
    cov = np.cov(R.T, ddof=1)
    return mu, cov


def _robust_estimates(R, random_state=0):
    """Reweighted-MVE estimates, paper eqs (50)-(52).

    Initial centre/scale: FastMCD (sklearn MinCovDet) in place of the
    paper's S-PLUS MVE (D2). Then the paper's own reweighting: keep
    observations with squared Mahalanobis distance <= chi2_{N,0.975}
    (eq 50), and take the weighted mean (eq 51) and weighted
    covariance with denominator (sum(w) - 1) (eq 52).

    Returns (mu, cov, n_kept, fallback): fallback is True when the
    MCD fit failed or too few observations survived the cutoff, in
    which case classical estimates are returned instead (D6).
    """
    n, p = R.shape
    try:
        mcd = MinCovDet(random_state=random_state).fit(R)
        loc = mcd.location_
        cov0 = mcd.covariance_
        inv = np.linalg.pinv(cov0)
        diff = R - loc
        d2 = np.einsum("ij,jk,ik->i", diff, inv, diff)
        cutoff = chi2.ppf(0.975, df=p)
        w = (d2 <= cutoff).astype(float)
        n_kept = int(w.sum())
        if n_kept < p + 2:
            mu, cov = _classical_estimates(R)
            return mu, cov, n_kept, True
        mu = (w[:, None] * R).sum(axis=0) / w.sum()
        Rc = R - mu
        cov = (w[:, None] * Rc).T @ Rc / (w.sum() - 1.0)
        return mu, cov, n_kept, False
    except Exception:
        mu, cov = _classical_estimates(R)
        return mu, cov, 0, True


def _regularize(cov):
    """Tiny ridge for solver stability (D5): +1e-8 * trace/N * I."""
    n = cov.shape[0]
    scale = float(np.trace(cov)) / n if n else 0.0
    if not np.isfinite(scale) or scale <= 0:
        scale = 1e-8
    return cov + (RIDGE * scale) * np.eye(n)


def _optimize_markowitz(mu, cov, lam):
    """Maximise mu'w - lam * w'Sigma w s.t. w >= 0, sum(w) = 1 (paper
    eqs 3-5). SLSQP with analytic gradient; equal weights on failure."""
    n = len(mu)
    cov = _regularize(np.asarray(cov, dtype=float))
    mu = np.asarray(mu, dtype=float)

    def neg_obj(w):
        return lam * float(w @ cov @ w) - float(mu @ w)

    def neg_grad(w):
        return 2.0 * lam * (cov @ w) - mu

    res = minimize(
        neg_obj,
        np.repeat(1.0 / n, n),
        jac=neg_grad,
        bounds=[(0.0, 1.0)] * n,
        constraints=[{"type": "eq", "fun": lambda w: float(np.sum(w) - 1.0)}],
        method="SLSQP",
        options={"maxiter": 500, "ftol": 1e-12},
    )
    if not res.success or not np.all(np.isfinite(res.x)):
        return np.repeat(1.0 / n, n), False
    w = np.clip(res.x, 0.0, None)
    tot = w.sum()
    if tot <= 0 or not np.isfinite(tot):
        return np.repeat(1.0 / n, n), False
    return w / tot, True


def _minvar_target_return(mu, cov, target):
    """Minimum-variance portfolio subject to mu'w = target, w >= 0,
    sum(w) = 1. Used only by the paper-simulation experiment (the
    paper fixes expected return at 6%). Returns (w, ok)."""
    n = len(mu)
    cov = _regularize(np.asarray(cov, dtype=float))
    mu = np.asarray(mu, dtype=float)

    def obj(w):
        return float(w @ cov @ w)

    def grad(w):
        return 2.0 * (cov @ w)

    res = minimize(
        obj,
        np.repeat(1.0 / n, n),
        jac=grad,
        bounds=[(0.0, 1.0)] * n,
        constraints=[
            {"type": "eq", "fun": lambda w: float(np.sum(w) - 1.0)},
            {"type": "eq", "fun": lambda w: float(mu @ w - target)},
        ],
        method="SLSQP",
        options={"maxiter": 500, "ftol": 1e-12},
    )
    if not res.success or not np.all(np.isfinite(res.x)):
        return np.repeat(1.0 / n, n), False
    w = np.clip(res.x, 0.0, None)
    tot = w.sum()
    if tot <= 0 or not np.isfinite(tot):
        return np.repeat(1.0 / n, n), False
    return w / tot, True


# ---------------------------------------------------------------------------
# Algo
# ---------------------------------------------------------------------------
class RobustMarkowitz(Algo):
    """Victoria-Feser robust Markowitz.

    Monthly month-end signals: at each month-end, estimate (mu, Sigma)
    from the trailing 60 months of monthly returns — robust
    reweighted-MVE for the robust modes, sample estimates for the
    classical control — then maximise mu'w - lam * w'Sigma w subject
    to w >= 0, sum(w) = 1, and hold the weights through the next
    month. Always fully invested (no cash sleeve), per the paper.
    See module docstring for the full spec and labeled choices B1-B6.
    """

    SELF_LOADING = True

    def __init__(self, mode="robustmv", **kwargs):
        super().__init__(min_history_months=EST_WINDOW, **kwargs)
        self.mode = mode.lower()
        if self.mode not in ROBUSTMARKOWITZ_MODE_REGISTRY:
            raise ValueError(f"Unknown RobustMarkowitz mode: {mode}")
        # #193: copy the registry entry (and its nested tickers dict);
        # never alias the registry — run() only reads the config.
        _cfg = ROBUSTMARKOWITZ_MODE_REGISTRY[self.mode]
        self.config = {**_cfg, "tickers": dict(_cfg["tickers"])}

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "RobustMarkowitz":
        key = mode.lower()
        if key not in ROBUSTMARKOWITZ_MODE_REGISTRY:
            raise ValueError(f"Unknown RobustMarkowitz mode: {mode}")
        kwargs.pop("mode", None)
        return RobustMarkowitz(mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> AlgoResult:
        cfg = self.config
        tickers = cfg["tickers"]
        assets = [t for k, t in tickers.items() if k != "cash"]
        lam = cfg["lam"]
        robust = cfg["estimator"] == "robust"

        daily = _load_daily()
        monthly = _load_monthly(daily)
        mret = monthly.pct_change(fill_method=None)

        weights_rows = []
        port_rows = []
        kept_rows = []
        fallback_rows = []
        n_fallback = 0

        # First decision needs EST_WINDOW monthly returns: indices
        # i-EST_WINDOW+1 .. i of mret must be non-NaN for all assets.
        for i in range(EST_WINDOW, len(monthly) - 1):
            dec = monthly.index[i]
            nxt = monthly.index[i + 1]
            window = mret[assets].iloc[i - EST_WINDOW + 1 : i + 1]
            if window.isna().any().any():
                continue
            R = window.to_numpy(dtype=float)
            if robust:
                mu, cov, n_kept, fb = _robust_estimates(R)
            else:
                mu, cov = _classical_estimates(R)
                n_kept, fb = len(R), False
            n_fallback += int(fb)
            w, _ok = _optimize_markowitz(mu, cov, lam)
            r = float(w @ mret.loc[nxt, assets].to_numpy())
            weights_rows.append(pd.Series(w, index=assets, name=dec))
            port_rows.append(pd.Series({"ret": r}, name=nxt))
            kept_rows.append(pd.Series({"n_kept": n_kept}, name=dec))
            fallback_rows.append(pd.Series({"fallback": int(fb)}, name=dec))

        weights = pd.DataFrame(weights_rows)
        port_ret = pd.DataFrame(port_rows)["ret"]
        equity = (1.0 + port_ret).cumprod()

        # RUNNER ENCODING (trinitypub / etfrot precedent): the runner
        # recomputes returns from B/X with no cost term, so run() returns
        # a synthetic single-column B/X (B = 1.0 on the mode column,
        # X = 1 + net monthly return). A leading flat row at the last
        # pre-window month-end makes AlgoResult's B.shift(1) reproduce
        # the standalone equity exactly. 0 bps costs, so gross = net.
        col = self.mode.upper()
        first_dec = weights.index[0]
        x_idx = pd.Index([first_dec]).append(port_ret.index)
        x_vals = np.r_[1.0, (1.0 + port_ret).to_numpy()]
        X_r = pd.DataFrame({col: x_vals}, index=x_idx)
        B_r = pd.DataFrame(1.0, index=x_idx, columns=[col])
        res = AlgoResult(X_r, B_r, initial_wealth=1.0)
        res.decision_weights = weights
        res.port_ret = port_ret
        res.equity_curve = equity
        res.n_kept = pd.DataFrame(kept_rows)["n_kept"] if kept_rows else pd.Series(dtype=float)
        res.fallbacks = pd.DataFrame(fallback_rows)["fallback"] if fallback_rows else pd.Series(dtype=int)
        res.n_fallback = n_fallback
        # Turnover: mean monthly sum |w_t - w_{t-1}| (0 = buy-and-hold).
        # (Named mean_turnover: AlgoResult.turnover is a read-only property.)
        res.mean_turnover = float(weights.diff().abs().sum(axis=1).mean()) if len(weights) > 1 else 0.0
        self._last_result = res
        return res


__all__ = ["RobustMarkowitz", "ROBUSTMARKOWITZ_MODE_REGISTRY", "MODE_REGISTRY"]


# ---------------------------------------------------------------------------
# Smoke test + paper-simulation contamination experiment
# ---------------------------------------------------------------------------


def _bx_check(res):
    """Per-mode B/X check (runner substitute): rebuild monthly returns
    from the AlgoResult B/X exactly as the runner does — returns use
    B.shift(1) (Convention A, result.py) — and compare with the
    mode's own port_ret. Returns (max_abs_diff, n_rows)."""
    recon = ((res.X - 1.0) * res.B.shift(1)).sum(axis=1)
    recon = recon.dropna()
    common = recon.index.intersection(res.port_ret.index)
    diff = (recon.loc[common] - res.port_ret.loc[common]).abs()
    return float(diff.max()) if len(diff) else float("nan"), len(common)


# Paper Section 2 parameters (eqs 9-11), in decimals.
_PAPER_MU = np.array([3.25, 5.46, 2.27, 6.45, 7.02, 4.44, 6.11]) / 100.0
_PAPER_SD = np.array([0.967, 1.435, 0.133, 1.961, 2.001, 1.172, 1.731]) / 100.0
_PAPER_CORR = np.array(
    [
        [1.00, -0.54, 0.07, 0.28, -0.46, 0.73, 0.09],
        [-0.54, 1.00, 0.43, -0.35, 0.38, -0.44, 0.04],
        [0.07, 0.43, 1.00, -0.54, 0.25, -0.22, -0.31],
        [0.28, -0.35, -0.54, 1.00, -0.09, 0.52, 0.07],
        [-0.46, 0.38, 0.25, -0.09, 1.00, -0.23, 0.04],
        [0.73, -0.44, -0.22, 0.52, -0.23, 1.00, 0.50],
        [0.09, 0.04, -0.31, 0.07, 0.04, 0.50, 1.00],
    ]
)
_PAPER_TARGET = 0.06  # fixed 6% expected return (paper Section 2)


def _paper_simulation(n_sets=40, n_obs=120, seed=0):
    """Reproduce the paper's Section 2 simulation numerically.

    40 sets of 120 observations from the paper's 7-variate normal
    (eqs 9-11). Half the sets are contaminated: per series, 1% of
    returns chosen at random are multiplied by 10. For each set the
    minimum-variance portfolio at a fixed 6% expected return is
    computed with classical (MLE) and robust estimates, and evaluated
    against the TRUE parameters (true risk = sqrt(w' Sigma_true w),
    true expected return = mu_true' w) — the paper's Figures 3 and 8
    quantities. Returns a dict of per-group summaries.
    """
    rng = np.random.default_rng(seed)
    cov_true = np.outer(_PAPER_SD, _PAPER_SD) * _PAPER_CORR
    min_eig = float(np.linalg.eigvalsh(_PAPER_CORR).min())
    groups = {}
    for label, contaminated in [("MLE 0%", False), ("MLE 1%", True), ("Rob 0%", False), ("Rob 1%", True)]:
        robust = label.startswith("Rob")
        weights, risks, expret = [], [], []
        for _ in range(n_sets // 2):
            R = rng.multivariate_normal(_PAPER_MU, cov_true, size=n_obs)
            if contaminated:
                mask = rng.random(R.shape) < 0.01
                R = np.where(mask, R * 10.0, R)
            if robust:
                mu, cov, _k, _fb = _robust_estimates(R)
            else:
                mu, cov = _classical_estimates(R)
            w, _ok = _minvar_target_return(mu, cov, _PAPER_TARGET)
            weights.append(w)
            risks.append(float(np.sqrt(w @ cov_true @ w)))
            expret.append(float(_PAPER_MU @ w))
        W = np.array(weights)
        groups[label] = {
            "mean_w": W.mean(axis=0),
            "std_w": W.std(axis=0),
            "mean_dispersion": float(W.std(axis=0).mean()),
            "mean_risk": float(np.mean(risks)),
            "std_risk": float(np.std(risks)),
            "mean_expret": float(np.mean(expret)),
            "std_expret": float(np.std(expret)),
        }
    groups["_min_eig_corr"] = min_eig
    return groups


if __name__ == "__main__":
    daily = _load_daily()
    monthly = _load_monthly(daily)
    rf_m = monthly["BIL"].pct_change(fill_method=None)
    print("Victoria-Feser Robust Markowitz — standalone validation (0 bps)")
    print("Paper claim: the robust optimizer is far more stable than the")
    print("classical one when data contain extreme returns (1% x10).")
    print("Hurdle = classicalmv control on the same universe/window.\n")
    results = {}
    for _mode in ROBUSTMARKOWITZ_MODE_REGISTRY:
        _algo = RobustMarkowitz.from_registry(_mode)
        _res = _algo.run()
        _st = _stats(_res.port_ret, rf_m)
        _bx_diff, _bx_n = _bx_check(_res)
        results[_mode] = (_res, _st)
        _w0d = _res.port_ret.index[0].date()
        _w1d = _res.port_ret.index[-1].date()
        print(f"{_mode}  window {_w0d} -> {_w1d} (n={_st['n']}m)")
        print(
            f"  CAGR={_st['cagr']:6.2%} Vol={_st['vol']:5.2%} Sharpe={_st['sharpe']:5.2f} "
            f"MaxDD={_st['maxdd']:7.2%} Calmar={_st['calmar']:4.2f} Total={_st['total']:6.2%}"
        )
        print(
            f"  equity check: AlgoResult final={_res.equity.iloc[-1]:.4f} vs standalone={_st['final']:.4f} (must match)"
        )
        print(f"  B/X check: max |recon - port_ret| = {_bx_diff:.2e} over {_bx_n} months (must be ~0)")
        print(
            f"  turnover (mean monthly sum|dw|)={_res.mean_turnover:.3f}  "
            f"robust-estimator fallbacks={_res.n_fallback}  "
            f"mean n_kept={float(_res.n_kept.mean()):.1f}/60"
            if _mode != "classicalmv"
            else f"  turnover (mean monthly sum|dw|)={_res.mean_turnover:.3f}"
        )
        print("  mean weight by asset:\n" + _res.decision_weights.mean().round(3).to_string())
    # Head-to-head on the common window.
    _r_res, _r_st = results["robustmv"]
    _c_res, _c_st = results["classicalmv"]
    _common = _r_res.port_ret.index.intersection(_c_res.port_ret.index)
    _rs = _stats(_r_res.port_ret.loc[_common], rf_m)
    _cs = _stats(_c_res.port_ret.loc[_common], rf_m)
    print(
        f"\nHead-to-head (common window, n={len(_common)}m): robust "
        f"CAGR={_rs['cagr']:.2%} Sharpe={_rs['sharpe']:.2f} "
        f"MaxDD={_rs['maxdd']:.2%} | classical CAGR={_cs['cagr']:.2%} "
        f"Sharpe={_cs['sharpe']:.2f} MaxDD={_cs['maxdd']:.2%}"
    )
    print(
        f"  robust - classical: CAGR {_rs['cagr'] - _cs['cagr']:+.2%}, "
        f"Sharpe {_rs['sharpe'] - _cs['sharpe']:+.2f}, "
        f"MaxDD {_rs['maxdd'] - _cs['maxdd']:+.2%}"
    )
    # Paper Section 2 contamination experiment.
    print("\n--- Paper Section 2 simulation (40 sets x 120 obs, target 6%) ---")
    _sim = _paper_simulation()
    print(f"correlation matrix min eigenvalue: {_sim['_min_eig_corr']:.4f} (must be > 0)")
    print("True optimal weights at 6% (from true mu/Sigma):")
    _w_true, _ = _minvar_target_return(_PAPER_MU, np.outer(_PAPER_SD, _PAPER_SD) * _PAPER_CORR, _PAPER_TARGET)
    print("  " + " ".join(f"{v:5.2f}" for v in _w_true))
    print(
        "  (assets 1-7 in paper order; true risk at 6% target: "
        f"{float(np.sqrt(_w_true @ (np.outer(_PAPER_SD, _PAPER_SD) * _PAPER_CORR) @ _w_true)):.4f}/m)"
    )
    for _lbl in ["MLE 0%", "MLE 1%", "Rob 0%", "Rob 1%"]:
        _g = _sim[_lbl]
        print(
            f"{_lbl}: mean_w=[{' '.join(f'{v:5.2f}' for v in _g['mean_w'])}] "
            f"mean weight dispersion={_g['mean_dispersion']:.3f} "
            f"true risk={_g['mean_risk']:.4f} (sd {_g['std_risk']:.4f}) "
            f"true E[R]={_g['mean_expret']:.4f} (sd {_g['std_expret']:.4f})"
        )
    print(
        "Paper's finding to check: MLE 1% weights scatter far from MLE 0% "
        "(high dispersion, risk and E[R] off target) while Rob 1% stays "
        "close to Rob 0% (low dispersion, risk and E[R] on target)."
    )
    print("Note: Sharpe is excess over monthly BIL; 0 bps costs; always fully invested (no cash sleeve).")
