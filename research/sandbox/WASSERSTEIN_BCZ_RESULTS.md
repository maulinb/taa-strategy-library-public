# Blanchet–Chen–Zhou Wasserstein DRO — historical results

**Latest backtest:** [GitHub Actions run #46522406023](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46522406023)  
**Artifact:** [Download backtest data and diagnostics](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46522406023/artifacts/15426873298)  
**Data:** Yahoo Finance adjusted closes; eight portfolio ETFs plus BIL cash proxy; 2006-01-03 through 2026-11-30.  
**Evaluation window:** 2016-05-31 through 2026-11-30 (2,641 daily observations).  
**Execution:** Month-end portfolio decisions, next-trading-day holding (library Convention A). Trend overlays use the previous day's SPY/SMA signal.  
**Transaction costs:** Excluded by default. All reported CAGR, volatility, Sharpe, and drawdown results are gross of transaction costs. No cost deduction is applied to strategy returns. Optional cost/turnover analysis is a separate diagnostic only and is not used in the headline results.

## Main results — gross

| Variant | CAGR | Annual vol | Sharpe | Max drawdown |
|---|---:|---:|---:|---:|
| SPY buy-and-hold | **14.48%** | 17.89% | 0.809 | -33.72% |
| BCZ classical, 10% annual target, full universe | 9.16% | 11.70% | 0.783 | -23.95% |
| **BCZ RWPI top-4, 6-month momentum** | **10.97%** | 11.50% | 0.954 | -19.71% |
| BCZ RWPI top-4, 6-month momentum + 250d SMA/BIL | 10.21% | 9.56% | **1.069** | **-14.46%** |
| Monthly equal-weight 8 ETFs | 7.72% | 10.37% | 0.744 | -20.43% |
| BCZ RWPI, 95% confidence, full 8-ETF universe | 5.34% | 6.97% | 0.766 | -18.87% |

The six-month top-four mode is a hybrid extension: it ranks the eight ETF candidates by trailing six-month return, selects the top four, then uses the BCZ RWPI allocator on those assets. The SMA/BIL overlay holds BIL when the prior day's SPY close is below its 250-day moving average. Neither momentum selection nor the trend gate is part of the original BCZ theorem.

## Matched top-four controls — 6-month momentum

All three portfolios use the same top-four 6-month momentum selection, 120-month estimation history, and common evaluation window.

| Allocation method | Gross CAGR | Sharpe | Gross MaxDD |
|---|---:|---:|---:|
| Equal-weight top four | 10.43% | 0.840 | -21.94% |
| Classical min-variance, 10% target | 10.94% | 0.813 | -21.67% |
| **BCZ RWPI 95%** | **10.97%** | **0.954** | **-19.71%** |

The top-four momentum selection drives much of the CAGR. Compared with equal-weight top four, RWPI adds about 0.54 percentage points of gross CAGR and improves MaxDD by about 2.2 percentage points. Compared with the matched classical min-variance optimizer, RWPI has nearly identical gross CAGR while improving MaxDD by about 2 percentage points and Sharpe from 0.813 to 0.954.

## Momentum lookback sensitivity

All rows use a 120-month estimation window, top-four selection, 10% annual target, 95% RWPI confidence, and the same evaluation period.

| Momentum lookback | Gross CAGR | Sharpe | Gross MaxDD |
|---|---:|---:|---:|
| 3 months | 6.93% | 0.627 | -20.69% |
| **6 months** | **10.97%** | **0.954** | **-19.71%** |
| 9 months | 9.31% | 0.786 | -21.13% |
| 12 months | 8.51% | 0.722 | -21.88% |

The six-month setting is the strongest tested lookback, with nine months also producing a solid result. This is a parameter sweep on the same historical period, so six months is a candidate for further validation, not an unbiased out-of-sample claim.

## Trend-gate sensitivity — top-four six-month RWPI

| Gate | Gross CAGR | Sharpe | Gross MaxDD | Annual one-way turnover (diagnostic) |
|---|---:|---:|---:|---:|
| 100-day SMA/BIL | 8.89% | 0.991 | -14.79% | 10.51x |
| 150-day SMA/BIL | 9.25% | 0.999 | -17.03% | 8.81x |
| 200-day SMA/BIL | 9.93% | 1.057 | -15.58% | 7.29x |
| **250-day SMA/BIL** | **10.21%** | **1.069** | **-14.46%** | 8.38x |

The 250-day gate is the strongest tested growth/defense compromise for the six-month top-four hybrid. It gives up about 0.76 percentage points of gross CAGR versus the ungated RWPI top-four while improving MaxDD from -19.71% to -14.46%.

## Temporal stability diagnostic (not untouched OOS)

The completed validation run also reports split-period metrics. These splits are descriptive diagnostics, not an untouched holdout: the strategy family and parameters were explored on the full sample.

| Period | Strategy | CAGR | Sharpe | MaxDD |
|---|---|---:|---:|---:|
| 2016-05 to 2020-12 | SPY buy-and-hold | 15.71% | 0.821 | -33.72% |
| 2016-05 to 2020-12 | Top-4 momentum + BCZ RWPI | 10.02% | 0.988 | -19.34% |
| 2016-05 to 2020-12 | Top-4 + BCZ RWPI + SMA250/BIL | 9.16% | 1.124 | -8.68% |
| 2021-01 to 2026-11 | SPY buy-and-hold | 13.81% | 0.819 | -24.50% |
| 2021-01 to 2026-11 | Top-4 momentum + BCZ RWPI | 11.78% | 0.946 | -19.71% |
| 2021-01 to 2026-11 | Top-4 + BCZ RWPI + SMA250/BIL | 11.10% | 1.054 | -14.46% |

## Paper-style full-universe RWPI sensitivity

These modes retain the full eight-ETF universe and do not use momentum selection or the SMA gate.

| RWPI variant | CAGR | Annual vol | Sharpe | MaxDD | Feasible / failed windows |
|---|---:|---:|---:|---:|---:|
| 90% confidence, 10% target, 120m | 5.79% | 7.32% | 0.791 | -20.13% | 112 / 17 |
| 95% confidence, 10% target, 120m | 5.34% | 6.97% | 0.766 | -18.87% | 112 / 17 |
| 99% confidence, 10% target, 120m | 4.89% | 6.62% | 0.738 | -17.12% | 112 / 17 |
| 95% confidence, 8% target, 120m | 5.12% | 6.61% | 0.774 | -17.31% | 127 / 2 |
| 95% confidence, 12% target, 120m | 4.61% | 6.71% | 0.687 | -18.91% | 95 / 34 |
| 95% confidence, 10% target, 84m | 5.16% | 6.97% | 0.740 | -17.12% | 162 / 3 |
| 95% confidence, 10% target, 60m | 5.08% | 6.94% | 0.731 | -17.31% | 184 / 5 |

## Asset-selection and calibration diagnostics

Across the 129 top-four six-month momentum candidate windows, selection counts were SPY 102, GLD 81, EEM 71, EFA 71, DBC 64, VNQ 57, TLT 37, and IEF 33. Each candidate window selects four assets; these are selection counts, not average portfolio weights.

For the full-universe 10% target / 95% RWPI variant, 112 of 129 monthly calibrations succeeded and 17 target-return problems were infeasible; prior feasible weights were carried forward. Median estimated Wasserstein radius was approximately 0.000110 (monthly-return units), ranging from approximately 0.000083 to 0.000231. Median robust expected-return floor `alpha_bar` was approximately -0.00138.

For the top-four six-month momentum RWPI mode, 102 of 129 calibration windows were feasible; 27 were infeasible and carried forward the prior feasible weights. The matched classical top-four control had the same 102 feasible / 27 infeasible target windows.

## Interpretation and promotion status

- The standalone paper-style full-universe RWPI allocator is defensive (5.34% gross CAGR, -18.87% MaxDD), not a high-CAGR standalone strategy.
- The top-four six-month momentum + RWPI hybrid is the strongest growth variant found in this tested family: 10.97% gross CAGR, 0.954 Sharpe, and -19.71% MaxDD.
- Adding the 250-day SPY/BIL gate produces the better drawdown compromise: 10.21% gross CAGR, 1.069 Sharpe, and -14.46% MaxDD.
- The matched controls indicate RWPI's incremental contribution is mainly improved risk-adjusted performance/drawdown versus classical min-variance, not a large CAGR increase.
- These results are historical parameter exploration on the same period, not an untouched holdout. Treat this as a research candidate; use a genuinely untouched period/universe and compare against existing momentum strategies before production promotion.

## Important limitations

This is a practical eight-ETF TAA adaptation, not a direct reproduction of the paper's 100-stock S&P 500 experiment. The long-only constraint is an added library constraint. RWPI uses a plug-in asymptotic calibration with Newey–West HAC covariance for monthly dependence; it is not a finite-sample guarantee. Momentum selection and SMA/BIL gates are additional library research extensions, not part of the BCZ theorem.

The backtest uses Yahoo Finance adjusted prices and the canonical `taa_common.metrics.perf_stats` implementation. The workflow artifact contains the adjusted price panel, validation CSV, temporal-stability CSV, and per-month calibration CSV.


## Independent sector-universe robustness check (gross)

A second validation used a separate nine-sector ETF universe (XLK, XLF, XLI, XLP, XLY, XLU, XLV, XLE, XLB), with no overlap with the original eight-ETF candidate universe. Adjusted prices were downloaded from 2002-01-02 through 2026-11-30. With a 120-month warmup, the common evaluation window is 2012-08-31 through 2026-11-30 (3,581 daily observations). This is an independent-universe robustness diagnostic, **not** a pristine untouched holdout: the strategy family and broad settings were explored in the original research process.

| Sector-universe mode | Gross CAGR | Volatility | Sharpe | MaxDD |
|---|---:|---:|---:|---:|
| SPY buy-and-hold | 14.21% | 16.75% | 0.848 | -33.72% |
| BCZ RWPI top-four, 6-month momentum | 12.77% | 16.85% | 0.758 | -36.73% |
| Equal-weight top-four, 6-month momentum | 12.64% | 16.40% | 0.771 | -30.51% |
| BCZ RWPI full sector universe | 11.78% | 14.31% | 0.823 | -31.87% |
| Classical top-four, 6-month momentum | 11.78% | 16.15% | 0.729 | -31.02% |
| Classical full sector universe | 11.10% | 14.04% | 0.791 | -31.49% |

Interpretation: the full-universe BCZ allocation again improves risk-adjusted performance versus the matched classical full-universe optimizer (Sharpe 0.823 vs 0.791) and has a modest CAGR advantage (11.78% vs 11.10%), with similar drawdown. In the top-four momentum variant, BCZ has nearly the same CAGR as classical min-variance (12.77% vs 11.78%) but does not beat equal-weight on Sharpe or drawdown, and its drawdown is worse than SPY. Therefore the top-four hybrid's benefit is not robustly demonstrated on this separate sector universe. The more defensible general conclusion is that BCZ is a useful risk-aware allocator whose advantage depends on the universe and construction; the original eight-ETF top-four result should remain a research candidate, not a production claim.

**Latest run:** [GitHub Actions run #46527722375](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46527722375). **Artifact:** [Download prices, validation tables, and calibration diagnostics](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46527722375/artifacts/15430353473).
