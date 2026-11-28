# Implementation Spec — Orthogonal Cluster Risk Parity (OCRP)

**File:** `strategy_ocrp.py` (class `OrthogonalClusterRiskParity`)
**Source:** David Varadi / CSS Analytics (2026), "Orthogonal Cluster Risk
Parity": https://cssanalytics.wordpress.com/2026/10/04/orthogonal-cluster-risk-parity-ocrp/
Saved: `docs/literature/web/ocrp-cssanalytics/paper-page.pdf` (PDF
snapshot, 2026-10-17).
**Replication status:** verified replication.
**Spec scope:** the single mode `ocrp_base` in `MODE_REGISTRY`.

## 1. Modes

| Mode | Label |
|---|---|
| `ocrp_base` | Orthogonal Cluster Risk Parity on the 11-ETF universe |

One mode only.

## 2. Universe (exact tickers and roles)

11-ETF multi-asset universe (constant `UNIVERSE_12`, which is 11 tickers
despite the name):

`SPY, VEA, VWO, VNQ, GLD, DBC, TLT, IEF, LQD, HYG, TIP`

There are no named per-algorithm roles — the class sets
`self.tickers = self.investable = self.all_assets = UNIVERSE_12`.
BIL/cash is deliberately excluded: near-zero volatility breaks the ERC
solver (it would collapse to ~93% cash).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (Yahoo) for the 11 tickers.
- **Returns:** daily arithmetic (simple) returns — Stage 0's
  redundancy detection relies on linear relationships, so log returns
  are NOT used.

## 4. Signal computation — the OCRP pipeline (per rebalance date)

Computed on the trailing `LOOKBACK = 252` trading days of daily
arithmetic returns, at each month-end. Long-only throughout; no
covariance inversion anywhere.

**Stage 0 — Collapse redundancy** (the duplication-invariance engine),
three passes:

1. Exact replicas: for every pair with `|corr| ≥ 0.995`, drop one —
   keep the member positively oriented to the rest of the universe
   (drops inverses); among those, the lowest-volatility one (drops
   leveraged copies).
2. Positive combinations: for each survivor, NNLS of its returns (and
   of their negation) on the other survivors. If R² ≥ 0.995, it is a
   positive linear combination (or the inverse of one) of assets
   already held → remove. (Skipped if scipy is unavailable.)
3. Near-duplicates: `|corr| ≥ 0.98` pass, keep lowest volatility.

Passes 1 and 3 iterate until no more drops. Correlation diagonals are
zeroed before pairing.

**Stage 1 — OMP factor discovery.** Standardize survivors to unit
volatility; form the equal-risk universe index (equal-weighted mean of
standardized returns). Greedily add the asset most correlated with the
residual, refit OLS, and stop when 95% variance explained
(`VAR_TARGET = 0.95`) is reached; then backward-eliminate any factor
whose deletion still meets the 95% target.

**Stage 2 — Cluster assignment.** Each survivor is assigned to the
factor it is most correlated with (absolute correlation).

**Stage 3 — ERC within and across.** Equal Risk Contribution is solved
by cyclical coordinate descent (Spinu 2013 log-barrier form:
closed-form coordinate updates toward equal risk contributions,
tolerance 1e-10 on the largest single-sweep weight change, max 1000
sweeps, no matrix inversion) — first within each cluster, then across
the cluster composite return series. Final weights = within-cluster
weight × cluster weight, renormalized to sum to 1. (Corrected
2026-11-17: the previous implementation was a simultaneous
multiplicative update, not CCD, and failed to converge on 26 of 915
solver calls in a full run — see §9.)

If fewer than 60 observations or fewer than 2 tickers are available in
the window, the month is skipped (zero weights) — a data gate, not
counted as a failure. Optimizer failures are counted and leave the
month's B row NaN so the forward-fill carries the prior month's weights
— never a silent all-cash month. The run raises if the first attempted
rebalance fails or >25% of rebalances fail (`OPT_FAIL_MAX_RATE`,
issue #25 / QF-03); failures are recorded on `res.opt_failures` /
`res.opt_failure_dates`.

## 5. Per-mode parameter table

| Parameter | Value |
|---|---|
| Lookback (`LOOKBACK`) | 252 trading days |
| Stage 0 pass 1 (`CORR_EXACT`) | \|corr\| ≥ 0.995 |
| Stage 0 pass 2 (`R2_COMBO`) | NNLS R² ≥ 0.995 |
| Stage 0 pass 3 (`CORR_NEAR`) | \|corr\| ≥ 0.98 |
| OMP variance target (`VAR_TARGET`) | 0.95 + backward elimination |
| ERC solver | cyclical coordinate descent, tol 1e-10 |
| Minimum window | 60 observations, ≥ 2 tickers |

## 6. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. Weights recomputed at each
  month-end (last trading day of the month); the full OCRP pipeline
  runs every month regardless of signal change.
- **Signal → execution:** month-end signal applies from the next
  trading day (Convention A, standardized Oct 12, 2026). The returned
  `B_d` is decision-aligned (forward-filled month-end weights);
  `main()` evaluates with `B.shift(1)`.

## 7. Warmup and start of track record

Warmup is panel-relative: each month-end needs 252 trading days of
history (minimum 60 to produce any weights). The reference track
record starts 2002-10-31 (the first month-end with the full 252-day
lookback across the 11-ticker panel).

## 8. Panel contract

The strategy does **not** override `Algo.prepare_panel` — it relies on
the runner's default panel (trim to the common valid period). Its
252-day lookback is computed inside the untrimmed-within-window logic
of `run_daily_direct` (it takes `rets.loc[:me].tail(252)` from the
supplied panel, which starts after the trim, so no pre-trim history is
needed — the first live month-end simply waits for 252 post-trim days).

## 9. Reference results (for validation, not for fitting)

Recorded in the docstring SOURCE block (Convention A t+1 execution):

- **Ours: 5.42% CAGR / 0.79 Sharpe / −22.73% MaxDD**
  (2002-10-31 → 2026-10-12).
- Varadi published (Sharpe only — no CAGR/MaxDD): 1.31 (27-asset
  multi-asset) / 1.18 (12-asset-class) / 0.89 (11 sectors), 1991–2026.
- Duplication invariance: EXACT (0.00e+00 max weight change on
  originals when a near-duplicate SPY clone is injected, vs +2.5–9.0%
  for HRP/HERC/ERC).
- Beats plain ERC on the same window (0.51 Sharpe / −34.34% MaxDD).
- **2026-11-17 solver fix (result-changing):** `_erc_ccd` replaced with
  true cyclical coordinate descent. The old simultaneous multiplicative
  update oscillated without converging on 26 of 915 solver calls in a
  full run (worst risk-contribution imbalance ~4.9× the equal share;
  weight error up to 0.51 on a 3-asset cluster), silently. Post-fix all
  915 calls converge (max residual 4.7e-10, ≤25 sweeps); weights on
  previously converged calls change by at most 2.8e-08. Runner trial
  on the Nov-13-2026 panel (2007-10-31 → 2026-11-13): **4.94% CAGR /
  0.68 Sharpe / −23.56% MaxDD before → 5.05% / 0.70 / −22.04% after.**
  Duplication-invariance check (main() date, 2026-06-30) still exact
  (0.00e+00) post-fix.

Honesty note: the docstring's WHEN IT WORKS section quotes slightly
different figures (5.38% / 0.78 / −20.81%, 2002-11-01 → 2026-10-09) from
an earlier timing convention (pre-Oct-12 same-day execution: 5.38% /
0.79 / −23.57%). The SOURCE block's 5.42% / 0.79 / −22.73% through
2026-10-12 is the post-Convention-A baseline — use that one.

## 10. Known deviations from the source

1. 11-ETF universe proxies Varadi's 12-asset-class test set; BIL
   excluded because near-zero vol breaks ERC.
2. Only Sharpe was published by the source; our CAGR/MaxDD are our
   own measurements on the real-ETF window (1991–2002 not replicable
   with these ETFs).

## 11. Honest ambiguity flags

- The constant is named `UNIVERSE_12` but holds 11 tickers (SPY, VEA,
  VWO, VNQ, GLD, DBC, TLT, IEF, LQD, HYG, TIP). Do not "fix" the name
  without checking dependents — follow the code, which uses exactly
  these 11.
- `_ocrp_weights` contains two no-op placeholder lines
  (`rets[survivors].corrwith(...)` result discarded, bare
  `rets[survivors].corr()`); they compute nothing used downstream.
  Harmless but confusing — follow the code's actual cluster-assignment
  loop.
- scipy is optional: Stage 0 pass 2 (NNLS combination detection) is
  skipped without it. A reimplementation without scipy is NOT the same
  algorithm on universes with synthetic combinations.

## 12. Pseudocode

```
INPUT: daily adjusted closes for the 11 tickers
R = daily arithmetic returns
for each month-end ME:
    W = R.loc[:ME].tail(252), drop all-NaN columns, drop NaN rows
    if len(W) < 60 or W.shape[1] < 2: zero weights; continue
    # Stage 0: collapse
    survivors = W.columns
    repeat: drop one of each |corr|>=0.995 pair (keep positively-oriented, then lowest vol)
    for each survivor: if NNLS R^2 >= 0.995 vs others (or vs -others): drop
    repeat: drop one of each |corr|>=0.98 pair (keep lowest vol)
    # Stage 1: OMP
    Z = survivors standardized to unit vol; idx = row-mean(Z)
    greedy: add asset most |corr| with residual, OLS refit, stop at 95% var explained
    backward-eliminate factors whose removal still meets 95%
    # Stage 2: assign each survivor to its max-|corr| factor
    # Stage 3: ERC (CCD) within each cluster, ERC across cluster composites
    w_final = within * across, renormalized
store w_final at ME; forward-fill daily; next-trading-day execution
```
