# Zakamulin (2015), SSRN 2209048 — Secular Mean Reversion and Long-Run Predictability

Status: **FULL TEXT REVIEWED; ANNUAL RETURN SOURCE PARITY PASSED; RECURSIVE FORECAST ENGINE IMPLEMENTED; TABLE 5 BOOTSTRAP AND TABLE 6 ALLOCATION REMAIN OPEN**

Primary source: `docs/literature/zakamulin/zakamulin_ssrn_2209048.pdf` (40 pages; December 18, 2015 revision). Extracted with the repository's Zakamulin PDF workflow (run [46179806811](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46179806811), artifact `zakamulin-pdf-text`). The extracted text was read through Sections 2–5, including the empirical forecasting and economic-significance methods.

## 1. Research question and overlap audit

The paper tests secular mean reversion in the real S&P Composite and whether very long-horizon forecasts improve on a historical-mean forecast. Its central hypothesis is **not** ordinary 3–5-year contrarian reversal: it studies 10–20-year return-prediction periods and finds the strongest negative autocorrelation around 15–17 years.

A repository code/name search for SSRN 2209048, secular mean reversion, and long-horizon return prediction found no exact existing implementation. Existing CAPE/valuation and mean-reversion modules are not equivalents: they do not implement the recursive, data-selected 10–20-year horizon, bias-adjusted overlapping-return autocorrelation, and the associated long-horizon forecast horse race. The paper is a forecast-and-allocation research method rather than a short-frequency signal; do not relabel a generic CAPE or moving-average strategy as this paper.

## 2. Data, units, and sample

- Market: value-weighted real S&P Composite Stock Price Index, 1871–2011.
- Return: annual **log real total return**, adjusted for dividends and CPI. The paper identifies Shiller's annual series in `chapt26.xls` as readily available. The monthly Shiller source uses monthly-average index prices, dividend series, CPI, and a published real total-return-price field.
- Main sample: 141 annual observations, 1871–2011.
- Overlapping subsamples: 1871–1956 and 1926–2011, each 86 observations.
- Shiller's pre-1926 index lineage is Cowles Commission; post-1926 data are S&P reports. CPI before 1913 is Warren–Pearson spliced to CPI-U.
- Paper Table 1 targets:

| Sample | N | Mean | Std dev | Skew | Pearson kurtosis |
|---|---:|---:|---:|---:|---:|
| 1871–2011 | 141 | 6.28% | 17.14% | -0.57 | 3.41 |
| 1871–1956 | 86 | 6.91% | 17.76% | -0.48 | 3.32 |
| 1926–2011 | 86 | 6.24% | 18.77% | -0.59 | 3.24 |

The source audit must match these moments before any forecasting performance is reported. The current local parquet `data/shiller_ie_monthly.parquet` has P/D/E/CPI only and does not contain the real total-return price. Price-only or reconstructed returns must not be silently substituted. The official current Shiller download is discoverable from [Shiller Data](https://shillerdata.com/); the legacy Yale URL is no longer reliably reachable. The downloader has been updated to discover the current workbook link and select the named `Data` worksheet. Latest focused source audit and artifact are recorded in the progress tracker; inspect its raw worksheet-column diagnostic before claiming source parity.

**Annual sampling convention remains a gate:** the paper describes annual log real total returns and points to Shiller's annual `chapt26.xls` series. A January-to-January construction from monthly Real Total Return Price is a candidate proxy, not yet proven identical to the paper's annual series. Compare the paper's Table 1 moments and the overlapping sample lengths before accepting it. Do not optimize the month convention to fit.

## 3. Random-walk / secular mean-reversion tests

Let (p_t) be log real total-return index and (r_t=p_t-p_{t-1}). For an overlapping (k)-year return, (r_{t,t+k}=p_{t+k}-p_t).

- First-order autocorrelation of adjacent non-overlapping (k)-year blocks:
  [
  AC_1(k)=\frac{\operatorname{Cov}(r_{t,t+k},r_{t-k,t})}
  {\sqrt{\operatorname{Var}(r_{t,t+k})\operatorname{Var}(r_{t-k,t})}}.
  ]
  It is estimated as the OLS slope in (r_{t,t+k}=a(k)+b(k)r_{t-k,t}+\epsilon).
- Examine (k=10,ldots,20) years for (AC_1(k)); examine variance ratios for (k=20,ldots,40).
- Overlapping intervals are deliberate; ordinary OLS t-statistics are not trusted because the estimated slope and standard error are small-sample biased.
- Under the no-order-dependence null, randomly permute the annual return observations 10,000 times. For each permutation recompute the statistic. One-tailed p-value for negative autocorrelation is the fraction of permuted estimates below the observed estimate.
- Bias-adjusted autocorrelation is (AC_1(k)-E[AC_1^*(k)]), where the expectation is over the null permutations. The variance-ratio correction is (VR(k)-E[VR^*(k)]+1).
- The paper also uses stratified randomization (permutations within bins) to assess sensitivity to heteroskedasticity.
- Full-sample and post-1926 evidence is strongest at 15–17-year return periods. The paper reports that the negative autocorrelations are significant at conventional levels; the variance-ratio evidence is more sensitive to stratification.

## 4. Recursive out-of-sample forecasting rule

Mean-reverting model:
[
r_{t,t+k}=a(k)+b(k)r_{t-k,t}+\epsilon_{t,t+k}.
]

At each forecast origin:

1. Use an expanding in-sample history. Initial training is 1871–1920 (50 years).
2. For each (k\in\{10,11,\ldots,20\}), estimate the overlapping-return regression and bias-adjust (AC_1(k)).
3. Choose (k_t=\arg\min_k AC_{1,\mathrm{adj}}(k)), the most negative bias-adjusted autocorrelation.
4. Refit the mean-reverting forecast regression at (k_t) and forecast the next (k_t)-year cumulative log return.
5. Expand the in-sample period by one year and repeat. Only information available at the forecast origin may determine (k_t) and the regression coefficients.

The paper's OOS sequence starts in 1921 and ends with the final forecast from 1997 to 2011. The selected horizon is variable and almost monotonically increases from 10 to 15 years in the reported sample; it must not be hard-coded.

Competing forecasts use the **same selected (k_t) sequence**:

- MR: lagged (k_t)-year cumulative market return.
- HM: intercept only, i.e. historical mean of (k_t)-year returns.
- PE10: log cyclically adjusted price-to-earnings ratio.
- PD: log price-to-dividends ratio.
- LTY: log long-term government bond yield.

For each model, forecast the next (k_t)-year cumulative return at the same origin. The paper uses overlapping OOS forecast periods and compares mean squared prediction errors.

## 5. Forecast-comparison inference

The statistic is
[
MSPE\text{-}R=\frac{MSPE(HM)}{MSPE(\text{alternative})}.
]
Values above one favor the alternative. The one-sided null is that the alternative does not improve on HM.

The paper uses 10,000 bootstrap replications because forecast errors overlap and the horizon changes over time. Under the null:
- Annual market returns are i.i.d. and resampled nonparametrically with replacement.
- Each predictor (log PE10, log PD, log LTY) follows an AR(1); estimate each AR(1) by full-sample OLS and resample its residuals to generate paths.
- A robustness bootstrap retains historical contemporaneous correlations and gives similar p-values.
- Four methods are used for the bootstrap horizon sequence: keep the original sequence; nonparametrically resample the sequence; semi-parametrically resample around a linear time trend; or reselect horizons endogenously from each bootstrap return series. The paper reports the **highest p-values** across these methods (conservative / worst-case evidence).

Table 5 OOS results:

| OOS period | HM/MR | HM/PE10 | HM/PD | HM/LTY |
|---|---:|---:|---:|---:|
| 1921–1997 | 1.35 (0.01) | 1.44 (0.01) | 1.33 (0.03) | 0.44 (0.98) |
| 1921–1959 | 0.86 (0.38) | 1.14 (0.10) | 1.38 (0.04) | 0.37 (0.97) |
| 1959–1997 | 2.14 (0.01) | 1.78 (0.01) | 1.28 (0.09) | 0.50 (0.92) |

Parentheses are one-sided bootstrap p-values. The paper's cumulative MSPE-difference diagnostic is also required to identify when each model wins/loses.

## 6. Economic allocation experiment

The paper translates return forecasts into mean-variance allocations:

[
y_t=\frac{1}{\gamma}\frac{\widehat r_{t,t+q}-r^f_{t,t+q}}
{\widehat\sigma^2_{t,t+q}},\qquad \gamma=5.
]

- Real risk-free return is assumed to be zero (nominal risk-free return is assumed to equal inflation).
- The long-horizon (k_t)-year return forecast is scaled linearly to a (q)-year forecast: (widehat r_{t,t+q}=(q/k_t)\widehat r_{t,t+k_t}).
- Two rebalancing frequencies are compared: (q=1) year and (q=15) years.
- Volatility is forecast with a historical-mean model. The paper does not give a fully explicit formula/window for this volatility estimate in the described section; this convention must be resolved from the paper's tables/author materials before claiming exact allocation replication. Do not add leverage bounds or a cash floor unless the source specifies them.

Table 6 targets:

| Forecast model | Sharpe, q=1 | Annual fee, q=1 | Sharpe, q=15 | Annual fee, q=15 |
|---|---:|---:|---:|---:|
| HM | 0.35 | 0 bp | 0.35 | 0 bp |
| MR | 0.42 | 46 bp | 0.40 | 47 bp |
| PE10 | 0.45 | 77 bp | 0.35 | 1 bp |
| PD | 0.39 | 30 bp | 0.39 | 37 bp |
| LTY | 0.32 | -20 bp | 0.21 | -129 bp |

Fees are computed by equalizing the realized Sharpe ratio (or equivalently the paper's stated mean-variance utility) after charging a constant annual fee.

## 7. Implementation and validation plan

Do not create the strategy module until source data and annual return convention pass Table 1. After that:

1. Build a paper-specific Shiller annual panel preserving the source workbook vintage, raw monthly fields, annual return series, and predictors.
2. Reproduce Table 1 moments and sample counts exactly/within rounding; document any unavoidable vintage differences.
3. Implement the overlapping-return AC1/VR statistics, null permutation bias corrections, and stratified-randomization diagnostics; validate the reported 15–17-year negative-AC1 region.
4. Implement the expanding OOS horizon selection and all five forecasting models with explicit origin/target dates and no look-ahead.
5. Reproduce the 1921–1997 OOS forecast sequence, Table 5 MSPE ratios, and conservative bootstrap p-values. Start with deterministic unit tests and a smaller diagnostic bootstrap; the paper-scale 10,000-replication validation is a separate final gate.
6. Implement the q=1/q=15 mean-variance allocation only after documenting the historical-mean volatility estimator and test against Table 6.
7. Keep it in `research/sandbox/`; do not add to the production registry or paper map until paper parity and execution/robustness review pass.

## 8. Known ambiguities / blockers

- The paper points to Shiller's annual `chapt26.xls` series but the current downloadable source is a monthly workbook. January-to-January versus calendar-year annual sampling must be validated by Table 1; no tuning to moments.
- The exact historical-mean volatility forecast used for Table 6 is not fully specified in the text inspected so far.
- The paper's bootstrap horizon-sequence choice is unusual; it deliberately reports the highest p-values across four alternatives. The implementation must preserve all four and the conservative selection.
- The original paper sample ends in 2011. Any later-data extension is separate and must not be mixed into the paper replication.


## 9. Source-convention correction — 2026-12-02 (supersedes the earlier PPI hypothesis)

The earlier interpretation of the UMN-hosted 1989 Chapter 26 HTML appendix as the exact deflator input for the paper's downloadable `chapt26.xlsx` Data worksheet was not supported. The paper-specific builder now uses the **official annual workbook's published `Return` field** (Data worksheet, column 15), converted from simple real returns to annual log returns with `log1p(Return)`. It does not use the newer monthly reinvested total-return-price series, nor does it reconstruct the paper's annual return from the older HTML appendix's PPI columns.

The official annual workbook source was fetched in the successful replication workflow and recorded in the artifact metadata: 108,566 bytes; SHA-256 `d255bb1230a9a94c450ee4738d914ec8c6c79ceae58f1cc89559c7f40fa7c9c0`; worksheet `Data`; column 15 `Return`; URL `http://www.econ.yale.edu/~shiller/data/chapt26.xlsx`. The 141 observations (1871–2011) reproduce all three Table 1 moment rows to rounding:

| Sample | N | Mean | SD | Skew | Pearson kurtosis |
|---|---:|---:|---:|---:|---:|
| 1871–2011 | 141 | 6.2759% | 17.1416% | -0.5718 | 3.4115 |
| 1871–1956 | 86 | 6.9099% | 17.7624% | -0.4757 | 3.3235 |
| 1926–2011 | 86 | 6.2373% | 18.7738% | -0.5866 | 3.2376 |

This is the source-data gate; it is now **passed**. The monthly Shiller `Real Total Return Price` remains a diagnostic only: its same-year annual log-return correlation with the Chapter 26 series is 0.9997, but RMSE is 0.00589, so the two series are not interchangeable. The earlier section-9 PPI formula is withdrawn; do not apply it to this workbook or claim it is the verified paper construction.

## 10. Recursive forecast implementation and validation — 2026-12-02

Dedicated workflow [46797819512](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46797819512) completed successfully on main. Compilation, all focused tests, the official annual-panel build, the 10,000-permutation recursive forecast, and artifact upload passed. The four focused test files contain 31 tests in total (9 source-audit, 5 data-panel, 10 forecast, 7 Shiller-parser tests). Artifact: `zakamulin-2209048-recursive-forecast-results`.

The run generated 77 OOS forecasts (origins 1921–1997), 847 origin/horizon-selection rows, and 480 AC1/variance-ratio stratified-randomization rows. Selected horizon counts were k=10 (13 origins), 12 (29), 13 (8), 14 (12), and 15 (15); no horizon was hard-coded. For AC1 at k=15–17, one-tailed permutation p-values across 1–5 variance-stratification bins were 0.0135–0.0321 for 1871–2011, 0.4497–0.7556 for 1871–1956, and 0.0099–0.0387 for 1926–2011. This supports the full-sample/post-1926 long-horizon signal and the weaker pre-1957 subperiod.

### Table 5 MSPE-R diagnostic (ratios only; bootstrap p-values not yet implemented)

| OOS period | Model | Paper MSPE-R | Current MSPE-R |
|---|---|---:|---:|
| 1921–1997 | MR | 1.35 | 1.3526 |
| 1921–1997 | PE10 | 1.44 | 1.5039 |
| 1921–1997 | PD | 1.33 | 1.1250 |
| 1921–1997 | LTY | 0.44 | 0.4678 |
| 1921–1959 | MR | 0.86 | 0.8793 |
| 1921–1959 | PE10 | 1.14 | 1.0378 |
| 1921–1959 | PD | 1.38 | 1.1574 |
| 1921–1959 | LTY | 0.37 | 0.4316 |
| 1959–1997 | MR | 2.14 | 2.1649 |
| 1959–1997 | PE10 | 1.78 | 2.2248 |
| 1959–1997 | PD | 1.28 | 1.1003 |
| 1959–1997 | LTY | 0.50 | 0.4983 |

MR and LTY are close to the paper. PE10 and PD have material period-dependent discrepancies; do not tune coefficients or alter sample boundaries to force parity. Audit predictor vintage, exact January timing, and P/D construction from the source workbook before changing the definitions. The workflow does **not** yet reproduce Table 5 bootstrap p-values or the four conservative horizon-sequence bootstrap methods.

### Remaining scope and next step

- Implement the paper's four bootstrap horizon-sequence methods and conservative maximum-p-value rule (10,000 replications) before claiming Table 5 inference parity.
- Resolve the exact historical-mean volatility estimator used in Section 4.4, then implement the q=1/q=15 allocation and compare Table 6. The current scalar mean-variance weight helper is not a completed allocation strategy.
- Keep this paper research-only. It is a long-horizon forecast/allocation method, not a monthly tactical overlay. Do not register or promote it until the bootstrap, predictor, and allocation gates are closed.
- After recording these blockers, continue with the next unimplemented Zhou paper, SSRN 2624650, *Anomalies Enhanced: A Portfolio Rebalancing Approach*, whose primary PDF is already present at `docs/literature/ssrn-2624650.pdf`. First extract and read that source; do not code from its inventory summary.
