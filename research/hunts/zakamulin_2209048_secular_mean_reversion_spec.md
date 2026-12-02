# Zakamulin (2015), SSRN 2209048 — Secular Mean Reversion and Long-Run Predictability

Status: **FULL TEXT REVIEWED; SOURCE-DATA PARITY IN PROGRESS; NO STRATEGY IMPLEMENTED YET**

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


## 9. Source-convention correction discovered during audit — 2026-12-02

The monthly workbook's `Real Total Return Price` is **not** the paper's annual return series. The paper's footnote points to Shiller's annual `chapt26.xls` series, and the Chapter 26 notes reproduced on the [UMN-hosted annual data page](https://users.econ.umn.edu/~erm/data/qrf00/data/shiller/market.html) state that returns are calculated January-to-January with dividends not reinvested during the year. The notes also identify the relevant input series: January stock prices, annual dividends, and January PPI.

The correct annual return construction from those Chapter 26 series is therefore:

\[
r_y=\log\left(\frac{P_{y+1}+D_y}{P_y}\right)-\log\left(\frac{PPI_{y+1}}{PPI_y}\right).
\]

This replaces the earlier candidate of January-to-January changes in the newer monthly `Real Total Return Price` index. That newer field reinvests dividends and was added to Shiller's monthly workbook in 2018; it produces slightly different Table 1 moments and is retained only as a diagnostic. The annual Chapter 26 table is the primary replication source. The parser selects Series 1 (January price), Series 2 (annual dividend), and Series 5 (January PPI) by their header labels; it must not use Series 6/7 annual-average PPI or the newer monthly total-return index.

The source page is an academic mirror of Shiller's Chapter 26 annual appendix, not the original workbook file. Record the page URL and content SHA-256 in each audit artifact, preserve the normalized source panel, and treat a match to all three Table 1 windows as the gate before strategy coding.
