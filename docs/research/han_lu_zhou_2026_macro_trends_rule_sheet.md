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
Grouped PCR is implemented for Table 4. At each expanding origin, the MA1..MAL columns for each predictor are centered and standardized within the training window, decomposed separately by SVD, and the first J principal-component scores forecast next-month excess return; the 14 forecasts are averaged. The current observation is transformed using the same training-window means and scales. The code defaults to J=1 because the article and Internet Appendix do not give a numeric J; this is a transparent assumption. A centered-only variant remains available as a diagnostic, but standardized PCA is the author-archive-matching specification. A one-column ladder is tested to collapse to the linear univariate combination.

Independent replication note: https://macroforecast.readthedocs.io/en/latest/replication/han_lu_zhou_2025.html. It documents grouped factor construction, the ambiguity in J, and author-archive path comparisons. Its reported path-level matches are evidence about that independent implementation, not yet results from this repository.

## PLS extension now implemented
Grouped one-factor PLS is implemented as the one-response PLS1 construction: at each expanding origin, center the predictor group's MA1..MAL matrix X and next-month excess-return vector y, form the first PLS direction proportional to X' y, normalize it, project the training rows and current predictor vector onto that direction, and estimate the second-stage intercept/slope regression of y on the PLS score. The 14 group forecasts are equally averaged. All centering, direction and regression parameters are estimated using only the expanding training sample.

**Author-archive path comparison passed.** The repository's forecast comparison was run against the official Harvard Dataverse MATLAB archive. Across all 696 OOS months (Jan 1965–Dec 2022), linear and grouped PLS paths match the archived `FC_Trend_Linear` and `FC_PLS` paths to floating-point precision across all five moving-average ladders (MA1, MA6, MA12, MA24, MA36): maximum absolute errors are below 4e-15. Standardized grouped PCR matches `FC_PCA` closely: maximum absolute errors are 0.0013–0.0031 and RMSE is 0.00017–0.00073 across the five ladders. The centered-only diagnostic is materially worse (RMSE 0.0215–0.0470), confirming that scaling is essential. These are full forecast-path checks over 696 months, not just summary-statistic matches.

The replication workflow also calculates Campbell–Thompson OOS R-squared relative to the authors' archived historical-average forecast (`FC_HA`) for our linear/PCR/PLS forecasts and the archive's Linear, PCA, PLS, LASSO, Elastic Net, sparse PCR and five neural-network forecast paths. This enables a like-for-like performance table before adding further algorithms.

## Scaled-PCR implementation status

An expanding grouped S-PCR reconstruction is implemented in `expanding_grouped_spcr_combination`. It follows the MATLAB-faithful Huang et al. (2022) scaled-PCA conventions: sample-standardize each predictor ladder using observations available through origin t; estimate one-step-ahead predictive slopes only from observed pairs (X_s, y_{s+1}) with s<t; take absolute slope magnitudes; winsorize at the 90th percentile using the nearest-rank/type-1 quantile; scale the observable panel; extract the first J factors from the equivalent dual feature-space eigensystem; and estimate an expanding OLS forecast. The current predictor X_t contributes to predictor scaling/factor construction but its unknown y_{t+1} is never used. The 14 predictor-group forecasts are equally averaged.

**Validation outcome: not a verified replication.** The full 696-month official archive comparison (run [46512763766](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46512763766), artifact `han-lu-zhou-author-replication`) shows J=1 RMSE against `FC_SPCA` of 0.01750, 0.01930, 0.02616 and 0.02502 for MA1–6/12/24/36. J=2 RMSE is 0.08274/0.10977/0.10948/0.06575; J=3 is 0.15202/0.14420/0.12270/0.16523. J=1 OOS R² is close to the archived sparse-PCR path (0.831%, 0.960%, 1.008%, 0.931% versus 0.796%, 0.919%, 0.990%, 0.936%), but forecast-path RMSE is materially nonzero. Similar predictive accuracy is not estimator parity.

Focused CI on the optimized implementation passed all 16 tests (run [46512763583](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46512763583)). Tests cover MA1 collapse and future-target causality. Retain the method as a documented reconstruction for research comparison, **do not promote it as the paper's exact S-PCR implementation**, and do not tune J or conventions to force a path match. The authors' archive does not include the Table 4–6 estimator-fitting code, so this path comparison is the available external check.

## Archived forecast-family benchmark

The refreshed author-archive workflow also computes Campbell–Thompson OOS R-squared against the archived historical-average forecast (`FC_HA`) on the identical 696-month target series. The table reports each archived model's best value among MA1/6/12/24/36; it is a descriptive horizon scan, not a newly tuned strategy result.

| Archived forecast path | Best OOS R² | MA ladder |
|---|---:|---:|
| LASSO | 0.01111 | MA12 |
| Elastic Net | 0.01178 | MA12 |
| Sparse PCR | 0.00990 | MA24 |
| Neural network 1 | 0.01228 | MA12 |
| Neural network 2 | 0.01515 | MA12 |
| Neural network 3 | 0.01772 | MA6 |
| Neural network 4 | 0.01276 | MA12 |
| Neural network 5 | 0.00011 | MA12 |
| Local grouped PLS | 0.00977 | MA24 |
| Local standardized grouped PCR | 0.00935 | MA24 |
| Local linear combination | 0.00805 | MA12 |

The neural-network 3 path has the largest best-horizon R² in this comparison, but results vary materially by network and MA ladder. The archive comparison evaluates stored author forecasts; it does **not** independently reproduce LASSO, Elastic Net or neural-network estimation. Those methods remain unimplemented pending source-code inspection and exact expanding-window reconstruction.

## Limitations
Neural-network, LASSO/ENet, global-market and economic-utility extensions are not yet implemented. No CAGR/Sharpe is claimed because the paper's core object is a forecast, not a portfolio NAV. A separate investable SPY/cash overlay can be evaluated after forecast replication.
Sources: https://doi.org/10.1093/rapstu/raaf014 ; https://doi.org/10.7910/DVN/7APSCU


## Verified out-of-sample scorecard (696 months)
The author-archive workflow completed successfully on 2026-11-30 (workflow run 46493583202, commit 43d88997c6a5c6770b51022ea1beca4d54da1427). The workflow downloaded the official archive, verified its MD5, extracted the MATLAB files, recomputed the forecast paths, and uploaded `forecast_path_comparison.json`. OOS R-squared below is reported in percentage points (the JSON stores decimals) against the archived `FC_HA` historical-average path, using the same 696 target months for every model.

| Forecast path | MA1 | MA1–6 | MA1–12 | MA1–24 | MA1–36 |
|---|---:|---:|---:|---:|---:|
| Local linear | 0.599% | 0.699% | 0.805% | 0.796% | 0.730% |
| Local standardized PCR (J=1) | 0.599% | 0.740% | 0.915% | 0.935% | 0.789% |
| Local grouped PLS | 0.599% | 0.791% | 0.942% | 0.977% | 0.878% |
| Author LASSO | -0.310% | 0.858% | 1.111% | 0.720% | 0.573% |
| Author Elastic Net | -0.345% | 0.589% | 1.178% | 0.862% | 0.684% |
| Author sparse PCR | 0.599% | 0.796% | 0.919% | 0.990% | 0.936% |

The author NN1–NN5 archived paths are also scored and retained in the JSON artifact; they are intentionally not collapsed into one neural-net result because each is a separate architecture/path. Local linear and PLS forecast paths match the corresponding author paths to floating-point precision (maximum absolute errors below 4e-15). Local standardized PCR has maximum absolute path errors 0.0013–0.0031 and RMSE 0.00017–0.00073; centered-only PCR is materially worse. The linear and PLS path parity is an important independent check beyond similar summary R-squared values.

The table labels MA1–6 etc. mean the full trailing moving-average ladder MA1 through MA-L, not a single MA-L signal. The historical-mean benchmark here is the authors' archived `FC_HA`; this avoids silently changing the benchmark convention when comparing methods. These figures measure predictive accuracy, not portfolio CAGR or Sharpe.

## Scaled-PCR implementation and validation
An expanding grouped S-PCR reconstruction is implemented in `expanding_grouped_spcr_combination`. At each origin, predictors are standardized using the full observable X panel through t (including current X_t); the slope regressions use only observed pairs (X_s, y_{s+1}) for s<t. Absolute slopes are capped at their 90th percentile within each predictor group, then PCA is performed on the scaled standardized panel. The first J factors are used in an expanding OLS forecast, with the current factor score projected from the same origin-t basis. The unknown y_{t+1} is excluded from every estimation step. The 14 group forecasts are averaged. This is the Huang et al. (2022) sPCA construction; it is still a reconstruction of Han–Lu–Zhou’s application because their archive does not include the Table 4 estimator-fitting code.

The default is J=1, with predeclared J=1,2,3 sensitivity comparisons. The paper and appendix say J is small relative to L but do not provide a numeric choice. Tests require exact collapse to the ordinary univariate combination at MA1 and prove that future target changes cannot alter earlier forecasts. The 696-month archive comparison is complete: J=1 RMSE is 0.01750 (MA1–6), 0.01921 (MA1–12), 0.02607 (MA1–24), and 0.02455 (MA1–36); J=2 RMSE is 0.08274/0.11004/0.11039/0.06814 and J=3 is 0.15202/0.14702/0.12293/0.16563. The J=1 OOS R² values versus archived `FC_HA` are 0.831%, 0.951%, 1.015%, and 0.940% for MA1–6/12/24/36, compared with archived `FC_SPCA` values 0.796%, 0.919%, 0.990%, and 0.936%. Similar R² does not establish path parity. Keep this as an explicitly labeled reconstruction, not a verified reproduction.

### Author-source boundary
The downloaded author archive contains MATLAB code for data preparation, evaluation, tables, figures and portfolio-utility calculations, but the core Table 4–6 estimator paths (`FC_PCA`, `FC_PLS`, `FC_SPCA`, `FC_LASSO`, `FC_ENET`, `FC_NN1..5`) are loaded from precomputed `.mat` files. The `.m` files do not expose the estimator-fitting routines for these forecast families. Therefore the archive supports out-of-sample path comparison, not source-level reconstruction of those estimators. The external replication audit at https://macroforecast.readthedocs.io/en/latest/replication/han_lu_zhou_2025.html independently flags the same limitation and reports that S-PCR scaling and PLS finite-sample conventions remain consequential.


## Latest validation correction (2026-11-30)
The first S-PCR focused CI run failed one synthetic causality test: NumPy's SVD raised `LinAlgError: SVD did not converge` for the synthetic grouped panel (15 other tests passed). The factor extraction was changed to a symmetric eigendecomposition of the small `X'X` matrix, with an explicit finite-value guard. The replacement is algebraically equivalent for right singular directions up to sign, but remains unvalidated until the rerun passes. The official archive comparison itself completed and found the path discrepancies above; do not interpret the scorecard as independent estimation of the archived ML models.


### Scaled-PCA methodological source
Huang, Jiang, Li, Tong & Zhou (2022), *Scaled PCA: A New Approach to Dimension Reduction*, Management Science 68(3), 1678–1695, DOI 10.1287/mnsc.2021.4020. Their method standardizes predictors, estimates predictor-specific predictive slopes, winsorizes absolute slopes, scales the standardized panel, and extracts factors from the scaled panel. The authors' publication page links the MATLAB demo code. The independent `sdim` package documents the same MATLAB-faithful implementation and predictive alignment; see https://www.maths.bris.ac.uk/R/web/packages/sdim/vignettes/huang2022-table4.html and https://cran.csail.mit.edu/web/packages/sdim/refman/sdim.html. The 90th-percentile cap, absolute-value slope scaling, sample-standardization, nearest-rank quantile, and one-step-ahead target alignment are now explicit in the local reconstruction. Reference implementation source: https://github.com/gabbocg/sdim/blob/main/R/spca-est.R and https://github.com/gabbocg/sdim/blob/main/R/utils.R (MIT-licensed independent port that documents fidelity to the MATLAB implementation).


## Completion decision (2026-11-30)
The reproducible scope of this paper has been completed as a **partial forecast replication**: the linear and grouped PLS paths match author paths to floating-point precision; grouped standardized PCR is close but not exact; grouped S-PCR is implemented and causality-tested but does not match the archived sparse-PCR path. No exact LASSO, Elastic Net, or neural-network estimator is claimed because the released author archive contains their forecast arrays but not their fitting code, hyperparameter-selection details, or training routines. Implementing those models from generic library defaults would create new model variants, not a paper-faithful reproduction. This project is therefore closed at the defensible replication boundary; future ML estimator work should be separately scoped as independent reconstructions with explicit CV/training rules. This is a forecast-method paper, so no CAGR or portfolio promotion applies.
