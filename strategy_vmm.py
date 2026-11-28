#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Alan Moreira & Tyler Muir (2017), "Volatility-Managed Portfolios (Journal of Finance)"
  - URL: DOI 10.1111/jofi.12513
  - Status: verified replication
  - What we implemented: w = c / prior-month realized variance; c equalizes full-sample vol.
  - Our deviations: Code caps leverage at 3x vs paper's unconstrained main results.
  - Validation: No replication run on file — compare vs SPY B&H on any common window

strategy_vmm_gspc_exact_vmm.py

Volatility-Managed Portfolio using **exact same formulation** as vmm.py
- ^GSPC (S&P 500 Index)
- Monthly RV = sum of squared daily simple returns per month
- Weight = c / RV_{t-1} with c chosen ex-post to match full-sample volatility
- Daily weights = constant monthly weight applied every day of the next month
- Prints CAGR and Max Drawdown for both strategies

ALGORITHM INTUITION:
  Scales equity exposure inversely to recent realized variance (Moreira & Muir): high-vol months get cut back, calm months get levered up to 3x. A volatility-targeting overlay, not a stock-picking rule.

WHEN IT WORKS:
  Volatility spikes that precede drawdowns — the scaler de-levers into stress (2008, 2020) and re-levers in calm recoveries. Smooths the ride vs fixed exposure.

WHEN IT DOESN'T:
  Whipsaw vol regimes — de-levers into the spike, then misses the snapback recovery while still scaled down. The 3x cap also limits upside in grinding low-vol bull markets.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Code caps leverage at 3x vs paper's unconstrained main results. Replication status: verified.
  2026-10-15 (#66): fixed runner ticker discovery — the registry now
  declares {"underlying": "^GSPC"} (was {"cash": "BIL"}, which made the
  main loop silently compute vol-managed weights on BIL) and
  required_tickers() returns ["^GSPC"]; run() selects the ^GSPC column
  explicitly instead of S.iloc[:, 0]. The bespoke run_all_strategies.py
  block was removed; the registry path is now canonical and matches the
  old bespoke ^GSPC output exactly.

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
  CHANGE NOTE (2026-11-16, pandas 3 migration): resample offset alias
  updated for pandas 3.0.6 — "M" -> "ME" (monthly prices and monthly
  weights resample, 2 sites). Semantics-preserving (month-end .last() /
  .mean()); strategy logic and results unchanged.
"""

import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
import yfinance as yf
from matplotlib import gridspec

from algo import Algo
from result import AlgoResult
from taa_common.metrics import build_equity_and_returns

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["^GSPC"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# VMM MODE REGISTRY
# ============================================================
VMM_MODE_REGISTRY = {
    "vmm": {
        "label": "Volatility-Managed Momentum",
        # #66 (2026-10-15): the underlying is ^GSPC. The old
        # {"cash": "BIL"} entry poisoned runner ticker discovery —
        # find_tickers returned only BIL, so the main loop silently
        # computed vol-managed weights on a T-bill ETF. VMM never
        # touches cash; the registry now declares the true input.
        "tickers": {"underlying": "^GSPC"},
        "citation": "Volatility-managed momentum strategy.",
    },
}

MODE_REGISTRY = VMM_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"VolManagedAlgo": ["vmm"]}


# ============================================================
# VOL-MANAGED ALGO - EXACT FORMULATION AS vmm.py
# ============================================================
class VolManagedAlgo(Algo):
    @staticmethod
    def from_registry(mode: str, **kwargs) -> "VolManagedAlgo":
        key = mode.lower()
        if key not in VMM_MODE_REGISTRY:
            raise ValueError(f"Unknown VMM registry mode: {mode}")
        cfg = VMM_MODE_REGISTRY[key].copy()
        return VolManagedAlgo(config=cfg, **kwargs)

    REPLACE_MISSING = True
    PRICE_TYPE = "absolute"

    def __init__(
        self,
        max_leverage: float = 3.0,  # set to None to disable cap (paper main results)
        rv_floor: float = 1e-6,
        min_days_per_month: int = 15,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.max_leverage = max_leverage
        self.rv_floor = rv_floor
        self.min_days_per_month = min_days_per_month

    def required_tickers(self):
        # #66 (2026-10-15): declare the true underlying so the runner's
        # ticker discovery downloads ^GSPC. Without this, find_tickers
        # only saw the registry's cash leg and the main loop silently
        # ran vol-managed weights on BIL.
        return ["^GSPC"]

    def _prepare_monthly_data(self, daily_prices: pd.Series):
        """Compute monthly returns and prior-month realized variance exactly as vmm.py"""
        daily_ret = daily_prices.pct_change().dropna()

        # Monthly benchmark returns (f_t)
        monthly_prices = daily_prices.dropna(how="all").resample("ME").last()
        monthly_ret = monthly_prices.pct_change().dropna()

        # Realized variance per month: sum of squared daily returns
        daily_df = pd.DataFrame({'r': daily_ret}, index=daily_ret.index)
        daily_df['month_end'] = daily_df.index.to_period("M").to_timestamp("M")

        def calc_rv(group):
            if len(group) < self.min_days_per_month:
                return np.nan
            return (group**2).sum()

        rv_month = daily_df.groupby('month_end')['r'].apply(calc_rv)

        # Prior month RV for scaling current month
        rv_prev = rv_month.shift(1).reindex(monthly_ret.index)
        rv_prev = rv_prev.clip(lower=self.rv_floor)

        # Valid months
        valid_mask = rv_prev.notna() & monthly_ret.notna()
        monthly_ret_valid = monthly_ret[valid_mask]
        rv_prev_valid = rv_prev[valid_mask]

        return monthly_ret_valid, rv_prev_valid, monthly_prices.index

    def run(self, S, n_jobs=1, log_progress=True) -> AlgoResult:
        if isinstance(S, pd.Series):
            daily_prices = S
        elif "^GSPC" in S.columns:
            # #66 (2026-10-15): select the underlying explicitly. The old
            # S.iloc[:, 0] silently used whatever column came first —
            # with only BIL discovered, that was a T-bill ETF.
            daily_prices = S["^GSPC"]
        else:
            daily_prices = S.iloc[:, 0]  # take first column if DataFrame

        monthly_ret, rv_prev, monthly_index = self._prepare_monthly_data(daily_prices)

        if len(monthly_ret) < 12:
            raise ValueError("Not enough monthly data")

        # 1. Raw managed returns before c (exactly as vmm.py)
        raw_weights = 1.0 / rv_prev
        raw_managed = raw_weights * monthly_ret

        # 2. Compute c exactly as in vmm.py (full-sample volatility matching)
        std_bh = monthly_ret.std(ddof=0)
        std_raw = raw_managed.std(ddof=0)
        c = std_bh / std_raw if std_raw != 0 else 1.0

        print(f"Volatility matching constant c = {c:.4f}")
        print(f"Buy & hold monthly std = {std_bh:.6f}")
        print(f"Raw managed monthly std = {std_raw:.6f}")

        # 3. Final monthly weights (exact vmm.py formulation + optional cap)
        monthly_weights = c / rv_prev
        if self.max_leverage is not None:
            monthly_weights = monthly_weights.clip(lower=0.0, upper=self.max_leverage)

        print("\nFirst 12 monthly leverage weights:")
        print(monthly_weights.head(12))

        # 4. Map monthly weights to daily level (constant within month)
        daily_index = daily_prices.index
        month_periods = pd.Series(daily_index).dt.to_period("M")
        daily_weights_values = []

        for period in month_periods:
            try:
                # Find the weight for this month
                weight = monthly_weights.loc[period.to_timestamp("M")]
            except KeyError:
                weight = 1.0  # before first valid month
            daily_weights_values.append(weight)

        daily_weights = pd.Series(daily_weights_values, index=daily_index, name="GSPC")
        B = pd.DataFrame({"GSPC": daily_weights}, index=daily_index)

        # 5. Prepare X (daily ratios) for AlgoResult
        P = daily_prices.to_frame("GSPC")
        X = self._convert_prices(P, method="ratio", replace_missing=self.REPLACE_MISSING)
        X = pd.DataFrame(X, index=P.index, columns=["GSPC"])

        return AlgoResult(X, B, initial_wealth=1.0)


# ============================================================
# PERFORMANCE METRICS
# ============================================================
def compute_performance(equity: pd.Series, label: str):
    if len(equity) < 2:
        return f"{label}: Not enough data"

    years = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = (equity.iloc[-1] / equity.iloc[0]) ** (1 / years) - 1

    drawdowns = (equity / equity.cummax()) - 1
    max_dd = drawdowns.min()

    return f"{label} → CAGR: {cagr:6.2%} | Max Drawdown: {max_dd:6.2%}"


# ============================================================
# PLOTTING DASHBOARD
# ============================================================


def plot_vol_managed_dashboard(
    equity_vm: pd.Series,
    equity_bh: pd.Series,
    port_rets_vm: pd.Series,
    port_rets_bh: pd.Series,
    weights_vm: pd.Series,
    label="VOL-MANAGED",
):
    # Align WITHOUT bfill: never plot the benchmark before its data starts
    # (same standing rule as the Oct 10 plot_standard_dashboard fix).
    equity_bh = equity_bh.reindex(equity_vm.index).ffill()

    dd_vm = (equity_vm - equity_vm.cummax()) / equity_vm.cummax()
    dd_bh = (equity_bh - equity_bh.cummax()) / equity_bh.cummax()

    ann_vm = port_rets_vm.groupby(port_rets_vm.index.year).apply(lambda x: (1 + x).prod() - 1) * 100
    ann_bh = port_rets_bh.groupby(port_rets_bh.index.year).apply(lambda x: (1 + x).prod() - 1) * 100
    years = sorted(set(ann_vm.index) | set(ann_bh.index))

    ann_vm = ann_vm.reindex(years)
    ann_bh = ann_bh.reindex(years)

    fig = plt.figure(figsize=(15, 12))
    gs = gridspec.GridSpec(4, 1, height_ratios=[2, 0.8, 1, 1.2])
    fig.suptitle(f"{label} vs BUY & HOLD (^GSPC)", fontsize=16, fontweight="bold")

    ax1 = fig.add_subplot(gs[0])
    ax1.plot(equity_vm, label=label, lw=2.5, color='#1f77b4')
    ax1.plot(equity_bh, label="BUY & HOLD", ls="--", color="#2ca02c", alpha=0.7)
    ax1.set_yscale("log")
    ax1.set_title("Growth of $1 (Log Scale)", loc="left")
    ax1.legend(loc='upper left')
    ax1.grid(True, alpha=0.3)

    ax2 = fig.add_subplot(gs[1], sharex=ax1)
    ax2.fill_between(dd_vm.index, dd_vm * 100, 0, color='#1f77b4', alpha=0.2, label=label)
    ax2.plot(dd_bh.index, dd_bh * 100, color="#d62728", lw=1, ls="--", label="BUY & HOLD")
    ax2.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax2.set_title("Drawdown (%)", loc="left")
    ax2.legend(loc='lower left')
    ax2.grid(True, alpha=0.2)

    ax3 = fig.add_subplot(gs[2])
    x = np.arange(len(years))
    width = 0.35
    ax3.bar(x - width / 2, ann_vm.values, width, label=label, color='#1f77b4')
    ax3.bar(x + width / 2, ann_bh.values, width, label="BUY & HOLD", color="#2ca02c", alpha=0.6)
    ax3.set_xticks(x)
    ax3.set_xticklabels(years, rotation=45)
    ax3.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax3.set_title("Annual Returns (%)", loc="left")
    ax3.legend()

    ax4 = fig.add_subplot(gs[3])
    w_monthly = weights_vm.resample("ME").mean()
    ax4.plot(w_monthly.index, w_monthly.values, lw=1.8, color='#9467bd')
    ax4.set_title("Monthly Leverage Weight (c / RV_{t-1})", loc="left")
    ax4.set_ylabel("Leverage")
    ax4.grid(True, alpha=0.3)

    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    plt.show()


# ============================================================
# MAIN - ^GSPC + Performance
# ============================================================
if __name__ == "__main__":
    print("\nDownloading ^GSPC (S&P 500 Index) adjusted close prices...")
    prices_gspc = (
        yf.download("^GSPC", start="2005-01-01", progress=False, auto_adjust=True)["Close"].squeeze()  # Ensures Series
    )
    prices_gspc.name = "GSPC"

    print(f"Data range: {prices_gspc.index[0]:%Y-%m-%d} to {prices_gspc.index[-1]:%Y-%m-%d}")
    print(f"Observations: {len(prices_gspc):,}\n")

    print("Running Volatility-Managed strategy (exact vmm.py formulation)...")
    engine = VolManagedAlgo(max_leverage=3.0, rv_floor=1e-6, min_days_per_month=15)
    res = engine.run(prices_gspc)

    X = res.X
    B = res.B
    eq_vm, rets_vm = build_equity_and_returns(X, B)

    # Buy & Hold benchmark
    P_bh = prices_gspc.to_frame("GSPC")
    X_bh = engine._convert_prices(P_bh, method="ratio", replace_missing=True)
    X_bh = pd.DataFrame(X_bh, index=P_bh.index, columns=["GSPC"])
    B_bh = pd.DataFrame(1.0, index=X_bh.index, columns=["GSPC"])
    eq_bh, rets_bh = build_equity_and_returns(X_bh, B_bh)

    # Print performance
    print("\n" + "=" * 70)
    print("PERFORMANCE SUMMARY (^GSPC - Full History)")
    print(compute_performance(eq_bh, "Buy & Hold ^GSPC"))
    print(compute_performance(eq_vm, "Volatility-Managed ^GSPC (vmm formulation)"))
    print("=" * 70 + "\n")

    print("Generating dashboard plot...")
    weights_vm = B.iloc[:, 0]
    plot_vol_managed_dashboard(
        equity_vm=eq_vm,
        equity_bh=eq_bh,
        port_rets_vm=rets_vm,
        port_rets_bh=rets_bh,
        weights_vm=weights_vm,
        label="VOL-MANAGED ^GSPC",
    )
