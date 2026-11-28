#!/usr/bin/env python3
"""Tests for sandbox_strategy_decisionmoose.py.

Covers: registry shape, the runner panel contract (prepare_panel
passthrough -> run(panel) -> returns rebuilt from res.B / res.X with
the runner's own formula must equal the mode's reported returns),
weight-frame sanity (one-hot rows over the seven-asset universe),
the pure-CI mode's switch rate vs the service's published "handful
per year", determinism, and the current-signal check against the
service's published 11/22/2026 holding (cash).

Run: python3 research/sandbox/test_decisionmoose.py
Exit 0 = pass.
"""

import os
import sys

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(os.path.dirname(_HERE))
sys.path.insert(0, _REPO)
sys.path.insert(0, _HERE)

import sandbox_strategy_decisionmoose as m  # noqa: E402

FAIL = []


def check(name, cond, detail=""):
    print(f"  {'ok' if cond else 'FAIL'}  {name} {detail}")
    if not cond:
        FAIL.append(name)


print("== registry ==")
check(
    "5 modes",
    set(m.MODE_REGISTRY)
    == {
        "dm_gim_ci",
        "dm_gim_ci_gate",
        "dm_gim_ci_gate_stop",
        "dm_gim_ci_leadgate",
        "dm_gim_ci_leadgate_stop",
    },
)
check("MODES dict", m.MODES == {"DecisionMoose": list(m.MODE_REGISTRY)})
check("universe + cash", m.UNIVERSE + [m.CASH] == ["SPY", "IWM", "EFA", "EEM", "EDV", "GLD", "BIL"])

print("== runner panel contract (prepare_panel -> run(panel)) ==")
panel = pd.read_csv(os.path.join(_REPO, "data", "taa_prices.csv"), index_col=0, parse_dates=True).sort_index()
algo = m.DecisionMoose.from_registry("dm_gim_ci")
prepared = algo.prepare_panel(panel)
check("prepare_panel passthrough (SELF_LOADING)", prepared is panel)
res = algo.run(prepared)
check("result is AlgoResult", type(res).__name__ == "AlgoResult")
rebuilt = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
check(
    "runner-formula returns == reported returns",
    np.allclose(rebuilt.values, res.dm_returns.loc[rebuilt.index].values, atol=1e-12),
)
check(
    "equity == cumprod(1 + returns)",
    np.allclose(res.dm_equity.values, (1.0 + res.dm_returns).cumprod().values, atol=1e-9),
)

print("== weight frame ==")
B = res.B
check("B columns are the universe", list(B.columns) == m.UNIVERSE + [m.CASH])
check("B rows are one-hot", np.allclose(B.sum(axis=1).values, 1.0))
check("B has no NaN", not B.isna().any().any())
check(
    "picks subset of universe + cash",
    set(res.dm_picks.unique()) <= set(m.UNIVERSE + [m.CASH]),
)
check(
    "window starts 2008-08 (EDV inception + warmup)",
    str(B.index.min().date()) == "2008-08-01",
    f"got {B.index.min().date()}",
)

print("== behaviour vs published claims ==")
yrs = (B.index.max() - B.index.min()).days / 365.25
check(
    "dm_gim_ci switches/yr in the published handful range",
    3.0 <= res.dm_switches / yrs <= 12.0,
    f"got {res.dm_switches / yrs:.1f}/yr (service: handful/yr; CXO 5.3-7.5/yr)",
)
res2 = m.run_mode("dm_gim_ci")
check("determinism (two runs identical)", res.dm_equity.equals(res2.dm_equity))

print("== current signal ==")
cur = m.run_mode("dm_gim_ci_leadgate_stop")
check(
    "current decided holding is cash (BIL)",
    cur.B.iloc[-1].idxmax() == m.CASH,
    f"got {cur.B.iloc[-1].idxmax()} (service, 11/22/2026: Cash/SGOV since 11/02/2026)",
)
check(
    "current weekly pick is cash (BIL)",
    cur.dm_picks.iloc[-1] == m.CASH,
    f"got {cur.dm_picks.iloc[-1]}",
)

print(f"\n{'ALL PASS' if not FAIL else 'FAILURES: ' + ', '.join(FAIL)}")
sys.exit(0 if not FAIL else 1)
