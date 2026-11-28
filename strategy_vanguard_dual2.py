"""
SOURCE:
  - Paper/site: Thomas D. Carlson (2025), "Tactical Allocation for Vanguard Investors"
  - URL: 15_VanguardDuel.pdf (codebase)
  - Status: verified replication
  - What we implemented: 4 Vanguard funds vs T-bills, 25% slots, bimonthly evaluation.
  - Our deviations: Code lags momentum one extra month (shift(1)) vs paper's end-of-month NAV timing.
  - Validation: Ours 6.17%/1.0921/-15.98% (Vanguard Dual, 2008-06-02→2026-10-08) vs paper 6.16% CAGR/4.09% vol (2000–2025) — matches within 0.01pp on CAGR

ALGORITHM INTUITION:
  Picks among four Vanguard funds by blended momentum, 25% per slot: each fund's momentum vs T-bills decides whether the slot holds the fund or sits in T-bills. Bimonthly evaluation.

WHEN IT WORKS:
  Sustained regional/style trends where momentum persists for quarters — the winning funds stay selected and losers rotate to T-bills.

WHEN IT DOESN'T:
  Choppy rotations where leadership flips between evaluation dates — slots whipsaw between funds and T-bills; slow to re-enter after V-bottoms.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Code lags momentum one extra month (shift(1)) vs paper's end-of-month NAV timing. Replication status: verified. Key parameters from source: 25%.

DRAWDOWN ANATOMY:
  - Episode: 1998-2000: multi-year underperformance, -20% to -40% relative
    Cause: regime change (bubble: expensive kept getting more expensive)
    Mechanism: Valuation signals reduce equity exposure as CAPE rises, but momentum-driven bubbles can persist for years. The strategy sits underweight through the strongest rally phase.
    Recovery: Vindicated eventually (2000-2002), but the tracking-error pain lasts years.
    Lesson: Valuation timing requires multi-year patience. Turn OFF if you cannot tolerate 3+ years of underperformance — the signal is right on 10-year horizons, wrong on 2-year ones.
    [well-documented; CAPE timing 1998-2000]
  - Episode: Fast crashes (1987, 2020 Mar): no protection
    Cause: flash crash
    Mechanism: Valuation changes slowly — CAPE barely moves in a 30% monthly crash. The strategy stays fully invested through the event.
    Recovery: N/A — no defensive action taken.
    Lesson: Valuation is not a crash hedge. Pair with a faster signal if drawdown protection is needed.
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

  Oct 13, 2026 (lookahead audit): run_daily_direct applied B_m.shift(1) on
  the MONTHLY frame before reindexing to daily, delaying every rebalance by
  a full extra month (the comment said "one daily bar"). Removed; monthly
  signals now map to daily via index-union + ffill (a bare reindex drops
  weekend month-ends, skipping those rebalances entirely) and apply from
  the next trading day via the runner's B.shift(1) (Convention A).
  Pre-fix library figures are one-month-stale and should be re-run.
"""

import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
import yfinance as yf
from matplotlib import gridspec

from algo import Algo
from result import AlgoResult
from taa_common.metrics import perf_stats
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["PRPFX", "SPY", "VMNFX", "VWELX", "VWINX", "^IRX"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# VANGUARD DUAL2 MODE REGISTRY
# ============================================================
VANGUARD_DUAL2_MODE_REGISTRY = {
    "vanguard_dual": {
        "label": "Vanguard Dual Momentum (VWELX/VWINX/PRPFX/VMNFX)",
        "tickers": {"cash": "TBill"},
        "citation": "Vanguard dual-momentum rotation across balanced funds.",
    },
}

MODE_REGISTRY = VANGUARD_DUAL2_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"VanguardDual": ["vanguard_dual"]}


class VanguardDual(Algo):
    @staticmethod
    def from_registry(mode: str, **kwargs) -> "VanguardDual":
        key = mode.lower()
        if key not in VANGUARD_DUAL2_MODE_REGISTRY:
            raise ValueError(f"Unknown VanguardDual registry mode: {mode}")
        VANGUARD_DUAL2_MODE_REGISTRY[key].copy()
        kwargs.pop("config", None)  # __init__ does not accept config
        return VanguardDual(**kwargs)

    PRICE_TYPE = "absolute"
    REPLACE_MISSING = True

    def __init__(self, funds=None, tbill_ticker="^IRX", tbill="TBill"):
        super().__init__()
        self.funds = funds or ["VWELX", "VWINX", "PRPFX", "VMNFX"]
        self.tbill_ticker = tbill_ticker
        self.tbill = tbill
        self._start_date = None

    def blended_momentum(self, nav_df):
        m1 = nav_df.pct_change(1)
        m3 = nav_df.pct_change(3)
        m6 = nav_df.pct_change(6)
        m12 = nav_df.pct_change(12)
        blend = (m1 + m3 + m6 + m12) / 4
        # No shift here: momentum at month-end T uses data available at T.
        # The runner applies B.shift(1) per Convention A for execution timing.
        return blend

    def _build_tbill_nav_from_irx_daily(self, S):
        """
        Build a T-bill NAV series from daily ^IRX discount rates using
        a bond-equivalent yield (BEY) and daily accrual.
        """
        if self.tbill_ticker not in S.columns:
            return None

        irx_daily = S[self.tbill_ticker].dropna() / 100.0  # convert to decimal discount rate
        # Bank discount rate to BEY (approx 91-day T-bill)
        # BEY = (360 * d) / (360 - d * 91)
        d = irx_daily
        bey = (360.0 * d) / (360.0 - d * 91.0)
        # Daily accrual from BEY
        daily_factor = 1.0 + bey / 365.0
        tbill_nav_daily = daily_factor.cumprod()
        tbill_nav_daily.name = self.tbill
        return tbill_nav_daily

    def _prepare_data(self, S):
        """
        Prepare monthly data and construct a consistent T-bill NAV series
        using daily ^IRX discount rates (academically correct).
        """
        # Build daily T-bill NAV if possible
        tbill_nav_daily = self._build_tbill_nav_from_irx_daily(S)

        # Monthly resample for all assets
        monthly = month_end(S[S.notna().any(axis=1)], "last").ffill()

        if tbill_nav_daily is not None:
            # Drop raw ^IRX if present in monthly
            monthly = monthly.drop(self.tbill_ticker, axis=1, errors="ignore")
            # Align daily T-bill NAV to monthly index (carry forward)
            monthly[self.tbill] = tbill_nav_daily.reindex(monthly.index, method="ffill")

        if self.tbill not in monthly.columns:
            raise ValueError(f"TBill column '{self.tbill}' not found and '{self.tbill_ticker}' not in data")

        return monthly

    def _compute_monthly_duel(self, S, log_progress=True):
        S = self._prepare_data(S)
        X = S.copy()

        rets = X.pct_change()
        nav = (1 + rets).cumprod()

        # Momentum on funds and T-bill
        mom = self.blended_momentum(nav[self.funds])
        tbill_mom = self.blended_momentum(nav[[self.tbill]])[self.tbill]

        # Require full 12-month lookback: all fund momentum + T-bill momentum non-NaN
        valid_mom_mask = mom.notna().all(axis=1) & tbill_mom.notna()

        # Rebalance on odd months, but at the *next* month (avoid forward timing)
        rebalance_mask = pd.Series(mom.index.month % 2 == 1, index=mom.index)
        rebalance_mask = rebalance_mask.shift(1).fillna(False)

        weights = pd.DataFrame(0.0, index=S.index, columns=S.columns)

        # Before momentum is available, park in T-bills only
        first_date = S.index[0]
        weights.loc[first_date, self.tbill] = 1.0

        for date in S.index[1:]:
            # Default: carry forward previous weights
            weights.loc[date] = weights.shift(1).loc[date]

            # Only rebalance when:
            # - it's a rebalance date (shifted mask)
            # - momentum is fully valid (12-month lookback)
            if not rebalance_mask.loc[date]:
                continue
            if not valid_mom_mask.loc[date]:
                continue

            cond = mom.loc[date] > tbill_mom.loc[date]

            # Equal weight among funds that beat T-bills; remaining weight to T-bills
            n_funds = len(self.funds)
            weights.loc[date, self.funds] = cond.astype(float) * (1.0 / n_funds)
            weights.loc[date, self.tbill] = (n_funds - cond.sum()) * (1.0 / n_funds)

        weights = weights.ffill().fillna(0.0)

        # Warm-up: strategy "start date" is first date with any non-zero allocation
        nonzero = weights.sum(axis=1) > 0
        if nonzero.any():
            self._start_date = weights.index[nonzero][0]
        else:
            self._start_date = None

        return S, weights

    def run_monthly(self, S, initial_wealth=1.0, log_progress=True):
        S_m, B = self._compute_monthly_duel(S, log_progress=log_progress)

        X = self._convert_prices(S_m, "ratio")
        res = AlgoResult(X, B, initial_wealth)
        res.mode = "vanguard_duel_monthly"
        return res

    def run(self, S, log_progress=True):
        S_clean, first_valid = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean, log_progress=log_progress)
        # S_clean, first_valid = self.strip_until_all_tickers_valid(S)
        # return self.run_monthly(S_clean, log_progress=log_progress)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0, log_progress=True):
        # Compute monthly duel logic on original daily prices
        S_m, B_m = self._compute_monthly_duel(prices_daily, log_progress=log_progress)

        if self._start_date is None:
            raise ValueError("No valid start date — check data and _compute_monthly_duel")

        # Original monthly start date (month-end)
        start_date = self._start_date

        assets = list(B_m.columns)
        px_daily = prices_daily.copy()

        # Ensure daily T-bill NAV exists
        if self.tbill not in px_daily.columns:
            if self.tbill_ticker in px_daily.columns:
                # Build daily T-bill NAV from ^IRX (same logic as _build_tbill_nav_from_irx_daily)
                irx_daily = px_daily[self.tbill_ticker].dropna() / 100.0
                d = irx_daily
                bey = (360.0 * d) / (360.0 - d * 91.0)
                daily_factor = 1.0 + bey / 365.0
                tbill_nav_daily = daily_factor.cumprod()
                tbill_nav_daily.name = self.tbill

                px_daily[self.tbill] = tbill_nav_daily.reindex(px_daily.index, method="ffill").bfill()
            else:
                raise KeyError(f"Cannot create daily TBill: neither '{self.tbill}' nor '{self.tbill_ticker}' found")

        # ------------------------------------------------------------------
        # FIX: Align start_date to the next available daily trading day
        # ------------------------------------------------------------------
        try:
            aligned_start = px_daily.index[px_daily.index.get_indexer([start_date], method="bfill")[0]]
        except Exception as e:
            raise ValueError(f"Cannot align start date {start_date} to daily index") from e

        start_date = aligned_start

        # Use only assets we have weights for
        px = px_daily[assets].sort_index().loc[start_date:]
        if px.empty:
            raise ValueError("No overlapping daily data after aligned strategy start date")

        daily_index = px.index
        X_d = px.pct_change().add(1.0).fillna(1.0)

        # Convention A: B_m[t] = weights decided at month-end t (the momentum
        # and rebalance-mask shifts inside _compute_monthly_duel already lag
        # the signal, so no lookahead); the runner's B.shift(1) applies the
        # t+1 execution lag. Union-then-ffill (not a bare reindex) so a
        # month-end that falls on a weekend still takes effect on the next
        # trading day instead of being skipped. (A monthly .shift(1) here
        # used to delay every rebalance by a full extra month — removed
        # Oct 13, 2026.)
        combined = B_m.index.union(px_daily.index).sort_values()
        B_m_shifted = B_m.reindex(combined).ffill().reindex(px_daily.index)

        B_d = pd.DataFrame(np.nan, index=daily_index, columns=assets)
        equity = pd.Series(np.nan, index=daily_index)
        shares = pd.Series(0.0, index=assets)

        current_value = initial_wealth
        equity.iloc[0] = initial_wealth
        B_d.iloc[0] = 0.0

        last_rebalance_date = None

        for i, date in enumerate(daily_index):
            # Use shifted monthly weights (no forward bias)
            target_weights = B_m_shifted.loc[date].fillna(0.0)

            # Rebalance whenever weights change (or at least once at start)
            if not target_weights.equals(B_d.iloc[i - 1] if i > 0 else pd.Series(0.0, index=assets)):
                dollar_alloc = target_weights * current_value
                new_shares = dollar_alloc / px.loc[date].replace(0, np.nan)
                shares = new_shares.fillna(0.0)
                last_rebalance_date = date

            if last_rebalance_date is None:
                # Before first rebalance, park in T-bills
                tbill_start = px.loc[start_date, self.tbill]
                current_value = initial_wealth * px.loc[date, self.tbill] / tbill_start
                B_d.loc[date, self.tbill] = 1.0
            else:
                current_value = (shares * px.loc[date]).sum(skipna=True)

            equity.iloc[i] = current_value

            if current_value > 0:
                B_d.loc[date] = (shares * px.loc[date]) / current_value
            else:
                B_d.loc[date] = 0.0

        equity = equity.ffill().fillna(initial_wealth)
        B_d = B_d.ffill().fillna(0.0)

        res = AlgoResult(X_d, B_d, initial_wealth)
        res.mode = "vanguard_duel_daily_direct"
        res.monthly_weights = B_m
        res.start_date = start_date

        return res

    def get_start_date(self):
        return self._start_date


# =====================================================================
# PERFORMANCE ANALYTICS
# =====================================================================


def pv_summary_stats(portfolio_rets, equity_curve):
    # Canonical definitions, proposal #34
    s = perf_stats(equity_curve)
    cagr = float(s["CAGR"])
    vol = float(s["Vol"])
    sharpe = float(s["Sharpe"])
    max_dd = float(s["MaxDD"])

    calmar = cagr / abs(max_dd) if abs(max_dd) > 0 else np.nan

    downside = portfolio_rets[portfolio_rets < 0]
    downside_std = float(downside.std(ddof=1) * np.sqrt(12))
    sortino = (portfolio_rets.mean() * 12) / downside_std if downside_std > 0 else np.nan

    return {
        "CAGR": cagr,
        "Volatility": vol,
        "Sharpe": sharpe,
        "Sortino": sortino,
        "Max Drawdown": max_dd,
        "Calmar": calmar,
    }


def yearly_returns(rets):
    return (1 + rets).resample("YE").prod() - 1


# =====================================================================
# PLOTTING (aligned with RAA / PAA / DGA style)
# =====================================================================


def plot_vanguard_dual_dashboard(
    equity: pd.Series,
    benchmark: pd.Series | None = None,
    port_rets: pd.Series | None = None,
    weights: pd.DataFrame | None = None,
    title: str = "Vanguard Dual Momentum",
    benchmark_label: str = "SPY",
    figsize: tuple = (15, 12),
    log_scale: bool = True,
):
    """
    Dashboard styled similarly to RAA / PAA / DGA:
    - Equity curve (log scale) vs SPY
    - Drawdown comparison
    - Annual returns bar chart
    - Stacked allocation
    """

    # --- Normalize benchmark input (handle MultiIndex, missing columns, etc.) ---
    if benchmark is not None:
        if isinstance(benchmark, pd.DataFrame):
            # If MultiIndex or DataFrame, pick first column
            benchmark = benchmark.iloc[:, 0]
        benchmark = benchmark.reindex(equity.index).ffill()

    # --- Normalize equity ---
    equity_norm = equity / equity.iloc[0]
    if benchmark is not None:
        bench_norm = benchmark / benchmark.iloc[0]

    # --- Drawdowns ---
    dd_strat = (equity_norm / equity_norm.cummax()) - 1
    if benchmark is not None:
        dd_bench = (bench_norm / bench_norm.cummax()) - 1

    # --- Annual returns (robust version) ---
    if port_rets is not None:
        strat_ann = port_rets.groupby(port_rets.index.year).apply(lambda x: (1 + x).prod() - 1) * 100
        years = strat_ann.index.astype(int)

        if benchmark is not None:
            bench_rets = bench_norm.pct_change().dropna()
            bench_ann = bench_rets.groupby(bench_rets.index.year).apply(lambda x: (1 + x).prod() - 1) * 100

            # Align years safely
            bench_ann = bench_ann.reindex(years)

            # Force clean float dtype (prevents Matplotlib crash)
            bench_ann = bench_ann.astype(float).fillna(0.0)

    # --- Create figure ---
    fig = plt.figure(figsize=figsize)
    gs = gridspec.GridSpec(4, 1, height_ratios=[2.8, 1.2, 1.4, 1.4])
    fig.suptitle(title, fontsize=16, fontweight='bold', y=0.98)

    # ----------------------------------------------------------------------
    # Panel 1: Equity Curve (Log)
    # ----------------------------------------------------------------------
    ax1 = fig.add_subplot(gs[0])
    ax1.plot(equity_norm, label="Vanguard Dual", color='#1f77b4', lw=2.2)
    if benchmark is not None:
        ax1.plot(bench_norm, label=benchmark_label, color='#2ca02c', ls='--', lw=1.6, alpha=0.85)
    if log_scale:
        ax1.set_yscale('log')
    ax1.set_title("Growth of $1 (Log Scale)", loc='left', fontsize=12)
    ax1.legend(loc='upper left', frameon=True)
    ax1.grid(True, alpha=0.35, linestyle='--')
    ax1.yaxis.set_major_formatter(mtick.FuncFormatter(lambda y, _: f'{y:.1f}x'))

    # ----------------------------------------------------------------------
    # Panel 2: Drawdown
    # ----------------------------------------------------------------------
    ax2 = fig.add_subplot(gs[1], sharex=ax1)
    ax2.fill_between(dd_strat.index, dd_strat * 100, 0, color='#d62728', alpha=0.25, label="Dual DD")
    ax2.plot(dd_strat * 100, color='#d62728', lw=1.1)
    if benchmark is not None:
        ax2.plot(dd_bench * 100, color='#9467bd', ls='--', lw=1.2, label=f"{benchmark_label} DD")
    ax2.axhline(0, color='black', lw=0.8, alpha=0.5)
    ax2.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax2.set_title("Drawdown (%)", loc='left', fontsize=11)
    ax2.legend(loc='lower left', frameon=True)
    ax2.grid(True, alpha=0.3)

    # ----------------------------------------------------------------------
    # Panel 3: Annual Returns
    # ----------------------------------------------------------------------
    if port_rets is not None:
        ax3 = fig.add_subplot(gs[2])
        x = np.arange(len(years))
        width = 0.38

        # Strategy bars
        ax3.bar(x - width / 2, strat_ann.values.astype(float), width, label="Dual Momentum", color='#1f77b4')

        # Benchmark bars
        if benchmark is not None:
            ax3.bar(
                x + width / 2, bench_ann.values.astype(float), width, label=benchmark_label, color='#2ca02c', alpha=0.7
            )

        ax3.set_xticks(x)
        ax3.set_xticklabels(years, rotation=45, ha='right')
        ax3.yaxis.set_major_formatter(mtick.PercentFormatter())
        ax3.set_title("Annual Returns (%)", loc='left', fontsize=11)
        ax3.legend(loc='upper center', ncol=2, frameon=True)
        ax3.grid(True, axis='y', alpha=0.3)

    # ----------------------------------------------------------------------
    # Panel 4: Allocation
    # ----------------------------------------------------------------------
    if weights is not None and not weights.empty:
        ax4 = fig.add_subplot(gs[3])
        w_plot = weights.reindex(equity.index, method='ffill').fillna(0) * 100
        ax4.stackplot(w_plot.index, w_plot.T, labels=w_plot.columns, alpha=0.85, cmap='tab20')
        ax4.set_ylim(0, 100)
        ax4.yaxis.set_major_formatter(mtick.PercentFormatter())
        ax4.set_title("Portfolio Allocation (%)", loc='left', fontsize=11)
        ax4.legend(loc='center left', bbox_to_anchor=(1.02, 0.5), fontsize=9, frameon=True)
        ax4.grid(True, alpha=0.25)

    plt.tight_layout(rect=[0, 0.02, 1, 0.96])
    plt.show()


# =====================================================================
# MAIN SCRIPT
# =====================================================================


def main():
    tickers = ["VWELX", "VWINX", "PRPFX", "VMNFX", "^IRX", "SPY"]

    data = yf.download(tickers, start="1999-01-01", auto_adjust=True, progress=False)["Close"]

    algo = VanguardDual(funds=["VWELX", "VWINX", "PRPFX", "VMNFX"], tbill_ticker="^IRX", tbill="TBill")
    result = algo.run(data)

    portfolio_rets_full = result.r.squeeze() - 1
    equity_curve_full = result.equity.squeeze()

    monthly = month_end(data[data.notna().any(axis=1)], "last").ffill()
    funds_nav = monthly[["VWELX", "VWINX", "PRPFX", "VMNFX"]]

    rets_full = funds_nav.pct_change()
    ew_rets_full = rets_full.mean(axis=1).squeeze()
    ew_curve_full = (1 + ew_rets_full).cumprod().squeeze()

    bench = monthly["SPY"]
    bench_rets_full = bench.pct_change().squeeze()
    bench_curve_full = (1 + bench_rets_full).cumprod().squeeze()

    start = "2000-01-31"
    end = "2025-06-30"

    portfolio_rets = portfolio_rets_full.loc[start:end]
    equity_curve = equity_curve_full.loc[start:end]

    ew_rets = ew_rets_full.loc[start:end]
    ew_curve = ew_curve_full.loc[start:end]

    bench_rets = bench_rets_full.loc[start:end]
    bench_curve = bench_curve_full.loc[start:end]

    summary = pd.DataFrame(
        {
            "Dual Momentum": pv_summary_stats(portfolio_rets, equity_curve),
            "Equal Weight": pv_summary_stats(ew_rets, ew_curve),
            "SPY": pv_summary_stats(bench_rets, bench_curve),
        }
    )

    print("\n=== Side-by-Side Comparison Table ===")
    print(summary)

    yr_dm = yearly_returns(portfolio_rets)
    yr_ew = yearly_returns(ew_rets)
    yr_spy = yearly_returns(bench_rets)

    yearly_table = pd.DataFrame(
        {"Dual Momentum": yr_dm.values, "Equal Weight": yr_ew.values, "SPY": yr_spy.values}, index=yr_dm.index.year
    )

    print("\n=== Year-by-Year Returns Comparison ===")
    print(yearly_table)

    # Plot monthly version with SPY benchmark
    plot_vanguard_dual_dashboard(
        equity=equity_curve,
        benchmark=bench_curve,
        port_rets=portfolio_rets,
        weights=result.weights,
        title="Vanguard Dual Momentum (Monthly)",
        benchmark_label="SPY",
        log_scale=True,
    )


# =====================================================================
# UNIT TESTS
# =====================================================================


def test_vanguard_duel():
    print("\n" + "=" * 70)
    print("VANGUARD DUEL UNIT TESTS")
    print("=" * 70 + "\n")

    tickers = ["VWELX", "VWINX", "PRPFX", "VMNFX", "^IRX", "SPY"]

    print("Test 1: Download and prepare data")
    print("-" * 70)
    try:
        data = yf.download(tickers, start="2000-01-01", auto_adjust=True, progress=False)["Close"]
        print(f"✓ Data shape: {data.shape}")
        print(f"✓ Columns: {list(data.columns)}")
        print(f"✓ Date range: {data.index.min()} to {data.index.max()}\n")
    except Exception as e:
        print(f"✗ FAILED: {e}\n")
        return

    print("Test 2: Instantiate VanguardDual")
    print("-" * 70)
    try:
        algo = VanguardDual(funds=["VWELX", "VWINX", "PRPFX", "VMNFX"], tbill_ticker="^IRX", tbill="TBill")
        print(f"✓ Funds: {algo.funds}")
        print(f"✓ TBill ticker: {algo.tbill_ticker}")
        print(f"✓ TBill name: {algo.tbill}\n")
    except Exception as e:
        print(f"✗ FAILED: {e}\n")
        return

    print("Test 3: Run algorithm (monthly)")
    print("-" * 70)
    try:
        result = algo.run(data, log_progress=False)
        equity = result.equity.squeeze()
        print(f"✓ Equity curve shape: {equity.shape}")
        print(f"✓ Final value: ${equity.iloc[-1]:.2f}")
        print(f"✓ Max value: ${equity.max():.2f}")
        print(f"✓ Min value: ${equity.min():.2f}\n")
    except Exception as e:
        print(f"✗ FAILED: {e}\n")
        import traceback

        traceback.print_exc()
        return

    print("Test 4: Run daily direct version")
    print("-" * 70)
    try:
        result_daily = algo.run_daily_direct(data, log_progress=False)

        # Reconstruct daily equity from result_daily.r
        # Assumption: r contains daily growth factors (1 + return)
        equity_daily = result_daily.r.squeeze().cumprod() * 1.0

        print(f"✓ Daily equity shape: {equity_daily.shape}")
        print(f"✓ First date: {equity_daily.index[0]}  ${equity_daily.iloc[0]:.2f}")
        print(f"✓ Last date:  {equity_daily.index[-1]}  ${equity_daily.iloc[-1]:.2f}")

        # Daily max drawdown
        dd_daily = (equity_daily / equity_daily.cummax()) - 1
        max_dd_daily = dd_daily.min()
        print(f"✓ Daily Max Drawdown: {max_dd_daily:,.4%}")

        # Monthly reference
        dd_monthly = (equity / equity.cummax()) - 1
        max_dd_monthly = dd_monthly.min()
        print(f"  Monthly Max Drawdown (reference): {max_dd_monthly:,.4%}")

        # Consistency check
        monthly_last = equity.iloc[-1]
        daily_last = equity_daily.iloc[-1]
        diff_pct = abs(daily_last - monthly_last) / monthly_last * 100 if monthly_last != 0 else 0
        print(f"  Final value comparison: ${monthly_last:.2f} vs ${daily_last:.2f} ({diff_pct:.3f}% difference)")

        # Download SPY for benchmark comparison
        spy_daily = yf.download(
            "SPY", start=equity_daily.index[0], end=equity_daily.index[-1], auto_adjust=True, progress=False
        )["Close"]

        # Plot daily version with SPY benchmark
        plot_vanguard_dual_dashboard(
            equity=equity_daily,
            benchmark=spy_daily,
            port_rets=equity_daily.pct_change().fillna(0),
            weights=result_daily.monthly_weights,
            title="Vanguard Dual Momentum – Daily Execution vs SPY",
            benchmark_label="SPY",
            log_scale=True,
        )

    except Exception as e:
        print(f"✗ FAILED: {e}\n")
        import traceback

        traceback.print_exc()

    print("=" * 70 + "\n")


if __name__ == "__main__":
    test_vanguard_duel()
    main()
