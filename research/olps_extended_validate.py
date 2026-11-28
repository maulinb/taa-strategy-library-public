#!/usr/bin/env python3
"""Full backtest of strategy_olps_extended.py modes; writes
data/olps_extended_validation_20261012.csv"""

import os, sys, time, traceback
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.chdir(HERE)

from strategy_olps_extended import OLPSExtended, EXTENDED_MODE_REGISTRY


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


rows = []
for mode in EXTENDED_MODE_REGISTRY:
    t0 = time.time()
    try:
        a = OLPSExtended.from_registry(mode)
        res = a.run(None)
        eq = res.equity_net
        s = stats(eq)
        # turnover/day
        to = res.daily_turnover
        avg_to = float(pd.Series(np.asarray(to)).mean())
        # drawdown dates
        e = pd.Series(np.asarray(eq, dtype=float), index=res.equity_net.index)
        peak = e.cummax()
        dd = e / peak - 1
        t_end = dd.idxmin()
        t_start = e.loc[:t_end].idxmax()
        rows.append(
            dict(
                mode=mode,
                status="ok",
                cagr=s["cagr"],
                sharpe=s["sharpe"],
                maxdd=s["maxdd"],
                wealth=s["wealth"],
                n_days=s["n"],
                avg_turnover_day=avg_to,
                dd_start=str(t_start)[:10],
                dd_end=str(t_end)[:10],
                secs=round(time.time() - t0, 1),
                err="",
            )
        )
        print(
            f"{mode}: CAGR={s['cagr']:.2%} Sharpe={s['sharpe']:.3f} "
            f"MaxDD={s['maxdd']:.2%} wealth={s['wealth']:.2f}x "
            f"({time.time() - t0:.0f}s)",
            flush=True,
        )
    except Exception as e:
        rows.append(
            dict(
                mode=mode,
                status="FAILED",
                cagr=np.nan,
                sharpe=np.nan,
                maxdd=np.nan,
                wealth=np.nan,
                n_days=0,
                avg_turnover_day=np.nan,
                dd_start="",
                dd_end="",
                secs=round(time.time() - t0, 1),
                err=str(e)[:200],
            )
        )
        print(f"{mode}: FAILED {e}", flush=True)
        traceback.print_exc()

out = pd.DataFrame(rows)
path = "data/olps_extended_validation_20261012.csv"
out.to_csv(path, index=False)
print("wrote", path)
