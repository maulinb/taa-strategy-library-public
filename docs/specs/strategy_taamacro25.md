# Implementation Spec — TAA with Macro Regime Detection, 2025 version (Oliveira et al.)

**File:** `strategy_taamacro25.py` (class `TaaMacro25`)
**Source:** Daniel Cunha Oliveira, Dylan Sandfelder, Andre Fujita,
Xiaowen Dong & Mihai Cucuringu, "Tactical Asset Allocation with
Macroeconomic Regime Detection", arXiv:2503.11499 [q-fin.PM] (Mar 2025).
**Replication status:** labeled reconstruction. The two-layer modified
k-means, probability heuristic (paper eq. 1 / eq. 4), empirical
transition matrix, Markov next-regime forecast, naive
regime-conditional forecaster, and mixed position sizer are implemented
from the open arXiv text (v2). The macro panel is a labeled subset
(~57 FRED series vs the paper's 127 FRED-MD variables).
**Spec scope:** the single registry mode `taamacro25` (the paper's
parameter-free naive forecaster + mixed sizing; the paper's ridge/BL
variants are documented but NOT built).

## 1. Modes

| Mode | Description |
|---|---|
| `taamacro25` | Modified two-layer k-means macro regimes → naive regime-conditional Sharpe forecast → mixed (mx) long-only / long-or-short sizing on 10 ETFs |

Per-mode parameters (from `TAAMACRO25_MODE_REGISTRY`):

| Parameter | Value |
|---|---|
| `universe` | SPY, XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY |
| cash (`tickers.cash`) | BIL |
| `window` (clustering window) | 48 months, fixed rolling (paper spec) |
| `k_cosine` | 5 (paper's elbow result, taken as given — NOT re-run per window) |
| `l` (sizing dimension) | 3 |
| `macro_lag` | 1 month (FRED publication lag) |
| `pca_var` | 0.95 (nominal; see §11 note 1 — the code uses a fixed 20 components) |
| `seed` | 0 (k-means seed; n_init=10) |
| `expanding` | False (expanding window was tested 2026-10-13 and REVERTED — see §11 note 2) |

## 2. Universe (exact tickers and roles)

- **Risk universe:** `SPY, XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY`
  (SPY + 9 sector SPDRs; intersected with the price panel's columns —
  a missing ticker is silently dropped from the tradable set, not an
  error).
- **Cash leg:** `BIL`.
- **Regime model input:** `data/fredmd_full.csv` (~57 FRED series,
  t-codes per FRED-MD conventions; the paper's FRED-MD group 6
  interest/exchange-rate group is excluded per the paper).

## 3. Data inputs and point-in-time timing

- **Prices:** monthly month-end closes from `data/taa_prices.csv`
  (self-loaded; the ETF universe panel).
- **Macro panel:** `data/fredmd_full.csv` via `data.ensure_cache`
  (builder: `data/pull_fredmd_full.py`). The current partial month is
  dropped (the last daily observation is relabeled month-end and is not
  a complete macro month).
- **PIT discipline (all causal):** at signal month-end with calendar
  month M, the clustering window uses macro months ending at M−1
  (`macro_lag = 1`); standardization and PCA are re-fit **per window**
  on window data only (the paper fits once on the full sample — ours is
  the stricter PIT-clean choice); only the window's LAST month's hard
  label is recorded into the regime history (`_regime_hist`), and a
  recorded label is never overwritten by later windows.

## 4. Signal computation (per signal month-end T, calendar month M)

### 4.1 Two-layer clustering (48-month window ending at month M−1)

1. Standardize the 48×~57 window (NaN→0 after scaling), PCA with a
   **fixed 20 components** (`n_fixed=20`, `random_state=seed`).
2. Layer 1 — l2 k-means, k=2: the SMALLER cluster is Regime 0
   ("outlier/economic difficulty"). Guard: if the outlier fraction is
   <2% or >35%, fall back to the 90th percentile of l2 distance from
   the window mean.
3. Layer 2 — cosine k-means, k=5 on unit-normalized non-outlier months →
   Regimes 1..5.
4. **Hungarian label matching across windows** (labeled interpretation,
   not in the paper's open text): regimes 1..5 are permuted to maximize
   cosine-similarity with the previous window's centroids; Regime 0 is
   matched separately (nearest l2 centroid to the outlier months' mean).

### 4.2 Regime distribution for the latest macro month

- `P(C_i)` from centroid distances (paper eq. 1):
  `P(C_i) = (1 − d_i/Σd_j) / Σ_m(1 − d_m/Σd_j)` (uniform fallback on
  degenerate distances).
- Regime-0 mass re-scaled (paper eq. 4):
  `P_R0 = −P_max · log2(1 − P(Regime 0))`, where `P_max` is the max of
  the layer-2 probability vector; then renormalize the 6-vector.

### 4.3 Next-month regime forecast

- Empirical transition matrix E from the window's hard labels
  (empty rows → uniform 1/6).
- `p~_{t+1} = p~_t' E` (Markov iteration); predicted regime
  `i* = argmax(p~_{t+1})`.

### 4.4 Naive forecast and mixed (mx) sizing (l=3)

- **Naive forecast:** for each ETF, the expected Sharpe conditional on
  regime `i*`, estimated on same-regime months of the expanding
  return history through T−1 (months → returns `loc[:T].iloc[:-1]`).
  Minimum 12 same-regime observations, else the unconditional
  full-history Sharpe. `fc[t] = μ/σ` (0 if σ ≤ 0).
- **Regime 0 predicted (economic difficulty):** long-or-short on the
  l=3 ETFs with the largest |forecast|: `w[t] = fc[t] / Σ|fc|`.
- **Otherwise:** long-only on the l=3 ETFs with positive forecast:
  `w[t] = fc[t] / Σfc` (the paper's "scale the size of H down
  accordingly": fewer/no positives → smaller book).
- **Empty:** 100% BIL.

Note: in the Regime-0 long-or-short case the signed weights sum to
Σfc/Σ|fc| ∈ [−1, 1] and the cash column stays 0.0 — replicate exactly,
do not renormalize or park a residual in cash.

## 5. Portfolio construction (per signal month-end T)

- Weights as computed in §4.4; in the long-only case Σw = 1.0.
- Convention A: `B_m[T]` is the decision at month-end close T;
  `run_daily_direct` forward-fills onto daily rows and the runner's
  single `B.shift(1)` applies the one-day execution lag.
  (`main()` applies `B.shift(1)` explicitly for its standalone
  computation.)

## 6. Comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Regime 0 = smaller l2 cluster | Outlier fraction must be 2–35%, else 90th-percentile distance fallback |
| Regime distribution | Paper eq. 1, then eq. 4 rescaling for Regime 0, renormalized |
| Naive-forecast sample | ≥12 same-regime obs, else unconditional history |
| Mixed sizing | l=3; Regime 0 → long-or-short top-3 by |forecast|; else long-only top-3 positive |

## 7. Warmup, validity, and start of track record

- Class-level `min_history_months = 14` (runner planning).
- **Effective first signal:** the later of (a) the latest universe
  ETF's first valid month + 60 months, and (b) the macro index's
  (48+1−1)-th monthly observation. Reference window starts 2003-12-31
  on the current panels.
- Additional implicit gates: 48-month macro window, 12 same-regime
  observations for conditional estimates.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, on month-end closes.
- **Signal → execution:** decision at month-end T, effective next
  trading day (Convention A; no pre-shift inside the strategy).

## 9. Reference results (for validation, not for fitting)

Measured post regime-history leak fix (2026-10-13, seed=0, n_init=10),
2003-12-31 → 2026-10-14:

- `taamacro25` (seed 0): **8.28% CAGR / 0.50 Sharpe / −56.21% MaxDD**.
- Seed sensitivity (k-means seed): seed 1 → 6.48% / 0.38 / −65.62%;
  seed 2 → 7.77% / 0.48 / −58.46%; mean 7.51% / 0.45 / −60.10%.
- Paper's published figures (their panel/window, 2000–2022):
  ridge_lo_3 Sharpe 1.505 (best); naive_lo_4 1.065 / MaxDD −6.72%;
  bl_lo_2 1.177. Our numbers are measured on our own panel and window
  and stand alone — do NOT compare directly.

## 10. Known deviations from the paper

1. **Macro panel:** ~57 individually-pulled FRED series instead of the
   official 127-variable FRED-MD bulk file (bot-blocked here); IDs and
   t-codes follow FRED-MD conventions.
2. **Clustering cadence:** the paper clusters once on the full sample
   (lookahead); we refit per 48-month rolling window, walk-forward and
   PIT-strict — at the cost of seed sensitivity (§9).
3. **PCA:** re-fit per window (causal); paper fits once on the full sample.
4. **Regime-conditional moments:** expanding history (min 12 same-regime
   obs, else unconditional).
5. **1-month macro publication lag** (FRED-MD is released ~1 month
   after the reference month).
6. **k=5 elbow** taken as given, not re-run per window.
7. **Hungarian label matching** across windows is our labeled
   interpretation (the paper's "matching clustering" is not detailed
   in the open text).
8. This file implements the 2025 arXiv *working paper* algorithm —
   distinct from `strategy_kmeansregime.py` (the 2026 journal version:
   annual December refits, silhouette-k, max-Sharpe on SPY/IEF/TLT/GLD/
   SHY). They are complementary reconstructions, not duplicates.

## 11. Notes and ambiguity flags

1. **PCA components (follow the CODE):** the docstring says "PCA to 95%
   variance (61 components)" for the paper, but the code's `_pca95`
   uses `n_fixed=20` fixed components (the code comment: the 95%-variance
   rule gives 23–24 components on this panel but varies window to window,
   which breaks cross-window centroid matching). A rebuild must use
   **20 fixed components**, not a 95%-variance rule.
2. **Expanding window tested and reverted:** an expanding (all-history)
   window stabilized seeds but broke Regime-0 semantics (R0 predicted
   ~230/275 months, MaxDD ~−61%). Keep the fixed 48-month rolling window.
3. **Seed sensitivity is intrinsic:** n_init=10, seed=0 is deterministic,
   but seeds 1/2 give materially different Sharpe/MaxDD (§9). Any quoted
   number must name the seed.
4. `pca_var=0.95` in the registry is the *nominal* paper parameter; the
   effective behavior is the fixed-20-component rule (flag 1).

## 12. Panel contract

**No `prepare_panel` override — and effectively moot.** `run(S)` calls
`run_daily_direct(None)`, which self-loads `data/taa_prices.csv` and the
`fredmd_full.csv` macro panel; the runner's panel is ignored entirely.
The runner's default trim therefore has no effect on this strategy.

## 13. Pseudocode

```
INPUT: taa_prices.csv (10 ETFs), fredmd_full.csv (~57 macro series)
drop the partial current macro month
for each signal month-end T (calendar month M):
    skip if T < first_signal                     # §7
    m_end = month M-1                             # 1-month publication lag
    win = 48 macro months ending at m_end
    Xw = standardized(win); Z = PCA_20(Xw)        # causal, per-window
    labels, c_l2, c_cos, out_mask = two_layer_kmeans(Z, seed=0)
    if prev window exists: Hungarian-match regimes 1..5 to prev centroids
    record hard label of win's LAST month only (never overwrite)
    probs = eq1(centroid distances); P_R0 = -P_max*log2(1-P0); renormalize
    E = transition counts of window hard labels (row-normalized; empty->uniform)
    i* = argmax(probs @ E)
    for each ETF t: fc[t] = regime-conditional Sharpe on i* (min 12 obs, else unconditional)
    if i* == 0:  top3 by |fc|; w[t] = fc[t]/sum|fc|        # long-or-short
    else:        top3 positive fc; w[t] = fc[t]/sum(fc)     # long-only
    if none: w = 100% BIL
    emit w (decision at close T; effective next trading day)
```
