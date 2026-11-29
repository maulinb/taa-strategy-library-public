# Han–Yang–Zhou (2013), SSRN 1656460 — French size-decile proxy results

**Run:** [GitHub Actions 46227863307](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46227863307)  
**Head:** `9beb30412a1161b81cd83bed0dbf2ac8f401b529`  
**Status:** focused tests, proxy build, and proxy backtest all passed. This is a robustness proxy, **not** the paper's primary volatility-decile replication.

## Data and method

- 11,707 daily observations, July 1, 1963–December 31, 2009 (11,706 usable MAP returns).
- Ten Ken French **value-weighted size deciles**, not the paper's equal-weighted NYSE/Amex CRSP idiosyncratic-volatility deciles. Rank 1 maps to French Hi 10 (largest firms); rank 10 maps to Lo 10 (smallest firms).
- Five MA lookbacks: 10, 20, 50, 100, 200 trading days.
- Signals use prior-close information and the repository's single next-session execution lag.
- MAP is the strategy's return difference from buy-and-hold for the relevant decile.
- Factor diagnostics include CAPM, FF3, FF3+UMD, Treynor–Mazuy (TM), and Henriksson–Merton (HM), with Newey–West HAC inference (configurable five-lag convention).
- The report's base run uses zero transaction costs; switch counts and break-even cost diagnostics are also printed.

## 10-day MA timing results by size decile

| French size decile | Timing CAGR | MaxDD | Timing Sharpe | MAP mean (ann.) | MAP vol (ann.) | MAP Sharpe |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 9.63% | -54.39% | 0.415 | -0.23% | 12.54% | -0.018 |
| 2 | 17.36% | -39.59% | 1.104 | 5.14% | 12.19% | 0.421 |
| 3 | 22.06% | -31.99% | 1.461 | 8.59% | 12.34% | 0.696 |
| 4 | 23.54% | -23.25% | 1.619 | 9.23% | 12.21% | 0.756 |
| 5 | 25.86% | -27.63% | 1.817 | 11.37% | 12.16% | 0.935 |
| 6 | 25.45% | -41.89% | 1.684 | 10.17% | 12.81% | 0.794 |
| 7 | 27.25% | -52.01% | 1.816 | 11.91% | 12.86% | 0.926 |
| 8 | 29.04% | -52.99% | 1.928 | 13.09% | 12.94% | 1.012 |
| 9 | 30.46% | -60.56% | 2.031 | 15.02% | 13.14% | 1.143 |
| 10 | 36.28% | -38.08% | 3.073 | 18.92% | 10.73% | 1.763 |

The size-decile proxy displays a strong cross-sectional gradient: the MAP mean rises from -0.23% in the largest size decile (rank 1) to 18.92% in the smallest size decile (rank 10). This is not evidence that the paper's volatility-decile result has been reproduced; the sort variable and weighting scheme differ.

## 10-day factor and market-timing diagnostics

| Size decile | CAPM alpha | CAPM t | FF3 alpha | FF3 t | TM β(Mkt²) | TM t | HM γ(up-market) | HM t |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 2.87% | 2.50 | 2.16% | 1.82 | 0.683 | 0.63 | 0.031 | 0.51 |
| 2 | 8.16% | 7.07 | 8.54% | 7.24 | 0.874 | 1.11 | 0.077 | 1.55 |
| 3 | 11.58% | 9.49 | 12.29% | 9.99 | 0.806 | 1.22 | 0.105 | 2.20 |
| 4 | 12.14% | 9.58 | 12.96% | 10.42 | 0.670 | 1.20 | 0.086 | 1.99 |
| 5 | 14.25% | 11.04 | 15.12% | 12.16 | 0.677 | 1.49 | 0.112 | 2.84 |
| 6 | 13.13% | 9.41 | 14.47% | 11.12 | 0.529 | 1.37 | 0.099 | 2.54 |
| 7 | 14.83% | 10.32 | 16.46% | 12.59 | 0.693 | 1.82 | 0.114 | 2.90 |
| 8 | 15.96% | 10.74 | 17.83% | 13.36 | 0.465 | 1.24 | 0.104 | 2.57 |
| 9 | 17.86% | 11.58 | 20.16% | 14.95 | 0.599 | 1.42 | 0.128 | 2.88 |
| 10 | 21.06% | 13.94 | 22.98% | 17.87 | 1.112 | 2.64 | 0.170 | 4.14 |

On this proxy, the HM up-market interaction is positive and statistically stronger in deciles 3–10; the TM quadratic coefficient is positive throughout and reaches conventional significance only in decile 10. This is a useful implementation diagnostic, not a direct comparison to Table VIII because the paper's portfolios are volatility-sorted.

## Subperiod diagnostics

For the 10-day MAP, the highest size decile's annualized MAP mean was 22.82% in 1963–1986, 15.04% in 1986–2009, and 5.97% in 2004–2009. Its HM interaction was 0.314 (t=6.05), 0.132 (t=2.48), and -0.029 (t=-0.29), respectively. The recent subperiod does not show the earlier positive market-timing result.

For decile 1 (the largest firms), the 10-day MAP mean was 6.15% in 1963–1986, -6.59% in 1986–2009, and -8.80% in 2004–2009. Again, this is a size-sorted proxy, not the source paper's volatility sort.

## Interpretation and next gate

1. The new TM/HM regressions and subperiod reporting execute successfully and produce finite, interpretable estimates.
2. The size proxy shows large cross-sectional heterogeneity. Do not use its high-decile Sharpe or CAGR as a deployable strategy claim.
3. The primary paper uses equal-weighted volatility-sorted CRSP portfolios. The French value-weighted size deciles are only a robustness proxy and cannot close the replication gate.
4. Next: obtain/reconstruct the original NYSE/Amex CRSP idiosyncratic-volatility deciles, match the paper's daily price and return construction, and then compare Tables I–VIII cell by cell.

The detailed 66 KB run output is retained as the Actions artifact `zhou-1656460-size-proxy-backtest` in run 46227863307. The report here preserves the key results and limitations in the repository progress log.
