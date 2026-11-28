# Implementation Spec — HERC (Hierarchical Equal Risk Contribution)

**File:** `strategy_herc.py` (class `HERC`)
**Source:** Thomas Raffinot (2018), "Hierarchical Clustering-Based Asset
Allocation," Journal of Portfolio Management 44(2); companion
"The Hierarchical Equal Risk Contribution Portfolio" (SSRN 3237540).
**Replication status:** labeled reconstruction.
**Spec scope:** the `HERC` class and its 3 registry modes (`herc_var`,
`herc_cvar`, `herc_cdar`).

## 1. Modes

| Mode | Inter-cluster risk measure | Source fidelity |
|---|---|---|
| `herc_var` | Variance of the 1/N cluster composite | Canonical Raffinot (2018) |
| `herc_cvar` | CVaR (Expected Shortfall) at 95% of the 1/N cluster composite | Library extension (canopy-style downside variant) |
| `herc_cdar` | CDaR (Conditional Drawdown-at-Risk) at 95% of the 1/N cluster composite | Library extension (drawdown variant) |

All three modes share the same universe, clustering procedure, and
rebalance schedule; they differ only in the risk measure used for the
across-cluster allocation. Mode selection is by substring match:
`"cvar" in mode` → CVaR, elif `"cdar" in mode` → CDaR, else variance.

## 2. Universe (exact tickers and roles)

The registry maps mode name → `HERC` class; there is **no per-mode
"tickers" dict**. All modes use the single module-level universe:

`UNIVERSE = ["SPY", "VEA", "VWO", "VNQ", "GLD", "DBC", "TLT", "IEF", "LQD", "HYG", "TIP"]`

— 11 ETFs: US equity, developed-ex-US equity, EM equity, REITs, gold,
commodities, long Treasury, intermediate Treasury, investment-grade
credit, high-yield credit, TIPS. Order is the order listed; ties in
cluster assignment follow scipy's deterministic labeling, not universe
order.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return (adjusted) closes for the 11 tickers.
- **Signal calendar:** signals are computed on the **actual last trading
  day of each calendar month**: `groupby(index.to_period("M")).tail(1)`.
- **Returns:** daily simple returns, `pct_change` on closes. The 252-day
  window is taken as `.loc[:me].tail(252)` then `.dropna()` (assets with
  any NaN in the window are dropped before weight computation, so the
  reindexed weights are filled with 0.0 for dropped assets).
- **Panel contract (Oct 18, 2026):** the class does **not** override
  `Algo.prepare_panel` — the runner applies the **default trim** (common
  valid period: drops any row where ANY ticker is NaN). Additionally,
  `run()` calls `self.strip_until_all_tickers_valid(S)` before
  `run_daily_direct`, so the earliest signal date is no earlier than the
  first date on which all 11 tickers have valid prices. The 252-day
  correlation/covariance window therefore always starts inside the
  trimmed panel (no pre-trim history is consumed by HERC itself).

## 4. Signal computation (per month-end T)

Constants: `LOOKBACK = 252` trading days; `ALPHA = 0.95` for CVaR/CDaR.

**Step 1 — window:** take the 252 trailing daily returns ending at T
(inclusive), after dropping assets with any NaN in the window. If fewer
than **60** observations or fewer than **2** assets remain, emit zero
weights for T (skip).

**Step 2 — distance:** correlation matrix `corr` of the window;
distance `D = sqrt(2 × clip(1 − corr, 0, 2))`, diagonal set to 0.

**Step 3 — clustering:** Ward linkage on the condensed distance matrix;
number of clusters `k` chosen by the Tibshirani Gap statistic:
`k_max = min(6, n−1)`, `B = 10` reference draws (uniform over the
distance range, seed 0), `k` = smallest k with
`Gap(k) ≥ Gap(k+1) − se(k+1)`; then clamped to `max(2, min(k, n−1))`.
`fcluster(Z, k, criterion="maxclust")` assigns labels. This is a
documented **approximation** of the paper: Gap reference draws are
uniform over the distance range, not over the PC bounding box, and
B=10 is small.

**Step 4 — within-cluster weights:** 1/N for each cluster's members.

**Step 5 — across-cluster risk budgets:** for each cluster, form the
1/N composite return series `comp = rets[members].mean(axis=1)` and
measure risk:
- `var`: `comp.var()` (sample variance),
- `cvar`: `−mean` of returns at/below the 5th percentile,
- `cdar`: `−mean` of drawdowns at/below the 5th percentile, where
  drawdown = (cumprod(1+r) − running peak) / running peak.
  Empty tail → risk 0.0 (guarded; cannot occur with ≥60 obs in practice).

Cluster allocation = `(1/risk_l) / Σ(1/risk_l)`, floors at `1e-12`.
Final asset weight = within-weight × cluster allocation,
renormalized to sum to 1.0.

**Failure handling:** exceptions from the weight computation are
caught per month-end, counted, and leave the month's B row NaN so the
forward-fill carries the prior month's weights — never a silent
all-cash month. The run raises if the first attempted rebalance fails
(no prior weights exist) or if >25% of attempted rebalances fail
(`OPT_FAIL_MAX_RATE`, issue #25 / QF-03). Failures are recorded on
`res.opt_failures` / `res.opt_failure_dates`.

## 5. Portfolio construction

- The month's weights are the HERC weights (§4) across all 11 tickers;
  long-only by construction (cluster allocations are positive, 1/N
  within is positive).
- Between month-ends: target weights held constant (forward-filled on
  the daily index).
- Execution timing: B[t] = weights decided at close t; the runner
  applies the single execution shift (T+1).

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Mode → risk measure | Substring match: `"cvar"` → CVaR; elif `"cdar"` → CDaR; else variance |
| Gap-statistic tie/edge | scipy `fcluster` deterministic labeling; k clamped to [2, n−1] |
| NaN assets in window | Dropped; weight 0.0 after reindex |
| Short window (< 60 obs or < 2 assets) | Zero weights for that month |
| Weight computation exception | NaN row → prior month's weights via ffill, counted; raise if first rebalance fails or >25% fail |

## 7. Warmup, validity, and start of track record

- First signal needs 252 trading days of history (60 minimum enforced).
- With the default trim, the track record starts at the first date all
  11 tickers are valid + the 252-day warmup. Reference window in the
  validation notes: 2007-11-01 → 2026-10-09.
- Leading all-zero rows are the strategy's own output before the first
  live signal.

## 8. Rebalance schedule and execution timing

- **Rebalance:** monthly, at each month-end; the portfolio is fully
  rebalanced to the HERC weights each month.
- **Signal → execution:** decision-aligned B[t]; effective T+1 via the
  runner's single shift. No lookahead.

## 9. Costs

- **None modeled.** Reported figures are gross. (In practice: monthly
  full rebalance of 11 ETFs; turnover is moderate but non-trivial.)

## 10. Reference results (for validation, not for fitting)

From the file docstring / paper map (window 2007-11-01 → 2026-10-09):

- `herc_var`: **3.87% CAGR / 0.54 Sharpe / −20.26% MaxDD**
- `herc_cvar`: **4.26% CAGR / 0.57 Sharpe / −19.98% MaxDD**
- `herc_cdar`: **4.65% CAGR / 0.60 Sharpe / −17.88% MaxDD** (best Sharpe
  and drawdown of the three)

Caveat: these figures predate the panel-contract change; verify against
`data/final_summary_report.csv` after the next full run.

## 11. Known deviations from the paper

1. **Gap statistic approximation:** B=10 uniform-over-distance-range
   reference draws (paper: uniform over PC bounding box; larger B).
2. **CVaR/CDaR modes** are library extensions, not in Raffinot (2018).
3. **Universe/rebalance/lookback** (11 ETFs, monthly, 252d) are our
   choices; the paper is a framework paper (Monte Carlo horse-races vs
   CLA), not a backtest recipe — there is no single published number to
   replicate. Independent replication (Huang 2020) found HERC-Ward
   dominant among linkages but unable to consistently beat EW/IVP, with
   possibly imbalanced clusters.
4. **Execution timing:** next-day execution per library convention.

## 12. Pseudocode

```
INPUT: daily adjusted closes P for the 11 tickers (runner-trimmed to common valid period)
R = daily simple returns of P
M = actual last trading day of each calendar month
for each signal date T in M:
    W = R.loc[:T].tail(252).dropna()                    # drop assets w/ NaN in window
    if len(W) < 60 or W.shape[1] < 2:  emit zero weights; continue
    D = sqrt(2 * clip(1 - corr(W), 0, 2)); diag(D) = 0
    Z = ward_linkage(D)
    k = gap_statistic(D, k_max=min(6, n-1), B=10, seed=0); k = clamp(k, 2, n-1)
    labels = fcluster(Z, k)
    for each cluster C: w_within[i in C] = 1/|C|
    for each cluster C: comp = mean(R[W][C]); risk_C = var|CVaR95|CDaR95(comp)
    a_C = (1/risk_C) / sum(1/risk)                      # across-cluster budget
    w_i = (1/|C_i|) * a_{C_i};  w = w / sum(w)
    emit w as decided-at-close-T weights (runner applies T+1)
forward-fill monthly weights onto the daily index
```
