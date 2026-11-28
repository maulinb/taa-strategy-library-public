# Implementation Spec — LTDC-HRP: Hierarchical Risk Parity with Tail-Dependence Clustering

**File:** `strategy_ltdchrp.py` (class `LTDCHRP`)
**Source:** Lohre, Rother & Schafer (2020), "Hierarchical Risk Parity:
Accounting for Tail Dependencies in Multi-Asset Multi-Factor Allocations"
(SSRN abstract=3513399).
**Replication status:** labeled reconstruction.
**Spec scope:** the `LTDCHRP` implementation and its 2 registry modes.
The file also imports `_erc_ccd` from `strategy_ocrp.py` (a pure function,
no other file coupling).

## 1. Modes

| Mode | Allocation within/across clusters |
|---|---|
| `ltdchrp_erc` | H ERC L: equal-risk-contribution (CCD) within and across clusters (paper's Table 1) |
| `ltdchrp_ivp` | H IVP L: inverse-variance within and across clusters (paper's Table 1) |

Both modes share identical universe, clustering, signal, and rebalance
logic; they differ only in the allocator applied within each cluster and
across the cluster composites.

## 2. Universe (exact tickers)

**Risk universe (11 ETFs)** — fixed module list `UNIVERSE`:
`SPY, VEA, VWO, VNQ, GLD, DBC, TLT, IEF, LQD, HYG, TIP`.

There are NO per-mode ticker roles in this file: `MODE_REGISTRY` maps each
mode name directly to the class (`{"ltdchrp_erc": LTDCHRP,
"ltdchrp_ivp": LTDCHRP}`); the tickers come from the shared `UNIVERSE`
and are identical for both modes. The mode string selects the allocator
(`"erc" in mode` → ERC, else IVP). **There is no cash leg** — the
portfolio is fully invested in the 11 ETFs at all times.

The file's `DATA_SOURCES["yahoo"]` (runner download list) is:
`DBC, GLD, HYG, IEF, LQD, SPY, TIP, TLT, VEA, VNQ, VWO`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes. `run_daily_direct` selects the 11
  tickers and drops all-NaN rows (`dropna(how="all")`).
- **Returns:** daily simple returns (`pct_change`), no ffill.
- **Signal calendar:** signals are computed on the **last observed trading
  day of each calendar month** of the input panel (groupby calendar month,
  `tail(1)`).
- **Lookback:** trailing `LOOKBACK = 252` daily returns ending on the
  signal month-end; rows with any NaN dropped from the window. A
  month-end is skipped (zero weights) if the window has fewer than 60
  rows or fewer than 2 columns (data gate, not counted as a failure).
  An optimizer exception on a month-end is counted, leaves the month's
  B row NaN so the forward-fill carries the prior month's weights —
  never a silent all-cash month — and the run raises if the first
  attempted rebalance fails or >25% of rebalances fail
  (`OPT_FAIL_MAX_RATE`, issue #25 / QF-03). Failures are recorded on
  `res.opt_failures` / `res.opt_failure_dates`.

## 4. Signal computation (per signal month-end T)

**Step 1 — LTDC matrix** (`_ltdc_matrix`, threshold `TAIL_U = 0.10`):
empirical-copula lower tail dependence. For each pair (i, j):
rank-transform the window returns to uniforms U; count observations with
U_i ≤ u and U_j ≤ u (u = 0.10); LTDC(i,j) = 0.5 ×
[P(U_j ≤ u | U_i ≤ u) + P(U_i ≤ u | U_j ≤ u)], clipped to [0, 1]; 0 if
either tail is empty. Diagonal = 1. (The paper does not state its u; the
0.10 choice is ours — see §11.)

**Step 2 — dissimilarity:** D = sqrt(2 × (1 − LTDC)), diagonal forced to 0.

**Step 3 — Ward clustering:** `scipy` `linkage` (method `"ward"`) on the
condensed distance matrix, then `fcluster` with `criterion="maxclust"`,
k = min(`N_CLUSTERS`=4, max(2, n//2)). For the 11-ETF universe,
n//2 = 5 → k = 4. **Scipy is a hard dependency of the clustering path**
(`_HAS_SCIPY` import guard exists, but `_ward_clusters` calls
`linkage`/`squareform` unconditionally — a missing scipy raises, it
does not fall back).

**Step 4 — within-cluster weights:** for each cluster, per-member
covariance of window returns; `erc` mode → ERC via `_erc_ccd`
(single-member cluster → weight 1.0); `ivp` mode → inverse-variance
`_ivp_weights` (non-positive variances floored at 1e-12). Composite
(cluster) returns = weighted member returns.

**Step 5 — across-cluster weights:** IVP or ERC (per mode) on the
covariance of the cluster composite returns; single cluster → 1.0.

**Step 6 — final weights:** member weight = within-cluster weight ×
cluster's across weight, then normalized to sum to 1.0.

## 5. Portfolio construction (per signal month-end T)

- **Weights:** the normalized final vector from §4 Step 6 (all 11 ETFs,
  long-only by construction of IVP/ERC). No cash or defensive sleeve.
- **Weight invariant:** final weights are divided by their sum, so they
  sum to 1.0 by construction (no explicit 1e-10 assertion in this file,
  unlike the MA family).

## 6. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. Weights are recomputed every
  month-end; the monthly weight matrix `Bm` is forward-filled onto the
  daily trading-day index.
- **Signal → execution:** `B[t]` is the allocation decided at month-end
  t's close; the runner's `(B.shift(1) × (X − 1))` return accounting
  makes it effective from the next trading day (Convention A, verified
  in `run_all_strategies.py`). No internal shift in this file.
- **Between signals:** target weights held constant (forward-filled)
  daily until the next month-end.

## 7. Costs

No transaction-cost model in the code. Results are gross of costs; the
paper notes turnover is the strategy's known cost (monthly reclustered
risk-parity ⇒ meaningful turnover), so net figures would be lower.

## 8. Warmup, validity, and start of track record

- **Warmup:** the 252-day return window needs ≥ 60 valid daily rows
  before a month-end produces weights. On the standard trimmed panel
  (BIL-free universe → SPY inception 1993), the first signals appear
  roughly 60 trading days in; the reference window starts 2007-11-01.
- **Panel contract:** DEFAULT — the strategy does **not** override
  `Algo.prepare_panel`, so the runner trims the panel to the common
  valid period (`dropna(how="any")`) before `run()` is called.
  `run()` additionally calls `strip_until_all_tickers_valid(S)`. The
  252-day lookback is computed on the **trimmed** panel: pre-trim
  history is not used for the covariance/LTDC estimation. (Unlike PAA,
  no indicator here reaches further back than the lookback itself, so
  the default trim does not corrupt the logic — it only sets the
  earliest date from which 60+ valid daily rows exist.)

## 9. Reference results (for validation, not for fitting)

From the file docstring, "our" figures (not yet re-verified by an
independent run — re-run before quoting):

- **ltdchrp (mode not stated in-file; presumed `ltdchrp_erc`):
  4.38% CAGR / 0.59 Sharpe / −22.18% MaxDD (2007-11-01 → 2026-10-09)**
  vs corr-based HRP 0.58 Sharpe / −20.15% MaxDD on the same setup;
  paper's calm-window (2012–2017, factor universe) H ERC L MaxDD
  −1.29% (not comparable — different universe and regime).

⚠️ REVIEWER: the mode attribution of "Ours: 4.38% CAGR" is ambiguous
in the file — confirm which mode it belongs to, and note the paper's
reported numbers come from a 6-year calm window on a factor universe,
not this 11-ETF universe.

## 10. Known deviations from the paper

1. **Universe:** paper tests multi-asset multi-factor universes; ours
   is an 11-ETF multi-asset universe (same as OCRP, for comparability).
2. **Cluster count:** ours via `maxclust = min(4, n//2)`; paper does
   not specify a selection rule.
3. **Tail threshold:** u = 0.10 is our choice (paper's u not stated).
4. **Window:** 252-day trailing monthly-refit vs the paper's setup;
   our validation window (2007–2026) includes the GFC and 2022, the
   paper's does not.
5. **No costs** modeled; paper reports net figures.

## 11. Pseudocode

```
INPUT: daily adjusted-close panel P for the 11 ETFs (common-period trimmed)
R = daily simple returns of P
M = last trading day of each calendar month in P
for each signal month-end T in M (chronological):
    W = last 252 daily returns ending at T, drop rows with any NaN
    if len(W) < 60 or W has < 2 columns:  emit zero weights; continue
    U = rank-transform W to uniforms (pct ranks)
    for each pair (i,j): LTDC[i,j] = 0.5*(P(Uj<=0.10|Ui<=0.10) + P(Ui<=0.10|Uj<=0.10)), clipped [0,1]
    D = sqrt(2*(1-LTDC)); Z = ward_linkage(condensed(D)); labels = fcluster(Z, maxclust=min(4, max(2, n//2)))
    for each cluster C: w_in[C] = ERC(CCD) or inverse-variance of W[members]
    comp[C] = (W[members] * w_in[C]).sum(axis=1)
    w_across = ERC(CCD) or inverse-variance of cov(comp)
    w_final = w_in * w_across, normalized to sum 1.0
    emit w_final for month-end T   (optimizer exception -> NaN row, counted;
    prior weights carried via ffill; raise if first rebalance fails or >25% fail)
# Daily track record: forward-fill monthly weights onto trading days;
# runner applies B.shift(1) for T+1 execution.
```
