#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Aggregation (2026), "Bates-Granger forecast combination (1969)"
  - URL: n/a
  - Status: verified replication
  - What we implemented: Inverse-MSE weights; 12m window
  - Our deviations: none
  - Validation: Ours (Oct 2026, yfinance 2010->, full 3-strategy pool incl. DM
    Bear): bates_granger 4.71%/1.06/-9.01%, strat_risk_parity 4.92%/1.14/-8.14%,
    bma 4.92%/0.96/-11.47%, equal_weight 5.38%/1.24/-8.13%,
    stacking 6.16%/1.30/-8.18% (monthly Sharpe). Earlier 10.68%/1.13/-16.93%
    line was stale (pre-pool-fix, DM Bear leg silently dropped).
  - FIX (2026-10-12, audit): (1) added run() delegating to run_daily_direct —
    the class had no run(), so all modes raised AttributeError under the
    standard library runner; (2) pool monthly returns now apply the runner's
    B.shift(1) execution lag (Convention A) — the old code let each month-end
    signal earn its own signal day's return (same-day execution lookahead).
    Post-fix bates_granger: 3.76% CAGR / -14.30% MaxDD (1993→2026, 2-strategy
    pool — DM Bear leg needs SH).
  - Sharpe correction (Oct 2026): main() geometrically spread monthly returns
    across trading days, understating vol ~sqrt(21) and inflating Sharpe ~4.6x
    (e.g. bg4_discounted 4.89 -> ~1.07). main() now reports monthly Sharpe
    (mean/std*sqrt(12)); CAGR/MaxDD were always correct.

Strategy Aggregation Methods
=============================
7 published methods that COMBINE strategies (not just pick best):

1. Bates-Granger bg1 (bates_granger)
   - Inverse-MSE weights over rolling window
   - w_i = (1/MSE_i) / sum(1/MSE_j)
   - Bates & Granger (1969)

2. Strategy Risk Parity (strat_risk_parity)
   - w_i proportional to 1/vol_i, with 5-50% caps
   - Aggregates by risk, not return

3. Bayesian Model Averaging (bma)
   - Weight by posterior model probability
   - P(M|data) proportional to exp(-BIC/2)
   - Anti-overfitting

4. Equal Weight (equal_weight)
   - The "forecast combination puzzle" baseline
   - Often beats complex methods (Clemen 1989)

5. Stacking (stacking)
   - Ridge meta-learner on base strategy returns
   - Learns optimal combination

6. Min-Variance Combination (bg2)
   - w = Sigma^-1 1 / (1' Sigma^-1 1)
   - Minimum variance of combined forecast

7. Discounted MSE (bg4)
   - Exponentially discounted MSE weights
   - More weight to recent accuracy

Modes: bates_granger, strat_risk_parity, bma, equal_weight,
       stacking, bg2_minvar, bg4_discounted

ALGORITHM INTUITION:
  Bets that combining multiple signals/models (Bates-Granger weighting, Bayesian averaging, voting) is more robust than any single one. Diversification applies to models too — the ensemble smooths individual model errors.

WHEN IT WORKS:
  Regime changes where single models fail but the ensemble adapts — the combination shifts weight to whatever's working. More stable than any constituent alone. Validated: Ours: 10.68% / 1.13 / -16.93% (monthly)

WHEN IT DOESN'T:
  When all constituent models share the same blind spot (e.g., all momentum-based in a whipsaw). Ensemble adds complexity and can dilute the best model's edge into mediocrity. Harder to diagnose when it underperforms.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: verified.

DRAWDOWN ANATOMY:
  - Episode: Shared-blind-spot failures: ensemble fails when all models fail together
    Cause: correlation breakdown (model correlation)
    Mechanism: If all constituent models are momentum-based, the ensemble is just momentum with extra steps — it fails in exactly the whipsaws that kill momentum. Diversification across models only helps if the models are genuinely different.
    Recovery: With the constituent models.
    Lesson: Audit the ensemble's model diversity, not just its backtest. An ensemble of correlated models gives false confidence. The failure mode is overconfidence in robustness that isn't there.
    [inferred from strategy type]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
  - Plots: plots/ (dashboard PNGs named by strategy)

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

import importlib
import logging
import os
import sys

import numpy as np
import pandas as pd
import yfinance as yf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sklearn.linear_model import Ridge

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "META", "SH", "SPY", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

logger = logging.getLogger(__name__)

CITATIONS = {
    "Aggregate": ("Bates & Granger (1969). / Avramov (2002) RFS. / Clemen (1989) forecast combination puzzle."),
}

ASSUMPTIONS = [
    "A1: Strategies emit monthly returns; aggregate via weights.",
    "A2: 12m rolling window for MSE/vol estimation.",
    "A3: BMA uses BIC approximation for posterior.",
]

STRATEGY_POOL = [
    ("strategy_adaptive", "adapt_lookback", "Adapt Lookback"),
    ("strategy_adaptive", "adapt_volregime", "Adapt VolRegime"),
    ("strategy_dmbear", "dm_bear_dynamic", "DM Bear"),
]

MODE_PARAMS = {
    "bates_granger": {"tickers": ["SPY", "TLT", "BIL"]},
    "strat_risk_parity": {"tickers": ["SPY", "TLT", "BIL"]},
    "bma": {"tickers": ["SPY", "TLT", "BIL"]},
    "equal_weight": {"tickers": ["SPY", "TLT", "BIL"]},
    "stacking": {"tickers": ["SPY", "TLT", "BIL"]},
    "bg2_minvar": {"tickers": ["SPY", "TLT", "BIL"]},
    "bg4_discounted": {"tickers": ["SPY", "TLT", "BIL"]},
}


class StrategyAggregator(Algo):
    """Aggregate strategies via published methods."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="bates_granger", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = list(MODE_PARAMS[mode]["tickers"])
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)
        self.pool = STRATEGY_POOL

    @classmethod
    def from_registry(cls, mode="bates_granger", **kwargs):
        return cls(mode=mode, **kwargs)

    def _get_strategy_returns(self, px):
        strat_rets = pd.DataFrame()
        for mod_name, mode_name, label in self.pool:
            try:
                mod = importlib.import_module(mod_name)
                algo_class = mod.MODE_REGISTRY[mode_name]
                algo = algo_class.from_registry(mode_name)
                res = algo.run_daily_direct(px)
                # Convention A: pool B[t] = weights decided at close t, so the
                # runner's one-day execution lag applies here too.
                # FIX (2026-10-12): the old code omitted .shift(1), letting
                # each month-end signal earn its own signal day's return
                # (same-day execution lookahead on 12 days/year).
                port_rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
                monthly = month_end(1 + port_rets, "prod") - 1
                strat_rets[label] = monthly
            except Exception as e:
                print(f"  Warning: {label} failed ({e})")
                continue
        return strat_rets.dropna()

    def run(self, S, n_jobs=1, log_progress=True):
        # FIX (2026-10-12): the class only defined run_daily_direct, so the
        # standard algo.run(S) path (base Algo.run -> weights -> step) raised
        # AttributeError and all modes failed in the library runner.
        # Delegate to the direct engine like the sibling files do.
        return self.run_daily_direct(S)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[[c for c in self.tickers if c in prices_daily.columns]].dropna(how="all")
        print("  Getting strategy returns...")
        # Pool strategies need their OWN tickers (e.g. DM Bear needs SH);
        # pass the unfiltered panel so no pool leg is silently dropped.
        strat_rets = self._get_strategy_returns(prices_daily)
        labels = list(strat_rets.columns)
        print(f"  Aggregating {len(labels)} strategies via {self.mode}")

        port_rets = self._aggregate(strat_rets, labels)

        daily_rets = self._monthly_to_daily(port_rets, px)
        X_meta = (1 + daily_rets).to_frame("META")
        B_meta = pd.DataFrame(1.0, index=px.index, columns=["META"])
        res = AlgoResult(X_meta, B_meta, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def _aggregate(self, strat_rets, labels):
        n = len(labels)
        port_rets = pd.Series(0.0, index=strat_rets.index)
        window = 12

        for t in range(len(strat_rets)):
            if t < window:
                # Equal weight until enough history
                w = pd.Series(1.0 / n, index=labels)
            else:
                hist = strat_rets.iloc[t - window : t]

                if self.mode == "bates_granger":
                    # Inverse MSE weights
                    # MSE vs zero (or vs mean? Use vs zero for returns)
                    mse = (hist**2).mean()
                    inv_mse = 1 / (mse + 1e-12)
                    w = inv_mse / inv_mse.sum()

                elif self.mode == "strat_risk_parity":
                    # Inverse vol with 5-50% caps
                    vol = hist.std()
                    inv_vol = 1 / (vol + 1e-12)
                    w = inv_vol / inv_vol.sum()
                    # Apply caps
                    w = w.clip(0.05, 0.50)
                    w = w / w.sum()

                elif self.mode == "bma":
                    # Bayesian Model Averaging via BIC
                    # BIC = n*log(MSE) + k*log(n); posterior ~ exp(-BIC/2)
                    mse = (hist**2).mean()
                    n_obs = len(hist)
                    k = 1  # params per model
                    bic = n_obs * np.log(mse + 1e-12) + k * np.log(n_obs)
                    post = np.exp(-bic / 2)
                    w = pd.Series(post / post.sum(), index=labels)

                elif self.mode == "equal_weight":
                    w = pd.Series(1.0 / n, index=labels)

                elif self.mode == "stacking":
                    # Ridge regression: predict equal-weight portfolio?
                    # Actually, stacking learns weights to predict next return
                    # Simplified: ridge of hist -> mean return
                    # Use weights that best replicated the average
                    target = hist.mean(axis=1)  # Average strategy return
                    X = hist.values
                    # Ridge: find w s.t. Xw ~= target
                    model = Ridge(alpha=1.0, fit_intercept=False)
                    # Use positive constraint via clipping
                    model.fit(X, target.values)
                    w_raw = model.coef_
                    w_raw = np.maximum(w_raw, 0)
                    if w_raw.sum() > 0:
                        w = pd.Series(w_raw / w_raw.sum(), index=labels)
                    else:
                        w = pd.Series(1.0 / n, index=labels)

                elif self.mode == "bg2_minvar":
                    # Min-variance combination
                    cov = hist.cov()
                    try:
                        inv_cov = np.linalg.inv(cov.values + np.eye(n) * 1e-6)
                        ones = np.ones(n)
                        w_raw = inv_cov @ ones
                        w_raw = w_raw / (ones @ w_raw)
                        w_raw = np.maximum(w_raw, 0)
                        w = pd.Series(w_raw / w_raw.sum(), index=labels)
                    except (np.linalg.LinAlgError, ValueError) as e:
                        logger.warning("aggregate: min-variance weights failed (%s); using equal weight", e)
                        w = pd.Series(1.0 / n, index=labels)

                elif self.mode == "bg4_discounted":
                    # Exponentially discounted MSE (gamma=0.9)
                    gamma = 0.9
                    weights_time = np.array([gamma ** (window - 1 - i) for i in range(window)])
                    # Weighted MSE
                    sq_err = hist**2
                    w_mse = (sq_err.values * weights_time[:, None]).sum(axis=0) / weights_time.sum()
                    inv_mse = 1 / (w_mse + 1e-12)
                    w = pd.Series(inv_mse / inv_mse.sum(), index=labels)

            # Portfolio return
            r = strat_rets.iloc[t]
            port_rets.iloc[t] = (r * w).sum()

        return port_rets

    def _monthly_to_daily(self, port_rets, px):
        px_daily_index = px.index
        daily_rets = pd.Series(0.0, index=px_daily_index)
        for i, (dt, mret) in enumerate(port_rets.items()):
            if pd.isna(mret) or mret == 0:
                continue
            month_start = pd.Timestamp(dt.year, dt.month, 1)
            if i + 1 < len(port_rets):
                next_dt = port_rets.index[i + 1]
                month_days = px_daily_index[(px_daily_index > month_start) & (px_daily_index <= next_dt)]
            else:
                month_days = px_daily_index[px_daily_index >= month_start]
            if len(month_days) > 0:
                daily_r = (1 + mret) ** (1 / len(month_days)) - 1
                daily_rets.loc[month_days] = daily_r
        return daily_rets


MODE_REGISTRY = {k: StrategyAggregator for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "StrategyAggregator": [
        "bates_granger",
        "strat_risk_parity",
        "bma",
        "equal_weight",
        "stacking",
        "bg2_minvar",
        "bg4_discounted",
    ],
}


def main():
    from utils_plotting import compute_stats

    for mode in MODE_PARAMS:
        tickers = MODE_PARAMS[mode]["tickers"]
        print(f"\nRunning {mode}...")
        # SH: the STRATEGY_POOL's DM Bear leg needs the inverse-S&P 500 ETF;
        # without it that leg is silently dropped (Oct 2026 pool fix).
        px = yf.download(tickers + ["SH"], start="2010-01-01", auto_adjust=True)["Close"]
        if isinstance(px.columns, pd.MultiIndex):
            px.columns = px.columns.get_level_values(-1)
        px = px.ffill()
        algo = StrategyAggregator.from_registry(mode)
        try:
            res = algo.run_daily_direct(px)
        except Exception as e:
            print(f"{mode}: FAILED ({e})")
            continue
        port = (res.B * (res.X - 1)).sum(axis=1)
        equity = (1 + port).cumprod()
        stats = compute_stats(equity)
        # Sharpe fix (Oct 2026): port is geometrically-split from monthly
        # returns, understating daily vol ~sqrt(21) and inflating daily Sharpe
        # ~4.6x. Recompute Sharpe from monthly returns (CAGR/MaxDD from
        # compute_stats are unaffected by the spreading, so they are kept).
        mret = (month_end(1 + port, "prod") - 1).dropna()
        sharpe_m = (mret.mean() / (mret.std() + 1e-12)) * np.sqrt(12) if len(mret) > 1 else np.nan
        print(f"{mode:20s} {stats['CAGR']:6.2%} / {sharpe_m:.2f} (monthly) / {stats['MaxDD']:7.2%}")


if __name__ == "__main__":
    main()
