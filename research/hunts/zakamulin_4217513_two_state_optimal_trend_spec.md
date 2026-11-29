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

## Data sourcing and restrictions

- Schwert's official page provides STKDATM.ZIP with monthly total returns from January 1802 through December 1925. The builder filters 1875-1925 and stores a local-only cache. Schwert explicitly requests that users not pass the data to others and prohibits commercial use without permission; the raw source and derived cache are git-ignored and must never be uploaded as workflow artifacts.
- Pre-1920 RF is instrumented using the Welch-Goyal (2008) equation: annual T-bill rate = -0.004 + 0.886 x New York commercial-paper rate, with rates in decimal units. The commercial-paper series is the NBER Macrohistory monthly series distributed through FRED.
- For 1920-1933, use the NBER short-term Treasury securities monthly yield; from 1934 onward use FRED TB3MS. For 1926 onward market/RF inputs use the Ken French CRSP-based monthly market factor and RF.
- The French monthly factor file starts in July 1926, so January-June 1926 remain missing. The autocorrelation estimator preserves this calendar gap rather than joining December 1925 directly to July 1926. This is a small source-vintage limitation relative to the paper's January 1926 CRSP start and is disclosed in the result.
- The paper's 1875-1925 stock index is Schwert's historical index, not the same market universe as CRSP. This is exactly the pre-1926 source identified by the paper.

## Status

Full PDF audited; theory module, local-only Schwert/RF builders, focused tests, and the U.S. frozen-weight backtest workflow are committed. Workflow run `46206900212` passed on main using the French FF3 monthly market/RF source from July 1926 onward and the local-only Schwert history for 1875–1925. No Schwert data are committed or redistributed.

The resulting U.S. 1975–2020 OOS diagnostic reports: optimized Sharpe rule CAGR 7.96%, volatility 8.12%, Sharpe 0.569, max drawdown -18.95%; 10-month SMA Sharpe 0.578; 12-month momentum / buy-and-hold Sharpe 0.570. The first 30 optimized return weights are highly correlated with the sample AR coefficients (0.95–0.97), with scale differences that do not change the sign signal.

**Important remaining paper-parity issue:** the current OOS runner estimates the 100-lag AR structure directly from the historical sample and optimizes weights from those empirical autocorrelations. The paper's empirical section instead estimates the NB(4) extended semi-Markov model from bull/bear turning points and uses its implied AR structure. The theoretical NB(1)–NB(4) functions are implemented, but the paper's full data-driven turning-point/NB(4) calibration is not yet wired into the OOS runner. Treat the current OOS result as a validated empirical-ACF proxy, not a complete NB(4) paper replication. Next step: implement the paper's Pagan–Sossounov turning-point dating and NB(4) duration fit, then rerun the frozen-weight OOS test.
