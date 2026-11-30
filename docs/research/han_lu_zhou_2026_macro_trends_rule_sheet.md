# Han, Lu & Zhou (2026) — Macro Financial Trends and Market Expected Returns

Citation: Han, Yufeng, Yueliang (Jacques) Lu, and Guofu Zhou, Review of Asset Pricing Studies 16(2), 2026, 241–282. DOI 10.1093/rapstu/raaf014.

## Status
New paper, distinct from existing moving-average price timing and stop-loss implementations. The initial implementation is the paper's expanding linear forecast-combination baseline. It is a market excess-return forecasting method, not yet an investable strategy.

## Implemented rule
Fourteen Welch–Goyal predictors: DP, DY, EP, DE, BM, NTIS, TBL, LTY, LTR, TMS, DFY, DFR, INFL, SVAR. For each predictor, use its current value and trailing moving averages. At origin t, estimate separate expanding univariate regressions of next-month excess return on the signal known at t, then average forecasts equally. Benchmark is the expanding historical mean. Evaluate Campbell–Thompson out-of-sample R-squared.

Timing: train only on (x_s, y_{s+1}) pairs with s<t; signal x_t forecasts y_{t+1}. The code has explicit date/index checks and no missing-value imputation.

## Data and replication
The authors' archive is available from Harvard Dataverse under CC0 1.0. Retrieve it with:

```bash
python scripts/replication/han_lu_zhou_2026/download_author_archive.py
```

The downloader resolves the file ID from Dataverse metadata and verifies the published MD5 `b490831db8e9d266ce5b50eeeb92ed7e` before accepting the 7z archive. It does not silently substitute a third-party data mirror.

For the paper's summary-statistics units, scale the ratio/log-ratio predictors DP, DY, EP, DE, BM, NTIS and SVAR by 100; keep TBL, LTY, LTR, TMS, DFY, DFR and INFL in their supplied percentage units. Do not rescale the entire predictor panel uniformly.
Authors' Harvard Dataverse replication archive: DOI 10.7910/DVN/7APSCU, CC0 1.0. It contains the 14-predictor monthly panel (1926-12 to 2022-12) and author code. Paper OOS window: 696 months, 1965-01 to 2022-12. The first forecast target is row 457 (January 1965); its signal/estimation origin is row 456 (December 1964). The implementation parameter denotes the origin row. This distinction is covered by a regression test. Use this panel for exact replication rather than revised predictor series.

## Factor extension now implemented
Grouped PCR is implemented for Table 4. At each expanding origin, the MA1..MAL columns for each predictor are centered and decomposed separately; the first J principal-component scores forecast next-month excess return, and the 14 forecasts are averaged. The decomposition is fitted on the training window only. The code defaults to J=1 because the article and Internet Appendix do not give a numeric J; this is a transparent assumption, not a claim of exact author-code replication. A one-column ladder is tested to collapse to the linear univariate combination.

Independent replication note: https://macroforecast.readthedocs.io/en/latest/replication/han_lu_zhou_2025.html. It documents grouped factor construction, the ambiguity in J, and author-archive path comparisons. Its reported path-level matches are evidence about that independent implementation, not yet results from this repository.

## PLS extension now implemented
Grouped one-factor PLS is implemented as the one-response PLS1 construction: at each expanding origin, center the predictor group's MA1..MAL matrix X and next-month excess-return vector y, form the first PLS direction proportional to X' y, normalize it, project the training rows and current predictor vector onto that direction, and estimate the second-stage intercept/slope regression of y on the PLS score. The 14 group forecasts are equally averaged. All centering, direction and regression parameters are estimated using only the expanding training sample.

**Author-archive path comparison passed.** The repository's forecast comparison was run against the official Harvard Dataverse MATLAB archive. Across all 696 OOS months (Jan 1965–Dec 2022), the grouped PLS forecast path matches the archived `FC_PLS` path to floating-point precision for all five moving-average ladders (MA1, MA6, MA12, MA24, MA36): maximum absolute error ranges from 1.1e-15 to 3.0e-15. This is a strong algorithmic replication check, not merely matching summary R-squared. The grouped PCR path does not yet match `FC_PCA` for ladders longer than one: RMSE is 0.0215–0.0470, so PCR's PCA scaling/score regression conventions remain under investigation. The linear forecast path also matches the archive to floating-point precision.

## Limitations
Neural-network, scaled-PCR, LASSO/ENet, global-market and economic-utility extensions are not yet implemented. No CAGR/Sharpe is claimed because the paper's core object is a forecast, not a portfolio NAV. A separate investable SPY/cash overlay can be evaluated after forecast replication.
Sources: https://doi.org/10.1093/rapstu/raaf014 ; https://doi.org/10.7910/DVN/7APSCU
