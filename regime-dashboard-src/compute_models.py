"""Model comparison: do fancy regime models beat simple canary rules out-of-sample?

Train window: 1995-2004. Evaluation: 2005-10-09 -> 2026-10-09 (strictly OOS).
Contenders (1 = risk-off):
  simple_vix30   : VIX > 30
  simple_vixp80  : VIX expanding-percentile > 0.80
  simple_ma200   : SPY < 200-day MA
  composite50    : composite regime score >= 50
  hmm_bear       : daily 2-state Gaussian HMM, P(bear) > 0.5 (EM on train, forward-filter OOS)
  gmm_stress     : GMM(3) on [rv21, vix, sector_corr, credit_stress] (train-fit, OOS predict);
                   stress = cluster with highest mean rv21
  ewma_vol       : RiskMetrics EWMA vol > 1.5x its trailing 252d median
  voltime        : Moreira-Muir continuous weight (for backtest only)

Metrics per method: crisis hit-rate, false-positive rate, # of round-trips,
timing backtest (risk-off -> SHY, 1-day lag) CAGR/Sharpe/MaxDD vs buy-hold.

Outputs: output/models.parquet, output/model_stats.json
"""

import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.expanduser("~/workspace/regime-dashboard"))
from compute_indicators import expanding_pct
from sklearn.mixture import GaussianMixture

BASE = os.path.expanduser("~/workspace/regime-dashboard")
OUT = f"{BASE}/output"
CRISES = [
    ("2000-03-24", "2002-10-09"),
    ("2007-10-09", "2009-03-09"),
    ("2020-02-19", "2020-03-23"),
    ("2022-01-03", "2022-10-12"),
]
TRAIN_END = "2004-12-31"


def gauss(x, mu, sd):
    return np.exp(-0.5 * ((x - mu) / sd) ** 2) / (sd * np.sqrt(2 * np.pi) + 1e-12)


def hmm_em(x, n_iter=200, seed=0):
    np.random.default_rng(seed)
    n = len(x)
    mu = np.array([x[x > 0].mean(), x[x < 0].mean()])
    sd = np.array([x.std(), x.std() * 1.5])
    pi = np.array([0.9, 0.1])
    A = np.array([[0.97, 0.03], [0.1, 0.9]])
    for _ in range(n_iter):
        e = np.stack([gauss(x, mu[k], sd[k]) for k in range(2)], 1)
        al = np.zeros((n, 2))
        al[0] = pi * e[0]
        al[0] /= al[0].sum()
        for t in range(1, n):
            al[t] = (al[t - 1] @ A) * e[t]
            s = al[t].sum()
            al[t] /= s if s > 0 else 1
        be = np.zeros((n, 2))
        be[-1] = 1
        for t in range(n - 2, -1, -1):
            be[t] = A @ (e[t + 1] * be[t + 1])
            s = be[t].sum()
            be[t] /= s if s > 0 else 1
        ga = al * be
        ga /= ga.sum(1, keepdims=True).clip(min=1e-12)
        xi = np.zeros((n - 1, 2, 2))
        for t in range(n - 1):
            xi[t] = (al[t][:, None] * A) * (e[t + 1] * be[t + 1])[None, :]
            xi[t] /= xi[t].sum().clip(min=1e-12)
        pi = ga[0] / ga[0].sum()
        A = xi.sum(0)
        A /= A.sum(1, keepdims=True).clip(min=1e-12)
        for k in range(2):
            mu[k] = (ga[:, k] * x).sum() / ga[:, k].sum().clip(min=1e-12)
            sd[k] = np.sqrt((ga[:, k] * (x - mu[k]) ** 2).sum() / ga[:, k].sum().clip(min=1e-12))
    bear = 1 if mu[1] < mu[0] else 0
    return mu, sd, A, pi, bear


def hmm_forward(x, mu, sd, A, pi):
    n = len(x)
    al = np.zeros((n, 2))
    e = np.stack([gauss(x, mu[k], sd[k]) for k in range(2)], 1)
    al[0] = pi * e[0]
    al[0] /= al[0].sum().clip(min=1e-12)
    for t in range(1, n):
        al[t] = (al[t - 1] @ A) * e[t]
        s = al[t].sum()
        al[t] /= s if s > 0 else 1
    return al / al.sum(1, keepdims=True).clip(min=1e-12)


def main():
    P = pd.read_parquet(f"{OUT}/regime_panel.parquet")
    P.index = pd.to_datetime(P.index)
    A2 = pd.read_parquet(f"{OUT}/algo_voltime.parquet")
    A2.index = pd.to_datetime(A2.index)
    shy = pd.read_parquet(f"{BASE}/data/shy.parquet")["close"]
    shy.index = pd.to_datetime(shy.index)
    idx = P.index
    tr = idx <= TRAIN_END
    M = pd.DataFrame(index=idx)
    M["spy"] = P["spy"]
    vix, rv21 = P["vix"], P["rv21"]

    M["simple_vix30"] = (vix > 30).astype(int)
    # expanding percentile computed on full history is fine for a rule (no fitted params)
    M["simple_vixp80"] = (expanding_pct(vix) > 0.80).astype(int)
    M["simple_ma200"] = (P["spy"] < P["spy_ma200"]).astype(int)
    M["composite50"] = (P["regime_score"] >= 50).astype(int)

    # HMM: train 1995-2004, forward-filter after
    r = np.log(P["spy"] / P["spy"].shift(1))
    xtr = r[tr].dropna().values
    mu, sd, A, pi, bear = hmm_em(xtr)
    alp = hmm_forward(r.fillna(0).values, mu, sd, A, pi)
    M["hmm_bearprob"] = pd.Series(alp[:, bear], index=idx)
    M["hmm_bear"] = (M["hmm_bearprob"] > 0.5).astype(int)
    print(f"HMM train fit: bull mu={mu[1 - bear]:.3%}/sd={sd[1 - bear]:.3%} bear mu={mu[bear]:.3%}/sd={sd[bear]:.3%}")

    # GMM on features: train-fit, OOS predict (3 feats have history from 1999; credit from 2007)
    feats = pd.DataFrame({"rv21": rv21, "vix": vix, "corr": P["sector_corr"]}).dropna()
    ftr = feats[(feats.index > "1999-12-31") & (feats.index <= TRAIN_END)]
    mu_f, sd_f = ftr.mean(), ftr.std()
    g = GaussianMixture(3, random_state=0, n_init=10).fit((ftr - mu_f) / sd_f)
    lab = pd.Series(g.predict((feats - mu_f) / sd_f), index=feats.index)
    stress_cl = feats.groupby(lab)["rv21"].mean().idxmax()
    M["gmm_stress"] = (lab == stress_cl).astype(int).reindex(idx).fillna(0).astype(int)
    print(
        "GMM cluster mean rv21:", feats.groupby(lab)["rv21"].mean().round(1).to_dict(), "-> stress cluster", stress_cl
    )

    # EWMA vol regime
    lam = 0.94
    e2 = r.fillna(0) ** 2
    ewma = e2.ewm(alpha=1 - lam, adjust=False).mean()
    ewma_vol = np.sqrt(ewma * 252) * 100
    M["ewma_vol"] = (ewma_vol > 1.5 * ewma_vol.rolling(252).median()).astype(int)

    M.to_parquet(f"{OUT}/models.parquet")

    # ---- OOS evaluation (2005 -> ) ----
    ev = idx > TRAIN_END
    crisis = pd.Series(False, index=idx)
    for a, b in CRISES:
        crisis |= (idx >= a) & (idx <= b)
    crisis = crisis & ev
    spy_r = r.fillna(0)
    shy_r = np.log(shy / shy.shift(1)).reindex(idx).fillna(0)
    yrs = ((idx[ev][-1] - idx[ev][0]).days) / 365.25
    bh = np.exp(spy_r[ev].cumsum())

    def stats(s):
        s = s[ev]
        pos = s.shift(1).fillna(0)
        er = pd.Series(np.where(pos == 1, shy_r[ev], spy_r[ev]), index=idx[ev])
        eq = np.exp(er.cumsum())
        cagr = eq.iloc[-1] ** (1 / yrs) - 1
        dd = (eq / eq.cummax() - 1).min()
        vol = er.std() * np.sqrt(252)
        trips = int((s.diff() == 1).sum())
        return {
            "cagr": round(float(cagr), 4),
            "sharpe": round(float((cagr - 0.02) / vol), 3) if vol > 0 else 0,
            "maxdd": round(float(dd), 4),
            "hit": round(float(s[crisis].mean()), 3),
            "fp": round(float(s[~crisis & ev].mean()), 3),
            "roundtrips": trips,
        }

    methods = ["simple_vix30", "simple_vixp80", "simple_ma200", "composite50", "hmm_bear", "gmm_stress", "ewma_vol"]
    out = {k: stats(M[k]) for k in methods}
    # vol-timing continuous OOS
    w = A2["weight"][ev]
    er = w.shift(1).fillna(1) * spy_r[ev]
    eq = np.exp(er.cumsum())
    cagr = eq.iloc[-1] ** (1 / yrs) - 1
    dd = (eq / eq.cummax() - 1).min()
    out["voltime"] = {
        "cagr": round(float(cagr), 4),
        "sharpe": round(float((cagr - 0.02) / (er.std() * np.sqrt(252))), 3),
        "maxdd": round(float(dd), 4),
    }
    out["buy_hold_oos"] = {
        "cagr": round(float(bh.iloc[-1] ** (1 / yrs) - 1), 4),
        "maxdd": round(float((bh / bh.cummax() - 1).min()), 4),
    }
    json.dump(out, open(f"{OUT}/model_stats.json", "w"), indent=2)
    print(json.dumps(out, indent=1))
    print("DONE")


if __name__ == "__main__":
    main()
