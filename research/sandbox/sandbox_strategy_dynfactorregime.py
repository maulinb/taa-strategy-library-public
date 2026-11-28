#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Tai, Leung & Jimenez, "Dynamic Factor Allocation via
    Momentum-Based Regime Switching", SSRN 6224058, 28 pp.
    (Working draft, March 3, 2026; Stashaway, Hong Kong).
    Uploaded PDF verified complete: 28 pages, 11,735,047 bytes,
    clean text extraction through p. 28 References, md5
    b147208ebafe4986248ff7a852ba7821; byte-identical copy at
    docs/literature/tai_leung_jimenez_dynamic_factor_2026/
    tai_leung_jimenez_dynamic_factor_ssrn6224058.pdf with
    source.md.
  - History: this paper was previously REJECTED in the library
    as rules-not-published (only the abstract + a
    tradingstrategy.ai summary were available). The full text
    DOES disclose the previously-missing rules: both
    hyperparameters (60-day EWMA halflifes), the trend-signal
    definition, the Bull/Bear threshold (0), and the ETF
    universe. What it still does NOT disclose is the
    Black-Litterman internals (tau, covariance estimator,
    risk aversion, numeric tracking-error limit) — see
    "Still undisclosed" in source.md and deviations R1-R4
    below. This build is therefore a LABELED RECONSTRUCTION:
    paper-faithful signal + textbook Black-Litterman with
    stated defaults, NOT a verbatim replication of the
    paper's optimizer.
  - What the paper implemented (Secs. 4-5, Tables 1-5):
    Universe: five US equity factors via MSCI/Russell index
    proxies, implemented with ETFs — Value VLUE, Size SIZE,
    Momentum MTUM, Quality QUAL, Growth IWF (Russell 1000
    Growth). Estimated betas to market 0.96-1.06 (Table 1).
    Active return: factor return less market (S&P 500) return,
    on a beta = 1 assumption.
    Signal (Sec. 4.2, identical hyperparameters all factors):
      1. Trend mu_t = EWMA of daily active returns, halflife
         60 trading days.
      2. Z_t = (mu_t - expanding mean of mu) / (expanding SD
         of mu) — expanding window, so no rolling-lookback
         parameter exists.
      3. Smooth Z with a second EWMA, halflife 60 days.
      4. Bull if smoothed Z >= 0, Bear if smoothed Z < 0.
    Portfolio (Sec. 5.3): long-only factor exposures.
    Black-Litterman views of +5% annualized in Bull regimes
    and -5% annualized in Bear regimes (deliberately NOT
    fitted historical regime means). Regularization: a
    tracking-error constraint vs the equal-weighted factor
    portfolio and a 50% maximum weight per factor.
    Optimization re-run whenever any factor's regime changes.
    Backtest assumptions (Sec. 5.4): one-way costs 5 bps,
    execution lag 1 trading day, rebalance lag 5 trading days.
  - Paper headline numbers (Table 4, 1998-2025):
    Factor timing 12.98% ann. return / 19.54% vol / Sharpe
    0.66 / Sortino 0.84 / Calmar 0.25 / MaxDD -52.17% /
    monthly win rate 64.67% / time to recovery 40.3 months /
    avg annual turnover 3.12x — vs equal-weighted factors
    11.26% / 19.20% / 0.59 / 0.74 / 0.21 / -53.79% / 64.97% /
    42.4 months / 0.00x. Monthly outperformance vs EW 54.9%
    of months; calendar-year outperformance 78.6% of years.
    Alternative hyperparameters (Table 5, 20/20 days):
    11.42% / 19.47% / 0.59 / -55.30% / turnover 10.86x — no
    better than EW once turnover bites.
    Regime stats (Table 2, 1-day lagged signals, ann. active
    returns Bull vs Bear): Value +0.43% vs -0.54%
    (p = 0.0184), Size +2.11% vs -2.09% (p = 0.0004), Momentum
    +3.47% vs +1.62% (p = 0.0239), Quality +1.74% vs +0.71%
    (p = 0.0374), Growth +2.28% vs -1.12% (p = 0.0001).
  - Our deviations / choices (all labeled, none hidden):
    (D1) ETF closes, not MSCI/Russell indices: the paper's
    1998-2025 headline uses the underlying indices (history
    to the 1990s); the ETFs only exist from 2013. Our window
    is therefore ~2014-2026, not 1998-2025, and absolute
    numbers are NOT comparable to Table 4 — only the gap vs
    our own EW mode on the same window is. This is the
    largest structural gap vs the paper.
    (D2) MONTHLY month-end signals, not event-driven
    re-optimization: the paper re-runs the optimizer whenever
    any factor's regime changes (a daily-signal rule); the
    library convention is monthly month-end signals. Our
    weights therefore update at most monthly, which should
    REDUCE turnover vs the paper's event-driven rule, not
    increase it.
    (D3) Execution: month-end signal effective the next
    trading day (T+1, library convention), approximating the
    paper's 1-day execution lag. The paper's additional
    5-day rebalance lag is NOT modeled (it would delay every
    rebalance by a week with no disclosed interaction with
    the monthly signal dates); costs are reported net of
    5 bps one-way in the standalone run.
    (D4) Expanding-window burn-in: the paper states no
    first-signal date. We require 252 trading days of common
    factor history before the first monthly signal, so early
    expanding z-scores (computed on a handful of points) do
    not drive weights. First signal ~Jul 2014.
    (D5) Yahoo adjusted closes from data/taa_prices.csv
    (total-return closes) stand in for the paper's index/ETF
    series; the paper's ETF backtest notes ~15-20 bps/yr
    expense-ratio drag, which Yahoo adjusted closes do NOT
    deduct — our gross figures are therefore flattered by
    roughly that amount vs a live ETF implementation.
    (R1) BLACK-LITTERMAN RECONSTRUCTION (paper undisclosed):
    textbook He-Litterman with tau = 0.05, risk aversion
    delta = 2.5, prior Pi = delta * Sigma * w_EW, P =
    identity, Q = +/-5% annualized, Omega = tau * diagonal
    of Sigma (annualized, trailing-252-trading-day sample
    covariance of daily factor total returns). These are
    standard textbook defaults, NOT the paper's parameters.
    (R2) NO numeric tracking-error cap is applied: the paper
    states a TE constraint vs EW but gives no number, and
    inventing one would fake precision. Realized TE vs EW is
    reported in the standalone run instead.
    (R3) The +/-5% views are read as ABSOLUTE views on each
    factor (P = identity), the natural reading of Sec. 5.3;
    the paper does not say whether they are vs market/EW.
    (R4) EWMA recursion uses pandas ewm(halflife, adjust =
    False) (standard recursive EWMA); the paper does not
    specify adjust=True/False, and the difference is second
    order at halflife 60.
  - Validation: see WHERE TO FIND RESULTS (standalone run
    2026-10-24; verdict PARTIAL — portfolio ordering and
    turnover ordering replicate, but the regime-timing
    mechanism does not validate at the monthly horizon on
    the ETF window, and absolute Table 4 numbers cannot be
    matched because the ETF window (D1) covers a different
    era).

ALGORITHM INTUITION:
  Factor returns persist: a factor that has recently beaten
  the market tends to keep beating it for months, and one
  that has lagged tends to keep lagging. The paper's bet is
  that this persistence is slow-moving enough that a heavily
  smoothed trend — a 60-day EWMA of daily active returns,
  normalized against its own entire history and smoothed
  again over 60 days — can tell Bull from Bear without
  whipsawing. The z-score step matters because raw trends
  are not comparable across factors or eras: dividing by the
  expanding standard deviation turns "how strong is this
  trend" into "how strong relative to everything this factor
  has ever done". The threshold is exactly zero — no tuned
  hurdle — so the regime is just "trend above its own
  historical average or below it". Black-Litterman then
  translates the five binary regimes into weights without
  trusting noisy historical regime means: every Bull gets the
  same +5% view, every Bear the same -5% view, and the
  optimizer, anchored to equal weights and capped at 50%,
  tilts toward Bulls only as far as the covariance structure
  justifies. The edge, if any, comes from upside capture in
  Bull regimes (the paper's profit factor rises while its
  win rate does not), not from calling tops.

WHEN IT WORKS:
  When factor momentum is strong and directional — the
  paper's outperformance concentrates in 2020 coming out of
  the COVID drawdown and in the recent AI/Mag-7-driven
  growth/momentum run, when a few factors trend hard for
  months. It also works as a volatility-controlled tilt
  rather than a concentrated bet: the 50% cap and EW anchor
  keep the portfolio close to the market-like factor basket
  (all betas ~1), so the timing adds return without adding
  much vol (paper: 19.54% vs 19.20% EW).

WHEN IT DOESN'T:
  When factor momentum chops sideways with no direction —
  the paper's named failure is 2021, when the value factor
  whipsawed, regimes were misidentified, and relative
  drawdowns were larger than usual. Expanding-window
  z-scores are also slow to adapt to structural change
  (paper's own limitation): after a genuine regime break,
  the historical mean drags the z-score, so the signal
  lags turning points by design. At short halflifes (20/20)
  the signal whipsaws so much that turnover (10.86x) eats
  the entire edge (paper Table 5). And in factor-neutral
  eras the tilt earns nothing while still paying turnover.

PAPER-UNIQUE ITEMS:
  - Exactly two hyperparameters, both 60 trading days, and
    both are EWMA HALFLIFES (not rolling lookbacks): trend
    smoothing and z-score smoothing. The expanding window
    for the z-score deliberately avoids a third parameter.
  - Beta = 1 active returns: factor minus S&P 500, not
    beta-adjusted, despite estimated betas of 0.96-1.06.
  - Threshold exactly 0 on the smoothed z-score — Bull is
    "above own historical average trend", nothing more.
  - Homogeneous hyperparameters across all five factors —
    no per-factor tuning, explicitly to limit overfitting.
  - Views are FIXED at +/-5% annualized, not estimated from
    historical Bull/Bear means (which the paper calls noisy
    and a poor forecast despite being directionally right).
  - 50% single-factor cap + TE constraint vs EW (numeric TE
    limit undisclosed — R2) + re-optimization on ANY regime
    change (not on a calendar — adapted to monthly here, D2).
  - The 20/20 alternative is a published negative: better
    regime discrimination in-sample, worse live performance
    once turnover is charged — the paper's own argument for
    60/60 as a "reasonable compromise".

DRAWDOWN ANATOMY:
  - Reported by source: no dated drawdown episodes are
    published. Full-period MaxDD -52.17% (timing) vs -53.79%
    (EW), time to recovery 40.3 vs 42.4 months (Table 4) —
    i.e. the strategy's drawdown is essentially the equity
    market's drawdown (all factors beta ~1, long-only), and
    timing shaves only ~1.6pp off it. [reported by source]
  - Reported by source (narrative): 2021 value-factor chop
    caused regime misidentification and larger RELATIVE
    drawdowns vs EW — a relative, not absolute, drawdown
    episode: the portfolio stayed equity-exposed while its
    tilts pointed the wrong way. [reported by source]
  - Episode (observed in our replication): headline mode
    MaxDD -34.65%, peak 2020-02-19 -> trough 2020-03-23 —
    the COVID crash, shared by all modes (EW -35.54% over
    the same dates). Timing shaved only ~0.9pp off the
    crash drawdown, exactly as the paper's full-period
    numbers imply (timing cannot dodge a market crash; it
    is always ~100% long equity factors). The 50% cap binds
    on 1,293 of 3,071 holding days in the headline mode —
    the BL posterior frequently wants more concentration
    than the paper's cap allows. [observed in our
    replication]
  - Lesson (inferred, not observed): because the portfolio
    is always ~100% long equity factors, factor timing
    cannot dodge a market crash — it can only tilt within
    it. Any drawdown protection claim for this strategy
    would be false; its MaxDD will always look like the
    market's MaxDD, and the timing edge lives in recovery
    shape (profit factor), not in drawdown avoidance.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_dynfactorregime.py
    (this file).
  - Spec: docs/specs/dynfactorregime.md.
  - Literature: docs/literature/tai_leung_jimenez_dynamic_factor_2026/
    (verified PDF + source.md).
  - Data: data/taa_prices.csv via ensure_cache (registered
    builder data/pull_taa_prices.py); Yahoo adjusted closes
    for VLUE/SIZE/MTUM/QUAL/IWF/SPY, common valid from
    2013-07-18 (QUAL inception).
  - Paper numbers (see SOURCE): Table 4 headline 12.98% /
    19.54% / Sharpe 0.66 / MaxDD -52.17% / turnover 3.12x vs
    EW 11.26% / 19.20% / 0.59 / -53.79% / 0.00x
    (1998-2025, MSCI/Russell indices); Table 5 (20/20)
    11.42% / 19.47% / 0.59 / -55.30% / 10.86x.
  - Our standalone run 2026-10-24 (repo ETF panel, gross
    unless noted, T+1, monthly month-end signals,
    2014-08-01 -> 2026-10-16, 147 monthly signals):
      dynfactorregime_bl6060: CAGR 14.04% / vol 17.93% /
        Sharpe(daily) 0.83 / CAGR/vol 0.78 / MaxDD -34.65%
        (2020-02-19 -> 2020-03-23); turnover 1.03x/yr;
        net-of-5bps CAGR 13.98%. Vs EW on the same window:
        +0.29pp CAGR, monthly win 50.0% (73/146),
        calendar-year win 58.3% (7/12), cumulative
        relative +3.12%, realized TE 2.38%/yr.
      dynfactorregime_bl2020: CAGR 13.57% / vol 18.24% /
        Sharpe(daily) 0.79 / CAGR/vol 0.74 / MaxDD -33.41%;
        turnover 2.80x/yr; net CAGR 13.42%. Vs EW: -0.18pp
        CAGR, monthly win 47.3% (69/146), calendar-year
        win 58.3% (7/12), cumulative relative -1.86%,
        realized TE 3.39%/yr.
      dynfactorregime_ew: CAGR 13.75% / vol 17.96% /
        Sharpe(daily) 0.81 / CAGR/vol 0.77 / MaxDD -35.54%.
    Ordering replicates the paper's: 60/60 > EW > 20/20 on
    CAGR, and 20/20 turnover (2.80x) >> 60/60 turnover
    (1.03x) — but magnitudes are far smaller than Table 4
    (paper gap +1.72pp vs ours +0.29pp; paper cal-year hit
    78.6% vs ours 58.3%; paper turnover 3.12x vs ours 1.03x,
    the monthly adaptation D2 dampening turnover).
    Regime-level check (monthly horizon, same window):
    next-month active return (factor - SPY) averages
    -0.01%/mo in Bull months vs +0.03%/mo in Bear months
    (60/60; n = 520 Bull / 215 Bear factor-months) — i.e.
    NO monthly predictive separation, unlike the paper's
    daily 1-day-lag Table 2. The small portfolio edge on
    this window therefore looks like a persistent tilt
    (QUAL Bull 99.9% of days, IWF 85.7% — a growth/quality
    tilt through a growth-led era) rather than validated
    regime timing. This monthly diagnostic is NOT a direct
    falsification of the paper's daily-regime result, but
    it blocks any stronger verdict.
    VERDICT: PARTIAL. Signal construction is paper-faithful
    and the portfolio ordering + turnover ordering replicate,
    but the regime-timing mechanism does not validate at
    the monthly horizon on ETF data, and the absolute Table 4
    numbers are unreachable on the ETF window (D1). Do not
    promote on this evidence alone.
  - Paper map row: added only if/when promoted to
    strategy_dynfactorregime.py (do NOT edit
    data/paper_algorithm_map.csv from the sandbox).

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

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: E402  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402

# Paper Sec. 4.2: both EWMA halflifes 60 trading days; Table 5 alt 20/20.
HALFLIFE_HEADLINE = 60.0
HALFLIFE_ALT = 20.0
VIEW_BULL = 0.05  # paper Sec. 5.3: +5% annualized view in Bull regimes
VIEW_BEAR = -0.05  # paper Sec. 5.3: -5% annualized view in Bear regimes
MAX_WEIGHT = 0.50  # paper Sec. 5.3: 50% maximum weight per factor
MIN_HISTORY_DAYS = 252  # D4: burn-in before first signal (paper silent)
COV_WINDOW = 252  # R1: trailing covariance window (paper undisclosed)
TAU = 0.05  # R1: Black-Litterman tau (paper undisclosed)
DELTA = 2.5  # R1: risk aversion (paper undisclosed)
COST_ONE_WAY = 0.0005  # paper Sec. 5.4: 5 bps one-way

FACTORS = ["value", "size", "momentum", "quality", "growth"]


def _load_panel(panel_file: str) -> pd.DataFrame:
    """Daily adjusted closes for the five factor ETFs + SPY.

    Fails loudly (via ensure_cache, fatal) if the cache is missing
    and its builder fails — never silently degrades.
    """
    path = ensure_cache(panel_file)
    tickers = ["VLUE", "SIZE", "MTUM", "QUAL", "IWF", "SPY"]
    df = pd.read_csv(path, index_col=0, parse_dates=True, usecols=["Date"] + tickers)
    df = df.sort_index()
    # Weekday grid only (the union panel keeps weekend rows; the
    # runner drops them in-memory). Trim to the common valid period
    # (QUAL starts 2013-07-18, the binding inception).
    df = df[df.index.dayofweek < 5].dropna()
    if len(df) < MIN_HISTORY_DAYS + 30:
        raise RuntimeError(
            f"dynfactorregime: only {len(df)} common valid days in "
            f"{panel_file} — need >{MIN_HISTORY_DAYS + 30} "
            "(regenerate with data/pull_taa_prices.py via ensure_cache)"
        )
    return df


def _compute_regimes(close: pd.DataFrame, halflife: float) -> pd.DataFrame:
    """Paper Sec. 4.2 signal, daily: smoothed-z regime per factor.

    Active return = factor return - SPY return (beta = 1).
    mu = EWMA(halflife) of active returns; Z = (mu - expanding
    mean(mu)) / expanding SD(mu); smoothed Z = EWMA(halflife)
    of Z; Bull iff smoothed Z >= 0.
    Returns a boolean DataFrame (True = Bull) on factor columns.
    """
    rets = close.pct_change(fill_method=None)
    active = rets[["VLUE", "SIZE", "MTUM", "QUAL", "IWF"]].sub(rets["SPY"], axis=0)
    mu = active.ewm(halflife=halflife, adjust=False).mean()
    exp_mean = mu.expanding(min_periods=2).mean()
    exp_std = mu.expanding(min_periods=2).std(ddof=1)
    z = (mu - exp_mean) / exp_std
    z_clean = z.dropna(how="all")
    smoothed = z_clean.ewm(halflife=halflife, adjust=False).mean()
    smoothed = smoothed.reindex(close.index)
    return smoothed >= 0


def _bl_weights(rets: pd.DataFrame, signal_idx: int, bull: pd.Series, tickers: list) -> pd.Series:
    """Textbook Black-Litterman (R1-R3) for one month-end signal.

    Annualized trailing-252-day sample covariance of daily factor
    total returns; prior Pi = delta * Sigma * w_EW; P = I,
    Q = +/-5% ann.; Omega = tau * diag(Sigma). Posterior mean via
    the standard closed form; weights = (delta Sigma)^-1 M,
    clipped to [0, 0.50] and renormalized (iterative capping).
    """
    window = rets.iloc[max(0, signal_idx - COV_WINDOW + 1) : signal_idx + 1]
    window = window[tickers]
    if len(window) < 126:
        return pd.Series(0.2, index=tickers)
    sigma = window.cov().values * 252.0
    sigma = sigma + np.eye(len(tickers)) * 1e-10  # ridge for PSD safety
    w_ew = np.full(len(tickers), 1.0 / len(tickers))
    pi = DELTA * sigma @ w_ew
    q = np.array([VIEW_BULL if bull[t] else VIEW_BEAR for t in tickers])
    omega = np.diag(TAU * np.diag(sigma))
    tau_sig_inv = np.linalg.inv(TAU * sigma)
    omega_inv = np.linalg.inv(omega)
    post_cov_inv = tau_sig_inv + omega_inv
    try:
        post_mean = np.linalg.solve(post_cov_inv, tau_sig_inv @ pi + omega_inv @ q)
        w_raw = np.linalg.solve(DELTA * sigma, post_mean)
    except np.linalg.LinAlgError:
        w_raw = w_ew.copy()
    # Cap-and-redistribute (NOT clip-and-renormalize, which oscillates
    # to a weight of 1.0 when only one factor survives clipping):
    # clip to [0, 0.50], then hand the shortfall to uncapped factors
    # in proportion to their clipped weights — or equally if none
    # survives — until weights sum to 1 with none above the cap.
    w = np.clip(w_raw, 0.0, MAX_WEIGHT)
    if w.sum() <= 0:
        return pd.Series(0.2, index=tickers)
    for _ in range(100):
        shortfall = 1.0 - w.sum()
        if abs(shortfall) < 1e-12:
            break
        uncapped = w < MAX_WEIGHT - 1e-12
        if not uncapped.any():
            return pd.Series(0.2, index=tickers)
        base = np.where(uncapped, w, 0.0)
        if base.sum() <= 0:
            w[uncapped] += shortfall / uncapped.sum()
        else:
            w = w + shortfall * base / base.sum()
        w = np.clip(w, 0.0, MAX_WEIGHT)
    w = w / w.sum()
    assert w.max() <= MAX_WEIGHT + 1e-9, "dynfactorregime cap failed"
    return pd.Series(w, index=tickers)


def _month_end_signals(close: pd.DataFrame, regimes: pd.DataFrame):
    """Month-end trading days with >= MIN_HISTORY_DAYS of history."""
    month_ends = close.groupby(close.index.to_period("M")).tail(1).index
    out = []
    positions = {d: i for i, d in enumerate(close.index)}
    for d in month_ends:
        if positions[d] >= MIN_HISTORY_DAYS and regimes.loc[d].notna().all():
            out.append(d)
    return out


DYNFREGIME_MODE_REGISTRY = {
    "dynfactorregime_bl6060": {
        "label": "Paper headline: 60/60-day EWMA halflifes, "
        "Black-Litterman (reconstructed, R1) with +/-5% "
        "views, 50% cap, monthly month-end signals",
        "halflife": HALFLIFE_HEADLINE,
        "equal_weight": False,
        "tickers": {
            "value": "VLUE",
            "size": "SIZE",
            "momentum": "MTUM",
            "quality": "QUAL",
            "growth": "IWF",
            "market": "SPY",
            "panel": "taa_prices.csv",
        },
        "citation": (
            "Tai et al. (SSRN 6224058) Table 4: 12.98% / 19.54% / "
            "Sharpe 0.66 / MaxDD -52.17% / turnover 3.12x "
            "(1998-2025, MSCI/Russell indices)."
        ),
    },
    "dynfactorregime_bl2020": {
        "label": "Paper Table 5 alternative: 20/20-day EWMA halflifes, "
        "same Black-Litterman reconstruction — paper's "
        "published negative (turnover eats the edge)",
        "halflife": HALFLIFE_ALT,
        "equal_weight": False,
        "tickers": {
            "value": "VLUE",
            "size": "SIZE",
            "momentum": "MTUM",
            "quality": "QUAL",
            "growth": "IWF",
            "market": "SPY",
            "panel": "taa_prices.csv",
        },
        "citation": (
            "Tai et al. (SSRN 6224058) Table 5: 11.42% / 19.47% / "
            "Sharpe 0.59 / MaxDD -55.30% / turnover 10.86x "
            "(1998-2025, 20/20 hyperparameters)."
        ),
    },
    "dynfactorregime_ew": {
        "label": "Equal-weighted five-factor benchmark on the same window (paper's benchmark leg)",
        "halflife": HALFLIFE_HEADLINE,
        "equal_weight": True,
        "tickers": {
            "value": "VLUE",
            "size": "SIZE",
            "momentum": "MTUM",
            "quality": "QUAL",
            "growth": "IWF",
            "market": "SPY",
            "panel": "taa_prices.csv",
        },
        "citation": (
            "Tai et al. (SSRN 6224058) Table 4 EW column: 11.26% / 19.20% / Sharpe 0.59 / MaxDD -53.79% (1998-2025)."
        ),
    },
}

MODE_REGISTRY = DYNFREGIME_MODE_REGISTRY


@dataclass
class DynFactorRegimeResults:
    B: pd.DataFrame  # daily weights (held during day d)
    X: pd.DataFrame  # gross returns (1 + r) of factor ETFs
    equity: pd.Series
    meta: pd.DataFrame  # per-signal regimes + weights


class DynFactorRegime(Algo):
    """Tai et al. momentum-regime dynamic factor allocation."""

    def __init__(
        self,
        halflife: float = HALFLIFE_HEADLINE,
        equal_weight: bool = False,
        panel: str = "taa_prices.csv",
        mode: str = "dynfactorregime_bl6060",
        **kwargs,
    ):
        super().__init__(min_history_days=MIN_HISTORY_DAYS, **kwargs)
        self.halflife = halflife
        self.equal_weight = equal_weight
        self.panel = panel
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DynFactorRegime":
        key = mode if mode in DYNFREGIME_MODE_REGISTRY else mode.lower()
        if key not in DYNFREGIME_MODE_REGISTRY:
            raise ValueError(f"Unknown dynfactorregime mode: {mode}")
        cfg = DYNFREGIME_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return DynFactorRegime(
            halflife=cfg["halflife"],
            equal_weight=cfg["equal_weight"],
            panel=cfg["tickers"]["panel"],
            mode=key,
            **kwargs,
        )

    def run(self, price_df: pd.DataFrame = None) -> DynFactorRegimeResults:
        close = _load_panel(self.panel)
        tickers = ["VLUE", "SIZE", "MTUM", "QUAL", "IWF"]
        regimes = _compute_regimes(close, self.halflife)
        signals = _month_end_signals(close, regimes)
        if not signals:
            raise RuntimeError(
                "dynfactorregime: no valid monthly signals from panel "
                f"{self.panel} — check data/taa_prices.csv "
                "(regenerate with data/pull_taa_prices.py via ensure_cache)"
            )
        rets = close.pct_change(fill_method=None)
        idx = close.index
        pos = {d: i for i, d in enumerate(idx)}
        W = pd.DataFrame(np.nan, index=idx, columns=tickers)
        meta_rows = []
        for sig in signals:
            eff_pos = pos[sig] + 1  # T+1 execution (D3)
            if eff_pos >= len(idx):
                continue
            bull = regimes.loc[sig]
            if self.equal_weight:
                w = pd.Series(0.2, index=tickers)
            else:
                w = _bl_weights(rets, pos[sig], bull, tickers)
            W.iloc[eff_pos] = w.values
            row = {"signal_date": sig, "effective_date": idx[eff_pos], "n_bull": int(bull.sum())}
            for t in tickers:
                row[f"bull_{t}"] = bool(bull[t])
                row[f"w_{t}"] = float(w[t])
            meta_rows.append(row)
        W = W.ffill().dropna()
        # NaN-initialized so genuine 0 weights (BL clip) survive;
        # rows before the first effective date drop out, rows after
        # carry the last signal's weights.
        daily_rets = rets[tickers].loc[W.index]
        port = (W * daily_rets.fillna(0.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        Xg = 1.0 + daily_rets.fillna(0.0)
        meta = pd.DataFrame(meta_rows).set_index("signal_date")
        return DynFactorRegimeResults(B=W, X=Xg, equity=equity, meta=meta)


__all__ = ["DynFactorRegime", "DYNFREGIME_MODE_REGISTRY", "DynFactorRegimeResults", "MODE_REGISTRY"]

# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        yrs = n / 252.0
        cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
        r = eq.pct_change().dropna()
        vol = float(r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        sharpe_d = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        dd_end = (eq / eq.cummax() - 1.0).idxmin()
        peak = eq.loc[:dd_end].idxmax()
        return (cagr, vol, sharpe_d, maxdd, eq.index.min().date(), eq.index.max().date(), peak.date(), dd_end.date())

    print(
        "Paper Table 4 (1998-2025, indices): timing 12.98% / 19.54% / "
        "Sharpe 0.66 / MaxDD -52.17% / turnover 3.12x vs EW 11.26% / "
        "19.20% / 0.59 / -53.79% / 0.00x; cal-year hit 78.6%."
    )
    print("Paper Table 5 (20/20): 11.42% / 19.47% / 0.59 / -55.30% / 10.86x.")
    print(
        "Ours: repo ETF panel (Yahoo adj closes), monthly month-end "
        "signals, T+1, gross unless noted; window ~2014-2026 (D1)."
    )
    results = {}
    for _mode in DYNFREGIME_MODE_REGISTRY:
        _algo = DynFactorRegime.from_registry(_mode)
        _res = _algo.run()
        results[_mode] = _res
        _eq = _res.equity
        _c, _v, _s, _d, _a, _b, _pk, _tr = _stats(_eq)
        # Annualized one-way turnover: sum of 0.5*|dW| at rebalances
        # (after the first) divided by years.
        _W = _res.B
        _chg = _W.diff().dropna()
        _reb = _chg[(_chg.abs().sum(axis=1) > 1e-9)]
        _turn_ann = float(0.5 * _reb.abs().sum().sum() / (len(_eq) / 252.0)) if len(_reb) else 0.0
        # Net-of-cost equity: 5 bps one-way on traded notional at
        # each rebalance effective day.
        _rets = _res.X.sub(1.0)
        _port = (_W * _rets.fillna(0.0)).sum(axis=1)
        _cost = pd.Series(0.0, index=_W.index)
        _prev = None
        for _dt, _row in _W.iterrows():
            if _prev is not None and (_row - _prev).abs().sum() > 1e-9:
                _cost.loc[_dt] = 0.5 * float((_row - _prev).abs().sum()) * COST_ONE_WAY
            _prev = _row
        _net = (1.0 + _port.fillna(0.0) - _cost).cumprod()
        _cn, _vn, _sn, _dn, *_ = _stats(_net)
        _m = _res.meta
        print(
            f"{_mode}: CAGR={_c:.2%} vol={_v:.2%} Sharpe(daily)={_s:.2f} "
            f"CAGR/vol={_c / _v:.2f} MaxDD={_d:.2%} (peak {_pk} -> "
            f"trough {_tr}) ({_a} -> {_b}); n_signals={len(_m)} "
            f"mean_bull={_m['n_bull'].mean():.2f}/5; "
            f"turnover={_turn_ann:.2f}x/yr; "
            f"NET(5bps): CAGR={_cn:.2%} Sharpe(daily)={_sn:.2f} "
            f"MaxDD={_dn:.2%}"
        )
    # Relative diagnostics vs EW mode on the common window.
    _ew = results["dynfactorregime_ew"].equity
    for _mode in ("dynfactorregime_bl6060", "dynfactorregime_bl2020"):
        _eq = results[_mode].equity
        _common = _eq.index.intersection(_ew.index)
        _e, _w = _eq.loc[_common], _ew.loc[_common]
        _mret = _e.resample("ME").last().pct_change().dropna()
        _wret = _w.resample("ME").last().pct_change().dropna()
        _rel = _mret - _wret
        _yret = _e.resample("YE").last().pct_change().dropna()
        _ywret = _w.resample("YE").last().pct_change().dropna()
        _yrel = _yret - _ywret
        _te = float(_rel.std() * np.sqrt(12.0)) if len(_rel) > 1 else 0.0
        print(
            f"{_mode} vs EW: monthly win={float((_rel > 0).mean()):.1%} "
            f"(n={len(_rel)}); calendar-year win="
            f"{float((_yrel > 0).mean()):.1%} (n={len(_yrel)}); "
            f"realized TE={_te:.2%}/yr; cumulative rel="
            f"{float(_e.iloc[-1] / _w.iloc[-1] - 1.0):+.2%}"
        )
