#!/usr/bin/env python3
"""Backtest RELP-Adap-1 and RELP-Adap-2; writes research/olps_relp_20261012.csv."""

import os, sys, time
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.chdir(HERE)

from strategy_olps_relp import RELP, MODE_REGISTRY


def stats(equity):
    eq = pd.Series(np.asarray(equity, dtype=float)).dropna()
    eq = eq[eq > 0]
    n = len(eq)
    if n < 2:
        return dict(cagr=np.nan, sharpe=np.nan, maxdd=np.nan, wealth=np.nan, n=n)
    yrs = n / 252.0
    cagr = float(eq.iloc[-1] / eq.iloc[0]) ** (1.0 / yrs) - 1.0
    rets = eq.pct_change().dropna()
    sharpe = float(rets.mean() / rets.std() * np.sqrt(252)) if rets.std() > 0 else np.nan
    maxdd = float((eq / eq.cummax() - 1).min())
    return dict(cagr=cagr, sharpe=sharpe, maxdd=maxdd, wealth=float(eq.iloc[-1] / eq.iloc[0]), n=n)


only = sys.argv[1] if len(sys.argv) > 1 else None
rows = []
for mode in MODE_REGISTRY:
    if only and mode != only:
        continue
    t0 = time.time()
    try:
        a = RELP.from_registry(mode)
        res = a.run(None, n_jobs=2)
        eq = getattr(res, "equity_net", res.equity)
        s = stats(eq)
        rows.append(
            dict(
                mode=mode,
                status="ok",
                cagr=s["cagr"],
                sharpe=s["sharpe"],
                maxdd=s["maxdd"],
                wealth=s["wealth"],
                n_days=s["n"],
                secs=round(time.time() - t0, 1),
                err="",
            )
        )
        print(
            f"RELP/{mode}: CAGR={s['cagr']:.2%} Sharpe={s['sharpe']:.3f} "
            f"MaxDD={s['maxdd']:.2%} wealth={s['wealth']:.2f}x "
            f"({time.time() - t0:.0f}s)",
            flush=True,
        )
    except Exception as e:
        import traceback

        traceback.print_exc()
        rows.append(
            dict(
                mode=mode,
                status="FAIL",
                cagr=np.nan,
                sharpe=np.nan,
                maxdd=np.nan,
                wealth=np.nan,
                n_days=0,
                secs=round(time.time() - t0, 1),
                err=str(e)[:200],
            )
        )

out = os.path.join(HERE, "research", "olps_relp_20261012.csv")
pd.DataFrame(rows).to_csv(out, index=False)
print(f"Wrote {out}", flush=True)
