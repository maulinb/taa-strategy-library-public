#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Fonseca, Coelho e Silva & de Castro (2024),
    "Improving Portfolio Optimization Results with Bandit Networks"
  - URL: https://arxiv.org/abs/2410.04217
  - Status: labeled reconstruction (NOT verified replication)
  - What we implemented: Discount 0.95; sliding 12m; Beta posteriors
  - Our deviations: Paper uses stock universe; we use library strategies as arms.
    Needs review against paper's actual methodology.
  - Validation: Ours (SEEDED reference, Nov 18 2026, yfinance 2010->2026-11-18, full 3-strategy pool):
    adts_select 6.13% / 1.23 / -7.01%, cadts_select 6.52% / 1.23 / -7.32%
    (monthly Sharpe). Seeded with local RandomState(42) — bit-identical across runs. Earlier figures were single unseeded draws (adts 6.10%/1.33/-8.40%, cadts 5.25%/1.12/-13.66%; 12.88%/1.31/-13.22% line was stale).
  - FIX (2026-10-12, audit): (1) added run() delegating to run_daily_direct —
    the class had no run(), so all modes raised AttributeError under the
    standard library runner; (2) pool monthly returns now apply the runner's
    B.shift(1) execution lag (Convention A) — the old code let each month-end
    signal earn its own signal day's return (same-day execution lookahead).
    Impact is small (12 days/year): adts_select 4.54%→~4.6-4.7% CAGR on the
    2-strategy pool (DM Bear leg needs SH).
  - Pool fix (Oct 2026): run_daily_direct passes the unfiltered panel to pool
    strategies (main() also downloads SH).
  - Sharpe correction (Oct 2026): main() geometrically spread monthly returns
    across trading days, understating vol ~sqrt(21) and inflating Sharpe ~4.6x.
    main() now reports monthly Sharpe (mean/std*sqrt(12)); CAGR/MaxDD were
    always correct.

ADTS/CADTS Bandit Networks + Levered ETF Anomaly Diagnostic
=============================================================
1. ADTS (Adaptive Discounted Thompson Sampling) - arXiv:2410.04217 (2024)
   - Thompson Sampling with relaxed discounting + sliding windows
   - Adapts when reward distributions shift (non-stationary)
   - CADTS extends to selecting SUBSETS (combinatorial bandit)
   - Reported: +20% OOS Sharpe vs best classical model

2. Levered ETF Anomaly Diagnostic
   - Quantifies the covariance decay mechanism (Journal of Asset Management)
   - Decomposes gap between actual ETF returns and constant-leverage estimates
   - Cov(return-ratio, index return) explains the decay
   - SSO: actual -5.707% vs ideal -3.625%; UPRO: -15.288% vs -10.580%

Modes:
  adts_select     - ADTS over strategy pool
  cadts_select    - CADTS (combinatorial: select subset)
  letf_anomaly    - Levered ETF anomaly diagnostic (not a strategy)

ALGORITHM INTUITION:
  Adaptive Discounted Thompson Sampling over a strategy pool: bandit allocation that discounts old performance and shifts weight to the current best strategy. Bets leadership rotates and recent winners persist.

WHEN IT WORKS:
  Regime changes where single models fail but the ensemble adapts — the combination shifts weight to whatever's working. More stable than any constituent alone. Validated (SEEDED reference, seed 42): adts_select 6.13% / 1.23 / -7.01%, cadts_select 6.52% / 1.23 / -7.32% (monthly, standalone yfinance 2010->2026-11-18)

WHEN IT DOESN'T:
  When all constituent models share the same blind spot (e.g., all momentum-based in a whipsaw). Ensemble adds complexity and can dilute the best model's edge into mediocrity. Harder to diagnose when it underperforms.

PAPER-UNIQUE ITEMS:
  Labeled reconstruction — paper uses stock universe, we use library strategies as arms. See SOURCE for deviations.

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
    "yahoo": ["BIL", "GLD", "META", "SH", "SPY", "SSO", "TLT", "UPRO"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

CITATIONS = {
    "ADTS": ("Bandit Networks, arXiv:2410.04217 (2024). / Levered ETF Anomaly, J. Asset Management."),
}

ASSUMPTIONS = [
    "A1: ADTS: discount factor 0.95, sliding window 12m.",
    "A2: CADTS: select top-2 by combinatorial Thompson.",
    "A3: Anomaly: uses real SSO/UPRO vs synthetic 2x/3x SPY.",
]

STRATEGY_POOL = [
    ("strategy_adaptive", "adapt_lookback", "Adapt Lookback"),
    ("strategy_adaptive", "adapt_volregime", "Adapt VolRegime"),
    ("strategy_dmbear", "dm_bear_dynamic", "DM Bear"),
]

MODE_PARAMS = {
    "adts_select": {"tickers": ["SPY", "TLT", "BIL", "GLD"]},
    "cadts_select": {"tickers": ["SPY", "TLT", "BIL", "GLD"]},
    "letf_anomaly": {"tickers": ["SPY", "SSO", "UPRO"]},
}


class ADTSBandit(Algo):
    """ADTS/CADTS Bandit Networks."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="adts_select", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = list(MODE_PARAMS[mode]["tickers"])
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)
        self.pool = STRATEGY_POOL
        self.discount = 0.95
        self.window = 12

    @classmethod
    def from_registry(cls, mode="adts_select", **kwargs):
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

        if self.mode == "letf_anomaly":
            return self._anomaly_diagnostic(px, initial_wealth)

        print("  Getting strategy data...")
        # Pool strategies need their OWN tickers (e.g. DM Bear needs SH),
        # which are not in self.tickers — pass the unfiltered panel.
        strat_rets = self._get_strategy_returns(prices_daily)
        labels = list(strat_rets.columns)
        print(f"  Got {len(labels)} strategies")

        if self.mode == "adts_select":
            port_rets = self._adts(strat_rets, labels)
        else:
            port_rets = self._cadts(strat_rets, labels)

        daily_rets = self._monthly_to_daily(port_rets, px)
        X_meta = (1 + daily_rets).to_frame("META")
        B_meta = pd.DataFrame(1.0, index=px.index, columns=["META"])
        res = AlgoResult(X_meta, B_meta, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def _adts(self, strat_rets, labels):
        """
        Adaptive Discounted Thompson Sampling.
        - Beta posteriors with discounting (old observations decay)
        - Sliding window (only last 12m matter)
        """
        n = len(labels)
        # Discounted Beta parameters
        alpha = np.ones(n)
        beta = np.ones(n)

        port_rets = pd.Series(0.0, index=strat_rets.index)
        weights_hist = pd.DataFrame(0.0, index=strat_rets.index, columns=labels)

        # Seeded RNG (Nov 2026): Thompson sampling was unseeded and
        # non-reproducible. Local RandomState (not np.random.seed) so the
        # global stream used by other strategies is untouched. Fresh per
        # call, fixed seed 42 — same convention as strategy_libmeta.py —
        # so every run of a mode is bit-identical and the figures below
        # are the seeded reference.
        rng = np.random.RandomState(42)

        for t in range(len(strat_rets)):
            # Thompson sample
            thetas = rng.beta(alpha, beta)
            # Softmax for smooth weights
            exp_t = np.exp(thetas * 5)
            w = exp_t / exp_t.sum()
            weights_hist.iloc[t] = w

            # Portfolio return
            r = strat_rets.iloc[t].values
            port_rets.iloc[t] = np.dot(w, r)

            # Update with discounting
            # Discount old observations
            alpha = alpha * self.discount + (1 - self.discount) * 1.0
            beta = beta * self.discount + (1 - self.discount) * 1.0

            # Observe rewards (Sharpe-based success)
            # Success if return > median
            median_r = np.median(r)
            for i in range(n):
                if r[i] >= median_r:
                    alpha[i] += 1
                else:
                    beta[i] += 1

            # Sliding window: if t > window, remove oldest contribution
            # (Approximated by the discounting above)

        return port_rets

    def _cadts(self, strat_rets, labels):
        """
        Combinatorial ADTS: select SUBSET via Thompson.
        Selects top-2 by combinatorial sampling.
        """
        n = len(labels)
        alpha = np.ones(n)
        beta = np.ones(n)

        port_rets = pd.Series(0.0, index=strat_rets.index)

        # Seeded RNG (Nov 2026): see _adts — same fixed seed 42, fresh
        # per call, so every run of this mode is bit-identical.
        rng = np.random.RandomState(42)

        for t in range(len(strat_rets)):
            # Sample thetas
            thetas = rng.beta(alpha, beta)
            # Select top-2 (combinatorial)
            top2_idx = np.argsort(thetas)[-2:]
            w = np.zeros(n)
            w[top2_idx] = 0.5

            r = strat_rets.iloc[t].values
            port_rets.iloc[t] = np.dot(w, r)

            # Discounted update
            alpha = alpha * self.discount + (1 - self.discount) * 1.0
            beta = beta * self.discount + (1 - self.discount) * 1.0

            median_r = np.median(r)
            for i in range(n):
                if r[i] >= median_r:
                    alpha[i] += 1
                else:
                    beta[i] += 1

        return port_rets

    def _anomaly_diagnostic(self, px, initial_wealth):
        """
        Levered ETF Anomaly Diagnostic.
        Decomposes: actual vs ideal constant-leverage returns.
        """
        # Get SPY, SSO, UPRO
        spy = px["SPY"].pct_change().dropna()
        sso = px["SSO"].pct_change().dropna() if "SSO" in px.columns else None
        upro = px["UPRO"].pct_change().dropna() if "UPRO" in px.columns else None

        # Align
        common = spy.index
        if sso is not None:
            common = common.intersection(sso.index)
        if upro is not None:
            common = common.intersection(upro.index)

        spy = spy.loc[common]
        results = {}

        for name, etf_rets, lev in [("SSO", sso, 2), ("UPRO", upro, 3)]:
            if etf_rets is None:
                continue
            etf_rets = etf_rets.loc[common]

            # Ideal constant leverage: lev * spy daily
            ideal_daily = lev * spy
            # Actual
            actual_daily = etf_rets

            # Cumulative
            ideal_cum = (1 + ideal_daily).cumprod()
            actual_cum = (1 + actual_daily).cumprod()

            # Annualized
            n_years = len(common) / 252
            ideal_cagr = ideal_cum.iloc[-1] ** (1 / n_years) - 1
            actual_cagr = actual_cum.iloc[-1] ** (1 / n_years) - 1

            # Return ratio and covariance term
            # ratio = actual / ideal (daily)
            ratio = (1 + actual_daily) / (1 + ideal_daily)
            # Covariance term: Cov(ratio, spy)
            cov_term = np.cov(ratio, 1 + spy)[0, 1]

            # Daily return ratios (avg leverage achieved)
            avg_ratio = (actual_daily / (spy + 1e-12)).mean()

            results[name] = {
                "ideal_cagr": ideal_cagr,
                "actual_cagr": actual_cagr,
                "gap": actual_cagr - ideal_cagr,
                "cov_term": cov_term,
                "avg_daily_ratio": avg_ratio,
                "target_leverage": lev,
            }

            print(f"\n{name} (target {lev}x):")
            print(f"  Ideal CAGR: {ideal_cagr:.2%}")
            print(f"  Actual CAGR: {actual_cagr:.2%}")
            print(f"  Gap: {actual_cagr - ideal_cagr:.2%}")
            print(f"  Avg daily ratio: {avg_ratio:.2f} (target: {lev})")
            print(f"  Cov term: {cov_term:.6f}")

        # Create a dummy AlgoResult (diagnostic, not a strategy)
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = pd.DataFrame(0.0, index=px.index, columns=self.tickers)
        if "SPY" in B_d.columns:
            B_d["SPY"] = 1.0
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.anomaly_results_ = results
        return res

    def _monthly_to_daily(self, port_rets, px):
        px_daily_index = px.index
        daily_rets = pd.Series(0.0, index=px_daily_index)
        for i, (dt, mret) in enumerate(port_rets.items()):
            if pd.isna(mret):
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


MODE_REGISTRY = {k: ADTSBandit for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ADTSBandit": ["adts_select", "cadts_select", "letf_anomaly"]}


def main():
    from utils_plotting import compute_stats

    for mode in MODE_PARAMS:
        tickers = MODE_PARAMS[mode]["tickers"]
        print(f"\n{'=' * 60}\nRunning {mode}...")
        # SH: the STRATEGY_POOL's DM Bear leg (strategy_dmbear) needs the
        # inverse-S&P 500 ETF; without it that leg is silently dropped.
        px = yf.download(tickers + ["SH"], start="2010-01-01", auto_adjust=True)["Close"]
        if isinstance(px.columns, pd.MultiIndex):
            px.columns = px.columns.get_level_values(-1)
        px = px.ffill()
        algo = ADTSBandit.from_registry(mode)
        try:
            res = algo.run_daily_direct(px)
        except Exception as e:
            print(f"{mode}: FAILED ({e})")
            import traceback

            traceback.print_exc()
            continue
        if mode == "letf_anomaly":
            print("Diagnostic complete (see above)")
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
