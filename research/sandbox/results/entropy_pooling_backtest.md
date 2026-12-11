# Meucci Entropy Pooling — historical comparison (drift-aware)

**Corrected historical run:** [GitHub Actions run 46559341913](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46559341913)  
**Panel:** checked-in adjusted-close data for SPY, QQQ, IEF, GLD, DBC, BIL  
**History:** 4,878 daily observations, 2007-05-30 through 2026-10-16  
**Common active period:** 2012-08-01 through 2026-10-16 (3,573 daily observations)  
**Execution:** close-t decisions are stored in B[t] and applied to next-session returns through inherited `AlgoResult.B.shift(1)`.  
**Holdings:** weights drift with realized asset returns between month-end rebalances; they are not reset to a fixed target every day.  
**Costs:** 0 bps in the base results. The optional 10-bp sensitivity is separate and is applied to realized rebalance trades.

> These results supersede the earlier version of this report. The prior runner repeated static target weights between monthly decisions, which implied daily rebalancing. The current runner models post-close holdings drift and measures turnover from prior-close holdings after the current day's price relatives.

## Common active-period metrics

| Strategy | Fee | CAGR | Sharpe (rf=0) | MaxDD | One-way turnover p.a. |
|---|---:|---:|---:|---:|---:|
| Daily equal weight | 0 bp | 8.24% | 0.99 | -15.39% | 0.67x |
| EP prior + max Sharpe | 0 bp | 5.37% | 1.30 | -7.03% | 0.45x |
| EP momentum + max Sharpe | 0 bp | 5.33% | 1.29 | -7.02% | 0.52x |
| EP prior + mean-CVaR | 0 bp | 3.81% | 1.09 | -6.44% | 0.20x |
| EP momentum + mean-CVaR | 0 bp | 3.83% | 1.09 | -6.44% | 0.22x |

The no-view EP prior/max-Sharpe allocation lowers active-period MaxDD by about 8.4 percentage points versus daily equal weight and raises Sharpe, but gives up about 2.9 percentage points of CAGR. This is a defensive allocation trade-off, not evidence of return alpha.

## Chronological subperiods

All rows use the same strategy parameters and rolling 60-month estimation window. The folds are descriptive chronological slices, not independent parameter-selection exercises.

| Period | Daily equal weight: CAGR / Sharpe / MaxDD | EP prior + max-Sharpe: CAGR / Sharpe / MaxDD |
|---|---:|---:|
| 2012-08 to 2019-12 | 4.83% / 0.78 / -12.68% | 4.27% / 1.20 / -4.49% |
| 2020-2021 | 15.26% / 1.29 / -15.39% | 4.42% / 1.43 / -3.00% |
| 2022 | -7.88% / -0.59 / -13.60% | -4.56% / -0.99 / -6.65% |
| 2023-2026 | 16.30% / 1.85 / -8.56% | 10.93% / 2.01 / -4.85% |

The strategy remains exposed to losses in adverse markets. It lagged strongly in the 2020-2021 and 2023-2026 advances and had a negative Sharpe in 2022, despite a smaller drawdown.

## Crisis-window attribution

Returns and drawdowns are calculated from a 1.0 wealth anchor immediately before each event window.

| Strategy | COVID return | COVID MaxDD | 2022 rates-shock return | 2022 MaxDD |
|---|---:|---:|---:|---:|
| Daily equal weight | -14.37% | -15.39% | -10.67% | -13.60% |
| EP prior + max-Sharpe | -2.19% | -3.00% | -5.97% | -6.81% |
| EP momentum + max-Sharpe | -2.19% | -3.00% | -5.55% | -6.79% |
| EP prior + mean-CVaR | -3.18% | -3.80% | -4.79% | -6.44% |
| EP momentum + mean-CVaR | -3.18% | -3.80% | -4.55% | -6.44% |

This attribution is driven by the selected six-ETF universe, rolling historical moments, constraints, and allocator. It does not establish that entropy pooling itself predicts crashes or provides general crash protection.

## Momentum-view sensitivity

The momentum view is an illustrative researcher-specified view, not a signal prescribed by Meucci. None of the tested strength/confidence settings beats the no-view EP prior control on both CAGR and Sharpe.

| Strength | Confidence | CAGR | Sharpe | MaxDD | One-way turnover p.a. |
|---:|---:|---:|---:|---:|---:|
| 0.05 | 0.25 | 5.35% | 1.297 | -7.02% | 0.46x |
| 0.05 | 0.50 | 5.33% | 1.292 | -7.00% | 0.47x |
| 0.05 | 1.00 | 5.29% | 1.281 | -6.98% | 0.51x |
| 0.10 | 0.25 | 5.35% | 1.298 | -7.02% | 0.46x |
| 0.10 | 0.50 | 5.34% | 1.293 | -7.02% | 0.48x |
| 0.10 | 1.00 | 5.33% | 1.285 | -7.02% | 0.52x |
| 0.20 | 0.25 | 5.36% | 1.297 | -7.04% | 0.47x |
| 0.20 | 0.50 | 5.35% | 1.288 | -7.05% | 0.50x |
| 0.20 | 1.00 | 5.34% | 1.268 | -7.08% | 0.57x |

Keep `ep_mom` as a demonstration of flexible views, not a promoted alpha signal.

## Monthly posterior diagnostics

There were 172 actual month-end EP decisions in the active strategy history. The no-view prior control retains all 60 equally weighted scenarios at every rebalance: mean KL = 0, effective scenario count = 60, and maximum scenario probability = 1/60.

For the default momentum view (strength 0.10, confidence 1.00):

- The view changed the posterior in 20.93% of monthly decisions.
- Mean actual KL divergence from the prior was only 0.0015 nats.
- Mean effective scenario count was 59.82 of 60; the minimum was 54.90.
- Mean maximum scenario probability was 1.76% (prior is 1.67%).
- All active full-confidence views satisfied their constraints.

The sensitivity grid confirms that stronger views change the distribution more often and more strongly, but do not improve performance:

| Strength | Confidence | Active-view months | Mean actual KL | Mean full-confidence KL | Mean effective scenarios | Minimum effective scenarios |
|---:|---:|---:|---:|---:|---:|---:|
| 0.05 | 0.25 | 13.95% | 0.0000 | 0.0007 | 59.99 | 59.76 |
| 0.05 | 0.50 | 13.95% | 0.0002 | 0.0007 | 59.98 | 59.06 |
| 0.05 | 1.00 | 13.95% | 0.0007 | 0.0007 | 59.91 | 56.41 |
| 0.10 | 0.25 | 20.93% | 0.0001 | 0.0015 | 59.99 | 59.65 |
| 0.10 | 0.50 | 20.93% | 0.0004 | 0.0015 | 59.95 | 58.64 |
| 0.10 | 1.00 | 20.93% | 0.0015 | 0.0015 | 59.82 | 54.90 |
| 0.20 | 0.25 | 36.05% | 0.0003 | 0.0047 | 59.96 | 59.37 |
| 0.20 | 0.50 | 36.05% | 0.0012 | 0.0047 | 59.86 | 57.56 |
| 0.20 | 1.00 | 36.05% | 0.0047 | 0.0047 | 59.45 | 51.31 |

Every active full-confidence view was satisfied. Even at strength 0.20 and full confidence, the posterior remains close to the prior on average. This is consistent with the tiny return differences versus EP prior; the momentum view is not delivering a meaningful distributional edge in this sample.

## Mean-CVaR risk-aversion frontier

| Risk aversion | CAGR | Sharpe | MaxDD | One-way turnover p.a. |
|---:|---:|---:|---:|---:|
| 0.25 | 7.90% | 0.94 | -16.60% | 1.12x |
| 0.50 | 4.97% | 1.20 | -7.67% | 0.61x |
| 1.00 | 3.81% | 1.09 | -6.44% | 0.20x |
| 2.00 | 3.62% | 1.14 | -6.46% | 0.14x |

The 0.25 setting is too aggressive in this sample: turnover is high and MaxDD is worse than daily equal weight. No universal best lambda exists; choose it from a risk budget, not by maximizing this historical sample.

## Diagnostics and limitations

- The original 60-scenario EP prior remains the no-view control; it leaves prior probabilities unchanged.
- The momentum view only changes posterior probabilities in a minority of monthly decisions and has negligible incremental performance.
- The selected ETF universe is not a point-in-time universe and has instrument-history/survivorship limitations.
- These are historical backtests, not live results. No performance guarantee is implied.
- Base-case transaction costs are zero. Use the separate optional cost-sensitivity flag for a nonzero fee assumption.

Machine-readable metrics: `research/sandbox/results/entropy_pooling_backtest.csv`, uploaded as the historical-backtest workflow artifact.
