# Kan, Wang & Zhou (2022) — risky-only optimal combining sandbox

Paper: Raymond Kan, Xiaolu Wang & Guofu Zhou, “Optimal Portfolio Choice with Estimation Risk: No Risk-Free Asset Case,” *Management Science* 68(3), 2047–2068. DOI: 10.1287/mnsc.2021.3989. Primary working-paper PDF: `ssrn-2819254.pdf` (48 pages, repository root).

Status: **paper's implementable RO2F formula and an Algo wrapper are implemented in sandbox; empirical validation is in progress. Do not promote to the production registry yet.**

## Paper rule implemented

For a rolling sample of (T) monthly excess returns on (N) risky assets, estimate the sample GMV and zero-investment portfolios:

[
hat w_g=rac{hatSigma^{-1}mathbf 1}{mathbf 1'hatSigma^{-1}mathbf 1},qquad
hatmu_g=hat w_g'hatmu,qquad
hat w_z=hatSigma^{-1}(hatmu-hatmu_gmathbf 1).
]

The plug-in squared slope of the ex-ante minimum-variance frontier is:

[
hatpsi^2=(hatmu-hatmu_gmathbf 1)'hatSigma^{-1}
(hatmu-hatmu_gmathbf 1).
]

The paper's Kan–Zhou adjusted estimator (Eq. 23) is implemented, including the incomplete beta function:

[
hatpsi_a^2=
rac{(T-N-1)hatpsi^2-(N-1)}{T}
+
rac{2(hatpsi^2)^{(N-1)/2}(1+hatpsi^2)^{-(T-2)/2}}
{T B_{hatpsi^2/(1+hatpsi^2)}((N-1)/2,(T-N+1)/2)}.
]

The implementable combining coefficient (Eqs. 20–25) is:

[
	ilde c_t=
rac{(T-N)(T-N-3)}{T(T-2)}
rac{hatpsi_{a,t}^2}{hatpsi_{a,t}^2+(N-1)/T},
qquad
hat w_t=hat w_{g,t}+rac{	ilde c_t}{gamma}hat w_{z,t}.
]

In code, `optimal_combining_coefficient` returns (	ilde c_t/gamma), i.e. the direct multiplier applied to (hat w_z). The rule remains fully invested in risky assets; it has no risk-free sleeve, no long-only constraint, and no post-hoc normalization.

## Timing and estimation conventions

- Monthly signal at month-end (t) uses the trailing (T) excess-return observations ending at (t), inclusive.
- The resulting weights are applied to month (t+1) returns. The return application helper shifts weights exactly one period.
- Sample covariance uses the maximum-likelihood denominator (T), not (T-1), consistent with the paper's Wishart representation (ThatSigmasim W_N(T-1,Sigma)).
- The coefficient requires (T>N+3).
- Baseline risk aversion is (gamma=3); the paper's estimation windows are 120, 240, 360, 480, and 600 months.

## Data and Algo wrapper

- `data/pull_french_mom_deciles.py` builds `data/french_10_mom_monthly.parquet` from the official French Data Library 10 portfolios formed monthly on prior (2–12) momentum.
- `data/ensure_cache.py` registers the builder.
- Monthly French `RF` is read from the existing `data/french_ff3_monthly.parquet`; weights are estimated on decile excess returns, while reported portfolio returns are total risky-portfolio returns.
- `research/sandbox/kan_wang_zhou_2022_algo.py` provides an `Algo` wrapper with the paper's five window lengths and (gamma=3).
- `research/sandbox/kan_wang_zhou_2022_timing_algo.py` provides KOVT, KORT, and KOBT wrappers at eta=1,2,4 using 120-month rolling estimates. It truncates the current French panel to January 1927–December 2018.
- Important vintage limitation: the current French Data Library reconstructs its history from the current CRSP files. Its return-construction methodology changed after 2024 (CIZ replaced FIZ), so this is not the exact historical data vintage used by the paper. Do not describe a current-vintage result as a numerical reproduction of the original tables.

## Validation

**Latest focused workflow: passed (GitHub Actions run `46221528238`).** The French source build succeeded with 1,197 monthly observations (January 1927–September 2026), ten columns, and zero sentinel cells. The source identifies its vintage as the 202609 CRSP database.

- 17/17 mathematical tests passed, covering Eq. 23's incomplete-beta adjustment, the sample frontier-slope statistic, the GMV limit, full-investment identity, sample-size restrictions, causal trailing window, one-month execution lag, Eq. 60 drift-adjusted turnover, and transaction-cost timing.
- The Algo wrapper passed for all five paper windows. Every OOS weight vector summed to one within 1e-8, and each signal was applied to the following month.
- OOS results on the 202609-vintage French data, Jan 1927–Dec 2018:

| Window | OOS months | Monthly CER | Monthly Sharpe | Eq. 60 turnover | CAGR | MaxDD |
|---:|---:|---:|---:|---:|---:|---:|
| 120 | 984 | 0.00914 | 0.2446 | 1.9897 | 31.75% | -68.24% |
| 240 | 864 | 0.01113 | 0.2641 | 1.5447 | 35.37% | -75.98% |
| 360 | 744 | 0.00751 | 0.2330 | 1.3652 | 30.19% | -93.48% |
| 480 | 624 | 0.00469 | 0.2121 | 1.2263 | 27.30% | -95.22% |
| 600 | 504 | 0.00359 | 0.2046 | 1.2215 | 23.81% | -97.51% |

For the paper's 10-momentum-portfolio, T=120, gamma=3, zero-cost baseline, the reported KWZ row targets are monthly CER 0.0098, monthly Sharpe 0.2521, and Eq. 60 turnover 2.0157. These values are transcribed from the paper's Tables 1–3 in an [independent reproducibility notebook](https://rstudio-pubs-static.s3.amazonaws.com/989323_3776e6dc46024c6bad3f49c0740eee44.html); treat that page as a secondary table transcription, not as the implementation source. Our corresponding results (0.00914, 0.2446, 1.9897) are within approximately 6.7%, 3.0%, and 1.3%, respectively.

### Transaction-cost validation

Section 4.3 explicitly defines the drift calculation using **gross asset returns** (R_t) in Eq. 60. The implementation therefore uses total returns for weight drift/turnover, while mean/covariance estimation and CER/Sharpe calculations use excess returns. The full L1 traded-weight amount is charged at the specified bps rate and the cost is deducted from the following month's return. The paper's base case is 20 bps; the online appendix also reports 10 and 50 bps cases for the 120- and 240-month windows.

| Window | Cost | Monthly CER | Monthly Sharpe |
|---:|---:|---:|---:|
| 120 | 10 bps | 0.00717 | 0.2258 |
| 120 | 20 bps | 0.00517 | 0.2069 |
| 120 | 50 bps | -0.00093 | 0.1495 |
| 240 | 10 bps | 0.00955 | 0.2493 |
| 240 | 20 bps | 0.00796 | 0.2344 |
| 240 | 50 bps | 0.00310 | 0.1897 |

Main-paper Table 4/5 base-case check: h=120, gamma=3, 20 bps reports CER 0.0058 and Sharpe 0.2148 for MOM10; our 0.00517 and 0.2069 are within about 11% and 4%. Appendix checks: h=120, gamma=3, 10 bps reports CER 0.0078 and Sharpe 0.2335 (Tables IA.19 and IA.23); h=120, gamma=3, 50 bps reports CER -0.0003 (Table IA.27); h=240, gamma=3, 20 bps reports CER 0.0077 (Table IA.13). The implementation is close but not exact; the newer 202609 CRSP vintage is a known difference. See the [official online appendix](https://pubsonline.informs.org/doi/suppl/10.1287/mnsc.2021.3989/suppl_file/mnsc.2021.3989.sm1.pdf).

The strategy is an unconstrained, risky-only mean-variance allocation and can use substantial shorting/leverage. For h=120, mean gross leverage is 11.7x and the maximum is 36.1x; maximum drawdown is -68.24%. Longer windows also produce extreme drawdowns (down to -97.51%). This is **not** a low-drawdown tactical-allocation strategy in its current form. No production registration is proposed.

This validates the core sample-covariance optimal-combining rule, source-data builder, Algo integration, Eq. 60 turnover, and 10/20/50 bps cost mechanics on the 10 momentum-decile sample. It does **not** implement the paper's other seven empirical datasets or the MVN, t(5), and block-bootstrap simulation designs. Full-paper replication remains outstanding.

### Additional optimal-combining covariance variants (sandbox implementation)

The three distinct covariance variants described in Sections 3.2–3.4 have now been added as separate modes/functions:
- Ledoit–Wolf (2004) linear shrinkage covariance (kwz_lw2004_q_h120 and h240).
- Ledoit–Wolf (2017) direct nonlinear shrinkage covariance (kwz_lw2017_q_h120 and h240).
- MacKinlay–Pastor single-factor covariance using the semi-analytical MLE (kwz_mp_q_h120 and h240).

The LW2017 implementation includes the semicircle-kernel density/Hilbert estimates, nonlinear eigenvalue formula, and order-preserving PAV projection. The MP implementation nests the scalar root for phi inside the likelihood minimization and constructs the single-factor covariance estimate. These are newly coded sandbox estimators, not yet paper-table validated; the MP MLE in particular needs numerical comparison against the authors' reported portfolio tables and stability checks before it can be called a verified replication. Do not promote these modes.

### Kirby–Ostdiek reward-to-risk timing rules (new formula layer)

The paper's Section 3.6 comparator rules are also implemented as independent, pure functions:
- KOVT, Eq. (55): normalized inverse conditional variance.
- Generalized KOVT, Eq. (56), with eta in {1, 2, 4}.
- KORT, Eq. (57): normalized (max(mu_i,t, 0) / sigma2_i,t)^eta.
- Generalized KORT, Eq. (58), with eta in {1, 2, 4}.
- KOBT, Eq. (59): uses the positive cross-factor average beta in place of the conditional mean; the paper's empirical specification uses Carhart four-factor betas.

The formula functions now have a separate Algo wrapper in research/sandbox/kan_wang_zhou_2022_timing_algo.py. It uses a trailing 120-month window (the Kirby–Ostdiek design) to compute Gaussian MLE conditional means and variances, and rolling OLS with an intercept for the Carhart four-factor betas. Signals at month-end t are applied to month t+1. The KOBT factor panel is assembled from the French Mkt-RF, SMB, HML, and Mom monthly series. These are explicit rolling-window implementations of the cited conditional-moment/beta estimators; they remain sandbox comparators until the workflow validates all nine eta/method combinations against the KWZ tables.

**First paper-period run (10 French momentum deciles, Jan 1927–Dec 2018; 984 OOS months per mode):**

| Rule | eta | CAGR | Annual Sharpe | MaxDD | Mean turnover |
|---|---:|---:|---:|---:|---:|
| KOVT | 1 | 10.42% | 0.478 | -53.87% | 0.0164 |
| KOVT | 2 | 10.59% | 0.496 | -53.82% | 0.0188 |
| KOVT | 4 | 10.67% | 0.506 | -54.10% | 0.0271 |
| KORT | 1 | 11.56% | 0.545 | -54.02% | 0.0483 |
| KORT | 2 | 12.04% | 0.569 | -55.14% | 0.0564 |
| KORT | 4 | 12.48% | 0.587 | -56.72% | 0.0716 |
| KOBT | 1 | 11.52% | 0.540 | -54.31% | 0.0192 |
| KOBT | 2 | 12.28% | 0.581 | -55.27% | 0.0239 |
| KOBT | 4 | 12.86% | 0.604 | -57.08% | 0.0335 |

All nine strategies produced fully invested, nonnegative weights and passed the next-month execution smoke check. The results are materially more diversified than the unconstrained RO2F portfolio, but their roughly 54%–57% drawdowns are still large. KORT's maximum asset weight reaches 100% in some months; eta=4 is more concentrated and has higher turnover. These are first-run diagnostics, not table-level replications; benchmark rows and vintage differences still need to be checked. Focused mathematical suite: 33 passed; the dedicated workflow also passed the five-window RO2F smoke tests, all nine timing Algo smoke tests, and the 10/20/50 bps cost sensitivity step (run 46224713641).

No production registration is proposed. Strict focused tests, formatting, and code quality are still being rerun after the latest estimator and timing-rule additions.

## Files

- Primary paper: `ssrn-2819254.pdf`
- Core mathematics: `research/sandbox/sandbox_strategy_kan_wang_zhou_2022.py`
- Algo wrapper: `research/sandbox/kan_wang_zhou_2022_algo.py`
- French decile builder: `data/pull_french_mom_deciles.py`
- Cache registration: `data/ensure_cache.py`
- Focused tests: `tests/test_kan_wang_zhou_2022_sandbox.py`
- Workflow: `.github/workflows/test-kan-wang-zhou-2022.yml`

## Return-pipeline audit (completed for current 10-decile panel)

Initial source inspection confirms:
- French momentum decile returns are supplied in percent and divided by 100 once.
- French RF is independently converted from percent to decimals and subtracted once to form the excess-return estimation panel.
- The optimizer estimates on excess returns; the fully-invested risky weights are applied to the following month's **total** decile returns, then RF is subtracted once only for excess-return performance statistics.
- The wrapper overrides `run()` and directly uses `apply_next_period_weights`; it does not call the base runner, so there is no hidden second runner shift in this path.
- The weights are unconstrained. A sum of weights equal to one does not constrain gross exposure or short exposure, so it is not sufficient evidence that leverage is modest.

A turnover drift bug was found and corrected during this audit: the earlier implementation drifted prior holdings using **excess** returns. Drifted portfolio weights must use the risky assets' **total** returns; the risk-free rate is not an asset-level return for the risky holdings. The Algo wrapper now passes the total French decile returns to Eq. 60 turnover, and a regression test verifies that using excess returns gives a different result when RF is nonzero. Consequently, the earlier reported Eq. 60 turnover values and transaction-cost sensitivity outputs are superseded and must be regenerated. This correction affects turnover/cost calculations, not the gross portfolio return stream.

**Leverage diagnosis completed (run `46221528238`, 18/18 tests passed).** The extreme return path is not explained by a percent-conversion or execution-lag bug in the inspected pipeline. The risky-only optimizer itself is highly levered and short: mean gross leverage is 8.25x–11.71x across the five windows, with maxima from 12.75x to 36.15x. For h=120, average long exposure is 6.35x and average short exposure is 5.35x; the largest absolute single-decile weight reaches 8.08x. The long and short exposures differ by one because net investment remains one. These exposures explain why annualized CAGR can be 24%–35% while drawdowns are 68%–98%; they are not comparable to unlevered long-only TAA returns.

Updated Eq.  60 turnover after switching the drift calculation to total asset returns is 1.9897, 1.5447, 1.3652, 1.2263, and 1.2215 for h=120 through h=600. The h=120 value is within about 1.3% of the secondary transcription's paper target 2.0157. Monthly CER and Sharpe are also close to the reported h=120 row (0.00914 vs 0.0098; 0.2446 vs 0.2521), supporting the formula/data pipeline but not proving exact replication because the current French vintage differs from the original.

Transaction-cost sensitivity (monthly CER / monthly Sharpe) on the h=120 baseline: 10 bps = 0.00717 / 0.2258; 20 bps = 0.00517 / 0.2069; 50 bps = -0.00093 / 0.1495. For h=240: 10 bps = 0.00955 / 0.2493; 20 bps = 0.00796 / 0.2344; 50 bps = 0.00310 / 0.1897. At 50 bps the h=120 strategy's monthly CER turns negative. This is a material implementation-cost warning for a portfolio with very high turnover and leverage.

The corrected turnover figures supersede the earlier values in this document.

## Next

- Validate the LW2004, LW2017, and MacKinlay–Pastor modes against the paper's Tables 1–5 and appendix, including conditioning, optimizer convergence, and turnover/cost sensitivity.
- Validate all nine KOVT/KORT/KOBT Algo modes on the paper's 10-momentum dataset and compare with the paper's Table 1–3 comparator rows.
- Obtain and validate the other seven empirical datasets (size/B-M 25, IVOL 10, OP-Inv 25, NM-V 16, NM-V 46, Industry 49, and Stocks 100), reconstructing each paper universe and sample window before claiming coverage.
- Reproduce the appendix's multivariate-normal, t(5), and 10-month block-bootstrap simulation designs (10,000 simulations) with seeded, repeatable tests and table-level summaries.
- Add gross/net exposure and leverage-limit controls only as clearly separate risk-control variants; never silently alter the paper-faithful baseline.
- Keep every new variant in sandbox until its table-level results and cost sensitivity are reconciled. Do not tune away the known 202609-vintage data difference or promote the family to the production registry prematurely.


## New extension: Ledoit–Wolf (2004) optimal-combining variant

Primary-paper Section 3.2 (Eqs. 33–37, 43) confirms:
- Linear covariance shrinkage: `Sigma_LW = (1-rho) Sigma_hat + rho * nu * I`, with `nu = trace(Sigma_hat)/N`.
- The paper's plug-in intensity is the ratio of the average squared Frobenius error of centered return outer products to the squared Frobenius distance from the spherical target, capped at one.
- The optimal-combining LW portfolio uses the LW covariance for its GMV and zero-investment directions, but retains the implementable combining coefficient from Section 2.3, based on the sample covariance frontier-slope statistic.

Implemented as a separate sandbox estimator and Algo modes:
- `ledoit_wolf_2004_covariance`
- `risky_only_two_fund_weights_with_covariance`
- `rolling_ro2f_weights_lw2004`
- `kwz_lw2004_q_h120` through `kwz_lw2004_q_h600`

The original sample-covariance RO2F modes remain unchanged. Three focused tests now cover shrinkage construction/positive definiteness, full investment, and causal rolling estimation. The wrapper's Eq. 60 turnover input is also corrected to total risky-asset returns; the turnover helper now explicitly names and validates that input. Commit chain: `a4650ee` (turnover helper), `19c55d9` (wrapper total-return input), `79fd9ed` (LW2004 math), `e74ff08` (LW2004 modes), `3de7b11` (tests). Focused workflow run `46222369550` is pending; do not regard the LW2004 variant as validated until it passes and its empirical results are compared with the paper's tables.

## Paper dataset design confirmed from primary PDF, Section 4

The paper uses eight monthly excess-return panels:
1. French 10 momentum portfolios: Jan 1927–Dec 2018.
2. French 25 size/book-to-market portfolios: Jan 1927–Dec 2018.
3. French 25 operating-profitability/investment portfolios: Jul 1963–Dec 2018.
4. French 49 industry portfolios: Jul 1969–Dec 2018.
5. Novy–Marx/Velikov low-turnover anomaly portfolios: eight anomaly strategies, long and short sides separately, Jul 1963–Dec 2013.
6. Novy–Marx/Velikov all anomaly portfolios: 23 strategies, long and short sides separately, Jul 1973–Dec 2013.
7. CRSP idiosyncratic-volatility deciles: 10 value-weighted portfolios, monthly rebalanced, with IVOL estimated from prior three months of daily data and NYSE breakpoints; Jan 1927–Dec 2018.
8. 100 large S&P 500 stocks: March 1957–Dec 2018, universe refreshed annually at end-February using market value and availability of prior h monthly returns; membership may fall below 100 during a year.

At the beginning of month t, portfolio weights use the previous h monthly observations (t-h through t-1), and are applied to month t. The paper's base case uses h=120 and gamma=3; h=240 appears in the online appendix. The current 10-momentum panel is only one of these eight tests. Full replication requires reconstructing the other seven panels and the CRSP daily-data panels, not simply re-running the optimizer on a different convenient proxy.


## 2026-11-29 follow-up audit (all work directly on main)

- Located the active KWZ work on `main` of `maulinb/taa-strategy-library-public`. The MacKinlay–Pastor coefficient correction is commit `fef925c2680d319d369ef07edf1135e0649946a3`; the KORT/KOBT timing layer and focused workflow were already present on main.
- Confirmed prior focused Actions run `46224713641` completed successfully: French 10-momentum panel build, mathematical tests (33 passed), five RO2F windows, all nine KOVT/KORT/KOBT modes, and 10/20/50 bps cost sensitivity. Each timing mode produced 984 OOS months. This is a successful smoke/structural validation, not a full eight-dataset/table replication.
- Code audit found the MP optimal-combining coefficient was applied with an extra division by risk aversion. `optimal_combining_coefficient` already returns `c_tilde / gamma`; the MP weight builder now applies that value once. Regression coverage independently reconstructs the MP GMV and zero-investment directions at gamma=3 and 6. Commits on main: `c6951864dec1ceebf6b1ab2c983969d37a38a889` (fix), `30b28da43aef3b1fe57107a4922bf25e9217ac47` (test).
- Hardened the KORT rolling conditional-moment and KOBT rolling Carhart-beta estimators to reject non-chronological indexes, preventing row-order windows from being mistaken for time-ordered windows. Added regression coverage. Commits on main: `2ab740166c6ac52be010ca1c53e6d6973f571f10` (guard), `b2a48c9b1bd59db44ad9fa8db57b148b18b09b21` (test).
- Re-validation on main: focused Actions run `46226219016` completed successfully on head `662e9f37b74b6b4561550f159533c9cb72d0541d` (all steps green). This includes primary-paper extraction, French 10-momentum panel build, mathematical tests including MP gamma=3/6 coefficient reconstruction and unsorted-index rejection, five RO2F windows, all nine KOVT/KORT/KOBT modes, 10/20/50 bps transaction-cost checks, and final performance diagnostics. On the French momentum panel, timing results were: KOVT eta 1/2/4 CAGR 10.42/10.59/10.67%, Sharpe 0.478/0.496/0.506, MaxDD -53.87/-53.82/-54.10%; KORT eta 1/2/4 CAGR 11.56/12.04/12.48%, Sharpe 0.545/0.569/0.587, MaxDD -54.02/-55.14/-56.72%; KOBT eta 1/2/4 CAGR 11.52/12.28/12.86%, Sharpe 0.540/0.581/0.604, MaxDD -54.31/-55.27/-57.08%. These are 984 OOS months but are single-panel smoke results, not eight-panel paper replication. KWZ h=120 results on the same panel: sample-covariance RO2F CAGR 31.75%, Sharpe 0.85, MaxDD -68.24%; LW2004 RO2F CAGR 28.57%, Sharpe 0.92, MaxDD -53.50%; LW2017 RO2F CAGR 32.46%, Sharpe 0.89, MaxDD -62.08%; corrected MP CAGR 12.80%, Sharpe 0.59, MaxDD -53.13%. The very large returns/drawdowns reflect leveraged long-short weights and are not directly comparable to long-only ETF performance. CER/SR and turnover diagnostics were printed, and cost-sensitivity checks passed structurally. Remaining before claiming paper replication: reconcile these results to the paper's reported tables (including metric definitions, RF handling, sample dates and leverage); obtain/build the other seven datasets; then compare the full eight-panel results and document exact vs approximate replication. Latest progress-log commit is `d6acad9516c48ea6c1ce443682fb3114d8285947`. No new branches were created; all work is on main.
