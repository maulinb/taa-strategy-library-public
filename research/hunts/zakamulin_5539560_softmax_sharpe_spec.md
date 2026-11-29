# Zakamulin (2025) — Softmax Sharpe Allocation (SSRN 5539560)

Source: docs/literature/zakamulin/zakamulin_ssrn_5539560.pdf (27 pages).

## Paper rule

The KL-regularized objective is to maximize weighted individual Sharpe ratios less (1/theta) times the KL divergence from a prior portfolio. Its closed-form solution is:

w_i = w0_i * exp(theta * SR_i) / sum_j(w0_j * exp(theta * SR_j)).

The empirical specification uses an equal-weight prior, annualized individual Sharpe ratios, a 120-month rolling estimation window, monthly re-estimation/rebalancing, and theta=25. The initial estimation window is July 1963-June 1973; the common OOS period is July 1973-December 2024. Theta is calibrated separately over January 1931-June 1963 using datasets 1-6.

## Twelve French value-weighted datasets

1. Size (10 portfolios), July 1926 start.
2. Book-to-market (10), July 1926.
3. Size x book-to-market (25), July 1926.
4. Size x short-term reversal (25), February 1926.
5. Size x long-term reversal (25), January 1931.
6. Dividend-to-price (10), July 1927.
7. Earnings-to-price (10), July 1951.
8. Cashflow-to-price (10), July 1951.
9. Net share issues (10), July 1963.
10. Variance (10), July 1963.
11. Book-to-market x operating profitability (25), July 1963.
12. Book-to-market x investment (25), July 1963.

The paper also uses the 90-day U.S. Treasury bill rate as risk-free rate and the French market return as market proxy. OOS ends December 2024.

## Implementation boundary

The sandbox module implements the allocation math and causal rolling weight construction on one dataset at a time. Inputs are monthly decimal excess returns. Weights at t use information through t and apply to t+1; do not shift a second time if the backtest engine already applies one execution lag. A complete 120-month history is required; missing data are not imputed.

The module uses sample standard deviation (ddof=1) for rolling Sharpe. Confirm the exact convention and data vintage during final source-to-code parity review.

## Status

- Full text reviewed: yes.
- Allocator and decision-weight builder added: yes.
- Focused tests authored: yes; execution pending for the latest theta-calibration revision.
- Full 12-dataset French monthly data pipeline: implemented in `data/pull_french_softmax_monthly.py`; validation/backtest workflow is queued.
- Paper OOS table reproduction: implemented for all 12 datasets; latest empirical results pending the workflow artifact.
- The dedicated Jan 1931-Jun 1963 theta calibration on datasets 1-6 is now implemented with the paper's 120-month rolling window and a theta grid including 25.
- The full July 1973-Dec 2024 theta sensitivity across all 12 datasets is also implemented to reproduce Figure 1's average Sharpe/turnover curves.
- Costs: report turnover and a separate cost sensitivity; do not silently deduct costs absent a clearly specified baseline cost assumption.
- Production registry: unchanged.

This is a cross-sectional allocator within each French characteristic-sorted universe, not a single-asset SPY timing rule. Report all 12 datasets separately and summarize across datasets exactly as the paper does; do not pool the universes.


## Data cache plan (added 2026-11-28)

The exact 12 monthly value-weighted French portfolio panels are built by `data/pull_french_softmax_monthly.py`; the coverage matrix is `research/hunts/zakamulin_5539560_data_coverage_manifest.md`. Existing exact outputs are reused if readable and dimensionally valid. Daily French panels are deliberately not aggregated as substitutes because daily-formed and monthly-formed portfolios differ in formation/reconstitution timing. Existing 6-portfolio size/BM is also not a substitute for the paper's 25-portfolio size/BM universe. Existing FF3/FF5 monthly factor caches supply the RF series, subject to unit/date/vintage parity checks.

A focused parser test and a separate data-builder workflow were added. Current local ignored-cache coverage cannot be inferred from GitHub's tracked tree; the workflow reports the actual cache reuse/download decisions and uploads the resulting panels as an artifact. No full repository CI is required for this data step.

## Theta calibration and Figure 1 replication — 2026-11-29

The backtest runner now distinguishes two separate paper procedures:

1. **Parameter calibration:** January 1931-June 1963, datasets 1-6 only, 120-month rolling estimation, grid theta = 1, 10, 20, 25, 30, 40, ..., 110. The paper selects theta=25 as a Sharpe/turnover trade-off, not as the maximum-Sharpe point.
2. **Figure 1 sensitivity:** July 1973-December 2024, all 12 datasets, same rolling 120-month window and theta grid; reports average/median Sharpe and average one-way turnover.

Both paths use only prior 120-month observations and apply decisions to the following month. The calibration runner truncates its input panel at its evaluation end date, so it does not even calculate post-June-1963 decisions during calibration. The workflow artifact now includes the two calibration CSVs and two OOS sensitivity CSVs.

### Risk-free source discrepancy to retain in the audit

The paper's data section calls the U.S. risk-free series a 90-day nominal Treasury-bill rate and says it comes from the Kenneth French library. The runner currently uses the `RF` column of the French FF3 monthly factor file, which is the standard one-month Treasury-bill return. These are not the same maturity. The paper's wording and named source are therefore not fully consistent with the readily available French FF3 field. Do not silently label the FF3 RF as a 90-day return. Keep it identified as the one-month French RF in results; compare a FRED/CRSP 3-month alternative separately if the exact 90-day series can be sourced for the full calibration period.

### Global superiority inference — 2026-11-29

The runner now also implements the paper's synchronous multivariate stationary-bootstrap test for the median cross-dataset Sharpe difference between Softmax and each of the seven benchmarks. The resampling unit is a month, and the same circular stationary-bootstrap indices are applied simultaneously to all 12 datasets and all eight strategy return series, preserving contemporaneous cross-sectional dependence. The statistic is the median of the 12 annualized Sharpe differences; bootstrap statistics are recentered by subtracting the observed statistic, and the one-sided p-value is the fraction of recentered statistics at least as large as the observed value, following the paper's stated procedure.

The paper does not publish the bootstrap replicate count or a numeric block length. The implementation makes the choices explicit: 5,000 primary replicates, mean block length round(T^(1/3)) (9 months for the 618-month OOS panel), fixed seed 5,539,560; sensitivity runs use mean block lengths 6, 9, and 12 with 1,000 replicates each. These are reproducibility assumptions, not claimed paper-specified settings. Compare the seven resulting p-values with Table 2 (0.01, 0.09, 0.15, 0.04, 0.01, 0.63, 0.00) after the full workflow passes.
