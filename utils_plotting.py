#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unified Plotting and Stats Utilities
Updated: Jan 24, 2026 — Fixed Annual Returns to show full years and every year on axis.
"""

import numpy as np
import pandas as pd

# NumPy>=2 compat, applied once here so no strategy file needs its own copy:
# np.row_stack was removed in NumPy 2.0 (it was always just an alias of
# np.vstack), but older matplotlib's fill_between still calls it internally.
# Restoring the alias at import keeps every dashboard plot working regardless
# of the numpy/matplotlib combination in the environment.
if not hasattr(np, "row_stack"):
    np.row_stack = np.vstack

import os  # Added for directory creation and file saving
import sys


def annualized_vol_and_sharpe(equity, cagr):
    """
    Compute annualized volatility and Sharpe, robust to geometric day-split
    monthly returns.

    Thin delegate to the canonical implementation in taa_common.metrics
    (proposal #34 — one definition library-wide). See that module's
    docstring for the canonical definitions and the day-split detection.
    """
    from taa_common.metrics import annualized_vol_and_sharpe as _canonical

    return _canonical(equity, cagr)


def plot_standard_dashboard(equity, benchmark, port_rets, weights, title):
    # Lazy: matplotlib is only loaded when a dashboard is actually drawn, so
    # SKIP_PLOTS / --no-plots runs never pay its import cost (FX-LAZYIMPORT-01).
    import matplotlib.pyplot as plt
    import matplotlib.ticker as mtick

    # Ensure equity is a Series to avoid formatting errors
    if isinstance(equity, pd.DataFrame):
        equity = equity.iloc[:, 0]

    # Guard against empty inputs (#32): callers in __main__ blocks may pass
    # degenerate frames; fail with a clear message instead of IndexError.
    if equity.empty or port_rets.empty or weights.empty:
        raise ValueError(
            f"plot_standard_dashboard: empty input "
            f"(equity={len(equity)}, port_rets={len(port_rets)}, "
            f"weights={len(weights)} rows) for '{title}'"
        )

    # Align benchmark to equity index WITHOUT backfilling pre-data periods.
    # (Old code used .bfill(), which painted a fake flat benchmark line from
    # the strategy's start date even when e.g. SPY data began 13 years later.
    # Standing rule: never plot before data is available.)
    bench_aligned = benchmark.reindex(equity.index).ffill()
    _bench_first = bench_aligned.dropna()
    if len(_bench_first):
        bench_norm = bench_aligned / _bench_first.iloc[0]
    else:
        bench_norm = bench_aligned

    dd_strat = (equity / equity.cummax() - 1) * 100
    dd_bench = (bench_norm / bench_norm.cummax() - 1) * 100

    # --- ANNUAL RETURNS LOGIC (Full Years + Current Year Included) ---
    # 1. Resample to Year-End
    strat_ann = port_rets.resample("YE").apply(lambda x: (1 + x).prod() - 1) * 100

    # 2. Identify full years (trading days > 240)
    days_per_year = port_rets.groupby(port_rets.index.year).count()
    full_years_mask = days_per_year[days_per_year > 240].index.tolist()

    # 3. Always include the current year even if incomplete
    current_year = port_rets.index[-1].year
    valid_years = set(full_years_mask + [current_year])

    # 4. Filter annual returns to include full years + current year
    strat_ann = strat_ann[strat_ann.index.year.isin(valid_years)]
    # -----------------------------------------------------------------

    fig = plt.figure(figsize=(14, 12))
    gs = fig.add_gridspec(4, 1, height_ratios=[2.5, 1.2, 1.8, 2.0])
    fig.suptitle(title, fontsize=16, fontweight='bold')

    # 1. Equity Curve
    ax1 = fig.add_subplot(gs[0])
    ax1.plot(equity, label="Strategy", lw=2)
    ax1.plot(bench_norm, label="Benchmark (S&P 500)", ls="--", alpha=0.5)
    ax1.set_yscale("log")
    ax1.set_title("Growth of $1 (Log Scale)", loc="left")
    ax1.legend(loc="upper left")
    ax1.grid(alpha=0.3)

    # 2. Drawdown
    ax2 = fig.add_subplot(gs[1], sharex=ax1)
    ax2.fill_between(dd_strat.index, dd_strat, 0, color="red", alpha=0.3, label="Strategy DD")
    ax2.plot(dd_bench, color="black", lw=0.8, ls="--", alpha=0.4, label="Bench DD")
    ax2.set_title("Drawdown %", loc="left")
    ax2.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax2.grid(alpha=0.3)

    # 3. Annual Returns (Full years + current year)
    ax3 = fig.add_subplot(gs[2])
    if not strat_ann.empty:
        years = strat_ann.index.year
        vals = strat_ann.values
        colors = ['#1f77b4' if v > 0 else '#d62728' for v in vals]  # Blue for pos, Red for neg

        ax3.bar(years, vals, color=colors, alpha=0.7, edgecolor='black', linewidth=0.5)

        # Force the axis to show every year explicitly
        ax3.set_xticks(years)
        ax3.tick_params(axis='x', rotation=45, labelsize=9)

    ax3.set_title("Annual Returns % (Full Years + Current Year)", loc="left")
    ax3.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax3.grid(axis='y', alpha=0.3)

    # 4. Asset Allocation
    ax4 = fig.add_subplot(gs[3], sharex=ax1)
    # PLOT-01 (Oct 17, 2026): stock pickers pass 900-3,150 columns, most of
    # them never held. Stacking (and a legend entry for) every column made a
    # single dashboard take minutes and GBs at dpi=300 (the 28-min plotting
    # stall in the Oct-17 run). Columns that are never non-zero add zero-height
    # bands, so dropping them leaves the stacked areas unchanged; the legend
    # is capped to the largest last-row holdings. Results are not affected.
    _held = weights.fillna(0).ne(0).any(axis=0).to_numpy()
    if _held.sum() < len(weights.columns):
        weights = weights.iloc[:, np.flatnonzero(_held)] if _held.any() else weights.iloc[:, :1]
    w_plot = (weights * 100).fillna(0)

    # Use positional .iloc to handle potential duplicate column name bugs
    last_alloc = weights.iloc[-1]
    _LEGEND_MAX = 30
    _show = set(np.argsort(-last_alloc.fillna(0).abs().to_numpy(), kind="stable")[:_LEGEND_MAX])
    legend_labels = []
    for i, col in enumerate(weights.columns):
        val = last_alloc.iloc[i] * 100
        legend_labels.append(f"{col}: {val:.1f}%" if i in _show else "_nolegend_")

    ax4.stackplot(w_plot.index, w_plot.T, labels=legend_labels, alpha=0.8)
    # Don't hard-cap at 100: leveraged strategies (e.g. 122% GSPC) would be
    # visually clipped while the legend shows the true value. Scale to data.
    _ymax = float(np.nanmax(w_plot.values)) if w_plot.size else 100.0
    ax4.set_ylim(0, max(100.0, _ymax * 1.05))
    ax4.set_title("Asset Allocation % (Legend shows last trade)", loc="left")
    ax4.legend(loc="center left", bbox_to_anchor=(1, 0.5), fontsize=7)
    ax4.grid(alpha=0.2)

    plt.tight_layout(rect=[0, 0, 1, 0.96])

    # Save the plot to <repo>/data/plots (#32: was hardcoded './data/plots',
    # which resolves against CWD instead of the repo root).
    _repo_root = os.path.dirname(os.path.abspath(__file__))
    _plot_dir = os.path.join(_repo_root, "data", "plots")
    os.makedirs(_plot_dir, exist_ok=True)
    safe_title = (
        title.replace(' ', '_').replace('/', '_').replace('\\', '_').replace(':', '_').replace('?', '_') + '.png'
    )
    save_path = os.path.join(_plot_dir, safe_title)
    fig.savefig(save_path, bbox_inches='tight', dpi=300)

    # Don't block headless environments (#32: plt.show() hangs CI).
    if os.environ.get("DISPLAY") or sys.platform == "darwin":
        plt.show()
    else:
        plt.close(fig)


def compute_stats(equity, final_weights=None):
    """
    Compute CAGR, Volatility, Sharpe, Max Drawdown from an equity curve.
    Also stores equity, Start, End, and final allocation weights.

    Thin delegate to the canonical implementation taa_common.metrics.perf_stats
    (proposal #34 — one definition library-wide). Return contract unchanged.
    """
    from taa_common.metrics import perf_stats

    return perf_stats(equity, final_weights)


def compute_stats2(equity):
    """
    Compute CAGR, Volatility, Sharpe, Max Drawdown from an equity curve.

    Thin delegate to the canonical implementation taa_common.metrics.perf_stats
    (proposal #34). Return contract preserved exactly, including the
    years<=0 quirk (no "End" key) and the absence of "equity"/"final_weights".
    """
    from taa_common.metrics import perf_stats

    if isinstance(equity, pd.DataFrame):
        equity = equity.iloc[:, 0]

    if equity.empty or len(equity) < 2:
        return {"Start": None, "End": None, "CAGR": np.nan, "Vol": np.nan, "Sharpe": np.nan, "MaxDD": np.nan}

    start_date = equity.index[0]
    if hasattr(start_date, "date"):
        start_date = start_date.date()

    years = (equity.index[-1] - equity.index[0]).days / 365.25
    if years <= 0:
        return {"Start": start_date, "CAGR": 0, "Vol": 0, "Sharpe": 0, "MaxDD": 0}

    s = perf_stats(equity)
    return {
        "Start": s["Start"],
        "End": s["End"],
        "CAGR": s["CAGR"],
        "Vol": s["Vol"],
        "Sharpe": s["Sharpe"],
        "MaxDD": s["MaxDD"],
    }
