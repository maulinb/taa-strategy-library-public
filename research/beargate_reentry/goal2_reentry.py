#!/usr/bin/env python3
"""Goal 2: Sahm-gated backwardation reentry override.

For each of the 10 algos: keep the algo's defensive ENTRY, but override its
reentry with the Sahm-gated backwardation rule from strategy_vixbackreentry.py:
    while defensive: re-enter if (VIX/VIX3M > 1.0) AND (NOT Sahm Rule)

State machine (faithful to vixbackreentry): once the override fires, the
algo stays risk-on until its signal naturally returns to 0 (reset).

VIX3M starts 2006-07, so reentry tests run 2007+ only.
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

# V-recovery episodes: (name, trough_month, rebound windows in months)
EPISODES = [
    ("GFC", "2009-02-28", [3, 6, 12]),
    ("2011_debt", "2011-09-30", [3, 6]),
    ("2018_Q4", "2018-12-31", [3, 6]),
    ("COVID", "2020-03-31", [3, 6]),
    ("2022_bear", "2022-09-30", [3, 6]),
]


def apply_reentry_override(defensive, backwardation, sahm):
    """State machine: native entry, override exit.

    defensive: bool series (algo's native signal)
    backwardation, sahm: bool series (same index)
    Returns: bool series of effective defensive state.
    """
    d = defensive.fillna(False).astype(bool)
    b = backwardation.reindex(d.index).fillna(False).astype(bool)
    s = sahm.reindex(d.index).fillna(False).astype(bool)
    out = pd.Series(False, index=d.index, dtype=bool)
    override_active = False
    for T in d.index:
        if not d.loc[T]:
            # algo risk-on: reset
            override_active = False
            out.loc[T] = False
        elif not override_active:
            # newly/still defensive, check override
            if b.loc[T] and not s.loc[T]:
                override_active = True
                out.loc[T] = False  # early re-entry
            else:
                out.loc[T] = True
        else:
            # override sticky: stay risk-on
            out.loc[T] = False
    return out


def rally_capture(defensive, rets, trough, windows):
    """Capture ratio = strategy cumret / SPY cumret over rebound windows."""
    spy = rets["SPY"]
    d = defensive.fillna(False).astype(bool).reindex(spy.index).fillna(False)
    pos_def = d.shift(1).fillna(False).astype(bool)
    strat_r = pd.Series(np.where(pos_def.values, rets["SHY"].values, spy.values), index=spy.index)
    out = {}
    try:
        ti = spy.index.get_loc(pd.Timestamp(trough))
    except KeyError:
        return {f"cap_{w}m": np.nan for w in windows}
    for w in windows:
        s_cum = (1 + strat_r.iloc[ti + 1 : ti + 1 + w]).prod() - 1
        b_cum = (1 + spy.iloc[ti + 1 : ti + 1 + w]).prod() - 1
        out[f"cap_{w}m"] = s_cum / b_cum if b_cum != 0 else np.nan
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

    # reentry analysis window: 2007+ (VIX3M availability)
    idx07 = sig.index[sig.index >= "2007-01-31"]
    rets07 = rets.reindex(idx07)

    rows = []
    cap_rows = []
    for algo in ALGOS + ["BLEND"]:
        if algo == "BLEND":
            from goal1_beargate import blend_score

            score = blend_score(pd.DataFrame({a: (sig[a] > 0.5) for a in ALGOS}))
            d_native = (score >= 50).reindex(idx07)
        else:
            d_native = (sig[algo] > 0.5).reindex(idx07)
        d_over = apply_reentry_override(d_native, feats["backwardation"].reindex(idx07), feats["sahm"].reindex(idx07))

        for label, d in [("native", d_native), ("override", d_over)]:
            hit, fp, ndef = hit_fp(d, crisis.reindex(idx07))
            bt = backtest(d, rets07)
            # count override triggers
            n_trig = int(((d_native.fillna(False)) & (~d.fillna(False))).sum()) if label == "override" else 0
            rows.append(dict(unit=algo, mode=label, hit=hit, fp=fp, n_def=ndef, n_override_trig=n_trig, **bt))
        # rally capture for both
        for label, d in [("native", d_native), ("override", d_over)]:
            for ep, trough, windows in EPISODES:
                caps = rally_capture(d, rets07, trough, windows)
                cap_rows.append(dict(unit=algo, mode=label, episode=ep, **caps))

    res = pd.DataFrame(rows)
    res.to_csv(os.path.join(OUT, "goal2_reentry.csv"), index=False)
    caps = pd.DataFrame(cap_rows)
    caps.to_csv(os.path.join(OUT, "goal2_rallycapture.csv"), index=False)

    print("=== Reentry override vs native (2007+, per algo) ===")
    p = res.pivot(index="unit", columns="mode", values=["cagr", "sharpe", "maxdd", "n_def", "n_override_trig"])
    print(p.round(4).to_string())
    print()
    print("=== Rally capture: override vs native (cap = strat/SPY) ===")
    pc = caps.pivot_table(
        index=["unit", "episode"], columns="mode", values=[c for c in caps.columns if c.startswith("cap_")]
    )
    print(pc.round(3).to_string())


if __name__ == "__main__":
    main()
