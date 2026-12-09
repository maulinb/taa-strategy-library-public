# Zakamulin Paper — Momentum-Augmented Realized Volatility

Source: Valeriy Zakamulin (2026), “Beyond Current News: A Momentum-Augmented Model of Future Volatility”
- SSRN: https://ssrn.com/abstract=7116239
- DOI: https://doi.org/10.2139/ssrn.7116239
- Posted: 30 July 2026; date written 14 July 2026; 51 pages.
- Local PDF: `docs/literature/zakamulin/zakamulin_2026_beyond_current_news_momentum_augmented_volatility_ssrn7116239.pdf`
- Abstract captured from SSRN on 2026-11-28.
- Full-text extraction workflow: `.github/workflows/extract-zakamulin-7116239.yml`.

## Research question and abstract-level findings

The paper extends standard realized-volatility forecasting with 12-month momentum as a nonlinear state variable. The abstract describes linear and quadratic momentum terms while retaining controls for volatility persistence, current innovation magnitude, and downside asymmetry.

The reported Momentum Impact Curve is U-shaped:
- Future volatility is highest after negative momentum.
- It is lowest after moderately positive momentum.
- It rises again after exceptionally strong positive momentum.

The paper reports that momentum-augmented models outperform standard benchmarks in in-sample model selection and recursive out-of-sample forecasting across 21 U.S. market, size, value, and industry return series.

## Exact full-text extraction required before coding

Do not infer the paper's exact specification from the abstract. The full PDF must settle:

1. The dependent variable: realized variance, log realized variance, realized volatility, or another transformation.
2. The exact daily-to-monthly realized-volatility construction and annualization.
3. The precise 12-month momentum definition (sum, average, cumulative compounded return, or standardized value).
4. Whether momentum and its square enter contemporaneously, lagged, or normalized.
5. The exact volatility-persistence term and innovation definition.
6. The downside-asymmetry term and its interaction with current innovation magnitude.
7. Whether the model is log-GARCH-X, realized-GARCH, or a distinct realized-volatility regression; record all equations and notation.
8. Estimation method, parameter constraints, initialization, and handling of zero/near-zero realized variance.
9. Recursive OOS estimation schedule, training start, minimum sample, and forecast horizon.
10. The 21 return series and exact data source / portfolio definitions.
11. Forecast loss functions, benchmark models, statistical tests, and reported table values.
12. Whether any forecast-to-position mapping is proposed by the paper. Do not convert a volatility forecast into an exposure strategy unless the paper explicitly does so; any such overlay must be a separately labeled application.

## Planned implementation boundary

If the full text supports a reproducible model, implement a forecast module first:
- standard realized-volatility benchmark;
- momentum-augmented model with the paper's exact linear and quadratic terms;
- recursive expanding or rolling estimation exactly as specified;
- one-step-ahead forecast panel for all supported return series;
- forecast evaluation against the paper's benchmark loss functions.

Only after the forecast model reproduces the paper's OOS comparisons should a separate SPY/ETF risk-timing overlay be considered. That overlay must be labeled as a new application, not part of the paper replication.

## No-lookahead / test requirements

- Momentum at month t uses only returns observable through t.
- Realized-volatility inputs and innovation terms use only the paper-specified information set at forecast origin t.
- Forecast for t+1 must not use t+1 realized variance or return.
- Future-perturbation tests for both momentum features and forecast values.
- Recursive estimation must train only on completed forecast-target pairs.
- Missing daily observations and incomplete months must follow the paper's data rules; no synthetic zero filling.
- Compare against the standard benchmark using identical dates and target observations.
- Preserve all paper-specific forecast metrics separately from any strategy CAGR / MaxDD diagnostics.

## Status

**Validated forecast-model replication.** The 51-page PDF, four-model forecast engine, French daily-data builder, focused no-look-ahead tests, and full 21-series recursive validation are complete on `main`. This paper specifies a volatility-forecasting model, not a portfolio allocation rule.

- Workflow run: `46206542036` (commit `dd8212c451085a3442e2e90ca775c4db02d10eed`); focused tests and full validation passed.
- Artifact: `zakamulin-7116239-volatility-forecast-results`; 21 series and 942 recursive OOS forecast origins per series.
- MSFE selection wins: D-MARV 16, MARV 5, matching the paper.
- MAFE selection wins: D-MARV 17, MARV 4, versus the paper's 16/5. The additional D-MARV win is Value Hi20 and is a very narrow ranking difference; retain it as a replication discrepancy.
- Market D-MARV: adjusted R2 0.5511, RMSE 0.6936, OOS MSFE 0.4756, OOS MAFE 0.5223; paper references are 0.551, 0.6937, 0.4768, and 0.5229.
- Market coefficients closely match: lagged log RV2 0.6164, log innovation squared 0.0217, downside term 12.5432, momentum -4.1887, momentum squared 232.6929.
- The epsilon-squared floor sensitivity from 1e-10 to 1e-6 leaves the nonlinear momentum coefficients and turning point stable.

Do not convert these forecasts into portfolio exposure as if the paper prescribed that action. Any risk-sizing overlay is a separate strategy and must be tested independently.


## Full-text audit (51-page PDF, extracted 2026-11-28)

**Full-text verdict:** this is a forecast-model paper, not a portfolio allocation rule. Do not present a volatility forecast as a source-prescribed trading signal. A portfolio overlay is a separate application after forecast parity.

### Exact data and variable construction

- Source: Kenneth French Data Library daily U.S. market, risk-free, size, book-to-market, and industry returns.
- Paper sample: January 1927–December 2025. To retain the pre-sample history needed for a full 12-month momentum window, the loader now retains July–December 1926 as lookback-only data; the first usable target is July 1927. This reconciles the 1,182 usable observations reported in the paper, but remains an explicit warm-up interpretation to verify against the downloaded data vintage.
- 21 series: market; five size quintiles (Lo20, Qnt2, Qnt3, Qnt4, Hi20); five book-to-market quintiles; ten industries (NoDur, Durbl, Manuf, Enrgy, HiTec, Telcm, Shops, Hlth, Utils, Other).
- Portfolio daily returns are total returns. Daily excess return is portfolio daily total return minus daily RF. French percentage returns are converted to decimals before regression so coefficients use the paper's units.
- Aggregate market daily return is the French Mkt-RF series.
- Monthly portfolio excess returns: compound daily total portfolio returns and daily RF separately within each calendar month, then subtract the compounded monthly RF.
- Monthly market excess return: compound daily Mkt-RF observations within each calendar month.
- Monthly realized variance for series i: RV2(i,t) = sum_d(r_excess(i,d)^2) across trading days in month t; realized volatility is its square root.
- Portfolio momentum: M(i,t) = mean(r_excess(i,t), ..., r_excess(i,t-11)). Market momentum uses the same construction on market excess returns. The current month is included and the signal predicts month t+1.
- Return innovation: epsilon(i,t) = r(i,t) - mu(i), with unconditional mean in the in-sample analysis. A small positive floor is applied to epsilon^2 before the logarithm; the paper does not specify its numeric value.
- Downside indicator: Iminus(i,t) = 1{epsilon(i,t) < 0}.

### Exact model equations

The target is next-month log realized variance, y(i,t+1) = log(RV2(i,t+1)).

- BRV: y(t+1) = omega + beta*log(RV2(t)) + alpha*log(max(epsilon(t)^2, floor)) + u(t+1).
- D-BRV: BRV plus gamma*Iminus(t)*epsilon(t)^2.
- MARV: BRV plus eta1*M(t) + eta2*M(t)^2.
- D-MARV: D-BRV plus eta1*M(t) + eta2*M(t)^2.

The expected U-shaped momentum effect is eta1 < 0, eta2 > 0; its turning point is M* = -eta1/(2*eta2). The downside term is zero for nonnegative innovations and equals the squared innovation for negative innovations.

### Estimation and validation protocol

- In-sample estimation: OLS for the four nested models, Newey-West HAC standard errors with 12 lags; report R2, adjusted R2, RMSE, AIC, BIC and the joint HAC Wald test of eta1=eta2=0.
- In-sample market reference (1927–2025, 1,182 observations): BRV adjusted R2 0.530 / RMSE 0.7103; D-BRV 0.537 / 0.7054; MARV 0.548 / 0.6960; D-MARV 0.551 / 0.6937. D-MARV has the lowest RMSE/AIC/BIC.
- Market D-MARV coefficients: lagged log RV2 0.6168; log innovation squared 0.0209; downside term 12.5607; momentum -4.1788; momentum squared 232.8460. HAC joint Wald statistic 24.063, p < 0.0001. Turning point approximately 0.8973% monthly.
- Recursive OOS: expanding-window one-month-ahead forecasts; first forecast after 240 usable monthly regression observations. At each origin, estimate mean return using monthly excess returns through that origin, reconstruct all historical/current innovations using that origin-specific mean, refit all four models, and forecast next-month log RV2.
- Score both MSFE and MAFE on identical forecast dates. The paper reports the same selection count under both losses: BRV 0 wins, D-BRV 0, MARV 5, D-MARV 16 across 21 series.
- Market OOS reference: MSFE BRV 0.4949, D-BRV 0.4905, MARV 0.4783, D-MARV 0.4768; MAFE BRV 0.5371, D-BRV 0.5323, MARV 0.5247, D-MARV 0.5229.
- Robustness: shorter 1970–2025 sample and 120–480 month initial windows preserve the qualitative result; the nonlinear effect is most reliably identified with more than 20–30 years of diverse market states.

### Implementation decisions / unresolved replication details

- The paper gives no exact numeric floor for epsilon^2. The sandbox uses max(epsilon^2, 1e-8) in squared percentage-return units (a transparent numerical-stability choice), and must sensitivity-test this value; do not claim exact coefficient parity from this convention.
- The text does not fully freeze the data-vintage snapshot. French returns changed from CRSP FIZ to CIZ beginning with the January 2025 French-library release; preserve a vintage note and compare source period/definitions.
- The daily French portfolio archives contain multiple portfolio partitions; select the five named quintile columns (Lo 20, Qnt 2, Qnt 3, Qnt 4, Hi 20) rather than deriving quintiles by averaging deciles.
- Use the ten-industry daily archive, not the existing 12-, 30-, or 48-industry panel.
- Keep the forecast engine distinct from any future risk-sizing experiment. No stop-loss, inverse-volatility exposure, or asset allocation rule is claimed by this paper.


### Main-branch implementation status

The full 21-series validation passed in workflow run `46206542036` (commit `dd8212c`). It produced 942 recursive OOS forecast origins per series. The MSFE selection split is 16/5 (D-MARV/MARV), matching the paper; MAFE is 17/4, with the extra D-MARV win on Value Hi20 and a very narrow margin. Market D-MARV results are close to the paper: adjusted R2 0.5511, RMSE 0.6936, OOS MSFE 0.4756, OOS MAFE 0.5223. The market coefficients also closely match the published values. The floor sensitivity check from 1e-10 to 1e-6 is stable. The exact workflow artifact is `zakamulin-7116239-volatility-forecast-results`.


## Latest 21-series recursive OOS validation — 2026-11-29

Workflow [46267537903](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46267537903) completed successfully. All 21 French daily value-weighted series produced 942 recursive one-month-ahead OOS origins each; the forecast result artifact is `zakamulin-7116239-volatility-forecast-results`.

Arithmetic averages across the 21 series:

| Model | Mean MSFE | Mean MAFE | MSFE wins | MAFE wins |
|---|---:|---:|---:|---:|
| BRV | 0.508463 | 0.545425 | 0 | 0 |
| D-BRV | 0.504416 | 0.541769 | 0 | 0 |
| MARV | 0.495540 | 0.536916 | 5 | 4 |
| D-MARV | 0.493913 | 0.535174 | 16 | 17 |

The nonlinear D-MARV is best on average and wins most series. MSFE selection matches the paper's 16/5 split; MAFE differs by one series (17/4), with a narrow margin on Value Hi20. All series have full OOS coverage. This is a forecasting result, not a standalone trading strategy; it does not justify a position-sizing rule without a separate economic-value test. The epsilon-squared floor remains a numerical convention and the French FIZ/CIZ data-vintage transition is disclosed.


## 2026-12-08 — archived OOS artifact audit of MAFE discrepancy

Downloaded and independently inspected the archived artifact from workflow [46267537903](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46267537903), artifact `zakamulin-7116239-volatility-forecast-results` (artifact ID 15312034056). The CSV contains 21 series × 4 models × 942 common OOS origins, including all forecast-level observations. This is a re-analysis of the archived result, not a fresh forecast run.

The MAFE winner-count difference (local D-MARV 17 / MARV 4 versus paper D-MARV 16 / MARV 5) is entirely attributable to the Value Hi20 series. On that series, D-MARV MAFE is 0.5339018794 and MARV MAFE is 0.5339521847, a difference of only 0.0000503053 (about 0.0094% of the MAFE level). D-MARV also has lower MSFE on Value Hi20 (0.4843211 vs 0.4851706). The four models use the same 942 forecast origins, from 1947-06-30 through 2025-11-30; this is not a sample-count or date-alignment difference between the two specifications.

Across the full 21-series panel, D-MARV is lower-MAFE than MARV on 17 series and higher on four. The other three MARV MAFE wins are Size Lo20 (difference D-MARV minus MARV +0.001414), Size Qnt2 (+0.000399), and Industry Telcm (+0.001362). Value Hi20 is the only additional D-MARV win needed to produce the 17/4 count. Its advantage is extremely narrow, so the paper's 16/5 and local 17/4 counts should be interpreted as a fragile rank-count discrepancy rather than meaningful evidence of a different economic forecast result.

No metric, date, or predictor was altered to force the published count. The archived forecast file does not contain source-vintage metadata at the individual observation level, so this audit cannot resolve whether the tiny Value Hi20 ordering difference comes from French data vintage, sample construction, or numerical/estimation conventions. Preserve the 17/4 local result and the published 16/5 target as separate facts. Next source-level check, if pursuing exact tie parity: verify the exact French vintage and Value Hi20 series construction used in the paper, then rerun the full 21-series forecast on that pinned vintage. Do not alter model equations or floor based solely on this near-tie.
