# Asym-Sticky-NCO: deterministic engines, the Table I grid, and what to promote

Both copies stay in `research/sandbox`. Nothing in this note is promoted.
The ML-gate exception remains this strategy only, approved 2026-11-08.

- `sandbox_strategy_asymstickynco.py` ("sticky"). Pinned monthly panel
  `data/asymstickynco_monthly.csv`. Seven modes. The 2×2 grid and the
  paper-code reading live here, as modes, not as new files.
- `sandbox_strategy_asymnco.py` ("sandbox"). One `published` mode.
  CVXPY Clarabel, kappa after EM, one-step posterior, intra-cluster weights.

Paper Table I, August 2020–December 2025, 65 months, 0 bps:
Asym-Sticky-NCO 13.41% CAGR, Sharpe 0.63, MaxDD −14.22%, 4 switches.
Plain NCO 10.65% / 0.58 / −14.48%. SPY 16.36% / 0.86 / −23.93%.

Sharpe in every table below is the paper's definition, from the
reproducing script: mean(portfolio − same-month `^IRX/100/12`) × 12,
divided by `std(portfolio) × sqrt(12)`, sample standard deviation.
The sticky file's `_stats` divides by the standard deviation of the
excess instead. On `paper_author` that changes Sharpe from 0.6277 to
0.6245. It is not the gap versus Table I.

## 1. Why 13.87% and 14.74% were the same code

There is no random seed in the library engine. The HMM init is a
median split and SLSQP starts from the previous book. The path still
moved, because OpenBLAS is built `DYNAMIC_ARCH` and SLSQP's internal
LAPACK plus the objective's `w'Σw` go through GEMM.

On this machine, before any code change, the pinned panel gave:

| How the process started | Library `asym_sticky_nco` | Plain NCO |
|---|---|---|
| Default thread pool | 13.865% / 0.756 / −17.16%, 4 switches | 10.0994% / 0.551 / −11.64% |
| `OMP/MKL/OPENBLAS_NUM_THREADS=1` | 13.880% / 0.755 / −18.10%, 4 switches | same 10.0994% |
| 8 threads | same as the default pool | same 10.0994% |

Repeat runs at a fixed thread count matched to the printed digit.
Plain NCO, whose covariance is better conditioned, did not move.
The asymmetric book did: MaxDD moved by about a point from a thread
count change alone.

The 2026-11-08 write-up of 14.74% / 0.81 / −15.85% is the same
mechanism on another CPU kernel, not a different algorithm. Calling
`openblas_set_num_threads(1)` after NumPy has loaded does not fix it.
OpenBLAS chooses the GEMM kernel from the thread count it sees at
load time. A later call shrinks the pool and leaves the kernel.

What the code does now, in both files, before `import numpy`:

- `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS`,
  `NUMEXPR_NUM_THREADS`, `VECLIB_MAXIMUM_THREADS`, and
  `RAYON_NUM_THREADS` are set to 1.
- Every loaded BLAS/OpenMP library is then told to use 1 thread.
- The library engine's covariance, ridge eigenvalues (Jacobi),
  Gaussian density, and SLSQP objective/gradient are serial CPython
  arithmetic, so the objective no longer goes through GEMM.
- SLSQP options are written out: library path `maxiter=500`,
  `ftol=1e-12`; paper-code path SciPy 1.18.1 defaults `maxiter=100`,
  `ftol=1e-6`, `eps=sqrt(machine epsilon)`.
- The paper-code book is snapped to 8 decimal places and renormalized
  before it becomes next month's start. That is smaller than the
  Table I rounding.
- The sandbox solver is Clarabel only, `max_threads=1`, with the
  solver's default tolerances written out. A failure raises. There is
  no SCS fallback.

### Proof, 2026-11-10

Three fresh processes with the default thread pool, one started at
1 thread, and one started at 8 threads. Each imports the strategy
module before NumPy. The sum of the 65 monthly returns, the first
return, and the last return matched to the printed float (difference
0, which is inside 1e-9) for all three:

| Engine | Return sum | First month | Last month |
|---|---:|---:|---:|
| `paper_author` | 0.7635673429845306 | 0.09848289211319747 | 0.02349517621415642 |
| Library `asym_sticky_nco` | 0.8469826918723946 | 0.03590123533940157 | 0.014337514123613428 |
| Sandbox on the pinned panel | 0.5918839446989798 | 0.03590126642103333 | 0.012452501501748972 |

Two in-process repeats of `paper_author` have max absolute weight
difference 0.

### Old versus new headlines

Pinned panel, paper Sharpe. "New" is the deterministic value.

| Book | Old print | New |
|---|---|---|
| Library asym, 2026-11-08 other machine | 14.74% / 0.81 / −15.85%, 4 | 15.5906% / 0.856 / −15.6562%, 4 |
| Library asym, this machine, default threads, before the fix | 13.865% / 0.756 / −17.16%, 4 | same new value |
| Library plain NCO | 10.10% / 0.55 / −11.64% | 10.1007% / 0.551 / −11.6367% |
| Sandbox, pinned panel | 10.34% / 0.54 / −15.56% | 10.3419% / 0.543 / −15.5603% |
| Sandbox, litscan cache (not re-run; cache absent) | 10.39% / 0.55 / −15.63% | unchanged record |

The sandbox number did not move. The library asymmetric number did,
because the objective and the BLAS kernel changed. That is the
allowed result change. Plain NCO moved by 0.07bp.

## 2. What the paper actually runs

The PDF's "Data and Code Availability" points at
`https://github.com/obo-cloud/sp500-asymmetric-nco`. That repository's
`src/asymmetric_nco.py` and `src/run_backtest_robust.py` are the script
that wrote Table I. Checked against `results/performance_metrics.csv`
and `results/weights_proposed_asym_nco.csv` on 2026-11-10 with
hmmlearn 0.3.3, scikit-learn 1.9.1, SciPy 1.18.1:

| | Their published weights, re-run here | Table I |
|---|---|---|
| Asym | 13.412751% / 0.6325 / −14.2222%, 4 switches | 13.41 / 0.63 / −14.22, 4 |
| Plain NCO | 10.647359% / 0.5804 / −14.4819% | 10.65 / 0.58 / −14.48 |

Weight max absolute difference versus their committed weights:
7e-8 asymmetric, 2e-7 plain.

The script, not the ambiguous sentences, decides the open choices:

| Choice | Text | What the script does |
|---|---|---|
| Sticky prior | Algorithm 1 says "fit with sticky prior κ". Eq 7 is a map applied to a transition matrix. | EM runs unconstrained. Eq 7 is applied after EM: add κ to the diagonal and renormalize. |
| Cluster returns | "Aggregate cluster returns." | The intra-cluster solution weights the member returns. Equal-weight is not what they run. |
| Posterior | Eq 8 writes `P(S_t \| x_1:t)`. Algorithm 1 writes `P(S_t = Bull \| X_1:t−1)`. | `predict_proba(X)[-1]`, the filtered probability of the last in-sample month. Not the one-step prediction. |
| HMM | "Gaussian HMM", no covariance type, no seed, no tolerance. | hmmlearn, diagonal covariance, `random_state=42`, 60 iterations, absolute log-likelihood tolerance 1e-2, `min_covar=1e-3`. |
| Ridge | Eq 4 adds `max(0, 1e-6 − λ_min) I`. | If `λ_min < 1e-8`, add `(\|λ_min\| + 1e-6) I`. |
| Risk-free target | Eq 2 puts τ_t next to R_{i,t}. | One scalar, the holding month's `^IRX/100/12`, subtracted from every month in the window. |
| zVIX | "Standardized VIX level." | Causal expanding z-score, `min_periods=12`. |
| Turnover | Mean `\|\|w_t − w_{t−1}\|\|_1`. | `DataFrame.diff()`, which drops the first NaN, so 64 terms, not versus w_0. |
| SLSQP | Not stated. | No analytic gradient, raw L1, start at the un-normalized cluster slice of w_prev, SciPy defaults. |
| Window | Algorithm 1, `R_{t−L:t−1}`, `X_{1:t−1}`. | 24 months strictly before the holding month. The holding month's return is not in the signal. |

The holding-month risk-free rate is one month ahead of the decision
close. Replacing it with the decision month's rate, on their file,
moves CAGR from 13.4128% to 13.4135% and leaves MaxDD and the switch
count unchanged. `paper_author` uses the decision month. That is the
only intentional deviation from their script, and it is there because
Convention A and the no-lookahead rule forbid the other one.

On their file, our `paper_author` (decision-month rf, 8-decimal snap)
prints 13.413481% / 0.6326 / −14.222186%, 4 switches.
`plain_nco_paper` prints 10.647360% / 0.5804 / −14.481854%.
Both match Table I at the precision the paper prints.

Holding-month regime dates in their `regime_timeline.csv`, and the
same dates from `paper_author` on our pinned panel (decision month is
one month earlier): Bear from May 2022, Bull from August 2022, Bear
from September 2022, Bull from November 2022 through December 2025.
Four switches. The 2026-11-08 library regime path (Bear in the second
half of 2021, then February 2022–May 2023) is a different HMM.

### 2×2 on the library engine

Same pinned panel, library HMM (full covariance, median-split init,
one-step posterior), only the two switches the previous note isolated.
Paper Sharpe.

|  | Equal-weight clusters | Intra-cluster weights |
|---|---:|---:|
| Kappa inside EM | 15.5906% / 0.856 / −15.66%, 4 | 15.3348% / 0.824 / −17.08%, 4 |
| Kappa after EM | 18.4727% / 0.763 / −17.07%, 0 | 17.4305% / 0.712 / −17.07%, 0 |
| Table I | 13.41 / 0.63 / −14.22, 4 | 13.41 / 0.63 / −14.22, 4 |

The interaction is real and none of the four cells is Table I.
Kappa-after on this HMM never switches. The old claim that
equal-weight clusters are what reproduce Plain NCO was about this
engine only: library plain equal-weight is 10.10% / 0.55 / −11.64%,
and library plain was never the paper's plain NCO.

### The same two switches on the paper-code HMM

Author file, filtered posterior, holding-month rf, their ridge.
This is the grid that can actually hit the table.

|  | Equal-weight | Intra-cluster |
|---|---:|---:|
| Kappa after EM, filtered | 18.43% / 0.88 / −14.22%, 4 | **13.41% / 0.63 / −14.22%, 4** |
| Kappa after EM, one-step instead of filtered | — | 16.20% / 0.66 / −17.07%, 0 switches |

On our pinned panel the winning cell, with decision-month rf, is
`paper_author`: 13.3124% / 0.628 / −14.2223%, 4 switches.
Equal-weight on the same HMM is 18.21% / 0.87 / −14.22%.
One-step on the same HMM is 16.09% / 0.65 / −17.07%, 0 switches.

The text that justifies the winning cell: eq 7 is a map from a fitted
matrix, which is "after EM"; Lopez de Prado NCO aggregates a cluster
by the intra-cluster solution; eq 8 and `predict_proba()[-1]` are the
filtered probability. Algorithm 1's "fit with sticky prior" is
satisfied by fitting and then applying the prior the paper wrote down.
The one-step reading of Algorithm 1 step 5 is the cell that never
switches and misses the table by about three points of CAGR.

## 3. Robustness of `paper_author`

XLC launched in June 2018. With a 24-month window the first holding
month is August 2020. There is no earlier out-of-sample month for this
universe. The pinned file ends December 2025. A Yahoo pull on
2026-11-10, adjusted closes, last trading day of each month, July 2018
through October 2026, matches the pinned sector returns to 8e-7.
November 2026 is incomplete and is excluded.

| Sample | `paper_author` | `plain_nco_paper` | SPY |
|---|---|---|---|
| Paper window, pinned (65 months) | 13.3124% / 0.628 / −14.2223%, 4 | 10.5080% / 0.571 / −14.4819% | 16.21% / 0.85 / −23.93% |
| Paper window, fresh Yahoo (65) | 13.31% / 0.628 / −14.22%, 4 | 10.51% / 0.571 / −14.48% | 16.21% / 0.85 / −23.93% |
| After the paper, Jan–Oct 2026 (10) | 14.34% / 0.47 / −8.30%, 0 new switches | 12.01% / 0.65 / −6.27% | 14.18% / 0.72 / −5.76% |
| Full, Aug 2020–Oct 2026 (75) | 13.45% / 0.59 / −14.22%, 4 | 10.71% / 0.58 / −14.48% | 15.93% / 0.84 / −23.93% |

The post-paper book stayed Bull. Over those 10 months it did not beat
SPY on Sharpe or on drawdown. Over the 75 months the paper's claim
still holds: smaller MaxDD than SPY (−14.22% vs −23.93%), lower CAGR,
lower Sharpe. The 2022 drawdown is still the worst one.

Sensitivity, one knob at a time, pinned panel, `paper_author` base
(γ=1.2, κ=0.30, δ=0.65, L=24):

| Knob | CAGR / Sharpe / MaxDD / switches |
|---|---|
| γ = 0.8 | 12.64% / 0.60 / −14.22% / 4 |
| γ = 1.0 | 12.70% / 0.60 / −14.22% / 4 |
| γ = 1.2 | 13.31% / 0.63 / −14.22% / 4 |
| γ = 1.5 | 13.30% / 0.63 / −14.22% / 4 |
| κ = 0.2 | 11.37% / 0.51 / −19.22% / 6 |
| κ = 0.3 or 0.4 | 13.31% / 0.63 / −14.22% / 4 |
| δ = 0.60 | 11.37% / 0.51 / −19.22% / 6 |
| δ = 0.65 or 0.70 | 13.31% / 0.63 / −14.22% / 4 |
| L = 12 | 22.13% / 0.97 / −16.80% / 8 |
| L = 18 | 15.19% / 0.75 / −16.48% / 6 |
| L = 24 | 13.31% / 0.63 / −14.22% / 4 |
| L = 36 (53 months inside the paper dates) | 2.45% / 0.02 / −31.51% / 4 |

κ and δ reproduce Table IV's two-level plateau on our panel. The weak
corner is 11.37% / −19.22% / 6 switches against the paper's 11.47% /
−19.22% / 6. Gamma moves CAGR by under a point and does not move
MaxDD or the switch count. The 24-month window is not on a plateau.
Twelve and thirty-six months are different strategies.

Turnover of `paper_author` on the pinned panel: 31.96%/mo over 65
terms against w_0 = 1/11, and 30.96%/mo over the 64 consecutive
changes. Table I prints 30.48%/mo. The author's `diff()` drops the
first row, so 30.96 versus 30.48 is the data gap, not the 65-versus-64
definition.

No lookahead in the signal. Corrupting the last XLK return changes the
last holding-month return and leaves every earlier return and every
weight unchanged. The weight that earns month t is built from data
through t−1.

## 4. Recommendation

Promote `paper_author` from `sandbox_strategy_asymstickynco.py`.
Do not promote the sandbox file. Do not delete it.

`paper_author` is the implementation that reproduces Table I, on the
paper's own monthly file to the printed precision and on our pinned
panel to about 10bp of CAGR with the same MaxDD and the same four
switch months. The κ/δ plateau in Table IV shows up on our panel.
The extended sample through October 2026 keeps the smaller drawdown
versus SPY.

The sandbox file is the other reading (one-step posterior, 30-iteration
full-covariance EM, CVXPY). It is a stable 10.34% / 0.54 / −15.56% on
the pinned panel and does not reproduce Table I. Keeping it documents
that reading. It is not a second candidate.

Do not promote the library `asym_sticky_nco` mode. After the
determinism fix it is 15.59% / 0.86 / −15.66%. That is farther from
Table I than the old 14.74% print, and the 2×2 shows the library HMM
cannot reach the table by flipping kappa or the cluster weights.

What the promotion PR has to do, and this PR does not:

1. Copy the sticky file to `strategy_asymstickynco.py` and drop the
   sandbox prefix. Leave the sandbox file in place (§4.2 step 7).
2. The spec at `docs/specs/strategy_asymstickynco.md` has to be
   reviewed by someone who did not write it (§4.4). The reviewer has
   to check the paper-code path, not only the library path: diagonal
   HMM, filtered posterior, decision-month rf, 8-decimal snap.
3. Convention A, last-trading-day labels, `from_registry` copying,
   `ensure_cache`, `SELF_LOADING`, and a root CI test modeled on
   `tests/test_asymstickynco.py`.
4. A throwaway runner pass with `strategy_asymstickynco` plus a couple
   of existing strategies (§4.2 step 3b). Not the full library.
5. One paper-map row per promoted mode, edited in place, then
   `python3 data/generate_paper_map_md.py`.
6. An entry in `research/sandbox/PROMOTED.md`. The PDF is already at
   `docs/literature/supriadi_2026_asymnco.pdf`.
7. `hmmlearn==0.3.3` is already in `requirements.txt` because
   `paper_author` imports it. The promotion PR should not loosen that
   pin. Seed 42 with a different hmmlearn or scikit-learn can move
   the KMeans init and the whole path.
8. Disclose the authors' PBO of 0.85 and the window sensitivity above.
   The defendable claim, which is also the paper's claim in Section V,
   is the κ/δ plateau, not a claim that 24 months is uniquely right.
9. Result-change disclosure: the promoted headline is 13.3124% /
   0.628 / −14.2223% on the pinned panel, not 14.74% and not 13.87%.

Maulin has not approved promotion. This PR does not copy the file to
the repo root.
