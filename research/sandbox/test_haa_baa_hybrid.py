#!/usr/bin/env python3
"""Tests for sandbox_strategy_haa_baa_hybrid.py.

Covers: registry shape, parent-leg exactness (the HAA leg's
decision frame must rebuild its equity exactly; the BAA legs,
run through the runner's panel path, must reproduce their
attempt-37 runner rows; the shared tickers VFISX/VFITX must
carry identical relatives in both legs), the runner result
contract (prepare_panel -> run -> returns rebuilt from res.B /
res.X with the runner's own formula must equal the mode's
returns), and the blend identities / screen claims.

Run: python3 research/sandbox/test_haa_baa_hybrid.py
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

import sandbox_strategy_haa_baa_hybrid as m  # noqa: E402

from taa_common.metrics import perf_stats  # noqa: E402

FAIL = []


def check(name, cond, detail=""):
    print(f"  {'ok' if cond else 'FAIL'}  {name} {detail}")
    if not cond:
        FAIL.append(name)


print("== registry ==")
check(
    "6 modes",
    set(m.MODE_REGISTRY)
    == {"hybrid_invvol", "hybrid_5050", "hybrid_invvol_g4", "hybrid_5050_g4", "haa_tiponly_ref", "baa_ref"},
)
check("MODES dict", m.MODES == {"HaaBaaHybrid": list(m.MODE_REGISTRY)})

print("== parent legs ==")
legs = m._legs()
# HAA decision frame rebuilds the parent equity exactly (row 0 is
# the Convention-A flat day — its return belongs to a pre-window
# decision — so compare from row 1).
rh_bx = (legs["B_h"].shift(1) * (legs["X_h"] - 1)).sum(axis=1).iloc[1:]
rh = legs["r_h"].reindex(rh_bx.index)
check(
    "HAA B/X rebuild == parent returns",
    float((rh_bx - rh).abs().max()) < 1e-12,
    f"max diff {float((rh_bx - rh).abs().max()):.2e}",
)
# Shared tickers: VFISX/VFITX relatives identical in both legs on
# every session that can carry a position. The sole exception is
# the window's first row (2003-07-31), where BAA's X is its
# fillna(1.0) boundary value (its price frame starts at its first
# signal date) while HAA's is the genuine relative — and no
# in-window decision precedes that row, so it multiplies nothing
# (the 5050 identity below proves the point to 1e-16).
for bm in m.BAA_MODES:
    for t in ("VFISX", "VFITX"):
        d = float((legs["X_h"][t] - legs["X_b"][bm][t]).abs().iloc[1:].max())
        check(f"shared X identical from row 1 ({t}, {bm})", d < 1e-12, f"max diff {d:.2e}")
# BAA legs vs the attempt-37 runner rows (library_ranking.json:
# baa_g4 13.45% / -19.42%; baa_g4_t 13.35% / -19.42%, window
# 2003-07-31 -> 2026-11-20; the blend window ends one session
# earlier, 2026-11-19, so CAGR tolerance is 0.06pp).
for bm, cagr_row in (("baa_g4", 0.1345), ("baa_g4_t", 0.1335)):
    stb = perf_stats((1 + legs["r_b"][bm].dropna()).cumprod())
    check(
        f"{bm} on-window CAGR ~= attempt-37",
        abs(stb["CAGR"] - cagr_row) < 0.0006,
        f"built {stb['CAGR']:.5f} vs {cagr_row:.5f}",
    )
    check(
        f"{bm} on-window MaxDD == attempt-37",
        abs(stb["MaxDD"] - (-0.1942)) < 0.0005,
        f"built {stb['MaxDD']:.5f} vs -0.19420",
    )

print("== runner contract (per mode) ==")
panel = pd.read_csv(os.path.join(_REPO, "data", "taa_prices.csv"), index_col=0, parse_dates=True)[["SPY"]]
for mode in m.MODE_REGISTRY:
    algo = m.HaaBaaHybrid.from_registry(mode)
    sub = algo.prepare_panel(panel)
    check(f"{mode}: prepare_panel passthrough (SELF_LOADING)", sub is panel)
    res = algo.run(sub)
    B, X = res.B, res.X.reindex(res.B.index)
    check(f"{mode}: B/X aligned", B.index.equals(X.index) and list(B.columns) == m.UNION_TICKERS)
    rebuilt = (B.shift(1) * (X - 1)).sum(axis=1).dropna()  # runner _portfolio_returns, simple path
    own = res.blend_returns.reindex(rebuilt.index)
    check(
        f"{mode}: runner-rebuilt == mode returns",
        float((rebuilt - own).abs().max()) < 1e-12,
        f"max diff {float((rebuilt - own).abs().max()):.2e}",
    )
    st = perf_stats(res.blend_equity)
    check(f"{mode}: finite stats", all(np.isfinite(st[k]) for k in ("CAGR", "Vol", "Sharpe", "MaxDD")))

print("== blend identities ==")
r5050 = m.run_mode("hybrid_5050").blend_returns.iloc[1:]  # skip Convention-A flat day 0
expect = (0.5 * legs["r_h"] + 0.5 * legs["r_b"][m.BAA_PRIMARY]).reindex(r5050.index)
check(
    "5050 returns == 0.5*r_h + 0.5*r_baa (primary)",
    float((r5050 - expect).abs().max()) < 1e-12,
    f"max diff {float((r5050 - expect).abs().max()):.2e}",
)
w = m.run_mode("hybrid_invvol").blend_weights
check(
    "invvol weights in [0,1]", float(w.min()) >= 0.0 and float(w.max()) <= 1.0, f"range [{w.min():.2f}, {w.max():.2f}]"
)
monthly_nunique = w.groupby(w.index.to_period("M")).nunique()
check("invvol weights monthly-constant", int(monthly_nunique.max()) == 1)
st_h = perf_stats(m.run_mode("haa_tiponly_ref").blend_equity)
st_b = perf_stats(m.run_mode("baa_ref").blend_equity)
st_i = perf_stats(m.run_mode("hybrid_invvol").blend_equity)
check(
    "invvol CAGR > HAA ref CAGR (screen headline)",
    st_i["CAGR"] > st_h["CAGR"],
    f"{st_i['CAGR'] * 100:.2f} vs {st_h['CAGR'] * 100:.2f}",
)
check(
    "invvol Sharpe > HAA ref Sharpe (screen claim)",
    st_i["Sharpe"] > st_h["Sharpe"],
    f"{st_i['Sharpe']:.2f} vs {st_h['Sharpe']:.2f}",
)
check(
    "invvol MaxDD shallower than both parents",
    st_i["MaxDD"] > max(st_h["MaxDD"], st_b["MaxDD"]),
    f"{st_i['MaxDD'] * 100:.2f} vs {st_h['MaxDD'] * 100:.2f} / {st_b['MaxDD'] * 100:.2f}",
)

print()
if FAIL:
    print(f"FAILED: {FAIL}")
    sys.exit(1)
print("ALL TESTS PASSED")
