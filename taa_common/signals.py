"""Signal helpers shared by strategy files (proposed_tickets row 80, copy-paste dedupe).

Each function is a verbatim copy of a body that was byte-identical (same AST) in 3+
strategy files; strategies import it under the original name.
"""

import pandas as pd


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
