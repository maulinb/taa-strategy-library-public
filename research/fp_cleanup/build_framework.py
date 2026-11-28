"""
Reconstruct the 10-algo defensive blend framework and test false-positive refinements.

Framework (from task spec):
- 10 defensive algos, defensive_i(t) binary
- w_i = hit_rate x (1 - false_positive_rate) x protection_depth
- Unanimity multiplier: >80% -> 1.5, >50% -> 1.2, >30% -> 1.0, <30% -> 0.8
- Score = 100 x multiplier x sum(w_i x defensive_i) / sum(w_i)

Refinements to test:
1. Raise unanimity thresholds
2. Persistence requirement (2+ months)
3. Tune protection_depth to favor low-FP algos
4. Simple 7 confirmation gate
"""

import pandas as pd
import numpy as np
import warnings

warnings.filterwarnings('ignore')

PRICES = '/home/hatch/workspace/taa-repo/data/taa_prices.csv'

# ------------------------------------------------------------------
# Load data (monthly)
# ------------------------------------------------------------------
print("Loading prices...")
px = pd.read_csv(PRICES, index_col=0, parse_dates=True)
px = px.sort_index()
# monthly: last observation each month
pxm = px.resample('ME').last()
print(f"Monthly shape: {pxm.shape}, {pxm.index.min().date()} -> {pxm.index.max().date()}")

# SPY total return proxy (use SPY price; dividends ignored consistently)
spy = pxm['SPY'].dropna()

# ------------------------------------------------------------------
# Crisis definition (systematic, point-in-time)
# A crisis month = SPY drawdown > 15% from trailing 12m peak
# ------------------------------------------------------------------
roll_peak = spy.rolling(12, min_periods=12).max()
dd = spy / roll_peak - 1
crisis = (dd < -0.15).astype(int)
# Also mark VIX>30 months as stress (if VIX available)
if 'VIXCLS' in pxm.columns or '^VIX' in pxm.columns:
    vcol = 'VIXCLS' if 'VIXCLS' in pxm.columns else '^VIX'
    vix = pxm[vcol].dropna()
    crisis = crisis.reindex(pxm.index).fillna(0)
    vix_aligned = vix.reindex(pxm.index).ffill()
    crisis = ((crisis == 1) | (vix_aligned > 30)).astype(int)

print(f"Crisis months: {crisis.sum()} / {len(crisis)} ({100 * crisis.mean():.1f}%)")


# ------------------------------------------------------------------
# 10 defensive algo signal extractors (binary defensive_i(t))
# Each returns a Series indexed like pxm, 1=defensive, 0=risk-on, NaN=warmup
# ------------------------------------------------------------------
def mom_12_1(s):
    """12-1 month momentum"""
    return s / s.shift(12) - 1


def sma(s, n):
    return s.rolling(n, min_periods=n).mean()


signals = {}

# 1. HAA-Simple: defensive unless both TIP and SPY 12-1 momentum > 0
tip = pxm['TIP']
spy_s = pxm['SPY']
haa_def = ~((mom_12_1(tip) > 0) & (mom_12_1(spy_s) > 0))
signals['HAA'] = haa_def.astype(float)

# 2. BAA (Keller 2022): simplified — defensive when 6m SPY momentum < 0
#    (BAA uses bond momentum + canary; 6m equity momentum is the core gate)
baa_def = (spy_s / spy_s.shift(6) - 1) < 0
signals['BAA'] = baa_def.astype(float)

# 3. VAA: defensive when avg 12-1 momentum of risk assets < 0
#    Use SPY, QQQ, IWM, EFA as risk basket
risk_basket = pd.DataFrame({t: mom_12_1(pxm[t]) for t in ['SPY', 'QQQ', 'IWM', 'EFA'] if t in pxm.columns})
vaa_def = risk_basket.mean(axis=1) < 0
signals['VAA'] = vaa_def.astype(float)

# 4. PAA: defensive when avg 6-1 momentum across 4 assets < 0
#    Use SPY, EFA, AGG, SHY universe proxy
paa_basket = pd.DataFrame({t: pxm[t] / pxm[t].shift(6) - 1 for t in ['SPY', 'EFA', 'AGG', 'SHY'] if t in pxm.columns})
paa_def = paa_basket.mean(axis=1) < 0
signals['PAA'] = paa_def.astype(float)

# 5. DAA: canary-based — defensive when SPY < 200DMA (canary proxy)
#    (Actual DAA uses canary universe; 200DMA is the documented fallback behavior)
spy_d_clean = px['SPY'].dropna()  # avoid NaN-comparison -> False bug
dma200 = spy_d_clean.rolling(200, min_periods=200).mean()
daa_daily = (spy_d_clean < dma200).astype(float)
signals['DAA'] = daa_daily.resample('ME').last()

# 6. FAA: top-3 RAVC — simplified defensive when broad momentum negative
#    Use 4m momentum of SPY/QQQ/IWM/EFA; defensive if majority negative
faa_basket = pd.DataFrame({t: pxm[t] / pxm[t].shift(4) - 1 for t in ['SPY', 'QQQ', 'IWM', 'EFA'] if t in pxm.columns})
faa_def = (faa_basket < 0).sum(axis=1) >= 3
signals['FAA'] = faa_def.astype(float)

# 7. GEM: defensive (in AGG) when EFA or SPY 12m momentum < T-bill
#    Simplified: defensive when max(SPY, EFA 12-1 mom) < 0
gem_def = pd.DataFrame({'spy': mom_12_1(pxm['SPY']), 'efa': mom_12_1(pxm['EFA'])}).max(axis=1) < 0
signals['GEM'] = gem_def.astype(float)

# 8. Faber GTAA: defensive when SPY < 10-month SMA
sma10 = sma(pxm['SPY'], 10)
signals['GTAA'] = (pxm['SPY'] < sma10).astype(float)

# 9. VIX-percentile: defensive when VIX > expanding 80th percentile
if '^VIX' in pxm.columns:
    vixm = pxm['^VIX']
    vix_p80 = vixm.expanding(min_periods=60).quantile(0.80)
    signals['VIXp80'] = (vixm > vix_p80).astype(float)
else:
    signals['VIXp80'] = pd.Series(np.nan, index=pxm.index)

# 10. 200DMA monthly version (distinct from DAA's daily): SPY < 200DMA on month-end
#     Use daily 200DMA sampled monthly (already have daa_daily); use separate for clarity
signals['SPY200D'] = daa_daily.resample('ME').last()  # same as DAA proxy; keep for count
# Replace with a distinct 10th: credit stress — HYG/IEF ratio falling
if 'HYG' in pxm.columns and 'IEF' in pxm.columns:
    hyg_ief = pxm['HYG'] / pxm['IEF']
    credit_def = hyg_ief < sma(hyg_ief, 6)  # credit stress when ratio below 6m avg
    signals['CREDIT'] = credit_def.astype(float)
else:
    signals['CREDIT'] = pd.Series(np.nan, index=pxm.index)
# Drop the duplicate SPY200D, keep 10: HAA, BAA, VAA, PAA, DAA, FAA, GEM, GTAA, VIXp80, CREDIT
del signals['SPY200D']

print(f"\n{len(signals)} algos: {list(signals.keys())}")

# Align all to common index, drop warmup
sig_df = pd.DataFrame(signals)
# Valid from 1995 (enough history for expanding percentiles/momentum)
sig_df = sig_df.loc['1995-01-01':]
crisis = crisis.loc['1995-01-01':].reindex(sig_df.index).fillna(0).astype(int)
print(f"Analysis window: {sig_df.index.min().date()} -> {sig_df.index.max().date()}, n={len(sig_df)}")

# ------------------------------------------------------------------
# Per-algo stats: hit_rate, false_positive_rate, protection_depth
# ------------------------------------------------------------------
stats = []
for name in sig_df.columns:
    s = sig_df[name].dropna()
    c = crisis.reindex(s.index)
    # hit rate: P(defensive | crisis)
    crisis_m = c == 1
    hit = s[crisis_m].mean() if crisis_m.sum() > 0 else np.nan
    # false positive rate: P(defensive | no crisis)
    calm_m = c == 0
    fp = s[calm_m].mean() if calm_m.sum() > 0 else np.nan
    # protection depth: avg SPY return in defensive months minus avg SPY return in calm months
    # (how much loss the defensive stance avoided)
    spy_ret = spy.pct_change().reindex(s.index)
    def_ret = spy_ret[s == 1].mean()
    risk_ret = spy_ret[s == 0].mean()
    depth = (risk_ret - def_ret) * 100  # pp per month avoided
    stats.append(
        {
            'algo': name,
            'hit_rate': hit,
            'fp_rate': fp,
            'protection_depth': depth,
            'n_def': int(s.sum()),
            'n_obs': len(s),
        }
    )

stats_df = pd.DataFrame(stats).set_index('algo')
print("\nPer-algo stats:")
print(stats_df.round(3).to_string())

# Save for reference
stats_df.to_csv('/tmp/algo_stats.csv')
sig_df.to_csv('/tmp/algo_signals.csv')
crisis.to_csv('/tmp/crisis.csv', header=True)
print("\nSaved: /tmp/algo_stats.csv, /tmp/algo_signals.csv, /tmp/crisis.csv")
