"""Performance-statistics helpers shared by strategy files (proposed_tickets row 80, copy-paste dedupe).

Each function is a verbatim copy of a body that was byte-identical (same AST) in 3+
strategy files; strategies import it under the original name.

CANONICAL DEFINITIONS (proposal #34, implemented Nov 2026 — issue #34):

One definition of CAGR / Sharpe / max drawdown is used library-wide, so numbers
are comparable across strategies, the runner, and the site data. The canonical
definitions are the runner's (utils_plotting.compute_stats), adopted verbatim:

- CAGR: geometric, (E_last / E_first) ** (1 / Y) - 1 with Y = calendar days
  between the first and last equity observation / 365.25. NOT bar-count years
  (n/252, n/12) and NOT arithmetic mean return x 252.
- Vol: standard deviation (ddof=1) of simple returns at the equity series'
  native frequency, annualised with sqrt(252) for daily-like series,
  sqrt(52) for weekly-like series, and sqrt(12) for monthly-like series.
  Meta-strategies that split a monthly return geometrically across the
  month's trading days are detected (day-split detection in
  annualized_vol_and_sharpe) and annualised monthly; annualising them
  daily would understate vol ~4.6x and inflate Sharpe ~4.6x. A weekly
  series annualised monthly instead understates vol ~2.08x (sqrt(52) /
  sqrt(12)) and inflates Sharpe by the same factor — weekly detection in
  annualized_vol_and_sharpe (infer_freq "W*" plus a ~7-day median-gap
  fallback) closes that gap.
- Sharpe: CAGR / Vol, risk-free rate 0%. NOT mean/std annualised (the
  textbook excess-return Sharpe) — the two differ by ~Vol/2 for volatile
  series. Paper replications that deliberately report an excess-return or
  paper-convention Sharpe keep their own labelled helper (see below) and say
  so; they are not library stats.
- MaxDD: min(E / running_max(E) - 1) on the NATIVE-frequency equity series.
  Month-end-sampled MaxDD understates intra-month troughs and is not used.

perf_stats() below is the single implementation. utils_plotting.compute_stats,
compute_stats2 and annualized_vol_and_sharpe delegate to it, as do the shared
helpers in this module; strategy-local stats functions call it too. Any function
that still computes its own variant is either a labelled paper-convention
helper (RF-adjusted / paper Sharpe, kept for paper validation) or an optimizer
internal (not a reported stat) — see docs/STATS_VARIANTS.md.
"""

import numpy as np
import pandas as pd


def annualized_vol_and_sharpe(equity, cagr):
    """
    Canonical annualised volatility and Sharpe (proposal #34).

    Compute annualized volatility and Sharpe, robust to geometric day-split
    monthly returns.

    Meta-strategies (libmeta, aggregators, selectors) split each month's
    return geometrically across that month's trading days, producing daily
    returns that are constant within each month.  Naively annualizing those
    with sqrt(252) understates true vol ~4.6x and inflates Sharpe ~4.6x.

    Detection: if >90% of calendar months have near-zero within-month
    return variance, the series is day-split -> resample to month-end and
    annualize with sqrt(12).  Weekly series are detected separately
    (infer_freq "W*" — e.g. "W-FRI" — or a median index gap of ~7 days)
    and annualize with sqrt(52); annualizing them with sqrt(12) would
    understate vol ~2.08x and inflate Sharpe ~2.08x.  Otherwise use native
    frequency with sqrt(252) for daily or sqrt(12) for monthly input.

    The day-split and median-gap fallbacks cannot misclassify a weekly
    series as daily: weekly gaps are ~7 days, above the <=4-day daily
    median-gap threshold, and the day-split checks only run on
    daily-like series.

    Sharpe is CAGR / Vol with a 0% risk-free rate (the canonical library
    definition), NOT mean/std annualised. Returns (vol, sharpe).
    CAGR/MaxDD callers are unaffected.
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
    is_weekly_like = False
    try:
        inferred = pd.infer_freq(eq.index)
        is_daily_like = inferred is not None and inferred in (
            "D",
            "B",
            "C",
            "h",
            "H",
        )
        # Weekly: infer_freq reports "W", "W-SUN", "W-FRI", ... for a
        # regular weekly index (any anchor day).
        is_weekly_like = inferred is not None and inferred.startswith("W")
    except Exception:
        is_daily_like = False
    # Fallback: median day-gap <= 4 days suggests daily-ish data; a median
    # gap of ~7 days suggests weekly data (infer_freq returns None when a
    # week is missing, e.g. holiday-shortened panels). The two bands are
    # disjoint, so neither fallback can misclassify the other frequency.
    if (not is_daily_like and not is_weekly_like) and len(eq) > 10:
        try:
            gaps = pd.Series(eq.index).diff().dt.total_seconds().dropna() / 86400.0
            median_gap = gaps.median()
            is_daily_like = bool((median_gap <= 4.0) and (len(eq) > 60))
            is_weekly_like = bool(5.0 <= median_gap <= 9.0)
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
    elif is_weekly_like:
        vol = rets.std() * np.sqrt(52)
    else:
        # Monthly or coarser native frequency
        vol = rets.std() * np.sqrt(12)

    sharpe = (cagr / vol) if vol and vol != 0 else 0
    return vol, sharpe


def perf_stats(equity, final_weights=None):
    """Canonical library performance statistics (proposal #34).

    The single implementation of CAGR / Vol / Sharpe / MaxDD used
    library-wide (runner, site data, strategy standalone validation).
    Definitions (see module docstring): CAGR geometric on calendar years
    (days/365.25); Vol day-split-aware, sqrt(252) daily / sqrt(52) weekly /
    sqrt(12) monthly; Sharpe = CAGR / Vol, risk-free 0%; MaxDD on the
    native-frequency equity.

    Return contract mirrors utils_plotting.compute_stats (the function this
    replaces as the implementation): Start/End dates, CAGR, Vol, Sharpe,
    MaxDD, the equity copy, and final_weights.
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
    if hasattr(start_date, "date"):
        start_date = start_date.date()

    end_date = equity.index[-1]
    if hasattr(end_date, "date"):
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

    # CAGR (canonical: geometric, calendar years)
    cagr = (equity.iloc[-1] / equity.iloc[0]) ** (1 / years) - 1

    # Volatility + Sharpe (canonical: day-split aware, Sharpe = CAGR / Vol)
    vol, sharpe = annualized_vol_and_sharpe(equity, cagr)

    # Max Drawdown (canonical: native-frequency equity, running peak)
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


def _metrics(equity):
    # Canonical (#34): was mean/std*sqrt(252) Sharpe; now CAGR/Vol.
    s = perf_stats(equity)
    years = (equity.index[-1] - equity.index[0]).days / 365.25
    return s["CAGR"], s["Sharpe"], s["MaxDD"], years


def monthly_stats(equity):
    # Canonical (#34): was monthly mean/std Sharpe; now CAGR/Vol on the
    # equity as given (native frequency). Callers pass monthly equity.
    eq = equity.dropna()
    s = perf_stats(eq)
    return {
        "Start": s["Start"],
        "End": s["End"],
        "CAGR": s["CAGR"],
        "Vol": s["Vol"],
        "Sharpe": s["Sharpe"],
        "MaxDD": s["MaxDD"],
    }


def compute_perf_summary(equity: pd.Series, daily_rets: pd.Series):
    # Canonical (#34): Sharpe was already CAGR/Vol; vol is now taken from
    # the equity curve itself (identical to daily_rets for daily equity).
    # Return order preserved: (cagr, max_dd, vol, sharpe).
    years = (equity.index[-1] - equity.index[0]).days / 365.25
    if years <= 0:
        return np.nan, np.nan, np.nan, np.nan
    s = perf_stats(equity)
    return s["CAGR"], s["MaxDD"], s["Vol"], s["Sharpe"]


def monthly_stats_v2(equity):
    # Canonical (#34): see monthly_stats. Keys preserved.
    eq = equity.dropna()
    if len(eq) < 2:
        return {"Start": None, "End": None, "CAGR": np.nan, "Vol": np.nan, "Sharpe": np.nan, "MaxDD": np.nan}
    s = perf_stats(eq)
    return {
        "Start": s["Start"],
        "End": s["End"],
        "CAGR": s["CAGR"],
        "Vol": s["Vol"],
        "Sharpe": s["Sharpe"],
        "MaxDD": s["MaxDD"],
    }


def _stats_from_weights(B, X):
    raw = (B.shift(1) * (X - 1)).sum(axis=1, min_count=1)
    first = B[B.abs().sum(axis=1) > 1e-12].index[0]
    rets = raw.loc[first:].dropna()
    eq = (1 + rets).cumprod()
    return perf_stats(eq), eq, rets


def monthly_stats_v3(equity):
    # Canonical (#34): see monthly_stats. Keys preserved.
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
    s = perf_stats(eq)
    return {
        "Start": s["Start"],
        "End": s["End"],
        "CAGR": s["CAGR"],
        "Vol": s["Vol"],
        "Sharpe": s["Sharpe"],
        "MaxDD": s["MaxDD"],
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
    """Quantpedia-style Sharpe: mean(daily)/std(daily)*sqrt(252), 0% RF (FX-RF1).

    PAPER-CONVENTION helper, NOT the canonical library Sharpe (which is
    CAGR/Vol — see perf_stats). Kept so Quantpedia paper replications can
    report the paper's own Sharpe; do not use it for library reporting.
    """
    rets = rets.dropna()
    if len(rets) < 2 or rets.std() == 0:
        return np.nan
    return float(rets.mean() / rets.std() * np.sqrt(252))


# FX-RF3 byte-identical copy from strategy_absorption.py, strategy_bulla_ms.py (variant 9abae2533a; see docs/STATS_VARIANTS.md)
# Canonical (#34): CAGR now calendar years (was bar-count 252/n); Sharpe now
# CAGR/Vol (was mean/std*sqrt(252)). Equity construction unchanged.
def stats_9abae25(res):
    # Standalone: lag explicitly (no runner shift).
    eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()
    s = perf_stats(eq)
    return s["CAGR"], s["Sharpe"], s["MaxDD"], eq.index[0].date(), eq.index[-1].date()


# FX-RF3 byte-identical copy from strategy_anomalyhedge.py, strategy_rangevoltiming.py (variant 641477132b; see docs/STATS_VARIANTS.md)
def stats_from_weights_6414771(B, X):
    raw = (B.shift(1) * (X - 1)).sum(axis=1, min_count=1)
    first = B[B.sum(axis=1).abs() > 1e-12].index[0]
    rets = raw.loc[first:].dropna()
    eq = (1 + rets).cumprod()
    return perf_stats(eq), eq, rets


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
    active = B.sum(axis=1) > 1e-12
    first = active[active].index[0]
    # Runner convention: B is decision-aligned; shift(1) for next-day
    # execution (same-day would be a 1-day lookahead).
    raw = (B.shift(1) * (X - 1)).sum(axis=1, min_count=1)
    rets = raw.loc[first:].dropna()
    eq = (1 + rets).cumprod()
    s = perf_stats(eq)
    return s, eq, rets


# FX-RF3 byte-identical copy from strategy_creditime.py, strategy_volofvol.py (variant 550c74a47f; see docs/STATS_VARIANTS.md)
# Canonical (#34): Sharpe now CAGR/Vol (was mean/std*sqrt(252)); CAGR
# unchanged (already calendar years).
def stats_550c74a(rets: pd.Series):
    equity = (1 + rets).cumprod()
    s = perf_stats(equity)
    return s["CAGR"], s["Sharpe"], s["MaxDD"]


# FX-RF3 byte-identical copy from strategy_cutlerrsi.py, strategy_sacems.py (variant 95661dfd59; see docs/STATS_VARIANTS.md)
def stats_95661df(eq: pd.Series):
    return perf_stats(eq)


# FX-RF3 byte-identical copy from strategy_feargreed.py, strategy_soxlsoxspair.py (variant d0205d639c; see docs/STATS_VARIANTS.md)
# Canonical (#34): CAGR now calendar years (was bar-count n/252); Sharpe
# now CAGR/Vol (was mean/std*sqrt(252)).
def stats_d0205d6(equity):
    rets = equity.pct_change(fill_method=None).dropna()
    n = len(rets)
    s = perf_stats(equity)
    return s["CAGR"], s["Sharpe"], s["MaxDD"], n


# FX-RF3 byte-identical copy from strategy_nr7.py, strategy_tdseq.py (variant 2e707b8076; see docs/STATS_VARIANTS.md)
# Canonical (#34): CAGR now calendar years (was bar-count n/252); Sharpe
# now CAGR/Vol (was mean/std*sqrt(252)).
def stats_2e707b8(equity):
    s = perf_stats(equity)
    return {"CAGR": s["CAGR"], "Sharpe": s["Sharpe"], "MaxDD": s["MaxDD"]}


# FX-RF3 byte-identical copy from strategy_tutor_student.py, strategy_tutor_student_keller.py (variant d961f46506; see docs/STATS_VARIANTS.md)
# Canonical (#34): was already CAGR/Vol, but CAGR used E_last alone (correct
# only for equity starting at 1.0); now E_last/E_first via perf_stats.
def metrics_d961f46(equity: pd.Series):
    eq = equity.dropna()
    s = perf_stats(eq)
    return s["CAGR"], s["Sharpe"], s["MaxDD"]


# Dedupe #30 (2026-11-14): append to taa_common/metrics.py
# Verbatim moves of byte-identical helpers. Provenance comments only; bodies
# are unchanged from the strategy files listed.


# Byte-identical copy from strategy_eomspread.py, strategy_eomtreas.py,
# strategy_preelection.py, strategy_preholcomm.py, strategy_prerefund.py.
def _fmt(st):
    return (
        f"CAGR {st['cagr'] * 100:6.2f}%  ann.mean {st['ann_mean'] * 100:6.2f}%  "
        f"vol {st['vol'] * 100:5.2f}%  Sharpe {st['sharpe']:5.3f}  "
        f"MaxDD {st['maxdd'] * 100:6.2f}%  Calmar {st['calmar']:5.2f}"
    )


# Byte-identical copy from strategy_eomspread.py, strategy_eomtreas.py,
# strategy_preelection.py, strategy_preholcomm.py, strategy_prerefund.py.
# Daily-return stats. Canonical (#34): CAGR calendar years, Sharpe =
# CAGR/Vol via perf_stats (was bar-count n/252, Sharpe = ann_mean/vol).
def stats_daily_252(rets):
    r = pd.Series(rets).dropna()
    if len(r) == 0:
        return {
            "n": 0,
            "cagr": np.nan,
            "ann_mean": np.nan,
            "vol": np.nan,
            "sharpe": np.nan,
            "maxdd": np.nan,
            "calmar": np.nan,
        }
    eq = (1 + r).cumprod()
    # Canonical definitions, proposal #34
    s = perf_stats(eq)
    cagr = s["CAGR"]
    ann_mean = r.mean() * 252
    vol = s["Vol"]
    sharpe = s["Sharpe"]
    maxdd = s["MaxDD"]
    calmar = cagr / abs(maxdd) if maxdd < 0 else np.nan
    return {
        "n": int(len(r)),
        "cagr": cagr,
        "ann_mean": ann_mean,
        "vol": vol,
        "sharpe": sharpe,
        "maxdd": maxdd,
        "calmar": calmar,
    }


# Byte-identical copy from strategy_prometheustrend.py, strategy_robustmarkowitz.py.
def stats_monthly_excess(port_ret, rf_monthly):
    """CAGR / ann vol / Sharpe (excess over monthly BIL) / MaxDD / Calmar.

    PAPER-CONVENTION (proposal #34): Sharpe is excess over monthly BIL
    and CAGR is bar-count (12/n), NOT the library canonical definitions
    (CAGR geometric on calendar years, Sharpe = CAGR/Vol, RF 0 — see
    taa_common.metrics.perf_stats). Kept deliberately: it replicates the
    paper's reported figures.
    """
    n = len(port_ret)
    eq = (1.0 + port_ret).cumprod()
    cagr = float(eq.iloc[-1] ** (12.0 / n) - 1.0)
    rf = rf_monthly.reindex(port_ret.index)
    exc = port_ret - rf
    vol = float(port_ret.std() * np.sqrt(12.0))
    sharpe = float(exc.mean() / exc.std() * np.sqrt(12.0)) if exc.std() > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    calmar = cagr / abs(maxdd) if maxdd < 0 else float("nan")
    return {
        "n": n,
        "cagr": cagr,
        "vol": vol,
        "sharpe": sharpe,
        "maxdd": maxdd,
        "calmar": calmar,
        "total": float(eq.iloc[-1] - 1.0),
        "final": float(eq.iloc[-1]),
    }


# Byte-identical copy from strategy_stackedtrend.py, strategy_trinitypub.py
# (bodies canonicalised #34: CAGR/Sharpe/MaxDD via perf_stats).
def stats_monthly_dd(rets):
    r = pd.Series(rets).dropna()
    if len(r) == 0:
        return {"n": 0, "cagr": np.nan, "sharpe": np.nan, "maxdd": np.nan}
    eq = (1 + r).cumprod()
    # Canonical definitions, proposal #34
    s = perf_stats(eq)
    cagr = s["CAGR"]
    sharpe = s["Sharpe"]
    maxdd = s["MaxDD"]
    dd = eq / eq.cummax() - 1
    trough = dd.idxmin()
    peak = eq.loc[:trough].idxmax()
    rec = eq.loc[trough:]
    rec = rec[rec >= eq.loc[peak]]
    rec_date = rec.index[0] if len(rec) else pd.NaT
    return {
        "n": int(len(r)),
        "cagr": cagr,
        "sharpe": sharpe,
        "maxdd": maxdd,
        "final_equity": float(eq.iloc[-1]),
        "dd_peak": peak,
        "dd_trough": trough,
        "dd_recover": rec_date,
    }


# Byte-identical copy from strategy_eaa.py, strategy_vmm.py (annotated variant).
def build_equity_and_returns(X: pd.DataFrame, B: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    # Daily portfolio returns = sum(weights_{t-1} * (X_t - 1))
    port_rets = (B.shift(1) * (X - 1.0)).sum(axis=1).dropna()
    equity = (1.0 + port_rets).cumprod()
    return equity, port_rets
