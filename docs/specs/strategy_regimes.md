# Implementation Spec — Regimes (Mulliner, Harvey, Xia, Fang & Van Hemert 2025)

**File:** `strategy_regimes.py` (class `RegimesTiming`)
**Source:** Amara Mulliner, Campbell R. Harvey, Chao Xia, Ed Fang & Otto
Van Hemert (2025), "Regimes" — SSRN 5164863 (posted 4 Mar 2025, revised 21
Apr 2026); Journal of Portfolio Management, February 2026.
URL: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5164863
**Replication status:** labeled reconstruction (paper is 4 pages; the exact
K and the exact portfolio-weighting rule are not stated in the public
abstract; the 7 state variables and the z-score transform are taken from
the paper's public replication repos, cross-confirmed across two of them).
**Spec scope:** both registry modes.

## 1. Modes

| Mode | Anti-regime | Rule |
|---|---|---|
| `regimes_similar` | No | Per factor: long (+1) if mean next-month return over the K most-similar macro months is positive, short (−1) if negative |
| `regimes_combined` | Yes (paper headline) | Per factor: position = sign(similar mean) − sign(dissimilar mean) ∈ {−2, −1, 0, +1, +2} (long most-similar winners / short most-dissimilar) |

Shared config: `k_frac = 0.10`, `k_min = 24`, `recency_exclusion_months = 36`,
`vol_target = 0.15` (15% annualized), `vol_lookback_months = 12`,
`max_scale = 3.0`.

## 2. Tickers and roles

Per-algorithm ticker roles — the six long-short equity FACTORS (not
tickers; values are French-library column names, read from
`self.config["tickers"]`, never literals):

| Role | Factor column |
|---|---|
| mkt | Mkt-RF |
| smb | SMB |
| hml | HML |
| rmw | RMW |
| cma | CMA |
| mom | Mom |

`required_tickers()` returns `["^GSPC"]` — a documented plumbing trick so
the runner's price frame is non-empty; the strategy does not trade it.

## 3. Data inputs and point-in-time timing

Self-loaded via `ensure_cache` (the runner's price panel is IGNORED —
`run(S)` calls `run_daily_direct(build_daily_prices(...))`, which builds a
daily panel from cumulated factor returns):

| Input | File | Content |
|---|---|---|
| FF5 factors | `data/french_ff5_monthly.parquet` | Monthly Mkt-RF/SMB/HML/RMW/CMA (percent → /100) |
| Momentum | `data/french_mom_monthly.parquet` | Monthly Mom (percent → /100) |
| Macro | `data/regimes_macro_cache.parquet` | SPX_D, GS10, TB3MS, DCOILWTICO, PCOPPUSDM, VIXCLS, BOND_TR_D |

SPX_D in the macro cache is sourced from the shared ^GSPC cache
(`data/GSPC_daily.csv`, 1950→present, built by `pull_gspc_daily.py`);
the FMP fallback was removed in #8 — it truncated the series to
2006-11. A live Yahoo download is the fallback only when the cache
file is missing/empty, and a series starting after 1970 fails loudly.

French sentinel rows (−99.99/−999) are masked out (any |value| > 1.0).

## 4. The 7-variable macro state vector (paper transform applied)

Variables (all month-end, PIT):

1. `log(SPX)` — daily SPX closes → month-end.
2. Yield curve: `GS10 − TB3MS` (month-end).
3. `log(oil)` — DCOILWTICO (WTI).
4. `log(copper)` — PCOPPUSDM.
5. `TB3MS` level.
6. `log(VIX)` — VIXCLS month-end; **pre-1990 VIX is spliced with S&P
   realized vol** (annualized trailing-252d log-return std, min 126d),
   `combine_first` with VIX taking precedence.
7. Stock-bond correlation: rolling 756-trading-day (min 504) correlation
   of daily log returns of SPX vs BOND_TR_D, month-end.

**Transform per variable:** 12-month difference → rolling 10-year (120m)
z-score → winsorize at ±3 → dropna. State vector starts **2003-01**
(copper starts 1992; 12m diff + 10y z-score need 11 years).

## 5. Signal computation (per month-end t)

1. Analogue pool: all state-vector months ≤ t − 36 months (the most recent
   36 months are EXCLUDED — avoids momentum contamination).
2. If fewer than `k_min = 24` eligible months → no signal (weights stay 0).
3. Distances: Euclidean over the 7 z-scored variables
   `d = Σ(z_elig − z_t)²` (squared distance; ranking-equivalent).
4. `K = max(24, 10% of eligible months)` — [D1]: the paper does not publish
   K. Early in the sample K = 24 = the entire pool (coarse signals).
5. Similar set = K smallest distances; next-month factor returns after each
   analogue month (`m + 1 month`); `sim_mean` = their mean.
6. `regimes_similar`: row = `sign(sim_mean)` per factor ∈ {−1, 0, +1}.
   `regimes_combined`: also dissimilar set = K largest distances,
   `dis_mean` = their next-month mean; row =
   `sign(sim_mean) − sign(dis_mean)` ∈ {−2, …, +2}.
7. Raw factor weights = row / 6 (equal weight across the 6 factors with
   nonzero signal — [D4]).
8. **Vol targeting:** composite return = `raw_w.shift(1) × factors`
   (weights set at t applied to month t+1 — Convention A on the monthly
   clock); trailing 12m realized vol `σ = std × √12`;
   `scale = (0.15 / σ)` clipped at `max_scale = 3.0` (NaN → 0);
   final monthly weights `w = raw_w × scale`.
9. Valid signal months: `n_elig ≥ 24` AND row non-zero; earlier months are
   dropped (no zero rows emitted before the first valid signal).

## 6. Daily execution

- The daily panel is built from cumulated factor returns
  (`cum = (1+factors).cumprod() × 100`, reindexed to business days with
  ffill) — factor return streams as tradable indices.
- Monthly weights are ffill'd to the daily calendar (Convention A: the
  runner's `B.shift(1)` applies them the next day).
- **Panel contract:** the strategy does NOT override `Algo.prepare_panel` —
  the contract is effectively MOOT. `run(S)` ignores the runner's panel;
  everything (factors, macro, daily panel) is self-loaded.

## 7. Warmup and start of track record

- Constructor: `min_history_months = 1` (nominal only).
- Real warmup: state vector starts 2003-01; analogues need ≥24 eligible
  months beyond the 36-month exclusion → first signals ~2008.
- Reference track records: **similar: 2007-12-03 → 2026-08-31**;
  **combined: 2008-06-02 → 2026-08-31**.

## 8. Rebalance schedule

- **Rebalance frequency:** monthly, at month-end closes. No intra-month
  trading. The sign rule has no stop-loss; the 15% vol target is the only
  risk control.

## 9. Reference results (for validation, not for fitting)

From `data/regimes_validation.csv` (measured):

| Mode | Window | CAGR | Sharpe | MaxDD | Positive years | Avg up-year | Avg down-year |
|---|---|---|---|---|---|---|---|
| `regimes_similar` | 2007-12-03 → 2026-08-31 | 2.08% | 0.161 | −37.24% | 57.9% | +10.5% | −7.9% |
| `regimes_combined` | 2008-06-02 → 2026-08-31 | 8.18% | 0.564 | −28.88% | 66.7% | +18.2% | −7.4% |

The paper publishes NO CAGR/Sharpe/MaxDD figures — only qualitative stats
(1985–2024, 15% vol target): 80% of years positive; avg +13.3% conditional
on outperformance vs −5.1% conditional on underperformance;
long-similar/short-dissimilar alpha significant at 3 std dev. Our window
(2008→2026) differs from the paper's (1985–2024), so validation is
directional.

## 10. Known deviations from the source

- [D1] `K = max(24, 10% of eligible months)`; the paper does not publish K.
- [D2] State vector starts 2003-01 (copper PCOPPUSDM starts 1992; 12m diff
  + 10y z-score need 11 years) → our window is 2008→2026 vs the paper's
  1985–2024.
- [D3] The 10Y total-return leg of the stock-bond correlation is proxied
  from a bond total-return series in the macro cache (the replications
  compute "stock-bond correlation from daily data" without publishing the
  bond leg).
- [D4] Equal weight across the 6 factors with nonzero signal (paper's sign
  rule); per-factor vol scaling of the composite to the 15% target using
  trailing-12m realized vol, scale capped at 3.0x.

## 11. Ambiguity flags

1. **K is a guess:** max(24, 10% of pool) is our choice; the paper is silent.
2. **Euclidean "distance"** is computed as the SUM of squared differences
   (ranking-equivalent to Euclidean — immaterial, but a reimplementation
   should know).
3. **`required_tickers() = ["^GSPC"]`** is a runner-plumbing trick, not a
   traded input — documented in the code.
4. **Pre-1990 VIX splice** uses realized vol; the pre-2003 state vector is
   unavailable regardless (z-score warmup).

## 12. Pseudocode

```
INPUT: French FF5+Mom monthly factors; macro cache (SPX_D, GS10, TB3MS,
       DCOILWTICO, PCOPPUSDM, VIXCLS, BOND_TR_D)
z[t] = winsorize(zscore_10y(diff_12(raw_vars)), ±3)   # 7 vars, from 2003-01
for each month-end t:
    pool = {m : m <= t - 36 months}
    if |pool| < 24:  no signal; continue
    d[m] = Σ_v (z_v[m] - z_v[t])^2
    K = max(24, 0.10 * |pool|)
    sim = K smallest d;  sim_mean = mean(factors[m+1m] for m in sim)
    if anti_regime:
        dis = K largest d;  dis_mean = mean(factors[m+1m] for m in dis)
        row = sign(sim_mean) - sign(dis_mean)
    else:
        row = sign(sim_mean)
    raw = row / 6
comp_ret = (raw.shift(1) * factors).sum(1)
σ = trailing-12m std(comp_ret) * sqrt(12)
scale = min(0.15/σ, 3.0)   # NaN -> 0
w = raw * scale            # monthly decision-date weights (Convention A)
daily panel = cumulated factor returns reindexed to business days
B_d = w ffill'd to daily; X_d = daily gross returns
```
