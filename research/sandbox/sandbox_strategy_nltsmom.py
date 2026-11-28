#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
NONLINEAR TIME SERIES MOMENTUM -- FERSON-SIEGEL CLOSED FORM
(Moskowitz, Sabbatucci, Tamoni & Uhl 2025).

Each asset's position is a NONLINEAR (S-curve) function of its own
vol-normalized trailing return: near zero the position is ~linear in
the signal; beyond |s| ~ 1 the position ROLLS BACK -- the strongest
trends get SMALLER, not larger, positions. Positions are vol-scaled
to a 12% target and equal-weighted across markets (MOP convention).

SOURCE:
  - Paper: Tobias J. Moskowitz, Andrea Sabbatucci, Andrea Tamoni,
    Bjorn Uhl, "Nonlinear Time Series Momentum", version dated
    17 Dec 2025; on the AFA 2027 program. Full text saved at
    docs/literature/moskowitz_sabbatucci_tamoni_uhl_nonlinear_tsmom_2025.pdf
    (Lancaster FoFI 2026 mirror; verified complete PDF, 2026-10-23
    deep hunt, forward/conference lanes).
  - Exact rule (paper, eqs. 3-5): signal s_i,t = trailing return over
    lookback T in {1, 3, 12 months} (21 / 62 / 260 trading days),
    normalized by the asset's volatility. The Ferson & Siegel (2001)
    theoretical position map, under the perfect-forecast assumption
    mu(s) = s and unit residual variance, is
        f_FS(s) = lambda * s / (s^2 + 1),   lambda = 0.394,
    with lambda calibrated so Var(f_FS(s)) ~ 1 for s ~ N(0,1).
    Dollar position (paper eq. 5):
        pos_i,t = (sigma_target / sigma_hat_i,t+1|t) * f(s_i,t),
    sigma_target = 12%. Portfolio = equal weight across markets.
    Signal definition (paper eq. 3, verified in full text):
    s^Linear = r_{t-T:t} / sigma_hat_t, where sigma_hat is the
    rolling ONE-YEAR (260d) annualized vol for EVERY lookback T
    (the 1m signal is the 1-month return divided by the 1-year
    vol, NOT by a 1-month vol).
    LAMBDA PLACEMENT (paper-reading note): the paper's eq. (4)
    prints f_FS = lambda * mu / (mu^2 + sigma_eps^2) and states
    lambda = 0.394 is set so Var(f_FS) ~ 1 for s ~ N(0,1). That
    is arithmetically impossible with lambda in the numerator
    (sd of s/(s^2+1) under N(0,1) is 0.3945, so a numerator
    lambda would need to be 2.535); it holds EXACTLY with lambda
    in the denominator (0.1556 / 0.394^2 = 1.003). We therefore
    implement f_FS(s) = s / (lambda * (s^2 + 1)), lambda = 0.394
    -- the unit-variance standardization the paper describes,
    which is also what makes the FS book deploy risk comparable
    to the linear/binary books (paper sec. 3.4 preamble).
    The paper's second variant ESTIMATES the same S-shape with a
    small ANN (Sharpe-maximizing, trained pre-Jun 1994) -- that
    variant is ML and is NOT built here (Maulin's standing ML gate);
    only the closed-form FS variant is implemented.
  - Universe (paper): 55 front-month futures (8 equity index,
    24 commodity, 21 rates/FX), Jan 1980 - Oct 2024, fully
    collateralized.
  - Published validation targets (paper, OUT-OF-SAMPLE Sharpe,
    daily frequency): 12M lookback FS 0.83 vs linear 0.70
    (difference p < 0.03); 3M FS 0.47 vs linear 0.33 (p < 0.08);
    1M FS 0.59 vs binary 0.53 (empirical NL 0.83 is the ANN, not
    built). Monthly frequency, 12M signal: FS 0.65 (NL 0.65),
    above linear/binary (p = 0.09 / 0.06). Subperiods 12M daily:
    2000-07 NL 1.16 vs linear 0.87; 2007-15 0.69 vs 0.54.
  - What we implemented (LABELED ETF-panel adaptation): the repo
    has no futures panel, so the identical signal/map/sizing runs
    on a fixed 10-ETF multi-asset universe (SPY, QQQ, IWM, EFA,
    EEM, TLT, IEF, GLD, DBC, VNQ) from data/taa_prices.csv. This is
    an adaptation, NOT a replication of the futures numbers: the
    validation target is the paper's STRUCTURAL claim -- the FS
    map beats the linear map on Sharpe at 3M and 12M -- tested
    out-of-sample on a different (ETF) universe.
  - Our deviations:
      D1 (universe): 10 liquid ETFs vs 55 futures contracts; no
         collateral yield (futures portfolios are fully
         collateralized; ETF positions here are return-only).
      D2 (vol estimator): sigma_hat = rolling 260-trading-day
         realized vol (the paper's signal normalization uses a
         rolling 1-year vol; its position scaler uses a vol
         FORECAST sigma_hat_{t+1|t} whose exact estimator is a
         modeling choice in the paper -- we use the same rolling
         260d realized vol for both, labeled).
      D3 (signal units): NONE -- the signal is the paper's eq. (3)
         verbatim: trailing-T return / rolling-260d annualized
         vol, the same denominator for all three lookbacks.
      D4 (costs): headline numbers are gross (0 bp), matching the
         paper's gross futures Sharpe comparisons; daily-rebalanced
         vol-scaled books have material turnover in practice.
      D5 (sample): ETF common history binds at DBC (2006-02) +
         260d warmup -> portfolio starts 2007-02, vs the paper's
         1980-2024 futures sample.

ALGORITHM INTUITION:
  Classic TSMOM sizes positions linearly (or binarily) in the trend
  signal, so the biggest positions land exactly on the most extreme
  trends -- which are also the most crowded, most reversal-prone,
  and most variance-contributing states. Ferson & Siegel's
  mean-variance argument says the variance-minimizing weight for a
  given expected return is mu/(mu^2 + sigma_eps^2): it rises with
  the forecast, peaks at |mu| = sigma_eps, then DECLINES -- extreme
  forecasts mostly add variance, not return. The FS map is that
  weight with the momentum signal plugged in as the forecast. The
  bet: trend-following's poor risk-adjusted performance in extreme
  trends (2009, 2020, 2022 whipsaws) is a position-SHAPE problem,
  not a signal problem, and an S-curve that automatically de-risks
  euphoric/depressed extremes beats the straight line.

WHEN IT WORKS:
  Long, moderate trends and post-extreme reversals: the map keeps
  near-full exposure through ordinary trends (|s| < 1) and fades
  blow-off tops / capitulation bottoms where linear TSMOM is
  maximally exposed. The paper's subperiods show the FS/NL edge
  concentrated in 2000-07 and 2007-15 -- regimes with violent
  trend extremes.

WHEN IT DOESN'T:
  Persistent runaway trends (e.g. 2013-2021 equity grind): the map
  caps and then shrinks exposure to the very trends that keep
  paying, so it lags linear TSMOM in CAGR terms even when its
  Sharpe is better. On a 10-ETF universe dominated by correlated
  equity beta (5 of 10 are equity funds), the futures paper's
  cross-market diversification is largely absent, so levels will
  not resemble the paper's. Flat/choppy markets whipsaw both maps.

PAPER-UNIQUE ITEMS:
  - The position MAP is the paper: f_FS(s) = s/(0.394*(s^2+1)) is,
    to our knowledge, the first closed-form nonlinear sizing rule
    in the library. Every other TSMOM-family build here
    (bsic_tsmom, carrytsmom, sgtrend, opttrend, ...) uses linear,
    binary, or vol-scaled-linear maps.
  - lambda = 0.394 (paper-calibrated unit-variance standardization;
    see the placement note in SOURCE) and sigma_target = 12% are
    paper constants, not tuned here.
  - The ANN-estimated variant is deliberately excluded (ML gate);
    the paper shows FS captures most of the NL gain at 12M
    (0.83 vs 0.84) but NOT at 1M (0.59 vs 0.83) -- our fs1 mode
    should therefore be read as a lower bound on the paper's 1M
    claim, not a test of it.

DRAWDOWN ANATOMY:
  (All OBSERVED in our 2026-10-23 ETF run, 2007-02-21 -> 2026-10-21.)
  - fs12 worst: -15.27% (peak 2016-01-20 -> trough 2019-03-01) --
    a slow three-year bleed through the 2015-16 oil/commodity
    drawdown, the Feb-2018 vol spike, and the 2018-Q4 selloff:
    diversified trend books whipsawed repeatedly, and the FS map's
    smaller extreme positions bled slower than linear's (lin12
    worst -21.42% into the same 2019-03-01 trough, peak
    2018-01-26). The ~6pp MaxDD gap IS the paper's mechanism
    working as designed on this universe. [observed]
  - Monthly pair tells the same story: fs12_m -15.35% vs lin12_m
    -21.55%. [observed]
  - The cost side: fs12 Sharpe DECAYED across subperiods
    (2007-2015: 0.53 -> 2016-2026: 0.19) while lin12 IMPROVED
    (0.40 -> 0.50) -- in the post-2015 grind of persistent moderate
    equity trends, capping extreme positions gave back more than
    the whipsaw protection earned. The paper's own 2015-24
    futures subperiod is also its weakest (both maps lower, n.s.).
    [observed]

WHERE TO FIND RESULTS:
  - This file, run standalone: python3
    research/sandbox/sandbox_strategy_nltsmom.py
  - Literature: docs/literature/moskowitz_sabbatucci_tamoni_uhl_
    nonlinear_tsmom_2025.pdf (complete PDF, verified 2026-10-23).
  - Spec: docs/specs/nltsmom.md
  - Our numbers (run 2026-10-23; daily, gross, 10-ETF adaptation,
    2007-02-21 -> 2026-10-21) vs paper (55 futures, OOS Sharpe):
      nltsmom_fs12   2.25% / 0.35 / -15.27%   paper FS  0.83
      nltsmom_lin12  3.69% / 0.45 / -21.42%   paper lin 0.70
      nltsmom_fs3    0.53% / 0.11 / -17.09%   paper FS  0.47
      nltsmom_lin3  -0.33% / -0.05 / -13.95%  paper lin 0.33
      nltsmom_fs1   -0.39% / -0.03 / -14.95%  paper FS  0.59
      nltsmom_fs12_m 3.24% / 0.48 / -15.35%   paper FS monthly 0.65
      nltsmom_lin12_m 4.88% / 0.54 / -21.55%
    VERDICT: PARTIAL. The paper's Sharpe-superiority claim does
    NOT replicate on the ETF adaptation at 12M (daily 0.35 vs
    0.45; monthly 0.48 vs 0.54) and levels are far below the
    futures numbers (a 10-ETF universe is equity-beta-dominated;
    the paper's edge lives in 55 diversified futures). The 3M
    ordering DOES replicate (FS 0.11 > lin -0.05, paper 0.47 >
    0.33), and the drawdown mechanism replicates at every
    horizon: FS MaxDD is ~6pp shallower and vol ~1.8pp lower
    than linear at 12M. Read this build as: the S-curve is a
    risk-shape overlay that costs CAGR in trending decades,
    not as confirmation of the paper's headline.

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
# Constants (paper values; do not tune)
# ============================================================
LAMBDA_FS = 0.394  # paper: Var(f_FS(s)) ~ 1 for s ~ N(0,1)
SIGMA_TARGET = 0.12  # paper eq. (5): 12% vol target
VOL_WINDOW = 260  # rolling 1y vol (trading days), D2
LOOKBACKS = {"1m": 21, "3m": 62, "12m": 260}

UNIVERSE = ["SPY", "QQQ", "IWM", "EFA", "EEM", "TLT", "IEF", "GLD", "DBC", "VNQ"]

# ============================================================
# NLTSMOM MODE REGISTRY
# ============================================================
NLTSMOM_MODE_REGISTRY = {
    "nltsmom_fs12": {
        "label": "FS S-curve map, 12m lookback, daily (paper headline)",
        "map": "fs",
        "lookback": "12m",
        "freq": "daily",
        "tickers": {t: t for t in UNIVERSE},
    },
    "nltsmom_fs3": {
        "label": "FS S-curve map, 3m lookback, daily",
        "map": "fs",
        "lookback": "3m",
        "freq": "daily",
        "tickers": {t: t for t in UNIVERSE},
    },
    "nltsmom_fs1": {
        "label": "FS S-curve map, 1m lookback, daily (lower bound on "
        "paper's 1M claim -- the ANN variant is ML, not built)",
        "map": "fs",
        "lookback": "1m",
        "freq": "daily",
        "tickers": {t: t for t in UNIVERSE},
    },
    "nltsmom_lin12": {
        "label": "Linear map control, 12m lookback, daily",
        "map": "linear",
        "lookback": "12m",
        "freq": "daily",
        "tickers": {t: t for t in UNIVERSE},
    },
    "nltsmom_lin3": {
        "label": "Linear map control, 3m lookback, daily",
        "map": "linear",
        "lookback": "3m",
        "freq": "daily",
        "tickers": {t: t for t in UNIVERSE},
    },
    "nltsmom_fs12_m": {
        "label": "FS S-curve map, 12m lookback, MONTHLY rebalance (paper monthly-frequency variant)",
        "map": "fs",
        "lookback": "12m",
        "freq": "monthly",
        "tickers": {t: t for t in UNIVERSE},
    },
    "nltsmom_lin12_m": {
        "label": "Linear map control, 12m lookback, MONTHLY rebalance",
        "map": "linear",
        "lookback": "12m",
        "freq": "monthly",
        "tickers": {t: t for t in UNIVERSE},
    },
}
MODE_REGISTRY = NLTSMOM_MODE_REGISTRY


def _load_panel():
    """Daily ETF panel from taa_prices.csv via ensure_cache.
    Datetime keys normalized to datetime64[ns] (repo convention)."""
    path = ensure_cache("taa_prices.csv")
    px = pd.read_csv(path, index_col=0, parse_dates=True)
    px.index = pd.to_datetime(px.index).tz_localize(None).as_unit("ns")
    px = px[~px.index.duplicated(keep="first")].sort_index()
    px = px[px.index.dayofweek < 5]
    px = px[UNIVERSE]
    # Trading days only: the panel sits on a weekday grid with holiday
    # rows NaN across all columns -- keep rows where SPY actually traded.
    px = px[px["SPY"].notna()]
    return px


def _apply_map(s: pd.DataFrame, kind: str) -> pd.DataFrame:
    if kind == "fs":
        # f_FS(s) = s / (lambda * (s^2 + 1)) -- lambda placement per
        # the variance arithmetic in the docstring SOURCE block.
        return s / (LAMBDA_FS * (s**2 + 1.0))
    if kind == "linear":
        return s
    if kind == "binary":
        return np.sign(s)
    raise ValueError(kind)


def run_mode(mode: str) -> pd.Series:
    """Daily portfolio return series for one registry mode."""
    cfg = NLTSMOM_MODE_REGISTRY[mode]
    T = LOOKBACKS[cfg["lookback"]]
    px = _load_panel()
    rets = px.pct_change(fill_method=None)

    sig_daily = rets.rolling(VOL_WINDOW).std()  # daily vol
    sig_ann = sig_daily * np.sqrt(252.0)
    trail = px / px.shift(T) - 1.0  # trailing return
    s = trail / sig_ann  # paper eq. (3)
    f = _apply_map(s, cfg["map"])
    w = (SIGMA_TARGET / sig_ann) * f  # eq. (5)

    # Fixed-universe start: first date every asset has a valid weight.
    valid = w.notna().all(axis=1)
    start = valid[valid].index[0]
    w = w.loc[start:]
    rets = rets.loc[start:]

    if cfg["freq"] == "monthly":
        # Rebalance on the last trading day of each month; hold flat.
        me = w.resample("ME").last()
        w = me.reindex(w.index, method="ffill")

    # Position set at close t earns return t+1 (single shift).
    port = (w.shift(1) * rets).mean(axis=1, skipna=False)
    return port.dropna()


def _stats(r: pd.Series, freq: int = 252) -> dict:
    eq = (1.0 + r).cumprod()
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0) if yrs > 0 else 0.0
    vol = float(r.std() * np.sqrt(freq))
    sharpe = float(r.mean() / r.std() * np.sqrt(freq)) if r.std() > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return {"cagr": cagr, "sharpe": sharpe, "vol": vol, "maxdd": maxdd, "start": eq.index[0], "end": eq.index[-1]}


if __name__ == "__main__":
    for _mode in NLTSMOM_MODE_REGISTRY:
        _r = run_mode(_mode)
        _st = _stats(_r)
        print(
            f"{_mode}: {_st['start'].date()}->{_st['end'].date()} "
            f"CAGR={_st['cagr']:.2%} Sharpe={_st['sharpe']:.2f} "
            f"Vol={_st['vol']:.2%} MaxDD={_st['maxdd']:.2%}"
        )
