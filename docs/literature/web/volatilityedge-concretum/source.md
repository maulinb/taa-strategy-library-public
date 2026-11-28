# The Volatility Edge — source record

- **Paper page:** https://concretumgroup.com/the-volatility-edge-a-dual-approach-for-vix-etns-trading/
- **Rules writeup:** https://concretumgroup.substack.com/p/automating-a-volatility-strategy
- **Published:** 2025-06-25, updated 2026-03-12
- **Captured:** 2026-10-17
- **Award:** 5th place, Quantpedia Awards 2026

## What the page claims
- Dual-signal VIX ETN strategy: option-market volatility premium (eVRP)
  x VIX term-structure slope -> short/half-short/long/cash regimes.
- Backtest 2008-2025 net of costs: 16.3% CAGR, Sharpe ~1.0,
  ~15% correlation to equities.
- Regime mix ~90% short / 6% cash / 4% long.

## Our replication
- Sandbox: research/sandbox/sandbox_strategy_volatilityedge.py
- Promoted: strategy_volatilityedge.py (ve_dual, ve_dual_dailyrebal)
- Validation (Oct 2011-May 2025): 16.31% CAGR vs paper 16.3% (near-exact);
  Sharpe 0.82 vs ~1.0 (one-day execution delay vs paper MOC).
