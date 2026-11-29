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
- `research/sandbox/kan_wang_zhou_2022_algo.py` provides an `Algo` wrapper with the paper's five window lengths and (gamma=3). It truncates the current French panel to January 1927–December 2018.
- Important vintage limitation: the current French Data Library reconstructs its history from the current CRSP files. Its return-construction methodology changed after 2024 (CIZ replaced FIZ), so this is not the exact historical data vintage used by the paper. Do not describe a current-vintage result as a numerical reproduction of the original tables.

## Validation

**Latest focused workflow: passed.** The French source build succeeded with 1,197 monthly observations (January 1927–September 2026), ten columns, and zero sentinel cells. The source identifies its vintage as the 202609 CRSP database.

- 15/15 mathematical tests passed, including Eq. 23's incomplete-beta adjustment, the GMV limit, full-investment identity, sample-size restrictions, causal trailing window, one-month execution lag, and Eq. 60 drift-adjusted turnover.
- The Algo wrapper passed for all five paper windows. Every OOS weight vector summed to one within 1e-8, and each signal was applied to the following month.
- OOS results on the 202609-vintage French data, Jan 1927–Dec 2018:

| Window | OOS months | Monthly CER | Monthly Sharpe | Eq. 60 turnover | CAGR | MaxDD |
|---:|---:|---:|---:|---:|---:|---:|
| 120 | 984 | 0.00914 | 0.2446 | 1.9941 | 31.75% | -68.24% |
| 240 | 864 | 0.01113 | 0.2641 | 1.5496 | 35.37% | -75.98% |
| 360 | 744 | 0.00751 | 0.2330 | 1.3715 | 30.19% | -93.48% |
| 480 | 624 | 0.00469 | 0.2121 | 1.2328 | 27.30% | -95.22% |
| 600 | 504 | 0.00359 | 0.2046 | 1.2387 | 23.81% | -97.51% |

For the paper's 10-momentum-portfolio, T=120, gamma=3, zero-cost baseline, the reported KWZ row targets are monthly CER 0.0098, monthly Sharpe 0.2521, and Eq. 60 turnover 2.0157. These values are transcribed from the paper's Tables 1–3 in an [independent reproducibility notebook](https://rstudio-pubs-static.s3.amazonaws.com/989323_3776e6dc46024c6bad3f49c0740eee44.html); treat that page as a secondary table transcription, not as the implementation source. Our corresponding results (0.00914, 0.2446, 1.9941) are within approximately 6.7%, 3.0%, and 1.1%, respectively. The current 202609 CRSP vintage differs from the original paper vintage, so this is a close validation, not an exact historical-vintage replication.

The strategy is an unconstrained, risky-only mean-variance allocation and can use substantial shorting/leverage. The very large drawdowns above make clear that it is **not** a low-drawdown tactical-allocation strategy in its current form. No production registration is proposed.

This validates the implementable rule, source-data builder, and Algo integration on the 10 momentum-decile sample. It does **not** reproduce all eight empirical datasets, simulation designs, or transaction-cost sensitivity tables. Full-paper replication remains outstanding; no full-CI promotion gate is being claimed.

## Files

- Primary paper: `ssrn-2819254.pdf`
- Core mathematics: `research/sandbox/sandbox_strategy_kan_wang_zhou_2022.py`
- Algo wrapper: `research/sandbox/kan_wang_zhou_2022_algo.py`
- French decile builder: `data/pull_french_mom_deciles.py`
- Cache registration: `data/ensure_cache.py`
- Focused tests: `tests/test_kan_wang_zhou_2022_sandbox.py`
- Workflow: `.github/workflows/test-kan-wang-zhou-2022.yml`

## Return-pipeline audit (in progress)

Initial source inspection confirms:
- French momentum decile returns are supplied in percent and divided by 100 once.
- French RF is independently converted from percent to decimals and subtracted once to form the excess-return estimation panel.
- The optimizer estimates on excess returns; the fully-invested risky weights are applied to the following month's **total** decile returns, then RF is subtracted once only for excess-return performance statistics.
- The wrapper overrides `run()` and directly uses `apply_next_period_weights`; it does not call the base runner, so there is no hidden second runner shift in this path.
- The weights are unconstrained. A sum of weights equal to one does not constrain gross exposure or short exposure, so it is not sufficient evidence that leverage is modest.

A turnover drift bug was found and corrected during this audit: the earlier implementation drifted prior holdings using **excess** returns. Drifted portfolio weights must use the risky assets' **total** returns; the risk-free rate is not an asset-level return for the risky holdings. The Algo wrapper now passes the total French decile returns to Eq. 60 turnover, and a regression test verifies that using excess returns gives a different result when RF is nonzero. Consequently, the earlier reported Eq. 60 turnover values and transaction-cost sensitivity outputs are superseded and must be regenerated. This correction affects turnover/cost calculations, not the gross portfolio return stream.

The focused workflow now prints mean/median/maximum gross leverage, mean long and short exposure, and maximum absolute constituent weight for each of the five estimation windows. These diagnostics are intended to determine whether the large CAGR and drawdowns are a genuine consequence of the paper's unconstrained risky-only portfolio rather than a units/timing error. Awaiting the new workflow run before drawing that conclusion.

## Next

- Record CAGR, volatility, Sharpe, and drawdown for all five windows and compare the matching 10-momentum-portfolio results with the paper's table.
- Verify the paper's turnover and transaction-cost convention, then add the stated 10/20/50 bps sensitivity without changing the gross strategy rule.
- After the 10-portfolio baseline is reconciled, expand the same implementation to the remaining paper datasets and the stated MVN, t(5), and block-bootstrap simulation designs.
- Keep the strategy in sandbox until the paper-period comparison and cost conventions are reconciled; do not tune away data-vintage differences.
