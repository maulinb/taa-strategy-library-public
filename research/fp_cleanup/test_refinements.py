"""
Test false-positive refinements within the 10-algo blend framework.

Baseline:
- w_i = hit_rate x (1 - fp_rate) x protection_depth
- Unanimity multiplier: >80% -> 1.5, >50% -> 1.2, >30% -> 1.0, <30% -> 0.8
- Score = 100 x multiplier x sum(w_i x defensive_i) / sum(w_i)
- Binary: Score >= 50 -> defensive

Refinements:
1. Raise unanimity thresholds
2. Persistence (2+ months)
3. Tune protection_depth to favor low-FP algos
4. Simple 7 confirmation gate
"""

import pandas as pd
import numpy as np
import warnings

warnings.filterwarnings('ignore')

# ------------------------------------------------------------------
# Load
# ------------------------------------------------------------------
sig_df = pd.read_csv('/tmp/algo_signals.csv', index_col=0, parse_dates=True)
stats_df = pd.read_csv('/tmp/algo_stats.csv', index_col=0)
crisis = pd.read_csv('/tmp/crisis.csv', index_col=0, parse_dates=True).iloc[:, 0]
crisis.index = pd.to_datetime(crisis.index)

# Align
idx = sig_df.index
crisis = crisis.reindex(idx).fillna(0).astype(int)

# Handle NaNs in signals (forward fill, then fill 0)
sig = sig_df.fillna(0)

# ------------------------------------------------------------------
# Baseline weights
# ------------------------------------------------------------------
w = {}
for algo in sig.columns:
    r = stats_df.loc[algo]
    # protection_depth can be NaN; use max(depth, 0.1)
    depth = r['protection_depth'] if pd.notna(r['protection_depth']) else 0.1
    depth = max(depth, 0.1)
    w[algo] = r['hit_rate'] * (1 - r['fp_rate']) * depth

w = pd.Series(w)
w = w / w.sum()  # normalize
print("Baseline weights:")
print(w.round(3).sort_values(ascending=False).to_string())
print()


def unanimity_multiplier(pct_defensive):
    """Baseline unanimity multiplier"""
    m = pd.Series(0.8, index=pct_defensive.index)
    m[pct_defensive > 0.30] = 1.0
    m[pct_defensive > 0.50] = 1.2
    m[pct_defensive > 0.80] = 1.5
    return m


def compute_score(sig, w, mult_fn=unanimity_multiplier):
    """Compute blend score 0-100"""
    weighted = (sig * w).sum(axis=1)
    pct_def = sig.mean(axis=1)  # fraction of algos defensive
    mult = mult_fn(pct_def)
    score = 100 * mult * weighted  # w already normalized, weighted in [0,1]
    return score.clip(0, 100), pct_def


def evaluate(binary_signal, crisis, label):
    """Report hit rate, FP rate, and crisis stats"""
    s = binary_signal.reindex(crisis.index).fillna(0).astype(int)
    c = crisis
    hit = s[c == 1].mean() if (c == 1).sum() > 0 else np.nan
    fp = s[c == 0].mean() if (c == 0).sum() > 0 else np.nan
    n_sig = int(s.sum())
    # Precision: P(crisis | signal)
    prec = c[s == 1].mean() if n_sig > 0 else np.nan
    return {'label': label, 'hit_rate': hit, 'fp_rate': fp, 'precision': prec, 'n_signals': n_sig}


results = []

# ------------------------------------------------------------------
# BASELINE
# ------------------------------------------------------------------
score_base, pct_def = compute_score(sig, w)
binary_base = (score_base >= 50).astype(int)
results.append(evaluate(binary_base, crisis, 'Baseline (score>=50)'))
print(f"Baseline: score mean={score_base.mean():.1f}, max={score_base.max():.1f}")


# ------------------------------------------------------------------
# REFINEMENT 1: Raise unanimity thresholds
# ------------------------------------------------------------------
# 1a: Stricter multiplier — require >60% for any boost
def mult_strict(pct):
    m = pd.Series(0.7, index=pct.index)  # penalize low agreement more
    m[pct > 0.40] = 1.0
    m[pct > 0.60] = 1.2
    m[pct > 0.85] = 1.5
    return m


score_s1, _ = compute_score(sig, w, mult_strict)
results.append(evaluate((score_s1 >= 50).astype(int), crisis, 'R1a: Stricter unanimity'))

# 1b: Higher score threshold (score >= 65 instead of 50)
results.append(evaluate((score_base >= 65).astype(int), crisis, 'R1b: Score>=65'))
results.append(evaluate((score_base >= 75).astype(int), crisis, 'R1c: Score>=75'))

# ------------------------------------------------------------------
# REFINEMENT 2: Persistence (signal must hold 2+ months)
# ------------------------------------------------------------------
# 2a: Binary signal must be on for 2 consecutive months
pers2 = (binary_base.rolling(2, min_periods=2).sum() == 2).astype(int)
results.append(evaluate(pers2, crisis, 'R2a: Persist 2m'))

# 2b: Must be on for 3 consecutive months
pers3 = (binary_base.rolling(3, min_periods=3).sum() == 3).astype(int)
results.append(evaluate(pers3, crisis, 'R2b: Persist 3m'))

# ------------------------------------------------------------------
# REFINEMENT 3: Tune weighting to favor low-FP algos
# ------------------------------------------------------------------
# 3a: Square the (1-FP) term to penalize high-FP algos more aggressively
w3a = pd.Series(
    {
        algo: stats_df.loc[algo, 'hit_rate']
        * (1 - stats_df.loc[algo, 'fp_rate']) ** 2
        * max(stats_df.loc[algo, 'protection_depth'] if pd.notna(stats_df.loc[algo, 'protection_depth']) else 0.1, 0.1)
        for algo in sig.columns
    }
)
w3a = w3a / w3a.sum()
score_3a, _ = compute_score(sig, w3a)
results.append(evaluate((score_3a >= 50).astype(int), crisis, 'R3a: FP-penalty squared'))

# 3b: Drop HAA entirely (worst FP at 46.8%)
sig_nohaa = sig.drop(columns=['HAA'])
w_nohaa = w.drop('HAA')
w_nohaa = w_nohaa / w_nohaa.sum()
score_3b, _ = compute_score(sig_nohaa, w_nohaa)
results.append(evaluate((score_3b >= 50).astype(int), crisis, 'R3b: Drop HAA'))

# 3c: Drop HAA + CREDIT (two worst: 46.8% and 18.3% FP, CREDIT also low hit)
sig_3c = sig.drop(columns=['HAA', 'CREDIT'])
w_3c = w.drop(['HAA', 'CREDIT'])
w_3c = w_3c / w_3c.sum()
score_3c, _ = compute_score(sig_3c, w_3c)
results.append(evaluate((score_3c >= 50).astype(int), crisis, 'R3c: Drop HAA+CREDIT'))

# ------------------------------------------------------------------
# REFINEMENT 4: Simple 7 confirmation gate
# ------------------------------------------------------------------
# Build Simple 7 composite from regime-dashboard indicators
# The 7: VIX, VIX/VIX3M, 21d realized vol, SPY drawdown, sector correlation, credit stress, distance below 200DMA
print("\nBuilding Simple 7...")
px = pd.read_csv('/home/hatch/workspace/taa-repo/data/taa_prices.csv', index_col=0, parse_dates=True)
pxm = px.resample('ME').last()
pxd = px  # daily

# Use regime-dashboard data if available (it has precomputed indicators)
import os

rd = '/home/hatch/workspace/regime-dashboard/data'
# Simple 7 components (expanding percentile, 0=calm, 1=stress):
comps = pd.DataFrame(index=pxm.index)

# 1. VIX level
if '^VIX' in pxm.columns:
    vix = pxm['^VIX']
    comps['vix'] = vix.expanding(min_periods=60).apply(lambda x: x.rank(pct=True).iloc[-1], raw=False)
# 2. VIX/VIX3M term structure (use VIXM as proxy if VIX3M not available)
vix3m_col = 'VIX3M' if 'VIX3M' in pxm.columns else ('VIXM' if 'VIXM' in pxm.columns else None)
if vix3m_col and '^VIX' in pxm.columns:
    ts = pxm['^VIX'] / pxm[vix3m_col]
    comps['vix_ts'] = ts.expanding(min_periods=60).apply(lambda x: x.rank(pct=True).iloc[-1], raw=False)
# 3. 21-day realized vol
spy_d = px['SPY'].dropna()
rv21 = spy_d.pct_change().rolling(21).std() * np.sqrt(252)
rv21m = rv21.resample('ME').last()
comps['rv21'] = rv21m.expanding(min_periods=60).apply(lambda x: x.rank(pct=True).iloc[-1], raw=False)
# 4. SPY drawdown depth
spy_m = pxm['SPY']
dd = spy_m / spy_m.expanding(min_periods=60).max() - 1
comps['dd'] = (-dd).expanding(min_periods=60).apply(lambda x: x.rank(pct=True).iloc[-1], raw=False)
# 5. Sector correlation (avg pairwise correlation of XL* sectors, 60d)
sectors = [c for c in ['XLF', 'XLK', 'XLE', 'XLV', 'XLI', 'XLP', 'XLY', 'XLU', 'XLB'] if c in px.columns]
if len(sectors) >= 5:
    ret = px[sectors].pct_change()
    # rolling avg correlation — expensive; use simplified: mean of pairwise corr over 60d window, monthly
    corr_m = ret.rolling(60, min_periods=60).corr().groupby(level=0).mean().mean(axis=1)
    corr_m = corr_m.resample('ME').last()
    comps['corr'] = corr_m.expanding(min_periods=60).apply(lambda x: x.rank(pct=True).iloc[-1], raw=False)
# 6. Credit stress (HYG/LQD ratio falling = stress; use percentile of negative momentum)
if 'HYG' in pxm.columns and 'LQD' in pxm.columns:
    hy = pxm['HYG'] / pxm['LQD']
    hy_mom = hy / hy.shift(6) - 1
    comps['credit'] = (-hy_mom).expanding(min_periods=60).apply(lambda x: x.rank(pct=True).iloc[-1], raw=False)
# 7. Distance below 200DMA
dma200 = spy_d.rolling(200, min_periods=200).mean()
dist = spy_d / dma200 - 1
dist_m = dist.resample('ME').last()
comps['dma_dist'] = (-dist_m).expanding(min_periods=60).apply(lambda x: x.rank(pct=True).iloc[-1], raw=False)

print(f"Simple 7 components: {list(comps.columns)}")
simple7 = comps.mean(axis=1) * 100  # 0-100 score
simple7 = simple7.reindex(idx)

# 4a: Require BOTH blend AND simple7 >= 50
gate_4a = ((binary_base == 1) & (simple7 >= 50)).astype(int)
results.append(evaluate(gate_4a, crisis, 'R4a: Blend AND Simple7>=50'))

# 4b: Require BOTH blend AND simple7 >= 40 (looser gate)
gate_4b = ((binary_base == 1) & (simple7 >= 40)).astype(int)
results.append(evaluate(gate_4b, crisis, 'R4b: Blend AND Simple7>=40'))

# 4c: Combined score = 0.5*blend + 0.5*simple7, threshold 50
combined = 0.5 * score_base + 0.5 * simple7.fillna(50)
results.append(evaluate((combined >= 50).astype(int), crisis, 'R4c: 50/50 blend+simple7'))

# ------------------------------------------------------------------
# COMBINATIONS of best refinements
# ------------------------------------------------------------------
# C1: Drop HAA+CREDIT + persistence 2m
c1 = (pd.Series(((score_3c >= 50).astype(int)).rolling(2, min_periods=2).sum() == 2, index=idx)).astype(int)
results.append(evaluate(c1, crisis, 'C1: DropHAA/CREDIT + persist2m'))

# C2: Drop HAA+CREDIT + Simple7 gate
c2 = ((((score_3c >= 50).astype(int)) == 1) & (simple7 >= 50)).astype(int)
results.append(evaluate(c2, crisis, 'C2: DropHAA/CREDIT + Simple7>=50'))

# C3: Score>=65 + persist 2m (strictest)
c3 = (pd.Series(((score_base >= 65).astype(int)).rolling(2, min_periods=2).sum() == 2, index=idx)).astype(int)
results.append(evaluate(c3, crisis, 'C3: Score>=65 + persist2m'))

# ------------------------------------------------------------------
# Report
# ------------------------------------------------------------------
res_df = pd.DataFrame(results).set_index('label')
print("\n" + "=" * 80)
print("RESULTS (crisis = SPY drawdown > 15% or VIX > 30)")
print("=" * 80)
print(res_df.round(3).to_string())
print()

# Sort by F1-like balance: prioritize low FP while maintaining hit rate
res_df['f1'] = 2 * res_df['hit_rate'] * res_df['precision'] / (res_df['hit_rate'] + res_df['precision'])
print("Ranked by F1 (hit_rate vs precision balance):")
print(res_df.sort_values('f1', ascending=False)[['hit_rate', 'fp_rate', 'precision', 'f1']].round(3).to_string())

res_df.to_csv('/tmp/refinement_results.csv')
print("\nSaved: /tmp/refinement_results.csv")
