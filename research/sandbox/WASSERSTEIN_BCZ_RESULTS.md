# Blanchet–Chen–Zhou Wasserstein DRO — first historical results

**Run:** [GitHub Actions backtest #46496468846](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46496468846)  
**Artifact:** `wassdro-bcz-backtest-results`  
**Data:** Yahoo Finance adjusted closes, eight ETFs, 5,260 daily rows, 2006-01-03 through 2026-11-30.  
**Evaluation window:** 2016-05-31 through 2026-11-30 (2,641 daily observations).  
**Execution:** Month-end decisions, next-trading-day holding (library Convention A).  
**Costs:** No commissions, spread, slippage, financing, or tax costs.

## Performance

| Variant | CAGR | Annual vol | Sharpe | Max drawdown |
|---|---:|---:|---:|---:|
| SPY buy-and-hold | 14.47% | 17.89% | 0.809 | -33.72% |
| BCZ classical, 10% annual target | 9.16% | 11.70% | 0.783 | -23.95% |
| Monthly equal-weight 8 ETFs | 7.71% | 10.37% | 0.744 | -20.43% |
| **BCZ RWPI, 95% confidence, 10% target** | **5.34%** | **6.97%** | **0.766** | **-18.87%** |
| BCZ fixed delta 0.0004, 2% floor | 4.69% | 5.83% | 0.804 | -15.11% |
| BCZ fixed delta 0.0001, 2% floor | 4.11% | 5.71% | 0.719 | -15.14% |
| BCZ delta 0, 2% floor | 3.50% | 5.67% | 0.617 | -15.21% |

## Interpretation

- The calibrated RWPI strategy reduced maximum drawdown by 14.85 percentage points versus SPY buy-and-hold, but surrendered 9.13 percentage points of annualized return.
- It also had a lower CAGR than the monthly equal-weight ETF benchmark (5.34% versus 7.71%), while its maximum drawdown was modestly smaller (-18.87% versus -20.43%).
- Against the classical 10% target-return control, RWPI reduced volatility and drawdown, but also reduced CAGR (5.34% versus 9.16%).
- The fixed-delta 0.0004 variant had the highest Sharpe among the tested BCZ variants (0.804), but only 4.69% CAGR.

## Calibration diagnostics

For the 10% target / 95% RWPI variant:
- 112 successful monthly calibrations out of 129 candidate rebalance dates.
- 17 monthly target-return problems were infeasible; the strategy retained its prior feasible weights on those dates.
- Median estimated Wasserstein radius: 0.0001098 (monthly-return units).
- Radius range: 0.0000826 to 0.0002310.
- Median robust expected-return floor `alpha_bar`: -0.001381 (monthly-return units).

The 10% classical target control also had 112 feasible rebalance dates and 17 infeasible target windows.

## Important limitations

This is a practical eight-ETF TAA adaptation, not a direct reproduction of the paper's 100-stock S&P 500 experiment. The long-only constraint is an added library constraint. RWPI uses a plug-in asymptotic calibration with Newey–West HAC covariance for monthly dependence; it is not a finite-sample guarantee. The fixed-delta modes are sensitivity controls, not paper-calibrated variants.

The initial backtest used Yahoo Finance adjusted prices and the canonical `taa_common.metrics.perf_stats` implementation. The downloadable workflow artifact contains the validation and per-month calibration CSVs.
