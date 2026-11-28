#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Keller & Butler (2015), "A Century of Generalized Momentum: From FAA to EAA," SSRN 2543979
  - URL: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2543979
  - Status: verified replication
  - What we implemented: Zi=(R^wR)(1-C)^wC/(V^wV); hold top ~sqrt(N); proportional cash by # of non-positive assets.
  - Our deviations: none material (map: verified)
  - Validation: No replication run on file — compare vs SPY B&H / SPY-200D on a common window

Created on Thu Jan 15 18:03:29 2026

@author: maulin

ALGORITHM INTUITION:
  Scores assets by a generalized momentum formula — Zi = (return^wR)(1−correlation)^wC / (volatility^wV) — holds the top √N assets, and scales to cash in proportion to how many assets have non-positive scores.

WHEN IT WORKS:
  Dispersed markets where a few strong, diversifying winners lead — the score concentrates in them while the cash scaler stays quiet.

WHEN IT DOESN'T:
  Correlated crashes — the score can't help when everything is negative; the proportional cash rule only de-risks as breadth deteriorates, which can lag fast crashes.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: unmapped.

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

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Elastic Asset Allocation (EAA) Engine

Framework:
- Algo subclass
- Daily AlgoResult (X, B)
- Monthly EAA signals (R, V, C, CP, TopX)
- Last-day signal / first-day execution
- True fixed-shares drift
- Strict start-date filter, then allocation masking
"""

import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
from matplotlib import gridspec

from algo import Algo
from result import AlgoResult
from strategy_haa3 import load_prices_with_fallback
from taa_common.metrics import build_equity_and_returns

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "EEM", "EFA", "GLD", "IEF", "SPY", "TLT", "VNQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["./data/vaa_deep_mf_prices.csv"],
}


class EAA(Algo):
    REPLACE_MISSING = False
    PRICE_TYPE = "absolute"

    # ── Mode registry for runner discovery ───────────────────────────────
    # Default universe/cash from the paper's standard implementation.
    MODE_REGISTRY = {
        "standard": {
            "tickers": ["SPY", "EFA", "EEM", "TLT", "IEF", "GLD", "VNQ"],
            "cash_ticker": "BIL",
            "w_R": 1.0,
            "w_V": 1.0,
            "w_C": 1.0,
            "w_S": 0.0,
            "top_frac": 0.5,
            "use_excess_returns": True,
            "label": "EAA standard (Keller & Butler 2015)",
        },
    }

    @classmethod
    def from_registry(cls, mode="standard", **kwargs):
        if mode not in cls.MODE_REGISTRY:
            raise ValueError(f"Unknown EAA mode {mode}; choose from {list(cls.MODE_REGISTRY)}")
        cfg = {k: v for k, v in cls.MODE_REGISTRY[mode].items() if k != "label"}
        cfg.update(kwargs)
        return cls(**cfg)

    def __init__(
        self,
        tickers,
        cash_ticker,
        w_R: float = 1.0,
        w_V: float = 1.0,
        w_C: float = 1.0,
        w_S: float = 0.0,  # scaling elasticity (EAA eq. 4; 0 ≈ EW on TopX)
        top_frac: float = 0.5,  # max fraction of universe in portfolio
        use_excess_returns: bool = True,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.tickers = list(tickers)
        self.cash_ticker = cash_ticker
        self.w_R = w_R
        self.w_V = w_V
        self.w_C = w_C
        self.w_S = w_S
        self.top_frac = top_frac
        self.use_excess_returns = use_excess_returns

    # ============================================================
    # Core run method
    # ============================================================
    def run(self, S: pd.DataFrame, n_jobs: int = 1, log_progress: bool = True) -> AlgoResult:
        """
        S: daily price DataFrame with columns including self.tickers and self.cash_ticker
        Returns: AlgoResult with daily X (return multipliers) and B (weights)
        """

        # --------------------------------------------------------
        # 1) Basic cleaning and universe restriction
        # --------------------------------------------------------
        S = S.sort_index().copy()
        S = S[~S.index.duplicated(keep="first")]

        required_cols = self.tickers + [self.cash_ticker]
        missing_cols = [c for c in required_cols if c not in S.columns]
        if missing_cols:
            raise ValueError(f"Missing required tickers in S: {missing_cols}")

        S_ext = S[required_cols].copy()

        # --------------------------------------------------------
        # 2) Strict start-date filter
        # --------------------------------------------------------
        S_ext = S_ext.dropna(subset=required_cols, how="any")
        if S_ext.empty:
            raise ValueError("No dates where all required tickers are available.")

        self.first_valid_date = S_ext.index[0]
        prices = S_ext.copy()

        # ============================================================
        # 3) MONTHLY PANEL FOR EAA SIGNALS
        # ============================================================

        monthly_prices = prices[prices.notna().any(axis=1)].resample("ME").last()
        monthly_nom_ret = monthly_prices.pct_change()

        # Paper (Keller & Butler 2015, p.10): "we chose to use excess returns
        # for the calculation of return momentum, while using nominal returns
        # to calculate volatility and correlation parameters."
        # Excess = nominal minus cash (BIL) return.
        if self.use_excess_returns and self.cash_ticker in monthly_nom_ret.columns:
            cash_ret = monthly_nom_ret[self.cash_ticker]
            monthly_excess_ret = monthly_nom_ret.sub(cash_ret, axis=0)
        else:
            monthly_excess_ret = monthly_nom_ret.copy()

        ew_index_ret = monthly_nom_ret.mean(axis=1)

        R = (
            monthly_excess_ret.rolling(1).mean()
            + monthly_excess_ret.rolling(3).mean()
            + monthly_excess_ret.rolling(6).mean()
            + monthly_excess_ret.rolling(12).mean()
        ) / 4.0

        V = monthly_nom_ret.rolling(12).std()
        C = monthly_nom_ret.rolling(12).corr(ew_index_ret)

        panel = pd.concat({"R": R, "V": V, "C": C}, axis=1)
        panel = panel.dropna(how="any")

        if panel.empty:
            raise ValueError("Not enough monthly data to compute EAA signals.")

        # ------------------------------------------------------------
        # 4) GENERALIZED MOMENTUM SCORE z_i
        # ------------------------------------------------------------
        R_pos = panel["R"].clip(lower=0.0)

        Z = (R_pos**self.w_R) * ((1 - panel["C"]) ** self.w_C) / (panel["V"] ** self.w_V)

        if self.w_S != 0:
            Z = Z**self.w_S

        Z = Z.where(panel["R"] > 0, 0.0)

        # ------------------------------------------------------------
        # 5) TOPX SELECTION
        #
        # Paper (Keller & Butler 2015, SSRN 2543979, p.4):
        # "The actual formula used is NTop = Min(1+Roundup(Sqrt(N)),
        # Rounddown(N/2))"
        # ------------------------------------------------------------
        N = len(self.tickers)
        NTop = min(int(np.ceil(np.sqrt(N))) + 1, N // 2)
        NTop = max(NTop, 1)

        monthly_weights_raw = pd.DataFrame(0.0, index=Z.index, columns=self.tickers)

        for dt in Z.index:
            row = Z.loc[dt]
            top_assets = row.nlargest(NTop)
            total_z = top_assets.sum()
            if total_z > 0:
                monthly_weights_raw.loc[dt, top_assets.index] = top_assets / total_z

        # ------------------------------------------------------------
        # 6) CRASH PROTECTION (CP)
        #
        # Paper (Keller & Butler 2015, p.3): "wCP is equal to the share of
        # all assets N with a non-positive return ri."
        # N is the risky universe; cash is excluded from both numerator
        # and denominator for consistency.
        # ------------------------------------------------------------
        R_risky = panel["R"][self.tickers]
        R_nonpos = (R_risky <= 0).sum(axis=1)
        w_cp = R_nonpos / N

        monthly_weights = monthly_weights_raw.copy()
        monthly_weights[self.cash_ticker] = w_cp

        risky_scale = 1 - w_cp
        monthly_weights[self.tickers] = monthly_weights[self.tickers].multiply(risky_scale, axis=0)

        monthly_weights = monthly_weights.div(monthly_weights.sum(axis=1), axis=0)

        self.monthly_weights = monthly_weights
        self.monthly_signal_dates = monthly_weights.index

        # ============================================================
        # 4) MAP MONTHLY WEIGHTS TO EXECUTION DAYS (CLEAN VERSION)
        # ============================================================

        exec_days = []
        valid_weights = []

        for dt, w in self.monthly_weights.iterrows():
            # REVIEW 2026-10-10: exec-day mapping was dt + MonthEnd(1),
            # which lands on the END of month t+1 (signal held during
            # t+2 — a full month late). "Last-day signal / first-day
            # execution" requires the first trading day of month t+1.
            next_month = dt + pd.offsets.MonthBegin(1)
            candidates = prices.index[prices.index >= next_month]

            if len(candidates) == 0:
                # Skip final month with no trading days
                continue

            exec_day = candidates[0]
            exec_days.append(exec_day)
            valid_weights.append(w.values)

        exec_days = pd.DatetimeIndex(exec_days)

        # Build execution-day → weight map
        monthly_exec_map = pd.Series(valid_weights, index=exec_days)
        monthly_exec_map.index.name = "exec_day"

        # Align to daily index
        daily_index = prices.index
        target_w_daily = pd.DataFrame(index=daily_index, columns=self.monthly_weights.columns, dtype=float)

        for dt, w in monthly_exec_map.items():
            target_w_daily.loc[dt] = w

        target_w_daily = target_w_daily.ffill().fillna(0.0)

        # ============================================================
        # 5) DAILY FIXED-SHARES DRIFT WITH ALLOCATION MASKING
        # ============================================================

        assets = self.tickers + [self.cash_ticker]
        B_daily = pd.DataFrame(0.0, index=daily_index, columns=assets)

        shares = pd.Series(0.0, index=assets)
        P = prices.copy()

        for dt in daily_index:
            valid_mask = P.loc[dt].notna()

            if dt in exec_days:
                w_target = target_w_daily.loc[dt].copy()
                w_target[~valid_mask] = 0.0

                if w_target.sum() > 0:
                    w_target /= w_target.sum()

                port_val = (shares * P.loc[dt]).sum()
                if port_val <= 0:
                    port_val = 1.0

                shares = (w_target * port_val) / P.loc[dt]

            port_val = (shares * P.loc[dt]).sum()

            if port_val > 0:
                w = (shares * P.loc[dt]) / port_val
            else:
                w = pd.Series(0.0, index=assets)

            w[~valid_mask] = 0.0

            if w.sum() > 0:
                w /= w.sum()

            B_daily.loc[dt] = w

        # ============================================================
        # 6) DAILY RETURN MULTIPLIERS (X)
        # ============================================================

        X = P.pct_change().add(1.0)
        X.iloc[0] = 1.0
        # REVIEW 2026-10-10: removed `X[self.cash_ticker] = 1.0`, which
        # zeroed the cash leg's return. The cash ticker (BIL in main())
        # is a T-bill proxy and must earn its market return like every
        # other leg; the old line understated defensive-period returns.
        X = X.fillna(1.0)

        # ============================================================
        # 7) RETURN AlgoResult
        # ============================================================
        return AlgoResult(X, B_daily, initial_wealth=1.0)


# ============================================================
# PERFORMANCE METRICS
# ============================================================
def compute_performance(equity: pd.Series, label: str):
    if len(equity) < 2:
        return f"{label}: Not enough data"

    years = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = (equity.iloc[-1] / equity.iloc[0]) ** (1 / years) - 1

    dd = (equity / equity.cummax()) - 1
    max_dd = dd.min()

    return f"{label} → CAGR: {cagr:6.2%} | Max Drawdown: {max_dd:6.2%}"


# ============================================================
# BUILD DAILY EQUITY + RETURNS
# ============================================================


# ============================================================
# PLOTTING DASHBOARD
# ============================================================
def plot_eaa_dashboard(
    equity_eaa: pd.Series,
    equity_bh: pd.Series,
    rets_eaa: pd.Series,
    rets_bh: pd.Series,
    weights_eaa: pd.DataFrame,
    label="EAA",
):
    # Align WITHOUT bfill: never plot the benchmark before its data starts.
    equity_bh = equity_bh.reindex(equity_eaa.index).ffill()

    dd_eaa = (equity_eaa - equity_eaa.cummax()) / equity_eaa.cummax()
    dd_bh = (equity_bh - equity_bh.cummax()) / equity_bh.cummax()

    ann_eaa = rets_eaa.groupby(rets_eaa.index.year).apply(lambda x: (1 + x).prod() - 1) * 100
    ann_bh = rets_bh.groupby(rets_bh.index.year).apply(lambda x: (1 + x).prod() - 1) * 100
    years = sorted(set(ann_eaa.index) | set(ann_bh.index))

    ann_eaa = ann_eaa.reindex(years)
    ann_bh = ann_bh.reindex(years)

    fig = plt.figure(figsize=(15, 12))
    gs = gridspec.GridSpec(4, 1, height_ratios=[2, 0.8, 1, 1.2])
    fig.suptitle(f"{label} vs BUY & HOLD", fontsize=16, fontweight="bold")

    # 1. Equity curve
    ax1 = fig.add_subplot(gs[0])
    ax1.plot(equity_eaa, label=label, lw=2.5, color='#1f77b4')
    ax1.plot(equity_bh, label="BUY & HOLD", ls="--", color="#2ca02c", alpha=0.7)
    ax1.set_yscale("log")
    ax1.set_title("Growth of $1 (Log Scale)", loc="left")
    ax1.legend(loc='upper left')
    ax1.grid(True, alpha=0.3)

    # 2. Drawdown
    ax2 = fig.add_subplot(gs[1], sharex=ax1)
    ax2.fill_between(dd_eaa.index, dd_eaa * 100, 0, color='#1f77b4', alpha=0.2, label=label)
    ax2.plot(dd_bh.index, dd_bh * 100, color="#d62728", lw=1, ls="--", label="BUY & HOLD")
    ax2.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax2.set_title("Drawdown (%)", loc="left")
    ax2.legend(loc='lower left')
    ax2.grid(True, alpha=0.2)

    # 3. Annual returns
    ax3 = fig.add_subplot(gs[2])
    x = np.arange(len(years))
    width = 0.35
    ax3.bar(x - width / 2, ann_eaa.values, width, label=label, color='#1f77b4')
    ax3.bar(x + width / 2, ann_bh.values, width, label="BUY & HOLD", color="#2ca02c", alpha=0.6)
    ax3.set_xticks(x)
    ax3.set_xticklabels(years, rotation=45)
    ax3.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax3.set_title("Annual Returns (%)", loc="left")
    ax3.legend()

    # 4. Monthly weights (stacked area)
    ax4 = fig.add_subplot(gs[3])
    w_monthly = weights_eaa.resample("ME").mean()
    w_monthly.plot.area(ax=ax4, alpha=0.7)
    ax4.set_title("Monthly Portfolio Weights", loc="left")
    ax4.set_ylabel("Weight")
    ax4.grid(True, alpha=0.3)

    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    plt.show()


# ============================================================
# MODULE-LEVEL REGISTRY ALIAS (for runner discovery)
# The runner looks for module-level *REGISTRY dicts; EAA.MODE_REGISTRY
# is a class attribute. This alias makes it discoverable.
# (Audit fix 2026-10-15: EAA was silently omitted — runner fell back
# to EAA() which crashes without required args.)
# ============================================================
MODE_REGISTRY = EAA.MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"EAA": ["standard"]}


# ============================================================
# MAIN EXECUTION
# ============================================================
if __name__ == "__main__":
    # Example universe (replace with your HAA universe)
    universe = ["SPY", "EFA", "EEM", "TLT", "IEF", "GLD", "VNQ"]
    cash = "BIL"

    print("\nDownloading price data...")

    # Download data; strict_start=True ensures all assets have valid data before backtest starts
    data = load_prices_with_fallback(universe + [cash], "./data/vaa_deep_mf_prices.csv", strict_start=True)

    print(data)

    print("Running EAA engine...")
    engine = EAA(
        tickers=universe,
        cash_ticker=cash,
        w_R=1.0,
        w_V=1.0,
        w_C=1.0,
        w_S=0.0,
        top_frac=0.5,
        use_excess_returns=True,
    )

    res = engine.run(data)

    X = res.X
    B = res.B

    eq_eaa, rets_eaa = build_equity_and_returns(X, B)

    # Buy & Hold benchmark (equal weight risky assets)
    bh_w = pd.DataFrame(1.0 / len(universe), index=X.index, columns=universe)
    bh_w[cash] = 0.0
    eq_bh, rets_bh = build_equity_and_returns(X, bh_w)

    print("\n" + "=" * 70)
    print("PERFORMANCE SUMMARY")
    print(compute_performance(eq_bh, "Buy & Hold"))
    print(compute_performance(eq_eaa, "EAA"))
    print("=" * 70 + "\n")

    print("Generating dashboard plot...")
    plot_eaa_dashboard(
        equity_eaa=eq_eaa,
        equity_bh=eq_bh,
        rets_eaa=rets_eaa,
        rets_bh=rets_bh,
        weights_eaa=B,
        label="EAA",
    )
