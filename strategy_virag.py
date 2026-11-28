#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Mark Virag (2014), "Momentum Based Balancing for the
    Diversified Portfolio" (NAAIM Wagner Award)
  - URL: https://www.naaim.org/wp-content/uploads/2014/04/00H_Mark_Virag_Momentum-Based-Balancing.pdf
  - Local PDF: docs/literature/priority/naaim-virag-momentum-based-balancing-2014.pdf
    (36 pp.; the Allocate Smartly test summary is also on file at
    docs/literature/priority/allocatesmartly-virag-momentum-based-balancing.pdf)
  - Status: labeled reconstruction (paper's weighting mechanism
    implemented Nov 2026; universe still ours — see deviations)
  - What we implemented: the paper's four models over 14 ETFs +
    synthetic cash, 1-month momentum, paper pro-rata rank-weighting:
    Model 1 equal balance (1/15 each incl. cash); Model 2 winners-only
    pro-rata to positive returns (cash never allocates — paper p. 6,
    explicit); Model 3 drop-one baseline-shift pro-rata; Model 4
    drop-two baseline-shift pro-rata. Cash is a ranked 0%-return
    candidate in Models 1/3/4 and receives its rank weight
    (w_cash = (0 - baseline) / sum of adjusted returns) whenever it
    is not the weakest issue — 7.0% in the paper's worked example
    (Model 4, pp. 10-11; Allocate Smartly's 3m rendering of the same
    March 2004 example also gives cash 7.0%).
  - Our deviations: Code: 14 ETFs vs paper: 9 ETFs + cash (paper
    universe SPY/EFA/IEF/TIP/EEM/IWM/XLB/IYR/TLT + cash). Momentum
    window 1m MATCHES the paper's base models ("Each model looks back
    only to the prior month", p. 1) — the 3-month window is the
    paper's own sensitivity variant Model #3A (p. 22), not the base
    rule; an earlier docstring version wrongly called 3m the paper
    window (corrected Nov 2026). Weighting now matches the paper's
    pro-rata mechanism in all four models. Execution t+1 via
    Convention A (paper's execution unspecified).
  - Validation: Paper (119-month window, 9 ETFs + cash, Table p. 13):
    M1 5.3%/0.40/-44.7%, M2 13.2%/0.86/-19.6%, M3 8.1%/0.63/-35.0%,
    M4 8.8%/0.67/-31.7%. Ours (14 ETFs + cash, 2007-12-31→2026-11-20,
    yfinance panel, canonical stats): M1 5.38%/0.4568/-38.82%,
    M2 9.08%/0.6244/-32.10%, M3 6.94%/0.6203/-29.16%,
    M4 7.06%/0.6161/-24.86%. Same panel BEFORE the rebuild:
    M1 5.73%/0.4530/-41.06%, M2 8.68%/0.7074/-26.82%,
    M3 5.82%/0.4689/-40.24%, M4 5.91%/0.4836/-38.16%.
    Worked-example check: on the paper's March 2004 returns the code
    reproduces the paper's allocations (M3 cash 8.0% vs 2.6/32.6,
    M4 cash 6.97% vs paper's printed 6.9%, M2 XLB 24.9% in the p. 5
    example) up to the paper's own 1-decimal rounding.

Momentum Based Balancing – Virag (2014 NAAIM Wagner Award Paper)
Implements the paper's four models (paper's pro-rata rank-weighting,
Nov 2026 rebuild):
- Model 1: Equal Balance (1/15 each incl. cash)
- Model 2: Winners Only (positive 1-month returns, pro-rata to returns;
  cash never allocates — paper p. 6)
- Model 3: Drop One (baseline shift to worst return, pro-rata)
- Model 4: Drop Two (baseline shift to second-worst return, pro-rata)
Paper: 9 ETFs + cash, 1m momentum, rank-weighted pro-rata. Code:
14 ETFs + synthetic cash, 1m momentum, same pro-rata mechanism.
Cash is a ranked 0%-return candidate in Models 1/3/4 (see CASH NOTE).

CASH NOTE (Nov 2026 — paper's rank-weighted cash IMPLEMENTED):
  Paper: cash is one of the ranked issues with an assumed return of
  zero ("Cash is always assumed to have a 3-month return of zero" in
  the Allocate Smartly rendering; paper p. 8: cash "always returns
  zero, receives an allocation when at least one ETF makes a loss").
  Under the paper's baseline-shift pro-rata weighting cash receives
  weight whenever it is not the weakest issue — 7.0% in the paper's
  worked example (Model 4, pp. 10-11). Code (from Nov 2026): cash
  competes in the ranking in all modes — Model 1: 1/15 always
  (mean 6.66% of portfolio, 100% of months); Model 2: NEVER
  (paper-explicit, p. 6: "Since the return to cash is always zero,
  this model never allocates to cash"); Model 3: mean 5.68%, in
  82.2% of months, max 17.71%; Model 4: mean 5.26%, in 79.8% of
  months, max 19.22% (2007-12-31→2026-11-20 panel). Before Nov 2026
  the code carried zero-return CASH but never weighted it in any
  mode (exactly 0.0 over 563 months) — that gap is now closed.
  Cash YIELD 0% is paper-faithful (Virag is paper-specified
  zero-yield cash, like kalmantrend / bnpmom5); no yield fix applies.

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which. The paper takes relative momentum "to the extreme" by using the rank to BOTH select and weight: each issue's weight is its baseline-shifted return as a share of the total, so the strongest issue gets the most capital and cash — a 0%-return candidate — gets weight exactly when the field is weak enough that 0% beats the baseline.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies.

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  Weighting now matches the paper's mechanism: baseline-shift
  pro-rata in Models 2-4 (w_i = adjusted return / sum of adjusted
  returns), equal 1/15 incl. cash in Model 1. Cash: ranked 0%-return
  candidate in Models 1/3/4 (Model 2 never holds cash — paper p. 6,
  explicit); see CASH NOTE for measured cash shares.
  Remaining deviations from source: universe 14 ETFs vs the paper's
  9 ETFs + cash (paper: SPY/EFA/IEF/TIP/EEM/IWM/XLB/IYR/TLT + cash;
  code substitutes VFINX/VFIAX for SPY and adds RWX/DBC/GLD/LQD).
  Momentum window 1m matches the paper's base models; the 3-month
  window is the paper's sensitivity variant Model #3A (9.9%/0.76/
  -34.2% vs Model #3 8.1%/0.63/-35.0%, p. 22), not implemented.
  Replication status: labeled reconstruction (paper weighting
  implemented; universe ours).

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
  - Episode: Nov 2026 rank-weighted cash rebuild — no NEW episode
    type, but the worst-drawdown depths moved (same panel both sides,
    2007-12-31→2026-11-20): M1 -41.06%→-38.82% (same GFC peak
    2008-05-19 / trough 2009-03-09), M3 -40.24%→-29.16% (same GFC
    episode), M4 -38.16%→-24.86% (GFC; trough 2009-03-09→2008-10-27),
    while M2 DEEPENED -26.82%→-32.10% (same 2015-16 episode, peak
    2015-01-27 / trough 2016-01-20). Mechanism: pro-rata weighting
    concentrates Model 2 in the single strongest winner, so its
    concentration risk — the drawback the paper itself flags ("too
    much churn", "cannot go to cash") — now bites harder in the
    2015-16 drawdown; Models 3/4 gain the cash cushion instead.
    Lesson: Model 2's paper-reported edge (13.2% growth) comes with
    the paper's warned concentration; do not read its higher CAGR as
    lower risk.
    [observed Nov 2026 rebuild, same-panel before/after]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: Nov 2026 rank-weighted-cash rebuild record:
    ~/workspace/goals/shared-github-strategy-repo/hidden_files/your_call_items_2026-11-20/item1_virag.md
    (before/after table, worked-example check, PR + merge commit)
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

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MomentumBasedBalancing": ["mbb_model1", "mbb_model2", "mbb_model3", "mbb_model4"]}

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
        lookback_months=1,  # 1-month momentum — matches the paper's base
        # models ("Each model looks back only to the prior month", p. 1);
        # 3-month is the paper's sensitivity variant Model #3A (p. 22).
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

        # Paper (Virag 2014, "Four Models", pp. 4-11): all three pro-rata
        # models rank ALL ten issues — nine ETFs plus cash, whose return is
        # always zero — and allocate pro-rata to baseline-shifted returns.
        # Cash therefore competes in the ranking and receives its rank
        # weight (w_cash = (0 - baseline) / sum of adjusted returns)
        # whenever it is not the weakest issue. Model #2 is the paper's
        # explicit exception: "Since the return to cash is always zero,
        # this model never allocates to cash" (p. 6). The code applies the
        # paper's formulas to its 14-ETF universe (15 candidates incl.
        # cash); 1-month momentum matches the paper's base models
        # ("Each model looks back only to the prior month", p. 1).
        for date in monthly.index[start_idx:]:
            prev_month = monthly.index[monthly.index.get_loc(date) - 1]
            returns_1m = (monthly.loc[date] / monthly.loc[prev_month]) - 1

            # Cash is a ranked candidate with return exactly 0.0.
            returns_1m[self.synthetic_cash] = 0.0
            etf_returns = returns_1m[self.universe]
            all_returns = returns_1m[self.universe + [self.synthetic_cash]]

            if self.mode == 1:
                # Model 1: Equal Balance — 1/15 in each of the 14 ETFs +
                # cash (paper: 1/10 each incl. cash, p. 4).
                weights = pd.Series(1.0 / len(all_returns), index=all_returns.index)

            elif self.mode == 2:
                # Model 2: Winners Only — pro-rata to positive 1-month
                # returns (paper pp. 5-6: w_i = r_i / sum of winners'
                # returns; XLB 5.2/20.9 = 24.9% in the worked example).
                # Cash never allocates (paper p. 6, explicit).
                winners = etf_returns[etf_returns > 0]
                if len(winners) > 0:
                    weights = winners / winners.sum()
                else:
                    # Reuse prior month's weights (Virag rule)
                    if date == monthly.index[start_idx]:
                        weights = pd.Series(1.0 / len(etf_returns), index=etf_returns.index)
                    else:
                        weights = B.loc[prev_month].reindex(etf_returns.index).fillna(0.0)

            elif self.mode == 3:
                # Model 3: Drop One — baseline-shift to the worst return
                # over ALL candidates incl. cash, pro-rata to the adjusted
                # returns (paper pp. 7-9). Cash receives an allocation
                # whenever at least one ETF makes a loss; if all ETFs gain,
                # cash is weakest and gets 0. Degenerate all-equal month
                # (total adjusted return 0) falls back to equal weights.
                baseline = all_returns.min()
                adjusted = all_returns - baseline
                total = adjusted.sum()
                if total <= 0:
                    weights = pd.Series(1.0 / len(all_returns), index=all_returns.index)
                else:
                    weights = adjusted / total

            elif self.mode == 4:
                # Model 4: Drop Two — baseline-shift to the second-weakest
                # return over ALL candidates incl. cash, pro-rata to the
                # adjusted returns, floored at zero (paper pp. 10-11: the
                # two weakest get 0; cash 1.7/24.2 = 6.9% in the worked
                # example). Degenerate all-equal month falls back to equal.
                baseline = all_returns.nsmallest(2).iloc[1]
                adjusted = (all_returns - baseline).clip(lower=0.0)
                total = adjusted.sum()
                if total <= 0:
                    weights = pd.Series(1.0 / len(all_returns), index=all_returns.index)
                else:
                    weights = adjusted / total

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
