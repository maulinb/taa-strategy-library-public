#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
INVESTABLE UNIVERSE — point-in-time index membership provider.
---------------------------------------------------------------
Any algorithm can import this to ask: "what could I have invested in on date T?"

    from data.investable_universe import members_on, ever_members

    tickers = members_on("sp500", "2020-03-31")   # S&P 500 members on that date
    tickers = members_on("nasdaq100", "2020-03-31")
    tickers = members_on("dow30", "2020-03-31")

    all_tickers = ever_members("sp500")            # every ticker ever in the index

Data source: data/membership/{index}.csv
  (built by: python data/build_index_membership.py --index all)
  Columns: ticker, date_added, date_removed, source
  date_removed empty => still a member as of last update.

A ticker is a member on date T iff date_added <= T and
(date_removed is empty or date_removed > T).

TICKER CHANGES are stored as separate spells (e.g. FB 2012-2012, META 2022-).
Use canonical_alias() to map historical tickers to their current equivalent
when you need continuous price series.

If the CSV is missing, raises FileNotFoundError with the build command.
"""

import csv
import os
from datetime import date
from functools import lru_cache

HERE = os.path.dirname(os.path.abspath(__file__))
MEMBERSHIP_DIR = os.path.join(HERE, "membership")

INDEXES = ("sp500", "nasdaq100", "dow30", "sp600")

# Known ticker renames: old -> current. Used by canonical_alias().
# Additions welcome; this is not exhaustive.
TICKER_ALIASES = {
    "FB": "META",
    "GOOG": "GOOGL",  # class C -> class A canonical; both trade
}


def _csv_path(index: str) -> str:
    if index not in INDEXES:
        raise ValueError(f"Unknown index {index!r}; choose from {INDEXES}")
    return os.path.join(MEMBERSHIP_DIR, f"{index}.csv")


def canonical_alias(ticker: str) -> str:
    """Map a historical ticker to its current equivalent (FB -> META)."""
    return TICKER_ALIASES.get(ticker, ticker)


@lru_cache(maxsize=8)
def _load_spells(index: str):
    """Return list of (ticker, date_added, date_removed|None) tuples."""
    # Self-sufficient: auto-build via ensure_cache instead of failing
    # with a manual step (#17 bug class; ticket #54).
    from data.ensure_cache import ensure_cache

    path = ensure_cache(f"membership/{index}.csv")
    spells = []
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            da = row["date_added"].strip()
            dr = row["date_removed"].strip() or None
            spells.append((row["ticker"].strip(), da, dr))
    return spells


def members_on(index: str, as_of) -> list:
    """Tickers that were index members on date `as_of` (str YYYY-MM-DD or date).

    This is the primary interface for algorithms: the point-in-time
    investable universe with no survivorship bias.
    """
    if isinstance(as_of, date):
        as_of = as_of.isoformat()
    as_of = as_of[:10]  # tolerate datetimes
    out = []
    for ticker, da, dr in _load_spells(index):
        if da <= as_of and (dr is None or dr > as_of):
            out.append(ticker)
    return sorted(set(out))


def ever_members(index: str) -> list:
    """Every ticker that was ever a member of the index (for data pulls)."""
    return sorted({t for t, _, _ in _load_spells(index)})


def spells_for(ticker: str, index: str) -> list:
    """All (date_added, date_removed) spells for one ticker in one index."""
    return [(da, dr) for t, da, dr in _load_spells(index) if t == ticker]


def was_member_on(ticker: str, index: str, as_of) -> bool:
    """Was `ticker` a member of `index` on date `as_of`?"""
    if isinstance(as_of, date):
        as_of = as_of.isoformat()
    as_of = as_of[:10]
    return any(t == ticker and da <= as_of and (dr is None or dr > as_of) for t, da, dr in _load_spells(index))


def clear_cache():
    """Drop the in-memory spell cache (after rebuilding membership CSVs)."""
    _load_spells.cache_clear()


if __name__ == "__main__":
    import sys

    idx = sys.argv[1] if len(sys.argv) > 1 else "sp500"
    as_of = sys.argv[2] if len(sys.argv) > 2 else "2020-03-31"
    m = members_on(idx, as_of)
    print(f"{idx} members on {as_of}: {len(m)}")
    print(f"Ever-members: {len(ever_members(idx))}")
    print(f"Sample: {m[:10]}")
