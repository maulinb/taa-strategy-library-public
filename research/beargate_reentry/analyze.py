#!/usr/bin/env python3
"""Bear-market gate + fast-reentry refinement for the 10 defensive algos.

Goal 1: bear-market confirmation gate — algos may only go defensive when a
        real bear market is underway (filters correction-noise defensives).
Goal 2: Sahm-gated backwardation reentry override — once defensive, re-enter
        early on VIX backwardation unless the Sahm Rule says recession.

No lookahead: all gates/signals use only data available at month-end.
"""

import os
import numpy as np
import pandas as pd

REPO = os.path.expanduser("~/workspace/taa-repo")
DATA = os.path.join(REPO, "data")
FP = os.path.join(REPO, "research", "fp_cleanup")
OUT = os.path.join(REPO, "research", "beargate_reentry")
os.makedirs(OUT, exist_ok=True)

ALGOS = ["HAA", "BAA", "VAA", "PAA", "DAA", "FAA", "GEM", "GTAA", "VIXp80", "CREDIT"]


# ---------------------------------------------------------------- data ---
def load_signals():
    df = pd.read_csv(os.path.join(FP, "algo_signals.csv"), index_col=0, parse_dates=True).sort_index()
    return df[ALGOS].astype(float)


def load_monthly_prices():
    px = pd.read_csv(os.path.join(DATA, "taa_prices.csv"), index_col=0, parse_dates=True).sort_index()
    # month-end snapshots
    me = px.resample("ME").last()
    rets = me[["SPY", "SHY"]].pct_change()
    return me, rets


def load_vix_monthly():
    vix = pd.read_csv(os.path.join(DATA, "vix_cache.csv"), index_col=0, parse_dates=True).sort_index()
    vix_m = vix["^VIX"].resample("ME").last()
    try:
        v3m = pd.read_csv(os.path.join(DATA, "vix3m_cache.csv"), index_col=0, parse_dates=True).sort_index()
        v3m_m = v3m["VIX3M"].resample("ME").last()
    except Exception:
        v3m_m = pd.Series(np.nan, index=vix_m.index)
    ratio = vix_m / v3m_m
    backwardation = (ratio > 1.0).fillna(False)
    return vix_m, backwardation


def load_sahm(idx):
    """Sahm Rule recession state at each month-end in idx (1-month release lag)."""
    fred = pd.read_csv(os.path.join(DATA, "fred_cache.csv"), index_col=0, parse_dates=True).sort_index()
    u = fred["UNRATE"].dropna().sort_index()
    # monthly frequency guard
    u = u.resample("ME").last()
    u3 = u.rolling(3, min_periods=3).mean()
    low12 = u3.rolling(12, min_periods=12).min()
    sahm = (u3 - low12).shift(1) >= 0.5  # availability lag
    out = pd.Series(False, index=idx, dtype=bool)
    for T in idx:
        past = sahm.loc[:T]
        if len(past):
            v = past.iloc[-1]
            out.loc[T] = bool(v) if pd.notna(v) else False
    return out


# ---------------------------------------------------------------- gates ---
def build_features(signals, me, vix_m, backwardation, sahm):
    idx = signals.index
    spy = me["SPY"].reindex(idx).ffill()

    # 12m trailing peak drawdown
    peak12 = spy.rolling(12, min_periods=12).max()
    dd12 = spy / peak12 - 1.0

    # 200DMA from daily closes (drop pre-1993 NaNs first)
    pxd = pd.read_csv(os.path.join(DATA, "taa_prices.csv"), index_col=0, parse_dates=True, usecols=["Date", "SPY"])
    pxd.index = pd.to_datetime(pxd.index)
    spy_d = pxd["SPY"].dropna()
    dma200 = spy_d.rolling(200, min_periods=200).mean()
    dma200_m = dma200.resample("ME").last().reindex(idx)
    spy_m = spy_d.resample("ME").last().reindex(idx)
    below200 = (spy_m < dma200_m).fillna(False)

    # crisis (same def as fp_cleanup): dd>15% from 12m peak OR VIX>30
    vix_r = vix_m.reindex(idx).ffill()
    crisis = ((dd12 < -0.15) | (vix_r > 30)).fillna(False)

    feats = pd.DataFrame(index=idx)
    feats["dd12"] = dd12
    feats["below200"] = below200
    feats["sahm"] = sahm.reindex(idx).fillna(False).astype(bool)
    feats["credit_stress"] = signals["CREDIT"] > 0.5
    feats["backwardation"] = backwardation.reindex(idx).fillna(False).astype(bool)
    feats["crisis"] = crisis
    feats["vix"] = vix_r
    return feats


def bear_gates(feats):
    g = pd.DataFrame(index=feats.index)
    g["none"] = True
    g["dd20"] = (feats["dd12"] <= -0.20).fillna(False)
    g["below200"] = feats["below200"]
    g["trend_credit"] = feats["below200"] & feats["credit_stress"]
    g["sahm"] = feats["sahm"]
    return g


# -------------------------------------------------------------- metrics ---
def backtest(defensive, rets):
    """defensive: bool series at month-end. Signal at T applies to return
    during T+1 (next-month application, no lookahead). risk-on -> SPY,
    defensive -> SHY."""
    r = rets.reindex(defensive.index)
    d = defensive.fillna(False).astype(bool).reindex(r.index).fillna(False)
    # shift: position for month T set by signal at end of T-1
    pos_def = d.shift(1).fillna(False)
    port = np.where(pos_def.values, r["SHY"].values, r["SPY"].values)
    port = pd.Series(port, index=r.index).dropna()
    # drop warmup NaNs at the start
    port = port.loc[port.index >= "1996-01-31"]
    if len(port) < 24:
        return dict(n=len(port), cagr=np.nan, sharpe=np.nan, maxdd=np.nan)
    nyr = len(port) / 12
    cagr = (1 + port).prod() ** (1 / nyr) - 1
    sharpe = port.mean() / port.std() * np.sqrt(12) if port.std() > 0 else np.nan
    cum = (1 + port).cumprod()
    maxdd = (cum / cum.cummax() - 1).min()
    return dict(n=len(port), cagr=cagr, sharpe=sharpe, maxdd=maxdd)


def hit_fp(defensive, crisis):
    d = defensive.fillna(False).astype(bool).reindex(crisis.index).fillna(False)
    c = crisis.fillna(False).astype(bool)
    hit = (d & c).sum() / c.sum() if c.sum() else np.nan
    fp = (d & ~c).sum() / (~c).sum() if (~c).sum() else np.nan
    return hit, fp, int(d.sum())


if __name__ == "__main__":
    sig = load_signals()
    me, rets = load_monthly_prices()
    vix_m, backwardation = load_vix_monthly()
    sahm = load_sahm(sig.index)
    feats = build_features(sig, me, vix_m, backwardation, sahm)
    feats.to_csv(os.path.join(OUT, "features.csv"))
    print("features:", feats.shape, feats.index.min(), "->", feats.index.max())
    print("crisis months:", int(feats["crisis"].sum()))
    print("backwardation months:", int(feats["backwardation"].sum()))
    print("sahm months:", int(feats["sahm"].sum()))
