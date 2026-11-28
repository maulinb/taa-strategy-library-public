# Implementation Spec — Clustered Efficient Frontier Markov Regimes (CEF-Markov)

**File:** `strategy_cefmarkov.py` (class `CEFMarkov`)
**Source:** Nolan Alexander, William Scherer & Jamey Thompson, "Asset
allocation using a Markov process of clustered efficient frontier
coefficients states", arXiv:2604.03946 (Apr 2026); predecessor Alexander &
Scherer, J. Finance and Data Science 2023 (doi:10.1016/j.jfds.2023.100110).
**Replication status:** LABELED RECONSTRUCTION — the paper's reference code
is not public (no author repo found, 2026-10-13); built from the paper text.
Deviations D1–D5 are labeled in the file and §12 below.
**Spec scope:** the `CEFMarkov` class and its single registry mode
`cefmarkov`.

## 1. Modes

| Mode | Description |
|---|---|
| `cefmarkov` | Hierarchical clustering of monthly efficient-frontier coefficients → Markov transition matrix → transition-probability-weighted blend of per-state long-only tangency portfolios |

Parameters:

| Parameter | Value |
|---|---|
| `coef_lookback` | 36 (months of trailing returns per coefficient vector) [D2] |
| `min_coef_hist` | 60 (coefficient months before the first signal) |
| `n_states` | 4 (hierarchical clusters; paper tests 3–5) [D3] |
| `min_state_months` | 12 (sample floor for a state's tangency estimate) |
| `tickers.universe` | SPY, IWD, IWF, EFA, IEF, GLD [D1] |
| `min_history_months` | 12 |

## 2. Universe (exact tickers and roles)

Single role `universe`: **SPY, IWD, IWF, EFA, IEF, GLD** (ETFs from
2004-11→, standing in for the paper's three institutional asset sets with
the same spanning-market intent [D1]).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes. Standalone: `data/taa_prices.csv` via
  `ensure_cache`; in the library, the runner panel (`run(S)` →
  `run_daily_direct(S)`).
- `px = px[universe].dropna(how="all")`, then cut to the first date where
  **every** ticker has data (`first_ok = px.dropna().index[0]` → GLD's
  Nov-2004 inception binds).
- **Signal calendar:** month-end closes on actual trading days
  (`groupby(period("M")).tail(1)`), so signal dates line up with the daily
  index for Convention A.

## 4. Signal computation (per signal month m)

**(a) Frontier coefficients.** For each month-end i with 36 valid trailing
monthly returns (`hist`, no NaNs): `mu` = mean, `cov` = covariance →
Merton (1972) coefficients with ridge `1e-6·trace(cov)/n` on the diagonal
(`pinv` fallback on singular):
`A = e′V⁻¹e`, `B = mu′V⁻¹e`, `C = mu′V⁻¹mu` (A floored at 1e-12), recast in
the Alexander & Scherer (2023) interpretable form:
`r_MVP = B/A`, `σ_MVP = 1/√A`, `u = √max((AC−B²)/A, 1e-12)`.

**(b) Observable states.** At signal month m (0-indexed over coefficient
months, starting at `m = min_coef_hist = 60`): take coefficient rows
`0..m`, expanding-z-score them (mean/std over the block, sd floored at
1e-12 — [D3]: prevents σ_MVP dominating), Ward-linkage hierarchical
clustering (`scipy.linkage`, `method="ward"`), `fcluster(maxclust=4)` → K=4
labels. On clustering failure: no weights for the month — the Wm row
stays NaN so the forward-fill carries the prior month's weights; the
failure is counted, and the run raises if the first month fails or >25%
of months fail (`OPT_FAIL_MAX_RATE`, issue #26 / QF-04).
**Walk-forward:** only history ≤ m is used; the clustering is
re-fit every month.

**(c) Markov transition matrix.** Count label transitions over the block's
history (`counts[a,b] += 1` for consecutive months), row-normalize; empty
rows → uniform `1/K`. `cur` = this month's label.

**(d) Per-state tangency.** For each state j with ≥ `min_state_months = 12`
labeled months (else the whole month falls back to equal weights): take the
monthly returns of exactly those state-labeled months (no NaNs allowed) →
long-only **max-Sharpe (rf = 0)** tangency via SLSQP (`minimize` negative
Sharpe, bounds [0,1], Σw = 1, ridge 1e-8; exception/unsuccessful → no
weights (`None`), counted like a clustering failure) [D4].

**(e) Allocation.** `w = Σ_j P[cur, j] · w_tangency(j)`, renormalized to sum
1 (fallback equal weights if the sum ≤ 1e-12). The allocation is the
transition-probability-weighted **expectation** of the state tangency
portfolios from the current state — weights aggregate, never regime-pick.

## 5. Portfolio construction (per signal month m)

Fully-invested long-only blend (§4e), renormalized. Monthly weights are
reindexed onto the daily panel and forward-filled (Convention A); leading
NaNs (pre-first-signal) are trimmed, never zero-filled.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Cluster identity | Labels are re-estimated monthly and can permute — handled by rebuilding the transition matrix from the *current* month's labeling each month (self-consistent within month) |
| Empty transition row | Uniform 1/K probabilities |
| State sample < 12 months | Whole month → equal weights (not a partial blend) |
| Optimizer failure | No weights for the month (clustering or tangency step); prior month's weights carried via ffill, counted; raise if first month fails or >25% fail (coefficient step still uses pinv on singular matrices) |

## 7. Gates/filters

`min_coef_hist = 60` (no signals before 60 coefficient months),
`min_state_months = 12` (state tangency sample floor). No market-regime
gates beyond the Markov blend itself.

## 8. Warmup, validity, and start of track record

- **Warmup:** 36 months of returns per coefficient vector + 60 coefficient
  months before the first signal ⇒ first live signal **2012-11-30**
  (2004-11 + 36m + 60m), matching the published Start exactly.
- **Panel contract:** DEFAULT — benign. The strategy strips to
  first-all-6-valid (GLD Nov 2004) itself; the 36m coefficient windows and
  the 60-month coefficient history for the first signal all lie after the
  trim, so the runner's common-period trim destroys no usable history
  (bucket (a)). No `prepare_panel` override needed.
- Class-level `min_history_months = 12`.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly — the full pipeline (coefficients →
  clustering → transitions → tangencies → blend) is re-estimated every
  month, walk-forward out-of-sample.
- **Signal → execution:** Convention A — `Bm[t]` is the signal decided at
  month-end close t; daily ffill; the runner's `B.shift(1)` executes from
  the next trading day [D5: paper is monthly with unspecified execution].
  (The standalone `main()` applies the shift explicitly.)

## 10. Worked example

At signal month m (say Dec 2021), the trailing-36m window gives
`(r_MVP, σ_MVP, u) = (0.42%/mo, 3.1%/mo, 0.55)`. Expanding-z-scored against
history and Ward-clustered with all prior months, December lands in state 2
("correlation-spike risk-off"). The transition row from state 2 is
P = [0.55, 0.10, 0.30, 0.05]. Per-state long-only tangencies (each fit on
that state's labeled months only): w(0) = 70% equity/30% IEF,
w(1) = 40/60, w(2) = 20% equity/60% IEF/20% GLD, w(3) = 90% equity/10% IEF.
Allocation = 0.55·w(0) + 0.10·w(1) + 0.30·w(2) + 0.05·w(3), renormalized —
a blend that pre-positions for the likely next frontier shape instead of
picking one regime. Effective next trading day, held one month, then the
whole pipeline re-fits.

## 11. Reference results (for validation, not for fitting)

**Oct 17, 2026 full-library run** (`data/final_summary_report.csv`):

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `cefmarkov` | 2012-11-30 → 2026-10-16 | **8.24%** | **0.76** | **−22.70%** |

Strategy-side validation (2012-11-30 → 2026-10-13): 8.29% / 0.754 / −22.70%
— consistent. Paper context: the paper reports the model "significantly
outperforms benchmark portfolios" on three asset sets, with no single
CAGR/Sharpe table for an ETF universe to match against — ours is
walk-forward OOS. Worst episode (observed): −22.70%, peak 2021-09-03 →
trough 2022-09-26 → recovered 2024-07-03 (the 2022 joint stock/bond
selloff: no frontier-shape state offered a diversifying tangency mix).

## 12. Known deviations from the paper

1. **[D1] Universe:** SPY/IWD/IWF/EFA/IEF/GLD ETFs instead of the paper's
   three institutional asset sets.
2. **[D2] Coefficient lookback:** 36m monthly returns; the paper does not
   state its estimation window.
3. **[D3] K = 4** fixed clusters (paper tests 3–5); Ward linkage on
   expanding z-scored coefficients (paper states neither linkage nor
   scaling).
4. **[D4] Tangency** = long-only max-Sharpe with rf = 0 (paper says
   "tangency portfolio" without stating constraints).
5. **[D5] Monthly rebalance, next-trading-day execution** (Convention A);
   the paper is monthly with unspecified execution.

## 13. Pseudocode

```
INPUT: daily closes for SPY, IWD, IWF, EFA, IEF, GLD
px = panel[universe], cut to first all-valid date (2004-11)
px_m = month-end closes; rets_m = pct_change(px_m)
coef_rows = []
for each month-end i:
    hist = rets_m[i-35 .. i]                       # 36m, must have no NaNs
    if len(hist) < 36 or any NaN: continue
    (r_mvp, s_mvp, u) = merton_coefficients(hist.mean(), hist.cov())   # ridge 1e-6·tr/n
Wm = empty monthly weight frame
for m in 60 .. len(coef)-1:                        # walk-forward; first signal at m=60
    Z = expanding-zscore(coef[0..m]); labels = fcluster(linkage(Z, ward), 4)
    P = row-normalized transition counts over labels[0..m-1 -> 1..m]; cur = labels[m]
    for j in 0..3:
        rj = rets_m of months labeled j
        if len(rj) < 12 or any NaN:  Wm[m] = equal weights; break
        w_tan[j] = long-only max-Sharpe(rj.mean(), rj.cov())   # SLSQP, rf=0; None on failure -> month carries prior weights (counted)
    else:
        w = Σ_j P[cur,j] · w_tan[j];  Wm[m] = w / sum(w)
B_d = Wm ffilled to daily, leading NaNs trimmed   # Convention A: runner's shift(1) executes
```
