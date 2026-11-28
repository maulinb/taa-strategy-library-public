"""TAA Canaries — classic binary risk-on/risk-off signals, honestly backtested.

Canaries (1 = risk-off, 0 = risk-on), all trailing/no-lookahead:
  1. spy200    : SPY < 200-day MA (the most widely used TAA canary)
  2. faber     : >=half of [SPY,EFA,QQQ,TLT,IEF,GLD] below 10-month MA (monthly)
  3. sahm      : Sahm rule >= 0.5 (3m avg unrate - 12m low; FMP data, ffill to daily)
  4. curve_inv : 10Y-2Y Treasury spread < 0 (FMP treasury rates)
  5. credit    : HYG/LQD < 200-day MA
  6. vix_trend : VIX > 200-day MA of VIX
  7. breadth   : <half of 11 sectors above their 200-day MA
  8. dd10      : SPY drawdown deeper than -10%

For each: crisis hit-rate (% of crisis days flagged), false-positive rate
(% of non-crisis days flagged), and a simple timing backtest
(risk-off -> SHY, risk-on -> SPY, signal lagged 1 day) vs buy-and-hold.

Outputs: output/canaries.parquet, output/canary_stats.json
"""

import json
import os

import numpy as np
import pandas as pd

BASE = os.path.expanduser("~/workspace/regime-dashboard")
DATA = f"{BASE}/data"
OUT = f"{BASE}/output"

CRISES = [
    ("2000-03-24", "2002-10-09"),
    ("2007-10-09", "2009-03-09"),
    ("2020-02-19", "2020-03-23"),
    ("2022-01-03", "2022-10-12"),
]


def load(n):
    df = pd.read_parquet(f"{DATA}/{n}.parquet")
    df.index = pd.to_datetime(df.index)
    return df["close"] if "close" in df.columns else df


def main():
    spy = load("spy")
    shy = load("shy").reindex(spy.index).ffill()
    idx = spy.index
    C = pd.DataFrame(index=idx)
    C["spy"] = spy

    # 1. SPY vs 200MA
    C["spy200"] = (spy < spy.rolling(200).mean()).astype(int)
    # 2. Faber 10m MA (monthly)
    m = pd.DataFrame(
        {"spy": spy, "efa": load("efa"), "qqq": load("qqq"), "tlt": load("tlt"), "ief": load("ief"), "gld": load("gld")}
    )
    mm = m.resample("ME").last()
    below = (mm < mm.rolling(10).mean()).mean(axis=1)
    C["faber"] = (below >= 0.5).astype(int).reindex(idx, method="ffill").fillna(0).astype(int)
    C["faber_cashfrac"] = below.reindex(idx, method="ffill")
    # 3. Sahm rule
    u = pd.read_parquet(f"{DATA}/unrate.parquet")["value"].sort_index()
    u.index = pd.to_datetime(u.index)
    sahm = u.rolling(3).mean() - u.rolling(12).min()
    C["sahm"] = (sahm >= 0.5).astype(int).reindex(idx, method="ffill").fillna(0).astype(int)
    C["sahm_val"] = sahm.reindex(idx, method="ffill")
    # 4. 10Y-2Y inversion
    t = pd.read_parquet(f"{DATA}/treasury.parquet").sort_index()
    t.index = pd.to_datetime(t.index)
    curve = (t["year10"] - t["year2"]).reindex(idx, method="ffill")
    C["curve_inv"] = (curve < 0).astype(int).fillna(0).astype(int)
    C["curve_10y2y"] = curve
    # 5. Credit: HYG/LQD < 200MA
    hl = (load("hyg") / load("lqd")).reindex(idx).ffill()
    C["credit"] = (hl < hl.rolling(200).mean()).astype(int)
    C["hyg_lqd"] = hl
    # 6. VIX > 200MA(VIX)
    vix = load("vix").reindex(idx).ffill()
    C["vix_trend"] = (vix > vix.rolling(200).mean()).astype(int)
    # 7. Breadth: <half sectors above 200MA
    secs = ["xle", "xlf", "xlk", "xlu", "xlv", "xli", "xlp", "xly", "xlb", "xlre", "xlc"]
    above = pd.DataFrame(
        {s: (load(s).reindex(idx).ffill() > load(s).reindex(idx).ffill().rolling(200).mean()) for s in secs}
    ).mean(axis=1)
    C["breadth"] = (above < 0.5).astype(int)
    C["breadth_frac"] = above
    # 8. Drawdown > 10%
    C["dd10"] = ((spy / spy.cummax() - 1) < -0.10).astype(int)

    C.to_parquet(f"{OUT}/canaries.parquet")

    # ---- stats ----
    crisis_mask = pd.Series(False, index=idx)
    for a, b in CRISES:
        crisis_mask |= (idx >= a) & (idx <= b)
    spy_r = np.log(spy / spy.shift(1)).fillna(0)
    shy_r = np.log(shy / shy.shift(1)).fillna(0)
    bh = np.exp(spy_r.cumsum())
    yrs = (idx[-1] - idx[0]).days / 365.25

    def stats(s):
        r = np.where(s.shift(1).fillna(0) == 1, shy_r, spy_r)
        eq = np.exp(pd.Series(r, index=idx).cumsum())
        cagr = eq.iloc[-1] ** (1 / yrs) - 1
        dd = (eq / eq.cummax() - 1).min()
        vol = pd.Series(r, index=idx).std() * np.sqrt(252)
        return {
            "cagr": round(float(cagr), 4),
            "sharpe": round(float(cagr / vol), 3) if vol > 0 else 0,
            "maxdd": round(float(dd), 4),
            "hit": round(float(s[crisis_mask].mean()), 3),
            "fp": round(float(s[~crisis_mask].mean()), 3),
            "riskoff_pct": round(float(s.mean()), 3),
        }

    out = {k: stats(C[k]) for k in ["spy200", "faber", "sahm", "curve_inv", "credit", "vix_trend", "breadth", "dd10"]}
    out["buy_hold"] = {
        "cagr": round(float(bh.iloc[-1] ** (1 / yrs) - 1), 4),
        "maxdd": round(float((bh / bh.cummax() - 1).min()), 4),
    }
    # note: bh is exp-compounded above
    json.dump(out, open(f"{OUT}/canary_stats.json", "w"), indent=2)
    print(json.dumps(out, indent=1))
    print("DONE")


if __name__ == "__main__":
    main()
