#!/usr/bin/env python3
"""Tests for strategy_haa_altrev_hybrid.py (promoted Nov 24, 2026).

Covers: registry shape, parent-leg exactness (the native Altrev
comb_n5_bil leg must reproduce the attempt-37 runner row; the HAA
leg's decision frame must rebuild its equity exactly), the runner
result contract (prepare_panel -> run -> returns rebuilt from
res.B / res.X with the runner's own formula must equal the mode's
returns), and the blend identities.

Run: python3 tests/test_haa_altrev_hybrid.py
Exit 0 = pass.
"""

import os
import sys

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(_HERE)
sys.path.insert(0, _REPO)

import strategy_haa_altrev_hybrid as m  # noqa: E402
from taa_common.metrics import perf_stats  # noqa: E402

FAIL = []


def check(name, cond, detail=""):
    print(f"  {'ok' if cond else 'FAIL'}  {name} {detail}")
    if not cond:
        FAIL.append(name)


print("== registry ==")
check("4 modes", set(m.MODE_REGISTRY) == {"hybrid_invvol", "hybrid_5050", "haa_tiponly_ref", "altrev_ref"})
check("MODES dict", m.MODES == {"HaaAltrevHybrid": list(m.MODE_REGISTRY)})
check("SELF_LOADING", getattr(m.HaaAltrevHybrid, "SELF_LOADING", False) is True)
check("DATA_SOURCES declared", isinstance(getattr(m, "DATA_SOURCES", None), dict))
check(
    "HAA leg is root haa3 (no sandbox import)",
    m.HAA_MODE == "haa_simple_daily_tiponly" and "sandbox" not in getattr(m, "__file__", ""),
)
check("Altrev leg is native comb_n5_bil", m.ALTREV_MODE == "comb_n5_bil")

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
# Altrev comb_n5_bil reconstruction vs the attempt-37 runner row
# (final_summary_report.shard1.csv: CAGR 0.20412950, MaxDD -0.20028659).
st = perf_stats((1 + legs["r_a"].dropna()).cumprod())
check("altrev leg CAGR ~= attempt-37", abs(st["CAGR"] - 0.20412950) < 0.0005, f"built {st['CAGR']:.5f} vs 0.20413")
check(
    "altrev leg MaxDD == attempt-37", abs(st["MaxDD"] - (-0.20028659)) < 0.0005, f"built {st['MaxDD']:.5f} vs -0.20029"
)

print("== runner contract (per mode) ==")
panel = pd.read_csv(os.path.join(_REPO, "data", "taa_prices.csv"), index_col=0, parse_dates=True)[["SPY"]]
for mode in m.MODE_REGISTRY:
    algo = m.HaaAltrevHybrid.from_registry(mode)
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
expect = (0.5 * legs["r_h"] + 0.5 * legs["r_a"]).reindex(r5050.index)
check(
    "5050 returns == 0.5*r_h + 0.5*r_a",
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
st_i = perf_stats(m.run_mode("hybrid_invvol").blend_equity)
check(
    "invvol Sharpe > HAA ref Sharpe (screen claim)",
    st_i["Sharpe"] > st_h["Sharpe"],
    f"{st_i['Sharpe']:.2f} vs {st_h['Sharpe']:.2f}",
)
check(
    "invvol MaxDD shallower than both parents",
    st_i["MaxDD"] > max(st_h["MaxDD"], perf_stats(m.run_mode("altrev_ref").blend_equity)["MaxDD"]),
)

print()
if FAIL:
    print(f"FAILED: {FAIL}")
    sys.exit(1)
print("ALL TESTS PASSED")
