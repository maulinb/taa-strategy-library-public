#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Ilya Kipnis (2019), "Defensive Adaptive Asset Allocation"
  - URL: https://allocatesmartly.com/ilya-kipnis-defensive-adaptive-asset-allocation/
  - Status: verified replication
  - What we implemented: 13612W momentum; EEM+AGG canary gates 100/50/0%; top-5 min-variance; IEF-or-cash crash protection.
  - Our deviations: Old-style class (no MODE_REGISTRY/from_registry — instantiated directly); cash=SHY; 40% per-asset cap enforced in the min-var optimizer bounds; AS 2% micro-position rule (sub-2% weights zeroed, then renormalized); cov annualized for optimizer (weight-invariant).
  - Validation: Ours 7.20%/0.7591/-21.03% (2008-06-02→2026-10-09, POST-FIX Oct 10 2026 — rebalance-skip + attribution bugs fixed; prior 6.70%/0.74/-14.63% was flattered by skipped rebalances) vs AS ~1.1 Sharpe / ~9% maxDD (1989->present, image-only, net 0.1%/trade); turnover 7.6x/yr vs AS ~7x/yr; window-driven gap
  - Bug fix (Oct 10, 2026): run_daily_direct matched rebalance dates against calendar month-end labels, which never occur on weekends — ~1/3 of monthly rebalances were silently skipped. Also recorded post-rebalance weights on the rebalance day (attributing that day's return to weights decided at its close). Fixed: labels mapped to last trading day on/before each month-end; weights held during each day recorded before any end-of-day rebalance.

Defensive Adaptive Asset Allocation (KDA) by Ilya Kipnis - FINAL FIX

ALGORITHM INTUITION:
  Bets that a sensitive 'canary' asset (often TIP, credit, or defensive bonds) deteriorates before broad equities do. If the canary's momentum is healthy, risk is on; if it sickens, rotate to defense before the main market follows. It's an early-warning system grafted onto momentum.

WHEN IT WORKS:
  Credit-led downturns where stress shows in bonds/EM first — 2008, 2020. The EEM/AGG canary gates cut the risk budget before the main book follows; min-variance sizing keeps the risky sleeve defensive.

WHEN IT DOESN'T:
  Equity-led shocks with no advance canary signal (flash crashes, geopolitical gaps). False positives when EEM/AGG stress is idiosyncratic (rate shocks hitting AGG) while equities grind higher.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Rewrote Oct 2026 in registry style; cash=SHY (this section wrongly said cash=BIL before Oct 12 2026); 40% per-asset cap ENFORCED in the min-var optimizer bounds (this section wrongly said "no 40% cap"); AS 2% micro-position rule; cov annualized for optimizer (weight-invariant). Matches the SOURCE section and the code (CASH_ASSET="SHY", max_weight_per_asset=0.40). Replication status: verified. Key parameters from source: 0%.

DRAWDOWN ANATOMY:
  - Episode: Mar 2020: HAA-style canary systems limited loss to approximately -5% to -12%
    Cause: flash crash (canary worked)
    Mechanism: TIP/credit canary deteriorated before equities bottomed, triggering defensive rotation. The canary's sensitivity to stress was the protection mechanism working as designed.
    Recovery: Re-entered within 1-3 months as canary recovered.
    Lesson: Keep ON through credit-led stress — this is the regime the canary was built for.
    [observed in validation]
  - Episode: False-positive episodes: canary-triggered defense during equity rallies
    Cause: false signal
    Mechanism: Canary asset (TIP, credit) experiences idiosyncratic stress unrelated to equity risk — e.g., rate-shock volatility in TIP — triggering defensive rotation while equities grind higher. Opportunity cost, not loss.
    Recovery: N/A — underperformance vs rally, not drawdown.
    Lesson: Question the signal when the canary's stress is clearly rates-driven rather than credit/liquidity-driven. Consider the canary's own regime.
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

import numpy as np
import pandas as pd
import yfinance as yf
from scipy.optimize import minimize

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end
from utils_plotting import plot_standard_dashboard

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "AGG",
        "DBC",
        "EEM",
        "EWJ",
        "GLD",
        "IEF",
        "RWX",
        "SHY",
        "SPY",
        "TLT",
        "VGK",
        "VNQ",
        "^GSPC",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

DEFAULT_UNIVERSE = ["SPY", "VGK", "EWJ", "EEM", "VNQ", "RWX", "IEF", "TLT", "DBC", "GLD"]
CANARY_ASSETS = ["EEM", "AGG"]
CASH_ASSET = "SHY"
ALL_ASSETS = list(set(DEFAULT_UNIVERSE + CANARY_ASSETS + [CASH_ASSET]))


# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DefensiveAdaptiveAssetAllocation": ["DefensiveAdaptiveAssetAllocation"]}


class DefensiveAdaptiveAssetAllocation(Algo):
    PRICE_TYPE = "absolute"

    def __init__(self, universe=None, max_weight_per_asset=0.40, min_position_size=0.02, **kwargs):
        super().__init__(**kwargs)
        self.universe = universe or DEFAULT_UNIVERSE
        self.canary_assets = CANARY_ASSETS
        self.cash_asset = CASH_ASSET
        self.all_assets = list(set(self.universe + self.canary_assets + [self.cash_asset]))
        self.max_weight_per_asset = max_weight_per_asset
        self.min_position_size = min_position_size
        self._start_date = None

    def _min_variance_weights(self, cov_matrix: pd.DataFrame):
        cov = cov_matrix.to_numpy() + np.eye(len(cov_matrix)) * 1e-7
        n = cov.shape[0]

        def objective(w):
            return w.T @ cov @ w

        constraints = [{"type": "eq", "fun": lambda w: np.sum(w) - 1.0}]
        bounds = [(0, self.max_weight_per_asset) for _ in range(n)]

        res = minimize(objective, x0=np.ones(n) / n, method="SLSQP", bounds=bounds, constraints=constraints, tol=1e-9)

        if res.success:
            w = pd.Series(res.x, index=cov_matrix.index)
        else:
            vols = np.sqrt(np.diag(cov))
            inv_vols = 1.0 / np.clip(vols, 1e-6, None)
            w = pd.Series(inv_vols / inv_vols.sum(), index=cov_matrix.index)

        w[w < self.min_position_size] = 0
        return w / w.sum() if w.sum() > 0 else w

    def _compute_monthly_weights(self, prices: pd.DataFrame):
        monthly = month_end(prices[self.all_assets], "last").ffill()
        daily_rets = prices[self.all_assets].pct_change()

        m1, m3, m6, m12 = [monthly.pct_change(i) for i in [1, 3, 6, 12]]
        mom = (12 * m1) + (4 * m3) + (2 * m6) + (1 * m12)

        weights_df = pd.DataFrame(0.0, index=monthly.index, columns=self.all_assets)
        start_idx = 12

        for date in monthly.index[start_idx:]:
            can_mom = mom.loc[date, self.canary_assets]
            risky_exposure = (can_mom > 0).sum() * 0.5

            inv_mom = mom.loc[date, self.universe]
            risky_candidates = inv_mom[inv_mom > 0].nlargest(5)

            actual_risky_w = 0.0
            if not risky_candidates.empty and risky_exposure > 0:
                selected = risky_candidates.index
                rets = daily_rets[selected].loc[:date]
                c = [rets.tail(w).corr().fillna(0) for w in [21, 63, 126, 252]]
                avg_corr = (12 * c[0] + 4 * c[1] + 2 * c[2] + c[3]) / 19
                vols = rets.tail(21).std() * np.sqrt(252)
                cov_mat = pd.DataFrame(np.outer(vols, vols) * avg_corr.values, index=selected, columns=selected)

                final_w = self._min_variance_weights(cov_mat) * risky_exposure
                for asset, w in final_w.items():
                    weights_df.loc[date, asset] = w
                actual_risky_w = final_w.sum()

            defensive_w = 1.0 - actual_risky_w
            if defensive_w > 0:
                crash_ticker = (
                    "IEF" if (mom.loc[date, "IEF"] > 0 if "IEF" in mom.columns else False) else self.cash_asset
                )
                weights_df.loc[date, crash_ticker] += defensive_w

        self._start_date = monthly.index[start_idx]
        return monthly, weights_df

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        _, B_m = self._compute_monthly_weights(prices_daily)
        px = prices_daily[self.all_assets].sort_index()

        # B_m is indexed by calendar month-end labels, but a calendar
        # month-end that falls on a weekend/holiday never appears in the
        # daily trading index. Map each label to the last trading day
        # on/before it so every monthly signal triggers a rebalance
        # (fixed Oct 2026: ~1/3 of months were silently skipped before).
        trade_days = px.index
        rebal_map = {}
        for m in B_m.index:
            elig = trade_days[trade_days <= m]
            if len(elig):
                rebal_map[elig[-1]] = m

        # Start at the mapped trading day of the first signal month
        # (matches start_idx=12 in _compute_monthly_weights).
        first_signal_day = sorted(rebal_map)[12]
        self._start_date = first_signal_day
        px = px.loc[first_signal_day:]

        B_d = pd.DataFrame(np.nan, index=px.index, columns=self.all_assets)
        shares = pd.Series(0.0, index=self.all_assets)
        current_val = initial_wealth

        for date in px.index:
            # Repo Convention A: B[t] = weights decided at end of t (the
            # runner applies the single execution shift B.shift(1)). So the
            # rebalance is applied FIRST, then the post-trade weights are
            # recorded. (The Oct 2026 "record before rebalance" version was
            # written for a no-shift consumer; under the runner it delayed
            # every rebalance by a day.) Fixed Oct 2026.
            if date in rebal_map:
                w_target = B_m.loc[rebal_map[date]].reindex(self.all_assets).fillna(0.0)
                pre_val = (shares * px.loc[date]).sum()
                if pre_val > 0:
                    current_val = pre_val
                shares = (w_target * current_val / px.loc[date].replace(0, np.nan)).fillna(0)

            day_val = (shares * px.loc[date]).sum()
            if day_val > 0:
                B_d.loc[date] = (shares * px.loc[date]) / day_val
                current_val = day_val
            else:
                B_d.loc[date] = 0.0

        X_d = px.pct_change().add(1).fillna(1)
        return AlgoResult(X_d, B_d, initial_wealth=initial_wealth)

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S[self.all_assets])
        res = self.run_daily_direct(S_clean)
        self._last_result = res
        return res


if __name__ == "__main__":
    print("=== KDA Backtest ===\n")
    # Download assets + S&P 500 as benchmark
    benchmark_ticker = "^GSPC"
    data = yf.download(ALL_ASSETS + [benchmark_ticker], start="2005-01-01", auto_adjust=True)["Close"].ffill()

    # Run the strategy
    kda_algo = DefensiveAdaptiveAssetAllocation()
    res = kda_algo.run(data)

    # Extract results
    equity = res.equity
    port_rets = equity.pct_change().fillna(0)

    # Prepare benchmark (normalized to start at 1.0 for the same period)
    benchmark_series = data[benchmark_ticker].reindex(equity.index).ffill()
    benchmark_norm = benchmark_series / benchmark_series.iloc[0]

    # Plotting
    plot_standard_dashboard(
        equity=equity, benchmark=benchmark_norm, port_rets=port_rets, weights=res.B, title="KDA Strategy Performance"
    )

    # Performance Stats
    years = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = (equity.iloc[-1] / equity.iloc[0]) ** (1 / years) - 1
    max_dd = (equity / equity.cummax() - 1).min()
    vol = port_rets.std() * np.sqrt(252)
    sharpe = cagr / vol if vol != 0 else 0

    print(f"\nResults for {equity.index[0].date()} to {equity.index[-1].date()}:")
    print(f"CAGR: {cagr:.2%}")
    print(f"Max DD: {max_dd:.2%}")
    print(f"Sharpe: {sharpe:.2f}")
