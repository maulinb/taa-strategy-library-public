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

## 2026-11-29 monthly replication update

Dedicated workflow [46335646822](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46335646822) completed successfully after adding a strict first-window boundary check, the paper's Henriksson–Merton directional statistic, and monthly Table 5/6 regression outputs.

### Initial window and forecast diagnostics

- The paper specifies a 240-calendar-month initial estimation period, January 1927–December 1946, and the first OOS forecast in January 1947.
- The French momentum factor begins in January 1927, so the lagged MOM predictor for the January 1927 target observation (December 1926 information) is unavailable. The runner now retains the 240-month calendar window, records this single boundary gap explicitly, and uses 239 complete observations for the first AIC fit; it does not impute MOM or move the OOS start.
- OOS now contains 768 monthly forecasts, January 1947–December 2010. The first forecast has 239 complete training rows; the second has 240.
- Local proxy results: MSFE-R 1.02197 versus paper Table 4's 1.038; HM-S 1.13663 versus 1.159; OOS R-squared against the historical mean 2.15% versus approximately 3.66%. Forecast/actual correlation is 0.1746, RMSE 2.8204 percentage points, and directional accuracy 56.64%. The paper's bootstrap p-values are not yet reproduced.

### Table 5/6 monthly return checks

The new artifact zakamulin-1951931-monthly-results includes gross and net active returns, switching costs, model-selection frequencies, predictor audit, and the monthly Table 5/6 regression metrics. Buy-and-hold monthly Sharpe ratios are close to Table 5: S1 0.135 (paper 0.13), S2 0.128 (0.13), S3 0.142 (0.14), S4 0.141 (0.14), S5 0.147 (0.15), and S10 0.131 (0.13).

For the five active S_i-to-S10 strategies over 1947–2010, local monthly Sharpe ratios are 0.196, 0.171, 0.177, 0.173, and 0.176, versus paper Table 6 values 0.21, 0.19, 0.19, 0.18, and 0.19. For S1-S10, CAPM/FF/FFC monthly alphas are 0.439% / 0.331% / 0.365%, versus paper values approximately 0.50% / 0.39% / 0.46%. These are close but not exact; the active strategy metrics are somewhat lower than the paper.

The quadratic Treynor–Mazuy coefficient is now estimated with decimal market returns, matching the paper's scale convention; its t-statistic and p-value are scale-invariant. Conventional OLS t-statistics are reported, not the paper's bootstrap inference.

### Remaining data and implementation deviations

- TBL remains the French one-month RF return proxy for the paper's Ibbotson T-bill return.
- TRM remains Shiller's long-term government bond rate minus French RF, a proxy for the paper's 30-year government-bond yield spread.
- These proxy differences can change AIC subset selection, forecasts, and active returns. No values are fabricated or backfilled.
- The monthly strategy is implemented and tested. Quarterly, semiannual, and annual forecast horizons, bootstrap p-values, and a full 0.5% transaction-cost comparison to the paper's later tables remain unimplemented.
- Current gross S1-S10 active results: CAGR 16.61%, annualized Sharpe 0.680, MaxDD -56.04%; after the 0.5% round-trip switch cost: CAGR 13.78%, Sharpe 0.548, MaxDD -57.97%. These are public-data proxy results, not paper-table claims.

**Next:** verify whether an authoritative historical Ibbotson T-bill and 30-year yield series can be obtained; otherwise preserve the explicit proxy status. Then implement the quarterly/semiannual/annual horizon variants and the paper's bootstrap evaluation before calling the full paper replication complete.
