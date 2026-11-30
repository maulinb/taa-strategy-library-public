# Blanchet–Chen–Zhou Wasserstein DRO — historical results

**Latest run:** [GitHub Actions backtest #46501039155](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46501039155)  
**Artifact:** `wassdro-bcz-backtest-results`  
**Data:** Yahoo Finance adjusted closes, eight portfolio ETFs plus BIL cash proxy; 5,260 daily rows, 2006-01-03 through 2026-11-30.  
**Evaluation window:** 2016-05-31 through 2026-11-30 (2,641 daily observations).  
**Execution:** Month-end portfolio decisions, next-trading-day holding (library Convention A). Trend overlays use the previous day's SPY/SMA signal.  
**Costs:** Gross results exclude costs. A separate 10 bp per one-way dollar-turnover estimate is also reported; it is a linear approximation, not a full spread/market-impact model.

## Main comparison — gross

| Variant | CAGR | Annual vol | Sharpe | Max drawdown |
|---|---:|---:|---:|---:|
| SPY buy-and-hold | **14.46%** | 17.89% | 0.809 | -33.72% |
| BCZ classical, 10% annual target | 9.16% | 11.70% | 0.783 | -23.95% |
| Monthly equal-weight 8 ETFs | 7.71% | 10.37% | 0.744 | -20.43% |
| BCZ RWPI, 95% confidence, 10% target | 5.34% | 6.97% | 0.766 | -18.87% |
| BCZ fixed delta 0.0004, 2% floor | 4.69% | 5.83% | 0.805 | -15.11% |
| BCZ fixed delta 0.0001, 2% floor | 4.11% | 5.71% | 0.719 | -15.14% |
| BCZ delta 0, 2% floor | 3.50% | 5.67% | 0.617 | -15.21% |

The fixed-delta modes use a 2% annual expected-return floor, unlike the calibrated 10% target modes. Treat them as sensitivity diagnostics, not like-for-like comparisons with the 10% target variants.

## RWPI sensitivity — gross

All rows use the same 2016-05-31 to 2026-11-30 evaluation window. A variant remains in cash until its first feasible allocation if its target or lookback delays its first decision.

| RWPI variant | CAGR | Annual vol | Sharpe | MaxDD | Feasible / failed windows |
|---|---:|---:|---:|---:|---:|
| 90% confidence, 10% target, 120m | **5.79%** | 7.32% | **0.791** | -20.13% | 112 / 17 |
| 95% confidence, 10% target, 120m | 5.34% | 6.97% | 0.766 | -18.87% | 112 / 17 |
| 99% confidence, 10% target, 120m | 4.89% | 6.62% | 0.738 | **-17.12%** | 112 / 17 |
| 95% confidence, 8% target, 120m | 5.12% | 6.61% | 0.774 | -17.31% | 127 / 2 |
| 95% confidence, 12% target, 120m | 4.61% | 6.71% | 0.687 | -18.91% | 95 / 34 |
| 95% confidence, 10% target, 84m | 5.16% | 6.97% | 0.740 | **-17.12%** | 162 / 3 |
| 95% confidence, 10% target, 60m | 5.08% | 6.94% | 0.731 | -17.31% | 184 / 5 |

## Trend-gated variants — gross and 10 bp cost estimate

The gate holds BIL when the prior day's SPY close is below its SMA. The base portfolio weights are otherwise used. This is a practical risk overlay, not part of the BCZ theorem.

| Variant | Gross CAGR | 10 bp net CAGR | Gross MaxDD | 10 bp net MaxDD | Annual one-way turnover |
|---|---:|---:|---:|---:|---:|
| Classical 10% target + 250d SMA/BIL | **7.14%** | **6.48%** | -15.33% | -17.03% | 6.18x |
| Classical 10% target + 200d SMA/BIL | 6.99% | 6.39% | -14.61% | -16.28% | 5.67x |
| Classical 10% target + 100d SMA/BIL | 6.75% | 5.78% | -17.64% | -18.78% | 9.08x |
| RWPI 90% + 150d SMA/BIL | 5.61% | 4.90% | -8.73% | -10.82% | 6.74x |
| RWPI 95% + 150d SMA/BIL | 5.30% | 4.59% | **-8.47%** | **-10.64%** | 6.74x |
| RWPI 95% + 100d SMA/BIL | 5.29% | 4.38% | -9.04% | -11.62% | 8.63x |
| RWPI 95% + 200d SMA/BIL | 5.17% | 4.63% | -10.11% | -12.08% | 5.21x |

The 250-day classical target overlay is the strongest return-oriented trend-gated variant tested. The 95% RWPI plus 150-day gate is the most defensive: its gross MaxDD was -8.47%, estimated 10 bp net MaxDD -10.64%, at the cost of a 4.59% estimated net CAGR. Trend overlays raise annual turnover substantially, so the cost-adjusted numbers matter.

## Calibration diagnostics

For the 10% target / 95% RWPI variant:
- 112 successful monthly calibrations out of 129 candidate rebalance dates.
- 17 monthly target-return problems were infeasible; the strategy retained its prior feasible weights on those dates.
- Median estimated Wasserstein radius: approximately 0.000110 (monthly-return units).
- Radius range: approximately 0.000083 to 0.000231.
- Median robust expected-return floor `alpha_bar`: approximately -0.00138 (monthly-return units).

The 10% classical target control also had 112 feasible rebalance dates and 17 infeasible target windows. The 8% RWPI variant had 2 infeasible windows; the 12% variant had 34.

## Interpretation and promotion status

- The standalone calibrated 95% RWPI allocator did not beat SPY or the equal-weight ETF benchmark on CAGR. Its value is lower volatility and drawdown, not higher raw return.
- The 10% classical target control with a 250-day trend gate reached 6.48% estimated net CAGR and -17.03% net MaxDD. It is not the calibrated robust allocator, but it is a useful adjacent baseline.
- The 95% RWPI allocator with a 150-day trend gate reached 4.59% estimated net CAGR and -10.64% net MaxDD. This looks more like a defensive sleeve than a standalone growth strategy.
- None of these should be promoted solely from this in-sample-style historical comparison. Next validation should include a truly untouched holdout, cost assumptions validated against actual turnover/spreads, and comparison with the library's existing trend/momentum strategies.

## Important limitations

This is a practical eight-ETF TAA adaptation, not a direct reproduction of the paper's 100-stock S&P 500 experiment. The long-only constraint is an added library constraint. RWPI uses a plug-in asymptotic calibration with Newey–West HAC covariance for monthly dependence; it is not a finite-sample guarantee. Fixed-delta modes are sensitivity controls, not paper-calibrated variants.

The backtest uses Yahoo Finance adjusted prices and the canonical `taa_common.metrics.perf_stats` implementation. The downloadable workflow artifact contains the adjusted price panel, validation CSV, and per-month calibration CSV.
