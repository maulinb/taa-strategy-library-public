# HAA Quartet — live ETF implementation

**Module:** `strategy_haa_quartet.py`  
**Class:** `HAAQuartet`  
**Status:** BestFolio rule replication using actual ETF histories only. Not a reconstruction of the source's pre-inception backtest.

## Rule

At each month-end, calculate TIP 13612U as the arithmetic mean of the 1-, 3-, 6- and 12-month total returns.

- If TIP 13612U is positive, hold 20% NTSX, 20% GDE, 30% RSST and 30% ZROZ.
- Otherwise, hold 100% BIL.

The source describes the Return Stacked Quartet as 20/20/30/30 and the HAA canary as a single on/off switch. The rule is monthly. The framework applies the single T+1 execution shift; the strategy does not shift its own decision weights.

## Data and assumptions

Only actual Yahoo ETF price histories are used: TIP, BIL, NTSX, GDE, RSST and ZROZ. The first valid date is constrained by the common live history of all six instruments and the 12-month canary warmup. No pre-inception synthetic ETF or return-stacking series is fabricated.

A 10 bps one-way turnover fee is an explicit local assumption; it is not claimed to reproduce BestFolio's exact fee model. The source's long reconstructed backtest is not comparable to this live-ETF-only window.

## Validation

Focused tests cover registry, fixed risk-on weights, all-in-BIL risk-off behavior, weight sums, and the decision/execution contract. No CAGR, Sharpe or MaxDD is claimed until a data-backed run is recorded with the actual common window.

## Sources

- [BestFolio, Five Ways to Survive Everything (May 2026)](https://bestfolio.app/blog/may-2026-five-ways-to-survive-everything)
- [BestFolio, June 2026 changelog](https://bestfolio.app/changelog/2026-06)
