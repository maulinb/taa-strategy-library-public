# Algorithm Strat: Asymmetric Downside-Aware Sticky-NCO Sector Rotation — Supriadi (2026)

Source: Supriadi, "Mitigating Return Drag and Regime Whipsaws in Sector
Rotation: An Asymmetric Downside-Aware Nested Clustered Optimization
Framework", arXiv:2611.05310, submitted Nov 3, 2026.
https://arxiv.org/abs/2611.05310
Build: `strategy_asymstickynco.py` (root). PROMOTED 2026-11-10 with
the two Table I modes only: `paper_author` and `plain_nco_paper`.
The other five grid cells stay in
`research/sandbox/sandbox_strategy_asymstickynco.py` (research
record; the library engine does not match Table I and must not be
quoted as the paper).
The other implementation of this paper is
`research/sandbox/sandbox_strategy_asymnco.py`
(spec `docs/specs/strategy_asymnco.md`). That copy is a different
engine. On the pinned panel it prints 10.34% / 0.54 / −15.56%. This
file's `paper_author` mode prints 13.3124% / 0.628 / −14.2223%.
Do not treat them as the same strategy.
Status: published paper with full methodology and performance tables
(Tables I–V); implemented faithfully from the full text (v1), not the
abstract. All core parameters are published in the paper.
Literature: `docs/literature/supriadi_2026_asymnco.pdf`
(arXiv:2611.05310; the byte-identical
`arxiv-2611_05310_strategy_asymstickynco.pdf` was removed).
ML-gate exception for this strategy only, approved 2026-11-08.
Verdict: PARTIAL-to-good (validation below).

The bet, in one sentence: crash risk is asymmetric and regimes are
persistent, so clustering sectors by joint downside behaviour and
conditioning a nested optimizer on a sticky regime buys most of the
bull return at a fraction of the bear drawdown.

## Universe

Exactly 11 GICS sector SPDR ETFs, fixed (no point-in-time membership,
no additions or substitutions):

| Ticker | Sector |
|---|---|
| XLK | Information Technology |
| XLF | Financials |
| XLV | Health Care |
| XLE | Energy |
| XLI | Industrials |
| XLY | Consumer Discretionary |
| XLP | Consumer Staples |
| XLU | Utilities |
| XLB | Materials |
| XLRE | Real Estate |
| XLC | Communication Services |

Supporting series (never holdings): SPY (S&P 500 — the HMM's return
feature and the sanity anchor), ^VIX (the HMM's volatility feature),
^IRX (13-week T-bill yield — the monthly risk-free rate and the
semi-covariance target tau_t). The portfolio is always 100% invested
across the 11 sectors; there is no cash sleeve and no leverage.

## Data inputs

- Pinned monthly panel `data/asymstickynco_monthly.csv`: 90 month-end
  closes, Jul 2018–Dec 2025, 14 columns (SPY + 11 sectors + ^IRX +
  ^VIX). Each row holds the LAST TRADING DAY's close of its calendar
  month (daily Yahoo Adj Close resampled to month-end last), but the
  row is LABELED by the calendar month-end — so 25 of the 90 labels
  fall on weekends while every value is a trading-day close. One row
  per month, no month skipped, no rebalance skipped. Window slicing
  inside `run()` is positional, so the month-end labels do not affect
  the semi-covariance or optimization arithmetic — but the labels ARE
  load-bearing in three places, and the spec must not claim otherwise:
  (i) `ret` is trimmed by label (`ret.loc["2018-08-31":]`, dropping
  the Jul 2018 NaN row from `pct_change`); (ii) `rf_monthly` is
  paired to the return months BY DATE (`rf_monthly.reindex(ret.index)`
  in `_load_monthly`), so each tau_t is the SAME month's rf — this is
  what the paper's eq (2) requires (tau_t alongside R_{i,t}, "the
  prevailing risk-free rate"); before the 2026-11-08 fix the two
  series were sliced positionally with the same range, which paired
  each return month with the PREVIOUS month's rf (ret has 89 rows,
  Aug 2018–Dec 2025; rf has 90, Jul 2018–Dec 2025); (iii) the smoke
  test's `_stats()` pairs portfolio returns to rf by date
  (`rf_monthly.reindex(port_ret.index)`), and the HMM features pair
  SPY returns to VIX levels by shared index. The strategy self-loads this
  file via `ensure_cache("asymstickynco_monthly.csv")`; the registered
  builder `data/pull_asymstickynco_inputs.py` rebuilds it from the
  shared `data/taa_prices.csv` cache (same Yahoo Adj Close data).
  `SELF_LOADING` is True: `run()` ignores the runner panel.
- Monthly returns are simple percentage changes of the closes. The
  first return month is Aug 2018 (it needs the Jul 2018 close), so
  there are 89 return months. Monthly risk-free rates are
  `rf = ^IRX / 100 / 12`, reindexed to the 89 return months. The VIX feature is the ^VIX *level*.
- Costs: 0 bps (paper Table I, 0 bps). No transaction-cost term
  anywhere in the code.

## Signal computation

All signals are computed at month-end closes. Everything below is
strictly non-anticipative: the weights decided at month-end t−1 use
only data through t−1 and apply to month t's returns.

1. **Estimation window.** A rolling 24-month window of sector monthly
   returns (and of rf) ending at t−1. Expected returns mu are the
   24-month rolling sample mean of sector monthly returns
   (ASSUMPTION A3 — the paper says the window "estimates expected
   returns" without a formula).
2. **Downside semi-covariance** (Bawa–Lindenberg, paper eqs 2–4).
   With tau_t the monthly risk-free rate as target:
   `neg = min(r − tau, 0)` elementwise; `Sigma- = (neg' neg) / T`,
   symmetrized; then a spectral ridge: add
   `max(0, 1e-6 − lambda_min) * I` where lambda_min is the smallest
   eigenvalue of Sigma- (ridge epsilon 1e-6). Upside dispersion is
   deliberately NOT penalized — this is the "return drag" fix.
   The `plain_nco` mode instead uses the symmetric sample covariance
   `np.cov` of the same 24-month window (no ridge, no target),
   symmetrized as `0.5 * (sigma + sigma.T)` — at both the sector level
   and the inter-cluster level (see Portfolio construction (b)).
3. **Downside distance and clustering.** Semi-correlation
   `rho-_ij = Sigma-_ij / sqrt(Sigma-_ii * Sigma-_jj)`, clipped to
   [−1, 1]; distance `d_ij = sqrt(0.5 * (1 − rho-_ij))`, diagonal 0.
   Agglomerative Ward linkage on the condensed distance matrix, cut
   into K = 3 clusters. (For `plain_nco`, steps 2–3 use the symmetric
   covariance instead.)
4. **HMM features.** `x_t = [SPY monthly return, z-scored VIX level]`.
   The VIX z-score uses the EXPANDING window (ASSUMPTION A1 — the
   paper says "standardized VIX level" without stating the window),
   recomputed at each rebalance from data through t−1 only:
   `z = (vix − vix.mean()) / vix.std()`, where `.std()` is the pandas
   default with ddof=1 (sample standard deviation, denominator T−1).
   The HMM itself is fit FRESH at EVERY rebalance (65 fits) on the
   EXPANDING window `hist = feats.iloc[:i]` — all SPY returns and VIX
   levels from Aug 2018 through t−1. The observation count is 24 at
   the first rebalance (i = 24, Aug 2018–Jul 2020) and grows by one
   each month to 88 at the last rebalance (i = 88, Aug 2018–Nov 2025);
   there is no fixed-length HMM window and no warm-start — each fit
   restarts from the same deterministic initialization (step 5).
5. **Sticky 2-state Gaussian HMM** (paper eqs 7–8; ASSUMPTION A2).
   Deterministic initialization: split observations by the SPY-return
   median — months with `spy >= median(spy)` initialize Bull
   (state 0), the rest Bear (state 1); the `>=` means a month exactly
   at the median goes to Bull. If that split is one-sided (all months
   on one side — impossible for a median split of distinct values,
   but guarded anyway), the fallback is `spy >= spy.mean()`.
   Transition matrix `[[0.9, 0.1], [0.1, 0.9]]`; pi from the
   empirical state share; per-state means/covariances from the split,
   initial covariances `np.cov` (ddof=1, denominator T−1) ridged with
   1e-6 * I. Baum–Welch EM (forward–backward, implemented in numpy;
   hmmlearn is not installed). The full M-step, per iteration, is:
   `pi = gamma[0]` (the first month's smoothed state probabilities);
   `trans = xi_sum / row-sums(xi_sum)`, where `xi_sum` accumulates
   the expected transition counts `xi` over t = 0..T−2, each `xi`
   normalized by its own sum (denominator clipped at a minimum of
   1e-300); per-state `means[k] = sum_t gamma[t,k] * x_t /
   sum_t gamma[t,k]` and `covs[k] = sum_t gamma[t,k] *
   (x_t − means[k])(x_t − means[k])' / sum_t gamma[t,k] + 1e-6 * I`
   (the 1e-6 * I ridge is applied on EVERY M-step covariance, not
   just at initialization); if a state's total responsibility is
   empty, `sum_t gamma[t,k] < 1e-8`, that state's mean and covariance
   are LEFT UNCHANGED (keep-previous rule — the code `continue`s
   past the update). Convergence is a SCALED tolerance, not an
   absolute 1e-6: stop when `abs(ll − prev_ll) < HMM_TOL *
   (abs(prev_ll) + 1.0)` with `HMM_TOL = 1e-6`, max 100 iterations
   (the `+ 1.0` keeps the test meaningful when |ll| is small; on the
   first iteration `prev_ll = −inf`, so the test cannot trigger).
   The sticky prior enters the FITTING itself (the paper's "constrained
   Baum–Welch"): the E-step runs under the sticky-adjusted transition
   matrix A~ from eq (7), and the M-step updates the base A from the
   resulting expected counts. A post-fit-only eq (7) transform was
   tested and REJECTED (28 switches in 65 months). After fitting,
   state 0 is relabeled Bull = the state with the higher fitted mean
   SPY return.
   Edge cases in the filter/density (defensive, not paper-specified):
   `_gauss_pdf` returns 1e-300 (not 0, not an exception) when the
   covariance is not positive-definite (`slogdet` sign ≤ 0) or the
   solve fails (`LinAlgError`); `_forward_filter` returns uniform
   0.5/0.5 filtered probabilities and log-likelihood −inf if the
   initial scaling factor is ≤ 0, and if a later month's scaling
   factor is ≤ 0 it carries the previous month's filtered
   probabilities forward with scale 1.0 (contributing 0 to the
   log-likelihood for that step); the backward pass divides by its
   row sum only when the sum is > 0, and `gamma` rows are normalized
   with denominators clipped at a minimum of 1e-300.
6. **Sticky transition (eq 7).** With kappa = 0.30:
   `a~_jj = (a_jj + kappa) / (1 + kappa)`,
   `a~_jk = a_jk / (1 + kappa)`.
7. **One-step-ahead regime posterior** (Algorithm 1 step 5, literal
   reading — ASSUMPTION A2). Filter the HMM through t−1 under A~ to
   get filtered probabilities alpha; then
   `p_bull = P(S_t = Bull | x_1:t−1) = alpha[-1] @ A~[:, Bull]`.
   (The filtered posterior at t−1 was tested and gives 8 switches,
   not the paper's 4.)
8. **Regime decision with confidence threshold** (delta = 0.65).
   Starting from S_0 = Bull: if the previous regime is Bull and
   `(1 − p_bull) >= 0.65`, switch to Bear; if the previous regime is
   Bear and `p_bull >= 0.65`, switch to Bull; otherwise HOLD the
   previous regime inside the [0.35, 0.65] uncertainty band. This is
   what cuts switches from 16 (baseline 1D-HMM) to 4 in 65 months.
   The `plain_nco` mode skips steps 4–8 entirely (no regime).
9. **Objectives.** Bull regime — Sortino-style return-seeking
   (eq 9): minimize `0.5 * w' Sigma- w − gamma * (w'mu − rf)` with
   gamma = 1.2. Bear regime — pure minimum downside variance
   (eq 10): minimize `1.0 * w' Sigma- w` (no 0.5 factor, no return
   term). `plain_nco` always uses the Bear form with the symmetric
   covariance (gamma = 0). The rf term is constant and dropped in
   the solver.
10. **Turnover penalty.** `lambda_turn * ||w − w_prev||_1`, applied
    INTRA-cluster only: 0.015 for `asym_sticky_nco`, 0.01 for
    `plain_nco`. The inter-cluster stage has NO turnover penalty.
    Solved with SLSQP (smooth L1 reformulation with auxiliary
    variables u >= |w − w_prev|), bounds w in [0, 1], sum w = 1,
    maxiter 500, ftol 1e-10. Precisely: the solver works on
    `z = [w (n), u (n)]` with bounds `[(0, 1)] * n + [(0, 1)] * n`
    (u is ALSO bounded to [0, 1], not just w); the objective is
    `quad_coef * w' Sigma w − gamma * (w'mu) + lam_turn * sum(u)`
    with the ANALYTIC gradient supplied (`jac=grad`:
    `d/dw = 2 * quad_coef * Sigma @ w − gamma * mu`,
    `d/du = lam_turn`); the FIRST attempt starts at
    `z0 = [w_prev, zeros(n)]`; if SLSQP reports failure there is ONE
    retry from equal weights, `z0 = [1/n, |1/n − w_prev|]`; if that
    also fails the stage returns equal weights. On success the
    returned weights are clipped at 0 and renormalized to sum 1
    (`w = clip(res.x[:n], 0, None)`, then `w / w.sum()`, falling back
    to equal weights if the sum is 0) — this clip-and-renormalize
    happens at EVERY solver call (each intra-cluster stage and the
    inter-cluster stage), and the final combine in (c) below clips
    and renormalizes once more.

## Portfolio construction (two-stage NCO, per rebalance)

(a) **Intra-cluster optimization.** For each of the 3 clusters,
    optimize the regime objective (step 9–10 above) over that
    cluster's members only, with the previous weights renormalized
    within the cluster as w_prev (equal weights within the cluster if
    the previous cluster weight is 0). An EMPTY cluster is skipped
    (`continue` — its intra-cluster weight column stays all zeros);
    Ward with `maxclust=3` on 11 items essentially always yields 3
    non-empty clusters, so this is a defensive path, not a live one.
    Each stage's solver output is clipped at 0 and renormalized
    (step 10).
(b) **Cluster returns and inter-cluster optimization.** Cluster
    returns are the EQUAL-WEIGHTED mean of member monthly returns
    over the 24-month window (ASSUMPTION A4 — the paper says
    "aggregate cluster returns" without specifying the aggregation;
    equal-weighting is what reproduces the paper's Plain NCO
    benchmark: intra-optimal-weighted cluster returns give 8.0% /
    0.42 instead of the published 10.65% / 0.58). Optimize the same
    regime objective over the 3 cluster-return series (same
    semi-covariance / symmetric covariance construction — including
    the `plain_nco` symmetrization `0.5 * (sigma + sigma.T)` at the
    cluster level — same mu definition), with NO turnover penalty
    and w_prev = equal 1/3. An empty cluster's equal-weight column
    stays all zeros, so its cluster-return series is identically 0;
    any inter-cluster weight assigned to it contributes nothing to
    the combine in (c) and is removed by the final renormalization.
(c) **Combine.** Final weights `w = sum_k w_intra[:, k] * w_inter[k]`,
    clipped at 0 and renormalized to the simplex. Long-only,
    fully invested, no cash.

## Rebalance schedule and execution timing

- Monthly. The decision month-end is t−1; the weights apply to month
  t's returns. The first out-of-sample month is Aug 2020 (the first
  return month with a full 24-month window behind it); the walk-forward
  runs 65 OOS months, Aug 2020–Dec 2025. Initial weights w_0 = 1/11
  equal (Algorithm 1 step 1); the first month's turnover is measured
  against w_0.
- Turnover accounting (ASSUMPTION A5): mean `||w_t − w_{t−1}||_1`
  over the 65 rebalances, with w_0 = 1/N as the previous weight for
  the first OOS month. The smoke test also prints the 64-term
  consecutive-only figure for diagnosis.
- Runner encoding (trinitypub / etfrot precedent): `run()` returns a
  synthetic single-column B/X AlgoResult (B = 1.0 on the mode column,
  X = 1 + net monthly return), with a leading flat row at the last
  pre-OOS month-end (Jul 2020) so the runner's `B.shift(1)` reproduces
  the standalone equity exactly. Convention A holds: no inner shift
  on B inside `run()`; B is decision-date aligned. The real
  per-name decision-date-aligned weights are in
  `res.decision_weights`; regimes in `res.regimes`; monthly portfolio
  returns in `res.port_ret`; switch count in `res.n_switches`.

## Panel contract

- The strategy is SELF_LOADING: it ignores the runner panel entirely
  (`Algo.prepare_panel` returns it untrimmed for SELF_LOADING
  strategies) and loads its own full, untrimmed monthly panel from
  `data/asymstickynco_monthly.csv` via `ensure_cache()`.
- Compute-then-trim ordering: monthly returns are computed on the
  FULL 90-close panel first (`pct_change` over all closes), and only
  then does the walk-forward loop slice 24-month windows and trim the
  traded sample to Aug 2020+. The Jul 2018 close row MUST be present
  even though no return or trade occurs in Jul 2018 — it is what
  produces the Aug 2018 return, and the 24-month estimation window
  plus the expanding HMM window both need the full history from Aug
  2018. Pre-trimming the panel to the OOS window would destroy the
  first return and shift the track record's start. (This is the
  PAA-precedent class of defect the §4.4 review exists to catch.)
- Month-ends: each monthly row holds the last trading day's close of
  its calendar month, labeled by the calendar month-end
  (`resample("ME").last()`; see Data inputs — 25 of 90 labels fall on
  weekends, values unaffected). One row per month, so no rebalance is
  ever skipped for a missing month-end.

## Paper-code engine (the promoted modes)

The two root modes run the paper-code engine (`_paper_walk`), not
the library engine described in Signal computation above. Differences
a builder must reproduce exactly:

- **VIX feature.** `vix_z` is the expanding-window z-score with
  `min_periods=12`: `z = (vix − expanding_mean) / expanding_std`,
  with a zero std replaced by 1e-6 and leading NaNs filled with 0.
  (Library engine: expanding window from the first observation, no
  min-periods floor, pandas ddof=1 std.)
- **HMM.** `hmmlearn` `GaussianHMM(n_components=2,
  covariance_type="diag", n_iter=60, tol=1e-2, min_covar=1e-3,
  random_state=42, init_params="stmc", params="stmc")`, fit on the
  expanding `[SPY return, vix_z]` history through t−1. Eq (7) is
  applied AFTER EM: `trans[i, i] += kappa` (0.30), then each row is
  renormalized. Bull is the state with the higher fitted mean SPY
  return (`argmax(means[:, 0])`). The regime probability is the
  FILTERED posterior `predict_proba(x)[-1][bull]` (eq 8 at the
  decision month), not the one-step-ahead prediction. Same delta =
  0.65 switch rules and the same S_0 = Bull start as the library
  engine. `hmmlearn==0.3.3` is pinned in `requirements.txt`; the
  package is required for these modes.
- **Risk-free target.** `curr_rf` is the DECISION month's `^IRX`
  (`rf.iloc[i − 1]`), used both as the semi-covariance target and in
  the Sortino objective. (The author's script used the holding
  month's rf; the difference is 0.07bp on the author's file.)
- **Downside covariance.** `_paper_downside`: `short = min(r − rf,
  0)`, `semicov = (short' short) / T`, symmetrized; the author's
  ridge, not eq (4): if the smallest eigenvalue is below 1e-8, add
  `(|lambda_min| + 1e-6) * I`. Symmetric mode uses plain `np.cov`.
- **Optimizer.** `_paper_optimize`: SLSQP with NO analytic gradient,
  the RAW L1 turnover penalty `lam * sum(|w − w_prev|)` in the
  objective (not the smooth auxiliary-variable reformulation),
  `maxiter=100, ftol=1e-6`, start at `w_prev` (equal weights when
  there is no previous book), bounds [0, 1], sum w = 1. A failed
  solve RAISES (`RuntimeError`) — there is no equal-weight fallback.
  Weights are snapped to 8 decimals and renormalized
  (`_snap_simplex`) after every stage, so SLSQP jitter cannot move
  the next month's start point.
- **NCO.** Same two stages (Ward K=3, intra then inter, combine
  `w_intra * w_inter`), but cluster returns are the INTRA-weighted
  book (`ret_vals @ w_intra`, agg="intra") and the inter-cluster
  stage has no turnover penalty (`lam=0`, `w_prev=None`).
  `plain_nco_paper` skips the HMM entirely (no regime) and uses the
  symmetric covariance with the Bear (min-variance) objective.
- **Determinism.** BLAS threads are pinned to 1 before NumPy loads
  (`_pin_blas_threads(1)` at import and in `run()`); the library
  objective, covariance, and Gaussian density are serial. On this
  stack the pinned-panel headline reproduces across thread counts to
  1e-12 on the monthly-return sum; cross-machine residue is ~3e-9
  (the CI headline tolerance is 1e-8, not 1e-12 — see
  `tests/test_asymstickynco.py`).

## Per-mode parameter table

Root-file modes are `paper_author` and `plain_nco_paper` only. The
other five rows are sandbox-only grid cells in
`research/sandbox/sandbox_strategy_asymstickynco.py`.

Sharpe in the measured column is the paper's: mean(excess) / std(portfolio) × sqrt(12). Pinned panel, 2026-11-10, BLAS forced to 1 thread before NumPy loads. The grid and the old 14.74% figure are in `docs/research/asymnco_implementation_diff.md`.

| Mode | Engine | Kappa | Cluster returns | Posterior | Covariance | Pinned CAGR / Sharpe / MaxDD / switches |
|---|---|---|---|---|---|---|
| `asym_sticky_nco` | library | inside EM | equal-weight | one-step | downside | 15.59% / 0.86 / −15.66% / 4 |
| `kappa_in_em_intra` | library | inside EM | intra-cluster | one-step | downside | 15.33% / 0.82 / −17.08% / 4 |
| `kappa_after_em_equal` | library | after EM | equal-weight | one-step | downside | 18.47% / 0.76 / −17.07% / 0 |
| `kappa_after_em_intra` | library | after EM | intra-cluster | one-step | downside | 17.43% / 0.71 / −17.07% / 0 |
| `paper_author` | paper code | after EM | intra-cluster | filtered | downside | 13.3124% / 0.628 / −14.2223% / 4 |
| `plain_nco` | library | none | equal-weight | — | symmetric, λ=0.01, γ=0 | 10.1007% / 0.551 / −11.6367% / 0 |
| `plain_nco_paper` | paper code | none | intra-cluster | — | symmetric, λ=0.01, γ=0 | 10.5080% / 0.571 / −14.4819% / 0 |

`paper_author` is the candidate. It follows the repository the PDF cites (diagonal hmmlearn HMM, seed 42, 60 iterations, tol 1e-2, eq 7 after EM, filtered posterior, intra-cluster weights, author's ridge). The risk-free target is the decision month's `^IRX`, not the holding month's. On the author's monthly file the same function prints 13.4135% / 0.633 / −14.2222%, which is Table I at the published precision. `plain_nco_paper` on that file prints 10.6474% / 0.580 / −14.4819%.

The signal-computation section above describes the library engine. The paper-code engine does not use the smooth auxiliary-variable SLSQP, the eq-4 ridge, or the one-step posterior.

## Measured results (builder's own, NOT published)

65 OOS months, Aug 2020–Dec 2025, 0 bps, pinned panel. The 2026-11-08
prints (asym 14.74% / 0.81 / −15.85%, plain 10.10% / 0.55 / −11.64%)
are retired. They were not repeatable: the same file on this stack
with the default BLAS thread pool printed 13.87% / 0.76 / −17.16%.
The 2026-11-10 numbers in the mode table are the deterministic ones.
Table I is unchanged: asym 13.41% / 0.63 / −14.22%, plain 10.65% /
0.58 / −14.48%, SPY 16.36% / 0.86 / −23.93%. SPY on the pinned months
is 16.21% / 0.85 / −23.93%.

`paper_author` regimes, in holding-month terms: Bull August 2020–April
2022, Bear May–July 2022, Bull August 2022, Bear September–October
2022, Bull November 2022–December 2025. That is the author's
`regime_timeline.csv`. The 2026-11-08 library path (Bear in late 2021,
then February 2022–May 2023) belonged to the other HMM and is not the
candidate.

Verdict for `paper_author`: match on the author's file, and on the
pinned panel within about 10bp of CAGR with the same MaxDD and the
same four switch months. The library modes do not match Table I.
Details, the 2×2, and the post-2025 window are in the research note.

The panel stays pinned. Reruns are identical across thread counts
because the BLAS thread count is fixed before NumPy loads. A fresh
Yahoo pull on 2026-11-10 matched the pinned sector returns to 8e-7
and reproduced the pinned `paper_author` print.

Overfitting diagnostic (the authors' own, Section V — do not hide):
PBO 0.85 (HIGH — the identity of the in-sample best configuration is
not stable out-of-sample). The authors' mitigation: the Table IV
kappa/delta grid forms a two-level plateau — 6 of 9 configurations
produce identical trajectories — so mis-selection among plateau
configs is economically immaterial; DSR 0.9976 (K=15) and PSR > 0.999
for all strategies. The defensible claim is plateau-level robustness,
not the point estimate of any single (kappa, delta) pair.

## Drawdown anatomy

- 2022 Fed-tightening bear. Model MaxDD −14.22% vs S&P 500 −23.93%
  (971 bps reduction) [observed, paper Table I / Fig. 2]. Mechanism:
  the sticky HMM switched to Bear and the objective became pure
  minimum downside variance, pivoting into defensive anchors (XLU,
  XLP, XLV); downside clustering had already isolated the
  non-correlated safe havens. Recovery followed the 2023 regime
  switch back to Bull.
- Downside-only NCO without the regime (ablation, Table II). MaxDD
  deepens to −20.32% (from Plain NCO's −14.48%) even as CAGR rises
  10.65% → 11.09% [observed]. Mechanism: downside-only minimum
  variance concentrates on high-upside momentum names (upside is not
  penalized), so when the crash comes the portfolio is loaded in the
  sectors that fall hardest; without the Bear-regime pivot there is no
  defensive escape valve. Lesson: the semi-covariance alone is not
  enough — the regime switch is what converts the extra return into
  a better Calmar (0.55 ablation vs 0.94 headline).
- 4 regime switches in 65 months (6.2% switching frequency) vs 16
  for the baseline 1D-HMM [observed, paper Fig. 3]. The sticky prior
  + confidence threshold is the mechanism that prevents the whipsaw
  drawdowns the baseline suffers (its MaxDD is −21.81% with
  60.78%/mo turnover) [observed]. Lesson [inferred]: in a choppy
  market the threshold band would delay the Bear switch and the model
  would ride the first leg down in Bull mode — the price of stickiness.

## Maintenance

- Any change to kappa/delta/gamma/lambda_turn/K/window →
  PAPER-UNIQUE ITEMS + SOURCE validation targets + WHERE TO FIND
  RESULTS in the strategy docstring, and the parameter table above.
- Any change to the HMM (initialization, standardization window,
  sticky application point, filtered vs predicted posterior) →
  assumptions A1/A2 + the signal-computation section above.
- Any change to the cluster-return aggregation (equal- vs
  intra-weighted) → assumption A4 + the validation table.
- Any change to the objective forms → the signal-computation and
  portfolio-construction sections.
- Data refresh (ASYMSTICKYNCO_REFRESH=1) re-downloads the monthly
  panel and can move measured figures by ~0.5pp via the QP
  sensitivity noted above — re-run the smoke test and update the
  measured numbers whenever the pinned panel changes; never delete
  the published targets.
- Labeled assumptions: A1 zVIX expanding window; A2 HMM EM init +
  sticky-in-fitting + one-step-ahead posterior; A3 mu = 24m rolling
  sample mean; A4 inter-cluster returns equal-weighted; A5 turnover
  vs w_0 = 1/N over 65 terms.
