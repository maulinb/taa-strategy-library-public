# Blanchet–Chen–Zhou Wasserstein DRO — historical results

**Latest run:** [GitHub Actions backtest #46504045049](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46504045049)  
**Artifact:** `wassdro-bcz-backtest-results`  
**Data:** Yahoo Finance adjusted closes, eight portfolio ETFs plus BIL cash proxy; 5,260 daily rows, 2006-01-03 through 2026-11-30.  
**Evaluation window:** 2016-05-31 through 2026-11-30 (2,641 daily observations).  
**Execution:** Month-end portfolio decisions, next-trading-day holding (library Convention A). Trend overlays use the previous day's SPY/SMA signal.  
**Costs:** Gross results exclude costs. Estimated net results subtract 5, 10, or 20 bp per dollar of one-way turnover. This is a linear approximation, not a broker-level spread/market-impact simulation.

## Main results — gross

| Variant | CAGR | Annual vol | Sharpe | Max drawdown |
|---|---:|---:|---:|---:|
| SPY buy-and-hold | **14.47%** | 17.89% | 0.809 | -33.72% |
| BCZ classical, 10% annual target | 9.16% | 11.70% | 0.783 | -23.95% |
| **BCZ RWPI top-4, 6-month momentum** | **10.97%** | 11.50% | 0.953 | -19.71% |
| BCZ RWPI top-4, 6-month momentum + 250d SMA/BIL | 10.20% | 9.56% | **1.068** | **-14.46%** |
| Monthly equal-weight 8 ETFs | 7.71% | 10.37% | 0.744 | -20.43% |
| BCZ RWPI, 95% confidence, 10% target | 5.33% | 6.97% | 0.766 | -18.87% |

The 6-month top-four mode is a hybrid extension: it ranks the eight ETF candidates by trailing six-month return, selects the top four, then uses the BCZ RWPI allocator on those assets. The SMA/BIL overlay holds BIL when the prior day's SPY close is below its 250-day moving average. Neither momentum selection nor the trend gate is part of the original BCZ theorem.

## Cost sensitivity for the strongest variants

| Variant | Gross CAGR | 5 bp net | 10 bp net | 20 bp net | Gross MaxDD | 10 bp net MaxDD | 20 bp net MaxDD |
|---|---:|---:|---:|---:|---:|---:|---:|
| Top-4 6m RWPI, no gate | 10.97% | 10.81% | **10.66%** | 10.35% | -19.71% | -19.85% | -20.00% |
| Top-4 6m RWPI + 250d SMA/BIL | 10.20% | 9.77% | **9.34%** | 8.48% | -14.46% | -14.96% | -15.48% |
| Top-4 9m RWPI, no gate | 9.30% | 9.17% | 9.04% | 8.78% | -21.13% | -21.18% | -21.23% |
| Top-4 12m RWPI, no gate | 8.50% | 8.40% | 8.30% | 8.10% | -21.88% | -21.92% | -21.97% |
| Top-4 3m RWPI, no gate | 6.92% | 6.73% | 6.53% | 6.13% | -20.69% | -20.98% | -21.28% |

The top-4 six-month variant remains strong at 20 bp estimated one-way costs. The 250-day trend gate trades more frequently (about 7.87x annual one-way turnover), so its cost drag is larger; even at 20 bp, estimated net CAGR is 8.48% with net MaxDD -15.48%.

## Momentum-universe sensitivity

All modes use a 120-month estimation window, 10% annual target, 95% RWPI confidence, and the same evaluation period.

| Momentum selection | CAGR gross | CAGR at 10 bp | Sharpe | MaxDD gross | Feasible / failed windows |
|---|---:|---:|---:|---:|---:|
| Top-4, 3 months | 6.92% | 6.53% | 0.627 | -20.69% | 99 / 30 |
| **Top-4, 6 months** | **10.97%** | **10.66%** | **0.953** | **-19.71%** | 102 / 27 |
| Top-4, 9 months | 9.30% | 9.04% | 0.786 | -21.13% | 103 / 26 |
| Top-4, 12 months | 8.50% | 8.30% | 0.721 | -21.88% | 106 / 23 |
| Top-3, 12 months | 9.28% | 9.07% | 0.696 | -22.59% | 91 / 38 |
| Top-5, 12 months | 7.87% | 7.71% | 0.713 | -21.89% | 110 / 19 |

The six-month setting is the strongest tested lookback, with nine months also producing a solid result. Three months underperformed. This is a parameter sweep on the same historical period, so the six-month result is a candidate for further validation, not an unbiased out-of-sample claim.

## Trend-gate sensitivity

For the top-4 six-month mode, the SMA overlays were:

| Gate | Gross CAGR | 10 bp net CAGR | Sharpe | Gross MaxDD | 10 bp net MaxDD |
|---|---:|---:|---:|---:|---:|
| 100-day SMA/BIL | 8.89% | 7.75% | 0.991 | -14.79% | -17.56% |
| 150-day SMA/BIL | 9.25% | 8.30% | 0.999 | -17.03% | -19.18% |
| 200-day SMA/BIL | 9.93% | 9.15% | 1.057 | -15.58% | -15.92% |
| **250-day SMA/BIL** | **10.20%** | **9.34%** | **1.068** | **-14.46%** | **-14.96%** |

The 250-day gate is the best tested compromise for the six-month top-four hybrid: it gives up some CAGR versus the ungated strategy but cuts maximum drawdown by about five percentage points.

## Paper-faithful RWPI sensitivity

These modes retain the full eight-ETF universe and do not use momentum selection or the SMA gate.

| RWPI variant | CAGR | Annual vol | Sharpe | MaxDD | Feasible / failed windows |
|---|---:|---:|---:|---:|---:|
| 90% confidence, 10% target, 120m | 5.78% | 7.32% | 0.790 | -20.13% | 112 / 17 |
| 95% confidence, 10% target, 120m | 5.33% | 6.97% | 0.766 | -18.87% | 112 / 17 |
| 99% confidence, 10% target, 120m | 4.88% | 6.62% | 0.738 | -17.12% | 112 / 17 |
| 95% confidence, 8% target, 120m | 5.11% | 6.61% | 0.773 | -17.31% | 127 / 2 |
| 95% confidence, 12% target, 120m | 4.60% | 6.71% | 0.686 | -18.91% | 95 / 34 |
| 95% confidence, 10% target, 84m | 5.15% | 6.97% | 0.739 | -17.12% | 162 / 3 |
| 95% confidence, 10% target, 60m | 5.07% | 6.94% | 0.731 | -17.31% | 184 / 5 |

## Asset-selection diagnostics

Across the 129 top-four six-month momentum rebalance windows, the selection counts were:
- SPY: 102
- GLD: 81
- EEM: 71
- EFA: 71
- DBC: 64
- VNQ: 57
- TLT: 37
- IEF: 33

Each window selects four assets. These counts describe selection frequency, not average portfolio weight.

## Calibration diagnostics

For the full-universe 10% target / 95% RWPI variant:
- 112 successful monthly calibrations out of 129 candidate rebalance dates.
- 17 monthly target-return problems were infeasible; the strategy retained its prior feasible weights on those dates.
- Median estimated Wasserstein radius: approximately 0.000110 (monthly-return units).
- Radius range: approximately 0.000083 to 0.000231.
- Median robust expected-return floor `alpha_bar`: approximately -0.00138 (monthly-return units).

For the top-four six-month momentum mode, 102 of 129 calibration windows were feasible; 27 were infeasible and carried forward the prior feasible weights.

## Interpretation and promotion status

- The standalone paper-style full-universe RWPI allocator is a defensive allocation (5.33% CAGR, -18.87% MaxDD), not a high-CAGR standalone strategy.
- The top-four six-month momentum + RWPI hybrid is the strongest growth variant found so far: 10.66% estimated net CAGR at 10 bp costs, with -19.85% net MaxDD.
- Adding the 250-day SPY/BIL gate produces the better drawdown compromise: 9.34% estimated net CAGR and -14.96% net MaxDD at 10 bp costs; 8.48% estimated net CAGR at 20 bp costs.
- These results are historical parameter exploration on the same period, not an untouched holdout. Do not promote based on this alone. Next validation should use a genuinely untouched period/universe, benchmark against existing momentum strategies, and validate turnover costs against realistic execution.

## Important limitations

This is a practical eight-ETF TAA adaptation, not a direct reproduction of the paper's 100-stock S&P 500 experiment. The long-only constraint is an added library constraint. RWPI uses a plug-in asymptotic calibration with Newey–West HAC covariance for monthly dependence; it is not a finite-sample guarantee. Momentum selection and SMA/BIL gates are additional library research extensions, not part of the BCZ theorem.

The backtest uses Yahoo Finance adjusted prices and the canonical `taa_common.metrics.perf_stats` implementation. The downloadable workflow artifact contains the adjusted price panel, validation CSV, and per-month calibration CSV.
