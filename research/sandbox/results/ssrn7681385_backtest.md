# SSRN 7681385 — Full-sample validation

**Paper:** Xuan Feng, Linghan Huang, and Zhuohang Li, “Momentum Timing and Leverage: Crash Signals, Exposure Caps, and Portfolio Performance,” SSRN 7681385, November 2026.  
**Source:** https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7681385  
**Window:** January 2005–April 2026 (256 monthly holding returns).  
**Inputs:** Kenneth French monthly MOM and market factors; Kenneth French daily market factors for realized variance; FRED VIXCLS.  
**Execution:** Formation-month information at month-end (t) sets exposure for MOM return (t+1).  
**Return basis:** Gross factor payoffs; no financing, collateral, borrowing, transaction-cost, or market-impact deduction.

## Principal comparison

| Strategy | Local mean | Paper mean | Local vol | Paper vol | Local Sharpe | Paper Sharpe | Local max DD | Paper max DD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Static MOM 1x | 2.15% | 2.04% | 15.13% | 15.1% | 0.142 | 0.135 | -57.78% | -57.8% |
| Constant 0.891x | 1.92% | 1.82% | 13.48% | 13.5% | 0.142 | 0.135 | -53.04% | -53.1% |
| DM warning, 0x | 3.63% | 3.51% | 13.76% | 13.7% | 0.264 | 0.256 | -44.99% | -45.0% |
| DM warning, 0.5x | 2.89% | 2.78% | 14.12% | 14.1% | 0.205 | 0.197 | -51.11% | -51.2% |
| 15% risk budget | 6.43% | 6.31% | 17.43% | 17.4% | 0.369 | 0.362 | -36.75% | -36.8% |
| 15% risk + DM warning | **7.67%** | **7.54%** | 16.38% | 16.4% | **0.468** | **0.460** | **-32.31%** | **-32.2%** |
| 15% risk + half DM warning | 7.05% | 6.92% | 16.66% | 16.7% | 0.423 | 0.416 | -33.47% | -33.5% |
| 15% risk + 1995 DM warning | 7.16% | 7.02% | 15.53% | 15.5% | 0.461 | 0.452 | -37.75% | -37.8% |

The local implementation is close to the paper across mean return, volatility, Sharpe, and maximum drawdown. The remaining mean/Sharpe differences are small and systematic; the current Kenneth French library reflects its later CRSP/CIZ data vintage, which can revise historical factor returns relative to the paper's downloaded snapshot.

## Additional local controls

| Strategy | Mean | Vol | Sharpe | Max DD | Mean exposure |
|---|---:|---:|---:|---:|---:|
| Static MOM 1.6x | 3.44% | 24.21% | 0.142 | -78.32% | 1.600 |
| Volatility scale, cap 1x | 2.83% | 14.04% | 0.202 | -46.59% | 0.975 |
| Volatility scale, cap 2x | 7.28% | 21.15% | 0.344 | -46.70% | 1.631 |
| DM long-only, cap 1x | 3.85% | 13.38% | 0.287 | -41.58% | 0.888 |
| DM long-only, cap 2x | 9.40% | 23.54% | 0.400 | -47.82% | 1.767 |

## Implementation audit

- Bear state is the trailing 24-month compounded total-market return below zero.
- DM forecast is expanding OLS of next-month MOM on the bear indicator, annualized realized market variance, and their interaction.
- The forecast at month (t) uses only training pairs with signal dates strictly before (t).
- VIX warning uses the current month-end VIX against the expanding 80th percentile of earlier observations, with a 60-month warm-up.
- Volatility scaling and risk budgeting use the 12 completed MOM returns through the formation month; the resulting weight is applied to the next month's MOM return.
- Exposure caps are applied after the raw target calculation.
- Unit tests cover the bear state, VIX cutoff, expanding-regression timing, formation-month volatility, exposure caps, static controls, and initial-wealth drawdown.

## Interpretation and limitations

The paper's central result is reproduced: adding the DM warning to the 15% volatility budget raises local Sharpe from 0.369 to 0.468 and reduces maximum drawdown from -36.75% to -32.31%. The average exposure is 1.317x, close to the paper's 1.32x.

This is a close factor-level reconstruction, not a financed leveraged-account backtest. It excludes financing rates, margin/collateral constraints, trading costs, and implementation frictions. The current French data vintage is not guaranteed to be identical to the authors' data snapshot. Keep this strategy in the research sandbox pending a cost-aware portfolio implementation and independent data-vintage check.
