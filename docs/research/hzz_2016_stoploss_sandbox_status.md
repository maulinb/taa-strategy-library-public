# Han, Zhou & Zhu (2016) — Sandbox implementation status

## Implemented

Module: research/sandbox/sandbox_strategy_hzz2016_stoploss.py

This is an event-driven position execution engine for the paper's daily OHLC stop/limit sequence. It implements:

- 15% headline threshold (parameterized for 10%, 15%, 20%, etc.).
- Long/winner trigger when daily Low first reaches the threshold below the formation close.
- Short/loser trigger when daily High first reaches the threshold above the formation close.
- No execution on the trigger day.
- Subsequent-session limit crossing at the paper's derived limit price.
- Gap-through fallback to that day's close in the adverse direction.
- Continued monitoring when the limit has not been reached.
- Cash/risk-free reinvestment after an executed exit, using supplied daily RF returns.
- Month-end mark-to-market when a stop is never triggered or when the stop-limit never fills.
- Equal-weight winner and loser aggregation for a supplied monthly book.

The simulator deliberately does not implement an Algo close-to-close weight stream. Daily OHLC trigger and delayed limit execution are path-dependent events; compressing them into a daily close weight series would misstate execution.

## Inputs and paper-faithfulness boundary

simulate_position accepts one security's adjusted daily OHLC panel, the formation close, side, threshold, and optional daily risk-free returns. All OHLC fields must share the same adjustment convention.

form_momentum_deciles constructs equal-count 6-1 deciles from monthly total returns when supplied point-in-time formation prices, market caps, share codes, exchanges, and the date-specific NYSE 10th-percentile size breakpoint. It applies the $5 price filter, CRSP share codes 10/11, exchange codes 1/2/3, and skips the formation month. simulate_monthly_wml then accepts the bottom and top decile constituents with daily OHLC. The caller must still supply correctly sourced, survivorship-free CRSP data, point-in-time characteristics, NYSE breakpoints, and delisting treatment; these data ingestion steps are not yet implemented.

The repository currently has no verified CRSP security-level daily OHLC history with the fields required for a 1926–2013 replication. The existing S&P 500 OHLCV panel is not a substitute. This build is therefore an execution-rule implementation with synthetic unit tests, not a full paper replication or validated historical backtest.

## Focused tests

Workflow: .github/workflows/test-hzz2016-stoploss.yml

Tests cover both long and short state machines, trigger-day non-execution, limit fills, adverse gap-through fills, no-fill continuation, month-end fallback, RF accrual after exit, WML aggregation, and invalid inputs. GitHub Actions result must be checked before marking the tests passed.

## Next validation steps

1. Confirm focused workflow passes.
2. Locate/confirm CRSP daily security OHLC + monthly total-return data and NYSE breakpoints in the repository/cache.
3. Implement point-in-time 6-1 decile construction and delisting-aware monthly baseline.
4. Match the conventional momentum baseline first, then apply the event engine and reconcile the paper's 10%, 15%, 20% results and worst-month tables.
5. Only after those checks, run robustness and transaction-cost analysis.

Do not substitute the Sadaqat et al. (2026) simplified close-stop adaptations for this original rule. Do not claim the paper's published performance figures as reproduced until the original CRSP construction is matched.
