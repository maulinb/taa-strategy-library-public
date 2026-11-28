# Algorithm Strat — Asym-Sticky-NCO (asymnco)

**Source:** Supriadi, arXiv:2611.05310 (2026), "Asymmetric Downside-Risk
Nested Clustered Optimization with Sticky Regime Dynamics."
PDF: `docs/literature/supriadi_2026_asymnco.pdf`.
Not arXiv:2610.27751.
**Code:** `research/sandbox/sandbox_strategy_asymnco.py` only.
**Status:** sandbox only. The President approved an override of the
17 October 2026 ML gate for this strategy only, on November 8, 2026.
The gate is unchanged for every other strategy. Promotion was not
approved. The root file `strategy_asymnco.py` was removed.

**Runner check (2026-11-09, corrected 2026-11-09 during the PR #76 merge):** the runner does not load `research/`. The runner rebuilds returns as `(B.shift(1) * (X - 1)).sum` with `.dropna()`, so its full-sample path starts at the first finite return (2020-07-01). On the cached panel (taa_prices.csv) the re-run gives CAGR 9.76%, Sharpe 0.51, MaxDD -23.18% (2020-07-01 to 2026-10-30); 252-session CAGR 9.88%. The same dropna path on the PR cache gives 8.94% / 0.47 through 2026-10-15 and 7.54% / 0.39 through 2026-11-06 — the Nov 2–6 loss (~12%) is what pulls the full-sample print down from 9.76% to 7.54%. The 7.54% originally stated IS that dropna runner print through 2026-11-06 (the original spec's own window starts 2020-07-01); an earlier correction misattributed it to the warm-up-diluted AlgoResult equity — that computation is 7.38% / 7.39% on the cached panel, a different number that happens to be close. A 9.04% CAGR is what that path produces if it is cut at 2025-01-31 (252-session; the calendar-year figure at that cut is 8.88%). It is not the full-sample figure. Paper-window monthly marks remain CAGR 10.39%, vol 14.62%, excess Sharpe 0.55, MaxDD -15.63% versus Table I 13.41% / 17.71% / 0.63 / -14.22% (cached-panel re-run 9.83%, MaxDD reproduces exactly; the 56bp gap is data vintage — the PR's litscan cache is not on disk). PDF: `docs/literature/supriadi_2026_asymnco.pdf`.
**Second implementation:** `research/sandbox/sandbox_strategy_asymstickynco.py`, promoted to root `strategy_asymstickynco.py` via PR #78, implements the same Supriadi paper with different results (14.74% post-fix vs 9.76% here on the runner path; paper 13.41%). Concrete differences: (1) rf / semi-covariance target — that build uses the SAME-month ^IRX/12 per paper eq (2); this file uses the LAGGED ^IRX monthly yield (the pre-fix bug, kept here as the PR #76 implementation); (2) HMM fitting — that build constrains EM with the sticky prior (constrained EM under the eq-7 sticky matrix); this file fits a plain HMM then adjusts the transition matrix post-hoc with kappa=0.30; (3) data — that build uses a pinned monthly panel (Yahoo monthly closes Aug 2018–Dec 2025, 65 OOS months); this file uses live Yahoo through Nov 6, 2026, window clipped to Aug 2020–Dec 2025. This file is NOT folded into the PR #78 implementation; the two are separate implementations of the same paper.
**ML gate:** exception for this strategy only. The President approved the override on November 8, 2026. The 17 October 2026 gate is otherwise unchanged. AEGIS remains a data stub.
**Status:** built. Verdict: PARTIAL versus Table I.
## 1. The bet

Cluster the eleven sector ETFs by downside co-movement, then let a
sticky two-state model choose between a return-seeking objective and a
minimum downside-variance objective. The paper's claim is a smaller
drawdown than SPY, not a higher Sharpe.

## 2. Universe

From the mode registry: XLK, XLF, XLV, XLE, XLI, XLY, XLP, XLU, XLB,
XLRE, XLC, plus SPY, `^VIX`, and `^IRX`. SPY and VIX feed the HMM.
`^IRX` is the monthly hurdle, yield/100/12, known at the month-end.
The traded book is the eleven sectors. `run_daily_direct` loads
`list(self.tickers.values())`. The price cache is declared in
`DATA_SOURCES["csv"]`.

## 3. Panel contract

A supplied frame must contain the eleven sectors, SPY, `^VIX`, and
`^IRX`. `None` reads `data/litscan_20261108_prices.csv` after
`ensure_cache`. VIX and `^IRX` are forward-filled onto the sector
calendar before the common-row drop, so one missing yield print does
not delete a session. Signals still use only the month-end value.
B is NaN until the first month-end decision, then forward-filled.
No inner shift. The runner shifts once.

## 4. Algorithm

Walk-forward, monthly, decision at the month-end close. The weight on
that date uses the 24 monthly simple returns that end at that close
(the return just realized is included). The runner's one shift earns
it afterward. That is Algorithm 1's window `R_{t-L:t-1}` stored on the
decision date rather than on the earn date. Leading months without a
full window are absent, not zero. The book starts in Bull at equal
weight.

Downside semi-covariance is equation (3): the mean outer product of
`min(r - tau, 0)`, with `tau` the month's `^IRX/100/12`. Symmetrize,
then add `max(0, 1e-6 - lambda_min) * I`. Distance is
`sqrt(0.5 * (1 - rho))`. Ward linkage, 3 clusters.

Expanding Gaussian HMM on `[SPY monthly return, z-scored VIX]`. The
z-score uses that same expanding history through the decision month.
EM is 30 iterations from a deterministic split on the SPY column, no
RNG. Covariance gets a 1e-3 ridge. Transitions are floored at 1e-6
before the log. After EM, the sticky map is equation (7):
`a_jj = (a_jj + 0.30) / 1.30`, and off-diagonal `a_jk / 1.30`. Bull is
the state with the higher fitted SPY-return mean. The switch
probability is the one-step prediction `gamma_last @ A_sticky`, which
is Algorithm 1's `P(S_t = Bull | X_1:t-1)`. Equation (8) writes the
filtered probability `P(S_t | x_1:t)` instead. The code follows
Algorithm 1. The state machine is:

- stay Bull unless the predicted bear probability is at least 0.65
- stay Bear unless the predicted bull probability is at least 0.65
- otherwise keep the previous state

It is not a hard relabel every month.

Bull objective, equation (9), intra-cluster:
`min 0.5 w' Sigma w - 1.2 (w' mu - rf) + 0.015 ||w - w_prev||_1`.
Bear objective, equation (10):
`min w' Sigma w + 0.015 ||w - w_prev||_1`.
Both are long-only and sum to 1. The inter-cluster stage uses the same
objective with the turnover penalty set to 0. A new cluster with no
previous weight starts at equal weight inside the cluster. A solver
failure raises. There is no equal-weight fallback. Rebalance is
monthly. B is NaN until the first decision, then forward-filled. No
inner shift.

## 5. Modes

| Mode | Constants | Role |
|---|---|---|
| `published` | lookback 24, kappa 0.30, delta 0.65, gamma 1.2, 3 clusters, ridge 1e-6, intra turnover 0.015, inter-cluster turnover 0 | The only mode. Kappa after EM, one-step posterior, intra-cluster weights, CVXPY Clarabel with `max_threads=1`. |

## 6. Results, and the CAGR disagreement

`compute_stats` is the runner's print. On this Yahoo cache:

| Sample end | CAGR | Sharpe | Max DD | What it is |
|---|---:|---:|---:|---|
| 2026-10-15 | 8.94% | 0.47 | -23.18% | The independent run. Same function, same path, cut at that date. |
| 2026-10-30 | 9.76% | 0.51 | -23.18% | Cached-panel re-run (taa_prices.csv). 252-session CAGR 9.88%. |
| 2025-01-31 | 8.88% | 0.48 | -17.57% | The same function, cut before the 2025 drawdown deepened. |
| 2025-01-31, 252-session CAGR | 9.04% | 0.56 | -17.57% | Not the runner print. This is the figure that was mis-labeled as the runner cut. |
| 2026-11-06 | 7.54% | 0.39 | -23.18% | Full cache. Nov 2–6, 2026, lost about 12%, which pulls the full-sample print down. |

The explanation "9.04% is the path cut at 2025-01-31" was the wrong
annualization. The runner's own number at that cut is 8.88%. The
independent 8.94% / 0.47 is the runner through 2026-10-15, not a
mystery sample. The 7.54% originally stated is the same dropna path
through 2026-11-06 on the PR cache, not a warm-up artifact: the Nov
2–6 loss pulls the full-sample print from 9.76% (Oct 30) to 7.54%
(Nov 6). An earlier correction misattributed 7.54% to the
warm-up-diluted equity; that computation is 7.38% on the cached
panel, a different number that happens to be close. Paper window, monthly marks, August 2020–December 2025,
65 months, on the literature-scan cache: CAGR 10.39%, vol 14.62%, excess Sharpe 0.55, MaxDD -15.63%
versus Table I 13.41 / 17.71 / 0.63 / -14.22. Partial. On the pinned month-end file the same function, after
the 2026-11-10 thread pin, prints 10.3419% / 0.543 / -15.5603%. The pin
did not move that print. The daily hole inside that window (2025-02-19
to 2025-04-08, -23.18%) is deeper than the monthly max drawdown because
the monthly marks miss the April low. Clarabel is the only solver. A
failure raises. `max_threads` is 1.

## 7. Deviations

D1 Yahoo adjusted closes. D2 Bull is the state with the higher SPY-return
mean. The paper does not say how EM states are aligned. D3 The one-step
predictive probability is used, matching Algorithm 1. Equation (8)
writes the filtered probability instead. D4 A new cluster starts from
equal weight. D5 No costs beyond the intra-cluster turnover penalty
inside the optimizer. D6 HMM covariances carry a 1e-3 ridge and EM
stops at 30 iterations. The paper does not state either number. FMP
fills on this fourteen-name panel: none.

## Independent review

Reviewer: independent agent (did not author this file).
Date: 2026-11-09.
Checked the spec against `docs/literature/supriadi_2026_asymnco.pdf`
(arXiv:2611.05310v1, 3 November 2026) and
`research/sandbox/sandbox_strategy_asymnco.py`.

Verdict: **PASS.** The spec now states Algorithm 1, equations (3),
(7), (9), and (10), and the hysteresis. Table I remains a partial
match. The ML-gate exception is this strategy only, 8 November 2026.
Not promoted.

Findings:

1. Gamma 1.2, the 1/2 on the bull quadratic, the inter-cluster penalty
   of 0, the sticky map, and the if/else switch were not in the spec.
   A builder who thresholded `p_bull >= 0.65` every month would not
   match the code. That was blocks-reimplementation. Closed.
2. Equation (8) writes a filtered probability. Algorithm 1 and the
   code use the one-step prediction. The spec now says which one the
   code follows. Not a code bug.
3. `prepare_panel` forward-fills `^VIX` and `^IRX`, then drops rows
   that are still incomplete. The 24-month warmup happens after that
   trim and leaves B as NaN. That is a data-availability trim, not an
   indicator trim that would shift the first signal. Confirmed.
4. B is the month-end decision, forward-filled, with no inner shift.
   Confirmed against `weights_on_daily`.
5. `from_registry` copies the registry and then discards the copy;
   `__init__` copies the ticker dict again. Callers cannot mutate the
   registry through the instance. Not the AEGIS defect.
6. Universe, the single `published` mode, and the partial Table I
   numbers match the code and the PDF. No result was changed.
## Implementation map

| Piece | Where |
|---|---|
| Registry | `ASYMNCO_MODE_REGISTRY` (one mode, `published`) |
| HMM | `fit_hmm` |
| Clusters | `_clusters`, `_downside_cov` |
| Optimizer | `_nco` |
| Entry | `AsymNCO.run_daily_direct` |
| Test | `test_asymnco_approval_and_no_lookahead` |
| Cache declaration | `DATA_SOURCES["csv"]` includes `data/litscan_20261108_prices.csv` |

The lookahead test corrupts the last synthetic month and checks that
earlier weights do not move. Approval text must contain 8 November 2026.
There is no root `strategy_asymnco.py`.

## Other implementation

This is not the only code for arXiv:2611.05310. The other sandbox
implementation is `research/sandbox/sandbox_strategy_asymstickynco.py`
(spec `docs/specs/strategy_asymstickynco.md`). It is not promoted
either. It uses the pinned monthly panel `data/asymstickynco_monthly.csv`
Its `paper_author` mode prints 13.3124% / 0.628 / −14.2223% on that
panel. This file, on the same panel, prints 10.3419% / 0.543 / −15.5603%.
Do not merge the two. The grid lives as modes of the sticky file.
Both read `docs/literature/supriadi_2026_asymnco.pdf`.
