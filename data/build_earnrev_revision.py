#!/usr/bin/env python3
"""Build data/earnrev_revision.parquet: trailing 3m/6m analyst grade-revision panels.

Each analyst action contributes delta = score(new) - score(prev) on its
action date; unmapped grades and missing previous grades are skipped.
Panels are forward-summed over trailing windows at month-ends — no
lookahead by construction.

Source: data/analyst_grades_cache.csv (FMP analyst grades, registered).
Extracted from strategy_earnrev.load_revision_panels() (#5): a data builder
must not live inside a strategy module. strategy_earnrev imports build_panels()
back from here.

Run: python3 data/build_earnrev_revision.py
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import pandas as pd  # noqa: E402
from ensure_cache import ensure_cache  # noqa: E402

GRADES_CACHE = "analyst_grades_cache.csv"
OUT = os.path.join(HERE, "earnrev_revision.parquet")

GRADE_SCORE = {
    # 5: strong buy
    "Strong Buy": 5,
    "Conviction Buy": 5,
    "Action List Buy": 5,
    "Top Pick": 5,
    # 4: buy
    "Buy": 4,
    "Outperform": 4,
    "Market Outperform": 4,
    "Sector Outperform": 4,
    "Overweight": 4,
    "Positive": 4,
    "Accumulate": 4,
    "Gradually Accumulate": 4,
    "Long Term Buy": 4,
    "Speculative Buy": 4,
    "Above Average": 4,
    # 3: hold / neutral
    "Neutral": 3,
    "Hold": 3,
    "Equal Weight": 3,
    "Market Perform": 3,
    "Market Weight": 3,
    "Sector Perform": 3,
    "Sector Weight": 3,
    "In Line": 3,
    "Perform": 3,
    "Peer Perform": 3,
    "Average": 3,
    "Mixed": 3,
    "Cautious": 3,
    # 2: underperform
    "Underweight": 2,
    "Underperform": 2,
    "Market Underperform": 2,
    "Sector Underperform": 2,
    "Reduce": 2,
    "Below Average": 2,
    "Negative": 2,
    # 1: sell
    "Sell": 1,
    "Strong Sell": 1,
}


def build_panels(formations=(3, 6)):
    """Return {W: DataFrame} of trailing-W-month grade-revision sums."""
    grades_path = ensure_cache(GRADES_CACHE)
    g = pd.read_csv(grades_path, parse_dates=["date"])
    g = g.sort_values(["symbol", "date"])
    g["s_new"] = g["newGrade"].map(GRADE_SCORE)
    g["s_prev"] = g["previousGrade"].map(GRADE_SCORE)
    g["delta"] = g["s_new"] - g["s_prev"]  # NaN where unmapped/missing
    g = g.dropna(subset=["delta"])
    g["month"] = g["date"].values.astype("datetime64[M]")
    # monthly summed deltas and action counts per symbol
    dm = g.groupby(["symbol", "month"])["delta"].sum().unstack("symbol").fillna(0.0)
    cm = g.groupby(["symbol", "month"])["delta"].size().unstack("symbol").fillna(0.0)
    dm.index = pd.to_datetime(dm.index) + pd.offsets.MonthEnd(0)
    cm.index = pd.to_datetime(cm.index) + pd.offsets.MonthEnd(0)
    months = pd.date_range(dm.index.min(), dm.index.max(), freq="ME")
    dm = dm.reindex(months, fill_value=0.0)
    cm = cm.reindex(months, fill_value=0.0)
    out = {}
    for W in sorted(formations):
        # trailing W-month sum ending at month-end m (uses only past data)
        rev = dm.rolling(W, min_periods=W).sum()
        cnt = cm.rolling(W, min_periods=W).sum()
        # no revision actions in the window = no signal (not a neutral zero)
        rev = rev.mask(cnt == 0)
        # cross-sectional winsorization 1%/99%
        lo = rev.quantile(0.01, axis=1)
        hi = rev.quantile(0.99, axis=1)
        out[W] = rev.clip(lower=lo, upper=hi, axis=0)
    return out


def build():
    """Build (or refresh) data/earnrev_revision.parquet. Idempotent."""
    if os.path.exists(OUT) and os.path.getsize(OUT) > 0:
        print(f"{OUT} exists; nothing to do.")
        return OUT
    out = build_panels()
    from atomic_io import atomic_write_parquet

    atomic_write_parquet(pd.concat({f"rev_{w}m": out[w] for w in out}, axis=1), OUT)
    print(f"Wrote {OUT}")
    return OUT


if __name__ == "__main__":
    build()
