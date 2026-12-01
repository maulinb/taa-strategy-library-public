# Entropy Pooling — multi-universe walk-forward and numerical robustness

**Validation run:** [GitHub Actions 46559641131](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46559641131)  
**Focused tests:** passed  
**Walk-forward runner:** passed  
**Numerical stress:** passed  
**Costs:** 0 bps base case

## Method

The same pre-specified rolling strategy is evaluated over four chronological folds. Each EP strategy uses a trailing 60-month estimation window; pre-fold history is available to the rolling model, but no fold is used for parameter selection. The ETF sets are fixed ex ante from the checked-in adjusted-close panel:

- `core6`: SPY, QQQ, IEF, GLD, DBC, BIL
- `diversified13`: core risk assets plus broad US/international, small-cap, sector, duration, and precious-metal exposures
- `broad_etf17`: 17 ETFs including SPY, QQQ, DIA, MDY, VTI, VEU, VPL, VBR, XLE, XLF, IEF, TLT, GLD, SLV, DBC, BIL, SHY

These are selected ETF samples, not point-in-time constituent universes; survivorship and instrument-history limitations apply.

**Execution is drift-aware:** B[t] stores actual post-close holdings. Holdings drift with realized close-to-close returns between month-end rebalance dates; the next session's return uses B[t] through inherited `AlgoResult.B.shift(1)`. Turnover is computed from prior-close holdings after the current day's price relatives, so passive drift is not counted as trading. The monthly equal-weight control now differs from daily equal weight, as it should.

## Fold results

Each cell is CAGR / Sharpe (rf=0) / MaxDD. All values are zero-cost.

| Universe | Fold | Monthly EW | EP prior + max-Sharpe | EP prior + mean-CVaR |
|---|---|---:|---:|---:|
| core6 | 2013–2016 | 1.73% / 0.30 / -12.46% | 3.46% / 0.86 / -4.49% | 1.53% / 0.76 / -3.05% |
| core6 | 2017–2019 | 9.06% / 1.48 / -9.23% | 5.99% / 1.98 / -2.94% | 3.89% / 2.31 / -1.70% |
| core6 | 2020–2022 | 6.65% / 0.61 / -15.52% | 1.35% / 0.38 / -7.03% | 1.32% / 0.40 / -6.44% |
| core6 | 2023–2026 | 16.20% / 1.84 / -8.45% | 10.93% / 2.01 / -4.85% | 8.80% / 1.58 / -6.25% |
| diversified13 | 2013–2016 | 4.08% / 0.51 / -14.93% | 4.31% / 0.79 / -7.63% | 1.18% / 0.55 / -3.05% |
| diversified13 | 2017–2019 | 8.37% / 1.11 / -13.52% | 5.40% / 1.87 / -2.73% | 3.76% / 2.68 / -1.38% |
| diversified13 | 2020–2022 | 7.38% / 0.52 / -25.70% | 0.47% / 0.15 / -7.20% | 0.37% / 0.13 / -6.58% |
| diversified13 | 2023–2026 | 16.30% / 1.48 / -10.84% | 11.02% / 2.01 / -4.52% | 8.79% / 1.49 / -8.62% |
| broad_etf17 | 2013–2016 | 5.10% / 0.62 / -13.72% | 1.13% / 0.81 / -1.89% | 0.56% / 1.23 / -0.34% |
| broad_etf17 | 2017–2019 | 8.54% / 1.11 / -13.74% | 2.04% / 4.05 / -0.35% | 1.73% / 4.36 / -0.19% |
| broad_etf17 | 2020–2022 | 6.58% / 0.47 / -25.54% | 0.40% / 0.46 / -2.02% | 0.20% / 0.23 / -2.56% |
| broad_etf17 | 2023–2026 | 15.41% / 1.43 / -11.06% | 4.61% / 4.93 / -0.55% | 4.75% / 3.81 / -1.03% |

## Findings

1. **Drawdown reduction is consistent, but comes with a substantial CAGR penalty.** EP prior/max-Sharpe has a smaller MaxDD than monthly equal weight in every fold and universe, but generally trails it on CAGR after 2016.
2. **The 17-ETF results are extremely defensive.** Sharpe ratios above 4 coexist with CAGR around 0.2–4.6% and tiny drawdowns. These are not high-return results; they indicate a very low-volatility allocation profile and should not be mistaken for alpha.
3. **Mean-CVaR is more defensive still.** It often lowers MaxDD further, but CAGR is materially lower. In diversified13 during 2023–2026 it also has a worse drawdown than max-Sharpe.
4. **The momentum view adds little.** EP momentum/max-Sharpe is very close to EP prior/max-Sharpe in all universes and folds, sometimes slightly better and sometimes worse. It is not a demonstrated alpha improvement.
5. **No promotion recommendation.** The results support EP as a flexible distribution-reweighting engine feeding a separate risk allocator. They do not establish a return forecast or a generally superior portfolio strategy.

## Numerical stress

Synthetic near-collinear two-view constraints were solved successfully at every tested scenario count. Posterior normalization error remained at floating-point precision and view-bound violations were below (2\times10^{-8}).

| Scenarios | Views | Runtime (s) | Effective scenarios | KL divergence | Max lower-bound violation |
|---:|---:|---:|---:|---:|---:|
| 60 | 2 | 0.00295 | 47.74 | 0.1142 | 1.7e-9 |
| 250 | 2 | 0.00586 | 216.79 | 0.0714 | 1.6e-8 |
| 1,000 | 2 | 0.00351 | 922.21 | 0.0404 | 5.9e-14 |
| 5,000 | 2 | 0.00538 | 4,496.72 | 0.0529 | 3.9e-9 |

An infeasible expectation bound was explicitly rejected. These are solver stability checks, not financial performance evidence.

Machine-readable fold and stress CSVs are uploaded as artifacts by the validation workflow.
