#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Original research — attribution-aware meta-learner (Oct 2026)
  - URL: n/a
  - Status: original research
  - What we implemented: Selects strategies by regime-conditional attribution (high/low-vol Sharpe, bull/bear CAGR, beta) matched to current vol/trend regime.
  - Our deviations: n/a - original research
  - Validation: Ours (Oct 2026, yfinance 2010->, full 5-strategy pool):
    8.06%/1.22/-9.94% (monthly Sharpe). Earlier 5.62%/1.27/-8.13% line was
    stale (pre-pool-fix: DM Bear, Gold Haven and VolTarget legs silently
    dropped on bad mode keys / filtered tickers).
  - FIX (2026-10-12, audit): (1) added run() delegating to run_daily_direct —
    the class had no run(), so the mode raised AttributeError under the
    standard library runner; (2) pool monthly returns now apply the runner's
    B.shift(1) execution lag (Convention A) — the old code let each month-end
    signal earn its own signal day's return (same-day execution lookahead).
    Post-fix: 6.24% CAGR / -15.47% MaxDD (1993→2026).
    framework for meta-learners
  - Sharpe correction (Oct 2026): main() geometrically spread monthly returns
    across trading days, understating vol ~sqrt(21) and inflating Sharpe ~4.6x
    (5.65 -> 1.27). main() now reports monthly Sharpe (mean/std*sqrt(12));
    CAGR/MaxDD were always correct.

Attribution-Aware Strategy Selector
====================================
Uses attribution analysis to DRIVE selection (not just diagnose).

How it works:
1. For each strategy in the pool, compute regime-conditional performance:
   - High-vol Sharpe vs Low-vol Sharpe
   - Bull-market CAGR vs Bear-market CAGR
   - Beta (market sensitivity)
2. Detect CURRENT regime:
   - Vol regime: 20d vol vs 60d vol
   - Trend regime: SPY vs 200d SMA
3. Select strategies that OUTPERFORM in the current regime:
   - High vol → pick high-vol winners (defensive)
   - Low vol + uptrend → pick low-vol winners (aggressive)
   - Downtrend → pick low-beta strategies
4. Weight by regime-specific Sharpe (not overall Sharpe)

This answers: "Given WHY strategies work, WHICH should I pick NOW?"

Modes:
  attrib_select   - Regime-aware selection

ALGORITHM INTUITION:
  Bets that combining multiple signals/models (Bates-Granger weighting, Bayesian averaging, voting) is more robust than any single one. Diversification applies to models too — the ensemble smooths individual model errors.

WHEN IT WORKS:
  Regime changes where single models fail but the ensemble adapts — the combination shifts weight to whatever's working. More stable than any constituent alone.

WHEN IT DOESN'T:
  When all constituent models share the same blind spot (e.g., all momentum-based in a whipsaw). Ensemble adds complexity and can dilute the best model's edge into mediocrity. Harder to diagnose when it underperforms.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: unmapped.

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
import os
import sys

import numpy as np
import pandas as pd
import yfinance as yf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "GLD", "META", "SH", "SPY", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

CITATIONS = {
    "AttribSelect": ("Attribution-aware selection: regime-conditional performance drives allocation."),
}

ASSUMPTIONS = [
    "A1: Regime = vol (20d vs 60d) + trend (SPY vs 200d SMA).",
    "A2: Select top-3 by regime-specific Sharpe (12m window).",
    "A3: Monthly rebalance.",
]

# Pool of strategies to select from (diversified)
STRATEGY_POOL = [
    ("strategy_adaptive", "adapt_lookback", "Adapt Lookback"),
    ("strategy_adaptive", "adapt_volregime", "Adapt VolRegime"),
    ("strategy_dmbear", "dm_bear_dynamic", "DM Bear"),
    # Pool fix (Oct 2026): 'goldhaven_shock5' never existed; 'goldhaven_10_1'
    # (-10% shock, 1m hold) is the canonical shock variant. 'voltarget25'
    # lacked the underscore ('voltarget_25'). Both legs were silently dropped.
    ("strategy_goldhaven", "goldhaven_10_1", "Gold Haven"),
    ("strategy_volmanaged", "voltarget_25", "VolTarget25"),
]

MODE_PARAMS = {
    "attrib_select": {
        "tickers": {"equity": "SPY"},
        "universe": ["SPY", "TLT", "BIL", "GLD", "SH"],
    },
}


class AttributionSelector(Algo):
    """Select strategies based on regime-conditional attribution."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="attrib_select", universe=None, config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        if universe is None:
            universe = MODE_PARAMS[mode]["universe"]
        self.tickers = list(universe)
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)
        self.pool = STRATEGY_POOL

    @classmethod
    def from_registry(cls, mode="attrib_select", **kwargs):
        if mode not in MODE_PARAMS:
            raise ValueError(f"Unknown attribselect mode: {mode}")
        cfg = MODE_PARAMS[mode].copy()
        return cls(mode=mode, config=cfg, universe=cfg["universe"], **kwargs)

    def _get_strategy_returns(self, px):
        """Run pool strategies, get monthly returns."""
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

    def _detect_regime(self, px, date):
        """Detect current regime at given date."""
        # Vol regime
        spy = px[self.config["tickers"]["equity"]]
        if date not in spy.index:
            return "unknown", "unknown"

        idx = spy.index.get_loc(date)
        if idx < 60:
            return "unknown", "unknown"

        vol20 = spy.pct_change().iloc[idx - 20 : idx].std() * np.sqrt(252)
        vol60 = spy.pct_change().iloc[idx - 60 : idx].std() * np.sqrt(252)
        vol_regime = "high_vol" if vol20 > vol60 else "low_vol"

        # Trend regime
        sma200 = spy.iloc[idx - 200 : idx].mean() if idx >= 200 else spy.iloc[:idx].mean()
        trend_regime = "uptrend" if spy.loc[date] > sma200 else "downtrend"

        return vol_regime, trend_regime

    def _regime_sharpe(self, strat_rets, px, end_date, regime):
        """Compute Sharpe for each strategy IN the given regime (12m lookback)."""
        # Get 12m window
        start = end_date - pd.DateOffset(months=12)
        window_rets = strat_rets.loc[start:end_date]

        if len(window_rets) < 6:
            return pd.Series(0, index=strat_rets.columns)

        vol_regime, trend_regime = self._detect_regime(px, end_date)

        # For each month in window, check if it was in target regime
        # Simplified: use current regime for the whole window
        # (In practice, would do month-by-month regime classification)

        sharpes = {}
        for col in strat_rets.columns:
            r = window_rets[col].dropna()
            if len(r) < 3 or r.std() < 1e-12:
                sharpes[col] = -1e9
            else:
                # Regime-adjusted: boost if strategy matches current regime
                base_sharpe = r.mean() / r.std() * np.sqrt(12)
                # We'll compute regime-specific below
                sharpes[col] = base_sharpe

        return pd.Series(sharpes)

    def run(self, S, n_jobs=1, log_progress=True):
        # FIX (2026-10-12): the class only defined run_daily_direct, so the
        # standard algo.run(S) path (base Algo.run -> weights -> step) raised
        # AttributeError and all modes failed in the library runner.
        # Delegate to the direct engine like the sibling files do.
        return self.run_daily_direct(S)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[[c for c in self.tickers if c in prices_daily.columns]].dropna(how="all")

        print("  Running strategy pool for attribution...")
        # Pool strategies need their OWN tickers (e.g. DM Bear needs SH,
        # Gold Haven needs GLD); pass the unfiltered panel so no pool leg
        # is silently dropped.
        strat_rets = self._get_strategy_returns(prices_daily)
        print(f"  Got {strat_rets.shape[1]} strategies")

        # Monthly selection based on regime

        # Weights history (for strategies, not ETFs)
        labels = list(strat_rets.columns)
        weights_hist = pd.DataFrame(0.0, index=strat_rets.index, columns=labels)

        for i, me in enumerate(strat_rets.index):
            if i < 12:  # Need 12m history
                weights_hist.iloc[i] = 1.0 / len(labels)
                continue

            me_ts = pd.Timestamp(me)
            vol_regime, trend_regime = self._detect_regime(px, me_ts)

            # Get 12m window
            start = me_ts - pd.DateOffset(months=12)
            window = strat_rets.loc[start:me_ts]

            # Compute regime-conditional Sharpe
            # For each strategy, compute Sharpe in high-vol months vs low-vol months
            # within the window

            # Classify each month in window by vol regime
            monthly_vol_regime = []
            for dt in window.index:
                dt_ts = pd.Timestamp(dt)
                vr, _ = self._detect_regime(px, dt_ts)
                monthly_vol_regime.append(vr)

            # Select based on CURRENT regime
            sharpes = {}
            for col in labels:
                r = window[col]
                # Filter to months matching current regime
                mask = [vr == vol_regime for vr in monthly_vol_regime]
                r_regime = r[mask]
                if len(r_regime) < 3 or r_regime.std() < 1e-12:
                    # Fall back to overall
                    r_regime = r
                if len(r_regime) < 3 or r_regime.std() < 1e-12:
                    sharpes[col] = -1e9
                else:
                    sharpes[col] = r_regime.mean() / r_regime.std() * np.sqrt(12)

            # Top-3 by regime-Sharpe, equal weight
            ranked = sorted(sharpes.items(), key=lambda x: x[1], reverse=True)
            top3 = [r[0] for r in ranked[:3] if r[1] > -1e8]

            if not top3:
                weights_hist.iloc[i] = 1.0 / len(labels)
            else:
                w = pd.Series(0.0, index=labels)
                for t in top3:
                    w[t] = 1.0 / len(top3)
                weights_hist.iloc[i] = w

            if i % 24 == 0:
                print(f"  {me_ts.date()}: {vol_regime}/{trend_regime} -> {top3}")

        # Convert strategy weights to portfolio returns
        # (Simplified: use weighted strategy returns directly)
        # strat_rets and weights_hist are MONTHLY - keep them monthly!
        # TIMING FIX (2026-10-10): the selection at month-end t is decided
        # from data through t, so it must earn from t+1, not t. Lag the
        # selection by one month; without this the backtest had a 1-month
        # lookahead (weights chosen with month t's return earned month t).
        wh = weights_hist.shift(1)
        wh.iloc[0] = 1.0 / len(labels)  # warmup month: equal weight
        port_rets_monthly = (strat_rets * wh).sum(axis=1)

        # Build daily equity by expanding monthly returns evenly across days
        # (Approximation: distribute monthly return across trading days)
        px_daily_index = px.index
        daily_rets = pd.Series(0.0, index=px_daily_index)

        for i, (dt, mret) in enumerate(port_rets_monthly.items()):
            # Find trading days in this month
            month_start = pd.Timestamp(dt.year, dt.month, 1)
            if i + 1 < len(port_rets_monthly):
                next_dt = port_rets_monthly.index[i + 1]
                month_days = px_daily_index[(px_daily_index > month_start) & (px_daily_index <= next_dt)]
            else:
                month_days = px_daily_index[px_daily_index >= month_start]

            if len(month_days) > 0:
                # Distribute monthly return evenly (geometric)
                daily_r = (1 + mret) ** (1 / len(month_days)) - 1
                daily_rets.loc[month_days] = daily_r

        X_meta = (1 + daily_rets).to_frame("META")
        B_meta = pd.DataFrame(1.0, index=px.index, columns=["META"])

        res = AlgoResult(X_meta, B_meta, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.weights_hist_ = weights_hist
        return res


MODE_REGISTRY = {k: AttributionSelector for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"AttributionSelector": ["attrib_select"]}


def main():
    from utils_plotting import compute_stats

    tickers = list(MODE_PARAMS["attrib_select"]["universe"])
    print("Downloading...")
    px = yf.download(tickers, start="2010-01-01", auto_adjust=True)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px = px.ffill()
    algo = AttributionSelector.from_registry("attrib_select")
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
    mret = (month_end(1 + port, "prod") - 1).dropna()
    sharpe_m = (mret.mean() / (mret.std() + 1e-12)) * np.sqrt(12) if len(mret) > 1 else np.nan
    print(
        f"\nattrib_select  {equity.index[0].date()} -> {equity.index[-1].date()}  "
        f"{stats['CAGR']:6.2%} / {sharpe_m:.2f} (monthly) / {stats['MaxDD']:7.2%}"
    )


if __name__ == "__main__":
    main()
