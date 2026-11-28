#!/usr/bin/env python3
"""Goal 1: bear-market confirmation gate.

For each of the 10 algos (and the weighted blend), require a bear-market
gate before the algo's defensive signal takes effect:
    gated_defensive = algo_defensive AND gate

Gates: none | dd20 | below200 | trend_credit | sahm
"""

import os
import numpy as np
import pandas as pd
from analyze import (
    load_signals,
    load_monthly_prices,
    load_vix_monthly,
    load_sahm,
    build_features,
    bear_gates,
    backtest,
    hit_fp,
    OUT,
    FP,
    ALGOS,
)


def blend_weights():
    st = pd.read_csv(os.path.join(FP, "algo_stats.csv"), index_col=0)
    w = st["hit_rate"] * (1 - st["fp_rate"]) * st["protection_depth"]
    return w.reindex(ALGOS)


def blend_score(gated):
    """gated: DataFrame of bool defensive per algo -> 0-100 score series."""
    w = blend_weights()
    frac = (gated.astype(float) * w).sum(axis=1) / w.sum()
    mult = pd.Series(0.8, index=frac.index)
    mult[frac > 0.30] = 1.0
    mult[frac > 0.50] = 1.2
    mult[frac > 0.80] = 1.5
    return 100 * mult * frac


def main():
    sig = load_signals()
    me, rets = load_monthly_prices()
    vix_m, backwardation = load_vix_monthly()
    sahm = load_sahm(sig.index)
    feats = build_features(sig, me, vix_m, backwardation, sahm)
    gates = bear_gates(feats)
    crisis = feats["crisis"]

    rows = []
    # per-algo gates
    for algo in ALGOS:
        d0 = sig[algo] > 0.5
        for gname in gates.columns:
            dg = d0 & gates[gname]
            hit, fp, ndef = hit_fp(dg, crisis)
            bt = backtest(dg, rets)
            rows.append(dict(unit=algo, gate=gname, hit=hit, fp=fp, n_def=ndef, **bt))
    # blend gates (score>=50 baseline)
    for gname in gates.columns:
        gated = pd.DataFrame({a: (sig[a] > 0.5) & gates[gname] for a in ALGOS})
        score = blend_score(gated)
        dg = score >= 50
        hit, fp, ndef = hit_fp(dg, crisis)
        bt = backtest(dg, rets)
        rows.append(dict(unit="BLEND", gate=gname, hit=hit, fp=fp, n_def=ndef, **bt))
    res = pd.DataFrame(rows)
    res.to_csv(os.path.join(OUT, "goal1_beargate.csv"), index=False)

    # summary pivot: FP and hit by gate for the blend
    b = res[res.unit == "BLEND"].set_index("gate")
    print("=== BLEND: bear-gate comparison ===")
    print(b[["hit", "fp", "n_def", "cagr", "sharpe", "maxdd"]].round(4).to_string())
    print()
    print("=== Per-algo: n_defensive months, no gate vs dd20 gate ===")
    p = res.pivot(index="unit", columns="gate", values="n_def")
    print(p[["none", "dd20", "below200", "trend_credit", "sahm"]].to_string())
    print()
    print("=== Per-algo: FP rate, no gate vs gates ===")
    p2 = res.pivot(index="unit", columns="gate", values="fp")
    print(p2[["none", "dd20", "below200", "trend_credit", "sahm"]].round(3).to_string())


if __name__ == "__main__":
    main()
