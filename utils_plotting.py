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

    Meta-strategies (libmeta, aggregators, selectors) split each month's
    return geometrically across that month's trading days, producing daily
    returns that are constant within each month.  Naively annualizing those
    with sqrt(252) understates true vol ~4.6x and inflates Sharpe ~4.6x.

    Detection: if >90% of calendar months have near-zero within-month
    return variance, the series is day-split -> resample to month-end and
    annualize with sqrt(12).  Otherwise use native frequency with sqrt(252)
    for daily or sqrt(12) for monthly input.

    Returns (vol, sharpe).  CAGR/MaxDD callers are unaffected.
    """
    if isinstance(equity, pd.DataFrame):
        equity = equity.iloc[:, 0]
    eq = pd.Series(equity).dropna()
    if len(eq) < 2:
        return np.nan, np.nan

    rets = eq.pct_change().dropna()
    if len(rets) < 2:
        return 0.0, 0.0

    # Detect day-split: daily index but constant returns within months
    use_monthly = False
    try:
        inferred = pd.infer_freq(eq.index)
        is_daily_like = inferred is not None and inferred in (
            "D",
            "B",
            "C",
            "h",
            "H",
        )
    except Exception:
        is_daily_like = False
    # Fallback: median day-gap <= 4 days suggests daily-ish data
    if not is_daily_like and len(eq) > 10:
        try:
            gaps = pd.Series(eq.index).diff().dt.total_seconds().dropna() / 86400.0
            is_daily_like = bool((gaps.median() <= 4.0) and (len(eq) > 60))
        except Exception:
            pass

    if is_daily_like:
        try:
            grp = rets.groupby(rets.index.to_period("M"))
            n_months = grp.ngroups
            if n_months >= 6:
                zero_var = sum(1 for _, g in grp if len(g) > 2 and g.std() < 1e-10)
                if zero_var / n_months > 0.90:
                    use_monthly = True
        except Exception:
            pass

    # Fallback detection: compare daily-annualized vol vs monthly-annualized
    # vol.  For a true daily series both estimate the same quantity (ratio
    # ~1.0).  Day-split/smoothed series show daily vol << monthly vol.
    if not use_monthly and is_daily_like:
        try:
            m = eq.resample("ME").last().dropna()
            if len(m) >= 12:
                mrets = m.pct_change().dropna()
                vol_d = rets.std() * np.sqrt(252)
                vol_m = mrets.std() * np.sqrt(12)
                if vol_m > 0 and vol_d / vol_m < 0.5:
                    use_monthly = True
        except Exception:
            pass

    if use_monthly:
        m = eq.resample("ME").last().dropna()
        mrets = m.pct_change().dropna()
        if len(mrets) < 2:
            return 0.0, 0.0
        vol = mrets.std() * np.sqrt(12)
    elif is_daily_like:
        vol = rets.std() * np.sqrt(252)
    else:
        # Monthly or coarser native frequency
        vol = rets.std() * np.sqrt(12)

    sharpe = (cagr / vol) if vol and vol != 0 else 0
    return vol, sharpe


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
    w_plot = (weights * 100).fillna(0)

    # Use positional .iloc to handle potential duplicate column name bugs
    last_alloc = weights.iloc[-1]
    legend_labels = []
    for i, col in enumerate(weights.columns):
        val = last_alloc.iloc[i] * 100
        legend_labels.append(f"{col}: {val:.1f}%")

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
    """
    if isinstance(equity, pd.DataFrame):
        equity = equity.iloc[:, 0]

    if equity.empty or len(equity) < 2:
        return {
            "Start": None,
            "End": None,
            "CAGR": np.nan,
            "Vol": np.nan,
            "Sharpe": np.nan,
            "MaxDD": np.nan,
            "equity": None,
            "final_weights": final_weights,
        }

    start_date = equity.index[0]
    if hasattr(start_date, 'date'):
        start_date = start_date.date()

    end_date = equity.index[-1]
    if hasattr(end_date, 'date'):
        end_date = end_date.date()

    years = (equity.index[-1] - equity.index[0]).days / 365.25
    if years <= 0:
        return {
            "Start": start_date,
            "End": end_date,
            "CAGR": 0,
            "Vol": 0,
            "Sharpe": 0,
            "MaxDD": 0,
            "equity": equity.copy(),
            "final_weights": final_weights,
        }

    # CAGR
    cagr = (equity.iloc[-1] / equity.iloc[0]) ** (1 / years) - 1

    # Volatility + Sharpe (day-split aware: see annualized_vol_and_sharpe)
    vol, sharpe = annualized_vol_and_sharpe(equity, cagr)

    # Max Drawdown
    max_dd = (equity / equity.cummax() - 1).min()

    return {
        "Start": start_date,
        "End": end_date,
        "CAGR": cagr,
        "Vol": vol,
        "Sharpe": sharpe,
        "MaxDD": max_dd,
        "equity": equity.copy(),
        "final_weights": final_weights,
    }


def compute_stats2(equity):
    """
    Compute CAGR, Volatility, Sharpe, Max Drawdown from an equity curve.
    """
    if isinstance(equity, pd.DataFrame):
        equity = equity.iloc[:, 0]

    if equity.empty or len(equity) < 2:
        return {"Start": None, "End": None, "CAGR": np.nan, "Vol": np.nan, "Sharpe": np.nan, "MaxDD": np.nan}

    start_date = equity.index[0]
    if hasattr(start_date, 'date'):
        start_date = start_date.date()
    end_date = equity.index[-1]
    if hasattr(end_date, 'date'):
        end_date = end_date.date()

    years = (equity.index[-1] - equity.index[0]).days / 365.25
    if years <= 0:
        return {"Start": start_date, "CAGR": 0, "Vol": 0, "Sharpe": 0, "MaxDD": 0}

    cagr = (equity.iloc[-1] / equity.iloc[0]) ** (1 / years) - 1
    vol, sharpe = annualized_vol_and_sharpe(equity, cagr)
    max_dd = (equity / equity.cummax() - 1).min()

    return {"Start": start_date, "End": end_date, "CAGR": cagr, "Vol": vol, "Sharpe": sharpe, "MaxDD": max_dd}
