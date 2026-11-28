"""Market Regime Dashboard — indicator computation engine.

Computes ~30 regime indicators from real market data (Yahoo Finance, 1995->2026-10-09),
a transparent composite regime score, and three date-predicting algorithms
(collective-panic co-movement, Moreira-Muir volatility timing, 2-state Gaussian HMM).

Outputs (~/workspace/regime-dashboard/output/):
  regime_panel.parquet  - all indicator series + composite score + regime label
  current.json          - current (as-of 2026-10-09) values for dashboard cards
  algo_*.parquet        - algorithm signal series for plotting

METHOD NOTES
- Percentiles are EXPANDING (rank of current value vs all history up to that date):
  no lookahead; values shown are what was knowable at the time.
- Crisis shading periods (peak->trough): dot-com 2000-03-24/2002-10-09,
  GFC 2007-10-09/2009-03-09, COVID 2020-02-19/2020-03-23, 2022 bear 2022-01-03/2022-10-12.
- Circuit breaker dates: 1997-10-27, 2020-03-09, 2020-03-12, 2020-03-16, 2020-03-18.

COMPOSITE REGIME SCORE (0=calm, 100=max stress), weights shown on dashboard:
  VIX percentile                    25%
  VIX/VIX3M term-structure pct      15%
  21d realized-vol percentile       15%
  SPY drawdown-depth percentile      15%
  Sector-correlation percentile     10%
  Credit stress (LQD/HYG) pct       10%
  Distance-below-200MA percentile    10%
Regime bands: <25 risk-on, 25-50 neutral, 50-75 caution, >=75 crisis.
"""

import json
import os

import numpy as np
import pandas as pd

BASE = os.path.expanduser("~/workspace/regime-dashboard")
DATA = f"{BASE}/data"
OUT = f"{BASE}/output"
os.makedirs(OUT, exist_ok=True)

SECTORS = ["xle", "xlf", "xlk", "xlu", "xlv", "xli", "xlp", "xly", "xlb", "xlre", "xlc"]

CRISES = [
    ("Dot-com", "2000-03-24", "2002-10-09"),
    ("GFC", "2007-10-09", "2009-03-09"),
    ("COVID", "2020-02-19", "2020-03-23"),
    ("2022 bear", "2022-01-03", "2022-10-12"),
]
BREAKERS = ["1997-10-27", "2020-03-09", "2020-03-12", "2020-03-16", "2020-03-18"]


# ---------- helpers ----------
def load(name):
    df = pd.read_parquet(f"{DATA}/{name}.parquet")
    df.index = pd.to_datetime(df.index)
    return df


def expanding_pct(s):
    """Percentile rank of each value vs all history up to that date (no lookahead)."""
    v = s.values.astype(float)
    n = len(v)
    out = np.full(n, np.nan)
    arr = np.empty(n)
    m = 0
    for i, x in enumerate(v):
        if np.isnan(x):
            continue
        pos = np.searchsorted(arr[:m], x)
        if pos < m:
            arr[pos + 1 : m + 1] = arr[pos:m]
        arr[pos] = x
        m += 1
        out[i] = pos / m if m > 1 else 0.5
    return pd.Series(out, index=s.index)


def rv(close, window):
    r = np.log(close / close.shift(1))
    return r.rolling(window).std() * np.sqrt(252) * 100


def drawdown(close):
    ath = close.cummax()
    return (close / ath - 1) * 100


def main():
    px = {
        n: load(n)["close"]
        for n in [
            "sp500",
            "vix",
            "vxv3m",
            "spy",
            "hyg",
            "lqd",
            "tlt",
            "ief",
            "gld",
            "rsp",
            "iwm",
            "tnx",
            "irx",
            "qqq",
            "efa",
            "shy",
        ]
        + SECTORS
    }
    spy = px["spy"].rename("spy")
    idx = spy.index
    P = pd.DataFrame(index=idx)
    P["spy"] = spy

    # ---- volatility ----
    vix = px["vix"].reindex(idx).ffill()
    vx3 = px["vxv3m"].reindex(idx).ffill()
    P["vix"] = vix
    P["vix3m"] = vx3
    P["term_struct"] = vix / vx3  # <1 = backwardation = stress
    P["rv21"] = rv(spy, 21)
    P["rv63"] = rv(spy, 63)
    P["rv252"] = rv(spy, 252)
    P["volofvol"] = vix.rolling(21).std()
    P["vrp"] = vix**2 - P["rv21"] ** 2  # variance risk premium

    # ---- correlation ----
    sec_rets = pd.DataFrame({s: np.log(px[s] / px[s].shift(1)) for s in SECTORS})
    # avg pairwise correlation, 63d rolling
    corr = sec_rets.rolling(63).corr()
    vals = []
    for d in sec_rets.index:
        try:
            c = corr.loc[d]
            m = c.values
            vals.append(np.nanmean(m[np.triu_indices(len(m), 1)]))
        except KeyError:
            vals.append(np.nan)
    P["sector_corr"] = pd.Series(vals, index=sec_rets.index).reindex(idx)
    P["spy_tlt_corr"] = np.log(spy / spy.shift(1)).rolling(63).corr(np.log(px["tlt"] / px["tlt"].shift(1))).reindex(idx)

    # ---- credit ----
    hyg, lqd = px["hyg"].reindex(idx).ffill(), px["lqd"].reindex(idx).ffill()
    P["hyg_lqd"] = hyg / lqd
    P["credit_stress"] = lqd / hyg  # flight-to-quality gauge
    P["hyg_dd"] = drawdown(hyg)
    P["hyg_spy"] = hyg / spy

    # ---- trend ----
    for w in (20, 50, 200):
        P[f"spy_ma{w}"] = spy.rolling(w).mean()
        P[f"spy_vs_ma{w}"] = (spy / P[f"spy_ma{w}"] - 1) * 100
    P["spy_dd"] = drawdown(spy)

    # ---- breadth ----
    P["rsp_spy"] = px["rsp"].reindex(idx).ffill() / spy  # equal vs cap weight
    P["iwm_spy"] = px["iwm"].reindex(idx).ffill() / spy  # small vs large
    P["sector_disp"] = sec_rets.reindex(idx).std(axis=1) * 100  # cross-sectional disp
    sec_mom = sec_rets.reindex(idx).rolling(126).mean()
    P["sector_mom_disp"] = sec_mom.std(axis=1) * 100

    # ---- macro ----
    P["tnx"] = px["tnx"].reindex(idx).ffill()
    P["curve"] = P["tnx"] - px["irx"].reindex(idx).ffill()  # 10Y - 3M
    P["tlt_ief"] = px["tlt"].reindex(idx).ffill() / px["ief"].reindex(idx).ffill()

    # ---- momentum ----
    P["spy_12_1"] = (spy / spy.shift(21) - 1) * 100  # 12m skip 1m, pct
    P["spy_mom252"] = np.log(spy / spy.shift(252))

    # ---- liquidity ----
    vol = load("spy")["volume"].reindex(idx)
    P["spy_volz"] = (vol - vol.rolling(63).mean()) / vol.rolling(63).std()
    spret = np.log(spy / spy.shift(1)).abs()
    P["amihud"] = (spret / vol.replace(0, np.nan)).rolling(21).mean() * 1e9

    # ---- sentiment ----
    P["qqq_spy"] = px["qqq"].reindex(idx).ffill() / spy

    # ---- composite (expanding percentiles of stress) ----
    stress = pd.DataFrame(index=idx)
    stress["vix_p"] = expanding_pct(P["vix"])
    stress["ts_p"] = expanding_pct(P["term_struct"])
    stress["rv21_p"] = expanding_pct(P["rv21"])
    stress["dd_p"] = expanding_pct(-P["spy_dd"])  # deeper dd = more stress
    stress["corr_p"] = expanding_pct(P["sector_corr"])
    stress["credit_p"] = expanding_pct(P["credit_stress"])
    stress["trend_p"] = expanding_pct(-P["spy_vs_ma200"])  # further below MA = stress
    w = {"vix_p": 0.25, "ts_p": 0.15, "rv21_p": 0.15, "dd_p": 0.15, "corr_p": 0.10, "credit_p": 0.10, "trend_p": 0.10}
    # renormalize over available components (credit starts 2007) — transparent, no fill
    num = sum(stress[k].fillna(0) * v for k, v in w.items())
    den = sum(stress[k].notna() * v for k, v in w.items()).replace(0, np.nan)
    P["regime_score"] = (num / den) * 100
    stress.to_parquet(f"{OUT}/regime_components.parquet")  # transparency: component pcts

    def band(x):
        if pd.isna(x):
            return "neutral"
        if x < 25:
            return "risk-on"
        if x < 50:
            return "neutral"
        if x < 75:
            return "caution"
        return "crisis"

    P["regime"] = P["regime_score"].apply(band)

    P.to_parquet(f"{OUT}/regime_panel.parquet")

    # ---- current snapshot ----
    last = P.iloc[-1]
    cur = {
        "as_of": str(P.index[-1].date()),
        "regime_score": round(float(last["regime_score"]), 1),
        "regime": last["regime"],
        "vix": round(float(last["vix"]), 2),
        "vix_pct": round(float(stress["vix_p"].iloc[-1]) * 100, 1),
        "term_struct": round(float(last["term_struct"]), 3),
        "rv21": round(float(last["rv21"]), 1),
        "rv21_pct": round(float(stress["rv21_p"].iloc[-1]) * 100, 1),
        "sector_corr": round(float(last["sector_corr"]), 3),
        "spy_tlt_corr": round(float(last["spy_tlt_corr"]), 3),
        "hyg_lqd": round(float(last["hyg_lqd"]), 3),
        "spy_dd": round(float(last["spy_dd"]), 2),
        "spy_vs_ma200": round(float(last["spy_vs_ma200"]), 2),
        "spy_vs_ma50": round(float(last["spy_vs_ma50"]), 2),
        "rsp_spy": round(float(last["rsp_spy"]), 3),
        "tnx": round(float(last["tnx"]), 2),
        "curve_10y_3m": round(float(last["curve"]), 2),
        "spy_12_1": round(float(last["spy_12_1"]), 1),
        "spy_volz": round(float(last["spy_volz"]), 2),
        "vrp": round(float(last["vrp"]), 1),
        "spy": round(float(last["spy"]), 2),
    }
    json.dump(cur, open(f"{OUT}/current.json", "w"), indent=2)
    print("current:", json.dumps(cur, indent=1)[:600])

    # ================= ALGORITHMS =================
    # 1) Collective panic: fraction of sectors down on the day
    frac_down = (sec_rets.reindex(idx) < 0).mean(axis=1)
    panic = (frac_down >= 0.9).astype(int)  # >=10 of 11 sectors down
    jump = (np.log(spy / spy.shift(1)).abs() >= 0.025).astype(int)  # BBD 2.5% jump
    A1 = pd.DataFrame({"frac_down": frac_down, "panic": panic, "jump": jump}, index=idx)
    A1.to_parquet(f"{OUT}/algo_panic.parquet")
    # stats
    pj = A1[A1.panic == 1]
    nj = len(pj)
    hits = int(((pj["jump"].rolling(6, min_periods=1).max()) == 1).sum())  # jump within 5d after
    print(f"panic days: {nj}, with a +-2.5% jump within 5d after: {hits}")

    # 2) Moreira-Muir vol timing: w = target / rv21(lagged), cap [0,1.5]
    r1 = np.log(spy / spy.shift(1))
    target = P["rv252"].median()
    wgt = (target / P["rv21"].shift(1)).clip(0, 1.5).fillna(1.0)
    er = (wgt * r1).fillna(0)
    strat = np.exp(er.cumsum())
    bh = np.exp(r1.fillna(0).cumsum())
    A2 = pd.DataFrame({"weight": wgt, "vol_timed": strat / strat.iloc[0], "buy_hold": bh / bh.iloc[0]}, index=idx)
    A2.to_parquet(f"{OUT}/algo_voltime.parquet")
    yrs = (idx[-1] - idx[0]).days / 365.25
    c1, c2 = strat.iloc[-1] / strat.iloc[0], bh.iloc[-1] / bh.iloc[0]
    dd1 = (strat / strat.cummax() - 1).min()
    dd2 = (bh / bh.cummax() - 1).min()
    print(
        f"vol-timing CAGR {c1 ** (1 / yrs) - 1:.2%} dd {dd1:.1%} | buy-hold CAGR {c2 ** (1 / yrs) - 1:.2%} dd {dd2:.1%}"
    )

    # 3) 2-state Gaussian HMM on monthly log returns (simple EM)
    mret = np.log(spy.resample("ME").last()).diff().dropna()
    x = mret.values
    n = len(x)
    np.random.default_rng(0)
    mu = np.array([x[x > 0].mean(), x[x < 0].mean()])
    sd = np.array([x.std(), x.std() * 1.5])
    pi = np.array([0.9, 0.1])
    A = np.array([[0.95, 0.05], [0.2, 0.8]])

    def gauss(x, mu, sd):
        return np.exp(-0.5 * ((x - mu) / sd) ** 2) / (sd * np.sqrt(2 * np.pi))

    for _ in range(200):
        e = np.stack([gauss(x, mu[k], sd[k]) for k in range(2)], 1)
        al = np.zeros((n, 2))
        al[0] = pi * e[0]
        al[0] /= al[0].sum()
        for t in range(1, n):
            al[t] = (al[t - 1] @ A) * e[t]
            al[t] /= al[t].sum()
        be = np.zeros((n, 2))
        be[-1] = 1
        for t in range(n - 2, -1, -1):
            be[t] = A @ (e[t + 1] * be[t + 1])
            be[t] /= be[t].sum()
        ga = al * be
        ga /= ga.sum(1, keepdims=True)
        xi = np.zeros((n - 1, 2, 2))
        for t in range(n - 1):
            xi[t] = (al[t][:, None] * A) * (e[t + 1] * be[t + 1])[None, :]
            xi[t] /= xi[t].sum()
        pi = ga[0] / ga[0].sum()
        A = xi.sum(0)
        A /= A.sum(1, keepdims=True)
        for k in range(2):
            mu[k] = (ga[:, k] * x).sum() / ga[:, k].sum()
            sd[k] = np.sqrt((ga[:, k] * (x - mu[k]) ** 2).sum() / ga[:, k].sum())
    bear = 1 if mu[1] < mu[0] else 0
    A3 = pd.DataFrame({"bear_prob": ga[:, bear]}, index=mret.index)
    A3.to_parquet(f"{OUT}/algo_hmm.parquet")
    print(f"HMM states: bull mu={mu[1 - bear]:.3%} sd={sd[1 - bear]:.3%} | bear mu={mu[bear]:.3%} sd={sd[bear]:.3%}")
    print("DONE")


if __name__ == "__main__":
    main()
