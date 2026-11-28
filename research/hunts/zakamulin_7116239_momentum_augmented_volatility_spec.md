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

**Research intake only; no strategy code written yet.** The SSRN abstract is sufficient to identify the nonlinear momentum-volatility hypothesis, but not enough to write a paper-faithful estimator. The 51-page PDF is committed in the literature folder. A focused GitHub Actions workflow extracts it to a downloadable text artifact so equations and tables can be audited without running or waiting for the general CI suite.
