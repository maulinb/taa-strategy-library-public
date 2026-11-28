#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Thinking v2 (2026), "Holdings-overlap penalized selection"
  - URL: n/a
  - Status: original research / simplified reconstructions (not verified
    replications of Hodges et al. 2017 / Ang et al. 2017 / FactSet 2026)
  - What we implemented: overlap-penalized meta-selector; Hodges-Ang
    feature Ridge selectors; two-level regime->family->pick; factor-
    diversity pair selection. All selectors pick at month-end and hold
    for the NEXT month.
  - Our deviations: 2026-10-10 lookahead fixes (see PAPER-UNIQUE ITEMS).
  - Validation (POST-FIX Oct 13 2026 — pool execution fixed to runner
    convention B.shift(1), unfiltered price frame; PRIOR Oct-10 numbers
    WITHDRAWN — pool strategies were read with same-day execution
    (lookahead-inflated) and DM Bear was silently dropped by the ticker
    filter): re-run pending.
  - Validation (POST-FIX Oct 10 2026 — genuine walk-forward, next-month attribution; honest numbers): overlap_penalty 9.08%/1.01/-15.52%, hodges_ang 6.62%/0.69/-22.51% (2010+), two_level 7.00%/0.71/-20.20%, factor_diversity 9.08%/1.01/-15.52%. PRIOR numbers WITHDRAWN (lookahead-inflated). HARDENING (Oct 10 2026): NaN feature guard in hodges_ang (skip months with NaN HYG/IEF); main() reports monthly Sharpe (daily was ~4.6x inflated). POOL NOTE: overlap_penalty and factor_diversity produce byte-identical curves with the current 3-strategy pool — both degenerate to static 50/50 of the same pair. Minimum useful pool is 4+ diverse strategies; with 3 the meta-selection has no room to differentiate.

Advanced Thinking Selectors (v2)
=================================
Four new strategies based on literature findings:

1. Overlap-Penalized Meta-Selector (overlap_penalty)
   - Novel: holdings-overlap as SELECTION (not just diagnostic)
   - Penalize meta-picker for selecting highly-overlapping strategies
   - Based on: diversification illusion literature (ETF.com 2026)

2. Hodges-Ang Feature Selector (hodges_ang)
   - Uses documented macro predictor -> factor mapping
   - TED/TERM spreads predict Value/Momentum at 6M+
   - CPI/PPI predict Value at 1Y+
   - Per-strategy regressors with THESE features (not generic vol/trend)
   - Based on: Hodges et al. (2017) JPM; Jacobs Levy catalog

3. Two-Level Regime Selector (two_level)
   - FactSet (2026) architecture: regime -> family weights -> picks
   - Level 1: macro regime forecast (expansion/contraction)
   - Level 2: regime determines which STRATEGY FAMILY gets capital
   - Level 3: pick best within family
   - Based on: FactSet (2026) Timing Signal Composites

4. Factor-Diversity Selector (factor_diversity)
   - Pre-pass: rolling factor regression per strategy
   - Decompose into factor loadings (market, value, momentum, quality)
   - Select for FACTOR-DIVERSITY, not name-diversity
   - Based on: Ang et al. (2017) FAJ

Modes:
  overlap_penalty   - Holdings-overlap penalized selection
  hodges_ang        - Hodges-Ang predictor set
  two_level         - Two-level regime -> family -> pick
  factor_diversity  - Factor-decomposition + diversity selection

ALGORITHM INTUITION:
  A meta-selector over a pool of TAA strategies. The bet: no single
  strategy wins in every regime, but the regime (expansion/contraction,
  macro predictors, factor crowding, holdings overlap) predicts which
  strategy family to hold next month. Selection is diversification-aware
  (overlap penalty) or diversity-seeking (factor diversity), not raw
  past-return chasing.

WHEN IT WORKS:
  Persistent regimes where the regime->family mapping is stable
  (two_level's core bet). Needs re-validation after the Oct 10 2026
  lookahead fixes; prior numbers are withdrawn (see SOURCE).

WHEN IT DOESN'T:
  Whipsaw regimes (selector rotates at each flip, paying the switch);
  noisy feature->winner links estimated on short walk-forward windows;
  meta-selection adds a second layer of overfitting on top of the pool
  strategies' own parameter risk.

PAPER-UNIQUE ITEMS:
  - 2026-10-10 lookahead fixes: (1) hodges_ang Ridge models were fit on
    the FULL sample (in-sample); now genuinely walk-forward (refit each
    month-end on pairs known through that date, scaler fit on the train
    window only, >=24 train months).
  - (2) All four selectors previously earned the CURRENT month's return
    for a selection made at that month-end (one-month execution
    lookahead); now the selection is held for the NEXT month.
  - (3) _monthly_to_daily previously spread each month-end return over
    (start-of-month, end-of-next-month], overlapping adjacent months
    (later months overwrote earlier ones); now port_rets[dt] maps to
    days (prev_dt, dt].
  - Replication status: original research — simplified reconstructions,
    not verified replications of the cited papers.

DRAWDOWN ANATOMY:
  needs review — prior episodes described CAPE valuation timing (stale
  boilerplate, unrelated to this meta-selector) and prior drawdown stats
  were computed with the lookahead bugs fixed on 2026-10-10. Re-populate
  from a post-fix validation run.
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
import os
import sys

import numpy as np
import pandas as pd
import yfinance as yf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "GLD", "HYG", "IEF", "META", "QQQ", "SPY", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

CITATIONS = {
    "ThinkV2": (
        "Hodges et al. (2017) JPM. / "
        "Jacobs Levy (2017) Factor Timing. / "
        "FactSet (2026) Regime Composites. / "
        "Ang et al. (2017) FAJ."
    ),
}

ASSUMPTIONS = [
    "A1: Overlap = cosine similarity of holdings vectors.",
    "A2: Hodges-Ang: TERM/TED proxies from HYG/IEF/TLT.",
    "A3: Two-level: regime -> family (trend/defensive/vol) -> best in family.",
    "A4: Factor loadings via rolling regression on SPY/QQQ/TLT/GLD.",
]

STRATEGY_POOL = [
    ("strategy_adaptive", "adapt_lookback", "Adapt Lookback"),
    ("strategy_adaptive", "adapt_volregime", "Adapt VolRegime"),
    ("strategy_dmbear", "dm_bear_dynamic", "DM Bear"),
]

# Strategy family classification
STRATEGY_FAMILY = {
    "Adapt Lookback": "trend",
    "Adapt VolRegime": "trend",
    "DM Bear": "defensive",
}

MODE_PARAMS = {
    "overlap_penalty": {
        "tickers": ["SPY", "TLT", "BIL", "GLD", "QQQ"],
        "roles": {"equity": "SPY", "longbond": "TLT", "credit_risky": None, "credit_safe": None, "gold": "GLD"},
    },
    "hodges_ang": {
        "tickers": ["SPY", "TLT", "BIL", "GLD", "HYG", "IEF"],
        "roles": {"equity": "SPY", "longbond": "TLT", "credit_risky": "HYG", "credit_safe": "IEF", "gold": "GLD"},
    },
    "two_level": {
        "tickers": ["SPY", "TLT", "BIL", "GLD"],
        "roles": {"equity": "SPY", "longbond": "TLT", "credit_risky": None, "credit_safe": None, "gold": "GLD"},
    },
    "factor_diversity": {
        "tickers": ["SPY", "QQQ", "TLT", "GLD", "BIL"],
        "roles": {"equity": "SPY", "longbond": "TLT", "credit_risky": None, "credit_safe": None, "gold": "GLD"},
    },
}


class ThinkingV2(Algo):
    """Advanced thinking selectors."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="overlap_penalty", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = list(MODE_PARAMS[mode]["tickers"])
        self.roles = dict(MODE_PARAMS[mode].get("roles", {}))
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)
        self.pool = STRATEGY_POOL

    @classmethod
    def from_registry(cls, mode="overlap_penalty", **kwargs):
        return cls(mode=mode, **kwargs)

    def _get_strategy_data(self, px):
        strat_rets = pd.DataFrame()
        strat_holdings = {}
        for mod_name, mode_name, label in self.pool:
            try:
                mod = importlib.import_module(mod_name)
                algo_class = mod.MODE_REGISTRY[mode_name]
                algo = algo_class.from_registry(mode_name)
                res = algo.run_daily_direct(px)
                # Runner convention: B holds decision-date weights; the
                # single B.shift(1) applies next-day execution. Reading
                # res.B unshifted would grant same-day execution
                # (fixed 2026-10-13; same bug as thinkselect pre-Oct-12).
                port_rets = (res.B.shift(1).fillna(0.0) * (res.X - 1)).sum(axis=1)
                monthly = (1 + port_rets).resample("ME").prod() - 1
                strat_rets[label] = monthly
                strat_holdings[label] = res.B[res.B.notna().any(axis=1)].resample("ME").last()
            except Exception as e:
                print(f"  Warning: {label} failed ({e})")
                continue
        return strat_rets.dropna(), strat_holdings

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[[c for c in self.tickers if c in prices_daily.columns]].dropna(how="all")
        print("  Getting strategy data...")
        # Pass the UNFILTERED price frame: pool strategies select their own
        # tickers internally (e.g. DM Bear needs SH, which is not in this
        # mode's feature set). Filtering here silently dropped pool members
        # (fixed 2026-10-13; same bug as thinkselect pre-Oct-12).
        strat_rets, strat_holdings = self._get_strategy_data(prices_daily)
        labels = list(strat_rets.columns)
        print(f"  Got {len(labels)} strategies")

        if self.mode == "overlap_penalty":
            port_rets = self._overlap_penalty(strat_rets, strat_holdings, labels)
        elif self.mode == "hodges_ang":
            port_rets = self._hodges_ang(strat_rets, px, labels)
        elif self.mode == "two_level":
            port_rets = self._two_level(strat_rets, px, labels)
        else:
            port_rets = self._factor_diversity(strat_rets, px, labels)

        daily_rets = self._monthly_to_daily(port_rets, px)
        X_meta = (1 + daily_rets).to_frame("META")
        B_meta = pd.DataFrame(1.0, index=px.index, columns=["META"])
        res = AlgoResult(X_meta, B_meta, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def _overlap_penalty(self, strat_rets, strat_holdings, labels):
        """
        Novel: penalize selection for holdings overlap.
        Score = Sharpe - lambda * avg_overlap_with_selected
        """
        port_rets = pd.Series(0.0, index=strat_rets.index)
        lam = 0.5  # Overlap penalty weight
        mi = strat_rets.index

        for pos, dt in enumerate(mi):
            dt_ts = pd.Timestamp(dt)
            if pos + 1 >= len(mi):
                break  # no next month to hold through
            nxt = mi[pos + 1]
            idx = pos

            # Get holdings
            holdings = {}
            for label in labels:
                if label in strat_holdings:
                    hist = strat_holdings[label]
                    prev = hist.index[hist.index <= dt_ts]
                    if len(prev) > 0:
                        h = hist.loc[prev[-1]]
                        holdings[label] = h[h > 0.01]

            # Compute Sharpe (6m)
            if idx >= 6:
                recent = strat_rets.iloc[idx - 6 : idx]
                sharpes = recent.mean() / (recent.std() + 1e-12)
            else:
                sharpes = pd.Series(1.0, index=labels)

            # Greedy selection with overlap penalty
            selected = []
            remaining = labels.copy()

            # Pick best Sharpe first
            best = sharpes.idxmax()
            selected.append(best)
            remaining.remove(best)

            # Pick next with penalty
            for _ in range(min(1, len(remaining))):  # Pick 1 more (total 2)
                scores = {}
                for cand in remaining:
                    # Overlap with selected
                    max_ov = 0
                    for s in selected:
                        if cand in holdings and s in holdings:
                            h1 = holdings[cand]
                            h2 = holdings[s]
                            common = h1.index.intersection(h2.index)
                            if len(common) > 0:
                                # Cosine similarity
                                v1 = h1.reindex(common).fillna(0).values
                                v2 = h2.reindex(common).fillna(0).values
                                ov = np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2) + 1e-12)
                                max_ov = max(max_ov, ov)
                    # Score = Sharpe - lambda * overlap
                    scores[cand] = sharpes[cand] - lam * max_ov

                if scores:
                    best_cand = max(scores, key=scores.get)
                    selected.append(best_cand)
                    remaining.remove(best_cand)

            # Equal weight selected; hold through the NEXT month
            # (fixed 2026-10-10: previously earned the current month's
            # return, a one-month execution lookahead).
            w = pd.Series(0.0, index=labels)
            for s in selected:
                w[s] = 1.0 / len(selected)
            port_rets.loc[nxt] = (strat_rets.loc[nxt] * w).sum()

        return port_rets

    def _hodges_ang(self, strat_rets, px, labels):
        """
        Hodges-Ang predictor set:
        - TERM spread (10Y-2Y proxy: TLT vs SHY, or TLT momentum)
        - TED spread proxy (credit: HYG vs IEF)
        - Valuation (inverse of 3yr return)
        - Past returns (momentum)

        Genuine walk-forward (fixed 2026-10-10): Ridge models are refit at
        each month-end on feature/target pairs known through that month-end
        only (no full-sample fit). The selected strategy is held for the
        NEXT month.
        """
        months = strat_rets.index
        X_list = []
        y_dict = {label: [] for label in labels}
        valid_pos = []
        R = self.roles  # ticker roles from MODE_PARAMS; logic uses roles, never literals
        eq, lb = R["equity"], R.get("longbond")
        cr, cs = R.get("credit_risky"), R.get("credit_safe")

        for i, dt in enumerate(months):
            dt_ts = pd.Timestamp(dt)
            if dt_ts not in px.index:
                continue
            idx = px.index.get_loc(dt_ts)
            if idx < 756 or i + 1 >= len(months):  # Need 3yr
                continue

            # TERM proxy: long-bond 6m momentum (steepening = positive)
            term = 0
            if lb and lb in px.columns:
                term = px[lb].loc[dt_ts] / px[lb].iloc[idx - 126] - 1

            # TED/credit proxy: risky minus safe 6m
            credit = 0
            if cr and cs and cr in px.columns and cs in px.columns:
                hyg = px[cr].loc[dt_ts] / px[cr].iloc[idx - 126] - 1
                ief = px[cs].loc[dt_ts] / px[cs].iloc[idx - 126] - 1
                credit = hyg - ief

            # Valuation: inverse 3yr equity return (cheap = high)
            val = -(px[eq].loc[dt_ts] / px[eq].iloc[idx - 756] - 1)

            # Momentum: 6m equity return
            mom = px[eq].loc[dt_ts] / px[eq].iloc[idx - 126] - 1

            feat = np.array([term, credit, val, mom])
            # Guard: HYG/IEF NaN pre-2007 would poison the feature vector
            if np.isnan(feat).any():
                continue
            X_list.append(feat)
            valid_pos.append(i)
            for label in labels:
                y_dict[label].append(strat_rets[label].iloc[i + 1])

        X = np.array(X_list)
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
            best = max(preds, key=preds.get)
            port_rets.loc[months[next_k]] = strat_rets.loc[months[next_k], best]

        return port_rets

    def _two_level(self, strat_rets, px, labels):
        """
        Two-level (FactSet style):
        Level 1: macro regime -> family weights
        Level 2: pick best within family

        The selection made at month-end is held for the NEXT month
        (fixed 2026-10-10 — previously it earned the current month's
        return, a one-month execution lookahead).
        """
        mi = strat_rets.index
        port_rets = pd.Series(0.0, index=mi)

        for pos, dt in enumerate(mi):
            dt_ts = pd.Timestamp(dt)
            if dt_ts not in px.index:
                continue
            if pos + 1 >= len(mi):
                break  # no next month to hold through
            nxt = mi[pos + 1]

            idx = px.index.get_loc(dt_ts)
            if idx < 60:
                port_rets.loc[nxt] = strat_rets.loc[nxt].mean()
                continue

            # Level 1: Detect regime
            # Expansion: equity > 200d AND vol low
            # Contraction: otherwise
            spy = px[self.roles["equity"]]
            sma200 = spy.iloc[idx - 200 : idx].mean() if idx >= 200 else spy.iloc[:idx].mean()
            vol20 = spy.pct_change().iloc[idx - 20 : idx].std()
            vol60 = spy.pct_change().iloc[idx - 60 : idx].std()

            is_expansion = (spy.loc[dt_ts] > sma200) and (vol20 <= vol60)

            # Level 2: Family weights based on regime
            # Expansion -> trend family; Contraction -> defensive family
            if is_expansion:
                target_family = "trend"
            else:
                target_family = "defensive"

            # Level 3: Pick best within family (6m Sharpe)
            family_labels = [l for l in labels if STRATEGY_FAMILY.get(l) == target_family]
            if not family_labels:
                family_labels = labels

            if pos >= 6:
                recent = strat_rets.iloc[pos - 6 : pos][family_labels]
                sharpes = recent.mean() / (recent.std() + 1e-12)
                best = sharpes.idxmax()
            else:
                best = family_labels[0]

            port_rets.loc[nxt] = strat_rets.loc[nxt, best]

        return port_rets

    def _factor_diversity(self, strat_rets, px, labels):
        """
        Factor-decomposition pre-pass:
        1. Rolling factor regression per strategy (market, value, momentum)
        2. Select for factor-diversity
        """
        # Factor proxies:
        # Market: SPY
        # Value: (not directly available, use inverse QQQ as growth proxy)
        # Momentum: SPY 12m - SPY 1m (trend)

        port_rets = pd.Series(0.0, index=strat_rets.index)

        # Compute factor loadings (36m rolling)
        # Simplified: use correlation with SPY (market beta) and with momentum factor
        mi = strat_rets.index
        for pos, dt in enumerate(mi):
            pd.Timestamp(dt)
            if pos + 1 >= len(mi):
                break  # no next month to hold through
            nxt = mi[pos + 1]
            if pos < 36:
                port_rets.loc[nxt] = strat_rets.loc[nxt].mean()
                continue

            window = strat_rets.iloc[pos - 36 : pos]

            # Factor loadings: beta to SPY, and to "momentum" (proxied by QQQ-SP)
            # For simplicity, compute pairwise correlations and pick least correlated
            corr = window.corr()

            # Select 2 least correlated (most diverse)
            # Find pair with lowest correlation
            min_corr = 2.0
            best_pair = (labels[0], labels[1] if len(labels) > 1 else labels[0])
            for i, l1 in enumerate(labels):
                for j, l2 in enumerate(labels):
                    if i < j:
                        c = corr.loc[l1, l2]
                        if c < min_corr:
                            min_corr = c
                            best_pair = (l1, l2)

            # Equal weight the diverse pair; hold through the NEXT month
            # (fixed 2026-10-10: previously earned the current month's
            # return, a one-month execution lookahead).
            w = pd.Series(0.0, index=labels)
            w[best_pair[0]] = 0.5
            w[best_pair[1]] = 0.5
            port_rets.loc[nxt] = (strat_rets.loc[nxt] * w).sum()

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


MODE_REGISTRY = {k: ThinkingV2 for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ThinkingV2": ["overlap_penalty", "hodges_ang", "two_level", "factor_diversity"]}


def main():
    from utils_plotting import compute_stats

    for mode in MODE_PARAMS:
        tickers = MODE_PARAMS[mode]["tickers"]
        print(f"\n{'=' * 60}\nRunning {mode}...")
        px = yf.download(tickers, start="2010-01-01", auto_adjust=True)["Close"]
        if isinstance(px.columns, pd.MultiIndex):
            px.columns = px.columns.get_level_values(-1)
        px = px.ffill()
        algo = ThinkingV2.from_registry(mode)
        try:
            res = algo.run_daily_direct(px)
        except Exception as e:
            print(f"{mode}: FAILED ({e})")
            import traceback

            traceback.print_exc()
            continue
        port = (res.B * (res.X - 1)).sum(axis=1)
        (1 + port).cumprod()
        # Sharpe fix (Oct 2026): geometric day-split inflates daily Sharpe ~4.6x;
        # report monthly Sharpe instead.
        monthly_rets = (1 + port).resample("ME").prod() - 1
        monthly_equity = (1 + monthly_rets).cumprod()
        stats = compute_stats(monthly_equity)
        mret = monthly_rets.dropna()
        sharpe_m = (mret.mean() / (mret.std() + 1e-12)) * np.sqrt(12) if len(mret) > 1 else np.nan
        print(f"{mode:20s} {stats['CAGR']:6.2%} / {sharpe_m:.2f} (monthly) / {stats['MaxDD']:7.2%}")


if __name__ == "__main__":
    main()
