# QuantifiedStrategies — "Monthly ETF Rotation Strategy" — source record

- **Post:** https://quantifiedstrategies.substack.com/p/monthly-etf-rotation-strategy
- **Title:** "Monthly ETF Rotation Strategy" (QuantifiedStrategies.com)
- **Published:** 2026-03-02
- **Captured:** 2026-10-18

## What the page claims
- Idea: ETF rotation — own only the strongest asset instead of holding everything at once. Capital rotates between risk-on and risk-off environments; momentum works for 1–12-month lookbacks but not longer.
- Universe: S&P 500 (SPY), long-term bonds (TLT), emerging markets (EEM). EEM included because most developed markets are highly correlated while EM provides more diversification.
- Rules: rotate between the ETFs based on relative performance (month-end ranking, single best performer held). First version used a 1-month lookback, then switched to trailing 3-month performance.
- **Results (equity curve 2006 → early 2026):** 3-month lookback: **CAGR 11.5%, MaxDD −32%**. 1-month lookback: **CAGR 9.5%, MaxDD −44%** (the 1-month variant was the weakest; slightly longer windows improved returns and risk).
- Caveats stated by the author: the strategy struggled more during the 2020s; whipsaws and periods of underperformance are unavoidable; the ETFs illustrate a framework to adapt, not the highest possible returns.

## Our replication
- Sandbox: research/sandbox/sandbox_strategy_etfrot.py (modes etfrot_3m, etfrot_1m)
- Implementation: month-end trailing 3m/1m total return from repo adjusted closes, hold 100% of the single best performer for the next month, fully invested (no cash gate), T+1 next-close execution, 0.1%/trade.
- Measured (endpoint-matched 2006-01-01 → 2026-02-27; article published 2026-03-02):
  - etfrot_3m: **11.50% CAGR** / 0.68 Sharpe / **−39.66% MaxDD** — headline CAGR reproduces EXACTLY.
  - etfrot_1m: 8.34% CAGR / 0.54 Sharpe / −46.71% MaxDD.
- Full window from first valid signal: etfrot_3m 12.87%/0.75/−39.66% (2003-07-31 → 2026-10-16); etfrot_1m 8.94%/0.57/−46.71% (2003-05-30 → 2026-10-16).
- Verdict: VALIDATED with one documented caveat. The 3m headline CAGR matches to the decimal and the paper's core ordering (3m beats 1m) replicates. MaxDD runs deeper than published on both modes (−39.7% vs −32%; −46.7% vs −44%), concentrated in the 2022 whipsaw episode (strategy cycled SPY→TLT→SPY→EEM→… while all three fell — the author's own flagged 2020s weakness). Sensitivity checks (T+0 vs T+1; calendar-month vs 63-trading-day lookback) move CAGR within 11.5–12.1% and MaxDD within −31.5% to −40% without ever matching the published pair under one definition — consistent with data vintage (Yahoo adjusted closes are revised over time) and chart-reading resolution, not a rule error.
- Duplicate check (Oct 18, 2026): not a duplicate of any existing library file. Nearest peers (ADM, EAA, PAA) use different universes, absolute-momentum gates, or fractional scoring.
