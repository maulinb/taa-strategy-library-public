#!/usr/bin/env python3
"""Panel-trim fix for strategy_defensiverotation.py (2026-11-14).

The runner's module-wide panel carries all ten DATA_SOURCES tickers,
so the default prepare_panel trim (drop any row where ANY ticker is
NaN) bound on KMLM's 2020-12-02 inception and every mode's runner row
started 2021-12-31 (trend7 2021-09-30) instead of its true 2008 start.
The fix: prepare_panel returns the panel untrimmed (compute-then-trim),
and run() strips defrot_default to its own funds only. This test pins
both halves on a synthetic panel: an unrelated late-inception column
must not move any mode's start.

Run: python3 tests/test_defrot_panel_trim.py
Exit 0 = pass.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

os.environ.setdefault("TAA_OFFLINE", "1")

import numpy as np
import pandas as pd

import strategy_defensiverotation as m


def _synthetic_panel() -> pd.DataFrame:
    """Daily closes 2006-01-03 -> 2026-11-13.

    BIL/IEF/TIP/GLD/TLT/DBC/UUP valid from 2007 (BIL binds, May 2007);
    KMLM/DBMF/RYMFX valid only from Dec 2020 (the trim trap). Returns
    are a fixed positive drift so every mode produces weights.
    """
    idx = pd.bdate_range("2006-01-03", "2026-11-13")
    rng = np.random.default_rng(7)
    # (ticker, first valid date) — mirrors real inceptions: RYMFX long
    # history is what gives the MF chain its full window, while raw KMLM
    # (Dec 2020) is the trim trap.
    starts = {
        "BIL": "2007-05-30",
        "IEF": "2007-05-30",
        "TIP": "2007-05-30",
        "GLD": "2007-05-30",
        "TLT": "2007-05-30",
        "DBC": "2007-05-30",
        "UUP": "2007-05-30",
        "RYMFX": "2007-05-30",
        "DBMF": "2019-05-08",
        "KMLM": "2020-12-02",
    }
    cols: dict[str, pd.Series] = {}
    for t, first in starts.items():
        r = 0.0002 + 0.004 * rng.standard_normal(len(idx))
        px = 100.0 * (1.0 + r).cumprod()
        px[idx < first] = np.nan
        cols[t] = pd.Series(px, index=idx)
    return pd.DataFrame(cols)


def main() -> int:
    panel = _synthetic_panel()

    # 1. prepare_panel returns the panel untrimmed (identity) for every mode.
    for mode in m.DEFROT_MODE_REGISTRY:
        algo = m.DefensiveRotation.from_registry(mode)
        assert algo.prepare_panel(panel) is panel, f"{mode}: prepare_panel must return the panel untrimmed"
        print(f"{mode}: prepare_panel untrimmed OK")

    # 2. No mode's track record starts in/after 2021: each mode's equity
    # must start in 2008 (BIL inception May 2007 + 13m/10m warmup).
    for mode in m.DEFROT_MODE_REGISTRY:
        algo = m.DefensiveRotation.from_registry(mode)
        res = algo.run(panel)
        eq = pd.Series(res.equity).dropna()
        start = eq.index.min()
        assert start.year == 2008, f"{mode}: equity starts {start.date()}, expected 2008 (KMLM trim trap)"
        print(f"{mode}: equity starts {start.date()} OK")

    # 3. defrot_default specifically: run() must ignore the late columns.
    # With the old strip-on-all-columns, its first valid date was Dec 2020.
    algo = m.DefensiveRotation.from_registry("defrot_default")
    res = algo.run(panel)
    assert str(algo.first_all_valid_date)[:10] == "2007-05-30", (
        f"defrot_default strip bound on {algo.first_all_valid_date}, expected 2007-05-30 (BIL)"
    )
    print("defrot_default: strip binds on BIL 2007-05-30, not KMLM OK")

    print("ALL DEFROT PANEL-TRIM TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
