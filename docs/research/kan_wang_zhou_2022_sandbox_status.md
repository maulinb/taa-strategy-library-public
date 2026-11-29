# Kan, Wang & Zhou (2022) — risky-only optimal combining sandbox

Paper: Raymond Kan, Xiaolu Wang & Guofu Zhou, “Optimal Portfolio Choice with Estimation Risk: No Risk-Free Asset Case,” *Management Science* 68(3), 2047–2068. DOI: 10.1287/mnsc.2021.3989.

Status: **core portfolio construction implemented; full paper replication incomplete**.

## Implemented

The paper's risky-only two-fund structure is implemented:

\[
\hat w_{RO2F}=\hat w_g+\hat c\hat w_z,\quad
\hat w_g=\frac{\hat\Sigma^{-1}\mathbf 1}{\mathbf 1'\hat\Sigma^{-1}\mathbf 1},\quad
\hat w_z=\hat\Sigma^{-1}(\hat\mu-\hat\mu_g\mathbf 1).
\]

The finite-sample coefficient is:

\[
\hat c=\kappa_2 h_2(\hat\psi_a^2),\quad
\kappa_2=\frac{(T-N)(T-N-3)}{\gamma T(T-2)},\quad
h_2(x)=\frac{x}{x+(N-1)/T}.
\]

The module includes the coefficient, risky-only weights, rolling trailing-window construction, and a next-period return application helper. It never adds a risk-free asset or silently rescales the final risky weights.

## Remaining paper-faithfulness gap

The adjusted statistic \(\hat\psi_a^2\) is an explicit input, not estimated by this module. Do **not** pass the unadjusted plug-in statistic \(\hat\psi^2\) and call it the paper's procedure. The current repository tree and searchable Library do not contain the primary article PDF. The official 71-page Internet Appendix is available, but its extracted equations do not expose the main-text definition of \(\hat\psi_a^2\). The recently uploaded Library PDF titled Asset_allocation_can_technical_analysis_add_value.pdf is Zhou, Zhu & Qiang (2012), a different paper.

## Validation scope

Focused unit tests cover the published coefficient expression, GMV limiting case, full-investment and zero-budget identities, sample-size restrictions, rolling-window causality, and next-period execution. These are mathematical unit tests, not a replication of the paper's empirical tables.

## Paper design to reproduce next

The official Internet Appendix identifies the main empirical calibration as 10 monthly momentum portfolios, January 1927–December 2018, baseline gamma=3, and estimation windows of 120, 240, 360, 480, and 600 months. It compares MVN, multivariate t(5), and empirical block bootstrap (10-month expected block length), and reports CER, Sharpe, turnover, and net-of-cost performance at 10/20/50 bps. The original return panel and adjusted-statistic construction are still required before claiming numerical replication.

## Files

- research/sandbox/sandbox_strategy_kan_wang_zhou_2022.py
- tests/test_kan_wang_zhou_2022_sandbox.py
- docs/research/kan_wang_zhou_2022_sandbox_status.md
- Audit: research/hunts/kan_wang_zhou_2022_no_rf_asset_audit_20261128.md
