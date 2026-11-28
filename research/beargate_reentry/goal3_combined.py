#!/usr/bin/env python3
"""Goal 3 (combined): blend + bear gate + reentry override.

Tests the full stack:
  1. Baseline blend (no gate, native reentry)
  2. Blend + sahm gate (entry only in recessions)
  3. Blend + reentry override (fast reentry)
  4. Blend + sahm gate + reentry override (combined)

Also tests a REFINED override: only fires within 3 months of defensive entry
(avoids cutting short long-standing defensive positions).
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
    backtest,
    hit_fp,
    OUT,
    ALGOS,
)
from goal1_beargate import blend_score, blend_weights


def apply_reentry_override_refined(defensive, backwardation, sahm, max_age=3):
    """Override only fires within max_age months of defensive ENTRY.

    Tracks months-since-entry; override eligible only if entry was recent.
    This avoids disrupting long-standing (probably correct) defensive stands.
    """
    d = defensive.fillna(False).astype(bool)
    b = backwardation.reindex(d.index).fillna(False).astype(bool)
    s = sahm.reindex(d.index).fillna(False).astype(bool)
    out = pd.Series(False, index=d.index, dtype=bool)
    override_active = False
    months_def = 0
    prev_d = False
    for T in d.index:
        cur = bool(d.loc[T])
        if not cur:
            override_active = False
            months_def = 0
            out.loc[T] = False
        else:
            if not prev_d:
                months_def = 1  # fresh entry
            else:
                months_def += 1
            if not override_active:
                if b.loc[T] and not s.loc[T] and months_def <= max_age:
                    override_active = True
                    out.loc[T] = False
                else:
                    out.loc[T] = True
            else:
                out.loc[T] = False
        prev_d = cur
    return out


def main():
    import warnings

    warnings.filterwarnings("ignore")
    sig = load_signals()
    me, rets = load_monthly_prices()
    vix_m, backwardation = load_vix_monthly()
    sahm = load_sahm(sig.index)
    feats = build_features(sig, me, vix_m, backwardation, sahm)
    crisis = feats["crisis"]

    idx07 = sig.index[sig.index >= "2007-01-31"]
    rets07 = rets.reindex(idx07)
    bw = feats["backwardation"].reindex(idx07)
    sh = feats["sahm"].reindex(idx07)

    # base signals
    native_d = {a: (sig[a] > 0.5).reindex(idx07) for a in ALGOS}
    # blend score on native
    score_native = blend_score(pd.DataFrame(native_d))
    d_blend_native = score_native >= 50

    # sahm-gated blend
    gated = pd.DataFrame({a: native_d[a] & feats["sahm"].reindex(idx07).fillna(False).astype(bool) for a in ALGOS})
    score_gated = blend_score(gated)
    d_blend_sahm = score_gated >= 50

    from goal2_reentry import apply_reentry_override

    variants = {
        "blend_native": d_blend_native,
        "blend_sahm_gate": d_blend_sahm,
        "blend_override": apply_reentry_override(d_blend_native, bw, sh),
        "blend_sahm_gate_override": apply_reentry_override(d_blend_sahm, bw, sh),
        "blend_override_refined3m": apply_reentry_override_refined(d_blend_native, bw, sh, 3),
        "blend_sahm_gate_override_refined3m": apply_reentry_override_refined(d_blend_sahm, bw, sh, 3),
    }
    rows = []
    for name, d in variants.items():
        hit, fp, ndef = hit_fp(d, crisis.reindex(idx07))
        bt = backtest(d, rets07)
        rows.append(dict(variant=name, hit=hit, fp=fp, n_def=ndef, **bt))
    res = pd.DataFrame(rows)
    res.to_csv(os.path.join(OUT, "goal3_combined.csv"), index=False)
    print("=== Combined variants (2007+) ===")
    print(res.set_index("variant")[["hit", "fp", "n_def", "cagr", "sharpe", "maxdd"]].round(4).to_string())


if __name__ == "__main__":
    main()
