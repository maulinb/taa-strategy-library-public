"""Refined full-library ranking: dedupe, exclude crypto, correlations, diverse-set selection."""

import os
import numpy as np
import pandas as pd

REPO = os.path.expanduser("~/workspace/taa-repo")
OUT = os.path.join(REPO, "research/algo_ranking")
os.makedirs(OUT, exist_ok=True)

df = pd.read_csv(os.path.join(REPO, "data/final_summary_report.csv"), low_memory=False)
df["Start"] = pd.to_datetime(df["Start"])
df["End"] = pd.to_datetime(df["End"])
df["years"] = (df["End"] - df["Start"]).dt.days / 365.25
df = df[(df["years"] >= 3) & (df["CAGR"].abs() < 2.0) & (df["Sharpe"].abs() < 5)].copy()
# exclude crypto (standing rule)
crypto = df["Strategy"].str.contains("Btc|btc|Crypto|crypto|BTC", na=False) | df["File"].str.contains(
    "btc|crypto", na=False
)
print(f"crypto rows excluded: {crypto.sum()}")
df = df[~crypto].copy()
# dedupe: keep best-Sharpe row per Strategy
df = df.sort_values("Sharpe", ascending=False).drop_duplicates(subset=["Strategy"]).copy()
print(f"unique strategies: {len(df)}")
long = df[df["years"] >= 10].copy()
print(f">=10y: {len(long)}")

# ---- top 20 by Sharpe
top20 = long.sort_values("Sharpe", ascending=False).head(20)
top20[["Strategy", "File", "Start", "CAGR", "Sharpe", "MaxDD", "Vol", "Current_Composition"]].to_csv(
    os.path.join(OUT, "top20_sharpe.csv"), index=False
)
print("\n=== TOP 20 BY SHARPE ===")
print(top20[["Strategy", "CAGR", "Sharpe", "MaxDD"]].to_string())

# ---- defensive characteristics: crisis behavior from stored curves
curves = pd.read_parquet(os.path.join(REPO, "data/equity_curves.parquet"))
CRISES = {
    "gfc": ("2007-10-09", "2009-03-09"),
    "covid": ("2020-02-19", "2020-03-23"),
    "bear2022": ("2022-01-03", "2022-10-12"),
}


def wret(c, s, e):
    seg = c.loc[pd.to_datetime(s) : pd.to_datetime(e)].dropna()
    return seg.iloc[-1] / seg.iloc[0] - 1.0 if len(seg) > 1 else np.nan


rows = []
for _, r in top20.iterrows():
    nm = r["Strategy"]
    if nm not in curves.columns:
        rows.append({"strategy": nm, "has_curve": False})
        continue
    c = curves[nm].dropna()
    d = {"strategy": nm, "has_curve": True}
    for k, (s, e) in CRISES.items():
        d[k] = wret(c, s, e)
    # defensive marker: protected (lost < half of SPY's loss) in >=2 of 3 crises?
    spy_loss = {"gfc": -0.55, "covid": -0.34, "bear2022": -0.25}
    prot = sum(1 for k in CRISES if pd.notna(d[k]) and d[k] > spy_loss[k] / 2)
    d["crises_protected"] = prot
    rows.append(d)
cr = pd.DataFrame(rows)
cr.to_csv(os.path.join(OUT, "top20_crisis.csv"), index=False)
print("\n=== CRISIS BEHAVIOR (top20) ===")
print(cr.to_string())

# ---- non-obvious standouts: Sharpe>1.0, MaxDD>-0.20, not a famous family
famous_pat = "HAA|BAA|VAA|PAA|DAA|FAA|GEM|GTAA|Faber|Antonacci|Keller"
stand = (
    long[(long["Sharpe"] > 1.0) & (long["MaxDD"] > -0.20) & (~long["Strategy"].str.contains(famous_pat, na=False))]
    .sort_values("Sharpe", ascending=False)
    .head(20)
)
stand[["Strategy", "File", "Start", "CAGR", "Sharpe", "MaxDD"]].to_csv(os.path.join(OUT, "standouts.csv"), index=False)
print("\n=== NON-OBVIOUS STANDOUTS (Sharpe>1, MaxDD>-20%, not famous) ===")
print(stand[["Strategy", "CAGR", "Sharpe", "MaxDD"]].to_string())

# ---- correlations among top candidates for diversity
pool = list(top20["Strategy"]) + list(stand["Strategy"].head(10))
pool = [p for p in pool if p in curves.columns]
pool = list(dict.fromkeys(pool))
print(f"\ncorrelation pool: {len(pool)}")
rets = curves[pool].pct_change().dropna(how="all")
# monthly resample for stability
mrets = rets.resample("ME").apply(lambda x: (1 + x).prod() - 1)
corr = mrets.corr()
corr.to_csv(os.path.join(OUT, "candidate_correlations.csv"))
# show highest correlations (redundancy flags)
pairs = []
for i in range(len(pool)):
    for j in range(i + 1, len(pool)):
        pairs.append((pool[i], pool[j], corr.iloc[i, j]))
pairs = sorted(pairs, key=lambda x: -abs(x[2]))[:15]
print("\n=== HIGHEST CORRELATIONS (redundancy flags) ===")
for a, b, v in pairs:
    print(f"{v:+.2f}  {a[:45]}  <->  {b[:45]}")
pd.DataFrame(pairs, columns=["a", "b", "corr"]).to_csv(os.path.join(OUT, "redundancy_flags.csv"), index=False)
print("\nDONE")
