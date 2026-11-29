# Zhou, Zhu & Qiang (2012) — Paper/Code Reconciliation

Paper: Guofu Zhou, Yingzi Zhu and Sheng Qiang, “Asset allocation: can technical analysis add value?”, International Journal of Portfolio Analysis and Management, 1(1), 43–58 (2012).

Primary source retained in the user's Library: Asset_allocation_can_technical_analysis_add_value.pdf.

## Paper rules extracted from the full text

1. The risky asset and the risk-free asset are the S&P 500 and Treasury bills. The technical signal uses daily ex-dividend prices; portfolio performance uses dividend-inclusive total returns.
2. The signal is a binary arithmetic moving-average rule: eta[t] = 1{P[t] > mean(P[t], ..., P[t-L+1])}. The paper studies L = 20, 200 and 250 trading days in Table 1.
3. The portfolio weight is w[t] = xi_fix + xi_mv * eta[t]. The paper's unconstrained first-order conditions give:
   xi_fix = (m1*v2 - m2*v12) / (gamma*(v1*v2-v12^2))
   xi_mv = (m2*v1 - m1*v12) / (gamma*(v1*v2-v12^2)).
4. The moments are m1=E[R_excess], m2=E[eta*R_excess], v1=E[Var(R_excess|I)], v2=E[Var(eta*R_excess|I)], and v12=E[Cov(eta*R_excess,R_excess|I)]. For binary eta, v2=v12=E[eta*h] when h is the conditional variance.
5. Equation (1) defines excess returns as continuously compounded: log(S[t+1]/S[t]) - Rf[t]. The empirical portfolio return stream is total return including dividends.
6. The paper uses long-term moments estimated on the full sample, GARCH(1,1) rolling conditional-volatility estimates, and no leverage or short selling; risky weights are constrained to [0,1]. Its transaction-cost assumption for Table 1 is zero.
7. Table 1 compares GMA, pure MA, and the fixed allocation for gamma = 4, 7 and 10. The paper sample is January 1926–March 2011. The crisis test is October 10, 2007–March 10, 2009; bear markets are peak-to-trough S&P 500 declines greater than 20%.

## Implementation status

### Paper-style retrospective implementation

research/sandbox/sandbox_strategy_zhou_zhu_qiang_2012.py now has:

- log_excess_returns: implements the paper's continuously compounded excess-return convention.
- estimate_full_sample_gma_coefficients: estimates full-sample unconditional moments, keeping m1/v1 independent of the MA warm-up and pairing each realized return with the signal known at the prior close.
- full_sample_gma_weights: forms the full-sample fixed-coefficient GMA.
- full_sample_paper_backtest: reports GMA, pure MA and fixed allocation across L = 20/200/250 and gamma = 4/7/10, including mean, volatility, CE, Sharpe and drawdown.

This is deliberately labeled retrospective: full-sample moment estimates use future observations relative to early portfolio dates. It is appropriate for reconstructing the paper's reported historical exercise, not for a live strategy or an untouched OOS claim.

### Causal tradable adaptation

The pre-existing gma_weights / ZhouZhuQiang2012GMA implementation remains separate. It estimates moments expanding through the prior completed return/signal pair and uses the framework's single execution lag. The GARCH variant is also point-in-time, with explicit five-year estimation window and 21-session refits. These are practical implementation choices, not fully specified paper parameters.

## Data reconciliation and limits

The generated proxy panel from the successful workflow contains 22,441 daily rows, July 1, 1926–March 31, 2011. The paper starts in January 1926. The current daily risk-free cache begins in July 1926, so the first six months are missing; do not claim exact sample-date replication.

The proxy builder uses:
- Schwert daily Dow/S&P composite returns for the early history;
- the repository's S&P 500 daily close history after the historical splice;
- Shiller monthly dividends to reconstruct later daily total returns;
- Ken French daily risk-free returns.

This is not a CRSP-identical daily total-return series. The Dow-to-S&P source splice and monthly-to-daily dividend reconstruction are explicit approximations. The paper's signal prices exclude dividends; the strategy return series includes them. This separation is maintained in the panel (PRICE, ASSET_TR, RF).

The paper does not specify the exact rolling GARCH window, refit interval, or optimization details for its rolling conditional variance. The repository's five-year window and 21-session refit are documented replication conventions, not asserted as the paper's exact choices.

## Previously verified causal-proxy baseline

The successful proxy workflow (run 46195959012) reported:

| Strategy | CAGR | Excess Sharpe | Max drawdown | Annualized volatility |
|---|---:|---:|---:|---:|
| GMA constant-vol expanding | 7.61% | 0.561 | -28.85% | 7.80% |
| GMA GARCH(1,1) point-in-time | 8.45% | 0.589 | -29.32% | 8.91% |
| 200-day MA | 9.99% | 0.607 | -42.02% | 11.37% |
| Buy and hold | 9.20% | 0.395 | -84.10% | 18.22% |
| Risk-free | 3.31% | 0.000 | 0.00% | 0.20% |

These are proxy results for the causal adaptation, not the paper's Table 1. The newly added retrospective Table 1 run is pending focused workflow validation; its metrics must be added here only after the artifact is checked.

## Tests and acceptance gate

Focused tests cover the arithmetic MA signal, closed-form constant-volatility coefficients, lagged signal/return pairing, causal future-data invariance, single execution lag, GARCH variance causality, conditional-moment equations, bounded weights, separate ex-dividend signal prices, performance Sharpe convention, and full-sample GMA equations.

Do not mark the paper replication complete until:
- focused tests pass on the final commit;
- the retrospective output artifact is retrieved and checked;
- Table 1 is compared cell-by-cell against the paper;
- any mismatch is attributed to data vintage, sample dates, GARCH estimation choices, or formula/annualization conventions rather than silently tuned away.


## Table 1 reconciliation — first constrained run (2026-11-29)

The published Table 1 was checked directly against the retained paper PDF (printed pp. 51–52). The relevant published targets for L=200 are:

| Risk aversion | Strategy | CE | Mean | Std | Sharpe | Drawdown |
|---:|---|---:|---:|---:|---:|---:|
| 4 | GMA | 6.85% | 8.57% | 9.28% | 0.70 | -32.29% |
| 4 | Pure MA | 7.47% | 10.16% | 11.58% | 0.70 | -40.85% |
| 4 | Fix | 4.70% | 7.32% | 11.44% | 0.46 | -67.13% |
| 7 | GMA | 5.57% | 7.84% | 8.05% | 0.71 | -24.36% |
| 7 | Pure MA | 5.46% | 10.16% | 11.58% | 0.70 | -40.85% |
| 7 | Fix | 3.58% | 5.08% | 6.54% | 0.46 | -44.33% |
| 10 | GMA | 4.68% | 7.12% | 6.99% | 0.72 | -17.94% |
| 10 | Pure MA | 3.45% | 10.16% | 11.58% | 0.70 | -40.85% |
| 10 | Fix | 3.13% | 4.18% | 4.58% | 0.46 | -31.87% |

The first rerun after replacing post-hoc clipping with constrained optimization passed the focused suite and completed its proxy backtest. For L=200, it produced:

| Risk aversion | Strategy | CE | Mean | Std | Sharpe | Drawdown |
|---:|---|---:|---:|---:|---:|---:|
| 4 | GMA | 7.58% | 10.17% | 11.37% | 0.61 | -42.02% |
| 4 | Pure MA | 7.58% | 10.17% | 11.37% | 0.61 | -42.02% |
| 4 | Fix | 5.09% | 6.19% | 7.41% | 0.40 | -48.64% |
| 7 | GMA | 5.78% | 7.44% | 6.89% | 0.61 | -27.34% |
| 7 | Pure MA | 5.64% | 10.17% | 11.37% | 0.61 | -42.02% |
| 7 | Fix | 4.31% | 4.93% | 4.24% | 0.40 | -29.60% |
| 10 | GMA | 5.03% | 6.19% | 4.82% | 0.61 | -19.79% |
| 10 | Pure MA | 3.70% | 10.17% | 11.37% | 0.61 | -42.02% |
| 10 | Fix | 3.99% | 4.43% | 2.97% | 0.39 | -20.43% |

Interpretation: the pure-MA proxy is close to the published L=200 mean, volatility, and drawdown (differences plausibly include the missing Jan–Jun 1926 observations and source splice), but its Sharpe is low. The GMA and fixed-allocation rows do **not** match. At gamma=4 the constrained optimizer selects zero sell-state exposure and 100% buy-state exposure, so GMA collapses to pure MA; this is inconsistent with the paper's reported GMA mean/risk combination. At higher gamma it reduces buy-state exposure but still has zero sell-state exposure. The fixed allocation is also materially too defensive.

This does not justify tuning the GARCH window blindly. The next diagnostic run now exports m1, m2, v1, v2, v12, buy-signal fraction, and unconstrained coefficients for each lookback/gamma so the mismatch can be attributed to the conditional-variance estimator, return convention, or implementation of the no-leverage/no-short restriction. The current 2012 implementation remains **not numerically replicated**.

A further reporting correction makes the strategy-specific state weights explicit: pure MA reports (0,1), fixed allocation reports (w_fixed,w_fixed), and GMA reports its optimized pair. Earlier output reused GMA coefficient fields for the pure-MA and fixed rows; do not use those mislabeled fields from the prior artifact.

## Table 2 signal/return diagnostic — 2026-11-29

The latest proxy panel was independently read from the successful workflow artifact and Table 2's conditional-return statistics were recomputed for the 200-day signal. This is an additional data diagnostic, not a Table 1 replication.

| Measure (annualized arithmetic simple total return) | Paper Table 2 | Local proxy |
|---|---:|---:|
| Unconditional | 8.33% | 10.09% |
| Buy-signal days | 12.27% | 14.18% |
| Sell-signal days | 0.72% | 2.48% |

The local proxy covers July 1926–March 2011, while the paper covers January 1926–March 2011; it also uses the documented Dow/S&P splice and reconstructed post-1962 dividends. These are plausible contributors to the level differences, but the conditional means are not close enough to treat the proxy as paper-identical.

Important convention distinction: Table 2 reports market returns, whereas Equation (1) defines the GMA estimation input as continuously compounded excess returns net of the risk-free return. On the same local panel, annualized log-excess means are approximately 5.13% unconditional, 9.89% on buy days, and -3.73% on sell days. Thus the negative sell-state *excess* mean is not by itself evidence of a signal/lag bug: the paper's raw sell-state market mean (0.72%) is below the Treasury-bill return over much of the sample. The current optimizer's zero sell-state equity allocation is therefore directionally consistent with the [0,1] constraint.

The unresolved discrepancy is now more narrowly about the magnitude of the buy-state allocation and resulting Table 1 risk/return, as well as exact GARCH rolling estimation. The paper reports a lower GMA mean and volatility than pure MA at L=200, gamma=4; the current proxy optimizer instead selects (sell,buy)=(0,1), making GMA identical to pure MA. Do not change the return definition to raw market returns merely to force positive sell-state equity: that would contradict Equation (1). Next compare the paper's GARCH rolling specification and the precise annualization/weight construction, and run a documented sensitivity grid only for unspecified GARCH estimation details.

## Status clarification and handoff — 2026-11-29

The Zhou & Zhu & Qiang (2012) implementation is **already implemented and operational as a causal proxy adaptation**. The focused test suite and historical proxy workflow have passed in prior runs. This work is not a rewrite or a restart, and the working implementation, tests, data-preparation path, and proxy results are to be preserved.

The remaining open item is narrower: **numerical replication of the paper's retrospective Table 1**, especially the GMA allocation and its GARCH conditional-variance inputs. The current proxy's constrained optimizer can select (sell,buy)=(0,1) at gamma=4, which collapses that row to pure MA. This is an unresolved paper-reconciliation issue, not a failure of the causal implementation or its test suite.

The previously verified causal-proxy baseline remains the one recorded above (constant-vol GMA CAGR 7.61%, Sharpe 0.561, MaxDD -28.85%; GARCH GMA CAGR 8.45%, Sharpe 0.589, MaxDD -29.32%). These values are distinct from the retrospective Table 1 diagnostic run and must not be mixed with it.

Next work should preserve the existing algorithm and make only evidence-backed corrections: inspect the paper's GARCH estimation and annualization/weight conventions, test any sensitivity only where the paper is silent, then rerun the focused tests and compare Table 1 cell by cell. Do not label the 2012 work as unimplemented, do not replace the causal adaptation, and do not promote a numerically unreconciled variant as an exact replication.

## 2026-11-29 implementation correction — retrospective excess-return convention

The paper's Equation (1) defines the estimation input as continuously compounded excess return, `log(S[t+1]/S[t]) - Rf[t]`. The retrospective `full_sample_gma_weights` helper had been using the arithmetic difference of simple risky and risk-free returns, even though the main `full_sample_paper_backtest` and causal GMA paths already used `log_excess_returns`.

Corrected `full_sample_gma_weights` to use the shared `log_excess_returns` helper. Added a regression assertion that its estimated `m1` equals the full-sample mean of the paper-defined log excess-return series. Focused tests and the 22,441-row proxy-data rebuild passed in Actions run [46229117268](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46229117268); the proxy-backtest job is queued. The log-excess correction is therefore unit-tested, while the updated full-sample Table 1 results remain pending the backtest job.

This removes an internal convention mismatch but does not resolve the retrospective Table 1 discrepancy. The data panel still starts July 1926 rather than January 1926, and the five-year GARCH window / 21-session refit cadence remain documented conventions because the paper only specifies rolling GARCH(1,1).


## Table 2 diagnostic convention correction — 2026-11-29

A code audit found that the standalone Table 2 diagnostic script was passing the GMA estimation series (daily log excess return) into a table that the paper explicitly labels **market returns**. Table 2's market-return means, standard deviations, skewness and kurtosis must be computed from the dividend-inclusive simple total-return series, conditional on the prior-close ex-dividend MA signal. This is distinct from Equation (1)'s continuously compounded excess-return input used to estimate GMA coefficients.

Corrected `diagnose_zhou2012_table2.py` to convert `ASSET_TR` to simple daily total returns before computing Table 2 statistics. Added a regression test for the exact index-to-simple-return conversion. The correction was committed to main in `bfa323d72e9c4a6beae8c429a24189e6f3e09597`; the focused workflow is queued, so corrected proxy values are not yet validated. Any Table 2 numbers previously attributed to the standalone script should be regenerated from the corrected artifact before being treated as authoritative. The GMA equation's log-excess-return convention is unchanged.
