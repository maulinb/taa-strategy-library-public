# Sahm Rule gate on Faber 200-day / 10-month timing

Question: does requiring a Sahm Rule recession confirmation before going
defensive improve the classic Faber trend rule?

## Method (no lookahead)
- Daily: SPY close vs trailing 200-day MA; signal at close d -> position d+1.
- Monthly (Faber's original): month-end close vs 10-month MA of month-ends;
  signal at month-end T -> position for month T+1.
- Sahm Rule (Sahm 2019; FRED SAHMREALTIME method): 3m avg UNRATE >= 0.5pp
  above its trailing 12m low, with the one-month publication lag
  (UNRATE for month m released in month m+1; implementation copied from
  strategy_vixbackreentry.py).
- Gated variant: defensive only when below trend AND Sahm triggered.
- Defensive leg: accrued 3m T-bill return (FRED DTB3 daily / TB3MS monthly).
- Window: 1999-01 -> 2026-10 (SPY data start; 200DMA warmup ~2000).

## Results

### Daily 200DMA
| Variant          | CAGR  | Sharpe | MaxDD   | #episodes | %defensive |
|------------------|------:|-------:|--------:|----------:|-----------:|
| Faber baseline   | 5.62% | 0.54   | -22.65% | 97        | 27.3%      |
| Faber + Sahm     | 8.96% | 0.62   | -34.10% | 11        | 9.6%       |
| SPY buy & hold   | 6.63% | 0.43   | -56.47% | —         | 100%       |

### Monthly 10-MA (Faber's original)
| Variant          | CAGR  | Sharpe | MaxDD   | #episodes | %defensive |
|------------------|------:|-------:|--------:|----------:|-----------:|
| Faber baseline   | 7.36% | 0.76   | -21.81% | 20        | 25.4%      |
| Faber + Sahm     | 8.97% | 0.73   | -30.75% | 4         | 9.6%       |
| SPY buy & hold   | 6.71% | 0.51   | -52.20% | —         | 100%       |

### Crisis coverage (daily version, defensive at any point in window)
| Crisis    | Baseline | Gated |
|-----------|----------|-------|
| Tech bust | yes (77%)| yes (47%) |
| GFC       | yes (90%)| yes (71%) |
| COVID     | yes (67%)| NO (0%) |
| 2022 bear | yes (83%)| NO (0%) |
| 2018-Q4   | yes (77%)| NO (0%) |
| 2015-16   | yes (57%)| NO (0%) |

## Verdict
The gate filters whipsaws (2015-16, 2018-Q4, 2010, 2011, 2019 all removed;
65% of defensive days / 62% of defensive months avoided) and lifts CAGR
(+3.3pp daily, +1.6pp monthly) with a small Sharpe gain — but MaxDD gets
WORSE (-22.7% -> -34.1% daily; -21.8% -> -30.8% monthly) because the gate
misses the two most recent real bears:
- COVID: Sahm is too slow (labor data lags the crash 1-2 months); the gated
  version even went defensive in May 2020, after the bottom, into the rebound.
- 2022: Sahm never fired (inflation-driven bear, no labor-market recession).

So: the Sahm gate is a RETURN enhancer (fewer whipsaw exits -> more time
invested), not a drawdown reducer. It trades crisis protection for return —
consistent with the earlier beargate_reentry finding (hit rate 84% -> 42%).

Files: test_sahm_faber.py (runnable), results.txt (full output incl. episodes).
