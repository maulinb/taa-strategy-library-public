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

The primary working-paper PDF is present in the repository root as `ssrn-2819254.pdf`; the publisher's official 71-page Internet Appendix is also publicly accessible. The exact finite-sample adjusted estimator of \\(\\psi^2\\) has now been transcribed and implemented, including its incomplete-beta term and sample-size restrictions.

The French Data Library builder now supplies the paper's 10 monthly momentum deciles and the existing French FF3 cache supplies monthly RF. The current source vintage is 202609 CRSP, not the original vintage used in the article. This is a meaningful input-data limitation for exact table replication, not a reason to substitute an ETF proxy.

## Implementation progress (2026-11-29)

Committed to main:
- `research/sandbox/sandbox_strategy_kan_wang_zhou_2022.py` — risky-only GMV plus zero-investment portfolio, exact adjusted \\(\\psi_a^2\\), optimal coefficient, next-month application, and paper Eq. (60) drift-adjusted turnover.
- `research/sandbox/kan_wang_zhou_2022_algo.py` — Algo wrapper using French 10 momentum deciles and RF; five estimation windows 120–600 months.
- `data/pull_french_mom_deciles.py` and `data/ensure_cache.py` — French monthly momentum decile cache.
- `tests/test_kan_wang_zhou_2022_sandbox.py` — mathematical, causality, full-investment, and execution-lag tests.
- `.github/workflows/test-kan-wang-zhou-2022.yml` — focused data build, tests, Algo smoke test, and performance diagnostics.
- `docs/research/kan_wang_zhou_2022_sandbox_status.md` — current status and validation log.

The focused workflow has validated the data builder, 14+ mathematical tests, and five-window out-of-sample construction. The Algo smoke test subsequently caught an integration error: `AlgoResult.turnover` is a read-only property. The strategy now stores the paper-specific diagnostic as `paper_turnover` and derives `mean_turnover` from that field. The rerun is pending; do not call the integration fully green until it passes.

## Remaining implementation plan

1. Finish the focused workflow rerun, then record the monthly CER, Sharpe, and Eq. (60) turnover results for the five windows.
2. Compare h=240, \\(\\gamma=3\\), Momentum against the paper's Table IA.4 CER baseline (reported as 0.0110 for the headline \\(\\hat w_{q,t}\\) row). Keep the realized rolling OOS statistic clearly distinguished from the paper's expected-utility/table statistic.
3. Implement the paper's additional covariance variants: Ledoit–Wolf 2004, Ledoit–Wolf 2017, and MacKinlay–Pastor single-factor structure, after extracting each estimator's exact formula and timing.
4. Extend to the remaining seven empirical datasets and simulation designs only after the momentum baseline is reconciled.
5. Keep all methods in sandbox until table-level validation is satisfactory; do not register them in production yet.

## Sources

- Publisher article: https://pubsonline.informs.org/doi/10.1287/mnsc.2021.3989
- Official Internet Appendix: https://pubsonline.informs.org/doi/suppl/10.1287/mnsc.2021.3989/suppl_file/mnsc.2021.3989.sm1.pdf
- Author publication page: https://guofuzhou.github.io/zpublications.html
