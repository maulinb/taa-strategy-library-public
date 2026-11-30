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
Grouped one-factor PLS is implemented following the Internet Appendix's two-step OLS description: estimate a univariate predictive slope for each MA column within a predictor group, combine the columns into a single score using those slopes, then regress next-month returns on that score. The 14 group forecasts are equally averaged. The entire construction is re-estimated at each expanding origin. The one-column special case is tested to collapse to the univariate forecast.

This is a paper-guided implementation of the stated two-step OLS recipe, not yet archive-verified. The independent replication note reports that its own packaged PLS path differs materially from the authors' archived path despite similar summary R-squared, reinforcing that path-level comparison is essential.

## Factor-model extensions
Grouped PCR is implemented as above. A grouped one-factor PLS extension is now also implemented: within each predictor-specific MA block, the first PLS1 direction is proportional to the centered predictor matrix times the centered next-month excess-return vector; the resulting scores enter a second-stage OLS forecast, and the 14 group forecasts are averaged. This is a transparent one-response/one-factor construction from the appendix's grouped PLS description. It must still be compared with the authors' archived forecast path before claiming numerical parity.

## Limitations
Neural-network, scaled-PCR, LASSO/ENet, global-market and economic-utility extensions are not yet implemented. No CAGR/Sharpe is claimed because the paper's core object is a forecast, not a portfolio NAV. A separate investable SPY/cash overlay can be evaluated after forecast replication.
Sources: https://doi.org/10.1093/rapstu/raaf014 ; https://doi.org/10.7910/DVN/7APSCU
