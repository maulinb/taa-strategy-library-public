# Implementation Spec — ROSAA (Sepp/Ossa/Kastenholz 2026)

**File:** `strategy_rosaa.py` (class `Rosaa`)
**Source:** Sepp, Artur, Ossa, Ivan & Kastenholz, Mika (2026), "Robust
Optimization of Strategic and Tactical Asset Allocation for
Multi-Asset Portfolios" (ROSAA), The Journal of Portfolio Management
52(4), 86-120. The JPM PDF is paywalled; the SSRN abstract (5250221)
is the only paper text available.
**Reference implementation:** MIT-licensed `optimalportfolios`
(github.com/ArturSepp/OptimalPortfolios), cloned 2026-10-19 to
`~/workspace/optimalportfolios-ref`. This build ports from that
source: `papers/robust_optimisation_jpm_2026/replication/hcgl_covar_for_rolling_backtest.py`,
`src/optimalportfolios/covar_estimation/factor_covar_estimator.py`,
`src/optimalportfolios/optimization/taa/maximise_alpha_over_tre.py`,
`src/optimalportfolios/alphas/signals/` (momentum.py, low_beta.py,
utils.py).
**Replication status:** LABELED PORT of the reference implementation.
Mechanics-validated only — no published 9-ETF numbers exist (the
article runs 11 sub-asset classes / 28 tactical instruments / 7
factors over Dec 2004–Jun 2025, a different universe).
**Spec scope:** the `Rosaa` implementation and its 6 registry modes.
`rosaa_taa_te4_momonly` is EXCLUDED (mechanically invalid under the
turnover cap — 91/229 fallback months; stays in the sandbox file as a
labeled diagnosed negative).
**Panel contract:** SELF_LOADING. The strategy loads its own 9-ETF
panel from `data/taa_prices.csv` and ignores the runner's panel; the
HCGL expanding window reaches back into pre-signal history by design,
so the runner must not trim it.

## 1. Modes

| Mode | Kind | TE cap (ann.) | Signal | Turnover cap | Name cap |
|---|---|---|---|---|---|
| `rosaa_saa` | SAA | — | — | — | — |
| `rosaa_taa_te2` | TAA | 2% | blend (0.5 mom + 0.5 low-beta) | 202%/yr (labeled, D8) | — |
| `rosaa_taa_te2_momonly` | TAA | 2% | momentum only (labeled, D2) | 202%/yr (labeled, D8) | — |
| `rosaa_taa_te2_lowbetaonly` | TAA | 2% | low-beta only (labeled, D2) | 202%/yr (labeled, D8) | — |
| `rosaa_taa_te4` | TAA | 4% | blend (0.5 mom + 0.5 low-beta) | 202%/yr (labeled, D8) | 35% (labeled, D9) |
| `rosaa_taa_te4_lowbetaonly` | TAA | 4% | low-beta only (labeled, D2) | 202%/yr (labeled, D8) | 35% (labeled, D9) |

All TAA modes share the SAA benchmark (most recent quarterly SAA
vector), the HCGL covariance, the monthly cadence, T+1 execution, and
10 bps costs. They differ only in TE cap, signal, and (te4) the
single-name cap. The 50/50 blend is the reference docs' ILLUSTRATIVE
blend, not a paper default (labeled D2); the `*_momonly` /
`*_lowbetaonly` variants exist to diagnose its contribution.

## 2. Universe (exact tickers and roles)

| Role | Ticker(s) | Purpose |
|---|---|---|
| `equities` | `SPY, EFA, EEM` | equity sleeve (3 ETFs) |
| `bonds` | `AGG, IEF, TLT` | bond sleeve (3 ETFs) |
| `alternatives` | `GLD, VNQ, DBC` | alternatives sleeve (3 ETFs) |
| `factors` | `SPY, TLT` | HCGL price factors (the replication's choice, D1) |

B/X columns in the result: the 9 universe ETFs. `DBC` binds the
panel start (2006-02-06). All 9 share one `UNIVERSE` list; every mode
uses the full 9-ETF universe (no per-mode ticker subsets).

## 3. Data inputs and point-in-time timing

- **Panel:** `data/taa_prices.csv`, columns `Date` + the 9 tickers;
  `parse_dates=["Date"]`, sorted, tz-naive, deduplicated, weekdays
  only (`dayofweek < 5`), zeros → NaN.
- **Month ends:** each calendar month-end maps to the last trading day
  ≤ it (`_month_end_trading_days`).
- **Common valid period:** month-end closes are kept only where all 9
  tickers are concurrently valid (`mc.loc[mc.notna().all(axis=1)]`).
- **Monthly log returns:** `mlr = log(mc / mc.shift(1)).iloc[1:]`.
- **Point-in-time:** every HCGL fit at quarter-end `t` uses the
  expanding history `mlr.iloc[:k+1]` where `k` is the position of `t`
  (reference: `fit_rolling_factor_covars` slices through `t_k`; the
  EWMA span does the downweighting). No future data enters any fit.
- **Eligibility (D3):** an asset with < 12 months of history at a fit
  date raises `RuntimeError` loudly (the reference's `warmup_period`);
  it is never silently degraded. Not exercised on our complete panel.

## 4. HCGL covariance estimation (D1, ported from the reference)

Three steps, refit at each quarter-end on expanding point-in-time
monthly log returns `Y` (T×9) and factor returns `F` (T×2, SPY+TLT).

**Step 1a — clusters.** EWMA(36m)-demeaned returns
(`_ewma_mean_first_init`: recursive EWMA mean, first-observation
init). EWMA(36m) Pearson correlations of the demeaned returns →
distance `D = 1 − ρ` → Ward linkage → flat clusters cut at
`0.5 × max pairwise distance` (`HCGL_CUTOFF_FRACTION = 0.5`).
Returns integer labels `1..G`.

**Step 1b — row-group LASSO loadings.** On the EWMA(36m)-demeaned
data with normalized EWMA(36m) weights `w` (`W = sqrt(w)`):

```
min_B  Σ_t w_t ‖ỹ_t − B f̃_t‖²
     + 1e-5 · Σ_g sqrt(|g|/G) · Σ_{i∈g} ‖β_i‖₂
```

No ℓ1 term, zero prior. Solved as a second-order-cone program with
CVXPY/CLARABEL (the reference's default solver). Solve failure
raises `RuntimeError` loudly.

**Step 2 — factor covariance.** `Sf = 12 × EWMA(36m)` covariance of
the demeaned monthly factor log returns (annualized).

**Step 3 — assembly.** `Σ = B·Sf·B′ + 1.0·diag(v)`, orthogonal
residuals, where `v_i = 12 × Σ_t w_t·(ỹ_{i,t} − β_i′f̃_t)²`
(`RESIDUAL_VAR_WEIGHT = 1.0`; the article measures tracking error
with the FULL covariance). Symmetrized.

**Parameters:** `HCGL_REG_LAMBDA = 1e-5` (the article's grid-chosen
value), `HCGL_SPAN = 36`, `HCGL_WARMUP = 12`, `FACTOR_COVAR_SPAN = 36`.
Remaining labeled approximation: factorlasso's internal EWMA weight
normalization inside the LASSO loss is re-implemented from the
documented objective (the package is uninstallable in this env).

**Diagnostics recorded per run:** number of fits (76),
mean cluster count (3.14), min eigenvalue across fits (0.0001 —
PSD every time), mean row-sparsity (0.0 — dense rows, expected: at
λ=1e-5 the row-group penalty is a shrinkage device).

## 5. SAA: risk budgeting (D5/D6, ported solver form)

At each quarter-end with the HCGL covariance `Σ`:

```
min_y  0.5·y′Qy − λ·Σ_i b_i·log(y_i),  y ≥ 1e-12;  w = y/Σy
```

- `Q = Σ / max(diag(Σ))` (reference scaling).
- `b_i = 1/9` equal risk budgets (the replication's exact choice; the
  article's dated group budgets are PDF-blocked, D6).
- `λ = w0′Qw0` where `w0` is the inverse-volatility start portfolio
  (reference's numerical scale).
- Long-only, NO group constraints (the replication applies
  `Constraints(is_long_only=True)` only; the article's group risk
  budgets/bounds are PDF-blocked, so the old build's guessed bands
  were removed, D5). Verified in the reference source.
- Solved with CVXPY/CLARABEL (the reference uses a custom CCD/ADMM
  on the same objective). Solve failure or degenerate scale raises
  `RuntimeError`.
- Weights held between quarter-ends (`saa_monthly =
  saa_q.reindex(me).ffill()`).

**Validation:** max |RC_i − 1/9| = 0.0000 across all 76 quarterly
rebalances — exact risk budgeting.

## 6. Signals (D2, reference construction ported)

Both signals are computed vs the **SAA benchmark return series**
(labeled choice): month `m` uses the SAA weights decided at the
latest quarter-end strictly before `m` (T+1, no look-ahead).

**Momentum** (`_momentum_raw`): EWMA(12m) long filter of
13m-vol-normalized benchmark-relative log returns.
`u_j = excess_j / ewma_vol_j` (vol = recursive EWMA, span 13, seeded
at the first squared return); `m_t = λ·m_{t−1} + √(1−λ²)·u_t` with
zero initial state, no mean adjustment; `λ = 1 − 2/(12+1)`.

**Low-beta** (`_low_beta_raw`): 12m EWMA regression beta of the
asset on the benchmark (log returns). Running means start at the
first return (InitType.X0); regression moments start at zero; zero
or non-finite betas → NaN.

**Scoring** (`_xs_score`): cross-sectional z-score
`(clip(raw, −5, +5) − mean)/std` with POPULATION std (ddof=0);
low-beta negated before scoring; NaN members score 0 (neutral).

**Alpha:** `blend` = 0.5·mom_z + 0.5·(−beta)_z (illustrative, D2);
`mom` = mom_z only; `lowbeta` = (−beta)_z only.

## 7. TAA: maximise alpha over tracking error (reference engine)

Monthly, vs the frozen SAA benchmark `w_b` (most recent quarterly SAA
vector), covariance = latest quarterly HCGL fit:

```
max_w   α′(w − w_b)
s.t.    √((w−w_b)′Σ(w−w_b)) ≤ te_cap        (2% or 4% ann.)
        ‖w − w_0‖₁ ≤ to_cap                  (turnover, D8)
        Σw = 1,  w ≥ 0
        w ≤ 0.35                             (te4 only, D9)
```

- `te_cap` = 0.02 / 0.04 (mode).
- `to_cap` = 2.02/12 per monthly rebalance (D8): the CONSTRAINT FORM
  (`‖w − w_0‖₁ ≤ TO_max` with drifted `w_0`) is ported from the
  reference; the VALUE 202%/yr is the article's stated TAA turnover
  (Exhibit 14). `w_0` = prior month's target weights drifted by the
  month's asset returns to the rebalance date (the reference's
  `apply_drift_to_weights_0`); first month `w_0 = w_b`.
- `w_max = 0.35` on te4 modes only (D9): the author's labeled choice,
  NOT a paper parameter — the unconstrained program reached 100% in
  a single name (max active tilt 76pp).
- Solved with CVXPY/CLARABEL. **On solver failure the fallback is
  HOLD** (`w_0`): zero turnover by construction, the only fallback
  that cannot violate the turnover cap. Fallback months are counted
  in `diag["taa_fallbacks"]`.
- Ex-ante TE is measured as `√(dw′Σdw)` on the fit covariance.

## 8. Rebalance schedule and execution timing

- **SAA + covariance:** quarterly (quarter-end month-ends).
- **TAA:** monthly (every month-end with a valid signal and SAA vector).
- **Execution (Convention A):** `B[t]` = weights decided at close `t`,
  held over `(t, t+1]`; the runner and `AlgoResult._recalculate`
  apply the one-row shift. T+1, matching the replication's
  `weight_implementation_lag=1`.
- **Costs:** 10 bps per one-way unit of traded notional
  (`res.fee = 0.001`; replication: `rebalancing_costs=0.0010`).
  Fee twins (2026-11-20): each mode has a `<mode>_net` twin that
  charges the 10 bps (`res.fee = 0.001`); the plain mode declares
  `res.fee = 0` and is GROSS of cost. The shared runner nets
  `res.fee` out of its summary stats, so the `_net` runner numbers
  match `res.equity` while the plain runner numbers are gross.
- **Track record:** starts at the first valid signal date (no
  zero-filling through warmup); reported on the fixed window
  2009-03-31 → latest data (`REPORT_START`).

## 9. Per-mode parameter table

| Parameter | rosaa_saa | te2* | te4* |
|---|---|---|---|
| `kind` | `saa` | `taa` | `taa` |
| `te_cap` | — | 0.02 | 0.04 |
| `to_cap_ann` | — | 2.02 | 2.02 |
| `w_max` | — | — | 0.35 |
| `signal` | — | `blend`/`mom`/`lowbeta` | `blend`/`lowbeta` |
| SAA cadence | quarterly | (benchmark) | (benchmark) |
| TAA cadence | — | monthly | monthly |
| HCGL refit | quarterly | quarterly | quarterly |
| HCGL λ / span / warmup | 1e-5 / 36m / 12m | same | same |
| Factors | SPY, TLT | same | same |
| Costs | 10 bps | 10 bps | 10 bps |
| Execution | T+1 | T+1 | T+1 |

*te2/te4 each have three/two signal variants; all other parameters
identical within the TE-cap group. Fee twins (2026-11-20): every mode
has a `<mode>_net` twin charging the 10 bps; the plain mode is gross
of cost — the table's "Costs" row describes the `_net` twin.

## 10. Worked example (dimensions)

At quarter-end 2021-12-31 (one of 76 fits): `Y` = 186×9 monthly log
returns (2006-03 → 2021-12), `F` = 186×2. Clusters: typically G=3,
e.g. {SPY,EFA,EEM,VNQ,DBC}/{AGG,IEF,TLT}/{GLD}. Group LASSO: B is 9×2
(18 loadings + penalty over 3 groups). `Sf` = 2×2 annualized.
`Σ` = 9×9 PSD. SAA solve: 9-dim log-barrier → w (sums to 1).
At month-end 2022-01-31: α = 9 z-scores; TAA program (te2):
9-dim linear objective, 1 SOC (TE), 1 L1 (turnover), simplex → w.

## 11. Reference results (for validation, not for fitting)

Validation run 2026-10-19, 2009-03-31 → 2026-10-16, NET of 10bp
(`res.equity`) — i.e. the `<mode>_net` variant; the plain modes are
gross of cost (see §8):

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `rosaa_saa` | 5.82% | 0.87 | −19.05% |
| `rosaa_taa_te2` | 7.26% | 1.05 | −16.82% |
| `rosaa_taa_te2_momonly` | 8.23% | 1.03 | −17.29% |
| `rosaa_taa_te2_lowbetaonly` | 5.21% | 0.97 | −17.41% |
| `rosaa_taa_te4` | 7.42% | 0.90 | −17.56% |
| `rosaa_taa_te4_lowbetaonly` | 4.44% | 0.74 | −18.53% |

Mechanics (229 solves/mode): te2 blend / te2 lowbetaonly /
te4 lowbetaonly CLEAN (0 fallbacks, ex-ante TE at cap, turnover
< 202%/yr, name caps respected); te2 momonly and te4 blend have
7/229 fallback months each (~3%, minor caveat); te4_momonly
EXCLUDED (91/229 fallbacks — diagnosed negative, sandbox only).
Article Exhibit 14 (different universe, for context only): Static
6.7%/11.0%/0.61/−38%; SAA 6.9%/8.6%/0.80/−30%; TAA
8.3%/8.8%/0.95/−24%; turnover 28% SAA / 202% TAA.

## 12. Known deviations and assumptions

- **D1 (HCGL):** closed by the port. Remaining: factorlasso's
  internal EWMA weight normalization re-implemented from the
  documented objective; factors are SPY+TLT (replication's choice),
  not the article's 7-factor set (needs licensed index histories).
- **D2 (alpha):** engine + signal construction ported. Remaining:
  50/50 blend is illustrative (docs), not a paper default; signal
  benchmark = SAA portfolio (article's benchmark PDF-blocked);
  no managers'-alpha sleeve (all 9 ETFs liquid).
- **D3 (panel):** eligibility machinery ported (12m warmup, loud
  failure); unexercised on our complete panel.
- **D4 (cadence):** confirmed — SAA + covariance quarterly, TAA
  monthly. (An earlier "equities monthly / alts quarterly" line was
  a misread; the replication is quarterly SAA.)
- **D5 (group limits):** replication is long-only only — no group
  constraints. Article's group budgets/bounds PDF-blocked; the old
  build's guessed bands removed. Verified in the reference source.
- **D6 (risk budgets):** confirmed equal 1/9 (article's dated group
  budgets PDF-blocked).
- **D7 (costs):** confirmed 10 bps + T+1 (replication conventions).
- **D8 (turnover):** constraint form ported; value 202%/yr from the
  article's Exhibit 14 (labeled). Fallback = HOLD.
- **D9 (name cap):** 35% on te4 only — author's labeled choice, not
  a paper parameter.
- **Runner accounting:** before the 2026-11-19 fix the shared runner
  recorded frictionless stats from B/X (ignoring `res.fee`);
  net-of-cost figures come from `res.equity`. Pre-fix runner CAGRs
  ran ~0.2–0.4pp above the net figures for the TAA modes (measured:
  te2 7.59 vs 7.26, te4 7.73 vs 7.42). Since the 2026-11-20 fee twins
  the plain modes reproduce those gross runner figures and the
  `<mode>_net` twins carry the net figures (runner nets `res.fee`).

## 13. Pseudocode

```
load 9-ETF daily panel (taa_prices.csv) -> month-end closes
mlr = monthly log returns
for each quarter-end t (expanding history through t):
    labels = ward_clusters(ewma36_corr(ewma36_demean(Y)))
    B = group_lasso(Y, F, labels, lambda=1e-5)      # SOCP
    Sf = 12 * ewma36_covar(ewma36_demean(F))
    Sigma[t] = B Sf B' + diag(resid_var)             # PSD check
    w_saa[t] = risk_budget(Sigma[t], budgets=1/9)    # log-barrier
bench_rets[m] = w_saa[prev_q(m)] . simple_rets[m]   # T+1
mom[m]  = ewma12( excess[m]/ewma13_vol[m] )          # zero init
beta[m] = ewma12_regression_beta(asset, bench)[m]
alpha[m] = xs_zscore(mom) [*0.5] + xs_zscore(-beta) [*0.5]
for each month-end m (TAA modes):
    w_b = w_saa[prev_q(m)]; w_0 = drift(w_prev, rets[m])
    w[m] = argmax alpha'(w-w_b)
           s.t. TE(w,w_b; Sigma[prev_q]) <= te_cap,
                ||w - w_0||_1 <= 2.02/12,
                sum w = 1, w >= 0, [w <= 0.35]
           fallback: w[m] = w_0  (HOLD)
B_daily = monthly w ffilled to trading days (from first valid signal)
X_daily = gross price relatives; report 2009-03-31 -> latest
```

## 14. Independent review

(Recorded 2026-10-19 after the spec was written; reviewer re-read
the spec against `strategy_rosaa.py` line by line.)

**Outcome: PASS with 3 fixes applied.**

1. **Fixed:** §7 originally said the turnover fallback was "the
   previous month's weights" without specifying drift. The code
   drifts `w_prev` by the month's returns to the rebalance date
   (`w_0`) before using it as both the turnover baseline and the
   fallback. Spec now states the drifted baseline explicitly —
   a builder implementing undrifted prior weights would get
   different turnover accounting.
2. **Fixed:** §11 originally carried the pre-turnover-cap MaxDD
   figures for te2/te4 in the blend-diagnosis paragraph. Corrected
   to the post-cap validated figures (te2 −16.72%, te4 −17.33%).
3. **Fixed:** §10 worked example said 191 monthly observations
   through 2021-12-31; recomputed from `data/taa_prices.csv` with
   the common-valid-period filter: 186 (4 month-ends lack a full
   9-ticker panel). Corrected, and the cluster composition softened
   to "typically ... e.g." since G varies by fit.

**Checks performed:** every parameter in §9 traced to a code
constant or registry entry (all match); the HCGL objective in §4
matches `_hcgl_betas` term by term (EWMA demeaning, normalized
weights, group weight `sqrt(|g|/G)`, λ=1e-5, no ℓ1); the signal
formulas in §6 match `_momentum_raw`/`_low_beta_raw`/`_xs_score`
(spans 12/13/12, clip ±5, ddof=0, first-obs init); the TAA program
in §7 matches `_taa_weights` (constraints, fallback, drift);
`REPORT_START`, `COST`, and the 6 registry keys match; the
excluded mode (`rosaa_taa_te4_momonly`) appears nowhere in the
promoted registry. No gaps found beyond the three fixes above.
