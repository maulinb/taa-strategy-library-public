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
