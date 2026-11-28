#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
STATISTICAL JUMP MODEL 0/1 STRATEGY (Shu, Yu & Mulvey 2024)
=============================================================

1. SOURCE
   Paper: Yizhan Shu, Chenyu Yu & John M. Mulvey, "Downside Risk Reduction
   Using Regime-Switching Signals: A Statistical Jump Model Approach",
   arXiv:2402.05272 [q-fin.PM, q-fin.ST] (Feb 2024, rev Aug 2024);
   published Journal of Asset Management 25(5), 493-507 (2024).
   URL: https://arxiv.org/abs/2402.05272
   Replication status: faithful re-implementation of the disclosed procedure.
   What was implemented: the paper's "0/1 strategy" on the S&P 500 — 100% in
   the index when a bull regime is anticipated, 100% in the risk-free asset
   when a bear regime is anticipated — with regimes from a statistical jump
   model (JM). JM objective: min_{Theta,S} sum_t 0.5*||x_t - theta_{s_t}||^2 +
   lambda * sum_t 1(s_t != s_{t-1}), K=2 states (paper v3 §3.4; the shared
   regime_models objective omits the 1/2 factor, so the lam_grid below is
   the paper's Table 3 grid doubled — see [D8]), fit by coordinate descent
   (DP for the state sequence given centroids, closed-form centroids given
   the sequence; Bemporad et al. 2018; Nystrup et al. 2020a,b). Features (3,
   from the excess-return series only): EWM downside deviation (halflife 10
   trading days), EWM Sortino ratios (halflives 20 and 60). Jump penalty
   lambda chosen MONTHLY by time-series cross-validation: for each candidate
   lambda, online regime inference over an 8-year lookback validation window,
   0/1 traded with 1-day delay and 10bp one-way costs; lambda with the highest
   validation Sharpe is used for the following month. Training window 12
   years (3000 trading days), rolling. Online inference: DP over a trailing
   window with fixed centroids, last state taken as the prevailing regime.
   The hmm_01_sp500 mode replicates the paper's HMM benchmark (2-state
   Gaussian HMM on daily returns, bear = higher-volatility state, rolling-mean
   smoothing over k in {0,2,4,8,20} days selected by the same monthly CV).
   Deviations (all labeled):
     [D1] Equity leg = SPY ETF total return from 1993-01-29 (paper: S&P 500
          total-return index from Bloomberg from 1970). With the paper's
          12y-train + 8y-validation requirement, our out-of-sample window is
          2013->2026 vs the paper's 1990->2023.
     [D2] Risk-free leg = synthetic T-bill total-return series built from
          FRED DTB3 (paper: 3-month T-bill yield per country from GFD). Same
          economic concept; ours is directly tradable-equivalent.
          PIT timing (fixed 2026-11-17, verdict batch E2): month m accrues
          at the DTB3 rate observed at the end of month m-1 — the rate
          known when the month begins. Before the fix each month accrued
          at its OWN month-end rate (a small look-ahead on the cash leg).
          Measured effect (runner trial, Nov-13-vintage data, vs the
          Nov 16 baseline): jm_01_sp500 CAGR 4.90% -> 4.80%, Sharpe
          0.73 -> 0.72, MaxDD unchanged (-20.36%); jm_01_sp500_short
          5.00% -> 5.00% (MaxDD -22.63% -> -21.75%); hmm_01_sp500
          unchanged (6.40% / 0.81).
     [D3] Lambda-selection validation uses a single causal forward-DP pass
          (argmin ending state per day) instead of the paper's per-day
          trailing-window online inference — ~1000x faster; the TEST-month
          signals that drive reported performance use the exact per-day
          trailing-window procedure. Hyperparameter selection only.
     [D4] Feature scaling order: x*sqrt(2) on DD / x/sqrt(2) on Sortinos,
          then z-scored on the training window (paper states both transforms;
          order unspecified).
     [D5] EWM min_periods = halflife (paper unspecified); feature warmup is
          immaterial given the 20-year pre-OOS history.
     [D6] Online trailing window W = 250 trading days (paper cites Nystrup et
          al. 2020a's efficient online method without stating W).
     [D7] HMM benchmark refit quarterly with warm start (paper: monthly refit
          implied); k-smoothing selection stays monthly as in the paper.
     [D8] Lambda scaling (Nov 19, 2026; [D11] in the sandbox rebuild):
          the paper's loss is l(x, theta) := 1/2 ||x - theta||^2 (v3 §3.4,
          Table 3 grid {0, 5, 15, 35, 70, 150}), but the shared
          regime_models objective omits the 1/2 factor
          (min sum_t ||x_t - theta||^2 + lambda * jumps), so a nominal
          lambda there equals HALF the paper's penalty. The lam_grid in
          MODE_REGISTRY is therefore the paper's Table 3 grid DOUBLED,
          {0, 10, 30, 70, 140, 300} in regime_models units, so each grid
          point carries the paper's effective penalty. Fit, lambda
          selection and inference all use this one convention; do NOT
          "correct" the grid back to the paper's numbers without also
          changing regime_models (shared with strategy_verma_hmm.py —
          do not modify it). Previously the grid was undoubled, i.e.
          selected lambdas ran at half the paper's effective penalty.
   Validation: ours vs paper Table 4 (1990-2023, 10bp costs, 1-day delay):
     S&P 500 JM 0/1: paper 11.2% CAGR / 13.1% vol / 0.68 Sharpe / -26.6% MDD
     vs B&H 10.2% / 18.2% / 0.48 / -55.2%; HMM 0/1: 8.5% / 11.3% / 0.54 / -28.9%.
     Our window differs ([D1]); see WHERE TO FIND RESULTS.
   Measured OOS (2026-11-19, 10bp costs, after [D8] lambda doubling;
   data vintage 2026-11-13/15; standalone OOS-window metrics, runner
   CAGR/Sharpe in parentheses):
     jm_01_sp500 (2012-10-01->2026-11-15): 7.57% / 8.46% / 0.89 / -20.42%
       (runner 5.29% / 0.78), bull 67.5% of days, median lambda 30
       (doubled units; paper-equivalent 15), turnover 389%/yr.
       SPY B&H same window: 14.35% / 14.14% / 1.01 / -33.72%.
       Pre-[D8] same window, undoubled grid: 7.72% / 8.57% / 0.90 /
       -18.25% (runner 4.80% / 0.72), median lambda 35, turnover 319%/yr.
       Doubling the grid did NOT raise the selected effective penalty
       (CV re-selects lower nominal values; median paper-equivalent
       17.5 -> 15) and did not cut turnover — it rose (319% -> 389%/yr).
     jm_01_sp500_short (2004-12-01->2026-11-15): 5.78% / 9.09% / 0.64 /
       -22.59% (runner 4.91% / 0.59), bull 66.5%, median lambda 30,
       turnover 369%/yr. SPY B&H: 10.77% / 16.75% / 0.64 / -55.19%.
     Prior vintage (2026-10-11, undoubled grid, from data/shu_val_*.parquet):
     jm_01_sp500 (2012-10-01->2026-10-11): 6.42% / 8.47% / 0.76 / -20.30%,
       bull 67.9%, median lambda 35. SPY B&H: 14.73% / 14.13% / 1.04 /
       -33.72%. jm_01_sp500_short (2004-12-01->2026-10-11): 5.12% /
       9.31% / 0.55 / -19.38%, bull 67.6%. SPY B&H: 11.04% / 16.79% /
       0.66 / -55.19%.
     Verdict: Sharpe HIGHER than paper (0.89 vs 0.68) with much lower vol
     and MaxDD, but lower CAGR — our OOS windows (post-2004/post-2012)
     miss the 2000-02 and (for jm_01_sp500) 2008 bears where the JM's
     dodge adds the most value. In strong bulls the 0/1 gives up return
     for crash protection, as designed. The [D8] grid correction is
     paper-faithful labeling, not a performance fix: turnover stays
     ~7-9x the paper's 44%/yr (the sandbox [D3] experiment, Nov 19 2026,
     shows the validation proxy does not explain the gap).

2. ALGORITHM INTUITION
   A bear market is not just "high volatility" — it is high downside risk
   with negative risk-adjusted return. The jump model clusters recent
   risk/return features (downside deviation + two Sortino ratios) into two
   persistent regimes, penalizing every regime switch by lambda. The penalty
   is the whole trick: plain k-means (lambda=0) flips ~10x/year on noise;
   lambda~50-100 flips <1x/year, matching business-cycle frequency. Because
   the penalty is chosen by DIRECTLY maximizing the validation Sharpe of the
   0/1 strategy (not a statistical criterion), the selected smoothness is
   the one that would have traded best. The 0/1 strategy then simply sits out
   the persistent bad regimes: most of the gain comes from dodging the big
   drawdowns (dot-com, GFC, COVID, 2022), not from timing precision.

3. WHEN IT WORKS / WHEN IT DOESN'T
   Works when bear markets are persistent, multi-month affairs with elevated
   downside deviation and negative Sortino (2000-02, 2008, 2020, 2022): the
   model exits within ~2-3 weeks and re-enters after the rebound confirms.
   Doesn't work when (a) crashes are V-shaped and faster than the detection
   latency — the paper documents ~half-a-month latency at COVID onset AND
   exit, so the strategy dodged the -20% drawdown but missed part of the
   snapback; (b) markets oscillate violently sideways (whipsaw: exit/re-enter
   around the penalty threshold); (c) the "bear" regime has positive drift
   (model stays in, correctly — but then adds no value over buy-and-hold).

4. PAPER-UNIQUE ITEMS
   lambda grid {0, 10, 30, 70, 140, 300} in regime_models units = paper
   Table 3 {0, 5, 15, 35, 70, 150} (paper's loss carries a 1/2 factor the
   shared objective omits — see [D8]); typical selected lambda 50-100 in
   paper units (<1 shift/year). 12y training / 8y validation / monthly
   lambda update; 10bp one-way costs; 1-day trading delay (signal at end of
   day t traded at end of t+1, position earns from t+1 close). Features: EWM
   DD halflife 10d; EWM Sortino halflives 20d, 60d; DD x sqrt(2), Sortino /
   sqrt(2). K=2 states; bull = centroid with lower DD + higher Sortinos.
   HMM benchmark: 2-state Gaussian HMM on raw daily returns, bear = high-vol
   state, smoothing k in {0,2,4,8,20} (rolling mean of bear indicator > 0.5).

5. DRAWDOWN ANATOMY
   Paper-reported (1990-2023, S&P 500): JM 0/1 MaxDD -26.6% vs B&H -55.2% and
   HMM -28.9%; JM turnover only 44%/yr vs HMM 141%/yr (persistence pays).
   COVID-19 (Feb-Jun 2020) [paper, observed]: ~half-month latency both
   entering and exiting; prevented ~20% drawdown but missed part of the
   rebound — latency at the END of a crash is the strategy's structural cost.
   2022 inflation bear [paper]: regime captured, participated in drawdown
   avoidance. Observed on our 2013->2026 window: see WHERE TO FIND RESULTS.

6. WHERE TO FIND RESULTS
   - Paper map: data/paper_algorithm_map.csv (search strategy_shu_jump)
   - Validation: data/shu_jump_validation_20261011.csv
   - This file's main(): python3 strategy_shu_jump.py [--years N]
     (default full history; --years 5 for a fast smoke backtest)

7. MAINTENANCE NOTE FOR AI AGENTS
   If you modify this strategy's logic, thresholds, universe, rebalance
   rules, or data sources, you MUST update the documentation sections
   above to match. Specifically:
   - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
   - New validation run -> update WHERE TO FIND RESULTS with new file paths
   - New drawdown episode observed -> append to DRAWDOWN ANATOMY
   - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
   Do NOT modify regime_models.py's jump-model objective; it is shared with
   strategy_verma_hmm.py.
"""

import os

import numpy as np
import pandas as pd

from algo import Algo
from regime_models import (
    fit_gaussian_hmm,
    fit_jump_model,
    forward_filter,
    jump_online_state,
)
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": ["DTB3"],
    "parquet": [".parquet", "_lambdas.parquet"],
    "csv": ["fred_cache.csv", "taa_prices.csv"],
}

# ============================================================
# MODE REGISTRY — per-algorithm ticker roles
# ============================================================
# "cash": "TBILL" is a synthetic T-bill total-return series built at run
# time from FRED DTB3 (same approach as strategy_carlsonvanguard.py).
# Algo logic reads tickers from self.config["tickers"], never literals.
MODE_REGISTRY = {
    "jm_01_sp500": {
        "tickers": {"equity": "SPY", "cash": "TBILL"},
        "model": "jump",
        "train_years": 12,
        "valid_years": 8,
        "lam_grid": (0.0, 10.0, 30.0, 70.0, 140.0, 300.0),  # paper Table 3 grid doubled — see [D8]
        "online_window": 250,
        "n_restarts": 3,
    },
    "jm_01_sp500_short": {
        "tickers": {"equity": "SPY", "cash": "TBILL"},
        "model": "jump",
        "train_years": 8,
        "valid_years": 4,
        "lam_grid": (0.0, 10.0, 30.0, 70.0, 140.0, 300.0),  # paper Table 3 grid doubled — see [D8]
        "online_window": 250,
        "n_restarts": 3,
    },
    "hmm_01_sp500": {
        "tickers": {"equity": "SPY", "cash": "TBILL"},
        "model": "hmm",
        "train_years": 12,
        "valid_years": 8,
        "k_grid": (0, 2, 4, 8, 20),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ShuJumpRegime": ["jm_01_sp500", "jm_01_sp500_short", "hmm_01_sp500"]}

SQRT2 = np.sqrt(2.0)
TRADING_DAYS_YEAR = 252
COST_BPS = 10.0  # paper's one-way transaction cost


def _repo_data_path(*parts):
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", *parts)


def _load_dtb3():
    """Daily 3-month T-bill rate (annualized %, FRED DTB3), local cache."""
    from data_loader import load_fred_with_fallback

    dtb3 = load_fred_with_fallback("DTB3", csv_path=_repo_data_path("fred_cache.csv"), force_local=True)
    if dtb3 is None or dtb3.dropna().empty:
        raise ValueError("FRED DTB3 unavailable — cannot build T-bill leg.")
    return dtb3.ffill()


def _synthetic_tbill_prices(dates: pd.DatetimeIndex, dtb3: pd.Series) -> pd.Series:
    """Daily synthetic T-bill total-return price series.

    Monthly simple return = (DTB3 annualized %) / 12, spread evenly
    (geometric) across the month's trading days. PIT timing (fixed
    2026-11-17, verdict batch E2): month m accrues at the rate observed
    at the end of month m-1 — the rate actually known when month m
    begins. Before the fix each month accrued at its OWN month-end rate
    (a small look-ahead on the cash leg, <~0.1bp/day). Construction
    otherwise matches strategy_carlsonvanguard.py, which keeps the
    own-month-end convention (labeled there).
    """
    dtb3 = dtb3.reindex(dates).ffill().bfill()
    me = dtb3.dropna(how="all").groupby(dtb3.dropna(how="all").index.to_period("M")).tail(1)
    me.index = pd.DatetimeIndex(me.index).to_period("M").to_timestamp("M")
    monthly_ret = me / 100.0 / 12.0
    # Shift by one month: month m's accrual uses month m-1's month-end
    # rate. The first month has no prior rate; the existing bfill below
    # covers that single edge month.
    monthly_ret = monthly_ret.set_axis(monthly_ret.index.to_period("M")).shift(1)
    monthly_ret.index = monthly_ret.index.to_timestamp("M")
    month_end = dates.to_period("M").to_timestamp("M")
    months = pd.DatetimeIndex(sorted(set(month_end)))
    r_m = monthly_ret.reindex(months).ffill().bfill()
    n_days = month_end.value_counts()
    r_m_day = r_m.reindex(month_end).to_numpy()
    n_day = n_days.reindex(month_end).to_numpy()
    r_d = (1.0 + r_m_day) ** (1.0 / n_day) - 1.0
    return pd.Series(1.0 + r_d, index=dates).cumprod()


def _compute_features(excess: pd.Series) -> pd.DataFrame:
    """Paper Table 2 features from the excess-return series.

    EWM downside deviation (halflife 10d); EWM Sortino ratios (halflives
    20d, 60d). DD x sqrt(2); Sortinos / sqrt(2) [D4].
    """
    neg2 = excess.clip(upper=0.0) ** 2
    dd10 = np.sqrt(neg2.ewm(halflife=10, min_periods=10, adjust=False).mean())
    dd20 = np.sqrt(neg2.ewm(halflife=20, min_periods=20, adjust=False).mean())
    dd60 = np.sqrt(neg2.ewm(halflife=60, min_periods=60, adjust=False).mean())
    m20 = excess.ewm(halflife=20, min_periods=20, adjust=False).mean()
    m60 = excess.ewm(halflife=60, min_periods=60, adjust=False).mean()
    with np.errstate(divide="ignore", invalid="ignore"):
        s20 = (m20 / dd20).replace([np.inf, -np.inf], 0.0).fillna(0.0)
        s60 = (m60 / dd60).replace([np.inf, -np.inf], 0.0).fillna(0.0)
    feats = pd.DataFrame(
        {
            "dd10": dd10 * SQRT2,
            "sort20": s20 / SQRT2,
            "sort60": s60 / SQRT2,
        },
        index=excess.index,
    )
    return feats.dropna()


def _sharpe_01(sig, eq_ret, cash_ret, cost_bps=COST_BPS):
    """Annualized Sharpe of the 0/1 strategy on a signal series.

    Paper timing: signal at end of day t is traded at end of day t+1, so the
    position held on day d is sig[d-2]; 10bp one-way cost on changes.
    """
    sig = pd.Series(sig, index=eq_ret.index)
    pos = sig.shift(2).fillna(0.0)
    ret = pos * eq_ret + (1.0 - pos) * cash_ret
    ret = ret - (cost_bps / 1e4) * pos.diff().abs().fillna(0.0)
    exc = ret - cash_ret
    sd = exc.std()
    if sd == 0 or np.isnan(sd):
        return -np.inf
    return np.sqrt(TRADING_DAYS_YEAR) * exc.mean() / sd


class ShuJumpRegime(Algo):
    """0/1 regime-switching strategy: statistical jump model (Shu et al. 2024).

    Bull regime -> 100% equity; bear regime -> 100% T-bills, with the
    paper's 1-day trading delay.
    """

    PRICE_TYPE = "absolute"

    # --------------------------------------------------------
    @classmethod
    def from_registry(cls, mode="jm_01_sp500", **kwargs):
        """Instantiate from MODE_REGISTRY (used by run_all_strategies.py)."""
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown ShuJumpRegime mode: {mode}")
        cfg = MODE_REGISTRY[mode].copy()
        cfg.update(kwargs)
        return cls(mode=mode, config=cfg, **cfg)

    # --------------------------------------------------------
    def __init__(self, mode="jm_01_sp500", tickers=None, config=None, tbill_rate=None, **kwargs):
        super().__init__(**kwargs)
        self.config = dict(config) if config else {}
        self.tickers = dict(tickers) if tickers else dict(self.config.get("tickers", {}))
        if not self.tickers:
            raise ValueError("tickers dict (role -> ticker) is required.")
        self.mode = mode
        self.model = self.config.get("model", "jump")
        self.train_years = int(self.config.get("train_years", 12))
        self.valid_years = int(self.config.get("valid_years", 8))
        self.lam_grid = tuple(self.config.get("lam_grid", (0.0, 10.0, 30.0, 70.0, 140.0, 300.0)))
        self.k_grid = tuple(self.config.get("k_grid", (0, 2, 4, 8, 20)))
        self.online_window = int(self.config.get("online_window", 250))
        self.n_restarts = int(self.config.get("n_restarts", 3))
        self.equity_ticker = self.tickers["equity"]
        self.cash_ticker = self.tickers["cash"]
        self.investable = [self.equity_ticker, self.cash_ticker]
        self.tbill_rate = tbill_rate  # lazy-loaded in run()
        # diagnostics
        self.lam_history_ = []
        self.n_bull_days_ = 0

    # --------------------------------------------------------
    # Signal engines (all causal)
    # --------------------------------------------------------
    def _jump_signals(self, feats, eq_ret, cash_ret, log_progress=True):
        """Monthly-lambda JM 0/1 signals. Returns Series of 1 (bull)/0 (bear)."""
        idx = feats.index
        F = feats.values.astype(float)
        T = len(idx)
        train_n = self.train_years * TRADING_DAYS_YEAR
        valid_n = self.valid_years * TRADING_DAYS_YEAR
        W = self.online_window

        # first trading day of each month (integer positions)
        per = idx.to_period("M").to_numpy()
        month_starts = np.concatenate([[0], np.where(per[1:] != per[:-1])[0] + 1])
        # month end (exclusive) positions
        month_ends = np.concatenate([month_starts[1:], [T]])

        bull = np.full(T, np.nan)
        lam_hist = []
        n_months = sum(1 for ms in month_starts if ms >= train_n + valid_n)
        done = 0
        for ms, me in zip(month_starts, month_ends, strict=False):
            if ms < train_n + valid_n:
                continue
            te = ms  # train/validation end (exclusive)
            tr = F[te - train_n : te]
            va = F[te - valid_n : te]
            mu = tr.mean(axis=0)
            sd = tr.std(axis=0)
            sd[sd == 0] = 1.0
            Ztr = (tr - mu) / sd
            Zva = (va - mu) / sd
            # --- lambda selection on validation window -----------------
            # Causal single-pass forward DP per lambda [D3]; the argmin
            # ending state each day proxies the paper's per-day online
            # inference for hyperparameter selection only.
            from regime_models import jump_dp_path

            eq_v = eq_ret.iloc[te - valid_n : te]
            ca_v = cash_ret.iloc[te - valid_n : te]
            best_lam, best_sh, best_cent = None, -np.inf, None
            for lam in self.lam_grid:
                cent, _, _ = fit_jump_model(
                    Ztr, lam, n_states=2, n_restarts=self.n_restarts, seed=(ms * 131 + int(lam * 10)) % (2**31)
                )
                path = jump_dp_path(Zva, cent, lam)
                score = -cent[:, 0] + cent[:, 1] + cent[:, 2]
                bull_state = int(np.argmax(score))
                sig = pd.Series((path == bull_state).astype(float), index=eq_v.index)
                sh = _sharpe_01(sig, eq_v, ca_v)
                if sh > best_sh:
                    best_sh, best_lam, best_cent = sh, lam, cent
            score = -best_cent[:, 0] + best_cent[:, 1] + best_cent[:, 2]
            bull_state = int(np.argmax(score))
            lam_hist.append((idx[ms], best_lam))
            # --- exact per-day trailing-window online inference --------
            # for the test month (paper's procedure)
            for i in range(ms, me):
                lo = max(0, i - W + 1)
                Zw = (F[lo : i + 1] - mu) / sd
                s = jump_online_state(Zw, best_cent, best_lam, window=W)
                bull[i] = 1.0 if s == bull_state else 0.0
            done += 1
            if log_progress and done % 24 == 0:
                print(f"  [JM] {done}/{n_months} months, last={idx[ms].date()} lam={best_lam}")
        self.lam_history_ = lam_hist
        return pd.Series(bull, index=idx)

    def _hmm_signals(self, rets, eq_ret, cash_ret, log_progress=True):
        """HMM-benchmark 0/1 signals (paper's benchmark, Bulla et al. 2011)."""
        idx = rets.index
        R = rets.values.astype(float).reshape(-1, 1)
        T = len(idx)
        train_n = self.train_years * TRADING_DAYS_YEAR
        valid_n = self.valid_years * TRADING_DAYS_YEAR

        per = idx.to_period("M").to_numpy()
        month_starts = np.concatenate([[0], np.where(per[1:] != per[:-1])[0] + 1])
        month_ends = np.concatenate([month_starts[1:], [T]])

        bull = np.full(T, np.nan)
        prev = None
        done = 0
        n_months = sum(1 for ms in month_starts if ms >= train_n + valid_n)
        for mi, (ms, me) in enumerate(zip(month_starts, month_ends, strict=False)):
            if ms < train_n + valid_n:
                continue
            te = ms
            # refit quarterly (warm start) [D7]
            if prev is None or (mi % 3 == 0):
                nr = 3 if prev is None else 1
                fit = fit_gaussian_hmm(R[te - train_n : te], 2, n_restarts=nr, max_iter=80, seed=ms, init=prev)
                prev = {k: fit[k] for k in ("pi", "A", "means", "covs")}
            else:
                fit = prev
            var = np.array([fit["covs"][k][0, 0] for k in range(2)])
            bear_state = int(np.argmax(var))
            # k-smoothing selection on validation window (monthly)
            alpha_v = forward_filter(R[te - valid_n : te], fit["pi"], fit["A"], fit["means"], fit["covs"])
            bear_ind = pd.Series((alpha_v.argmax(axis=1) == bear_state).astype(float), index=idx[te - valid_n : te])
            eq_v = eq_ret.iloc[te - valid_n : te]
            ca_v = cash_ret.iloc[te - valid_n : te]
            best_k, best_sh = 0, -np.inf
            for k in self.k_grid:
                sm = bear_ind.rolling(k, min_periods=1).mean() > 0.5 if k > 0 else bear_ind
                sig = pd.Series(1.0 - sm.values, index=eq_v.index)
                sh = _sharpe_01(sig, eq_v, ca_v)
                if sh > best_sh:
                    best_sh, best_k = sh, k
            # test month: causal filtered states with chosen k
            alpha_t = forward_filter(R[te - train_n : me], fit["pi"], fit["A"], fit["means"], fit["covs"])
            seg = alpha_t[train_n:]
            bear_m = pd.Series((seg.argmax(axis=1) == bear_state).astype(float), index=idx[ms:me])
            if best_k > 0:
                bear_m = (bear_m.rolling(best_k, min_periods=1).mean() > 0.5).astype(float)
            bull[ms:me] = 1.0 - bear_m.values
            done += 1
            if log_progress and done % 24 == 0:
                print(f"  [HMM] {done}/{n_months} months, last={idx[ms].date()} k={best_k}")
        return pd.Series(bull, index=idx)

    # --------------------------------------------------------
    # Unified run()
    # --------------------------------------------------------
    def run(self, S, n_jobs=1, log_progress=True):
        if self.tbill_rate is None:
            self.tbill_rate = _load_dtb3()
        S = S.copy()
        if self.equity_ticker not in S.columns:
            raise ValueError(f"Missing equity ticker {self.equity_ticker}")
        # synthetic cash leg over the full panel
        S[self.cash_ticker] = _synthetic_tbill_prices(S.index, self.tbill_rate)
        px = S[[self.equity_ticker, self.cash_ticker]].dropna()
        eq_ret = px[self.equity_ticker].pct_change(fill_method=None)
        cash_ret = px[self.cash_ticker].pct_change(fill_method=None)

        if self.model == "jump":
            excess = eq_ret - cash_ret
            feats = _compute_features(excess)
            # align returns to feature index
            eq_a = eq_ret.reindex(feats.index)
            ca_a = cash_ret.reindex(feats.index)
            sig = self._jump_signals(feats, eq_a, ca_a, log_progress=log_progress)
        else:
            rets = eq_ret.to_frame()
            sig = self._hmm_signals(rets, eq_ret, cash_ret, log_progress=log_progress)

        # Paper's 1-day delay: signal at end of day t is traded at end of
        # day t+1, i.e. weights row d = signal[d-1]. The framework's own
        # B.shift(1) in compute_daily_returns then earns from t+1 close.
        pos = sig.shift(1)
        B = pd.DataFrame(0.0, index=px.index, columns=[self.equity_ticker, self.cash_ticker])
        B.loc[pos.index, self.equity_ticker] = pos.fillna(0.0).values
        B.loc[pos.index, self.cash_ticker] = 1.0 - pos.fillna(0.0).values
        # no signal yet -> stay in cash (already 0/1); also fill leading NaN
        B = B.fillna(0.0)
        B[self.cash_ticker] = B[self.cash_ticker].where(B[[self.equity_ticker, self.cash_ticker]].sum(axis=1) > 0, 1.0)

        X = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X[self.investable], B[self.investable])
        self._last_result = res
        self.n_bull_days_ = int((pos.fillna(0.0) > 0.5).sum())
        return res


# ============================================================
# Standalone smoke test / validation
# ============================================================
def _perf_summary(equity, label):
    rets = equity.pct_change().dropna()
    yrs = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = equity.iloc[-1] ** (1 / yrs) - 1
    vol = rets.std() * np.sqrt(252)
    mdd = (equity / equity.cummax() - 1).min()
    print(f"{label}: CAGR {cagr:6.2%}  Vol {vol:6.2%}  Sharpe {cagr / vol:5.2f}  MaxDD {mdd:6.2%}")
    return cagr, vol, mdd


def main():
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--years", type=int, default=0, help="limit to last N years (0 = full history)")
    ap.add_argument("--modes", type=str, default="jm_01_sp500", help="comma-separated modes")
    ap.add_argument("--save", type=str, default="", help="save B/X to data/<name>.parquet for validation")
    args = ap.parse_args()

    from data_loader import load_prices_with_fallback

    modes = [m.strip() for m in args.modes.split(",")]
    tickers = sorted({t for m in modes for t in MODE_REGISTRY[m]["tickers"].values() if t != "TBILL"})
    prices = load_prices_with_fallback(tickers, csv_path=_repo_data_path("taa_prices.csv"), force_local=True)
    if args.years:
        prices = prices.last(f"{args.years}YE")

    for mode in modes:
        print(f"\n===== mode: {mode} =====")
        algo = ShuJumpRegime.from_registry(mode)
        res = algo.run(prices, log_progress=True)
        eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()).cumprod()
        eq = eq.loc[eq.index >= res.B.dropna(how="all").index[0]]
        _perf_summary(eq, mode)
        nb = getattr(algo, "n_bull_days_", 0)
        print(f"bull days: {nb} / {len(eq)} ({nb / max(len(eq), 1):.1%})")
        if getattr(algo, "lam_history_", None):
            lams = pd.Series([l for _, l in algo.lam_history_])
            print(f"lambda selected: median {lams.median():.0f}, mean {lams.mean():.1f}")
        if args.save:
            out = _repo_data_path(f"{args.save}_{mode}.parquet")
            pd.concat({"B": res.B, "X": res.X}, axis=1).to_parquet(out)
            print(f"saved {out}")
            lh = getattr(algo, "lam_history_", [])
            if lh:
                pd.DataFrame(lh, columns=["date", "lambda"]).to_parquet(
                    _repo_data_path(f"{args.save}_{mode}_lambdas.parquet")
                )


if __name__ == "__main__":
    main()
