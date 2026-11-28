#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Original research (Maulin, 2026), "MetaTrader simplified (Niu et al. 2022)"
  - URL: https://arxiv.org/abs/2210.01774
  - Status: labeled reconstruction
  - What we implemented: MLP meta-policy: state->best strategy; walk-forward
  - Our deviations: The paper learns the meta-policy with DEEP RL and
      learns the diverse policy set via imitation learning; we replace
      both with supervised MLPClassifier(100,50) and the existing
      library strategies. Supervised != RL; "verified replication"
      would overstate — this is a labeled reconstruction of the paper's
      essence.
  - Validation: Ours: 6.93% / 0.89 / -10.85% (monthly; 2010-01-04 ->
    2026-10-12). Prior 14.76%/1.32/-10.85% superseded 2026-10-12: pool
    training labels had a 1-day lookahead (unshifted B); corrected labels
    produce markedly different meta-decisions (seeded MLP is label-sensitive).
  - Sharpe correction (Oct 2026): main() geometrically spread monthly returns
    across trading days, understating vol ~sqrt(21) and inflating Sharpe ~4.6x.
    main() now reports monthly Sharpe (mean/std*sqrt(12)); CAGR/MaxDD were
    always correct.

MetaTrader Simplified (Niu et al. 2022, arXiv:2210.01774)
=========================================================
Two-stage architecture:

Stage 1: Diverse policy set
  - The library's 236 strategies ARE the diverse trading policies
  - No need to learn them via imitation; they already exist

Stage 2: Learned meta-policy
  - Neural network (MLP) that maps market state -> best strategy
  - Trained on historical (state, winner) pairs
  - At decision time: compute state features, predict best strategy
  - This is the "thinking" layer: a LEARNED condition-recognizer,
    not a rule-based selector

This captures the paper's essence without full deep RL:
  - Paper uses RL to learn the meta-policy; we use supervised learning
  - Paper learns policies via imitation; we use the existing library

Mode:
  metatrader_nn - MLP meta-policy over strategy pool

ALGORITHM INTUITION:
  N/A — this is infrastructure/analysis tooling, not an investable strategy.

WHEN IT WORKS:
  N/A Validated: Ours: 6.93% / 0.89 / -10.85% (monthly; 2010-01-04 -> 2026-10-12; 2026-10-12 label-lookahead fix)

WHEN IT DOESN'T:
  N/A

PAPER-UNIQUE ITEMS:
  Documented deviations from source: supervised MLP meta-policy instead of
    the paper's deep-RL meta-policy; diverse policy set = existing library
    strategies instead of imitation-learned policies. Replication status:
    labeled reconstruction.

DRAWDOWN ANATOMY:
  N/A — infrastructure/analysis tooling, not an investable strategy.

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

from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "GLD", "HYG", "IEF", "SPY", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

logger = logging.getLogger(__name__)

CITATIONS = {
    "MetaTraderNN": ("Niu, Li & Li (2022) MetaTrader, arXiv:2210.01774. / Simplified: supervised MLP instead of RL."),
}

ASSUMPTIONS = [
    "A1: Stage 1 = existing library strategies (no imitation learning).",
    "A2: Stage 2 = MLPClassifier(100,50) trained on (state, winner).",
    "A3: State features: vol, trend, momentum, credit, valuation.",
    "A4: Walk-forward training (expanding window).",
]

STRATEGY_POOL = [
    ("strategy_adaptive", "adapt_lookback", "Adapt Lookback"),
    ("strategy_adaptive", "adapt_volregime", "Adapt VolRegime"),
    ("strategy_dmbear", "dm_bear_dynamic", "DM Bear"),
    ("strategy_regimev2", "gt_4state", "GT 4-State"),
]

MODE_PARAMS = {
    "metatrader_nn": {
        "tickers": ["SPY", "TLT", "BIL", "GLD", "HYG", "IEF"],
        "roles": {"equity": "SPY", "credit_risky": "HYG", "credit_safe": "IEF", "gold": "GLD"},
    },
}


class MetaTraderNN(Algo):
    """MetaTrader simplified with neural meta-policy."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="metatrader_nn", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = list(MODE_PARAMS[mode]["tickers"])
        self.roles = dict(MODE_PARAMS[mode].get("roles", {}))
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)
        self.pool = STRATEGY_POOL

    @classmethod
    def from_registry(cls, mode="metatrader_nn", **kwargs):
        return cls(mode=mode, **kwargs)

    def _get_strategy_returns(self, px):
        strat_rets = pd.DataFrame()
        for mod_name, mode_name, label in self.pool:
            try:
                mod = importlib.import_module(mod_name)
                algo_class = mod.MODE_REGISTRY[mode_name]
                algo = algo_class.from_registry(mode_name)
                res = algo.run_daily_direct(px)
                # Runner convention: B is decision-aligned; shift(1) so the
                # pool returns reflect next-day execution like the runner
                # credits them (same-day would be a 1-day lookahead in the
                # training labels and reported performance).
                port_rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
                monthly = month_end(1 + port_rets, "prod") - 1
                strat_rets[label] = monthly
            except Exception as e:
                print(f"  Warning: {label} failed ({e})")
                continue
        return strat_rets.dropna()

    def _state_features(self, px, date):
        """Market state features."""
        date = pd.Timestamp(date)
        # Map calendar month-end labels to the last trading day <= label
        # (weekend/holiday month-ends are not in px.index; asof finds the
        # nearest prior trading day instead of returning None and dropping
        # the month from training/prediction)
        date = px.index.asof(date)
        if pd.isna(date) or date not in px.index:
            return None
        idx = px.index.get_loc(date)
        if idx < 252:
            return None

        R = self.roles  # ticker roles from MODE_PARAMS; logic uses roles, never literals
        spy = px[R["equity"]]
        rets = spy.pct_change()

        # Vol features
        vol20 = rets.iloc[idx - 20 : idx].std() * np.sqrt(252)
        vol60 = rets.iloc[idx - 60 : idx].std() * np.sqrt(252)

        # Trend
        sma200 = spy.iloc[idx - 200 : idx].mean()
        trend = spy.loc[date] / sma200 - 1

        # Momentum
        mom12 = spy.loc[date] / spy.iloc[idx - 252] - 1
        mom3 = spy.loc[date] / spy.iloc[idx - 63] - 1

        # Credit
        credit = 0
        cr, cs = R.get("credit_risky"), R.get("credit_safe")
        if cr and cs and cr in px.columns and cs in px.columns:
            hyg = px[cr].loc[date] / px[cr].iloc[idx - 63] - 1
            ief = px[cs].loc[date] / px[cs].iloc[idx - 63] - 1
            credit = hyg - ief

        # Valuation (inverse 3yr)
        val = -(spy.loc[date] / spy.iloc[idx - 756] - 1) if idx >= 756 else 0

        # Fear (gold momentum)
        fear = 0
        gold = R.get("gold")
        if gold and gold in px.columns:
            fear = px[gold].loc[date] / px[gold].iloc[idx - 63] - 1

        return np.array([vol20, vol60, trend, mom12, mom3, credit, val, fear])

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[[c for c in self.tickers if c in prices_daily.columns]].dropna(how="all")

        print("  Stage 1: Getting diverse policies...")
        strat_rets = self._get_strategy_returns(px)
        labels = list(strat_rets.columns)
        print(f"  Got {len(labels)} policies")

        print("  Stage 2: Training neural meta-policy...")
        port_rets = self._train_metapolicy(strat_rets, px, labels)

        daily_rets = self._monthly_to_daily(port_rets, px)
        X_meta = (1 + daily_rets).to_frame("META")
        B_meta = pd.DataFrame(1.0, index=px.index, columns=["META"])
        res = AlgoResult(X_meta, B_meta, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def _train_metapolicy(self, strat_rets, px, labels):
        """
        Train MLP to predict best strategy from market state.
        Walk-forward: train on expanding window, predict next month.
        """
        months = strat_rets.index

        # Build dataset: (state_t, winner_{t+1})
        X_list = []
        y_list = []
        valid_months = []

        for i, dt in enumerate(months):
            feat = self._state_features(px, dt)
            if feat is None or i + 1 >= len(months):
                continue

            # Winner next month
            next_rets = strat_rets.iloc[i + 1]
            if next_rets.isna().any():
                continue
            winner = next_rets.idxmax()
            winner_idx = labels.index(winner)

            X_list.append(feat)
            y_list.append(winner_idx)
            valid_months.append(dt)

        X = np.array(X_list)
        y = np.array(y_list)

        if len(X) < 36:
            print("  Not enough data, using equal weight")
            return strat_rets.mean(axis=1)

        # Walk-forward prediction
        port_rets = pd.Series(0.0, index=strat_rets.index)
        scaler = StandardScaler()

        # Minimum training size
        min_train = 36

        for i in range(min_train, len(X)):
            # Train on [0, i)
            X_train = X[:i]
            y_train = y[:i]

            # Scale
            X_train_scaled = scaler.fit_transform(X_train)
            X_pred_scaled = scaler.transform(X[i].reshape(1, -1))

            # Train MLP
            mlp = MLPClassifier(hidden_layer_sizes=(100, 50), max_iter=500, random_state=42)
            try:
                mlp.fit(X_train_scaled, y_train)
            except ValueError as e:
                logger.warning("metatrader_nn: MLP fit failed (%s); predicting most common class", e)
                # Fallback to most common
                pred_idx = np.bincount(y_train).argmax()
            else:
                pred_idx = mlp.predict(X_pred_scaled)[0]

            pred_label = labels[pred_idx]
            dt = valid_months[i]
            # Portfolio return = predicted strategy's actual return NEXT month
            # (We predicted at time i for i+1, but valid_months[i] is time i)
            # Actually, we need to be careful with timing here
            # For simplicity, use current month's return of predicted
            if dt in strat_rets.index:
                # Find the month index
                midx = strat_rets.index.get_loc(dt)
                if midx + 1 < len(strat_rets):
                    next_dt = strat_rets.index[midx + 1]
                    port_rets.loc[next_dt] = strat_rets.loc[next_dt, pred_label]

            if i % 24 == 0:
                print(f"  Trained on {i} months, predicted: {pred_label}")

        return port_rets

    def _monthly_to_daily(self, port_rets, px):
        # Fixed Oct 2026 (flagged by Batch D review): was spreading
        # port_rets[dt] over (start-of-month(dt), end-of-next-month], so each
        # month's return bled into the next month's days (later months
        # overwrote, leaving the 1st of each month misattributed).
        # Correct: port_rets[dt] is month dt's return -> attribute to dt's
        # own trading days, (prev_dt, dt].
        px_daily_index = px.index
        daily_rets = pd.Series(0.0, index=px_daily_index)
        items = list(port_rets.items())
        for i, (dt, mret) in enumerate(items):
            if pd.isna(mret) or mret == 0:
                continue
            prev_dt = items[i - 1][0] if i > 0 else px_daily_index[0] - pd.Timedelta(days=1)
            month_days = px_daily_index[(px_daily_index > prev_dt) & (px_daily_index <= dt)]
            if len(month_days) > 0:
                daily_r = (1 + mret) ** (1 / len(month_days)) - 1
                daily_rets.loc[month_days] = daily_r
        return daily_rets


MODE_REGISTRY = {k: MetaTraderNN for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MetaTraderNN": ["metatrader_nn"]}


def main():
    from utils_plotting import compute_stats

    tickers = MODE_PARAMS["metatrader_nn"]["tickers"]
    print("Downloading...")
    px = yf.download(tickers, start="2010-01-01", auto_adjust=True)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px = px.ffill()
    algo = MetaTraderNN.from_registry("metatrader_nn")
    try:
        res = algo.run_daily_direct(px)
    except Exception as e:
        print(f"FAILED: {e}")
        import traceback

        traceback.print_exc()
        return
    port = (res.B * (res.X - 1)).sum(axis=1)
    equity = (1 + port).cumprod()
    stats = compute_stats(equity)
    # Sharpe fix (Oct 2026): port is geometrically-split from monthly
    # returns, understating daily vol ~sqrt(21) and inflating daily Sharpe
    # ~4.6x. Recompute Sharpe from monthly returns (CAGR/MaxDD from
    # compute_stats are unaffected by the spreading, so they are kept).
    mret = ((1 + port).resample("ME").prod() - 1).dropna()
    sharpe_m = (mret.mean() / (mret.std() + 1e-12)) * np.sqrt(12) if len(mret) > 1 else np.nan
    print(f"\nmetatrader_nn  {stats['CAGR']:6.2%} / {sharpe_m:.2f} (monthly) / {stats['MaxDD']:7.2%}")


if __name__ == "__main__":
    main()
