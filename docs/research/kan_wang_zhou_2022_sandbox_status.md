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

The focused workflow:
1. Builds the French decile panel and checks its exact ten-column schema and January 1927 start.
2. Tests the adjusted incomplete-beta estimator against Eq. 23, the plug-in (hatpsi^2), coefficient scaling, GMV limit, fully invested weights, sample-size restrictions, rolling causality, and next-month execution.
3. Smoke-tests the Algo wrapper across all five paper windows and checks that weights sum to one and execution is lagged.

A successful focused run validates the implementation mechanics and data pipeline; it does not reproduce all eight empirical datasets, simulation designs, or the paper's CER/Sharpe/turnover tables. That broader replication remains outstanding. No full CI promotion gate is being claimed.

## Files

- Primary paper: `ssrn-2819254.pdf`
- Core mathematics: `research/sandbox/sandbox_strategy_kan_wang_zhou_2022.py`
- Algo wrapper: `research/sandbox/kan_wang_zhou_2022_algo.py`
- French decile builder: `data/pull_french_mom_deciles.py`
- Cache registration: `data/ensure_cache.py`
- Focused tests: `tests/test_kan_wang_zhou_2022_sandbox.py`
- Workflow: `.github/workflows/test-kan-wang-zhou-2022.yml`

## Next

- Confirm the French decile builder succeeds in GitHub Actions and validate its first/last dates and columns.
- Inspect the focused tests and five-window Algo smoke-test results.
- Compare the 10 momentum-decile results against the paper's reported table for the same window and sample; diagnose data-vintage, covariance, RF, and CER convention differences rather than tuning the rule.
- Only after the paper's intent and key empirical results are checked, consider production registration or broader CI.
