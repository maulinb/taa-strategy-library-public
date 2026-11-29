# Zakamulin (2023) — Lag-5 monthly return predictability strategy adaptation

## Source
Valeriy Zakamulin, “A New Predictability Pattern in the US Stock Market Returns,” The Journal of Portfolio Management 49(3), 169–183 (2023), DOI: 10.3905/jpm.2022.1.437.

Primary abstract and bibliographic record:
- https://nva.sikt.no/registration/0198cc8f77a8-90fb4f88-3d56-4742-a63a-adb1dec3e2b6
- https://doi.org/10.3905/jpm.2022.1.437
- Author summary: https://vzakamulin.weebly.com/papers1.html

## Evidence and rule boundary
The abstract states that monthly market returns are predicted by market returns at lag five, that the effect is marketwide and strongest in large/growth portfolios, and that not every calendar month has predictive ability. The full journal article and its precise regression/portfolio implementation were not available during this coding pass. This is not claimed as a faithful replication.

## Implemented research adaptation
- Instrument: SPY total-return proxy, with BIL as cash.
- Frequency: monthly.
- Predictor: x_t = r_(t-5), the SPY return five calendar months before target month t.
- Pooled model: expanding OLS r_t = alpha + beta*r_(t-5) + error, refit each month using only completed observations through t-1.
- Calendar-month model: same expanding OLS but estimation sample restricted to historical observations whose target month-of-year equals target month t.
- Position: 100% SPY if forecast return is positive; otherwise 100% BIL.
- Timing: month-t forecast is made at t-1 month-end and applied to month-t return. Training excludes target month t.
- Cost: 5 bps per unit of one-way equity-weight turnover.
- Benchmarks: SPY buy-and-hold. Pooled and calendar-month models are separate variants.
- Default minimum training history: 60 pooled monthly observations; 8 same-calendar-month observations.

## Important caveats
- Binary long-only threshold and the two OLS variants are our transparent adaptation, not asserted as the paper's exact portfolio rule.
- The original abstract indicates calendar-month heterogeneity, but the exact month-specific selection/inference method is unknown. This implementation estimates all 12 calendar months separately; it may overfit and must be compared with pooled model and buy-and-hold.
- SPY/BIL is a modern investable proxy, not the paper's century-long market/portfolio datasets.
- No performance results are claimed until the focused tests and actual local backtest run.
- Do not promote to production or add to the strategy map before paper full-text reconciliation and validation.

## Causality tests
Tests verify lag structure, future perturbation invariance, calendar-month training isolation, bounded exposure, and finite performance metrics.
