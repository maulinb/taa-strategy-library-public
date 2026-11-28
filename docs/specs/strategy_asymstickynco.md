# Algorithm Strat: Asymmetric Downside-Aware Sticky-NCO Sector Rotation — Supriadi (2026)

Source: Supriadi, "Mitigating Return Drag and Regime Whipsaws in Sector
Rotation: An Asymmetric Downside-Aware Nested Clustered Optimization
Framework", arXiv:2611.05310, submitted Nov 3, 2026.
https://arxiv.org/abs/2611.05310
Build: `research/sandbox/sandbox_strategy_asymstickynco.py` only.
Not promoted. There is no root `strategy_asymstickynco.py`.
The other implementation of this paper is
`research/sandbox/sandbox_strategy_asymnco.py`
(spec `docs/specs/strategy_asymnco.md`). That copy is a different
engine: paper-window monthly 10.39% / vol 14.62% / excess Sharpe 0.55 /
MaxDD −15.63%, versus this file's pinned-panel 14.74% / 0.81 / −15.85%.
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

## Per-mode parameter table

| Parameter | `asym_sticky_nco` | `plain_nco` |
|---|---|---|
| Label | Asym-Sticky-NCO (Supriadi 2026) | Plain NCO benchmark |
| Universe | 11 sector ETFs (see above) | same |
| Lookback (estimation window) | 24 months | 24 months |
| Clusters K (Ward) | 3 | 3 |
| Covariance | downside semi-covariance (eqs 2–4, ridge 1e-6) | symmetric sample covariance |
| kappa (sticky prior, eq 7) | 0.30 | 0.0 (no HMM at all) |
| delta (confidence threshold) | 0.65 | 0.65 (unused — no regime) |
| gamma (Bull return-seeking) | 1.2 | 0.0 (always min-variance) |
| lambda_turn (intra-cluster only) | 0.015 | 0.01 |
| Regime | sticky 2-state Gaussian HMM on [SPY ret, zVIX] | none |
| Objective Bull / Bear | eq 9 Sortino utility / eq 10 min downside variance | min-variance always |
| Inter-cluster turnover penalty | 0 (both modes) | 0 |
| Costs | 0 bps | 0 bps |

## Measured results (builder's own, NOT published)

65 OOS months, Aug 2020–Dec 2025, 0 bps, pinned panel, verified on
promotion 2026-11-08 and re-verified after the 2026-11-08
rf-alignment fix (tau_t is now the same month's rf per paper eq 2;
before the fix it was the previous month's rf — that pre-fix run
measured asym 14.16% / 0.78 / −15.22%, turnover 20.59%/mo; the fix
moved asym +0.58pp CAGR and −0.63pp MaxDD, left plain NCO and the
SPY anchor bit-identical, and left the regime runs unchanged):

| Mode | Ours CAGR / Sharpe / MaxDD | Published (Table I) |
|---|---|---|
| `asym_sticky_nco` | 14.74% / 0.81 / −15.85% (Vol 14.65%, Sortino 1.56, Calmar 0.93, Total 110.61%, turnover 20.93%/mo, 4 switches) | 13.41% / 0.63 / −14.22% (Vol 17.71%, Sortino 1.07, Calmar 0.94, Total 97.74%, turnover 30.48%/mo, 4 switches) |
| `plain_nco` | 10.10% / 0.55 / −11.64% (Vol 13.83%, Sortino 0.92, Calmar 0.87, Total 68.40%, turnover 20.03%/mo) | 10.65% / 0.58 / −14.48% (Vol 14.03%, Sortino 0.97, Calmar 0.74, Total 72.99%, turnover 26.99%/mo) |

SPY anchor, same window: ours 16.21% / 0.86 / −23.93% vs published
16.36% / 0.86 / −23.93% — data and window confirmed. Regime runs
(headline mode), stated in RETURN-month terms (the month the weights
apply to — the decision month-end is one month earlier, e.g. the
Bull run decided Jul 2020–May 2021 applies to returns Aug 2020–Jun
2021): Bull Aug 2020–Jun 2021, Bear Jul–Nov 2021, Bull
Dec 2021–Jan 2022, Bear Feb 2022–May 2023, Bull Jun 2023–Dec 2025
(44 Bull / 21 Bear months).

Verdict: PARTIAL-to-good. Headline CAGRs within ~0.6–1.3pp and
MaxDDs within ~1.6–2.8pp; switch count exact. Residual gaps, all
disclosed: (i) our vol is lower (14.65% vs 17.71% headline), so our
Sharpe/Sortino read higher; (ii) our turnover is lower in both modes
(~20–21% vs ~27–30% published) — lambda sensitivity test: plain-NCO
turnover is 32.7% at lambda_turn=0 and 18.5% at 0.01, bracketing the
published 26.99%; lambda is NOT retuned (the paper publishes it);
(iii) plain-NCO MaxDD is 2.8pp shallower (−11.64% vs −14.48%),
while asym MaxDD is now 1.6pp deeper (−15.85% vs −14.22%).

QP SENSITIVITY (read before re-running): the NCO QPs are sensitive
to ~1e-6-level input noise — the inter-cluster covariance is nearly
singular and the inter stage is unregularized per the paper, so SLSQP
lands at different points of a flat valley. Across unpinned yfinance
draws the same code measured plain-NCO CAGR 10.10–10.73% (published
10.65% inside the range) and asym CAGR 14.16–14.56% (published 13.41%
just below the range), with identical cluster labels — the spread is
solver-level, not clustering. NOTE: the unpinned-draw ranges above
were measured BEFORE the 2026-11-08 rf-alignment fix and are stale
as point values (the pinned asym CAGR moved +0.58pp with the fix);
the qualitative point — ~0.5pp solver-level spread on a
rebuilt/unpinned panel — stands. The monthly panel is therefore
PINNED so reruns are bit-identical; quote the pinned numbers above,
with the ranges. Verified 2026-11-08 (POST-fix): rebuilding the panel
from `data/taa_prices.csv` via `data/pull_asymstickynco_inputs.py`
reproduces the pinned values to max 6.6e-07 relative, and on that
rebuilt panel the headline figures are asym 14.28% / 0.78 / −15.80%
(4 switches) and plain 10.10% / 0.55 / −11.64% — i.e. the asym CAGR
moves −0.46pp vs the pinned 14.74% (pre-fix the same rebuild moved
+0.19pp, asym 14.35% on the rebuilt panel vs 14.16% pinned — the
drift flips sign with the fix, as expected from the flat-valley QP
sensitivity).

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
