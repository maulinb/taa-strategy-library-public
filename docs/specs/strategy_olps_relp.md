# Implementation Spec — RELP-Adap: Adaptive Robust Online Portfolio Selection (Tsang, Sit & Wong, 2022)

**File:** `strategy_olps_relp.py` (class `RELP`)
**Source:** M. Y. Tsang, T. Sit, H. Y. Wong, "Adaptive Robust Online Portfolio
Selection," arXiv:2206.01064 [q-fin.PM], 2 Jun 2022.
**Replication status:** FAITHFUL RECONSTRUCTION from the paper's equations and
Appendix C pseudocode (no author code available; the SOCP is the file's own
numerical implementation of the paper's model (8)).
**Spec scope:** both modes in `MODE_REGISTRY` (`relp_adap1`, `relp_adap2`).
**Working-tree note (Oct 18, 2026):** this spec was written against the
current working-tree version of the file, which has **unstaged, uncommitted
changes** from another agent's in-progress work: a Python 3.14
multiprocessing fix (Pool `initializer=_init_expert_worker` publishing shared
arrays as worker globals, because 3.14's default `forkserver` start method no
longer inherits module globals). The change is behavior-neutral; no logic,
parameters, or formulas were altered. Spec writer did not stage, commit, or
modify the file.

## 1. Modes

| Mode | Adaptive scheme | Selection rule |
|---|---|---|
| `relp_adap1` | `topk` (paper Alg. 3) | each day solves the SOCP with `kappa` = geometric mean of the top-K=5 experts' kappas by cumulative wealth |
| `relp_adap2` | `sb` (paper Alg. 2, "selection of the best") | holds the currently selected expert's portfolio; switches only when another expert's trailing-W=5 mean wealth exceeds the current expert's by `max(delta=0, 1.96·sigma-hat)` |

Both modes share the SOCP model, the predictor, the covariance pipeline, and
the expert panel; they differ only in how the panel picks the risk dial each day.

## 2. Universe (exact tickers and roles)

Ticker role (per-algorithm, declared in `MODE_REGISTRY`): `"universe": "sp500"`.
At run time: PIT S&P 500 members as of the panel's first date, intersected with
complete Open/Close history tickers in `data/sp500_ohlcv.parquet`. Requires
≥2 tickers. Static. The docstring reports ~397 stocks on the 2015–2026 run.

⚠️ **Discovery override:** `RELP.required_tickers()` returns `["SPY"]` (same
rationale as `strategy_olps_pattern.py`: the source scan finds only junk
strings like "RELP"/"LA", so the PIT SPY injection would never fire).

## 3. Data inputs and point-in-time timing

- **Prices:** daily Open and Close from the self-loaded `data/<index>_ohlcv.parquet`.
- **Predictor (paper Eq. 2, OLMAR-style):** for day `t`,
  `x_pred = mean(P[:, t−W_PRED:t]) / P[:, t−1]`, `W_PRED = 5` — uses closes
  only through `t−1`. No lookahead.
- **Covariance:** 252-day sample covariance of close-to-close relatives ending
  at `t−1`; rank-30 eigendecomposition (ARPACK `eigsh`, which="LA") refreshed
  every 5 trading days and forward-filled between refreshes. Features are
  cached per panel hash (`_FEATS_CACHE`); kappa-expert simulations are cached
  per (panel, gamma, lam, KAPPA_GRID) (`_EXPERTS_CACHE`) and shared between
  the two modes (read-only).
- **Execution for expert ranking vs backtest:** the 7 kappa experts are
  simulated **close-to-close** (ranking only); the final adaptive tracking
  portfolio is backtested with **next-open** execution.

## 4. Signal computation (per day t)

**Base model (paper Eq. 8, solved by the file's own cvxpy/CLARABEL SOCP with a
rank-30 covariance approximation):**
`max_b  b·x~ − lam·||b^− − b||_1 − kappa·||diag(sqrt(w_30))·V_30'·b||_2`
s.t. `b ≥ 0`, `Σb + gam·||b^− − b||_1 ≤ 1`,
where `x~` is the 5-day MA-reversion predictor, `b^−` the drifted previous
weights, `lam = 10·gam = 0.002`, `gam = 0.0002`, `kappa` the risk dial.
On solver failure: fall back to the previous weights `b^−`.

**Theorem-5 gate:** the SOCP is only solved if `max(x_pred) > kappa·sig + lam`
(`sig = sqrt(Σ w_30)`); otherwise the previous weights are held.

**Kappa grid:** `KAPPA_GRID = exp(linspace(log(0.1), log(10.0), 7))` — 7
log-spaced values in [0.1, 10] (paper: 31; §12 flag on the docstring's "15").

**relp_adap1 (topk):** each day the tracking portfolio solves the SOCP with
`kappa_tr = geometric mean of the top-5 experts' kappas` ranked by cumulative
wealth through `t−1` (initialized at the grid's geometric mean). The tracking
portfolio then drifts overnight like the experts.

**relp_adap2 (sb):** tracks one expert: each day, switch from current expert
`cur` to expert `k` if the trailing-`SB_W=5`-day mean wealth of `k` exceeds
`cur`'s by `max(SB_DELTA=0, SB_Z·sigma-hat)` (`SB_Z=1.96`, `sigma-hat` the
sample std of `cur`'s trailing window). Initial expert: max wealth at day
`t0−1`.

## 5. Portfolio construction

SOCP outputs are normalized to the simplex (non-negative, sum 1) —
**long-only, fully invested**. `b ≥ 0` is a hard constraint; the
`Σb + gam·||·||_1 ≤ 1` budget caps gross exposure.

## 6. Tie-breaking and comparison-edge summary

- The Theorem-5 gate uses strict `>`; equality holds.
- SB switching uses strict `>` on both the threshold and best-mean comparisons.
- Top-K: `argsort` ascending, take last 5; ties order by grid index (lower kappa first).

## 7. Costs

Two cost treatments (documented in the docstring):
- **Expert ranking:** wealth updated with the turnover-cost approximation
  `(1 − gam·turnover)·(b·x)` (not the paper's Eq. (1) balance equation; the
  difference is second-order in gam).
- **Final backtest:** the standard next-open engine with
  `r_net = (1 + r_gross)·(1 − gamma·turnover) − 1`, `gamma = 0.0002`.
- **Reporting basis (known discrepancy, disclosed Nov 2026):** the
  next-open costed engine above produces `equity_net` (validation
  reference). The runner-facing `B_d`/`X_d` pair is plain close-to-close
  and costless (Convention A) — this file never received the fill-aware
  X encoding of the root OLPS siblings, so runner-reported figures (if
  the file is ever promoted out of quarantine) would be on the
  close/costless basis, not the `equity_net` basis. The file is
  QUARANTINED and not in full library runs.

## 8. Warmup, validity, panel contract, rebalance

- **Warmup:** `t0 = COV_WIN + W_PRED = 257` trading days held at uniform `1/n`
  (covariance window 252 + predictor window 5); the paper holds `b^−` for
  `t = 2..m+1`.
- **Rebalance:** daily. Experts: sequential daily simulation (parallelized
  across the 7 kappas via a multiprocessing Pool, `n_jobs=2` default in
  `run()`). Final: **next-open** engine on the adaptive tracking portfolio.
- **Panel contract (Oct 18, 2026):** `PIT_MANAGED_UNIVERSE = True`; the strategy
  **self-loads** `data/<index>_ohlcv.parquet`. No `prepare_panel` override;
  the runner's default panel contract is effectively moot.
- Result: `mode`, `execution = "open"`, `daily_turnover`, `equity_net`,
  `tickers_used`.

## 9. Reference results (for validation, not for fitting)

No own CAGR/Sharpe/MaxDD figures are recorded in the module docstring —
**not recorded in docstring — re-run before quoting**. Results CSV:
`research/olps_relp_20261012.csv` (per the docstring; verify it exists before
citing).

## 10. Known deviations from the paper

1. **Kappa grid:** 7 values (paper: 31); range and log-spacing match.
2. **SOCP solver:** MATLAB coneprog → cvxpy/CLARABEL on a rank-30
   eigendecomposition of the sample covariance (cone dimension 397→30; top-30
   PCs capture ~67% of sample variance on 2015–2026 S&P 500; ~4–5% objective
   gap vs the full SOCP on test days).
3. **Covariance window:** 252 days (paper: m+1 = 398, to guarantee PD for
   Cholesky; the eigendecomposition needs no Cholesky). Eigenpairs refreshed
   every 5 days, forward-filled — the paper updates daily.
4. **Warmup:** uniform hold for 257 days (paper: hold `b^−` for `t=2..m+1`).
5. **Execution:** next-open for the final backtest; close-to-close for expert
   ranking (paper: close-to-close throughout).
6. **Universe:** PIT S&P 500 ∩ complete-history tickers, not the papers'
   NYSE(O)/NYSE(N)/TSE/DJIA/MSCI benchmarks.
7. **Expert wealth accounting:** `(1 − gam·turnover)·(b·x)` approximation of
   the paper's Eq. (1) balance equation.

## 11. Pseudocode

```
INPUT: self-loaded Open/Close panel (data/<index>_ohlcv.parquet)
U = PIT sp500 members at panel start ∩ complete-history tickers
P = closes (n, T); feats[t] = (x_pred, V_30, sqrt(w_30)) for t >= 257, eig refreshed every 5 days
parallel over kappa in KAPPA_GRID (7 log-spaced in [0.1, 10]):
    simulate expert forward (close-to-close, cost-approx wealth):
        b = solve_SOCP(x_pred, b_hat, V, lk, lam=10*gam, kappa, gam) if max(x_pred) > kappa*sig + lam else b_hat
adaptive tracking:
    relp_adap1: kappa_tr = geomean of top-5 experts' kappa by wealth(t-1); b = SOCP gate above
    relp_adap2: hold expert cur; switch if trailing-5d mean wealth of another exceeds max(0, 1.96*sd)
next-open backtest on the tracking portfolio with gamma=2bps drag
```

## 12. Notes / ambiguity flags

- ⚠️ **Code vs docstring (follow the code):** the module docstring says the
  kap grid is "7 (computational feasibility)" in the deviations section, but
  PAPER-UNIQUE ITEMS says "kap in [0.1, 10] log-spaced (31 values paper,
  **15 here**)". The code defines `KAPPA_GRID` with **7** points. Follow the
  code; mark the "15 here" as "needs review."
- ⚠️ **Uncommitted working-tree changes:** the file currently carries
  unstaged changes (another agent's in-progress Python 3.14 forkserver fix —
  Pool `initializer` publishing shared arrays as worker globals instead of
  fork-inherited globals). Behavior-neutral; this spec was written against the
  working-tree version. Do not stage/commit/modify the file from this spec.
- `from multiprocessing import Pool` is imported lazily inside `_run_open`;
  `n_jobs` defaults to 2 in `run()` but the constructor accepts overrides.
- `_EXPERTS_CACHE` / `_FEATS_CACHE` are module-level single-entry caches keyed
  by panel hash — re-running on a different panel evicts the cache.
- Module `__main__` block: construction smoke tests + a 20-asset SOCP solver
  smoke test (simplex validity).

## Quarantined modes (Oct 31, 2026)

relp_adap1, relp_adap2 moved to `research/sandbox/strategy_olps_relp.py` — see `research/sandbox/QUARANTINE.md` for per-mode reasons and Oct 30 run numbers. The mode tables above describe the modes as built; they no longer run in the root library.
