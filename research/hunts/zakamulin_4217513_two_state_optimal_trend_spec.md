# SSRN 4217513 — Optimal Trend Following Rules in Two-State Regime-Switching Models

## Full-text source

Valeriy Zakamulin and Javier Giner, revision November 4, 2023, SSRN 4217513. Full extracted PDF: docs/literature/zakamulin/zakamulin_2023_optimal_trend_following_two_state_models_ssrn4217513.pdf.

## Main result and paper rules

The paper derives optimal trend-following return weights from the autocorrelation structure implied by two-state bull/bear models.

- Under the conventional Markov switching model (MSM), state durations are geometric (NB(1)); the implied AR coefficients decay positively and approximately exponentially, so the optimal rule resembles EMA.
- Under the expanded-state semi-Markov model (ESMSM), state durations follow negative-binomial distributions NB(q), q > 1, with positive duration dependence. The implied AR coefficients become damped/oscillating and eventually negative; the optimal rule resembles MACD.
- The optimal trend indicator is a weighted sum of recent returns. For the empirical practical approximation, the paper uses the 30 most recent monthly returns; the weight shape is close to the first 30 implied AR coefficients.
- The theoretical model uses annualized bull/bear means +25%/-25%, annualized state volatility 18%, mean bull duration 28 months and mean bear duration 14 months. The semi-Markov comparisons use q=1,2,3,4; the key optimal semi-Markov example is NB(4).
- The strategy is long-only: hold the risky market if the lagged indicator is positive, otherwise hold the risk-free asset.

## Empirical protocol

The paper estimates the optimal return weights using U.S. monthly market data from January 1875 through December 1974, then freezes those weights and applies them out of sample:
- U.S. OOS: January 1975–December 2020.
- Other-country OOS: from each country's available start date through December 2020.
- International panel: 15 non-U.S. markets plus the U.S. market; country returns are in local currency.
- U.S. pre-1926 return history is attributed to William Schwert; 1926–2020 returns are from CRSP. U.S. RF is Treasury bills from 1920 onward, with an instrumented earlier series based on commercial paper. Other-country market returns are from Ken French and RF proxies from FRED.

## Implementation requirements

1. Reproduce the paper's ESMSM transition matrix and negative-binomial state-duration construction for q=1..4; do not replace it with a generic HMM fit.
2. Derive k-period transition probabilities by matrix powers, compute the return autocorrelation sequence, and recover the implied AR coefficients through the paper's Yule-Walker equations.
3. Numerically solve the constrained optimal-weight problem for Sharpe and CAPM alpha, sum(theta)=1; use the paper's 100-lag computational truncation and 30-lag implementable indicator.
4. Keep the MSM/NB(1), ESMSM/NB(4), EMA, MACD, 10-month SMA and 12-month momentum comparisons separate.
5. Freeze weights trained on U.S. 1875–1974 and apply unchanged to each OOS market; do not refit by country or OOS period.
6. Signal at month-end t and apply to month t+1. Preserve each country's local-currency market/RF inputs.
7. Add unit tests for transition matrices, state-duration means, autocorrelation/AR recovery, optimizer constraints, and future-data perturbation.

## Data blocker

The repository's existing French factor histories begin in 1926, while the paper's U.S. estimation sample begins in 1875. A 1926-start substitute is not the paper's OOS design and must be labeled an adaptation. Before coding the empirical replication, obtain and validate the Schwert 1875–1925 monthly return series and the historical U.S. risk-free proxy. The PDF itself supplies the exact method; the missing input is the long pre-1926 U.S. history.

## Status

Full PDF audited; specification complete. Hold implementation of the paper's empirical pipeline until the 1875–1925 source data are obtained. A separate synthetic-theory unit test can be developed without claiming empirical replication.
