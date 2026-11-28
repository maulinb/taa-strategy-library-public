"""Signal helpers shared by strategy files (proposed_tickets row 80, copy-paste dedupe).

Each function is a verbatim copy of a body that was byte-identical (same AST) in 3+
strategy files; strategies import it under the original name.
"""

import numpy as np
import pandas as pd

from trading_calendar import last_trading_days, month_end_by_period


def _above_sma(month_ends: pd.DataFrame, ticker: str, date, n: int) -> bool:
    """Price >= N-month SMA of month-end closes (signal month included).

    Insufficient history -> False (defensive), matching PortfolioDB's
    implementation (None treated as below SMA -> cash).
    """
    i = month_ends.index.get_loc(date)
    window = month_ends[ticker].iloc[i - n + 1 : i + 1]
    if len(window) < n or window.isna().any():
        return False
    return bool(month_ends[ticker].iloc[i] >= window.mean())


def mom_13612u(s: pd.Series) -> pd.Series:
    """13612U equal-weighted momentum: mean of 1/3/6/12-period returns (FX-RF1)."""
    r1 = s.pct_change(1)
    r3 = s.pct_change(3)
    r6 = s.pct_change(6)
    r12 = s.pct_change(12)
    return (r1 + r3 + r6 + r12) / 4.0


# Dedupe #30 (2026-11-14): append to taa_common/signals.py
# Verbatim moves of byte-identical helpers. Provenance comments only; bodies
# are unchanged from the strategy files listed.


# Byte-identical copy from strategy_gtaa_agg3.py, strategy_gtaa_agg6.py.
def _composite_momentum(month_ends: pd.DataFrame, date, periods) -> pd.Series:
    """Simple average of trailing n-month total returns at `date`."""
    i = month_ends.index.get_loc(date)
    scores = {}
    for t in month_ends.columns:
        p = month_ends[t].iloc[i]
        rs = []
        for n in periods:
            base = month_ends[t].iloc[i - n]
            if pd.isna(p) or pd.isna(base) or base == 0:
                rs = None
                break
            rs.append(p / base - 1.0)
        scores[t] = (sum(rs) / len(rs)) if rs else np.nan
    return pd.Series(scores)


# Byte-identical copy from strategy_huatai_sync.py, strategy_nrtz.py.
def _last_tradable_day_index(daily_index):
    """Last tradable day of each calendar month present in a daily index."""
    td = daily_index.to_series().groupby(daily_index.to_period("M")).tail(1).index
    return td


# Byte-identical copy from strategy_adaptive_canary.py, strategy_sentinel.py.
def _month_end(s: pd.Series) -> pd.Series:
    return month_end_by_period(s)


# Byte-identical copy from strategy_hestonsadka.py, strategy_sbg.py,
# strategy_trendfactor.py.
def month_ends_from_index(idx: pd.DatetimeIndex) -> pd.DatetimeIndex:
    return last_trading_days(idx)


# Byte-identical copy from strategy_madistance.py, strategy_msci_condrebal.py.
def month_ends_from_panel(px_daily):
    """Last tradable day of each month (labels only; values unchanged)."""
    return last_trading_days(px_daily.index[px_daily.notna().any(axis=1)])


# Byte-identical copy from strategy_piotroski.py, strategy_stockpick.py.
def _num(s):
    return pd.to_numeric(s, errors="coerce")


# Byte-identical copy from strategy_alphaengineer.py, strategy_grjmom.py.
def _pit_members(m: pd.DataFrame, t: pd.Timestamp) -> set:
    sub = m[(m["date_added"] <= t) & (m["date_removed"].isna() | (m["date_removed"] > t))]
    return set(sub["ticker"].unique().tolist())
