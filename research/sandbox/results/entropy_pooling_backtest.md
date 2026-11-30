# Meucci Entropy Pooling — historical comparison

**Core metrics run:** [GitHub Actions #12](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46491584039), commit `c97ac787af38a58d82ee3bea745d175060c5e154`  
**View-sensitivity run:** [GitHub Actions #17](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46492394546), commit `d488dee8181edb18ebe27691ae053e16cdd41745`  
**Subperiod + final grid run:** [GitHub Actions #28](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46494331243), commit `c968d28e80ecd72cbdd985119c2807f6307788a3`  
**Monthly posterior diagnostics run:** [GitHub Actions #31](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46495097502), commit `30e9aff28e7a123545ed783444876ee741435018`  
**Panel:** checked-in adjusted-close data for SPY, QQQ, IEF, GLD, DBC, BIL  
**History:** 4,878 daily observations, 2007-05-30 through 2026-10-16  
**Common active period:** 2012-08-01 through 2026-10-16 (3,573 daily observations)  
**Execution:** close-t signal stored in B[t], held for next-session returns through `AlgoResult.B.shift(1)`  
**Costs:** 0 and 10 bps per traded dollar, applied by `AlgoResult.fee`

The report shows both full-history results (which include the EP training/cash warmup) and active-period results. The active period begins on the first session after the first EP prior allocation, so all strategies are compared over the same return dates.

## Common active-period metrics

| Strategy | Fee | CAGR | Volatility | Sharpe (rf=0) | MaxDD | One-way turnover p.a. | Terminal wealth |
|---|---:|---:|---:|---:|---:|---:|---:|
| Daily equal weight | 0 bp | 8.24% | 8.33% | 0.99 | -15.39% | 0.67x | 3.0714 |
| EP prior + max Sharpe | 0 bp | 5.46% | 4.10% | 1.32 | -6.92% | 0.83x | 2.1247 |
| EP momentum + max Sharpe | 0 bp | 5.42% | 4.12% | 1.30 | -6.91% | 0.90x | 2.1136 |
| EP prior + mean-CVaR | 0 bp | 3.88% | 3.47% | 1.11 | -6.35% | 0.47x | 1.7147 |
| EP momentum + mean-CVaR | 0 bp | 3.89% | 3.49% | 1.11 | -6.34% | 0.50x | 1.7188 |
| Daily equal weight | 10 bp | 8.09% | 8.33% | 0.98 | -15.43% | 0.67x | 3.0132 |
| EP prior + max Sharpe | 10 bp | 5.28% | 4.10% | 1.28 | -7.02% | 0.83x | 2.0752 |
| EP momentum + max Sharpe | 10 bp | 5.23% | 4.12% | 1.26 | -7.02% | 0.90x | 2.0605 |
| EP prior + mean-CVaR | 10 bp | 3.78% | 3.47% | 1.08 | -6.42% | 0.47x | 1.6918 |
| EP momentum + mean-CVaR | 10 bp | 3.79% | 3.49% | 1.08 | -6.42% | 0.50x | 1.6947 |

## Interpretation

1. **The allocation trade-off is clear.** The rolling EP-prior/max-Sharpe portfolio cuts active-period MaxDD from about 15.4% to 6.9%, and raises Sharpe from about 0.99 to 1.32, but CAGR falls from 8.24% to 5.46%.
2. **The momentum view adds almost nothing at the tested setting.** With view strength 0.10 and full confidence, EP-momentum and EP-prior are nearly indistinguishable. This is evidence against promoting this particular momentum view as an improvement.
3. **Mean-CVaR is more defensive, not higher-return.** It lowers MaxDD by another ~0.6 percentage point, but lowers CAGR to ~3.9%.
4. **Costs are manageable at 10 bps in this sample.** They reduce EP-prior/max-Sharpe CAGR by about 0.18 percentage point and leave the drawdown profile similar.

## Caveats / next tests

- This is one historical universe and one full-sample run, not an out-of-sample proof. The 60-month lookback, 60% asset cap, 0.10 momentum-view strength, 95% CVaR level, and risk aversion 1.0 are fixed research settings, not optimized claims.
- The first five years are training/cash warmup for the EP strategies; full-history CAGR is lower than active-period CAGR for that reason. Both are retained in the generated CSV.
- The six-ETF universe has survivorship and instrument-history limitations; results should not be generalized to a broad investable universe without further tests.
- Next: test view-strength/confidence sensitivity, lookback and weight-cap robustness; then walk-forward subperiods and crisis attribution. Do not promote the momentum view unless it beats the no-view control robustly after costs.

Machine-readable output: generated as `research/sandbox/results/entropy_pooling_backtest.csv` and uploaded as the GitHub Actions artifact.


## Momentum-view strength / confidence sensitivity

The follow-up grid used the same active period and no transaction costs. The no-view EP prior + max-Sharpe control remains 5.46% CAGR, 1.317 Sharpe, -6.92% MaxDD, and 0.832x one-way turnover.

| View strength | Confidence | CAGR | Sharpe | MaxDD | One-way turnover p.a. |
|---:|---:|---:|---:|---:|---:|
| 0.05 | 0.25 | 5.44% | 1.312 | -6.91% | 0.84x |
| 0.05 | 0.50 | 5.42% | 1.307 | -6.90% | 0.85x |
| 0.05 | 1.00 | 5.38% | 1.297 | -6.88% | 0.88x |
| 0.10 | 0.25 | 5.44% | 1.313 | -6.91% | 0.84x |
| 0.10 | 0.50 | 5.43% | 1.309 | -6.91% | 0.86x |
| 0.10 | 1.00 | 5.42% | 1.301 | -6.91% | 0.90x |
| 0.20 | 0.25 | 5.45% | 1.313 | -6.93% | 0.85x |
| 0.20 | 0.50 | 5.44% | 1.304 | -6.93% | 0.88x |
| 0.20 | 1.00 | 5.43% | 1.284 | -6.96% | 0.95x |

**Finding:** no tested momentum-view strength/confidence combination beats the no-view control on CAGR or Sharpe. Some settings move MaxDD by a few basis points, but require more turnover. The momentum view should therefore remain a demonstration of flexible views, not a promoted alpha signal.


## Subperiod analysis (zero-cost, common active window)

These are descriptive regime slices, not independent out-of-sample tests. Each strategy remains fully systematic and uses rolling data available at each date.

| Period | Daily EW: CAGR / Sharpe / MaxDD | EP prior + max-Sharpe | EP prior + mean-CVaR |
|---|---:|---:|---:|
| 2012-08 to 2019-12 | 4.83% / 0.78 / -12.68% | 4.33% / 1.20 / -4.56% | 2.39% / 1.25 / -3.05% |
| 2020-2021 | 15.26% / 1.29 / -15.39% | 4.60% / 1.47 / -2.83% | 3.69% / 1.19 / -3.70% |
| 2022 | -7.88% / -0.59 / -13.60% | -4.37% / -0.94 / -6.54% | -2.85% / -0.68 / -6.35% |
| 2023-2026 | 16.30% / 1.85 / -8.56% | 11.01% / 2.03 / -4.94% | 8.86% / 1.62 / -5.85% |

**Interpretation:** the drawdown reduction is visible in every subperiod, including 2020–21 and 2022. The EP portfolios lag in strong equity advances and can still lose money (notably 2022). In 2023–26, EP prior/max-Sharpe has higher Sharpe but lower CAGR than equal weight. This is a defensive allocation profile, not a return-maximizing strategy.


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

## Mean-CVaR risk-aversion frontier (zero cost)

The runner also evaluates the EP-prior mean-CVaR allocator at risk-aversion values 0.25, 0.50, 1.00, and 2.00. On the common active period:

| Risk aversion | CAGR | Sharpe | MaxDD | Annualized one-way turnover |
|---:|---:|---:|---:|---:|
| 0.25 | 8.02% | 0.95 | -16.62% | 1.59x |
| 0.50 | 5.05% | 1.22 | -7.27% | 0.94x |
| 1.00 | 3.88% | 1.11 | -6.35% | 0.47x |
| 2.00 | 3.67% | 1.16 | -6.35% | 0.39x |

The 0.25 setting is too aggressive: turnover rises sharply and maximum drawdown is worse than the daily equal-weight benchmark. Higher risk aversion reduces turnover and drawdown, but also materially reduces CAGR. No single value dominates; risk aversion must be selected from an explicit risk budget, not tuned to maximize this historical sample.

The latest backtest runner additionally reports event-window return and anchored maximum drawdown for the COVID selloff (2020-02-19 to 2020-03-23) and the 2022 rates shock (2022-01-03 to 2022-10-12). Those fields are generated in the machine-readable CSV and are intended as attribution, not as independent validation.

## Crisis-window attribution (zero cost)

The dedicated event windows use the strategy's realized daily return series and a 1.0 wealth anchor immediately before each window. The MaxDD column therefore includes the drawdown from the pre-event close, rather than resetting the high-water mark after a loss.

| Strategy | COVID return (Feb 19–Mar 23, 2020) | COVID max drawdown | 2022 rates-shock return (Jan 3–Oct 12) | 2022 max drawdown |
|---|---:|---:|---:|---:|
| Daily equal weight | -14.37% | -15.39% | -10.67% | -13.60% |
| EP prior + max-Sharpe | -2.12% | -2.83% | -5.85% | -6.70% |
| EP momentum + max-Sharpe | -2.12% | -2.83% | -5.42% | -6.69% |
| EP prior + mean-CVaR | -3.26% | -3.70% | -4.70% | -6.35% |
| EP momentum + mean-CVaR | -3.26% | -3.70% | -4.46% | -6.34% |

The low-risk-aversion mean-CVaR setting (lambda 0.25) is an important counterexample: it lost 8.11% in the COVID window and 10.69% in the 2022 window, with crisis drawdowns of 9.07% and 11.90%, respectively. Its high turnover and aggressive exposure explain why the lowest risk-aversion setting is not a robust defensive configuration.

**Interpretation:** the allocator materially reduced losses in these two historical windows, but this should not be confused with an intrinsic crash signal in Entropy Pooling. These results are driven by the selected six-ETF universe, rolling sample covariance/mean estimates, constraints, and allocation objective. They do not establish general crash protection or out-of-sample superiority.
