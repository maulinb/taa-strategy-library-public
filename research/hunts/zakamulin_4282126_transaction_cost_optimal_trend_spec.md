# SSRN 4282126 — Optimal Trend-Following With Transaction Costs

## Full-text source

Valeriy Zakamulin and Javier Giner, revision March 18, 2023, SSRN 4282126. Full extracted PDF: docs/literature/zakamulin/zakamulin_2023_optimal_trend_following_transaction_costs_ssrn4282126.pdf.

## Paper's investable rule

The strategy switches between the risky small-stock portfolio and the risk-free asset. The position at t is determined from the prior close's indicator:

\[
R_t = \begin{cases}r_t,& I_{t-1}(s,l)>0\\r_{f,t},&\text{otherwise.}\end{cases}
\]

The paper defines the SMA return indicator as

\[
I^{SMA}_t(n)=\frac{1}{n+1}\sum_{i=0}^{n-1}(n-i)r_{t-i}
\]

and the SMA-crossover indicator as

\[
I^{SMAC}_t(s,l)=I^{SMA}_t(l)-I^{SMA}_t(s).
\]

The price-based equivalent is fast s-day SMA minus slow l-day SMA. The empirical study fixes the slow window at 25 trading days and searches 1 <= s <= 13 for the short window that maximizes the historical Sharpe ratio at each transaction-cost level.

## Costs and evaluation

- One-way proportional transaction cost tau is charged when the risky/cash position changes.
- Evaluate at tau in {0, 0.1%, ..., 1.0%} (retain the paper's reported 0%, 0.25%, and 1% theoretical points).
- Compare buy-and-hold, the 25-day SMA rule, and the optimized s-by-25 SMA crossover.
- The paper's empirical data are daily value-weighted returns on the bottom quintile (20%) of U.S. stocks sorted by market capitalization, plus RF, January 1952–December 2021.
- Paper-reported historical break-even costs: 0.65% for 25-day SMA and 0.95% for the optimized crossover. The theoretical break-even estimates are 0.425% and 0.875%, respectively.

## Data mapping and caveats

The repository's Ken French daily 5-size-portfolio cache used for SSRN 7116239 has an exact Lo 20 bottom-quintile series and daily RF. Reuse those sources; do not substitute the 10th size decile or an equal-weighted small-stock proxy. Record the French data vintage and confirm the sample begins in January 1952. The paper's reported empirical exercise is a full-sample historical optimization, not a clean untouched holdout. Report it as such and add a separate chronological robustness split without presenting that split as the paper's original result.

## Implementation checklist

1. Reuse the exact Lo 20 value-weighted daily series and daily RF.
2. Build a positive wealth/price index from daily total returns; signal at close t, apply position to return t+1.
3. Implement SMA(25) and SMA(s)-SMA(25), s=1,...,13, with warm-up rows unavailable.
4. Charge one-way tau * abs(w_t-w_(t-1)) against strategy wealth when position changes; verify equivalence to the paper's reversal-cost convention.
5. For each tau, select s by in-sample Sharpe, and separately report the selected s, CAGR, Sharpe, turnover, cost drag, and drawdown.
6. Test signal/execution lag, exact Lo 20 mapping, transaction-cost arithmetic, and no-lookahead in the signal.
7. Keep the code in research/sandbox/; do not add a production registry entry before paper-vs-code reconciliation.

## Exact theory audit — 2026-11-29

The full 2023 journal PDF was inspected through Section 8. The paper's theory is now explicitly represented in code, separately from its historical SMA-crossover experiment.

### AR(25) calibration and theoretical model

- The daily return process is AR(25), with linearly declining coefficients:
  `phi_i = b * (p-i+1)`, `b = 2*kappa/[p(p+1)]`, `p=25`, `kappa=0.35`.
- Annual parameters: risky mean 15.5%, risky volatility 27%, risk-free rate 4%; the paper assumes 250 trading days per year.
- For a normalized return-weight vector theta (sum(theta)=1), construct P(n,n), Q(n,n), and P(n,p) from the theoretical AR autocorrelation function.
- Indicator autocorrelation: `Gamma1 = theta' Q theta / (theta' P theta)`.
- Reversal probability under the paper's zero-indicator-mean approximation: `P(Rev)=1/2 - asin(Gamma1)/pi`.
- Expected transaction cost: `tau * P(Rev)`; transaction-cost variance: `tau^2 * P(Rev) * (1-P(Rev))`.
- The paper's Monte Carlo evidence supports `Cov(R,TC) approximately 0`; the implemented Sharpe approximation therefore uses `Var(R)+Var(TC)`.
- The expected strategy return and variance use the paper's bivariate-normal closed forms (Eqs. 38-45). Direct numerical optimizers maximize expected return and Sharpe subject to sum(theta)=1 (Eqs. 46-47).
- A second, fast theoretical optimizer searches SMA crossover short return windows s=0,...,13 against the fixed 25-return slow window. This is the paper's low-dimensional approximation to the 25-weight direct optimization.

### Exact timing and cost conventions

- The paper's standard price SMA(n) includes today's price and n-1 prior prices; it corresponds to the paper's I_SMA(n-1) return indicator. Therefore SMA(25) uses 24 return lags, and the paper explicitly notes SMA(25) is equivalent to SMAC(1,25). The empirical crossover search is price windows s=1,...,13 against slow window 25. In return-weight form, SMAC(s,25) uses I_SMA(24)-I_SMA(s-1).
- Position decided from close t is applied to return t+1.
- A one-way cost tau is **subtracted additively** from the strategy return on a position reversal only. Cash itself is cost-free. Do not use multiplicative NAV haircut arithmetic for the paper's Eq. (19)-(20).
- The empirical study selects s in 1,...,13 on the full January 1952–December 2021 sample; this is an in-sample historical search, not an untouched holdout. The repository additionally reports a 1952–1986 / 1987–2021 chronological robustness split, clearly separated from the paper result.
- Daily metrics and Table 1 moments use 250 trading days per year, as stated in the paper.

### Current implementation

- Code: `research/sandbox/zakamulin_transaction_cost_trend.py`.
- Data: exact French value-weighted bottom size quintile (Lo 20) and French daily RF; a separate equal-weighted Lo 20 parser/cache is used only as a source-parity diagnostic, never as a replacement.
- Theory outputs: `zakamulin_4282126_theoretical_smac_grid.csv`, direct-optimizer metrics and direct-optimizer weights.
- Empirical outputs: full-sample selected crossover, 25-return SMA, buy-and-hold, input moment audit, and chronological holdout.
- Focused tests cover the price/return window mapping, s=0 case, additive reversal cost, one-period execution lag, source parser separation, and AR(25)/Sheppard reversal/theoretical Sharpe equations.

**Validation is pending** for the latest paper-faithful revision. Do not call the paper replicated until the workflow passes and the resulting theoretical s(tau), direct-optimal weight shapes, Table 1 source moments, empirical optimal s(tau), and break-even costs have been compared with Figures 7–11 and Table 1. The paper's reported empirical break-even costs are 0.65% for SMA(25) and 0.95% for the optimized crossover; theoretical break-even values are 0.425% and 0.875%.

### Theoretical figure checks and remaining numerical discrepancy

The direct AR(25) optimizer now reproduces the paper's distinctive weight shapes: the no-cost solution peaks at lag 0, the 0.25% solution peaks at lag 6, and the 1% solution peaks at lag 9. The 0.25% direct-optimum shape is also closely approximated by the paper's SMAC(7,25) return weights, which peak at lag 6. The fast SMA approximation searches the paper's stated price-window range s=1,...,13.

The current analytical model's computed break-even costs still need to be compared carefully with Figure 10: the paper reports 0.425% for SMA(25) and 0.875% for the optimized crossover. Do not force the results by multiplying transaction costs or changing return assumptions. If the workflow retains a mismatch after the price-window correction, report it as a theoretical-model discrepancy and inspect the implementation of the expected-return/variance formulas and the annual parameter convention.
