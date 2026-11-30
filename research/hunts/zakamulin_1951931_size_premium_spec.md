# Zakamulin (SSRN 1951931): Forecasting the Size Premium Over Different Time Horizons

Status: recursive AIC forecast and active size-decile switch module implemented; synthetic tests added. Exact predictor data integration and paper-table replication remain.

## Paper objective and scope

The paper forecasts the Fama-French small-minus-big (SMB) factor at monthly, quarterly, semiannual, and annual horizons, then tests whether the forecast can guide an active allocation between small- and large-stock size deciles. This is a direct factor-timing strategy, not merely a volatility or regime model.

## Monthly forecast algorithm

1. Dependent variable: monthly SMB factor return.
2. Predictor set listed in Table 1:
   - MKT: return on the top quintile of stocks ranked by market capitalization.
   - YLD: dividend yield of the large-stock market portfolio.
   - HML: Fama-French value factor.
   - MOM: momentum factor.
   - DEF: corporate default spread.
   - TBL: Treasury-bill rate.
   - TRM: term spread.
   - INF: inflation rate.
3. At each forecast origin, use only predictor observations available at that origin to forecast the next month's SMB return.
4. Select among all subsets of the predictor set using the Akaike information criterion (AIC), then estimate the selected linear model on the expanding historical sample.
5. Initial estimation period: January 1927–December 1946. First OOS forecast: January 1947. Main OOS period ends December 2010; the paper also reports a post-1975 subperiod.
6. Re-estimate the selected subset and coefficients recursively as each new observation becomes available. Do not use full-sample model selection for OOS forecasts.

**Predictor-count clarification from the complete source PDF:** there is no discrepancy. The model-selection section defines N=9 as the eight Table 1 predictors plus the lagged SMB return. The implementation therefore searches all 2^9 = 512 subsets, including the intercept-only model.

## Active portfolio rule

For each i in {1,2,3,4,5}, create a separate long-only strategy:

- If the forecast for next-period SMB is positive, hold size decile S_i.
- Otherwise, hold the largest-stock decile S_10.
- The forecast is formed at month t and the selected portfolio earns month t+1's return.
- Compare each active strategy with buy-and-hold S_i, buy-and-hold S_10, and the SMB factor.
- Report monthly Sharpe, CAPM alpha, Fama-French three-factor alpha, four-factor alpha including MOM, and Treynor-Mazuy timing gamma, with standard errors/t-statistics where the paper reports them.
- Start with monthly forecasts. Quarterly, semiannual, and annual horizons are later extensions, not part of the first implementation.

## Data mapping and known proxy risks

| Variable | Intended source | Repository source / implementation |
|---|---|---|
| SMB, HML, RF | Kenneth French monthly factor data | french_ff3_monthly.parquet |
| MOM | Kenneth French monthly momentum factor | french_mom_monthly.parquet |
| S1–S10 and MKT | Kenneth French monthly value-weighted size portfolios | french_1951931_size_total_monthly.parquet; S1–S10 are size deciles and MKT is the exact Hi 20 top market-cap quintile |
| YLD | Dividend yield of the large-stock MKT portfolio | Difference between Hi 20 total and ex-dividend monthly returns, summed over the preceding 12 months using french_1951931_size_total_monthly.parquet and french_1951931_size_exdiv_monthly.parquet |
| DEF | Moody's Baa minus Aaa corporate yield | fred_cache.csv (BAA - AAA) |
| TBL | Ibbotson monthly T-bill return | French FF3 RF is used as a documented one-month risk-free proxy; exact Ibbotson series is not currently cached |
| TRM | Long-term government bond yield minus T-bill return | Shiller Rate minus French RF is used as a documented long-yield proxy; exact paper 30-year yield series is not currently cached |
| INF | CPI inflation | Shiller CPI month-over-month percentage change |

The French factor files and size-decile panel provide most of the required data. Exact parity depends on recovering the paper's large-stock MKT and YLD series. If the exact series cannot be identified, run a clearly labeled proxy version and do not call it an exact replication.

## Implementation and validation plan

1. Confirm the predictor definitions, timing, transformations, and ninth-variable discrepancy from the PDF tables/appendix.
2. Build a monthly predictor panel with explicit source and vintage columns; align all series to month-end and lag predictors so the forecast is strictly point-in-time.
3. Implement recursive AIC subset selection over the eight Table 1 predictors. Use deterministic tie-breaking and retain the selected model, coefficients, AIC, and forecast each month.
4. Implement the five S_i-versus-S_10 active portfolios with exactly one execution lag.
6. Add tests for AIC subset selection, recursive timing, future-data invariance, signal-to-holding alignment, active portfolio returns, and transaction-cost timing.
7. Reproduce the paper's monthly OOS forecast metrics and active-portfolio tables for 1947–2010 and 1976–2010, including MSFE-R versus the recursively estimated historical-mean benchmark and gross/net 0.5% round-trip-cost results.
8. Only after the monthly implementation and data parity are validated, add quarterly/semiannual/annual forecast horizons.

## No-lookahead requirements

- At month-end t, the model may use predictor values observed by t, but the target is SMB at t+1.
- The model selected for month t+1 must be selected using SMB observations only through t.
- The selected size-decile portfolio for month t+1 is based on the sign of the forecast formed at t.
- Never use a full-sample selected subset, revised macro observations, or future returns in historical forecasts.

## Completion gate

Do not mark the paper complete until the exact predictor data are sourced (or proxy gaps are clearly isolated), the recursive OOS forecast is tested for look-ahead, the five active portfolios are backtested, and the reported forecast/portfolio metrics are compared with the paper's tables.

## Existing repository caches and user-approved data constraints

- Reuse data/french_ff3_monthly.parquet for SMB, HML, Mkt-RF, and RF (monthly history begins July 1926).
- Reuse data/french_mom_monthly.parquet for MOM.
- data/french_ff5_monthly.parquet begins July 1963 and is too short for the 1927–1946 initial estimation period; do not use it as the only factor source.
- data/french_6port_2x3_monthly.parquet is a six-portfolio size/BM dataset, not a substitute for the paper's ten size deciles or any 25-portfolio universe.
- The monthly French size-decile builder added for SSRN 5539560 is the intended source for S1–S10. Verify that exact monthly archive/cache before running the active portfolio.
- The user explicitly approved reusing exact monthly caches and downloading only missing/invalid monthly files. **Do not substitute daily size portfolios aggregated to monthly returns**: daily and monthly portfolio formation schedules can differ.
- The repository's fred_cache.csv contains the historical BAA, AAA, GS10, TB3MS, and CPIAUCSL series needed for DEF, TRM, TBL, and INF, subject to confirming the paper's exact bill-rate maturity and transformation.
- No exact cached large-stock dividend-yield series has yet been verified. Do not silently replace the paper's YLD with Shiller S&P dividend yield in an exact-replication result.

## Current implementation status

- Code: research/sandbox/zakamulin_size_premium_forecast.py
- Runner: research/sandbox/run_zakamulin_1951931_replication.py
- Data builder: data/pull_french_1951931_monthly.py
- Tests: tests/test_zakamulin_size_premium_forecast.py
- Implemented: exhaustive AIC subset selection over all 512 subsets (including intercept-only), deterministic tie-breaking, expanding-window one-month-ahead forecasts, and five S_i/S10 long-only switches.
- The monthly predictor builder now uses the French Hi 20 portfolio for MKT, derives the trailing-12-month dividend yield from its total and ex-dividend returns, and uses French size deciles S1-S10 for the active allocation.
- The recursive forecast output retains the historical-mean forecast at each origin, enabling the paper's restricted-versus-unrestricted MSFE ratio to be reported without look-ahead.
- The active backtest now emits gross returns, net returns, and per-switch costs using the paper's 0.5% round-trip assumption. The Sharpe calculation uses the standard deviation of excess returns.
- The predictor panel is aligned to the SMB target month, with every predictor observed at the prior month-end. The initial 240 observations train the first forecast for January 1947.
- TBL and TRM remain transparent proxies: French one-month RF for the Ibbotson T-bill return, and Shiller long-term government bond Rate for the paper's 30-year yield. These differences prevent an exact source-data replication claim.
- Synthetic tests now cover predictive-subset recovery, future-data invariance, the first OOS forecast date/estimation size, active portfolio switching, and round-trip cost timing.
- Next validation gate: run the dedicated workflow; inspect all downloaded panel coverage, the 1947-2010 forecast metrics, gross/net active results, and 0.5% switch costs. No empirical performance claim is made until the artifact is inspected.

