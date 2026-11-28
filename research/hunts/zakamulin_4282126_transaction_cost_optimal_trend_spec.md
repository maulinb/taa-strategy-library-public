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

## Status

Full PDF audited; implementation specification complete. Coding and benchmark reproduction next. The main methodological risk is the cost timing convention; confirm it from equations (6.3)–(6.10) before claiming an exact cost replication.
