#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Singha, Aguilera-Toste & Lahiri (2025), "Forecast-to-Fill:
    Benchmark-Neutral Alpha and Billion-Dollar Capacity in Gold Futures
    (2015-2025)", arXiv:2511.08571v1 [q-fin.TR], 11 Nov 2025. 29 pages.
    PDF: docs/literature/2511.08571v1.pdf (saved in-repo).
  - Status: ACADEMIC SOURCE, labeled reconstruction of the FAST
    configuration. The paper's pipeline is fully specified except for a
    few frozen hyperparameters (see "Our deviations" below).
  - What we implemented (paper sections 3-7, FAST config):
    * Daily gold settlement -> we use GLD (SPDR Gold Shares) daily OHLC
      as the clean daily proxy (repo notes: GC=F futures have gaps).
      Labeled substitution.
    * EMA of log-prices (smoothing lambda) -> standardized slope z_t
      using TRAIN-window mean/std of the EMA first-difference, clipped
      to [-3, 3] -> p_trend = (z+3)/6.
    * 50-day momentum confirmation m_t = 1{P_t / P_{t-50} > 1}.
    * Blended regime probability p_bull = 0.6 * p_trend + 0.4 * m_t.
    * LONG entry (long-only): p_bull >= 0.52 AND smoothed slope > 0.
    * Exits: 2xATR14 hard stop below entry; 1.5xATR14 trailing stop
      below running peak; 30-trading-day timeout; p_bear > 0.5 -> close.
    * Sizing: friction-adjusted fractional Kelly f~ = 0.40 * f* with the
      paper's closed-form root (no trade if mu <= n*k); 15% vol target;
      Wmax = 2.0 cap; confidence (p_bull - 0.5)/0.5; 25% baseline weight
      when f~ is numerically zero.
    * Costs: 0.7 bp round-trip linear on |dW| + sqrt impact gamma = 0.02
      applied to realized position changes (paper section 4.4).
    * Walk-forward: 10-year train / 6-month test, monthly-advanced,
      parameters frozen per window from train data only. OOS
      2015-01 -> 2025-10-31 (2,793 trading days in the paper).
  - Published (FAST, net, 2015-2025 OOS): Sharpe 2.88 (bootstrap 95% CI
    [2.49, 3.27]), MaxDD 0.52%, CAGR 2.65% at 0.91% realized vol, Calmar
    5.11, beta ~0.03 to gold, IR 2.09, 79.1% up months, 1,282 entries,
    hit rate 65.8% on active days, payoff 1.49x, mean |w| = 0.033.
    At 15% vol scale: implied CAGR 43%, alpha 37%.
  - Our deviations / labeled choices:
    (a) D1 GLD (SPDR Gold Shares, Yahoo-adjusted OHLC via
        data/turtle_etf_ohlc.parquet) instead of LBMA/COMEX gold
        settlement / CME GC futures. GLD tracks spot gold closely;
        futures roll P&L and the LBMA PM fix are not modeled.
    (b) D2 EMA lambda = 0.966 (20-trading-day half-life). The paper
        estimates lambda on the train window and grids it in the SPA
        test; its bootstrap block length (~20 days, "close to signal
        half-life") implies a ~20-day half-life. Frozen for all windows.
    (c) D3 EWMA vol decay: the paper's "simple 20-day EWMA" (section
        15.3) -> theta = 0.5**(1/20) ~= 0.9659. Frozen for all windows.
    (d) D4 Structural params frozen at PUBLISHED values for every
        window (omega = 0.6, threshold 0.52, lambda_Kelly = 0.40, ATR
        multipliers 2.0/1.5, timeout 30d, Wmax 2.0, vol target 15%,
        k = 0.7bp, gamma = 0.02, n = 1) instead of re-optimizing omega /
        thresholds per train window. Only (mu_train, sigma_train) of the
        slope and the Kelly (mu, sigma) of the unit-notional sleeve are
        re-estimated per window (the honest walk-forward part).
    (e) D5 Execution T+1: signal/exit evaluated at close t, position
        applies from t+1 (repo B.shift(1) convention). The paper's
        headline Sharpe 2.88 is T+0; its own latency table gives T+1 =
        2.28, T+2 = 2.24 -- our comparable benchmark is 2.28.
    (f) D6 Exits evaluated at the daily close (intraday stop levels
        checked against the day's high/low at close). The paper allows
        intraday decision-time exits; close-evaluation is a labeled
        simplification (no same-bar lookahead: the exit applies t+1).
    (g) D7 p_bear > 0.5 -> CLOSE the position (paper says "halving or
        closing"; we close -- labeled).
    (h) D8 Baseline 25% rule: when f~ < 1e-9 we use 0.25 * w_conf
        ("regime-scaled volatility budget", section 4.3) rather than
        0.25 * w_vol (section 7.1 wording). Labeled; the two differ by
        the confidence factor.
    (i) D9 ATR14 = simple 14-day mean of true range (paper's formula),
        not Wilder's smoothing.
    (j) D10 Walk-forward advanced MONTHLY with params frozen per
        6-month test slice (paper: monthly-advanced 6-month slices;
        we refresh train stats at each month-start and freeze the
        Kelly/slope stats for the following 6 months -- equivalent
        discipline, coarser refresh; labeled).
  - Validation: honest replication vs published (see WHERE TO FIND
    RESULTS). The paper's claims are EXTREME for a single-asset
    daily system (Sharpe 2.88 at 0.91% vol, MaxDD 0.52%); we treat them
    as PROVISIONAL and do not chase them. Internal-consistency notes:
    (1) the cost-stress table (section 12.1) shows Sharpe 0.937 at 1.0x
    costs while the text says "well above 2.5" at baseline -- observed
    contradiction; (2) the capacity arithmetic (Lmax*ADV/|dW| with the
    paper's own numbers gives ~$2.2M, not ~$0.8-1B) -- observed
    contradiction; (3) headline numbers are for the best of a 64-config
    grid (SPA-tested, but still the selected config).
  - Measured: see WHERE TO FIND RESULTS (filled in after the smoke run).

ALGORITHM INTUITION:
  The bet is that gold exhibits short-horizon state-dependent
  persistence: when the smoothed trend slope is unusually strong AND a
  50-day momentum check confirms the direction, the next few weeks
  carry a small positive drift (slow institutional hedging/rebalancing
  flows, behavioral underreaction). The edge is not in forecasting
  prices -- it is in engineering: volatility targeting keeps risk
  constant, friction-adjusted Kelly keeps size on the positive-growth
  branch after costs, and ATR stops + timeout + regime de-risking cut
  every trade's left tail. Frequent small wins (65.8% hit rate) with a
  1.49x payoff ratio compound into a high Sharpe at tiny absolute risk
  (0.91% vol). Benchmark-neutrality (beta ~0.03) comes from being flat
  ~60% of days and long-only-tiny when active: the sleeve harvests
  microstructural persistence, not the gold risk premium.

WHEN IT WORKS:
  Trending gold regimes with persistent directional order flow --
  2019-2020 (COVID flight-to-quality drift), 2024-2025 (central-bank
  bid). The paper's sub-period table shows Sharpe ~2.9 in 2015-2025,
  2019+, and 2022+ alike; regime attribution puts nearly all profit in
  self-identified bull days (Sharpe 3.82 in bull vs ~0 in chop/bear).

WHEN IT DOESN'T:
  Choppy, reversal-prone gold (2015-2018 range trade): the system
  mostly sits flat or bleeds small stop-outs -- by design it earns
  nothing in chop (paper: chop Sharpe 2.03 on 49 days is noise, bear
  -0.02). Sharp V-reversals: the 2xATR hard stop caps the damage but
  whipsaw entries/exits still cost the 0.7bp + impact each way.
  Structural breaks in gold microstructure (e.g., a permanent change
  in hedging flows) would erase the persistence the signal harvests.

PAPER-UNIQUE ITEMS:
  - The friction-adjusted Kelly closed-form root with the (nf)^(3/2)
    sqrt-impact term: 2*sigma^2*x^2 + 3*gamma*n^(3/2)*x -
    2*(mu - n*k) = 0, f* = x*^2 if mu > n*k else 0 -- no other repo
    strategy sizes via an impact-aware Kelly root.
  - Blended regime probability 0.6*slope-z + 0.4*50d-momentum with a
    0.52 activation threshold AND a positive-slope gate (two independent
    bullishness checks).
  - The 25%-of-budget baseline allocation when the Kelly fraction is
    numerically zero (anti-"zeroing out" participation rule).
  - Volatility-matched information ratio (alpha / tracking error) = 2.09
    as the benchmark-neutrality statistic, with beta ~0.03.

DRAWDOWN ANATOMY:
  - Episode: worst month -0.20% (paper, 2015-2025). [observed by
    source] The system's MaxDD is 0.52% -- there are no deep drawdown
    episodes by construction (tiny positions, hard stops, 30-day
    timeout). The risk is not drawdown depth but edge decay: if the
    persistence disappears, the system grinds sideways net of costs.
  - Episode: cost stress 2.0x (paper Table 3): Sharpe -> -1.004.
    [observed by source] Doubling linear+impact costs kills the edge --
    the alpha is thin and friction-sensitive. (Note: the same table's
    1.0x row reads 0.937 vs the text's "well above 2.5" -- observed
    internal inconsistency, flagged in SOURCE.)
  - Episode: signal reversal falsification (paper 13.2): Sharpe -2.95.
    [observed by source] Inverting the signal inverts performance --
    the edge is directional, not a volatility artifact.
  - Lesson: this is a thin-edge, high-Sharpe-at-tiny-vol system; its
    failure mode is slow bleed under higher frictions or regime change,
    not a crash.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_forecasttofill_gold.py
    (this file).
  - Data: data/turtle_etf_ohlc.parquet (GLD adjusted OHLC, 2004-11-18
    -> present) via data/ensure_cache.py (already-registered builder
    pull_turtle_etf_ohlc.py).
  - Source numbers: Sharpe 2.88 (T+0) / 2.28 (T+1), CAGR 2.65%,
    vol 0.91%, MaxDD 0.52%, Calmar 5.11, beta 0.03, IR 2.09, 1,282
    entries, 79.1% up months.
  - Our smoke-run numbers (2026-10-21, GLD proxy, T+1, walk-forward
    10yr/6mo monthly-advanced, OOS 2015-01-02 -> 2025-10-31):
      ftf_base   (paper costs): CAGR -1.87% / Sharpe -1.55 / MaxDD -19.28%
                 / vol 1.21% / active 21.9% / mean|w| 0.036
      ftf_nocost (ablation)  : CAGR +3.42% / Sharpe +0.43 / MaxDD -17.01%
                 / vol 8.70% / active 48.6% / mean|w| 0.256
      Gross (no costs, paper-like baseline sizing): Sharpe +0.57,
                 CAGR +0.99%, vol 1.77%, MaxDD -3.78%.
    vs source FAST net: Sharpe 2.88 (T+0) / 2.28 (T+1), CAGR 2.65%,
    vol 0.91%, MaxDD 0.52%.
  - Diagnostics: state-machine entries 1,325 vs paper 1,282 (signal logic
    matches); but 69% of exits are the 1.5xATR trailing stop at median
    4-day hold (only 5 of 1,324 exits reach the 30-day timeout) --
    the published stop structure whipsaws in replication. Active-day
    expectancy +0.66bp vs paper +2.58bp; hit 54.0% vs 65.8%; avg loss
    -11.0bp vs -4.0bp. 5-day forward return after entries +4.0bp at
    48.9% hit vs +18.5bp / 54.0% unconditional -- the entry signal is
    anti-predictive in our window. Impact term gamma*|dW|^1.5 applied
    to realized position changes (paper 4.4) costs 2.22%/yr in our
    run, exceeding the strategy's gross edge -- the paper's net
    numbers imply their backtest impact is participation-based
    (~0 at research scale), another internal inconsistency.
    Lambda half-life grid (10/20/40/60d) x stop-evaluation (low/close):
    Sharpe stays in [-1.81, -0.86] -- no labeled choice rescues it.
  - VERDICT: HONEST NEGATIVE. The published Sharpe 2.88 (T+0) / 2.28
    (T+1) does NOT replicate from the published rules. The file is kept
    as a faithful labeled reconstruction and the candidate is logged in
    research/sandbox/REJECTED.md -- do not re-test without the full
    paper code/parameters.
  - Paper map row: NOT added (rejected candidate).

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
from dataclasses import dataclass

import numpy as np
import pandas as pd

from algo import Algo  # noqa: F401  (imported for style parity)
from result import AlgoResult  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))

# ---------------------------------------------------------------------------
# Paper-frozen parameters (FAST configuration). See SOURCE (d)/(D1-D10).
# ---------------------------------------------------------------------------
EMA_LAMBDA = 0.966  # ~20-trading-day half-life (D2, labeled)
VOL_THETA = 0.5 ** (1.0 / 20.0)  # 20-day EWMA vol forecast (D3, labeled)
OMEGA = 0.6  # p_bull blend weight (frozen, published)
P_BULL_ENTRY = 0.52  # activation threshold (frozen, published)
KELLY_FRAC = 0.40  # fractional-Kelly multiplier (frozen, published)
ATR_N = 14  # ATR window (frozen, published)
STOP_MULT = 2.0  # hard stop: entry - 2*ATR14 (frozen, published)
TRAIL_MULT = 1.5  # trailing stop: peak - 1.5*ATR14 (frozen, published)
TIMEOUT_DAYS = 30  # max holding, trading days (frozen, published)
WMAX = 2.0  # leverage cap (frozen, published)
VOL_TARGET = 0.15  # 15% annualized vol target (frozen, published)
COST_K = 0.00007  # 0.7 bp linear round-trip cost (frozen, published)
IMPACT_GAMMA = 0.02  # sqrt-impact parameter (frozen, published)
N_RT = 1.0  # max round trips/day in Kelly objective (frozen)
MOM_K = 50  # momentum confirmation window (frozen, published)
Z_CLIP = 3.0  # z-score clip (frozen, published)
BASELINE_FRAC = 0.25  # baseline budget share when f~ ~ 0 (frozen)
TRAIN_YEARS = 10  # walk-forward train window (frozen, published)
OOS_START = "2015-01-01"  # OOS start (frozen, published)
OOS_END = "2025-10-31"  # OOS end (frozen, published)
TRADING_DAYS = 252.0


def _load_gld_ohlc() -> pd.DataFrame:
    """GLD daily adjusted OHLC via the registered turtle cache."""
    from data.ensure_cache import ensure_cache

    path = ensure_cache("turtle_etf_ohlc.parquet")
    df = pd.read_parquet(path)
    # columns are (ticker, field)
    ohlc = pd.DataFrame(
        {
            "Open": df[("GLD", "Open")],
            "High": df[("GLD", "High")],
            "Low": df[("GLD", "Low")],
            "Close": df[("GLD", "Close")],
        }
    ).dropna()
    ohlc.index = pd.to_datetime(ohlc.index)
    return ohlc.sort_index()


def _kelly_fraction(mu: float, sigma: float, k: float, gamma: float, n: float) -> float:
    """Friction-adjusted Kelly closed-form root (paper section 4.3/7).

    Solves 2*sigma^2*x^2 + 3*gamma*n^(3/2)*x - 2*(mu - n*k) = 0 for the
    non-negative root x*; f* = x*^2 if mu > n*k else 0.
    """
    if not np.isfinite(mu) or not np.isfinite(sigma) or sigma <= 0:
        return 0.0
    if mu <= n * k:
        return 0.0
    a = 2.0 * sigma**2
    b = 3.0 * gamma * (n**1.5)
    c = -2.0 * (mu - n * k)
    disc = b * b - 4.0 * a * c
    if disc < 0:
        return 0.0
    x = (-b + np.sqrt(disc)) / (2.0 * a)
    return float(x * x) if x > 0 else 0.0


def _unit_sleeve_returns(
    close: pd.Series,
    high: pd.Series,
    low: pd.Series,
    z: pd.Series,
    slope: pd.Series,
    mom: pd.Series,
    atr: pd.Series,
    idx: pd.DatetimeIndex,
) -> pd.Series:
    """Daily returns of the unit-notional sleeve (weight 1.0 when active).

    Same entry/exit state machine as the live leg, causal, T+1 execution.
    Used per train window to estimate Kelly (mu, sigma).
    """
    n = len(idx)
    w = np.zeros(n)  # target weight decided at close t
    active = False
    entry_px = np.nan
    peak = np.nan
    age = 0
    for i in range(n):
        if active:
            age += 1
            px = close.iloc[i]
            peak = px if np.isnan(peak) else max(peak, px)
            stop_px = entry_px - STOP_MULT * atr.iloc[i]
            trail_px = peak - TRAIL_MULT * atr.iloc[i]
            pbear = 1.0 - (
                OMEGA * np.clip(z.iloc[i], -Z_CLIP, Z_CLIP) / 6.0 + OMEGA * 0.5 + (1.0 - OMEGA) * mom.iloc[i]
            )
            # NOTE: p_bull = 0.6*(z+3)/6 + 0.4*m  =>  pbear = 1 - p_bull
            if low.iloc[i] <= stop_px or low.iloc[i] <= trail_px or age >= TIMEOUT_DAYS or pbear > 0.5:
                active = False
                w[i] = 0.0
                continue
            w[i] = 1.0
        else:
            pbull = OMEGA * (np.clip(z.iloc[i], -Z_CLIP, Z_CLIP) + 3.0) / 6.0 + (1.0 - OMEGA) * mom.iloc[i]
            if pbull >= P_BULL_ENTRY and slope.iloc[i] > 0:
                active = True
                entry_px = close.iloc[i]
                peak = entry_px
                age = 0
                w[i] = 1.0
    w_s = pd.Series(w, index=idx)
    r = close.pct_change().fillna(0.0)
    return (w_s.shift(1).fillna(0.0) * r).reindex(idx).fillna(0.0)


@dataclass
class ForecastToFillResults:
    B: pd.DataFrame  # daily weights (applied t -> t+1 via shift)
    X: pd.DataFrame  # gross returns
    equity: pd.Series


FTF_MODE_REGISTRY = {
    "ftf_base": {
        "label": "Forecast-to-Fill FAST (paper spec, GLD proxy, T+1)",
        "citation": (
            "Singha/Aguilera-Toste/Lahiri 2025, arXiv:2511.08571v1: daily "
            "gold trend-momentum + friction-adjusted fractional Kelly + "
            "ATR exits. Published FAST net: Sharpe 2.88 (T+0) / 2.28 "
            "(T+1), CAGR 2.65%, MaxDD 0.52%. GLD proxy (D1); T+1 "
            "execution (D5)."
        ),
        "use_costs": True,
    },
    "ftf_nocost": {
        "label": "Forecast-to-Fill, no-cost ablation (decomposes friction drag)",
        "citation": (
            "Same as ftf_base with k = 0 and gamma = 0: isolates the signal+sizing edge from the friction model."
        ),
        "use_costs": False,
    },
}

MODE_REGISTRY = FTF_MODE_REGISTRY


class ForecastToFill(Algo):
    """Forecast-to-Fill daily gold timing (Singha et al. 2025), GLD proxy."""

    def __init__(self, use_costs=True, mode="ftf_base", **kwargs):
        super().__init__(min_history_days=365 * TRAIN_YEARS + 80, **kwargs)
        self.use_costs = use_costs
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "ForecastToFill":
        key = mode if mode in FTF_MODE_REGISTRY else mode.lower()
        if key not in FTF_MODE_REGISTRY:
            raise ValueError(f"Unknown ForecastToFill mode: {mode}")
        cfg = FTF_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return ForecastToFill(use_costs=cfg["use_costs"], mode=key, **kwargs)

    # -- signal plumbing (causal, computed once over full history) ---------
    def _signals(self, ohlc: pd.DataFrame):
        close = ohlc["Close"]
        logp = np.log(close)
        # EMA of log-prices, recursive (causal)
        ema = logp.ewm(alpha=1.0 - EMA_LAMBDA, adjust=False).mean()
        slope = ema.diff()
        # ATR14: simple mean of true range (D9)
        prev_c = close.shift(1)
        tr = pd.concat(
            [ohlc["High"] - ohlc["Low"], (ohlc["High"] - prev_c).abs(), (ohlc["Low"] - prev_c).abs()], axis=1
        ).max(axis=1)
        atr = tr.rolling(ATR_N, min_periods=ATR_N).mean()
        # 50-day momentum confirmation
        mom = (close / close.shift(MOM_K) > 1.0).astype(float)
        # EWMA next-day vol forecast (recursive, causal)
        r = close.pct_change()
        var_ewma = (r**2).ewm(alpha=1.0 - VOL_THETA, adjust=False).mean()
        sig_hat = np.sqrt(var_ewma) * np.sqrt(TRADING_DAYS)  # annualized
        return close, ohlc["High"], ohlc["Low"], slope, atr, mom, sig_hat

    def run(self, price_df: pd.DataFrame = None) -> ForecastToFillResults:
        ohlc = _load_gld_ohlc()
        close, high, low, slope, atr, mom, sig_hat = self._signals(ohlc)
        idx = ohlc.index

        oos = idx[(idx >= OOS_START) & (idx <= OOS_END)]
        if len(oos) == 0:
            raise RuntimeError("No OOS overlap: check GLD history covers 2015+.")
        # Walk-forward: monthly-advanced, 6-month frozen slices (D10).
        month_starts = pd.date_range(OOS_START, OOS_END, freq="MS")

        n = len(idx)
        pos = np.zeros(n)  # target weight decided at close t
        cur_active = False
        entry_px, peak, age = np.nan, np.nan, 0
        k = COST_K if self.use_costs else 0.0
        gam = IMPACT_GAMMA if self.use_costs else 0.0

        # Per-slice frozen params (recomputed at each slice start).
        cur_mu_tr = cur_sd_tr = np.nan
        cur_ftilde = 0.0

        slice_id = -1
        for ms in month_starts:
            # Slice: [ms, ms+6mo); freeze params from trailing 10yr train.
            me = ms + pd.DateOffset(months=6)
            sl = idx[(idx >= ms) & (idx < me) & (idx >= OOS_START) & (idx <= OOS_END)]
            if len(sl) == 0:
                continue
            tr = idx[(idx >= ms - pd.DateOffset(years=TRAIN_YEARS)) & (idx < ms)]
            tr = tr[tr >= idx[0]]
            if len(tr) < 252 * 5:
                continue  # not enough train history; skip slice
            slice_id += 1
            d_slope = slope.reindex(tr).dropna()
            cur_mu_tr = float(d_slope.mean())
            cur_sd_tr = float(d_slope.std())
            if cur_sd_tr <= 0 or not np.isfinite(cur_sd_tr):
                cur_sd_tr = 1e-12
            z_tr = (slope.reindex(tr) - cur_mu_tr) / cur_sd_tr
            sleeve = _unit_sleeve_returns(
                close.reindex(tr),
                high.reindex(tr),
                low.reindex(tr),
                z_tr,
                slope.reindex(tr),
                mom.reindex(tr),
                atr.reindex(tr),
                tr,
            )
            mu = float(sleeve.mean())
            sigma = float(sleeve.std())
            f_star = _kelly_fraction(mu, sigma, k, gam, N_RT)
            cur_ftilde = KELLY_FRAC * f_star

            for t in sl:
                i = idx.get_loc(t)
                zt = (slope.iloc[i] - cur_mu_tr) / cur_sd_tr
                ptrend = (min(max(zt, -Z_CLIP), Z_CLIP) + Z_CLIP) / (2 * Z_CLIP)
                pbull = OMEGA * ptrend + (1.0 - OMEGA) * mom.iloc[i]
                if cur_active:
                    age += 1
                    px = close.iloc[i]
                    peak = px if np.isnan(peak) else max(peak, px)
                    stop_px = entry_px - STOP_MULT * atr.iloc[i]
                    trail_px = peak - TRAIL_MULT * atr.iloc[i]
                    if low.iloc[i] <= stop_px or low.iloc[i] <= trail_px or age >= TIMEOUT_DAYS or (1.0 - pbull) > 0.5:
                        cur_active = False
                        pos[i] = 0.0
                        continue
                    # size the live position
                    sig = sig_hat.iloc[i]
                    wvol = min(WMAX, (VOL_TARGET / sig)) if sig > 0 else 0.0
                    conf = (pbull - 0.5) / 0.5
                    wconf = wvol * max(conf, 0.0)
                    if cur_ftilde < 1e-9:
                        wt = BASELINE_FRAC * wconf  # D8
                    else:
                        wt = cur_ftilde * wconf
                    pos[i] = min(wt, WMAX)
                else:
                    if pbull >= P_BULL_ENTRY and slope.iloc[i] > 0:
                        cur_active = True
                        entry_px = close.iloc[i]
                        peak = entry_px
                        age = 0
                        sig = sig_hat.iloc[i]
                        wvol = min(WMAX, (VOL_TARGET / sig)) if sig > 0 else 0.0
                        conf = (pbull - 0.5) / 0.5
                        wconf = wvol * max(conf, 0.0)
                        if cur_ftilde < 1e-9:
                            wt = BASELINE_FRAC * wconf
                        else:
                            wt = cur_ftilde * wconf
                        pos[i] = min(wt, WMAX)
                    # else: stays flat (0.0)

        w = pd.Series(pos, index=idx).reindex(oos).fillna(0.0)
        # T+1 execution: weight decided at close t applies to r_{t+1} (D5).
        applied = w.shift(1).fillna(0.0)
        r = close.reindex(oos).pct_change().fillna(0.0)
        dW = (applied - applied.shift(1).fillna(0.0)).abs()
        cost = dW * k + gam * (dW**1.5)
        port = applied * r - cost
        equity = (1.0 + port.fillna(0.0)).cumprod()
        # No zero-filling through warmup: start at first OOS weight date.
        B = pd.DataFrame({"GLD": applied}, index=oos)
        X = pd.DataFrame({"GLD": r + 1.0}, index=oos)
        first = oos[0]
        B = B.loc[first:]
        X = X.loc[first:]
        equity = equity.loc[first:]
        return ForecastToFillResults(B=B, X=X, equity=equity)


__all__ = ["ForecastToFill", "FTF_MODE_REGISTRY", "ForecastToFillResults", "MODE_REGISTRY"]


# ===========================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        r = eq.pct_change().dropna()
        yrs = len(r) / 252.0
        cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        annvol = float(r.std() * np.sqrt(252.0))
        return cagr, sharpe, maxdd, annvol

    print("Source (FAST, net, 2015-2025, T+0): Sharpe 2.88, CAGR 2.65%, vol 0.91%, MaxDD 0.52%. T+1: Sharpe 2.28.")
    print("Ours: GLD proxy, T+1 execution (D5) -> compare vs T+1 = 2.28.")
    for _mode in FTF_MODE_REGISTRY:
        _algo = ForecastToFill.from_registry(_mode)
        _res = _algo.run()
        _c, _s, _d, _v = _stats(_res.equity)
        _w = _res.B["GLD"]
        _active = float((_w.abs() > 1e-3).mean())
        print(
            f"{_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} "
            f"vol={_v:.2%} active={_active:.1%} "
            f"({_res.equity.index.min().date()} -> "
            f"{_res.equity.index.max().date()})"
        )
