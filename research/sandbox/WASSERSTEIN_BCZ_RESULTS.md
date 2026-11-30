# Blanchet–Chen–Zhou Wasserstein DRO — historical results

**Latest run:** [GitHub Actions backtest #46498575449](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46498575449)  
**Artifact:** `wassdro-bcz-backtest-results`  
**Data:** Yahoo Finance adjusted closes, eight ETFs, 5,260 daily rows, 2006-01-03 through 2026-11-30.  
**Evaluation window:** 2016-05-31 through 2026-11-30 (2,641 daily observations).  
**Execution:** Month-end decisions, next-trading-day holding (library Convention A).  
**Costs:** No commissions, spread, slippage, financing, or tax costs.

## Main comparison

| Variant | CAGR | Annual vol | Sharpe | Max drawdown |
|---|---:|---:|---:|---:|
| SPY buy-and-hold | **14.47%** | 17.89% | 0.809 | -33.72% |
| BCZ classical, 10% annual target | 9.16% | 11.70% | 0.783 | -23.95% |
| Monthly equal-weight 8 ETFs | 7.71% | 10.37% | 0.744 | -20.43% |
| **BCZ RWPI, 95% confidence, 10% target** | **5.34%** | 6.97% | 0.766 | **-18.87%** |
| BCZ fixed delta 0.0004, 2% floor | 4.69% | 5.83% | 0.804 | -15.11% |
| BCZ fixed delta 0.0001, 2% floor | 4.11% | 5.71% | 0.719 | -15.14% |
| BCZ delta 0, 2% floor | 3.50% | 5.67% | 0.617 | -15.21% |

The fixed-delta modes use a 2% annual expected-return floor, unlike the calibrated 10% target modes. Treat them as sensitivity diagnostics, not like-for-like comparisons with the 10% target variants.

## RWPI sensitivity

All rows below use the same 2016-05-31 to 2026-11-30 evaluation window. A variant remains in cash until its first feasible allocation if its longer/shorter lookback or higher target delays its first decision.

| RWPI variant | CAGR | Annual vol | Sharpe | MaxDD | Feasible / failed windows |
|---|---:|---:|---:|---:|---:|
| 90% confidence, 10% target, 120m | **5.79%** | 7.32% | **0.791** | -20.13% | 112 / 17 |
| 95% confidence, 10% target, 120m | 5.34% | 6.97% | 0.766 | -18.87% | 112 / 17 |
| 99% confidence, 10% target, 120m | 4.88% | 6.62% | 0.738 | **-17.12%** | 112 / 17 |
| 95% confidence, 8% target, 120m | 5.11% | 6.61% | 0.774 | -17.31% | 127 / 2 |
| 95% confidence, 12% target, 120m | 4.61% | 6.71% | 0.687 | -18.91% | 95 / 34 |
| 95% confidence, 10% target, 84m | 5.16% | 6.97% | 0.740 | **-17.12%** | 162 / 3 |
| 95% confidence, 10% target, 60m | 5.08% | 6.94% | 0.731 | -17.31% | 184 / 5 |

The 90% confidence setting has the highest CAGR among calibrated variants, while the 99% setting and shorter lookbacks reduce drawdown at the cost of return. Lowering the target to 8% improves feasibility (127 of 129 windows) and gives a better drawdown than the 10%/95% setting, but slightly lower CAGR. Raising the target to 12% reduces feasibility and did not improve CAGR.

## Interpretation

- The calibrated 95% RWPI strategy reduced maximum drawdown by 14.85 percentage points versus SPY buy-and-hold, but surrendered 9.13 percentage points of annualized return.
- It also had a lower CAGR than monthly equal-weight ETFs (5.34% versus 7.71%), while its maximum drawdown was modestly smaller (-18.87% versus -20.43%).
- Against the classical 10% target-return control, RWPI reduced volatility and drawdown, but also reduced CAGR (5.34% versus 9.16%).
- The 90% confidence RWPI setting is the most aggressive calibrated variant tested: 5.79% CAGR, 0.791 Sharpe, and -20.13% MaxDD.
- The 99% confidence variant delivered the lowest drawdown among RWPI variants (-17.12%) but only 4.88% CAGR.

## Calibration diagnostics

For the 10% target / 95% RWPI variant:
- 112 successful monthly calibrations out of 129 candidate rebalance dates.
- 17 monthly target-return problems were infeasible; the strategy retained its prior feasible weights on those dates.
- Median estimated Wasserstein radius: 0.0001098 (monthly-return units).
- Radius range: 0.0000826 to 0.0002310.
- Median robust expected-return floor `alpha_bar`: -0.001381 (monthly-return units).

The 10% classical target control also had 112 feasible rebalance dates and 17 infeasible target windows. The 8% RWPI variant had 2 infeasible windows; the 12% variant had 34.

## Important limitations

This is a practical eight-ETF TAA adaptation, not a direct reproduction of the paper's 100-stock S&P 500 experiment. The long-only constraint is an added library constraint. RWPI uses a plug-in asymptotic calibration with Newey–West HAC covariance for monthly dependence; it is not a finite-sample guarantee. The fixed-delta modes are sensitivity controls, not paper-calibrated variants.

The backtest uses Yahoo Finance adjusted prices and the canonical `taa_common.metrics.perf_stats` implementation. The downloadable workflow artifact contains the price panel, validation CSV, and per-month calibration CSV.
