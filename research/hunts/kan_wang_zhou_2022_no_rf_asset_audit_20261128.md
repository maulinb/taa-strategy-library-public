# Kan, Wang & Zhou (2022) — distinct-paper implementation audit

Date: 2026-11-28

Paper: Raymond Kan, Xiaolu Wang & Guofu Zhou, “Optimal Portfolio Choice with Estimation Risk: No Risk-Free Asset Case,” Management Science 68(3), 2047–2068. DOI: 10.1287/mnsc.2021.3989.

## Decision: distinct paper; core sandbox implementation committed, full replication still incomplete

The current repository has strategy_robustmarkowitz.py (Victoria-Feser, 2000). That method changes the mean/covariance estimators using robust reweighted-MVE and then solves a long-only Markowitz problem. It is not this paper.

The Liu–Tang–Zhou (2019) sandbox contains a kan_zhou_estimation_risk_weights helper. It is a small scalar-shrinkage comparison method, not the Kan–Wang–Zhou (2022) risky-only optimal-combining rule or its adjusted coefficient.

A path audit of main on 2026-11-28 found no dedicated Kan–Wang–Zhou 2022 strategy, spec, tests, workflow, or paper PDF.

## Paper's distinct contribution

The paper studies mean-variance allocation when the investor can hold risky assets only (no risk-free asset). Its risky-only two-fund portfolio is

\[
\hat w_{RO2F}=\hat w_g+\hat c\,\hat w_z,
\]

where

\[
\hat w_g=\frac{\hat\Sigma^{-1}\mathbf 1}{\mathbf 1'\hat\Sigma^{-1}\mathbf 1},
\quad
\hat\mu_g=\hat w_g'\hat\mu,
\quad
\hat\sigma_g^2=\frac{1}{\mathbf 1'\hat\Sigma^{-1}\mathbf 1},
\]

and

\[
\hat w_z=\hat\Sigma^{-1}(\hat\mu-\hat\mu_g\mathbf 1),
\quad \mathbf 1'\hat w_z=0.
\]

The expected-out-of-sample-utility-optimal coefficient is given in the later full-text derivation as

\[
\hat c=\kappa_2 h_2(\hat\psi_a^2),\quad
\kappa_2=\frac{(T-N)(T-N-3)}{\gamma T(T-2)},\quad
h_2(x)=\frac{x}{x+(N-1)/T}.
\]

Here T is the estimation sample size, N is the risky-asset count, and gamma is risk aversion. The exact finite-sample adjustment defining psi_a squared and its admissible sample-size conditions must be transcribed from the primary article before coding. Do not substitute the unadjusted plug-in statistic or the unrelated 2019 sandbox formula.

## Verified from the official Internet Appendix

The publisher's official 71-page Internet Appendix is accessible:
https://pubsonline.informs.org/doi/suppl/10.1287/mnsc.2021.3989/suppl_file/mnsc.2021.3989.sm1.pdf

It documents eight monthly excess-return datasets: Momentum (N=10), Size-B/M (N=25), IVOL (N=10 and N=25), OP-Inv (N=16), NM-V (LT) (N=46), NM-V (All) (N=49), Industry (N=49), and Stocks (N=100).

The main calibration uses 10 momentum portfolios from January 1927 through December 2018. Estimation windows include 120, 240, 360, 480, and 600 months; baseline risk aversion is gamma=3. The appendix compares multivariate normal, multivariate t(5), and empirical block-bootstrap distributions (10-month expected block length), and reports CER, Sharpe, turnover, and net-of-cost results at 10, 20, and 50 bps.

The appendix also provides Bayes–Stein comparator equations (IA.1–IA.8). That comparator is not a substitute for the headline risky-only optimal-combining rule.

## Data and implementation gap

The primary article PDF is not present in the current main tree or in the user's searchable Library results. The publisher page exposes the Internet Appendix, but the article PDF link redirects to an access-denied page in the available retrieval path. The full article text is needed to transcribe the exact finite-sample adjustment, sample-size restrictions, and empirical construction without guessing.

The repository has a monthly 7-ETF return panel used by strategy_robustmarkowitz.py. It can support a clearly labeled method-transplant smoke test after the exact formula is implemented, but it is not one of the paper's eight empirical datasets and cannot validate the published results.

## Implementation progress (2026-11-28)

Committed to main:
- research/sandbox/sandbox_strategy_kan_wang_zhou_2022.py — risky-only GMV plus zero-investment portfolio construction and the paper's kappa_2 h_2(psi_a^2) coefficient.
- tests/test_kan_wang_zhou_2022_sandbox.py — focused mathematical, sample-size, causality, and execution-lag tests.
- docs/research/kan_wang_zhou_2022_sandbox_status.md — implementation status and known gap.
- .github/workflows/test-kan-wang-zhou-2022.yml — focused workflow.

The implementation deliberately takes psi_a^2 as an explicit input. It does not substitute the ordinary plug-in psi-hat^2, because the exact finite-sample adjustment is not available in the primary article text currently indexed in the Library or repository. The full strategy and empirical replication therefore remain incomplete. The workflow was queued at the time of this log update.

## Remaining implementation plan

1. Obtain the primary article's exact definition of psi_a^2 and implement its finite-sample adjustment.
2. Add the paper's specified portfolio variants (including shrinkage covariance and MacKinlay–Pastor single-factor covariance) only after formula-level extraction.
3. Reproduce the paper's 10 momentum portfolio design and published CER/Sharpe/turnover tables before any ETF transplant.
4. Keep the strategy in research sandbox until the paper-table comparison is complete.

## Sources

- Publisher article: https://pubsonline.informs.org/doi/10.1287/mnsc.2021.3989
- Official Internet Appendix: https://pubsonline.informs.org/doi/suppl/10.1287/mnsc.2021.3989/suppl_file/mnsc.2021.3989.sm1.pdf
- Author publication page: https://guofuzhou.github.io/zpublications.html
