#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Li, Yifan & Ye, Zhenjun, 2026, "Research on asset allocation
    strategies based on robust risk parity model," Finance Research
    Letters, Elsevier, vol. 92(C), March 2026, Article 109586.
    DOI: 10.1016/j.frl.2026.109586.
    RePEc handle: RePEc:eee:finlet:v:92:y:2026:i:c:s1544612326001170
  - Replication status: ABSTRACT-ONLY RECONSTRUCTION. The publisher
    full text is paywalled ("Abstract only" on ScienceDirect) and NO
    working-paper / preprint / author version exists: searches on
    2026-10-20 of SSRN, arXiv, RePEc, Semantic Scholar, EconPapers and
    general web for the exact title, DOI, article number and author
    names returned only the RePEc abstract record and the ScienceDirect
    volume listing (full attempt log in the literature folder below).
  - Source actually obtained: the published ABSTRACT (verbatim in
    docs/literature/web/li-ye-2026-robust-risk-parity/paper-page.md),
    plus the paper's reference list as shown on the RePEc page.
  - PAPER-SPECIFIED (from the abstract — the only text we have):
      * Traditional (equal) risk parity framework.
      * A robust covariance matrix estimation method inside it.
      * An adaptive perturbation mechanism whose perturbation radius
        is dynamically adjusted.
      * Ingredients named: GARCH volatility forecasting, market state
        identification, factor-structured covariance estimation.
      * Empirical design: Chinese market, 2012-2024; comparators
        traditional risk parity (TRP), equal weight (EW), global
        minimum variance (GMV), global maximum return (MaxRet),
        enhanced risk parity (ERP).
      * Claimed outcome (QUALITATIVE ONLY — the abstract publishes no
        numbers at all): RRP outperforms all comparators, with higher
        returns, a superior Sharpe ratio, lower volatility and maximum
        drawdown, and an improved Calmar ratio.
  - What was implemented (our construction, faithful to the abstract's
    named ingredients):
      * Equal-risk-contribution (ERC) weights each month-end from a
        252-trading-day window of daily returns, long-only, fully
        invested, solved with the standard log-barrier ERC formulation
        (0.5*w'Sigma*w - sum_i b_i*log(w_i), b_i = 1/N).
      * Robust covariance (modes rrp_*): sample covariance shrunk 50/50
        toward a 1-factor (single market factor) structured covariance,
        then re-scaled so each asset's variance is its univariate
        GARCH(1,1) one-step forecast variance (correlations preserved).
      * Perturbation (modes rrp_*): an ellipsoidal-style variance
        perturbation — asset i's variance is inflated by the factor
        (1 + delta_t * u_i), where u_i is asset i's vol-of-vol
        (std of its rolling 21d volatility over the lookback, normalized
        to cross-sectional mean 1) and delta_t is the perturbation
        radius; correlations are preserved, so the perturbed matrix is
        PSD by construction. ERC is then solved on the perturbed matrix:
        assets whose risk is hardest to estimate must contribute equal
        risk under a WORSE variance than their point estimate.
      * Radius adaptation + market state (mode rrp_adaptive):
        delta_t = clip(0.20 * stress_t, 0.05, 0.50), where stress_t is
        the market state variable = (63d realized vol of the
        equal-weight universe portfolio) / (252d realized vol). Stress
        above its own long-run level widens the radius; calm narrows it.
  - Deviations / LABELED INFERENCES (everything not in the abstract):
    (D1) The radius-adaptation rule is INFERRED. The paper's rule is
         its core mechanism and it is NOT public (paywalled). Our
         vol-ratio rule is the standard, transparent choice the brief
         specified (radius scaled by recent realized volatility /
         estimation uncertainty); the vol-of-vol loading u_i is likewise
         our choice for WHERE the perturbation bites.
    (D2) The uncertainty set's form is INFERRED: per-asset variance
         inflation at preserved correlations (a diagonal ellipsoidal
         perturbation). Other published robust-RP forms (e.g. Costa &
         Kwon 2020, cited in the paper's own bibliography) perturb the
         whole matrix; ours is the tractable diagonal special case.
    (D3) Universe is a LABELED APPROXIMATION. The abstract says only
         "Chinese market, 2012-2024" — no assets are named, and the
         repo has no Chinese domestic asset panel (no CSI 300 / Chinese
         bond / commodity series in data/taa_prices.csv). We use the
         repo's standard multi-asset risk-parity ETF universe, the same
         asset-class span used by strategy_downsideriskparity.py /
         strategy_allweather.py / strategy_antonacci_parity.py:
         SPY (US equity), EFA (developed intl), EEM (EM equity),
         VNQ (REITs), IEF (intermediate Treasuries), TLT (long
         Treasuries), LQD (IG credit), GLD (gold), DBC (commodities).
         Results are therefore a test of the RRP MECHANISM on a
         US-listed multi-asset panel, NOT a replication of the paper's
         Chinese-market numbers.
    (D4) The GARCH / factor specifics are OUR choices: GARCH(1,1) fit
         by MLE (Nelder-Mead) per asset per rebalance on the 252d
         window (EWMA variance fallback if a fit fails); a single
         equal-weight market factor; 50/50 sample/factor shrinkage.
         The abstract names the ingredients, not the specifications.
    (D5) Rebalance monthly, 252d lookback, 0 bps costs: the abstract
         states none of these; monthly + 252d is the repo convention
         for risk-parity builds (cf. strategy_hrp.py).
    (D6) Comparators implemented: TRP only (mode trp_plain — ERC on
         the raw sample covariance, same window/universe). The paper's
         other comparators (EW, GMV, MaxRet, ERP) are not built; EW is
         trivial and GMV/MaxRet/ERP are separate strategies, not needed
         to measure the robustness value the brief asked for.
    (D7) Execution: month-end close signal, weights applied from the
         next trading day (B.shift(1)) — repo Convention A. No weights
         before every asset has a full 252d return history (no
         zero-filling through warmup; DBC, incepted 2006-02-06, binds,
         so the first signal is Feb 2007).
  - Validation: NO published number exists to validate against (the
    abstract is qualitative). The validation question is therefore
    internal and directional: does the robust construction beat its
    own plain-TRP control on the SAME universe/window — and does it
    do so on the paper's own 2012-2024 window — in the directions the
    abstract claims (higher return + Sharpe, lower vol + MaxDD,
    better Calmar)? Measured answer (see WHERE TO FIND RESULTS;
    numbers from the disk-captured definitive run, data md5-stamped):
    on the FULL 2007-2026 window, MOSTLY YES — CAGR 5.40% vs 5.32%,
    Sharpe 0.78 vs 0.72, vol 7.10% vs 7.60%, Calmar tied 0.26 — but
    MaxDD is slightly WORSE (-20.52% vs -20.39%). On the paper's own
    2012-2024 window, NO: CAGR 3.51% vs TRP 3.61%, Sharpe tied 0.53,
    Calmar 0.17 vs 0.18, MaxDD again slightly worse; only vol is
    better (6.91% vs 7.24%). The robust edge in our run therefore
    comes from OUTSIDE the paper window (pre-2012 / post-2024 years),
    the opposite pattern to the paper's Chinese-market claim — on a
    different (US multi-asset) universe, with an inferred radius
    rule, so this neither confirms nor refutes the paper itself.
    A FIXED radius matches the adaptive radius almost exactly on
    both windows: our inferred adaptation rule adds nothing
    measurable over a constant perturbation, and the adaptive radius
    never even reaches its clips (observed range [0.088, 0.381] vs
    clip bounds [0.05, 0.50]). That is exactly what cannot be
    checked against the paper, whose (unpublished) adaptation rule
    may be materially better. Note the rrp_*-vs-TRP gap bundles
    THREE effects (factor shrinkage, GARCH variances, perturbation);
    this build does not separate them.

ALGORITHM INTUITION:
  Plain risk parity equalizes risk contributions under ONE estimated
  covariance matrix — so it equalizes risk only if the estimate is
  right, and estimates are worst exactly when it matters (vol spikes,
  correlations jump). Robust risk parity equalizes risk contributions
  under a PERTURBED covariance: each asset's variance is inflated in
  proportion to how uncertain that variance is (its vol-of-vol) and by
  how stressed the market state is (the radius). An asset whose risk
  you cannot pin down must earn its equal risk share under a worse
  assumption, so ERC mechanically holds less of it than plain TRP
  would. The robust covariance underneath (factor shrinkage + GARCH
  forecast variances) attacks the same problem from the estimation
  side: shrink the noisy sample matrix toward a structured one, and
  let next-period variance be a forecast, not a backward average. The
  bet: estimation error, not return forecasting, is risk parity's
  weak point — defend the covariance and the parity follows.

WHEN IT WORKS:
  Volatile, regime-shifting markets where the sample covariance is a
  stale lie: vol spikes (the radius widens and the GARCH variances
  jump before the 252d average catches up), correlation breaks, and
  assets taking turns being the unstable one (vol-of-vol dispersion
  is high, so the perturbation actually discriminates). The paper's
  home turf is the 2012-2024 Chinese market — two equity crashes
  (2015, 2018), a property/credit stress episode, COVID — i.e. a
  sample chosen for estimation instability [source design].
  On our US multi-asset panel the robust modes beat TRP on Sharpe
  and vol over the FULL 2007-2026 window (see RESULTS) [observed] —
  but NOT in the paper's 2012-2024 window, where the edge vanishes.

WHEN IT DOESN'T:
  Calm, stable markets: the sample covariance is already good, the
  stress ratio sits near 1, the perturbation is near-constant across
  assets — robust RP collapses to plain RP with extra machinery, and
  any return difference is noise. Joint stock/bond bears (2022):
  variance inflation cannot fix a correlation regime where the "safe"
  sleeves fall WITH equities — the perturbed matrix still holds all
  nine assets, fully invested, so the drawdown passes through and
  the recovery is the slowest in the sample (see DRAWDOWN ANATOMY,
  Episode 1). Slow grinds with
  low daily vol: GARCH forecasts and the stress ratio both stay
  quiet while prices bleed.

PAPER-UNIQUE ITEMS:
  - The adaptive perturbation radius itself: robustness that is
    STATE-DEPENDENT (wide in stress, narrow in calm) rather than a
    fixed robustness budget. This is the paper's claimed novelty over
    Costa & Kwon (2020)-style fixed-uncertainty robust RP — and it is
    precisely the part that is paywalled and had to be inferred (D1).
  - The combination in one estimator: GARCH volatility forecasting +
    market state identification + factor-structured covariance, all
    feeding an ERC solve. No other library strategy combines these
    three (HRP uses sample covariance + clustering; downside RP uses
    semideviation; ROSAA uses shrinkage + risk budgeting, no GARCH,
    no perturbation).
  - NOTE: because the full text is unavailable, this list is what the
    ABSTRACT presents as unique; the paper may contain further
    specific items we cannot see. Mark "needs review" if the full
    text is ever obtained.

DRAWDOWN ANATOMY:
  - Episode 1 (worst) [observed, rrp_adaptive]: 2022 joint stock/bond
    bear — peak 2021-11-09 -> trough 2022-10-20, -20.52%, recovered
    2024-08-19 (~2.8 years peak-to-recovery, the longest underwater
    episode). Cause: rapid rate rises repricing both asset classes
    together. Mechanism: variance inflation cannot fix a correlation
    regime flip — the bond sleeves (IEF/TLT/LQD, ~59% of capital on
    average) fell alongside equities, and GARCH variances only rose
    after the losses had begun. The robust modes' MaxDD here is
    slightly WORSE than plain TRP's (-20.52% vs -20.39%): robustness
    bought vol/Sharpe, not drawdown protection, in this episode.
    Lesson: RRP diversifies ESTIMATED risk; a stock/bond correlation
    flip is a regime change in the estimates themselves.
  - Episode 2 [observed]: GFC — underwater-block peak 2008-05-20
    (a local high partway into the crisis) -> trough 2008-10-27,
    -15.26%, recovered 2008-12-18. Cause: global financial crisis.
    Mechanism: signals through 2007 were estimated on calm 2006-07
    data — GARCH forecast variances and the 63d/252d stress ratio
    had not yet repriced, so the book entered the crash with risk
    shares set by pre-crisis volatilities; the IEF/TLT/LQD capital
    (~59% on average) cushioned the fall but LQD credit and DBC
    commodities fell WITH equities. Lesson: a backward-looking
    covariance — robust or not — cannot see the first leg of a
    crash; the defense is in how fast it reprices, not foresight.
  - Episode 3 [observed dates; mechanism inferred]: COVID crash —
    peak 2020-02-21 -> trough 2020-03-19, -14.07%, recovered
    2020-07-15. Cause: pandemic shock, fastest crash in the sample.
    Mechanism [inferred]: the monthly cadence meant the Feb 2020
    signal (largely pre-crash vols) was held through most of the
    fall; the Mar/Apr signals — wider radius, GARCH-repriced
    variances — cut equity risk shares near the trough, which both
    limited further damage and slowed the initial rebound
    participation. Recovery took ~4 months from trough because the
    bond/gold risk shares paid throughout.
  - Full-window MaxDD by mode [observed]: rrp_adaptive -20.52%,
    rrp_fixed -20.51%, rrp_adaptive_2x -20.63%, trp_plain -20.39% —
    all four modes share the 2022 episode as their worst; the
    robust construction does NOT reduce MaxDD on this panel at all.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_robriskparity.py
    (this file; NOT in the paper map — sandbox builds are logged on
    promotion, not before).
  - Literature: docs/literature/web/li-ye-2026-robust-risk-parity/
    (source.md with the full sourcing log + verbatim abstract,
    paper-page.md page copy, paper-page.pdf PDF rendering of the
    capture). No publisher PDF exists to save — paywalled, no open
    version found (see source.md download attempts 1-5).
  - Data: repo panel data/taa_prices.csv (local cache; all 9 ETFs
    jointly valid from 2006-02-06). No new cache; nothing registered
    in data/ensure_cache.py.
  - Paper's claimed figures: NONE published in the abstract (only the
    qualitative claim that RRP beats TRP/EW/GMV/MaxRet/ERP on return,
    Sharpe, vol, MaxDD and Calmar, Chinese market 2012-2024).
  - Our definitive run (2026-10-20, data/taa_prices.csv md5
    76772b7ef04662b70d762a768ced5d81, daily, gross of costs,
    B.shift(1) execution, 237 monthly signals). NOTE on provenance:
    background-run output deliveries for this build arrived
    cross-talked with inconsistent numbers; the figures below are
    from a run whose output was redirected to a file, hash-stamped
    with the data file, and read back from disk — trust only these.
    Full window 2007-02-28 -> 2026-10-16:
      rrp_adaptive:    CAGR 5.40% / Sharpe 0.78 / Vol 7.10% /
                       MaxDD -20.52% / Calmar 0.26
      rrp_fixed:       CAGR 5.38% / Sharpe 0.77 / Vol 7.10% /
                       MaxDD -20.51% / Calmar 0.26
      rrp_adaptive_2x: CAGR 5.34% / Sharpe 0.77 / Vol 7.03% /
                       MaxDD -20.63% / Calmar 0.26
      trp_plain:       CAGR 5.32% / Sharpe 0.72 / Vol 7.60% /
                       MaxDD -20.39% / Calmar 0.26
    Paper window 2012-2024 (slice of the same run, rebased):
      rrp_adaptive:    CAGR 3.51% / Sharpe 0.53 / Vol 6.91% /
                       MaxDD -20.52% / Calmar 0.17
      rrp_fixed:       CAGR 3.51% / Sharpe 0.53 / Vol 6.91% /
                       MaxDD -20.51% / Calmar 0.17
      rrp_adaptive_2x: CAGR 3.47% / Sharpe 0.53 / Vol 6.86% /
                       MaxDD -20.63% / Calmar 0.17
      trp_plain:       CAGR 3.61% / Sharpe 0.53 / Vol 7.24% /
                       MaxDD -20.39% / Calmar 0.18
    Adaptive radius over the run: mean 0.193, range [0.088, 0.381]
    (the [0.05, 0.50] clips NEVER bind). Average rrp_adaptive
    weights: IEF 27.1%, LQD 18.8%, TLT 12.4%, GLD 8.3%, DBC 8.0%,
    SPY 7.9%, EFA 6.6%, VNQ 5.9%, EEM 5.0% — a bond-heavy ERC book,
    as expected when risk (not capital) is equalized.
    VERDICT: MIXED, leaning negative for the paper's claim as
    reconstructed here. Full-window, the robust construction earns
    a real but small edge over plain TRP on Sharpe (+0.06) and vol
    (-0.50pp) at equal Calmar — but NOT on MaxDD. On the paper's
    own 2012-2024 window the claimed dominance does NOT reproduce
    (CAGR and Calmar BELOW TRP, Sharpe tied, MaxDD worse, only vol
    better) — on a US multi-asset universe with an inferred radius
    rule, so this tests our reconstruction, not the paper's Chinese
    implementation. The ADAPTIVE radius — the paper's headline
    mechanism, here inferred (D1) — adds nothing over a fixed radius
    (rrp_fixed ~= rrp_adaptive everywhere; doubling the radius also
    changes almost nothing: performance is radius-INSENSITIVE in
    this formulation, and the radius never reaches its clips).
    CONFIDENCE: LOW (see SOURCE: abstract-only, core rule inferred,
    universe substituted). Do NOT promote without Maulin's explicit
    direction and, ideally, the full text.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above (especially SOURCE deviations D1-D7,
  PAPER-UNIQUE ITEMS, and WHERE TO FIND RESULTS); stale docs are
  worse than no docs; mark "needs review" over wrong. The radius
  rule (delta_t = clip(0.20 * stress_t, 0.05, 0.50)), the vol-of-vol
  perturbation loading, the 50/50 factor shrinkage and the GARCH
  specification are LABELED INFERENCES (D1, D2, D4), not paper text —
  if the full text is ever obtained, replace them with the paper's
  rules, re-run, and rewrite SOURCE / RESULTS before anything else.
"""

import os
from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from algo import Algo  # noqa: F401  (imported for style parity)
from result import AlgoResult  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))

# ---------------------------------------------------------------------------
# Per-algorithm parameters — the single place to update rules.
# ---------------------------------------------------------------------------
LOOKBACK = 252  # trading days of daily returns per signal (D5)
BASE_RADIUS = 0.20  # D1: delta_t = clip(BASE_RADIUS * stress, MIN, MAX)
RADIUS_MIN = 0.05
RADIUS_MAX = 0.50
RADIUS_FIXED = 0.20  # rrp_fixed: constant radius (adaptation control)
RADIUS_2X_CAP = 0.80  # rrp_adaptive_2x: delta_t = min(2 * adaptive, cap)
FACTOR_SHRINK = 0.50  # D4: Sigma_robust = 50% sample + 50% 1-factor
VOL_WINDOW = 21  # rolling window for vol-of-vol loading u_i
STRESS_FAST = 63  # D1: market-state vol ratio numerator window
COST_BPS = 0.0  # D5: gross of costs

# Ticker roles (per-algorithm convention): role -> ticker. D3 universe.
TICKERS = {
    "us_equity": "SPY",
    "intl_equity": "EFA",
    "em_equity": "EEM",
    "real_estate": "VNQ",
    "int_bonds": "IEF",
    "long_bonds": "TLT",
    "credit": "LQD",
    "gold": "GLD",
    "commodities": "DBC",
}
UNIVERSE = list(TICKERS.values())


def _load_panel() -> pd.DataFrame:
    """Daily closes for the 9-ETF universe from the repo price cache."""
    df = pd.read_csv(os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=["Date"] + UNIVERSE)
    df["Date"] = pd.to_datetime(df["Date"]).dt.tz_localize(None)
    df = df.drop_duplicates(subset="Date").sort_values("Date").set_index("Date")
    # Datetime convention: normalize the index to datetime64[ns]
    # (no merge_asof is performed; alignment is by reindex/ffill).
    df.index = pd.to_datetime(df.index).as_unit("ns")
    # Common valid period only — no zero-filling through warmup (D7).
    return df[UNIVERSE].replace(0, np.nan).dropna()


# ---------------------------------------------------------------------------
# Estimator core
# ---------------------------------------------------------------------------
def _garch11_forecast_var(r: np.ndarray) -> float:
    """One-step GARCH(1,1) forecast of daily variance (decimal returns).

    Fit by MLE (Nelder-Mead) on the window, in percent units for
    numerical conditioning. Falls back to an EWMA (IGARCH) variance
    recursion if the fit is invalid — never silently: the fallback is
    the same recursion with alpha+beta = 1.
    """
    x = np.asarray(r, dtype=float) * 100.0
    var0 = float(np.var(x))

    def _nll(p):
        omega, alpha, beta = p
        if omega <= 1e-8 or alpha < 0 or beta < 0 or alpha + beta >= 0.999:
            return 1e10
        v = var0
        tot = np.log(v) + x[0] ** 2 / v
        for i in range(1, len(x)):
            v = omega + alpha * x[i - 1] ** 2 + beta * v
            if v <= 0:
                return 1e10
            tot += np.log(v) + x[i] ** 2 / v
        return 0.5 * tot

    try:
        res = minimize(
            _nll, x0=[0.02, 0.06, 0.90], method="Nelder-Mead", options={"maxiter": 300, "xatol": 1e-4, "fatol": 1e-4}
        )
        omega, alpha, beta = (float(v) for v in res.x)
        if omega <= 0 or alpha < 0 or beta < 0 or alpha + beta >= 0.999:
            raise ValueError("invalid GARCH parameters")
        v = var0
        for i in range(1, len(x)):
            v = omega + alpha * x[i - 1] ** 2 + beta * v
        return float((omega + alpha * x[-1] ** 2 + beta * v) / 10000.0)
    except Exception:
        lam = 0.94
        v = float(np.var(r))
        for val in r:
            v = lam * v + (1.0 - lam) * float(val) ** 2
        return float(v)


def _robust_covariance(window: pd.DataFrame):
    """Factor-shrunk covariance with GARCH forecast variances (D4).

    Returns (cov_forecast, corr): the correlation matrix of the
    50/50 sample/1-factor shrunk covariance, re-scaled so each asset's
    variance is its GARCH(1,1) one-step forecast.
    """
    R = window.values
    sample = np.cov(R, rowvar=False)
    # Single factor = equal-weight universe portfolio.
    mkt = R.mean(axis=1)
    X = np.column_stack([np.ones(len(mkt)), mkt])
    beta, *_ = np.linalg.lstsq(X, R, rcond=None)
    resid = R - X @ beta
    factor = np.outer(beta[1], beta[1]) * float(np.var(mkt, ddof=1)) + np.diag(np.var(resid, axis=0, ddof=1))
    shrunk = (1.0 - FACTOR_SHRINK) * sample + FACTOR_SHRINK * factor
    d = np.sqrt(np.diag(shrunk))
    corr = np.clip(shrunk / np.outer(d, d), -1.0, 1.0)
    np.fill_diagonal(corr, 1.0)
    fc = np.array([_garch11_forecast_var(R[:, i]) for i in range(R.shape[1])])
    sd = np.sqrt(np.maximum(fc, 1e-12))
    return corr * np.outer(sd, sd), corr


def _perturb_covariance(cov_fc: np.ndarray, corr: np.ndarray, window: pd.DataFrame, delta: float) -> np.ndarray:
    """Variance perturbation (D1/D2): inflate asset i's variance by
    (1 + delta * u_i), u_i = vol-of-vol normalized to mean 1 across
    assets; correlations preserved, so the result is PSD."""
    if delta <= 0:
        return cov_fc
    roll_vol = window.rolling(VOL_WINDOW).std()
    vov = roll_vol.std().values
    vov = vov / np.nanmean(vov)
    var = np.diag(cov_fc) * (1.0 + float(delta) * vov)
    sd = np.sqrt(var)
    return corr * np.outer(sd, sd)


def _erc_weights(cov: np.ndarray) -> np.ndarray:
    """Equal-risk-contribution weights via the log-barrier formulation:
    min 0.5*w'Sigma*w - sum_i (1/N)*log(w_i), w >= 0, then normalize."""
    cov = np.asarray(cov, dtype=float)
    n = len(cov)
    b = np.full(n, 1.0 / n)

    def _fg(w):
        Sw = cov @ w
        wc = np.maximum(w, 1e-12)
        return (0.5 * w @ Sw - float(np.sum(b * np.log(wc))), Sw - b / wc)

    x0 = 1.0 / np.sqrt(np.diag(cov))
    x0 = x0 / x0.sum()
    # NOTE: no upper bound — the log-barrier optimum's SCALE is
    # 1/sqrt(w'Sigma*w) (>> 1 for daily covariances); only its
    # direction matters for ERC, and we normalize to sum 1 below.
    # (An earlier draft capped w at 1.0 and silently broke the solve;
    # unit check: diagonal Sigma must give inverse-vol weights and
    # relative risk contributions equal to 1/N within ~1e-5.)
    res = minimize(
        lambda w: _fg(w), x0, jac=True, method="L-BFGS-B", bounds=[(1e-8, None)] * n, options={"maxiter": 500}
    )
    w = np.clip(res.x, 0.0, None)
    return w / w.sum()


# ---------------------------------------------------------------------------
# Monthly signals (computed once, shared by all modes — the GARCH fits
# dominate the runtime and are mode-independent)
# ---------------------------------------------------------------------------
@lru_cache(maxsize=1)
def _monthly_signals():
    """Month-end ERC weights per mode + the adaptive radius series.

    Returns (weights: {mode: DataFrame}, deltas: Series, prices).
    No signal is emitted until every asset has LOOKBACK complete daily
    returns (D7).
    """
    prices = _load_panel()
    rets = prices.pct_change()
    month_ends = prices.groupby(prices.index.to_period("M")).tail(1).index
    rows = {m: [] for m in ROBRISKPARITY_MODE_REGISTRY}
    dates, deltas = [], []
    for t in month_ends:
        hist = rets.loc[:t].tail(LOOKBACK)
        if len(hist) < LOOKBACK or hist.isna().any().any():
            continue  # warmup: no position, no zero-filling
        # Market state (D1): 63d vs 252d vol of the EW universe portfolio.
        ew = hist.mean(axis=1)
        stress = float(ew.tail(STRESS_FAST).std() / ew.std())
        delta_ad = float(np.clip(BASE_RADIUS * stress, RADIUS_MIN, RADIUS_MAX))
        cov_fc, corr = _robust_covariance(hist)
        cov_sample = np.cov(hist.values, rowvar=False)
        sig = {
            "rrp_adaptive": _perturb_covariance(cov_fc, corr, hist, delta_ad),
            "rrp_fixed": _perturb_covariance(cov_fc, corr, hist, RADIUS_FIXED),
            "rrp_adaptive_2x": _perturb_covariance(cov_fc, corr, hist, min(2.0 * delta_ad, RADIUS_2X_CAP)),
            "trp_plain": cov_sample,
        }
        for mode, cov in sig.items():
            rows[mode].append(_erc_weights(cov))
        dates.append(t)
        deltas.append(delta_ad)
    weights = {m: pd.DataFrame(np.array(v), index=pd.DatetimeIndex(dates), columns=UNIVERSE) for m, v in rows.items()}
    return weights, pd.Series(deltas, index=pd.DatetimeIndex(dates)), prices


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------
ROBRISKPARITY_MODE_REGISTRY = {
    "rrp_adaptive": {
        "label": "Robust risk parity, adaptive radius (Li & Ye 2026, abstract reconstruction)",
        "tickers": dict(TICKERS),
        "radius": "adaptive",
        "citation": (
            "Li & Ye (2026) RRP: ERC on factor-shrunk, GARCH-scaled "
            "covariance, perturbed by delta_t = clip(0.20 * 63d/252d "
            "EW vol ratio, 0.05, 0.50) x vol-of-vol loadings. "
            "Radius rule LABELED INFERENCE (D1)."
        ),
    },
    "rrp_fixed": {
        "label": "Robust risk parity, fixed radius 0.20 (adaptation control)",
        "tickers": dict(TICKERS),
        "radius": "fixed",
        "citation": (
            "Same robust covariance + perturbation as rrp_adaptive "
            "but delta = 0.20 constant: isolates the value of "
            "radius adaptation."
        ),
    },
    "rrp_adaptive_2x": {
        "label": "Robust risk parity, adaptive radius x2 (radius sensitivity)",
        "tickers": dict(TICKERS),
        "radius": "adaptive_2x",
        "citation": (
            "Radius-sensitivity variant: delta_t = min(2 x adaptive, 0.80); everything else identical to rrp_adaptive."
        ),
    },
    "trp_plain": {
        "label": "Traditional risk parity control (plain ERC, sample covariance)",
        "tickers": dict(TICKERS),
        "radius": "none",
        "citation": (
            "Paper's TRP comparator: ERC on the raw 252d sample "
            "covariance — no shrinkage, no GARCH, no perturbation. "
            "The robustness value is rrp_* minus this mode."
        ),
    },
}

MODE_REGISTRY = ROBRISKPARITY_MODE_REGISTRY


@dataclass
class RobRPResults:
    B: pd.DataFrame  # daily weights, decided at t, applied from t+1
    B_monthly: pd.DataFrame  # weights at month-end signal dates
    X: pd.DataFrame  # gross daily gross-return factors (1 + r)
    equity: pd.Series  # gross equity curve
    deltas: pd.Series = None  # adaptive radius at signal dates
    meta: dict = field(default_factory=dict)


class RobRiskParity(Algo):
    """Li & Ye (2026) robust risk parity — abstract-only reconstruction.

    Monthly ERC on a factor-shrunk, GARCH-scaled covariance, perturbed
    by a market-state-adaptive radius loaded on vol-of-vol (D1-D4).
    """

    def __init__(self, mode="rrp_adaptive", **kwargs):
        super().__init__(min_history_days=LOOKBACK + 30, **kwargs)
        if mode not in ROBRISKPARITY_MODE_REGISTRY:
            raise ValueError(f"Unknown robriskparity mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "RobRiskParity":
        key = mode if mode in ROBRISKPARITY_MODE_REGISTRY else mode.lower()
        if key not in ROBRISKPARITY_MODE_REGISTRY:
            raise ValueError(f"Unknown robriskparity mode: {mode}")
        kwargs.pop("mode", None)
        return RobRiskParity(mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> RobRPResults:
        weights, deltas, prices = _monthly_signals()
        Bm = weights[self.mode]
        # Daily execution: month-end weights held through the month,
        # applied from the next trading day (B.shift(1), D7).
        B = Bm.reindex(prices.index, method="ffill").loc[Bm.index[0] :]
        Be = B.shift(1).fillna(0.0)
        rets = prices.pct_change().reindex(Be.index)
        port = (Be * rets).sum(axis=1)
        if COST_BPS:
            port = port - B.diff().abs().sum(axis=1).fillna(0.0) * COST_BPS
        equity = (1.0 + port.fillna(0.0)).cumprod()
        X = prices.pct_change().add(1.0).reindex(Be.index)
        meta = {
            "n_signals": len(Bm),
            "avg_weights": {c: float(v) for c, v in Bm.mean().items()},
            "delta_mean": float(deltas.mean()),
            "delta_min": float(deltas.min()),
            "delta_max": float(deltas.max()),
        }
        return RobRPResults(B=Be, B_monthly=Bm, X=X, equity=equity, deltas=deltas, meta=meta)


__all__ = ["RobRiskParity", "ROBRISKPARITY_MODE_REGISTRY", "RobRPResults", "MODE_REGISTRY"]


# ---------------------------------------------------------------------------
# Validation / reporting
# ---------------------------------------------------------------------------
def _stats(eq: pd.Series) -> dict:
    eq = eq / eq.iloc[0]
    n = len(eq)
    yrs = n / 252.0
    r = eq.pct_change().dropna()
    return {
        "start": eq.index.min().date(),
        "end": eq.index.max().date(),
        "cagr": float(eq.iloc[-1] ** (1.0 / yrs) - 1.0),
        "sharpe": float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0,
        "vol": float(r.std() * np.sqrt(252.0)),
        "maxdd": float((eq / eq.cummax() - 1.0).min()),
        "calmar": float((eq.iloc[-1] ** (1.0 / yrs) - 1.0) / abs((eq / eq.cummax() - 1.0).min())),
    }


def _dd_episodes(eq: pd.Series, top: int = 3) -> list:
    """Top peak->trough episodes from contiguous underwater periods.

    Returns [(peak_date, trough_date, depth, recovery_date|None)],
    sorted by depth (worst first)."""
    eq = eq / eq.iloc[0]
    peak_val = eq.cummax()
    underwater = eq < peak_val * (1.0 - 1e-12)
    out = []
    i, idx = 0, eq.index
    while i < len(idx):
        if not underwater.iloc[i]:
            i += 1
            continue
        j = i
        while j + 1 < len(idx) and underwater.iloc[j + 1]:
            j += 1
        # Block i..j is underwater; its peak is the last high before i.
        peak_date = idx[i - 1] if i > 0 else idx[0]
        block = eq.iloc[i : j + 1]
        trough_date = block.idxmin()
        depth = float(eq.loc[trough_date] / eq.loc[peak_date] - 1.0)
        after = eq.loc[trough_date:]
        rec = after[after >= eq.loc[peak_date]]
        out.append((peak_date.date(), trough_date.date(), depth, rec.index[0].date() if len(rec) else None))
        i = j + 1
    return sorted(out, key=lambda e: e[2])[:top]


def run_all_modes(verbose: bool = True) -> dict:
    out = {}
    for mode in ROBRISKPARITY_MODE_REGISTRY:
        res = RobRiskParity.from_registry(mode).run()
        s = _stats(res.equity)
        sub = res.equity.loc["2012-01-01":"2024-12-31"]
        s12 = _stats(sub) if len(sub) > 50 else None
        out[mode] = (res, s, s12)
        if verbose:
            print(
                f"{mode:16s} {s['start']}->{s['end']} CAGR={s['cagr']:.2%} "
                f"Sharpe={s['sharpe']:.2f} Vol={s['vol']:.2%} "
                f"MaxDD={s['maxdd']:.2%} Calmar={s['calmar']:.2f}"
            )
            if s12:
                print(
                    f"{'':16s} 2012-2024: CAGR={s12['cagr']:.2%} "
                    f"Sharpe={s12['sharpe']:.2f} Vol={s12['vol']:.2%} "
                    f"MaxDD={s12['maxdd']:.2%} Calmar={s12['calmar']:.2f}"
                )
    if verbose:
        res = out["rrp_adaptive"][0]
        print(
            f"adaptive delta: mean={res.meta['delta_mean']:.3f} "
            f"min={res.meta['delta_min']:.3f} max={res.meta['delta_max']:.3f} "
            f"signals={res.meta['n_signals']}"
        )
        print("avg weights rrp_adaptive:", {k: round(v, 3) for k, v in res.meta["avg_weights"].items()})
        print("DD episodes rrp_adaptive:")
        for pk, tr, dep, rec in _dd_episodes(res.equity):
            print(f"  peak {pk} -> trough {tr}: {dep:.2%}, recovered {rec}")
        print(
            "Paper claim (qualitative, no numbers published): RRP beats "
            "TRP/EW/GMV/MaxRet/ERP on return, Sharpe, vol, MaxDD, Calmar "
            "(Chinese market, 2012-2024)."
        )
    return out


if __name__ == "__main__":
    run_all_modes()
