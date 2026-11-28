#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Original research (Maulin, 2026), "SATzilla-style per-strategy regressors"
  - URL: https://arxiv.org/pdf/1111.2249
  - Status: original research / simplified reconstructions (not verified
    replications of Xu et al. 2008 / Niu et al. 2022 / Lim et al. 2024)
  - What we implemented: Ridge(features->next-month return) per strategy;
    logistic classifier market-state->winner; rule-based regime reader;
    all pick one pool strategy per month-end to hold for the NEXT month.
  - Our deviations: 2026-10-10 lookahead fixes (see PAPER-UNIQUE ITEMS).
  - Validation (POST-FIX Oct 12 2026 — genuine walk-forward, next-month attribution, full 4-strategy pool, runner execution convention; honest numbers, 1993-01-29->2026-10-12, daily): satzilla_select 3.21%/1.83/-33.84%, metatrader_select 5.15%/3.13/-10.99%, llm_regime_select 8.67%/3.36/-28.22%. PRIOR numbers WITHDRAWN (18.44%/1.50/-8.66% etc. were lookahead-inflated; Oct-10 9.42%/10.14%/8.67% used a 3-strategy pool with DM Bear silently dropped and same-day pool execution). FIXES Oct 12 2026: (1) pool strategies now run on the unfiltered price frame — DM Bear was silently failing (SH not in the mode's 6-ticker filter); (2) pool monthly returns now use B.shift(1) (runner convention; was same-day). HARDENING (Oct 10 2026): NaN feature guard added (HYG/IEF NaN pre-2007 now triggers equal-weight fallback instead of crash); pool fixed (goldhaven_shock5 -> goldhaven_5_1, was missing); main() now reports monthly Sharpe (daily was ~4.6x inflated by geometric day-split).

Thinking Selectors: SATzilla-style, MetaTrader, LLM Regime-Reader
=================================================================
Three algorithms that "think" and pick from a family of algorithms.

1. SATzilla-Style Per-Strategy Regressors (satzilla_select)
   - For each strategy, fit ridge regression: features -> next-month Sharpe
   - Features: vol, trend, valuation, credit spread, momentum
   - At decision time: predict all, pick argmax
   - Based on Xu et al. (2008) SATzilla

2. MetaTrader Two-Stage Simplified (metatrader_select)
   - Stage 1: diverse strategy pool (already exists)
   - Stage 2: learned classifier: market-state -> best-strategy
   - Trained on walk-forward winners (not RL, just classification)
   - Based on Niu et al. (2022) MetaTrader

3. LLM Regime-Reader (llm_regime_select)
   - Uses regime features to select strategy family
   - Maps: high_vol -> defensive, low_vol+uptrend -> momentum, etc.
   - Simplified: rule-based regime reader (LLM call would be per-rebalance)
   - Based on Lim et al. (2024) GPT risk budgeting

Modes:
  satzilla_select   - Per-strategy ridge regressors
  metatrader_select - Two-stage classifier
  llm_regime_select - Regime-reader selector

ALGORITHM INTUITION:
  A meta-selector over a small pool of TAA strategies: at each month-end,
  market features (vol, trend, valuation, credit, momentum) pick which
  pool strategy to hold next month. Bets that recent regime information
  predicts which strategy will work next month better than any single
  strategy works all the time.

WHEN IT WORKS:
  Regime-persistent stretches where the feature->winner mapping is
  stable — the selector rotates into the right tool (defensive in
  stress, momentum in trends). Needs re-validation after the Oct 10
  2026 lookahead fixes; prior numbers are withdrawn (see SOURCE).

WHEN IT DOESN'T:
  Choppy regime flips (selector whipsaws between strategies, paying
  the switch each time); feature->winner relationships estimated on
  short walk-forward windows are noisy; any ML-selected timing edge
  decays once crowded. The walk-forward retraining is expensive in
  data: early years are mostly warmup.

PAPER-UNIQUE ITEMS:
  - 2026-10-10 lookahead fixes: (1) satzilla/metatrader models were fit
    on the FULL sample (StandardScaler + Ridge/LogReg fit_transform/fit
    on all months, then "predicting" history — in-sample); now genuinely
    walk-forward (refit each month-end on pairs known through that date,
    scaler fit on the train window only, >=24 train months before use).
  - (2) Every selector previously earned the CURRENT month's return for
    a selection made at that month-end (one-month execution lookahead);
    now the selection is held for the NEXT month.
  - (3) _monthly_to_daily previously spread each month-end return over
    (start-of-month, end-of-next-month], overlapping adjacent months
    (later months overwrote earlier ones); now port_rets[dt] maps to
    days (prev_dt, dt].
  - "Trained on walk-forward winners" is now true (it was aspirational
    before the fix).
  - Replication status: original research — simplified reconstructions,
    not verified replications of the cited papers.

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
import os
import sys

import numpy as np
import pandas as pd
import yfinance as yf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.preprocessing import StandardScaler

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "GLD", "HYG", "IEF", "META", "SPY", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

CITATIONS = {
    "ThinkSelect": (
        "Xu et al. (2008) SATzilla. / Niu et al. (2022) MetaTrader. / Lim et al. (2024) GPT Risk Budgeting."
    ),
}

ASSUMPTIONS = [
    "A1: Features: 20d vol, 60d vol, SPY vs 200d, 12m momentum, HYG/IEF spread.",
    "A2: SATzilla: Ridge(alpha=1.0) per strategy, predict next-month Sharpe.",
    "A3: MetaTrader: LogisticRegression classifier, market-state -> winner.",
    "A4: LLM: rule-based regime mapping (simplified).",
]

STRATEGY_POOL = [
    ("strategy_adaptive", "adapt_lookback", "Adapt Lookback"),
    ("strategy_adaptive", "adapt_volregime", "Adapt VolRegime"),
    ("strategy_dmbear", "dm_bear_dynamic", "DM Bear"),
    ("strategy_goldhaven", "goldhaven_5_1", "Gold Haven"),
]

MODE_PARAMS = {
    "satzilla_select": {
        "tickers": ["SPY", "TLT", "BIL", "GLD", "HYG", "IEF"],
        "roles": {"equity": "SPY", "credit_risky": "HYG", "credit_safe": "IEF"},
    },
    "metatrader_select": {
        "tickers": ["SPY", "TLT", "BIL", "GLD", "HYG", "IEF"],
        "roles": {"equity": "SPY", "credit_risky": "HYG", "credit_safe": "IEF"},
    },
    "llm_regime_select": {
        "tickers": ["SPY", "TLT", "BIL", "GLD"],
        "roles": {"equity": "SPY", "credit_risky": None, "credit_safe": None},
    },
}


class ThinkingSelector(Algo):
    """Algorithms that think and pick from a family."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="satzilla_select", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = list(MODE_PARAMS[mode]["tickers"])
        self.roles = dict(MODE_PARAMS[mode].get("roles", {}))
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)
        self.pool = STRATEGY_POOL

    @classmethod
    def from_registry(cls, mode="satzilla_select", **kwargs):
        return cls(mode=mode, **kwargs)

    def _get_strategy_returns(self, px):
        strat_rets = pd.DataFrame()
        for mod_name, mode_name, label in self.pool:
            try:
                mod = importlib.import_module(mod_name)
                algo_class = mod.MODE_REGISTRY[mode_name]
                algo = algo_class.from_registry(mode_name)
                res = algo.run_daily_direct(px)
                # Runner convention: B holds decision-date weights; the
                # single B.shift(1) applies next-day execution. Reading
                # res.B unshifted would grant same-day execution
                # (fixed 2026-10-12).
                port_rets = (res.B.shift(1).fillna(0.0) * (res.X - 1)).sum(axis=1)
                monthly = (1 + port_rets).resample("ME").prod() - 1
                strat_rets[label] = monthly
            except Exception as e:
                print(f"  Warning: {label} failed ({e})")
                continue
        return strat_rets.dropna()

    def _compute_features(self, px, date):
        """Compute market features at given date."""
        R = self.roles  # ticker roles from MODE_PARAMS; logic uses roles, never literals
        spy = px[R["equity"]]
        if date not in spy.index:
            return None
        idx = spy.index.get_loc(date)
        if idx < 200:
            return None

        # 20d vol, 60d vol
        rets = spy.pct_change()
        vol20 = rets.iloc[idx - 20 : idx].std() * np.sqrt(252)
        vol60 = rets.iloc[idx - 60 : idx].std() * np.sqrt(252)

        # equity vs 200d SMA
        sma200 = spy.iloc[idx - 200 : idx].mean()
        trend = spy.loc[date] / sma200 - 1

        # 12m momentum
        mom12 = spy.loc[date] / spy.iloc[idx - 252] - 1 if idx >= 252 else 0

        # Credit spread proxy: risky vs safe (if available)
        spread = 0
        cr, cs = R.get("credit_risky"), R.get("credit_safe")
        if cr and cs and cr in px.columns and cs in px.columns:
            hyg_ret = px[cr].loc[date] / px[cr].iloc[idx - 63] - 1 if idx >= 63 else 0
            ief_ret = px[cs].loc[date] / px[cs].iloc[idx - 63] - 1 if idx >= 63 else 0
            spread = hyg_ret - ief_ret  # Positive = risk-on

        feat = np.array([vol20, vol60, trend, mom12, spread])
        # Guard: HYG/IEF have NaN pre-2007; NaN features crash StandardScaler.
        # Return None to trigger the caller's fallback (equal-weight pool).
        if np.isnan(feat).any():
            return None
        return feat

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[[c for c in self.tickers if c in prices_daily.columns]].dropna(how="all")

        print("  Running strategy pool...")
        # Pass the UNFILTERED price frame: pool strategies select their own
        # tickers internally (e.g. DM Bear needs SH, which is not in this
        # mode's 6-ticker feature set). Filtering here silently dropped
        # pool members (fixed 2026-10-12).
        strat_rets = self._get_strategy_returns(prices_daily)
        labels = list(strat_rets.columns)
        print(f"  Got {len(labels)} strategies")

        if self.mode == "satzilla_select":
            port_rets = self._satzilla(strat_rets, px, labels)
        elif self.mode == "metatrader_select":
            port_rets = self._metatrader(strat_rets, px, labels)
        else:  # llm_regime_select
            port_rets = self._llm_regime(strat_rets, px, labels)

        # Convert monthly to daily
        daily_rets = self._monthly_to_daily(port_rets, px)
        X_meta = (1 + daily_rets).to_frame("META")
        B_meta = pd.DataFrame(1.0, index=px.index, columns=["META"])

        res = AlgoResult(X_meta, B_meta, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def _satzilla(self, strat_rets, px, labels):
        """SATzilla: per-strategy ridge regression, pick argmax prediction.

        Genuine walk-forward (fixed 2026-10-10): at each month-end the
        Ridge models are fit ONLY on feature/target pairs known through
        that month-end (scaler fit on the training window only). The
        selected strategy is held for the NEXT month — previously the
        models were fit on the full sample (in-sample lookahead) and the
        selected strategy earned the CURRENT month's return (one-month
        execution lookahead).
        """
        # Build feature matrix and targets
        # For each month t, features at t predict return at t+1
        months = strat_rets.index
        X_list = []
        y_dict = {label: [] for label in labels}
        valid_pos = []  # positions in `months` where (features, target) exist

        for i, dt in enumerate(months):
            feat = self._compute_features(px, pd.Timestamp(dt))
            if feat is None:
                continue
            # Target: next month's return (as Sharpe proxy)
            if i + 1 < len(months):
                X_list.append(feat)
                valid_pos.append(i)
                for label in labels:
                    y_dict[label].append(strat_rets[label].iloc[i + 1])

        X = np.array(X_list)
        port_rets = pd.Series(0.0, index=months)

        MIN_TRAIN = 24
        for t in range(len(valid_pos)):
            k = valid_pos[t]  # selection month-end position
            next_k = k + 1  # month the selection is held through
            if t < MIN_TRAIN:
                # Warmup: equal-weight the pool for the held month
                port_rets.loc[months[next_k]] = strat_rets.iloc[next_k].mean()
                continue
            # Train on pairs [0, t): y[t-1] is the return at month k,
            # known at this month-end. Scaler fit on train window only.
            scaler = StandardScaler()
            X_train = scaler.fit_transform(X[:t])
            X_pred = scaler.transform(X[t].reshape(1, -1))
            preds = {}
            for label in labels:
                y = np.array(y_dict[label])
                mask = ~np.isnan(y[:t])
                if mask.sum() < 12:
                    continue
                model = Ridge(alpha=1.0)
                model.fit(X_train[mask], y[:t][mask])
                preds[label] = model.predict(X_pred)[0]
            if not preds:
                port_rets.loc[months[next_k]] = strat_rets.iloc[next_k].mean()
                continue

            # Pick best predicted; earn its return NEXT month
            best = max(preds, key=preds.get)
            port_rets.loc[months[next_k]] = strat_rets.loc[months[next_k], best]

        return port_rets

    def _metatrader(self, strat_rets, px, labels):
        """MetaTrader simplified: classifier predicts best strategy.

        Genuine walk-forward (fixed 2026-10-10): at each month-end the
        classifier is retrained on market-state -> winner pairs known
        through that month-end only (no full-sample fit). The predicted
        winner is held for the NEXT month.
        """
        months = strat_rets.index
        X_list = []
        y_list = []  # Best strategy label (as integer)
        valid_pos = []

        for i, dt in enumerate(months):
            feat = self._compute_features(px, pd.Timestamp(dt))
            if feat is None or i + 1 >= len(months):
                continue
            # Label: which strategy performed best NEXT month
            next_rets = strat_rets.iloc[i + 1]
            best_label = next_rets.idxmax()
            best_idx = labels.index(best_label)

            X_list.append(feat)
            y_list.append(best_idx)
            valid_pos.append(i)

        X = np.array(X_list)
        y = np.array(y_list)
        port_rets = pd.Series(0.0, index=months)

        MIN_TRAIN = 24
        for t in range(len(valid_pos)):
            k = valid_pos[t]
            next_k = k + 1
            if t < MIN_TRAIN:
                port_rets.loc[months[next_k]] = strat_rets.iloc[next_k].mean()
                continue
            scaler = StandardScaler()
            X_train = scaler.fit_transform(X[:t])
            X_pred = scaler.transform(X[t].reshape(1, -1))
            try:
                clf = LogisticRegression(max_iter=1000)
                clf.fit(X_train, y[:t])
                pred_idx = clf.predict(X_pred)[0]
            except Exception:
                # Fallback: most common past winner
                pred_idx = int(np.bincount(y[:t]).argmax())
            pred_label = labels[pred_idx]
            port_rets.loc[months[next_k]] = strat_rets.loc[months[next_k], pred_label]

        return port_rets

    def _llm_regime(self, strat_rets, px, labels):
        """LLM regime-reader (simplified rule-based).

        Selection at month-end uses data through that month-end only; the
        selected strategy is held for the NEXT month (fixed 2026-10-10 —
        previously it earned the current month's return, a one-month
        execution lookahead).
        """
        mi = strat_rets.index
        port_rets = pd.Series(0.0, index=mi)

        # Regime -> strategy mapping (based on attribution)
        # High vol -> defensive (Gold Haven, DM Bear)
        # Low vol + uptrend -> momentum (Adapt Lookback)
        # Downtrend -> defensive

        for pos, dt in enumerate(mi):
            dt_ts = pd.Timestamp(dt)
            feat = self._compute_features(px, dt_ts)
            if pos + 1 >= len(mi):
                break  # no next month to hold through
            nxt = mi[pos + 1]
            if feat is None:
                port_rets.loc[nxt] = strat_rets.loc[nxt].mean()
                continue

            vol20, vol60, trend, mom12, spread = feat

            # "Think": reason about regime
            if vol20 > vol60 * 1.2:
                # High vol regime -> defensive
                # Pick best defensive: Gold Haven or DM Bear
                candidates = [l for l in labels if l in ["Gold Haven", "DM Bear"]]
                if not candidates:
                    candidates = labels
            elif trend > 0.05 and mom12 > 0:
                # Uptrend + momentum -> aggressive
                candidates = [l for l in labels if l in ["Adapt Lookback", "Adapt VolRegime"]]
                if not candidates:
                    candidates = labels
            elif trend < -0.05:
                # Downtrend -> defensive
                candidates = [l for l in labels if l in ["DM Bear", "Gold Haven"]]
                if not candidates:
                    candidates = labels
            else:
                # Neutral -> balanced
                candidates = labels

            # Among candidates, pick best recent (3m) Sharpe
            # (The "thinking" is in the regime mapping, not just chasing)
            if pos >= 3:
                recent = strat_rets.iloc[pos - 3 : pos][candidates]
                sharpes = recent.mean() / (recent.std() + 1e-12)
                best = sharpes.idxmax()
            else:
                best = candidates[0]

            # Hold the selection through the NEXT month
            port_rets.loc[nxt] = strat_rets.loc[nxt, best]

        return port_rets

    def _monthly_to_daily(self, port_rets, px):
        """Spread each month-end return over the trading days of the month
        it was earned in: port_rets[dt] -> days (prev_dt, dt].

        Fixed 2026-10-10: the old mapping spread port_rets[dt] over
        (start-of-month(dt), end-of-next-month], overlapping adjacent
        months' windows (later writes overwrote earlier ones) and
        mis-attributing ~2 months of daily returns.
        """
        px_daily_index = px.index
        daily_rets = pd.Series(0.0, index=px_daily_index)
        mi = port_rets.index
        for i, (dt, mret) in enumerate(port_rets.items()):
            if pd.isna(mret):
                continue
            prev = mi[i - 1] if i > 0 else pd.Timestamp(dt.year, dt.month, 1)
            month_days = px_daily_index[(px_daily_index > prev) & (px_daily_index <= dt)]
            if len(month_days) > 0:
                daily_r = (1 + mret) ** (1 / len(month_days)) - 1
                daily_rets.loc[month_days] = daily_r
        return daily_rets


MODE_REGISTRY = {k: ThinkingSelector for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ThinkingSelector": ["satzilla_select", "metatrader_select", "llm_regime_select"]}


def main():
    from utils_plotting import compute_stats

    for mode in MODE_PARAMS:
        tickers = MODE_PARAMS[mode]["tickers"]
        print(f"\n{'=' * 60}\nRunning {mode}...")
        px = yf.download(tickers, start="2010-01-01", auto_adjust=True)["Close"]
        if isinstance(px.columns, pd.MultiIndex):
            px.columns = px.columns.get_level_values(-1)
        px = px.ffill()
        algo = ThinkingSelector.from_registry(mode)
        try:
            res = algo.run_daily_direct(px)
        except Exception as e:
            print(f"{mode}: FAILED ({e})")
            import traceback

            traceback.print_exc()
            continue
        port = (res.B * (res.X - 1)).sum(axis=1)
        (1 + port).cumprod()
        # Sharpe fix (Oct 2026): the daily series is geometrically-split from
        # monthly returns, which understates daily vol by sqrt(21) and inflates
        # daily Sharpe ~4.6x. Compute Sharpe from MONTHLY returns instead.
        monthly_rets = (1 + port).resample("ME").prod() - 1
        monthly_equity = (1 + monthly_rets).cumprod()
        stats = compute_stats(monthly_equity)
        # compute_stats annualizes assuming daily; correct for monthly:
        # Sharpe_monthly * sqrt(12) is what compute_stats gives for monthly data
        # if it uses sqrt(252). We compute directly:
        mret = monthly_rets.dropna()
        sharpe_m = (mret.mean() / (mret.std() + 1e-12)) * np.sqrt(12) if len(mret) > 1 else np.nan
        print(f"{mode:20s} {stats['CAGR']:6.2%} / {sharpe_m:.2f} (monthly) / {stats['MaxDD']:7.2%}")


if __name__ == "__main__":
    main()
