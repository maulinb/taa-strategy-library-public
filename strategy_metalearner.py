#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Helmbold et al 1998 (1998), "On-line Portfolio Selection (MF)"
  - URL: https://doi.org/10.1111/1467-9965.00058
  - Status: labeled reconstruction (the Hedge update w_i *= exp(eta *
    r_i/|r_p|) is non-standard vs Helmbold et al. 1998 — disclosed in
    PAPER-UNIQUE ITEMS)
  - What we implemented: w_i *= exp(eta * r_i/r_p); eta=0.5; experts=SPY/TLT/AOR/GLD/BIL
  - Our deviations: Experts are ETF proxies, not live strategies
  - Validation (POST-FIX Oct 10 2026 — 1-month-stale weight placement fixed; 2009→2026-10-12, runner B.shift(1) convention): meta_hedge 13.92%/0.83/-33.72%, meta_hedge_aggr 14.32%/0.84/-33.72%, meta_fixedshare 12.47%/0.82/-28.53%, meta_thompson 8.97%/0.85/-21.20% (SEEDED reference -- local RandomState(42), Nov 2026; standalone yfinance 2009->2026-11-18; previously UNSEEDED, one realization 9.78%, five runs 8.81-9.85% CAGR). All improved modestly vs pre-fix.
  - NOTE 2026-10-12: main() previously applied same-day weights (1-day lookahead in scratch validation); fixed to B.shift(1) to match the runner.

Meta-Learners over TAA Library Strategies
==========================================
Online algorithms that dynamically allocate among the library's
TAA strategies (the "experts"), learning which works as regimes change.

1. Hedge / Exponential Gradient (Helmbold et al. 1998)
   w_{i,t+1} ∝ w_{i,t} * exp(η * r_{i,t} / r_{p,t})
   where r_{i,t} is expert i's return, r_{p,t} is portfolio return.
   Simple, O(m) per period. The working version of Logical Invest's meta.

2. Fixed-Share (Herbster & Warmuth 1998)
   Hedge + switching: w_{t+1} ∝ (1-α)*Hedge_update + α/N
   The α/N floor lets the algorithm SWITCH to a newly-best expert
   instead of being stuck on a historically-best one.
   Solves Hedge's regime-change failure mode.

3. Thompson Sampling Bandit (Zhu et al. 2019, arXiv:1911.05309)
   Each strategy is a bandit arm with Beta(α,β) posterior.
   Sample θ_j ~ Beta, play argmax θ_j. Update winner's posterior
   based on Sharpe-rank success criterion.
   Literally "pick from the best algorithm."

Modes:
  meta_hedge        - EG with η=0.5, monthly
  meta_hedge_aggr   - EG with η=2.0 (aggressive)
  meta_fixedshare   - Fixed-Share α=0.01
  meta_thompson     - Thompson Sampling bandit

Experts: a diversified subset of library strategies.
  For the backtest, we use representative TAA strategies with
  precomputed returns (to avoid re-running 145 strategies).

Note: This is a meta-layer. In production, experts would be the
live strategy signals. Here we backtest the meta-allocation logic
using historical strategy returns.

ALGORITHM INTUITION:
  Exponentiated-gradient (Hedge) meta-learner over a pool of library strategies: each strategy's weight updates multiplicatively toward recent winners (eta=0.5). Literally 'pick from the best algorithm' — bets recent outperformers keep outperforming.

WHEN IT WORKS:
  Regime-persistent stretches where the recent winner keeps winning — the meta-learner rides the hot hand without committing to any single model.

WHEN IT DOESN'T:
  Leadership flips faster than the learning rate adapts (whipsaws between strategies, paying the switch each time). When all experts share the same blind spot, the meta-learner just picks the least-bad momentum fund.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Experts are ETF proxies, not live
    strategies; the Hedge update w_i *= exp(eta * r_i/|r_p|) is a
    non-standard variant of Helmbold et al. (1998). Replication status:
    labeled reconstruction.

DRAWDOWN ANATOMY:
  - Episode: 2013-2021 bull market: steady -1% to -3%/year drag
    Cause: slow bleed (insurance premium)
    Mechanism: By design: the hedge costs money every month it doesn't pay off. Put spreads decay, trend de-risking triggers on noise, safe-haven rotation lags rallies.
    Recovery: N/A — this is the expected cost, not a failure.
    Lesson: This is insurance, not alpha. Budget the drag explicitly (expect negative expected return). Turn OFF only if you no longer want crash protection — but don't expect it to make money.
    [by construction; observed across tail-hedge implementations]
  - Episode: 2022: hedge failed to pay (slow grind, no crash event)
    Cause: grinding bear
    Mechanism: No single capitulation for the hedge to trigger on — the market bled 25% over 10 months without a panic spike. Volatility-based triggers never fired decisively.
    Recovery: N/A.
    Lesson: Tail hedges protect against crashes, not bleeds. In slow-motion bears, the hedge is dead weight.
    [observed 2022]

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

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["AGG", "AOR", "BIL", "GLD", "SPY", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

CITATIONS = {
    "MetaLearn": (
        "Helmbold et al. (1998) Online Portfolio Selection. / "
        "Herbster & Warmuth (1998) Tracking the Best Expert. / "
        "Zhu et al. (2019) arXiv:1911.05309."
    ),
}

ASSUMPTIONS = [
    "A1: Experts = representative TAA strategies (not all 145).",
    "A2: Monthly rebalance; expert returns from precomputed series.",
    "A3: Hedge η=0.5 (conservative) or 2.0 (aggressive).",
    "A4: Fixed-Share α=0.01 (1% uniform redistribution).",
    "A5: Thompson: Beta(1,1) prior; success = top-half Sharpe.",
]

# Representative experts (diversified TAA styles)
# In practice, these would be live strategy outputs.
# For backtest, we simulate expert returns from ETFs with different rules.
EXPERT_ETFS = {
    "trend": "SPY",  # Trend-following proxy
    "defensive": "TLT",  # Defensive proxy
    "balanced": "AOR",  # Balanced proxy (or SPY/AGG blend)
    "gold": "GLD",  # Alternative proxy
    "cash": "BIL",  # Cash proxy
}

MODE_PARAMS = {
    "meta_hedge": {"algo": "hedge", "eta": 0.5},
    "meta_hedge_aggr": {"algo": "hedge", "eta": 2.0},
    "meta_fixedshare": {"algo": "fixedshare", "eta": 0.5, "alpha": 0.01},
    "meta_thompson": {"algo": "thompson"},
}


class MetaLearner(Algo):
    """Online meta-learner over strategy experts."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="meta_hedge", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        params = MODE_PARAMS[mode]
        self.algo = params["algo"]
        self.eta = params.get("eta", 0.5)
        self.alpha = params.get("alpha", 0.01)
        self.experts = list(EXPERT_ETFS.keys())
        self.tickers = list(EXPERT_ETFS.values())
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)
        self.etf_for_expert = EXPERT_ETFS

    def init_weights(self, columns):
        """Initial weights: all zeros (uninvested) until first signal fires.
        Required by Algo.weights() runner path."""
        return pd.Series(0.0, index=columns)

    @classmethod
    def from_registry(cls, mode="meta_hedge", **kwargs):
        return cls(mode=mode, **kwargs)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[self.tickers].dropna(how="all")
        # Monthly expert returns
        px_m = month_end(px[px.notna().any(axis=1)], "last")
        # last-tradable-day labels (signal dates must be real trading days)
        _td = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        _td_by_p = pd.Series(_td.values, index=_td.to_period("M"))
        px_m.index = pd.DatetimeIndex(
            [_td_by_p.get(p, d) for d, p in zip(px_m.index, px_m.index.to_period("M"), strict=True)]
        )
        # Map experts to ETFs
        expert_rets = pd.DataFrame(index=px_m.index)
        for exp, etf in self.etf_for_expert.items():
            expert_rets[exp] = px_m[etf].pct_change()

        expert_rets = expert_rets.dropna()
        n_exp = len(self.experts)
        n_periods = len(expert_rets)

        # Initialize weights uniform
        w = np.ones(n_exp) / n_exp
        weights_hist = pd.DataFrame(0.0, index=expert_rets.index, columns=self.experts)
        # Thompson: Beta parameters
        alpha_ts = np.ones(n_exp)  # successes
        beta_ts = np.ones(n_exp)  # failures

        # Seeded RNG (Nov 2026): Thompson sampling was unseeded and
        # non-reproducible (five runs gave CAGR 8.81-9.85%). Local
        # RandomState (not np.random.seed) so the global stream used by
        # other strategies is untouched. Fresh per call, fixed seed 42 —
        # same convention as strategy_libmeta.py — so every run of a mode
        # is bit-identical and the figures below are the seeded reference.
        rng = np.random.RandomState(42)

        port_rets = []

        for t in range(n_periods):
            # Record weights
            weights_hist.iloc[t] = w

            # Portfolio return this period
            r_exp = expert_rets.iloc[t].values
            r_port = np.dot(w, r_exp)
            port_rets.append(r_port)

            if t == n_periods - 1:
                break

            # Update for next period
            if self.algo == "hedge":
                # w_{i,t+1} ∝ w_{i,t} * exp(η * r_{i,t} / r_{p,t})
                # Avoid division by zero; use relative performance
                if abs(r_port) < 1e-12:
                    rel = np.zeros(n_exp)
                else:
                    rel = r_exp / (abs(r_port) + 1e-12)
                    # Clip to avoid explosion
                    rel = np.clip(rel, -2, 2)
                w = w * np.exp(self.eta * rel)
                w = w / w.sum()

            elif self.algo == "fixedshare":
                # Hedge update + uniform redistribution
                if abs(r_port) < 1e-12:
                    rel = np.zeros(n_exp)
                else:
                    rel = r_exp / (abs(r_port) + 1e-12)
                    rel = np.clip(rel, -2, 2)
                w_hedge = w * np.exp(self.eta * rel)
                w_hedge = w_hedge / w_hedge.sum()
                # Fixed-share: mix with uniform
                w = (1 - self.alpha) * w_hedge + self.alpha / n_exp

            elif self.algo == "thompson":
                # Sample from Beta, pick best
                # For portfolio: we use soft allocation based on samples
                # Actually, Thompson for portfolios: sample thetas, allocate
                # proportionally to probability of being best
                # Simplified: sample once, winner-takes-all for next period
                # But for smooth weights, we use expected value
                thetas = rng.beta(alpha_ts, beta_ts)
                # Softmax over thetas for smooth allocation
                exp_t = np.exp(thetas * 5)  # temperature
                w = exp_t / exp_t.sum()

                # Update posteriors based on Sharpe rank
                # Success = expert in top half by recent Sharpe
                if t >= 6:
                    recent = expert_rets.iloc[max(0, t - 6) : t]
                    sharpes = recent.mean() / (recent.std() + 1e-12)
                    median_s = sharpes.median()
                    for i, exp in enumerate(self.experts):
                        if sharpes[exp] >= median_s:
                            alpha_ts[i] += 1
                        else:
                            beta_ts[i] += 1

        # Convert monthly weights to daily.
        # weights_hist.iloc[t] = weights held DURING month t (the loop banks
        # w_t against month t's return). Back the placement up one month-end
        # (last tradable day of month t-1) so the runner's B.shift(1) applies
        # w_t from month t's first trading day (t+1 execution). Convention A:
        # B_d holds the decision at t. Fixed Oct 2026: w_t was placed at
        # month t's end, so the output held 1-month-stale weights (2 months
        # on weekend month-ends). Month 0's uniform burn-in weights have no
        # prior month-end to attach to and are dropped (flat first month).
        wh_idx = weights_hist.index
        place_idx = wh_idx.to_series().shift(1)
        Bm = pd.DataFrame(0.0, index=pd.DatetimeIndex(place_idx.dropna()), columns=self.tickers)
        for k, lbl in enumerate(Bm.index):
            w_exp = weights_hist.iloc[k + 1]  # w_t placed at end of month t-1
            row = pd.Series(0.0, index=self.tickers)
            for exp, etf in self.etf_for_expert.items():
                row[etf] = w_exp[exp]
            Bm.loc[lbl] = row

        combined = Bm.index.union(px.index).sort_values()
        B_d = Bm.reindex(combined).ffill().reindex(px.index).fillna(0.0)

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res


MODE_REGISTRY = {k: MetaLearner for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MetaLearner": ["meta_hedge", "meta_hedge_aggr", "meta_fixedshare", "meta_thompson"]}


def main():
    from utils_plotting import compute_stats

    tickers = list(EXPERT_ETFS.values())
    print("Downloading tickers...")
    px = yf.download(tickers, start="2005-01-01", auto_adjust=True)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px = px.ffill()
    # AOR may not exist early; use SPY/AGG blend if needed
    if "AOR" not in px.columns or px["AOR"].isna().all():
        print("AOR not available, using SPY/AGG blend")
        agg = yf.download("AGG", start="2005-01-01", auto_adjust=True)["Close"]["AGG"]
        px["AOR"] = 0.6 * px["SPY"] + 0.4 * agg
        px["AOR"] = px["AOR"].ffill()
    for mode in MODE_PARAMS:
        algo = MetaLearner.from_registry(mode)
        try:
            res = algo.run_daily_direct(px)
        except Exception as e:
            print(f"{mode}: FAILED ({e})")
            import traceback

            traceback.print_exc()
            continue
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
        # NOTE: B is decision-aligned; shift(1) earns returns from the next
        # trading day (runner convention). Same-day application would be a
        # 1-day lookahead.
        equity = (1 + port).cumprod()
        first = (res.B.abs().sum(axis=1) > 1e-12).idxmax()
        equity = equity.loc[first:]
        stats = compute_stats(equity)
        print(
            f"{mode:18s} {first.date()} -> {equity.index[-1].date()}  "
            f"{stats['CAGR']:6.2%} / {stats['Sharpe']:.2f} / {stats['MaxDD']:7.2%}"
        )


if __name__ == "__main__":
    main()
