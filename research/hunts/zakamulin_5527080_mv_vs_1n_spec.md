# SSRN 5527080 — Mean-Variance Strikes Back: Reassessing the Superiority of 1/N Diversification

## Paper and scope

Javier Giner and Valeriy Zakamulin, SSRN 5527080. This paper revisits the DeMiguel–Garlappi–Uppal 1/N benchmark using a bias-adjusted, out-of-sample-optimal mean–variance portfolio and a sample-scaled 1/N allocation.

This is a direct portfolio-allocation strategy paper. The current implementation covers the paper's primary U.S. 18-dataset OOS experiment. The international country-universe and market-concentration extensions are tracked separately below and are not claimed as complete.

## Exact rolling OOS design

- Monthly value-weighted total returns and French RF.
- Common estimation sample begins July 1963.
- Baseline rolling estimation window: 120 months, July 1963–June 1973.
- OOS period: July 1973–May 2025.
- Window-length sensitivity: 40, 50, 60, 90, and 120 months, all evaluated over the same OOS dates.
- The decision at month-end t uses only the preceding T completed monthly observations and is applied to month t+1.
- Transaction costs default to zero; the paper's baseline is frictionless.
- The residual wealth share is invested in/borrowed at the monthly risk-free rate. Risky weights are not clipped or normalized to long-only.

## Mean–variance allocation

For each rolling sample, let N be the number of risky portfolios, T the sample length, mu-hat the sample mean of excess returns, and Sigma-hat the unbiased sample covariance matrix.

The sample squared maximum Sharpe ratio is:

[
hat\theta^2 = \hat\mu^\top \hat\Sigma^{-1}\hat\mu.
]

The Kan–Zhou bias-adjusted estimator used by the paper is:

[
\hat\theta_a^2 =
\frac{(T-N-2)\hat\theta^2-N}{T}
+
\frac{2(\hat\theta^2)^{N/2}(1+\hat\theta^2)^{-(T-2)/2}}
{T\,B_{\hat\theta^2/(1+\hat\theta^2)}(N/2,(T-N)/2)},
]

where B_x is the unregularized incomplete beta function.

The paper's OOS-optimal mean–variance weights are:

[
\hat w_{MV} =
\frac{c_3}{\gamma}
\frac{\hat\theta_a^2}{\hat\theta_a^2+N/T}
\hat\Sigma^{-1}\hat\mu,
\qquad
c_3=\frac{(T-N-1)(T-N-4)}{T(T-2)}.
]

The code evaluates the incomplete beta through SciPy's regularized incomplete beta multiplied by the complete beta. It solves the covariance system directly; it does not silently add ridge regularization or use a pseudoinverse if the covariance is singular.

## Sample-scaled 1/N benchmark

The benchmark preserves equal relative weights across risky assets but estimates total risky exposure from the same training sample:

[
\hat w_{1/N} =
\frac{1}{\gamma}
\frac{\mathbf 1^\top\hat\mu}
{\mathbf 1^\top\hat\Sigma\mathbf 1}
\mathbf 1.
]

The residual weight (1-\mathbf 1^\top\hat w_{1/N}) is held in the risk-free asset. This is not the unscaled, fully invested 1/N rule and not an oracle benchmark with known population parameters.

## U.S. 18-dataset universe

The data builder uses the French monthly value-weighted total-return files. The 18 datasets are:

1. Size × book-to-market (25 portfolios)
2. Size × accruals (25)
3. Size × market beta (25)
4. Size × investment (25)
5. Size × net share issues (25)
6. Size × operating profitability (25)
7. Size × short-term reversal (25)
8. Size × momentum (25)
9. Size × long-term reversal (25)
10. Size × residual variance (25)
11. Size × variance (25)
12. Operating profitability × investment (25)
13. Book-to-market × operating profitability (25)
14. Book-to-market × investment (25)
15. 30 industry portfolios
16. Size × book-to-market × investment (32)
17. Size × book-to-market × operating profitability (32)
18. Size × operating profitability × investment (32)

The five panels already used by the Softmax-Sharpe replication are reused from its shared cache builder; the additional 13 panels have a separate data builder. The data are sliced to July 1963–May 2025 and must be complete; missing portfolio returns are not forward-filled or imputed.

## Global inference

The paper's cross-dataset null is tested using a synchronous multivariate stationary bootstrap:
- the MV and 1/N OOS excess-return series from all datasets are stacked into one matrix;
- the same stationary-bootstrap time indices are applied to every column, preserving serial dependence and cross-dataset dependence;
- the test statistic is the median dataset-level Sharpe difference;
- the bootstrap distribution is recentered by subtracting the observed median difference;
- the one-sided p-value follows the paper's recentered median test;
- expected block length defaults to M^(1/3), with sensitivity checks at 5–20 months to be added.

The implementation now includes the paper's one-sided Jobson–Korkie/Memmel paired Sharpe-difference test for H_A: SR_MV > SR_1/N, using monthly Sharpe ratios and paired excess-return correlation. A two-sided p-value is also retained as a diagnostic. It is reported alongside, not substituted for, the synchronous stationary-bootstrap global test. The parametric test assumes iid bivariate-normal returns; the global bootstrap is the paper's robustness test for dependence and cross-dataset structure.

## Implementation

- Core algorithm and OOS runner: `research/sandbox/zakamulin_mv_vs_1n.py`
- Additional French data builder: `data/pull_french_5527080_monthly.py`
- Cache registration: `data/ensure_cache.py`
- Focused tests: `tests/test_zakamulin_mv_vs_1n.py`
- Workflow: `.github/workflows/zakamulin-5527080.yml`

## First U.S. replication results — 2026-11-30

Workflow [46558427318](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46558427318) completed successfully: all 18 French panels built/loaded, focused tests passed, all five rolling windows ran, and 5,000-replication synchronous stationary bootstraps were produced.

### Baseline T=120 months

| Statistic | Replication | Paper |
|---|---:|---:|
| Median MV Sharpe | 0.733 | 0.733 |
| Median sample-scaled 1/N Sharpe | 0.322 | 0.322 |
| Median of dataset-level Sharpe differences | 0.409 | 0.426 |
| MV wins | 17/18 | 17/18 |
| Global one-sided stationary-bootstrap p-value | 0.0056 | 0.001 |

The 1/N Sharpe ratios match the paper to 0.001 in 17/18 datasets; the only material row-level exception is Size × Net Share Issues (replication 0.241 versus paper 0.299). MV Sharpe ratios are also close in 17/18 datasets, generally within 0.04; the same Net Share Issues row is the largest discrepancy (1.010 versus 1.095). The industry-portfolio dataset is the sole 1/N win, as in the paper.

### Estimation-window sensitivity

| T (months) | Median MV SR: replication / paper | Median 1/N SR: replication / paper | Median difference: replication / paper | Global p: replication / paper |
|---:|---:|---:|---:|---:|
| 40 | 0.332 / 0.258 | 0.210 / 0.210 | 0.136 / 0.075 | 0.1408 / 0.18 |
| 50 | 0.441 / 0.367 | 0.309 / 0.276 | 0.136 / 0.115 | 0.1722 / 0.08 |
| 60 | 0.463 / 0.476 | 0.246 / 0.255 | 0.208 / 0.200 | 0.0910 / 0.02 |
| 90 | 0.601 / 0.602 | 0.259 / 0.256 | 0.335 / 0.334 | 0.0096 / 0.01 |
| 120 | 0.733 / 0.733 | 0.322 / 0.322 | 0.409 / 0.426 | 0.0056 / 0.001 |

The 60-, 90-, and 120-month median Sharpe levels closely reproduce the paper; the 90-month global p-value is almost exact. The 40- and 50-month MV medians and the global p-values at 40–60 months remain discrepant and require a focused estimator/bootstrap convention audit. Do not tune the model to these table values.

The current code includes the paper's one-sided Jobson–Korkie/Memmel test for the alternative that MV Sharpe exceeds 1/N Sharpe; the final dataset-level run reports 12/18 significant at 5%, matching the paper. A 5–20 month expected-block-length sensitivity was also run for T=120: p-values range from 0.0030 to 0.0060 (block length 9 gives 0.0050), so the global p-value gap versus the paper's 0.001 is not explained by the block-length choice.

## Updated remaining scope — 2026-12-01

The following U.S. inference work is now implemented in the runner:

1. The 5–20 month expected-block-length sensitivity is generated for the T=120 baseline and written to `zakamulin_5527080_block_sensitivity.csv`. The primary T^(1/3) block-length result remains unchanged.
2. Dataset-level one-sided Jobson–Korkie/Memmel paired Sharpe tests are reported alongside the paper's synchronous stationary-bootstrap global test. The current U.S. replication reports 12/18 significant at 5%, matching the paper.
3. The 49-industry HHI extension is implemented using firm counts multiplied by average firm size, not industry portfolio weights. The main runner calculates high/low concentration conditional Sharpe results and a synchronous bootstrap. The latest main-branch workflow must be rerun to publish the full HHI and block-sensitivity artifacts; earlier artifacts predate the expanded output set.

The remaining research queue is:

1. **International extension:** reconstruct the 20 developed-country market portfolios and the Asia-Pacific, Europe, and Americas regional universes from the exact French international country-market return file. Match the paper's sample dates, country inclusion, currency/return convention, and regional membership before running the same OOS estimators and bootstrap.
2. **Short-window estimator audit:** investigate the remaining 40- and 50-month discrepancies, especially the 40-month MV median and global p-values at 40–60 months. Do not tune to the published table; test only documented estimator and numerical conventions.
3. **Net Share Issues row audit:** reconcile the 1/N and MV Sharpe differences for this dataset against the source panel, portfolio column order, and paper table extraction.
4. **Concentration extension sign-off:** inspect the 49-industry HHI conditional results and bootstrap artifacts after the fresh workflow. This is an exploratory extension, not part of the paper's primary U.S. replication.

No production promotion until the international extension, unresolved short-window/Net Share Issues checks, and independent review are complete. The paper's baseline remains gross of transaction costs (zero costs by default).
