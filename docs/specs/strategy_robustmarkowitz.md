# Implementation Spec — Victoria-Feser Robust Markowitz (Victoria-Feser, 2000)

Source: Maria-Pia Victoria-Feser, "Robust Portfolio Selection" (research
performed at the London School of Economics, 1994–1996; dated August 17,
2000). SSRN Electronic Journal, DOI 10.2139/SSRN.1763322. PDF:
`docs/literature/victoria-feser-2000-robust-portfolio-selection.pdf`
(26 pages; author's open-access copy from the University of Geneva
archive, https://archive-ouverte.unige.ch/unige:5855).

Replication status: **labeled reconstruction, PARTIAL**. The paper's
numbers are NOT reproducible from the paper alone: its application uses
proprietary TASS CTA data (7 commodity trading advisors, Jan 1985–Oct
1994) that is not available, and its simulation reports frontiers/weight
distributions as figures, not tables. What is implemented exactly is the
paper's optimizer (eqs 1–5), its robust reweighted-MVE estimator
(eqs 50–52), and its Section 2 simulation design (reproduced numerically
as a structural check). The live strategy runs the paper's method on a
7-ETF universe (deviation D1) — it is a method transplant, not a
replication of the paper's TASS results.

Implementation: `strategy_robustmarkowitz.py`, class `RobustMarkowitz`,
registry `ROBUSTMARKOWITZ_MODE_REGISTRY` (also exported as
`MODE_REGISTRY`). `SELF_LOADING = True`.

## 1. Modes

| Mode | Estimator | λ (risk aversion) | Role |
|---|---|---|---|
| `robustmv` | robust (reweighted MVE, eqs 50–52) | 2.0 | Headline — the paper's robust optimizer |
| `classicalmv` | classical (sample mean/covariance) | 2.0 | Control — the paper's MLE comparator |
| `robustmv_lowrisk` | robust (reweighted MVE, eqs 50–52) | 8.0 | Low-risk point on the paper's frontier |

The paper traces the whole efficient frontier over λ; λ = 2.0 and 8.0 are
two fixed points on it (builder choice B3/D4), in monthly decimal units.
`classicalmv` exists so the robust edge is measured against the paper's
own comparator on identical universe/window/λ — never quote `robustmv`
without it.

Per-mode registry entries carry: `label`, `tickers` (role → ticker, see
§2), `estimator` (`"robust"` or `"classical"`), `lam`, `citation`.
Labels verbatim: robustmv = "Victoria-Feser robust Markowitz
(reweighted MVE, lambda=2)"; classicalmv = "Classical Markowitz control
(sample mean/covariance, lambda=2)"; robustmv_lowrisk = "Victoria-Feser
robust Markowitz, low-risk point (lambda=8)". The `citation` strings are
descriptive provenance text (quoted in the file; they restate the
mode's estimator/λ and its paper reference and carry no behavior).
Modes are constructed via `RobustMarkowitz.from_registry(mode)`; mode
names are lower-cased before lookup and an unknown mode raises
`ValueError`. The constructor passes `min_history_months=60` to the
`Algo` base class.

## 2. Universe and data (exact roles)

Seven investable assets (mirroring the paper's N = 7) plus a risk-free
rate used ONLY for the standalone Sharpe calculation (never weighted):

| Role | Ticker | Asset |
|---|---|---|
| `us_equity` | SPY | US equity |
| `intl_equity` | EFA | Developed ex-US equity |
| `em_equity` | EEM | Emerging-markets equity |
| `long_bonds` | TLT | Long Treasuries |
| `gold` | GLD | Gold |
| `reits` | VNQ | REITs |
| `commodities` | DBC | Commodities |
| `cash` | BIL | Risk-free rate (Sharpe only; weight always 0) |

Data inputs:

- Pinned daily panel `data/robustmarkowitz_daily.csv`: daily closes for
  the 8 tickers above from `data/taa_prices.csv`, sliced from
  **2006-02-01** (DBC inception — the binding constraint), duplicate
  dates dropped (keep first), zeros replaced with NaN. These transforms
  are applied by the BUILDER (and by the strategy's refresh path,
  `_download_daily()`); the normal load path (`_load_daily()`) reads
  the pinned CSV as-is (date parsing only — no re-sort, no re-slice).
  Built by
  `data/pull_robustmarkowitz_inputs.py`, registered in
  `data/ensure_cache.py` as `"robustmarkowitz_daily.csv":
  "pull_robustmarkowitz_inputs.py"`, loaded via
  `ensure_cache("robustmarkowitz_daily.csv")` at import. Committed in
  the repo (`.gitignore` exception) so the pinned numbers reproduce
  exactly; md5 `27c19dd07d94e08a1e819124a8c35e5b`, 6,688 rows,
  2006-02-01 → 2026-11-10, byte-identical to the sandbox pin the
  strategy was validated on.
- Refresh path: `ROBUSTMARKOWITZ_REFRESH=1` re-reads
  `data/taa_prices.csv` with the identical transform and rewrites the
  pinned file. A refresh can move measured figures (the repo panel is
  restated by its own builder); re-run validation and update the
  docstring numbers if it does.
- Monthly closes: forward-fill the daily panel (last traded price),
  then take the last observation of each calendar month
  (`resample("ME").last()`); the resulting index is tz-naive
  (`tz_localize(None)` — the panel itself is tz-naive). A trailing
  PARTIAL month is dropped: if
  the last daily observation is more than 2 calendar days before its
  calendar month-end, that month's row is removed (its "month-end
  close" would not be a month-end close).
- Monthly returns: `pct_change` on the monthly closes (no filling).

Panel contract: **SELF_LOADING — `Algo.prepare_panel`'s panel is
ignored; `run()` loads the pinned panel itself.** No trimming is
applied by the runner path: the strategy computes month-end closes from
the full daily panel starting 2006-02-01 and emits decisions only where
the full 60-month estimation window exists (compute-first, no pre-trim;
the warmup is intrinsic to the estimator, and any external trim of the
daily panel before 2006-02-01 + 60 months would shift the first
decision). First decision: month-end Feb 2011 (using returns Mar 2006–
Feb 2011 … see §3), first portfolio return month Mar 2011.

## 3. Signal computation (per decision month-end `i`)

Let the monthly closes be indexed by month-ends `0..M-1` and monthly
returns `r_t` (first return at index 1). A decision is made at every
month-end index `i` with `60 <= i <= M-2`:

1. Estimation window: the 60 monthly returns at indices
   `i-59 .. i` (i.e. `mret.iloc[i-59 : i+1]`), a (60 × 7) matrix `R`
   over the 7 investable assets (BIL excluded). If ANY entry is NaN
   the month is skipped (no decision, no zero-fill).
2. Estimates (μ, Σ) from `R`:
   - **Classical** (`classicalmv`): μ = column means of `R`;
     Σ = sample covariance (`np.cov`, ddof=1).
   - **Robust** (`robustmv`, `robustmv_lowrisk`) — paper eqs (50)–(52)
     with deviation D2 for the initial estimator:
     a. Initial centre/scale: sklearn `MinCovDet(random_state=0)`
        (FastMCD) fit on `R` → location `μ₀`, covariance `Σ₀`.
        (Paper: S-PLUS MVE routine — see §7/D2.)
     b. Squared Mahalanobis distances
        `d²_t = (y_t − μ₀)' Σ₀⁻¹ (y_t − μ₀)` (pseudo-inverse).
     c. Hard weights (eq 50): `w_t = 1` if `d²_t <= χ²_{7, 0.975}`
        (= 16.013), else `w_t = 0`.
     d. Reweighted mean (eq 51): `μ̃ = Σ w_t y_t / Σ w_t`.
     e. Reweighted covariance (eq 52):
        `Σ̃ = Σ w_t (y_t − μ̃)(y_t − μ̃)' / (Σ w_t − 1)`.
     f. Fallback guard (builder choice B5/D6 — the paper has no such
        rule): if ANY step of the robust computation raises (the
        MinCovDet fit, the pseudo-inverse/distances, or the
        reweighting), or fewer than N+2 = 9 observations survive the
        cutoff, use the classical estimates for that month instead and
        count the fallback; on an exception the month's recorded
        `n_kept` is 0. (Measured: 0 fallbacks in 188 months; mean
        survivors 42.9 of 60. The classical mode records `n_kept` = 60,
        the full window, by construction.)
3. Ridge (B5/D5, both estimators): `Σ += 1e-8 · s · I` before
   optimizing, where `s = trace(Σ)/7`; if `trace(Σ)` is non-finite or
   ≤ 0 then `s = 1e-8` (so the added term is `1e-16 · I` in that
   degenerate case). Immaterial to weights; prevents singular-matrix
   failures.
4. Optimizer — paper eqs (1)–(5): maximise `μ'p − λ · p'Σ p` subject to
   `p >= 0` (each weight also bounded above by 1.0) and `Σ p = 1`.
   Solved with SLSQP (`scipy.optimize.minimize`, analytic gradient,
   start = equal weights, maxiter 500, ftol 1e-12). On solver failure
   or non-finite result: fall back to equal weights (1/7 each) for
   that month. Weights are clipped at 0 and renormalized to sum 1.
5. The decision weights `w_i` are held over the FOLLOWING month: the
   portfolio return booked at month-end `i+1` is
   `w_i · r_{i+1}` (investable assets only; BIL never weighted — the
   portfolio is always fully invested, exactly as the paper's problem
   states). Edge case, stated for completeness: only the ESTIMATION
   window is NaN-screened (step 1); if `r_{i+1}` itself contained a
   NaN the booked return would be NaN. This cannot occur on this
   panel — monthly closes are forward-filled before returns are
   taken, so every month has a close for every ticker.

## 4. Portfolio construction and the runner contract

- Long-only, fully invested, no cash sleeve, no turnover penalty, no
  transaction costs (0 bps), no target-return constraint, no shrinkage.
- Rebalance: monthly, at month-end, per §3. Execution timing follows
  Convention A: `run()` returns an `AlgoResult` whose B is
  decision-aligned through the synthetic encoding below (the strategy
  does NOT shift anything itself beyond the encoding's construction).
- **Runner encoding (synthetic B/X, trinitypub/etfrot precedent).**
  The real decision weights are monthly and the runner recomputes
  returns from B/X with no cost term, so `run()` returns a
  single-column synthetic pair:
  - Column name: the mode name upper-cased (e.g. `ROBUSTMV`).
  - Index: the first decision month-end, followed by every portfolio
    return month-end (189 rows for 188 return months).
  - `X` (price relatives): 1.0 on the first row, then `1 + r_t` for
    each portfolio return month.
  - `B`: 1.0 on every row.
  The runner's `B.shift(1)` alignment then reproduces the standalone
  equity curve exactly: max |rebuilt − standalone| = 1.11e-16 over 188
  months (all three modes). Gross = net (0 bps).
- `run()` constructs the result as `AlgoResult(X, B, initial_wealth=1.0)`.
- Diagnostics attached to the result object (not used by the runner):
  `decision_weights` (the true monthly 7-asset weights), `port_ret`,
  `equity_curve`, `n_kept` (robust survivors per decision month; 60
  for the classical mode, 0 for a robust month that fell back via an
  exception), `fallbacks`, `n_fallback`, `mean_turnover` — the mean
  over ALL decision months of Σ|w_t − w_{t−1}|, with the first decision
  month's difference counted as 0 (pandas `diff()` semantics: the
  first row's abs-sum is 0.0 and is included in the mean).

## 5. Paper-simulation check (structural validation)

`_paper_simulation()` in the strategy file reproduces the paper's
Section 2 design numerically. Exact protocol (every detail below is
load-bearing for reproducing the table):

- **True parameters** (paper eqs 9–11, decimals):
  μ = [0.0325, 0.0546, 0.0227, 0.0645, 0.0702, 0.0444, 0.0611];
  σ = [0.00967, 0.01435, 0.00133, 0.01961, 0.02001, 0.01172, 0.01731];
  correlation matrix (rows/cols in the same asset order):
  ```
  [ 1.00, -0.54,  0.07,  0.28, -0.46,  0.73,  0.09]
  [-0.54,  1.00,  0.43, -0.35,  0.38, -0.44,  0.04]
  [ 0.07,  0.43,  1.00, -0.54,  0.25, -0.22, -0.31]
  [ 0.28, -0.35, -0.54,  1.00, -0.09,  0.52,  0.07]
  [-0.46,  0.38,  0.25, -0.09,  1.00, -0.23,  0.04]
  [ 0.73, -0.44, -0.22,  0.52, -0.23,  1.00,  0.50]
  [ 0.09,  0.04, -0.31,  0.07,  0.04,  0.50,  1.00]
  ```
  True covariance `Σ_true = (σ σ') ⊙ corr` (min eigenvalue of the
  correlation matrix: 0.0969 > 0).
- **Design: four groups, 20 FRESH datasets each (80 total, unpaired).**
  Groups in evaluation order: `MLE 0%`, `MLE 1%`, `Rob 0%`, `Rob 1%`.
  Each group draws its OWN 20 datasets of 120 observations from the
  7-variate normal (μ, Σ_true) — clean and contaminated groups, and
  classical vs robust groups, are evaluated on DIFFERENT data (this
  mirrors the paper's "40 sets, half contaminated" at the level of
  group counts: 20 clean + 20 contaminated per estimator, but the
  implementation does not pair the datasets across groups).
- **RNG**: one shared `numpy.random.default_rng(0)` consumed
  sequentially in group order; within each set, first the data draw
  (`multivariate_normal`), then — contaminated groups only — the mask
  draw.
- **Contamination** (the `1%` groups): a Bernoulli per-CELL mask,
  `mask = rng.random(R.shape) < 0.01`, and contaminated cells are
  multiplied by 10 (`R = where(mask, 10·R, R)`). Expected 1% of cells
  per dataset — NOT exactly 1%, and not per-series.
- **Per-set portfolio**: the minimum-variance portfolio at a FIXED 6%
  expected return, computed from the set's ESTIMATED (μ̂, Σ̂) —
  classical estimates for the MLE groups, the §3 robust estimates for
  the Rob groups — by a dedicated solver (distinct from §3 step 4):
  minimise `w' Σ̂_r w` (Σ̂_r = estimated Σ with the §3 step-3 ridge)
  subject to `Σ w = 1` AND `μ̂' w = 0.06`, bounds `0 <= w <= 1`; SLSQP
  with analytic gradient `2 Σ̂_r w`, start = equal weights, maxiter
  500, ftol 1e-12; on solver failure or non-finite result use equal
  weights; clip at 0 and renormalize to sum 1.
- **Scoring** (against the TRUE parameters, per set, then averaged):
  weight dispersion = the mean across the 7 assets of the across-set
  standard deviation of the weights (numpy std, ddof=0) — a per-group
  statistic, not per-set; true risk = mean over sets of
  `sqrt(w' Σ_true w)`; true E[R] = mean over sets of `μ' w`. (For
  reference, the true-parameter optimum at the 6% target is
  w = [0.07, 0.28, 0.00, 0.27, 0.19, 0.00, 0.18] with true risk
  0.0081/month.)

Measured 2026-11-11:

| Group | Weight dispersion | True risk | True E[R] |
|---|---|---|---|
| MLE 0% | 0.028 | 0.0082 | 0.0600 |
| MLE 1% (contaminated) | 0.129 | 0.0092 | 0.0575 |
| Rob 0% | 0.038 | 0.0081 | 0.0597 |
| Rob 1% (contaminated) | 0.033 | 0.0082 | 0.0600 |

The paper's finding reproduces: contamination scatters the classical
weights (dispersion ×4.6), pushes true risk +12% and E[R] below target,
while the robust weights/risk/E[R] are unchanged.

## 6. Validation — ours (no published live numbers exist)

The paper publishes no backtest of this method on a tradable universe
(its application is the unreproducible TASS study), so validation is:
(a) the §5 structural reproduction, and (b) the live head-to-head of
the robust modes against the paper's own classical comparator on
identical universe/window/λ. Window: Mar 2011 – Oct 2026 (188 months),
0 bps. Statistic definitions (standalone `_stats()`): equity
`E = Π(1 + r_t)`; CAGR = `E^(12/n) − 1` with `n` = number of return
months; Vol = std of the monthly portfolio returns (ddof=1) × √12;
Sharpe = mean(r − rf) / std(r − rf) (ddof=1) × √12, rf = monthly BIL
returns over the same months; MaxDD = min of `E/E_cummax − 1`;
Calmar = CAGR / |MaxDD|.

| Mode | CAGR | Vol | Sharpe | MaxDD | Calmar | Total |
|---|---|---|---|---|---|---|
| `robustmv` | 10.47% | 15.62% | 0.62 | −26.45% | 0.40 | +375.88% |
| `classicalmv` | 7.12% | 13.01% | 0.48 | −25.58% | 0.28 | +193.54% |
| `robustmv_lowrisk` | 11.72% | 13.91% | 0.77 | −23.65% | 0.50 | +467.84% |

Mean weights: robustmv SPY 0.663 / GLD 0.193 / VNQ 0.075 / DBC 0.059 /
TLT 0.006 / EEM 0.005 / EFA 0.000; classicalmv SPY 0.550 / GLD 0.238 /
TLT 0.107 / VNQ 0.053 / DBC 0.049 / EEM 0.003 / EFA 0.000;
robustmv_lowrisk SPY 0.619 / GLD 0.177 / TLT 0.098 / DBC 0.058 /
VNQ 0.039 / EEM 0.010 / EFA 0.000. Turnover
(mean monthly Σ|Δw|): robust 0.217, classical 0.204, low-risk 0.170.

Runner figures (runner stats convention: CAGR annualized by calendar
years, Sharpe = CAGR/vol) are recorded in the promotion PR and, after
the next full run, in `data/final_summary_report.csv`; they differ
from the standalone Sharpe above by construction (excess-over-BIL vs
CAGR/vol), not by returns — the runner rebuilds the identical equity
curve (§4).

## 7. Known discrepancies and gaps (do not hide)

- **D1 — Universe.** The paper's 7 TASS CTAs are unavailable
  (proprietary). We use 7 liquid ETFs + BIL (risk-free only). The TASS
  application itself (Section 4: classical overweights CTAs 2/4/5,
  underweights 7) is NOT reproduced and cannot be claimed.
- **D2 — Initial robust estimator.** The paper's MVE came from the
  S-PLUS routine of its day. We use sklearn `MinCovDet` (FastMCD,
  Rousseeuw & Van Driessen 1999) — the modern successor with the same
  50% breakdown point and affine equivariance. The paper's own
  reweighting (eqs 50–52, χ²_{N,0.975} cutoff) is then applied on top;
  since MinCovDet already reweights internally at the same cutoff, the
  second pass is near-idempotent. The operative difference from the
  paper is MCD-instead-of-MVE as the initial estimator.
- **D3 — Estimation window.** 60 months trailing (builder choice). The
  paper's simulation used 120 observations; a 120-month live window
  would start decisions only in 2016 and leave ~128 months. 60 months
  keeps 188 decision months while exceeding N = 7 by ~8×.
- **D4 — λ points.** λ = 2.0 / 8.0 are two points on the paper's
  frontier, not the frontier.
- **D5 — Numerical ridge.** `+1e-8 · trace/N · I` on Σ (both
  estimators). Immaterial; solver stability only.
- **D6 — Classical fallback guard.** MinCovDet failure or < N+2
  survivors → classical estimates for that month (counted; 0 in 188
  months). The paper has no such rule.
- **Live-edge caveat.** The robust mode's live edge (+3.35pp CAGR,
  +0.14 Sharpe over the classical control) rides a heavier SPY tilt
  (mean weight 0.663 vs 0.550) rather than demonstrably cleaner
  estimation, and live turnover is NOT lower for the robust mode
  (0.217 vs 0.204). Both estimators produce the same corner solutions
  (EFA mean weight 0.000). Read the live result as "the method
  transplant did not hurt and modestly helped on this window", not as
  proof of the paper's mechanism in live data — the mechanism evidence
  is the §5 simulation.

## 8. Drawdown anatomy (observed, this build)

1. **2026 selloff (worst).** robustmv peak Feb 2026 → trough Oct 2026
   (end of data), −26.45%, not yet recovered. A fully-invested
   SPY/GLD-heavy book with no cash sleeve rides a market-wide decline;
   the χ² screen separates asset-specific extremes, not market-wide
   moves. Robust estimation protects against idiosyncratic outliers,
   not beta.
2. **2022 tightening bear.** robustmv peak Dec 2021 → trough Sep 2022,
   −24.95%, recovered Mar 2024 (calendar 2022 −21.0% vs classical
   −20.6%). Stocks and bonds fell together; the optimizer had crowded
   into SPY/GLD (TLT mean weight 0.006), so no bond offset, and the
   60-month window adapted slowly.
3. **COVID crash.** robustmv peak Dec 2019 → trough Mar 2020, −19.45%,
   recovered Jul 2020 (calendar 2020 +18.3% vs classical +3.8%). The
   heavier SPY tilt hurt into the crash and helped in the V-recovery —
   the same tilt that hurt in 2022; do not read 2020 as robustness
   working.

## 9. Maintenance

- Any change to the estimator (MCD/MVE, χ² cutoff, reweighting
  eqs 50–52), λ values, the 60-month window, or the universe → update
  §1–§3, §7, and the strategy docstring (PAPER-UNIQUE ITEMS B1–B6,
  SOURCE, WHERE TO FIND RESULTS).
- Any change to the optimizer (objective, constraints) → update §3–§4
  and the docstring SOURCE (eqs 1–5) + ALGORITHM INTUITION.
- New validation run → update §5–§6 and §8 with the new figures;
  replace measured numbers, do not delete the paper's claims.
- This spec is the §4.4 builder-grade spec for
  `strategy_robustmarkowitz.py`; update it on every config/logic/data
  change, same trigger as the docstring maintenance note.
