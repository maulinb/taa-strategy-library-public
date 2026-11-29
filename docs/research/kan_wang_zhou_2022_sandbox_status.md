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

- 14/14 mathematical tests passed, including the adjusted incomplete-beta estimator, GMV limit, full-investment identity, sample-size restrictions, causal trailing window, and one-month execution lag.
- The Algo wrapper passed for all five paper windows. Out-of-sample periods/counts were: h=120, Jan 1937–Dec 2018 (984 months); h=240, Jan 1947–Dec 2018 (864); h=360, Jan 1957–Dec 2018 (744); h=480, Jan 1967–Dec 2018 (624); h=600, Jan 1977–Dec 2018 (504).
- Every out-of-sample weight vector summed to one within 1e-8, and each signal was applied to the following month.
- Diagnostic gross turnover (sum of absolute weight changes) declined from 1.1858 at h=120 to 0.3504 at h=600. This is a diagnostic convention, not yet asserted to match the paper's reported turnover convention.

This validates the implementation mechanics, source-data builder, and Algo integration. It does **not** reproduce all eight empirical datasets, simulation designs, or the paper's CER/Sharpe/transaction-cost tables. The 202609 CRSP data vintage differs from the original paper vintage. Performance metrics and table-level comparison remain the next validation step. No production registration or full-CI promotion is being claimed.

## Files

- Primary paper: `ssrn-2819254.pdf`
- Core mathematics: `research/sandbox/sandbox_strategy_kan_wang_zhou_2022.py`
- Algo wrapper: `research/sandbox/kan_wang_zhou_2022_algo.py`
- French decile builder: `data/pull_french_mom_deciles.py`
- Cache registration: `data/ensure_cache.py`
- Focused tests: `tests/test_kan_wang_zhou_2022_sandbox.py`
- Workflow: `.github/workflows/test-kan-wang-zhou-2022.yml`

## Next

- Record CAGR, volatility, Sharpe, and drawdown for all five windows and compare the matching 10-momentum-portfolio results with the paper's table.
- Verify the paper's turnover and transaction-cost convention, then add the stated 10/20/50 bps sensitivity without changing the gross strategy rule.
- After the 10-portfolio baseline is reconciled, expand the same implementation to the remaining paper datasets and the stated MVN, t(5), and block-bootstrap simulation designs.
- Keep the strategy in sandbox until the paper-period comparison and cost conventions are reconciled; do not tune away data-vintage differences.
