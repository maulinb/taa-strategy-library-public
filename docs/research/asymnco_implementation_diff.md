# Asym-Sticky-NCO: why the two sandbox implementations differ

Both copies of Supriadi, arXiv:2611.05310, stay in `research/sandbox`.
Neither is a root strategy. This note does not change either file's
results.

- `sandbox_strategy_asymstickynco.py` (below, "sticky"). Pinned monthly
  panel `data/asymstickynco_monthly.csv`. Two modes.
- `sandbox_strategy_asymnco.py` (below, "sandbox"). One `published`
  mode. Its recorded paper-window number, 10.39% / 0.55 / −15.63%,
  was computed on `data/litscan_20261108_prices.csv`. That cache is
  not in this checkout.

Paper Table I, August 2020–December 2025, 65 months, 0 bps:
Asym-Sticky-NCO 13.41% CAGR, Sharpe 0.63, MaxDD −14.22%, 4 regime
switches. Plain NCO 10.65% / 0.58 / −14.48%. SPY 16.36% / 0.86 /
−23.93%. Algorithm 1 sets the window explicitly: for each t, use
`R[t−L:t−1]` and `X[1:t−1]`, fit the HMM with the sticky prior κ,
and set `p_bull = P(S_t = Bull | X_hist)`.

Sharpe below is excess return over the same month's `^IRX / 100 / 12`,
divided by the standard deviation of that excess, times `sqrt(12)`,
which is what `sandbox_strategy_asymstickynco._stats` prints. Dividing
by the portfolio's own standard deviation instead changes Sharpe by
less than 0.01 on every path below, so the Sharpe gap versus the
paper is not a definition gap.

## What the code emits on this machine

The sticky file's docstring and the paper-map row still record
14.74% / 0.81 / −15.85% from the 2026-11-08 measurement. Running
that same file on the committed pinned panel in this environment
prints:

| | CAGR | Sharpe | MaxDD | Switches |
|---|---:|---:|---:|---:|
| Sticky, pinned panel, this environment | 13.87% | 0.76 | −17.16% | 4 |
| Sticky docstring (2026-11-08 writeup) | 14.74% | 0.81 | −15.85% | 4 |
| Plain NCO mode, this environment | 10.10% | 0.55 | −11.64% | — |
| Plain NCO docstring | 10.10% | 0.55 | −11.64% | — |
| SPY, same pinned months | 16.21% | 0.86 | −23.93% | — |

Plain NCO matches its docstring exactly. The asymmetric mode does
not. The move back into the sandbox did not cause that: the equity
curve before and after the move differs by 0 (see below). The
asymmetric path depends on the HMM and on SLSQP; plain minimum-variance
does not. A BLAS / SciPy change is enough to move only the
asymmetric path. The factor table uses the curve this environment
actually produces.

## Same panel, one factor at a time

Every row uses the pinned month-end closes, the 24-month window, and
the 65 holding months August 2020–December 2025. The weight that
earns month t is built only from data through t−1. Deltas are versus
the sticky native row.

| Step | What changed | CAGR | Sharpe | MaxDD | Δ CAGR | Δ Sharpe | Δ MaxDD | Switches | Which side matches the paper |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| Sticky native | in-EM sticky prior, equal-weight cluster returns, SLSQP | 13.87% | 0.76 | −17.16% | — | — | — | 4 | Window, one-step `p_bull`, κ inside the fit, 4 switches |
| Post-hoc κ | same HMM code, κ applied only after EM | 15.39% | 0.64 | −17.07% | +1.52pp | −0.12 | +0.09pp | 0 | Paper says fit *with* the sticky prior. Post-hoc κ is the other reading |
| Sandbox HMM only | `fit_hmm` (κ after EM, rank-split init, 30 iterations) and sticky equal-weight NCO | 11.83% | 0.63 | −16.00% | −2.04pp | −0.13 | +1.16pp | 6 | Sharpe matches 0.63. Switch count does not (paper is 4) |
| Sandbox NCO only | sticky HMM, but intra-weight cluster returns and CVXPY | 16.06% | 0.88 | −12.22% | +2.19pp | +0.12 | +4.94pp | 4 | "Aggregate cluster returns" is unspecified. Standard NCO uses the intra weights. This move goes further from Table I, not closer |
| Both sandbox pieces | sandbox HMM and sandbox NCO | 10.34% | 0.54 | −15.56% | −3.53pp | −0.22 | +1.60pp | 6 | This is the sandbox engine |
| Sandbox's own function on the pinned panel | `decisions_from_monthly` | 10.34% | 0.54 | −15.56% | −3.53pp | −0.22 | +1.60pp | — | Same path as the row above, so the harness is the real sandbox engine |

MaxDD deltas are signed so a positive number is a shallower drawdown
(−17.16% to −16.00% is +1.16pp).

The one-at-a-time HMM and NCO moves do not add up to the combined
move. HMM alone is −2.04pp and NCO alone is +2.19pp, which would net
+0.15pp. Doing both is −3.53pp. The interaction is −3.68pp: once
cluster returns are the intra-cluster portfolio, swapping in the
sandbox HMM cuts CAGR by 5.72pp (16.06% to 10.34%), not by 2.04pp.

### Factors that do not move the result

| Factor | Result | Paper |
|---|---|---|
| Universe | Both use the 11 GICS SPDRs plus SPY, `^VIX`, `^IRX` | Same list |
| γ, δ, κ, λ, K, L | 1.2, 0.65, 0.30, 0.015, 3, 24 in both asymmetric engines | Algorithm 1 |
| Costs | 0 bps in both. Turnover is a statistic, not a haircut | Table I is gross |
| Sharpe denominator | Excess-vol versus total-vol changes Sharpe by < 0.01 | "In excess of the monthly 13-week bill" |
| Holding-month lag | Both earn month t with information from t−1 only. See the lookahead test | Algorithm 1 lines 3–5 and `w_t` |
| Dividend handling, on this panel | One month-end adjusted-close file, so there is no second dividend convention to turn on | Yahoo Finance, paper §III-A |

### Data source and return frequency

The sandbox's recorded paper-window print is 10.39% / 0.55 / −15.63%
on the literature-scan daily cache. The same function on the pinned
month-end file is 10.34% / 0.54 / −15.56%.

| | CAGR | Sharpe | MaxDD |
|---|---:|---:|---:|
| Sandbox, litscan daily cache (recorded) | 10.39% | 0.55 | −15.63% |
| Sandbox, pinned month-end file (measured here) | 10.34% | 0.54 | −15.56% |
| Difference | +0.05pp | +0.01 | −0.07pp |

That is the whole data-source, dividend, and daily-versus-monthly
effect for the sandbox engine. It is not the gap versus the sticky
engine. The litscan cache is absent here, so this row is recorded
number minus a fresh run, not two fresh runs.

Risk-free alignment is same-month in both files today (paper eq. 2,
τ_t beside R_t). The sticky docstring says the previous-month
alignment, since removed, printed 14.16% / 0.78 / −15.22% against
the then-current 14.74% / 0.81 / −15.85% (+0.58pp CAGR, +0.03 Sharpe,
−0.63pp MaxDD). A naive one-month shift of the pinned `^IRX` column
in this environment makes the HMM covariance singular, so that
+0.58pp is the author's measurement, not a number re-estimated here.

## Reconciliation of the quoted gap

The quoted sticky number is the November 8 writeup. The quoted
sandbox number is the litscan paper-window print. They differ by
4.35pp of CAGR.

| Piece | CAGR | Sharpe | MaxDD |
|---|---:|---:|---:|
| Sticky writeup (14.74 / 0.81 / −15.85) minus sticky on this machine (13.87 / 0.76 / −17.16) | +0.87pp | +0.05 | +1.31pp |
| Sticky on this machine minus sandbox engine on the same pinned panel (10.34 / 0.54 / −15.56) | +3.53pp | +0.22 | −1.60pp |
| Sandbox on the pinned panel minus sandbox on the litscan cache (10.39 / 0.55 / −15.63) | −0.05pp | −0.01 | +0.07pp |
| Sum, writeup minus litscan sandbox | +4.35pp | +0.26 | −0.22pp |

14.74 − 10.39 = 4.35pp, and −15.85 − (−15.63) = −0.22pp. The three
pieces add up to the quoted gap. Almost all of the CAGR gap is the
engine (HMM plus how cluster returns are aggregated), not the price
file.

## Lookahead

No. Corrupting the last month and rerunning:

- Sticky: add 0.50 to the last XLK monthly return. Earlier holding-month
  returns change by 0. The last holding month changes by −0.167, which
  is the already-fixed weight times a different return.
- Sandbox: scale the last XLK close by 1.8. Earlier decision weights
  change by 0. Only the last decision changes (max absolute weight
  change 0.34). That decision includes the last month because it is
  the book for a month that has not started, which is what Algorithm 1
  does with `X[1:t−1]` when t is the holding month.

The sticky file's 4 switches and its use of `R[t−L:t−1]` are the
paper's loop. Beating Table I, in the November 8 writeup, is not
because month t is inside the signal for the month-t return.

## Recommendation

Use the sticky file as the reading of Algorithm 1: the window, the
one-step probability `P(S_t | X_1:t−1)`, the sticky prior inside the
fit, and the published switch count. Do not treat 14.74% as evidence
that this reading is right. On this machine the same code is 13.87%
with a deeper drawdown than the paper, and replacing only the cluster
aggregation (the line the sticky file labels assumption A4) moves
CAGR by about two points in either direction depending on the HMM.
The paper never says the cluster return is an equal-weight average.
The sandbox file's intra-weight aggregation is the ordinary NCO
reading of "aggregate cluster returns," and its κ-after-EM fit is
the weaker reading of "fit with sticky prior."

Neither file reproduces Table I. Do not promote either, and do not
edit either result to force the table. A later experiment can report
equal-weight and intra-weight cluster returns as two labeled cases.
That is not a bug fix, and it is not applied here.
