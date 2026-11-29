# Han, Zhou & Zhu (2016) — Taming Momentum Crashes: Rule Sheet

**Paper:** Yufeng Han, Guofu Zhou and Yingzi Zhu, “Taming Momentum Crashes: A Simple Stop-Loss Strategy,” September 2016 version, SSRN 2407199 (52 pages).
- SSRN: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2407199
- DOI: https://doi.org/10.2139/ssrn.2407199
- Repository PDF: `docs/literature/ssrn-2407199.pdf`

## Status and distinction from existing code

This is a distinct original strategy, not the same as the 2026 Sadaqat et al. adaptation in `sandbox_strategy_slmom.py` / `sandbox_strategy_stoplossmom.py`. Those modules apply a simplified within-month +/-15% stop to a modern S&P 500 universe. The 2016 paper's stop is a two-stage daily OHLC trigger-and-limit execution rule, applied to CRSP momentum decile constituents over 1926–2013. Reusing the 2026 modules as if they replicated this paper would be incorrect.

## Original momentum portfolios (Section II)

- CRSP daily prices and monthly stock returns; domestic common stocks on NYSE, AMEX and Nasdaq, CRSP share codes 10 or 11.
- Exclude closed-end funds, REITs, unit trusts, ADRs and foreign stocks.
- Each month, rank stocks on cumulative returns over the prior six months; form ten equal-weighted decile portfolios.
- Hold the deciles for one month, with the standard one-month waiting period between the ranking period and portfolio holding period.
- Exclude stocks with prior price below $5 and stocks in the smallest size decile using NYSE size breakpoints.
- Main sample January 1926–December 2013; momentum portfolio returns begin August 1926 after the skip month.
- Daily prices are adjusted for dividends and stock splits. The paper says excluding dividends produces virtually identical results.
- Value-weighted momentum is a robustness test; equal-weighted momentum is the headline construction.

## Stop-loss rule (Section III)

For each constituent selected at the beginning of a holding month, let P0 be its adjusted close at the prior month-end. The paper's headline stop level is L=15%; it also reports L=10% and L=20%.

**Winner / long-leg stock**
1. On each trading day before month-end, compute the intraday worst return from the day's low: Rt^L = (Low_t - P0) / P0.
2. When Rt^L first reaches or falls below -L, trigger the stop. The trigger price is SPD = (1-L)P0.
3. Do not execute on the trigger day. Beginning the following trading day, monitor the stop-limit execution price LPD = (1-0.5L)SPD.
4. If the day's range crosses LPD, execute at LPD. If the day's high is below LPD, sell at that day's close. If the day's low is above LPD, keep the stock and continue monitoring on subsequent days.
5. After sale, invest proceeds in the risk-free T-bill asset for the remainder of the month.

**Loser / short-leg stock**
1. Symmetrically, monitor the day's high for the first trigger at SPU = (1+L)P0.
2. After the trigger day, use the buyback limit LPU = (1+0.5L)SPU.
3. If the day's range crosses LPU, cover at LPU. If the day's low is above LPU, cover at that day's close. If the day's high is below LPU, keep the short and continue monitoring on subsequent days. After covering, hold the resulting proceeds/cash exposure in the risk-free asset for the remainder of the month.

The loser-side execution must be encoded as the exact symmetric counterpart of the winner-side rule and separately unit-tested for limit crossing, gap-through, and no-fill cases. Do not replace either side with an at-threshold fill on the trigger day, a simple stop at +/-L, or a trigger-day-close exit. Those are different strategies.

For L=15%, the winner trigger is 0.85P0 and the subsequent execution level is 0.78625P0; the loser trigger is 1.15P0 and the subsequent buyback level is 1.23625P0.

## Reported reference results

September 2016 version, January 1926–December 2013:
- Original equal-weighted WML: mean 0.99% per month, standard deviation 6.01%, Sharpe 0.165.
- Stop-loss WML at 15%: mean 1.93% per month, standard deviation 4.85%, Sharpe 0.399; worst monthly return improves from -49.79% to -17.43%.
- Stop-loss WML at 10%: mean 2.32% per month, standard deviation 4.61%, Sharpe 0.504; worst month -15.37%.
- Stop-loss WML at 20%: also materially reduces downside; report the paper's exact table values when reconciling.
- Value-weighted worst monthly loss improves from -64.97% to -22.10% at the 15% stop.
- The paper reports that 15% stop-loss raises WML average return while reducing volatility; the main effect is not merely a cap on the worst loss.

## Required input contract for a faithful implementation

A daily security-level panel with, at minimum:
- Date, permanent security identifier, adjusted Open/High/Low/Close (or a documented CRSP-equivalent daily price convention), and monthly total return;
- prior month-end market capitalization and prior price;
- CRSP share code and exchange / security-type eligibility fields;
- NYSE size breakpoints for excluding the smallest size decile;
- daily risk-free T-bill returns for reinvesting stopped-out proceeds;
- a survivorship-free CRSP security history including delisting treatment.

The repository's modern S&P 500 OHLCV cache is not a substitute for this universe. Ken French momentum factor returns alone are also insufficient because the paper's stop is applied security-by-security using intraday daily highs and lows.

## Implementation and validation status

Implemented in `research/sandbox/sandbox_strategy_hzz2016_stoploss.py`:
- Event-driven long and short OHLC stop trigger and delayed stop-limit execution.
- No same-day fill; next-session limit crossing, adverse gap-through close execution, and no-fill continuation.
- Risk-free reinvestment after a completed exit.
- `form_momentum_deciles` for the point-in-time 6-1 formation window, share-code/exchange filters, $5 price filter, and supplied NYSE 10th-percentile size breakpoint.
- Equal-weighted monthly winner/loser aggregation for a supplied daily OHLC panel.

Focused tests are in `tests/test_hzz2016_stoploss_sandbox.py` and run through `.github/workflows/test-hzz2016-stoploss.yml`. The workflow is queued at the time this rule sheet was updated; do not report it as passed until GitHub Actions completes.

Remaining sequence:
1. Confirm focused state-machine and formation tests pass.
2. Supply survivorship-free CRSP daily OHLC, monthly total returns, point-in-time characteristics, NYSE breakpoints, and delisting treatment.
3. Verify the conventional 6-1 baseline WML before applying stops.
4. Run L=10%, 15%, 20% and reconcile Table I mean, volatility, Sharpe, skew, minimum and maximum monthly return; compare worst momentum months and stop frequencies.
5. Reconcile turnover and break-even costs from Table II, then CAPM / FF3 alphas and crash-period tables.
6. Label results as rule tests, proxy reconstruction, or CRSP replication. Do not promote to production or claim numerical replication until the original data construction and published tables are matched.

## Known replication boundary

No CRSP security-level OHLC/return history is currently established by this rule sheet. Without that data, the module can be implemented and its state machine tested, but published 1926–2013 performance cannot honestly be claimed as reproduced. The public French momentum factor is useful as a baseline cross-check, not as a substitute for the constituent-level stop simulation.
