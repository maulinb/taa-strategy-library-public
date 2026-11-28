"""Month-end helpers that label monthly bars with the last *trading* day.

``df.resample("ME")`` labels every month with its calendar month-end, which
falls on weekends/holidays ~1/3 of the time. Library convention is that the
monthly decision is taken on the last trading day of the month, so
``month_end(df, "last")`` returns exactly ``df.resample("ME").last()``
(same values, same NaN handling) but with each label moved to the last
date of ``df.index`` that falls in that month. Months with no rows keep
their calendar label.
"""

import pandas as pd


def last_trading_day_labels(index: pd.DatetimeIndex) -> pd.Series:
    """Map calendar month-end -> last date present in ``index`` that month."""
    s = pd.Series(index, index=index)
    return s.resample("ME").last()


def relabel_month_end(resampled, index: pd.DatetimeIndex):
    """Relabel a ``resample("ME")`` result to last-trading-day labels."""
    lab = last_trading_day_labels(pd.DatetimeIndex(index))
    new = lab.reindex(resampled.index)
    new = new.where(new.notna(), pd.Series(resampled.index, index=resampled.index))
    out = resampled.copy()
    out.index = pd.DatetimeIndex(new.values, name=resampled.index.name)
    return out


def month_end(obj, how="last", *args, **kwargs):
    """``getattr(obj.resample("ME"), how)(*args, **kwargs)`` with
    last-trading-day labels instead of calendar month-ends."""
    res = getattr(obj.resample("ME"), how)(*args, **kwargs)
    return relabel_month_end(res, obj.index)


# --- FX-RF4: shared "last trading day of each month" helpers --------------------
# Verbatim generalisations of hand-written copies in strategy files. They work on
# the dates actually present in the data (never calendar month-ends).


def last_trading_days(index) -> pd.DatetimeIndex:
    """Sorted, unique last date present in ``index`` for each calendar month."""
    s = pd.DatetimeIndex(index).to_series()
    return pd.DatetimeIndex(sorted(s.groupby(s.dt.to_period("M")).tail(1).unique()))


def month_end_rows(obj):
    """Last row of ``obj`` (Series/DataFrame) in each calendar month, original labels."""
    return obj.groupby(obj.index.to_period("M")).tail(1)


def month_end_by_period(obj):
    """Last row of each calendar month, re-labelled with the monthly Period."""
    out = month_end_rows(obj)
    return out.set_axis(out.index.to_period("M"))
