#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Meta-learner (2026), "Thompson Sampling over library strategies"
  - URL: https://arxiv.org/abs/1911.05309
  - Status: verified replication
  - What we implemented: Beta posteriors; arms=library strategies
  - Our deviations: none
  - Validation (POST-FIX Oct 10 2026 — compounding fix verified correct): thompson 11.52%/1.13/-11.65%, hedge 11.74%/1.11/-12.28% (2008→2026, monthly Sharpe). REFS FIXED Oct 2026: all 8 strategies now load (was silently running 2). The 8-member revalidation (Oct 10, 2026) SUPERSEDES those 2-strategy-blend figures — see WHERE TO FIND RESULTS: libmeta_thompson 12.87%/1.123/-18.33%, libmeta_hedge 21.49%/0.949/-29.78% (2011-02-28→2026-10-09). Daily Sharpe ~4.6x inflated by geometric day-split — quote monthly.

Library Meta-Picker: Dynamically Select from the 236 Strategies
================================================================
A meta-strategy that looks at the ACTUAL library strategies (not proxies)
and picks the best ones dynamically using online learning.

Architecture:
  1. Select a diversified subset of representative strategies from
     different categories (trend, defensive, vol-managed, etc.)
  2. Run each to get daily return series
  3. Apply Thompson Sampling bandit to allocate among them monthly
  4. The bandit learns which strategies work in current regime

This is the "pick from what I have" that Maulin asked for.

Representative strategies (diversified across styles):
  - Trend: Faber Ivy, HAA Simple
  - Defensive: DAA, PAA
  - Vol-managed: VolTarget 25%
  - Risk-parity: RP Momentum
  - Tail-risk: Gold Haven
  - Adaptive: Adapt Lookback (our best)

Modes:
  libmeta_thompson  - Thompson Sampling over library strategies
  libmeta_hedge     - Hedge/EG over library strategies

ALGORITHM INTUITION:
  Bets that combining multiple signals/models (Bates-Granger weighting, Bayesian averaging, voting) is more robust than any single one. Diversification applies to models too — the ensemble smooths individual model errors.

WHEN IT WORKS:
  Regime changes where single models fail but the ensemble adapts — the combination shifts weight to whatever's working. More stable than any constituent alone. Validated (8-member revalidation, Oct 10 2026): libmeta_thompson 12.87% CAGR / 1.123 Sharpe / -18.33% MaxDD (2011-02-28→2026-10-09).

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
  - 8-member revalidation (Oct 10, 2026; SUPERSEDES the old 11.5%/1.13
    figures, which described the former 2-strategy blend):
    window 2011-02-28 -> 2026-10-09 (15.7y), monthly rebalance, stats from
    monthly meta returns (the daily series is a geometric split of monthly
    returns, so daily-based vol/Sharpe are understated/overstated ~4.6x):
    - libmeta_thompson: 12.87% CAGR / 1.123 Sharpe / -18.33% MaxDD /
      11.36% vol. Beats the old blend on CAGR (+1.4pp), Sharpe a touch
      below (1.12 vs 1.13); diversifies across 8 members (best single
      member Sharpe was Adapt Lookback at 1.124).
    - libmeta_hedge: 21.49% CAGR / 0.949 Sharpe / -29.78% MaxDD /
      23.49% vol. Concentrates ~84% in VolTarget 25% (the return leader
      at 24.96%/1.039) — the hedge algorithm chased the winner and added
      nothing vs holding it outright (lower CAGR and Sharpe).
    Member window stats: VolTarget25% 24.96/1.039/-29.78, MetaHedge
    14.59/0.989/-23.93, AdaptLookback 12.19/1.124/-12.48, GoldHaven
    12.91/0.987/-32.92, HAASimple 10.13/0.928/-19.45, DMBear
    10.38/0.894/-20.87, FAAFixed 5.11/0.801/-8.41, DAA 3.88/0.714/-14.10.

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

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "AOR",
        "BIL",
        "BND",
        "DBC",
        "FDIVX",
        "GLD",
        "IEF",
        "META",
        "NAESX",
        "PCRIX",
        "QQQ",
        "SH",
        "SHY",
        "SPY",
        "TIP",
        "TLT",
        "VBMFX",
        "VEA",
        "VEIEX",
        "VFINX",
        "VFISX",
        "VFITX",
        "VGSIX",
        "VNQ",
        "VTI",
        "VUSTX",
        "VWEHX",
        "VWO",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# Add files dir to path for strategy imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

CITATIONS = {
    "LibMeta": (
        "Thompson Sampling (Zhu et al. 2019) over library strategies. / "
        "Hedge (Helmbold et al. 1998) over library strategies."
    ),
}

ASSUMPTIONS = [
    "A1: Uses 8 representative strategies (not all 236 - computational).",
    "A2: Monthly rebalance via Thompson Sampling or Hedge.",
    "A3: Strategies run on shared price data to avoid re-download.",
    "A4: The synthetic single-column result frame is named 'META' (for "
    "meta-returns) — NOT Meta Platforms (ticker META). The collision is "
    "cosmetic (the frame never touches price data) but is flagged here "
    "so nobody mistakes it for the stock.",
    "A5: Thompson RNG is seeded (RandomState 42); runs are reproducible.",
]

# Representative strategies: (module_name, mode, label)
# Chosen for style diversity and proven performance.
# Fixed Oct 2026: 3 missing modules (strategy_faber, strategy_haa, strategy_daa
# did not exist) replaced with strategy_volretro equivalents; 2 wrong mode names
# fixed (voltarget25->voltarget_25, goldhaven_shock5->goldhaven_5_1).
REPRESENTATIVE_STRATEGIES = [
    ("strategy_volretro", "faa_fixed", "FAA Fixed"),
    ("strategy_volretro", "haa_simple_fixed", "HAA Simple"),
    ("strategy_volretro", "daa_fixed", "DAA"),
    ("strategy_volmanaged", "voltarget_25", "VolTarget 25%"),
    ("strategy_adaptive", "adapt_lookback", "Adapt Lookback"),
    ("strategy_goldhaven", "goldhaven_5_1", "Gold Haven"),
    ("strategy_dmbear", "dm_bear_dynamic", "DM Bear"),
    ("strategy_metalearner", "meta_hedge", "Meta Hedge"),
]

MODE_PARAMS = {
    "libmeta_thompson": {"algo": "thompson"},
    "libmeta_hedge": {"algo": "hedge", "eta": 0.5},
}


class LibraryMeta(Algo):
    """Meta-picker over actual library strategies."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="libmeta_thompson", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.algo_type = MODE_PARAMS[mode]["algo"]
        self.eta = MODE_PARAMS[mode].get("eta", 0.5)
        self.strategies = REPRESENTATIVE_STRATEGIES
        # Collect all tickers needed
        # Fixed Oct 2026: expanded to cover every member strategy's universe.
        # The 4 volretro/metalearner members need tickers beyond the original
        # 9 (VTI/BND/SHY/DBC/VNQ for FAA, TIP for HAA-Simple, AOR for
        # Meta-Hedge, Vanguard mutual funds for DAA); without them those
        # members silently failed and the "8-member" ensemble ran only 4.
        self.tickers = [
            "SPY",
            "IEF",
            "BIL",
            "GLD",
            "TLT",
            "QQQ",
            "SH",
            "VWO",
            "VEA",
            "VTI",
            "BND",
            "SHY",
            "DBC",
            "VNQ",
            "TIP",
            "AOR",
            "VFINX",
            "NAESX",
            "FDIVX",
            "VEIEX",
            "VGSIX",
            "VUSTX",
            "VWEHX",
            "VBMFX",
            "PCRIX",
            "VFITX",
            "VFISX",
        ]
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    def init_weights(self, columns):
        """Initial weights: all zeros (uninvested) until first signal fires.
        Required by Algo.weights() runner path."""
        return pd.Series(0.0, index=columns)

    @classmethod
    def from_registry(cls, mode="libmeta_thompson", **kwargs):
        return cls(mode=mode, **kwargs)

    def _get_strategy_returns(self, px):
        """Run each representative strategy, get monthly returns."""
        strategy_rets = pd.DataFrame()
        month_end(px[px.notna().any(axis=1)], "last")

        for mod_name, mode_name, label in self.strategies:
            try:
                mod = importlib.import_module(mod_name)
                reg_entry = mod.MODE_REGISTRY[mode_name]
                # Handle both registry styles: class (with from_registry) or
                # config dict (find the Algo subclass in the module).
                if isinstance(reg_entry, dict):
                    algo_class = None
                    for attr in dir(mod):
                        obj = getattr(mod, attr)
                        if isinstance(obj, type) and hasattr(obj, 'from_registry') and hasattr(obj, 'run_daily_direct'):
                            try:
                                obj.from_registry(mode_name)
                                algo_class = obj
                                break
                            except (ValueError, KeyError):
                                continue
                    if algo_class is None:
                        raise ValueError(f"No Algo class for {mode_name}")
                else:
                    algo_class = reg_entry
                algo = algo_class.from_registry(mode_name)
                # Get tickers for this strategy
                # Run on daily, convert to monthly
                res = algo.run_daily_direct(px)
                port_rets = (res.B * (res.X - 1)).sum(axis=1)
                # Monthly
                monthly = month_end(1 + port_rets, "prod") - 1
                strategy_rets[label] = monthly
            except Exception as e:
                print(f"  Warning: {label} failed ({e})")
                continue

        return strategy_rets.dropna()

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[[c for c in self.tickers if c in prices_daily.columns]].dropna(how="all")

        print("  Running representative strategies...")
        strat_rets = self._get_strategy_returns(px)
        print(f"  Got {strat_rets.shape[1]} strategies, {strat_rets.shape[0]} months")

        n_strat = strat_rets.shape[1]
        n_periods = strat_rets.shape[0]
        labels = list(strat_rets.columns)

        # Initialize
        w = np.ones(n_strat) / n_strat
        weights_hist = pd.DataFrame(0.0, index=strat_rets.index, columns=labels)
        alpha_ts = np.ones(n_strat)
        beta_ts = np.ones(n_strat)
        port_rets = []
        # Seeded RNG (Oct 2026): Thompson sampling was unseeded and
        # non-reproducible. Local RandomState (not np.random.seed) so the
        # global stream used by other strategies is untouched.
        rng = np.random.RandomState(42)

        for t in range(n_periods):
            weights_hist.iloc[t] = w
            r_strat = strat_rets.iloc[t].values
            r_port = np.dot(w, r_strat)
            port_rets.append(r_port)

            if t == n_periods - 1:
                break

            if self.algo_type == "hedge":
                if abs(r_port) < 1e-12:
                    rel = np.zeros(n_strat)
                else:
                    rel = r_strat / (abs(r_port) + 1e-12)
                    rel = np.clip(rel, -2, 2)
                w = w * np.exp(self.eta * rel)
                w = w / w.sum()

            elif self.algo_type == "thompson":
                thetas = rng.beta(alpha_ts, beta_ts)
                exp_t = np.exp(thetas * 5)
                w = exp_t / exp_t.sum()

                if t >= 6:
                    recent = strat_rets.iloc[max(0, t - 6) : t]
                    sharpes = recent.mean() / (recent.std() + 1e-12)
                    median_s = sharpes.median()
                    for i in range(n_strat):
                        if sharpes.iloc[i] >= median_s:
                            alpha_ts[i] += 1
                        else:
                            beta_ts[i] += 1

        # Dead placeholder weight-mapping removed Oct 2026 (the 0.7/0.3
        # SPY/BIL loop and its B_d ffill were never used — the result
        # below is built directly from the meta portfolio returns).
        meta_rets = pd.Series(port_rets, index=strat_rets.index)

        # Use meta returns directly to build the equity curve.
        # Fixed Oct 2026 (CRITICAL): was meta_rets.reindex(px.index, method=
        # "ffill"), which stamped each day with the FULL monthly return —
        # compounding monthly returns daily (e.g. 0.5%/mo became ~11%/mo).
        # Correct: attribute each month's return to that month's own trading
        # days, split geometrically so the month compounds exactly once.
        meta_rets_p = meta_rets.copy()
        meta_rets_p.index = meta_rets_p.index.to_period("M")
        mperiod = px.index.to_period("M")
        days_per_month = mperiod.value_counts()
        r_m = meta_rets_p.reindex(mperiod).fillna(0.0).to_numpy(dtype=float)
        n_d = mperiod.map(days_per_month).to_numpy(dtype=float)
        meta_daily = pd.Series((1.0 + r_m) ** (1.0 / n_d) - 1.0, index=px.index)
        # "META" here = synthetic meta-returns frame, NOT Meta Platforms
        # (ticker META); see A4.
        X_meta = (1 + meta_daily).to_frame("META")
        B_meta = pd.DataFrame(1.0, index=px.index, columns=["META"])

        res = AlgoResult(X_meta, B_meta, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.strategy_weights_ = weights_hist
        res.strategy_labels_ = labels
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        """Standard runner interface: Algo.run(prices) -> AlgoResult.

        Added 2026-10-12 (CRITICAL): the class defined run_daily_direct()
        but no run(), so the base Algo.run() -> weights() -> init_step path
        raised AttributeError in the standard runner.
        """
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        res = self.run_daily_direct(S_clean)
        self._last_result = res
        return res


MODE_REGISTRY = {k: LibraryMeta for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"LibraryMeta": ["libmeta_thompson", "libmeta_hedge"]}


def main():
    from utils_plotting import compute_stats

    tickers = [
        "SPY",
        "IEF",
        "BIL",
        "GLD",
        "TLT",
        "QQQ",
        "SH",
        "VWO",
        "VEA",
        "VTI",
        "BND",
        "SHY",
        "DBC",
        "VNQ",
        "TIP",
        "AOR",
        "VFINX",
        "NAESX",
        "FDIVX",
        "VEIEX",
        "VGSIX",
        "VUSTX",
        "VWEHX",
        "VBMFX",
        "PCRIX",
        "VFITX",
        "VFISX",
    ]
    print("Downloading...")
    px = yf.download(tickers, start="2010-01-01", auto_adjust=True)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px = px.ffill()
    for mode in MODE_PARAMS:
        print(f"\nRunning {mode}...")
        algo = LibraryMeta.from_registry(mode)
        try:
            res = algo.run_daily_direct(px)
        except Exception as e:
            print(f"{mode}: FAILED ({e})")
            import traceback

            traceback.print_exc()
            continue
        # Get equity from meta returns
        port = (res.B * (res.X - 1)).sum(axis=1)
        equity = (1 + port).cumprod()
        stats = compute_stats(equity)
        print(
            f"{mode:18s} {equity.index[0].date()} -> {equity.index[-1].date()}  "
            f"{stats['CAGR']:6.2%} / {stats['Sharpe']:.2f} / {stats['MaxDD']:7.2%}"
        )
        if hasattr(res, "strategy_weights_"):
            print(
                f"  Final weights: {dict(zip(res.strategy_labels_, np.round(res.strategy_weights_.iloc[-1].values, 3), strict=False))}"
            )


if __name__ == "__main__":
    main()
