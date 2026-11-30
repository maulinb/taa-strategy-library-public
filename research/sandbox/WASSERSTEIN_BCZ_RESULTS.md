# Blanchet–Chen–Zhou Wasserstein DRO — historical results

**Latest run:** [GitHub Actions backtest #46505783708](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46505783708)  
**Artifact:** `wassdro-bcz-backtest-results`  
**Data:** Yahoo Finance adjusted closes, eight portfolio ETFs plus BIL cash proxy; 5,260 daily rows, 2006-01-03 through 2026-11-30.  
**Evaluation window:** 2016-05-31 through 2026-11-30 (2,641 daily observations).  
**Execution:** Month-end portfolio decisions, next-trading-day holding (library Convention A). Trend overlays use the previous day's SPY/SMA signal.  
**Costs:** Gross results exclude costs. Estimated net results subtract 5, 10, or 20 bp per dollar of one-way turnover using a daily target-weight reset proxy consistent with the library's daily weight-return convention. This is not a broker-level spread/market-impact simulation; actual monthly holdings execution can differ.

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

| Allocation method | Gross CAGR | 10 bp net CAGR | 20 bp net CAGR | Sharpe | Gross MaxDD | 10 bp net MaxDD |
|---|---:|---:|---:|---:|---:|---:|
| Equal-weight top four | 10.43% | 10.12% | 9.82% | 0.840 | -21.94% | -21.98% |
| Classical min-variance, 10% target | 10.94% | 10.66% | 10.39% | 0.813 | -21.67% | -21.86% |
| **BCZ RWPI 95%** | **10.97%** | **10.60%** | **10.23%** | **0.954** | **-19.71%** | **-19.89%** |

This is the key ablation. The top-four momentum selection drives much of the CAGR. Compared with equal-weight top four, RWPI adds about 0.48 percentage points of estimated net CAGR and improves drawdown by about 2 percentage points. Compared with the matched classical min-variance optimizer, RWPI gives up only about 0.06 percentage points of net CAGR at 10 bp costs, while improving MaxDD by about 2 percentage points and Sharpe from 0.813 to 0.954.

## Momentum lookback sensitivity

All rows use a 120-month estimation window, top-four selection, 10% annual target, 95% RWPI confidence, and the same evaluation period.

| Momentum lookback | Gross CAGR | 10 bp net CAGR | 20 bp net CAGR | Sharpe | Gross MaxDD |
|---|---:|---:|---:|---:|---:|
| 3 months | 6.93% | 6.46% | 6.00% | 0.627 | -20.69% |
| **6 months** | **10.97%** | **10.60%** | **10.23%** | **0.954** | **-19.71%** |
| 9 months | 9.31% | 8.98% | 8.66% | 0.786 | -21.13% |
| 12 months | 8.51% | 8.25% | 7.98% | 0.722 | -21.88% |

The six-month setting is the strongest tested lookback, with nine months also producing a solid result. Three months underperformed. This is a parameter sweep on the same historical period, so six months is a candidate for further validation, not an unbiased out-of-sample claim.

## Trend-gate sensitivity — top-four six-month RWPI

| Gate | Gross CAGR | 10 bp net CAGR | 20 bp net CAGR | Sharpe | Gross MaxDD | 10 bp net MaxDD | Annual one-way turnover |
|---|---:|---:|---:|---:|---:|---:|---:|
| 100-day SMA/BIL | 8.89% | 7.75% | 6.62% | 0.991 | -14.79% | -17.56% | 10.51x |
| 150-day SMA/BIL | 9.25% | 8.30% | 7.34% | 0.999 | -17.03% | -19.18% | 8.81x |
| 200-day SMA/BIL | 9.93% | 9.15% | 8.36% | 1.057 | -15.58% | -15.92% | 7.29x |
| **250-day SMA/BIL** | **10.21%** | **9.30%** | **8.40%** | **1.069** | **-14.46%** | **-15.07%** | 8.38x |

The 250-day gate is the strongest tested growth/defense compromise for the six-month top-four hybrid. Versus the ungated RWPI top-four, it gives up about 1.30 percentage points of estimated net CAGR at 10 bp costs but improves net MaxDD from -19.89% to -15.07%. The gate also increases turnover materially.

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

## Asset-selection diagnostics

Across the 129 top-four six-month momentum candidate windows, the selection counts were:
- SPY: 102
- GLD: 81
- EEM: 71
- EFA: 71
- DBC: 64
- VNQ: 57
- TLT: 37
- IEF: 33

Each candidate window selects four assets. These counts describe candidate selection frequency, not average portfolio weight or necessarily executed exposure in infeasible windows.

## Calibration diagnostics

For the full-universe 10% target / 95% RWPI variant:
- 112 successful monthly calibrations out of 129 candidate rebalance dates.
- 17 monthly target-return problems were infeasible; the strategy retained its prior feasible weights on those dates.
- Median estimated Wasserstein radius: approximately 0.000110 (monthly-return units).
- Radius range: approximately 0.000083 to 0.000231.
- Median robust expected-return floor `alpha_bar`: approximately -0.00138 (monthly-return units).

For the top-four six-month momentum RWPI mode, 102 of 129 calibration windows were feasible; 27 were infeasible and carried forward the prior feasible weights. The matched classical top-four control had the same 102 feasible / 27 infeasible target windows.

## Interpretation and promotion status

- The standalone paper-style full-universe RWPI allocator is defensive (5.34% gross CAGR, -18.87% MaxDD), not a high-CAGR standalone strategy.
- The top-four six-month momentum + RWPI hybrid is the strongest growth variant found so far: 10.60% estimated net CAGR at 10 bp costs, with -19.89% net MaxDD.
- Adding the 250-day SPY/BIL gate produces the better drawdown compromise: 9.30% estimated net CAGR and -15.07% net MaxDD at 10 bp costs; 8.40% estimated net CAGR and -15.74% net MaxDD at 20 bp costs.
- The matched controls indicate RWPI's incremental contribution is mainly improved risk-adjusted performance/drawdown versus classical min-variance, not a large CAGR increase.
- These results are historical parameter exploration on the same period, not an untouched holdout. Do not promote based on this alone. Next validation should use a genuinely untouched period/universe, benchmark against existing momentum strategies, and validate execution costs under the actual monthly trading convention.

## Important limitations

This is a practical eight-ETF TAA adaptation, not a direct reproduction of the paper's 100-stock S&P 500 experiment. The long-only constraint is an added library constraint. RWPI uses a plug-in asymptotic calibration with Newey–West HAC covariance for monthly dependence; it is not a finite-sample guarantee. Momentum selection and SMA/BIL gates are additional library research extensions, not part of the BCZ theorem.

The backtest uses Yahoo Finance adjusted prices and the canonical `taa_common.metrics.perf_stats` implementation. The downloadable workflow artifact contains the adjusted price panel, validation CSV, and per-month calibration CSV.
