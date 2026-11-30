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

**NB(4) paper-table reconstruction — latest implementation revision (validation pending).** The empirical U.S. runner now uses the paper's published Table 2/3 calibration: NB(4) success probabilities (p_A=0.143, p_B=0.192); annualized bull/bear means 25.11%/-24.00%; and the reported state-specific annualized volatilities 16.27%/17.86%. The paper's Eq. (14) explicitly allows state-specific volatilities, so the autocorrelation and theoretical performance calculations now retain both values rather than replacing them with a midpoint. The NB(4) expected durations are q/p and s/p. The model produces the implied 100-lag autocorrelation sequence and Yule-Walker AR coefficients; the empirical trading indicator uses the first 30 AR coefficients, which the paper identifies as a close practical approximation to its numerically Sharpe- and alpha-optimized weights.

The U.S. OOS runner now reports exactly the four Table 4 strategies: buy-and-hold, NB(4), MOM(12), and SMA(10). It also runs the six individual/pairwise Jobson-Korkie/Memmel comparisons from Tables 5–6. The prior raw sample-ACF optimizer remains a separate diagnostic; it is not the paper's NB(4) strategy.

**Reference U.S. Table 4 values:** B&H Sharpe 0.44; NB(4) 0.52 (p=0.27); MOM(12) 0.50 (p=0.25); SMA(10) 0.51 (p=0.26). The earlier published-parameter run using a common midpoint volatility gave NB(4) 0.6096, SMA(10) 0.5784, MOM(12) 0.5600, and B&H 0.5703; that output is superseded because it averaged the state volatilities despite Eq. (14)'s state-specific formulation. Do not report those as the final paper-equivalent results.

**Remaining calibration caveat:** the OOS runner uses the paper's published NB(4) Table 2/3 parameter estimates; it does not independently reproduce Pagan–Sossounov turning-point dating and the NB duration MLE from raw 1875–1974 observations. The current Schwert/French source splice and Jan–Jun 1926 missing interval are disclosed. The latest focused/OOS workflow must pass and its four Sharpe ratios plus six p-values must be checked against Tables 4–6 before claiming a close replication.

## Latest U.S. paper-table run — 2026-11-29

Workflow [46267535489](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46267535489) completed successfully on main. All 21 focused tests passed; the theoretical and frozen-weight U.S. OOS run completed; results artifact `zakamulin-4217513-us-oos-results` was uploaded. The Schwert source cache remained local-only and was not uploaded.

Using the paper's fixed Table 2/3 NB(4) parameters and frozen OOS 1975–2020 (552 monthly observations), the U.S. results were:

| Strategy | CAGR | Annual vol | Excess Sharpe | MaxDD |
|---|---:|---:|---:|---:|
| Buy-and-hold | 12.67% | 15.55% | 0.571 | -50.31% |
| 10-month SMA | 11.11% | 12.04% | 0.581 | -24.33% |
| 12-month momentum | 11.33% | 13.04% | 0.561 | -29.85% |
| Paper NB(4) optimal | 10.40% | 11.34% | 0.552 | -24.33% |

The separate raw empirical-ACF optimizer is diagnostic only: optimal-Sharpe 10.17% CAGR / 10.47% vol / 0.568 excess Sharpe / -34.19% MaxDD; optimal-alpha 9.53% / 10.10% / 0.528 / -26.93%. Do not confuse these with the paper's NB(4) rule.

The NB(4) U.S. result has lower volatility and drawdown than buy-and-hold, but does not improve excess Sharpe in this frozen OOS window; the 10-month SMA has the highest Sharpe of the four. The refreshed P&S calibration on 1875–1974 using the composite price history (Schwert 1835–1870 + NBER 1871–1956 + Shiller P 1957–1974) is now much closer on durations: 29 bull states / 28 bear states, with mean durations 24.38 / 15.71 months versus paper 29 / 30 states and 23.56 / 16.07 months. The state-return moments remain imperfect: annualized means +27.75% / -17.79% versus +25.11% / -24.00%; annualized volatilities 15.78% / 18.41% versus 16.27% / 17.86%. The calibration panel has 701 observed market-return months after the calendar-gap and source-vintage filters. Refreshed workflow [46494243277](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46494243277) passed the focused tests and full U.S. OOS job; the updated state-phase IDs remain unique across missing return months. This is a materially improved chronology check, but still not an exact reproduction of the paper's state-specific return moments. The missing Jan–Jun 1926 French factor gap and the source splice remain disclosed.
