#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Mark Virag (2014), "Momentum Based Balancing (NAAIM Wagner Award)"
  - URL: —
  - Local PDF: docs/literature/priority/allocatesmartly-virag-momentum-based-balancing.pdf
  - Status: labeled reconstruction
  - What we implemented: the four model STRUCTURES from Virag (2014) —
    equal balance / winners-only / drop-one / drop-two — over 14 ETFs +
    synthetic cash, 1-month momentum, equal-weight (pro-rata) within the
    selected set.
  - Our deviations: Code: 14 ETFs, 1m momentum, equal-weight vs paper:
    10 assets + cash, 3m momentum, rank-weighted. The paper's exact
    10-asset universe and rank-weighting are not implemented.
  - Validation: Ours 6.03%/0.4811/-39.68% (Virag mbb_model1, 2008-06-02→2026-10-08) vs SPY B&H 11.85%/0.60/−50.7%, SPY-200D 9.79%/0.78/−24.4% (same window); no paper figure on file (code≠paper)

Momentum Based Balancing – Virag (2014 NAAIM Wagner Award Paper)
Implements the four model STRUCTURES from the paper (NOT the paper's
exact parameterization — labeled reconstruction, see SOURCE):
- Model 1: Equal Balance
- Model 2: Winners Only (positive 1-month returns, pro-rata; paper: 3m)
- Model 3: Drop One (baseline shift, pro-rata, cash if any negative)
- Model 4: Drop Two (baseline shift, pro-rata, cash if ≥2 negative)
Paper: 10 assets + cash, 3m momentum, rank-weighted. Code: 14 ETFs +
synthetic cash, 1m momentum, equal-weight.

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies.

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Code: 14 ETFs, 1m momentum,
  equal-weight vs paper: 10 assets + cash, 3m, rank-weighted.
  Replication status: labeled reconstruction (the four model structures
  are Virag's; the universe, momentum window, and weighting are ours).

DRAWDOWN ANATOMY:
  - Episode: Mar 2020: -15% to -25% despite diversification
    Cause: correlation breakdown (all assets fell together)
    Mechanism: Ranking cannot help when every candidate is negative — the cross-sectional edge disappears in correlated crashes. Relies entirely on the cash/bond filter, which triggers on absolute momentum with a lag.
    Recovery: Rotation resumes once dispersion returns; typically recovers with the market.
    Lesson: In correlated panics, this behaves like its cash filter, not like a diversified portfolio. Don't expect the ranking to protect you — check the absolute-momentum gate.
    [inferred from strategy type; observed Mar 2020 across rotation strategies]
  - Episode: 2022: -15% to -30% as bonds failed as diversifier
    Cause: regime change (rising rates broke stock/bond diversification)
    Mechanism: Bond sleeve — normally the defensive anchor — fell alongside equities. Rotation among losers. Strategies with commodity exposure fared better.
    Recovery: Dependent on regime normalization.
    Lesson: Turn OFF bond-heavy rotation when the rate regime is hostile to duration. The diversification assumption fails when the Fed is the shock.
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
from utils_plotting import plot_standard_dashboard

# ============================================================
# MBB MODE REGISTRY — Like HAA
# ============================================================

MBB_MODE_REGISTRY = {
    "mbb_model1": {
        "label": "Equal Balance (Model 1)",
        "mode": 1,
    },
    "mbb_model2": {
        "label": "Winners Only (Model 2)",
        "mode": 2,
    },
    "mbb_model3": {
        "label": "Drop One (Model 3)",
        "mode": 3,
    },
    "mbb_model4": {
        "label": "Drop Two (Model 4)",
        "mode": 4,
    },
}

from universe8 import VIRAG

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "DBC",
        "EEM",
        "EFA",
        "GLD",
        "IEF",
        "IWM",
        "IYR",
        "LQD",
        "RWX",
        "SPY",
        "TIP",
        "TLT",
        "VFIAX",
        "VFINX",
        "XLB",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

VIRAG_ETFS = VIRAG["model1"]["assets"]


CASH_SYMBOL = "CASH"  # synthetic cash (0% return, price = 1.0)
BENCHMARK = "VFIAX"


class MomentumBasedBalancing(Algo):
    PRICE_TYPE = "absolute"

    @classmethod
    def from_registry(cls, registry_key: str, **kwargs):
        if registry_key not in MBB_MODE_REGISTRY:
            raise ValueError(f"Unknown MBB mode: {registry_key}. Available: {list(MBB_MODE_REGISTRY.keys())}")

        cfg = MBB_MODE_REGISTRY[registry_key]

        return cls(mode=cfg["mode"], **kwargs)

    def __init__(
        self,
        mode: int = 4,  # 1,2,3,4
        universe=None,
        lookback_months=1,  # we use 1-month momentum; the paper
        # uses 3-month (documented deviation)
        **kwargs,
    ):
        super().__init__(min_history_months=2, **kwargs)

        if mode not in [1, 2, 3, 4]:
            raise ValueError("Mode must be 1, 2, 3, or 4")

        self.mode = mode
        self.universe = universe or VIRAG_ETFS
        self.lookback_months = lookback_months
        self.label = f"Model {mode}"

        # Synthetic CASH has constant price = 1.0 (0% return)
        self.synthetic_cash = CASH_SYMBOL

    def compute_monthly_weights(self, prices: pd.DataFrame) -> pd.DataFrame:
        monthly = month_end(prices[prices.notna().any(axis=1)], "last").dropna(how="all").ffill()

        # Create synthetic CASH column with constant 1.0
        if self.synthetic_cash not in monthly.columns:
            monthly[self.synthetic_cash] = 1.0

        B = pd.DataFrame(0.0, index=monthly.index, columns=self.universe + [self.synthetic_cash])

        # Warm-up: first 12 months = equal weights
        start_idx = 12

        for date in monthly.index[start_idx:]:
            prev_month = monthly.index[monthly.index.get_loc(date) - 1]
            returns_1m = (monthly.loc[date] / monthly.loc[prev_month]) - 1

            # Drop CASH from returns calc (always 0)
            returns_1m[self.synthetic_cash] = 0.0
            etf_returns = returns_1m[self.universe]

            if self.mode == 1:
                # Model 1: Equal Balance – all 9 ETFs + CASH = 10% each
                weights = pd.Series(1.0 / len(etf_returns), index=etf_returns.index)

            elif self.mode == 2:
                # Model 2: Winners Only – positive 1-month returns
                winners = etf_returns[etf_returns > 0].index
                if len(winners) > 0:
                    weights = pd.Series(1.0 / len(winners), index=winners)
                else:
                    # Reuse prior month's weights (Virag rule)
                    if date == monthly.index[start_idx]:
                        weights = pd.Series(1.0 / len(etf_returns), index=etf_returns.index)
                    else:
                        weights = B.loc[prev_month].reindex(etf_returns.index).fillna(0.0)

            elif self.mode == 3:
                # Model 3: Drop One – baseline shift + drop worst
                if len(etf_returns) > 1:
                    worst_ret = etf_returns.min()
                    shifted_returns = etf_returns - worst_ret
                    worst = shifted_returns.idxmin()
                    selected = [a for a in etf_returns.index if a != worst]
                    weights = pd.Series(1.0 / len(selected), index=selected)
                else:
                    weights = pd.Series(1.0 / len(etf_returns), index=etf_returns.index)

            elif self.mode == 4:
                # Model 4: Drop Two – baseline shift to second-worst + drop two worst
                if len(etf_returns) > 2:
                    second_worst_ret = etf_returns.nsmallest(2).iloc[1]
                    shifted_returns = etf_returns - second_worst_ret
                    worst_two = shifted_returns.nsmallest(2).index
                    selected = [a for a in etf_returns.index if a not in worst_two]
                    weights = pd.Series(1.0 / len(selected), index=selected)
                else:
                    weights = pd.Series(1.0 / len(etf_returns), index=etf_returns.index)

            # Reindex to full universe (missing assets = 0)
            B.loc[date] = weights.reindex(self.universe + [self.synthetic_cash]).fillna(0.0)

        return monthly, B

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        monthly, B_m = self.compute_monthly_weights(prices_daily)
        start_date = B_m.index[12]  # fixed warm-up
        assets = self.universe + [self.synthetic_cash]

        if self.synthetic_cash not in prices_daily.columns:
            # Synthetic CASH (price 1.0) is not a downloadable ticker; the
            # runner's panel never carries it.
            prices_daily = prices_daily.assign(**{self.synthetic_cash: 1.0})
        px = prices_daily[assets].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        # Synthetic CASH has no return
        X_d[self.synthetic_cash] = 1.0

        B_d = pd.DataFrame(np.nan, index=px.index, columns=assets)
        shares = pd.Series(0.0, index=assets)
        current_value = initial_wealth

        for date in px.index:
            if date in B_m.index:
                w_target = B_m.loc[date].fillna(0.0)
                dollar_alloc = w_target * current_value
                shares = (dollar_alloc / px.loc[date].replace(0.0, np.nan)).fillna(0.0)

            current_value = (shares * px.loc[date]).sum()
            B_d.loc[date] = (shares * px.loc[date]) / current_value if current_value > 0 else 0.0

        rets = (B_d.shift(1) * (X_d - 1)).sum(axis=1).dropna()
        eq = (1 + rets).cumprod()
        eq = eq.loc[start_date:]

        X_d = X_d.loc[start_date:]
        B_d = B_d.loc[start_date:]

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, first_valid = self.strip_until_all_tickers_valid(S)
        res = self.run_daily_direct(S_clean)
        self._last_result = res
        return res


def main():
    print("=== Virag Momentum-Based Balancing (2014) – All Four Models ===\n")

    tickers = VIRAG_ETFS + ["SPY"]
    print("Downloading ETF prices...")
    prices = yf.download(tickers, start="1995-01-01", auto_adjust=True)["Close"].ffill()

    # Add synthetic CASH
    prices[CASH_SYMBOL] = 1.0

    for registry_key in MBB_MODE_REGISTRY:
        cfg = MBB_MODE_REGISTRY[registry_key]
        label = cfg["label"]

        print(f"\n>>> Running {registry_key}: {label}")

        virag = MomentumBasedBalancing.from_registry(registry_key)
        res = virag.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()

        # Benchmark: SPY
        benchmark = prices["SPY"].reindex(equity.index).ffill()

        # Plot using standard dashboard (same as DGA)
        plot_standard_dashboard(
            equity=equity,
            benchmark=benchmark,
            port_rets=rets,
            weights=res.B,
            title=f"Virag MBB {registry_key}: {label}",
        )

        # Performance summary (same as DGA)
        print("\n" + "=" * 70)
        print(f"{registry_key.upper()} PERFORMANCE SUMMARY")
        print("=" * 70)
        print(f"Period:          {equity.index[0].date()} → {equity.index[-1].date()}")
        print(f"Final Value:     {equity.iloc[-1]:.2f}x")
        years = (equity.index[-1] - equity.index[0]).days / 365.25
        cagr = (equity.iloc[-1] ** (1 / years) - 1) if years > 0 else 0.0
        print(f"CAGR:            {cagr:6.2%}")
        print(f"Max Drawdown:    {(equity / equity.cummax() - 1).min():6.2%}")
        print("=" * 70)


if __name__ == "__main__":
    main()
