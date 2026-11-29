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

**Paper-text discrepancy to resolve:** Table 1 lists eight predictors (MKT, YLD, HML, MOM, DEF, TBL, TRM, INF), while the model-selection discussion describes 2^N models with N=9. The first implementation should use the eight explicitly listed variables (256 subsets) and flag the discrepancy, unless another ninth variable is identified in the complete appendix.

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
| SMB, HML, MKT-RF, RF | Kenneth French monthly factor data | french_ff3_monthly.parquet |
| MOM | Kenneth French monthly momentum factor | french_mom_monthly.parquet |
| S1–S10 | Kenneth French monthly value-weighted size deciles | french_softmax_size_10_monthly.parquet from the 5539560 monthly builder |
| DEF | Moody's Baa minus Aaa corporate yield | fred_cache.csv (BAA - AAA) |
| TBL | Treasury-bill rate | fred_cache.csv (TB3MS or exact one-month source if available) |
| TRM | Long Treasury yield minus bill rate | fred_cache.csv (GS10 - TB3MS) |
| INF | CPI inflation | fred_cache.csv (CPIAUCSL monthly percentage change) |
| MKT top quintile | Large-stock portfolio return | Need exact French source/portfolio aggregation; do not silently substitute market-wide Mkt-RF |
| YLD | Dividend yield of the large-stock portfolio | Need exact French source; Shiller D/P is only a proxy and must be labeled as such |

The French factor files and size-decile panel provide most of the required data. Exact parity depends on recovering the paper's large-stock MKT and YLD series. If the exact series cannot be identified, run a clearly labeled proxy version and do not call it an exact replication.

## Implementation and validation plan

1. Confirm the predictor definitions, timing, transformations, and ninth-variable discrepancy from the PDF tables/appendix.
2. Build a monthly predictor panel with explicit source and vintage columns; align all series to month-end and lag predictors so the forecast is strictly point-in-time.
3. Implement recursive AIC subset selection over the eight Table 1 predictors. Use deterministic tie-breaking and retain the selected model, coefficients, AIC, and forecast each month.
4. Implement the five S_i-versus-S_10 active portfolios with exactly one execution lag.
5. Add tests for AIC subset selection, recursive timing, future-data invariance, signal-to-holding alignment, and active portfolio returns.
6. Reproduce the paper's monthly OOS forecast metrics and active-portfolio tables for 1947–2010 and 1976–2010.
7. Only after the U.S. monthly results are close, add quarterly/semiannual/annual forecast horizons.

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
- Tests: tests/test_zakamulin_size_premium_forecast.py
- Implemented: exhaustive AIC subset selection (including intercept-only), deterministic tie-breaking, expanding-window one-month-ahead forecasts, and five S_i/S10 long-only switches.
- The module requires the predictor panel to be pre-aligned to the SMB target month, with each row containing only information observed at the prior month-end. The initial 240 observations train the first forecast for January 1947.
- Synthetic tests cover predictive-subset recovery, future-data invariance, the first OOS forecast date/estimation size, and active portfolio switching.
- Remaining blocker: build and verify the exact MKT top-quintile return and large-stock YLD series, then integrate the existing monthly French/FRED caches and compare the 1947–2010 OOS tables.

