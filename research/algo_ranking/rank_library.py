"""Full-library ranking: all strategies/modes by risk-adjusted returns, crisis behavior, consistency.

Sources:
  data/final_summary_report.csv  (828 strategy-mode rows: CAGR, Sharpe, MaxDD, Start, End, ...)
  data/equity_curves.parquet     (503 stored equity curves, 1980-01-02 -> 2026-10-31)

Outputs (research/algo_ranking/):
  top_by_sharpe.csv, top_by_cagr.csv, top_by_maxdd.csv
  crisis_behavior.csv   (GFC / COVID / 2022 / 2018Q4 / 2015-16 returns per top candidate)
  consistency.csv       (% positive rolling 5y windows)
  composite_ranking.csv (all metrics in one table)
"""

import os
import numpy as np
import pandas as pd

REPO = os.path.expanduser("~/workspace/taa-repo")
OUT = os.path.join(REPO, "research/algo_ranking")
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------- load summary
df = pd.read_csv(os.path.join(REPO, "data/final_summary_report.csv"), low_memory=False)
df["Start"] = pd.to_datetime(df["Start"])
df["End"] = pd.to_datetime(df["End"])
df["years"] = (df["End"] - df["Start"]).dt.days / 365.25
# sanity: drop degenerate rows (no history or absurd values)
df = df[(df["years"] >= 3) & (df["CAGR"].abs() < 2.0) & (df["Sharpe"].abs() < 5)].copy()
print(f"rows after sanity filter: {len(df)}")

# ------------------------------------------------------- basic rankings (>=10y history)
long = df[df["years"] >= 10].copy()
print(f"rows with >=10y history: {len(long)}")

long["key"] = long["Strategy"] + "  [" + long["File"] + "]"

top_sharpe = long.sort_values("Sharpe", ascending=False).head(40)
top_cagr = long.sort_values("CAGR", ascending=False).head(40)
top_maxdd = long.sort_values("MaxDD", ascending=False).head(40)  # MaxDD is negative; closest to 0 best

for name, t in [("top_by_sharpe", top_sharpe), ("top_by_cagr", top_cagr), ("top_by_maxdd", top_maxdd)]:
    t[["Strategy", "File", "Start", "End", "CAGR", "Sharpe", "MaxDD", "Vol", "Current_Composition"]].to_csv(
        os.path.join(OUT, f"{name}.csv"), index=False
    )

# ------------------------------------------------------- equity curves for top candidates
curves = pd.read_parquet(os.path.join(REPO, "data/equity_curves.parquet"))
print(f"curves: {curves.shape}")

# map summary rows -> curve columns: parquet cols look like 'Strategy [mode]'
# final_summary_report 'Strategy' col already includes mode, e.g. 'AdaptiveAssetAllocation [extended]'
cand_names = pd.unique(pd.concat([top_sharpe["Strategy"], top_cagr["Strategy"], top_maxdd["Strategy"]]))
print(f"unique candidates: {len(cand_names)}")
avail = [c for c in cand_names if c in curves.columns]
missing = [c for c in cand_names if c not in curves.columns]
print(f"with curves: {len(avail)}, missing: {len(missing)}")
if missing:
    pd.Series(missing, name="strategy").to_csv(os.path.join(OUT, "missing_curves.csv"), index=False)

# ------------------------------------------------------- crisis windows
CRISES = {
    "tech_bust": ("2000-03-24", "2002-10-09"),
    "gfc": ("2007-10-09", "2009-03-09"),
    "covid": ("2020-02-19", "2020-03-23"),
    "bear2022": ("2022-01-03", "2022-10-12"),
    "q4_2018": ("2018-09-20", "2018-12-24"),
    "corr_2015": ("2015-05-21", "2016-02-11"),
}
# rallies (V-shaped recoveries) for rally-capture
RALLIES = {
    "covid_rebound": ("2020-03-23", "2020-08-18"),  # trough -> new high
    "gfc_rebound": ("2009-03-09", "2010-04-23"),  # trough -> +70%
    "2018_rebound": ("2018-12-24", "2019-04-30"),
    "2022_rebound": ("2022-10-12", "2023-07-31"),
}


def window_ret(curve, start, end):
    """Total return of equity curve over [start, end], NaN-safe."""
    s = pd.to_datetime(start)
    e = pd.to_datetime(end)
    seg = curve.loc[s:e].dropna()
    if len(seg) < 2:
        return np.nan
    return seg.iloc[-1] / seg.iloc[0] - 1.0


rows = []
for name in avail:
    c = curves[name].dropna()
    if len(c) < 60:
        continue
    r = {"strategy": name}
    for k, (s, e) in CRISES.items():
        r[f"crisis_{k}"] = window_ret(c, s, e)
    for k, (s, e) in RALLIES.items():
        r[f"rally_{k}"] = window_ret(c, s, e)
    # consistency: % of rolling 5y (1260 trading-day) windows with positive total return
    rets = c.pct_change()
    n = len(c)
    wins, pos = 0, 0
    step = 63  # quarterly step to keep it fast
    for i in range(1260, n, step):
        w = c.iloc[i - 1260 : i]
        if w.isna().any():
            continue
        wins += 1
        if w.iloc[-1] / w.iloc[0] - 1.0 > 0:
            pos += 1
    r["consistency_5y"] = pos / wins if wins else np.nan
    r["n_5y_windows"] = wins
    rows.append(r)

crisis_df = pd.DataFrame(rows)
crisis_df.to_csv(os.path.join(OUT, "crisis_behavior.csv"), index=False)
print(f"crisis rows: {len(crisis_df)}")

# ------------------------------------------------------- composite table
base = long[long["Strategy"].isin(avail)].copy()
m = base.merge(crisis_df, left_on="Strategy", right_on="strategy", how="left")
m = m[
    [
        "Strategy",
        "File",
        "Start",
        "End",
        "CAGR",
        "Sharpe",
        "MaxDD",
        "Vol",
        "consistency_5y",
        "crisis_tech_bust",
        "crisis_gfc",
        "crisis_covid",
        "crisis_bear2022",
        "crisis_q4_2018",
        "crisis_corr_2015",
        "rally_covid_rebound",
        "rally_gfc_rebound",
        "rally_2018_rebound",
        "rally_2022_rebound",
        "Current_Composition",
    ]
]
m.to_csv(os.path.join(OUT, "composite_ranking.csv"), index=False)

# composite score: z-score blend of Sharpe (+), -MaxDD (+), crisis_gfc (+), crisis_covid (+), consistency (+)
z = m.copy()
for col, sign in [
    ("Sharpe", 1),
    ("MaxDD", 1),
    ("crisis_gfc", 1),
    ("crisis_covid", 1),
    ("consistency_5y", 1),
    ("CAGR", 1),
]:
    v = z[col]
    mu, sd = v.mean(skipna=True), v.std(skipna=True)
    z[f"z_{col}"] = sign * (v - mu) / (sd if sd else 1)
z["composite"] = z[[c for c in z.columns if c.startswith("z_")]].mean(axis=1, skipna=True)
z = z.sort_values("composite", ascending=False)
z[["Strategy", "CAGR", "Sharpe", "MaxDD", "consistency_5y", "crisis_gfc", "crisis_covid", "composite"]].head(30).to_csv(
    os.path.join(OUT, "top_composite.csv"), index=False
)
print("top composite:")
print(z[["Strategy", "CAGR", "Sharpe", "MaxDD", "composite"]].head(15).to_string())
print("\nDONE")
