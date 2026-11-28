"""Performance-statistics helpers shared by strategy files (proposed_tickets row 80, copy-paste dedupe).

Each function is a verbatim copy of a body that was byte-identical (same AST) in 3+
strategy files; strategies import it under the original name.
"""

import numpy as np
import pandas as pd


def _metrics(equity):
    rets = equity.pct_change().dropna()
    years = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = (equity.iloc[-1] / equity.iloc[0]) ** (1 / years) - 1 if years > 0 else 0.0
    sharpe = rets.mean() / rets.std() * np.sqrt(252) if rets.std() > 0 else 0.0
    maxdd = (equity / equity.cummax() - 1).min()
    return cagr, sharpe, maxdd, years


def monthly_stats(equity):
    eq = equity.dropna()
    years = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (1 / years) - 1
    mrets = eq.pct_change().dropna()
    vol = mrets.std() * np.sqrt(12)
    sharpe = (mrets.mean() * 12 / vol) if vol > 0 else 0.0
    maxdd = (eq / eq.cummax() - 1).min()
    return {
        "Start": eq.index[0].date(),
        "End": eq.index[-1].date(),
        "CAGR": cagr,
        "Vol": vol,
        "Sharpe": sharpe,
        "MaxDD": maxdd,
    }


def compute_perf_summary(equity: pd.Series, daily_rets: pd.Series):
    years = (equity.index[-1] - equity.index[0]).days / 365.25
    if years <= 0:
        return np.nan, np.nan, np.nan, np.nan
    cagr = (equity.iloc[-1] / equity.iloc[0]) ** (1 / years) - 1
    vol = daily_rets.std() * np.sqrt(252)
    max_dd = (equity / equity.cummax() - 1).min()
    sharpe = cagr / vol if vol > 0 else np.nan
    return cagr, max_dd, vol, sharpe


def monthly_stats_v2(equity):
    eq = equity.dropna()
    if len(eq) < 2:
        return {"Start": None, "End": None, "CAGR": np.nan, "Vol": np.nan, "Sharpe": np.nan, "MaxDD": np.nan}
    years = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (1 / years) - 1
    mrets = eq.pct_change().dropna()
    vol = mrets.std() * np.sqrt(12)
    sharpe = (mrets.mean() * 12 / vol) if vol > 0 else 0.0
    maxdd = (eq / eq.cummax() - 1).min()
    return {
        "Start": eq.index[0].date(),
        "End": eq.index[-1].date(),
        "CAGR": cagr,
        "Vol": vol,
        "Sharpe": sharpe,
        "MaxDD": maxdd,
    }


def _stats_from_weights(B, X):
    from utils_plotting import compute_stats

    raw = (B.shift(1) * (X - 1)).sum(axis=1, min_count=1)
    first = B[B.abs().sum(axis=1) > 1e-12].index[0]
    rets = raw.loc[first:].dropna()
    eq = (1 + rets).cumprod()
    return compute_stats(eq), eq, rets


def monthly_stats_v3(equity):
    eq = equity.dropna()
    if len(eq) < 2:
        return {
            "Start": None,
            "End": None,
            "CAGR": np.nan,
            "Vol": np.nan,
            "Sharpe": np.nan,
            "MaxDD": np.nan,
            "equity": None,
            "final_weights": None,
        }
    years = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (1 / years) - 1
    mrets = eq.pct_change().dropna()
    vol = mrets.std() * np.sqrt(12)
    sharpe = (mrets.mean() * 12 / vol) if vol > 0 else 0.0
    maxdd = (eq / eq.cummax() - 1).min()
    return {
        "Start": eq.index[0].date(),
        "End": eq.index[-1].date(),
        "CAGR": cagr,
        "Vol": vol,
        "Sharpe": sharpe,
        "MaxDD": maxdd,
        "equity": eq.copy(),
        "final_weights": None,
    }


def drawdown_episodes(equity: pd.Series, top: int = 3):
    """Worst drawdown episodes as (peak, trough, recovery_or_None, depth) (FX-RF1).

    Each episode is masked out from peak to recovery (or series end) before the
    next one is searched.
    """
    eq = equity.dropna()
    peak = eq.expanding().max()
    dd = eq / peak - 1.0
    episodes = []
    work = dd.copy()
    for _ in range(top):
        if work.empty or work.min() >= -1e-9:
            break
        t_trough = work.idxmin()
        depth = float(work.loc[t_trough])
        prev = eq.loc[:t_trough]
        t_peak = prev[prev == prev.max()].index[-1]
        rec = eq.loc[t_trough:]
        rec_idx = rec[rec >= eq.loc[t_peak]].first_valid_index()
        episodes.append((t_peak, t_trough, rec_idx, depth))
        lo = t_peak
        hi = rec_idx if rec_idx is not None else eq.index[-1]
        work = work.drop(work.loc[lo:hi].index)
    return episodes


def qp_sharpe(rets):
    """Quantpedia-style Sharpe: mean(daily)/std(daily)*sqrt(252), 0% RF (FX-RF1)."""
    rets = rets.dropna()
    if len(rets) < 2 or rets.std() == 0:
        return np.nan
    return float(rets.mean() / rets.std() * np.sqrt(252))


# FX-RF3 byte-identical copy from strategy_absorption.py, strategy_bulla_ms.py (variant 9abae2533a; see docs/STATS_VARIANTS.md)
def stats_9abae25(res):
    # Standalone: lag explicitly (no runner shift).
    eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()
    rets = eq.pct_change().dropna()
    n = len(rets)
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (252.0 / n) - 1 if n > 0 else np.nan
    sharpe = (rets.mean() / rets.std() * np.sqrt(252)) if rets.std() > 0 else np.nan
    dd = (eq / eq.cummax() - 1).min()
    return cagr, sharpe, dd, eq.index[0].date(), eq.index[-1].date()


# FX-RF3 byte-identical copy from strategy_anomalyhedge.py, strategy_rangevoltiming.py (variant 641477132b; see docs/STATS_VARIANTS.md)
def stats_from_weights_6414771(B, X):
    from utils_plotting import compute_stats

    raw = (B.shift(1) * (X - 1)).sum(axis=1, min_count=1)
    first = B[B.sum(axis=1).abs() > 1e-12].index[0]
    rets = raw.loc[first:].dropna()
    eq = (1 + rets).cumprod()
    return compute_stats(eq), eq, rets


# FX-RF3 byte-identical copy from strategy_bhansali_rptrend.py, strategy_downsideriskparity.py (variant 008d8bab76; see docs/STATS_VARIANTS.md)
def drawdown_episodes_top_n(equity: pd.Series, n: int = 3):
    """Return the n worst peak-to-trough episodes (peak, trough, depth)."""
    roll_max = equity.cummax()
    dd = equity / roll_max - 1.0
    episodes = []
    dd_work = dd.copy()
    for _ in range(n):
        trough = dd_work.idxmin()
        depth = dd_work.loc[trough]
        if depth >= -1e-9:
            break
        peak = equity.loc[:trough].idxmax()
        episodes.append((peak, trough, depth))
        dd_work.loc[peak:trough] = 0.0  # mask to find the next episode
    return episodes


# FX-RF3 byte-identical copy from strategy_cpiaccel.py, strategy_jpmduration.py (variant c4de8393b4; see docs/STATS_VARIANTS.md)
def stats_from_weights_c4de839(B, X):
    from utils_plotting import compute_stats

    active = B.sum(axis=1) > 1e-12
    first = active[active].index[0]
    # Runner convention: B is decision-aligned; shift(1) for next-day
    # execution (same-day would be a 1-day lookahead).
    raw = (B.shift(1) * (X - 1)).sum(axis=1, min_count=1)
    rets = raw.loc[first:].dropna()
    eq = (1 + rets).cumprod()
    s = compute_stats(eq)
    return s, eq, rets


# FX-RF3 byte-identical copy from strategy_creditime.py, strategy_volofvol.py (variant 550c74a47f; see docs/STATS_VARIANTS.md)
def stats_550c74a(rets: pd.Series):
    equity = (1 + rets).cumprod()
    yrs = (rets.index[-1] - rets.index[0]).days / 365.25
    cagr = equity.iloc[-1] ** (1 / yrs) - 1
    sharpe = rets.mean() / rets.std() * np.sqrt(252) if rets.std() > 0 else np.nan
    maxdd = (equity / equity.cummax() - 1).min()
    return cagr, sharpe, maxdd


# FX-RF3 byte-identical copy from strategy_cutlerrsi.py, strategy_sacems.py (variant 95661dfd59; see docs/STATS_VARIANTS.md)
def stats_95661df(eq: pd.Series):
    from utils_plotting import compute_stats

    return compute_stats(eq)


# FX-RF3 byte-identical copy from strategy_feargreed.py, strategy_soxlsoxspair.py (variant d0205d639c; see docs/STATS_VARIANTS.md)
def stats_d0205d6(equity):
    rets = equity.pct_change(fill_method=None).dropna()
    n = len(rets)
    yrs = n / 252.0
    cagr = float(equity.iloc[-1] / equity.iloc[0]) ** (1.0 / yrs) - 1.0
    sharpe = float(rets.mean() / rets.std() * np.sqrt(252.0)) if rets.std() > 0 else 0.0
    roll_max = equity.cummax()
    dd = float((equity / roll_max - 1.0).min())
    return cagr, sharpe, dd, n


# FX-RF3 byte-identical copy from strategy_nr7.py, strategy_tdseq.py (variant 2e707b8076; see docs/STATS_VARIANTS.md)
def stats_2e707b8(equity):
    rets = equity.pct_change(fill_method=None).dropna()
    n = len(rets)
    yrs = n / 252.0
    cagr = (equity.iloc[-1] / equity.iloc[0]) ** (1.0 / yrs) - 1.0
    sharpe = rets.mean() / rets.std() * np.sqrt(252.0) if rets.std() > 0 else np.nan
    dd = (equity / equity.cummax() - 1.0).min()
    return {"CAGR": cagr, "Sharpe": sharpe, "MaxDD": dd}


# FX-RF3 byte-identical copy from strategy_tutor_student.py, strategy_tutor_student_keller.py (variant d961f46506; see docs/STATS_VARIANTS.md)
def metrics_d961f46(equity: pd.Series):
    eq = equity.dropna()
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] ** (1 / yrs) - 1) if yrs > 0 else 0.0
    r = eq.pct_change().dropna()
    vol = float(r.std() * np.sqrt(252))
    sharpe = cagr / vol if vol > 0 else 0.0
    mdd = float((eq / eq.cummax() - 1).min())
    return cagr, sharpe, mdd
