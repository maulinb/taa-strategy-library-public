# HAA-Simple Leveraged 3x (UPRO)

- **Risk-on signal:** both TIP and SPY 13612U momentum must be positive.
- **Risk-on holding:** UPRO (3x daily S&P 500), while the signal is calculated from unleveraged SPY.
- **Risk-off:** best of IEF/BIL by the parent HAA-Simple defensive rule; both are unleveraged.
- **Rebalance:** monthly, parent HAA execution timing.
- **Data:** real UPRO history only; no pre-inception synthetic extension.
- **Risk:** extreme path-dependent drawdowns are possible. BestFolio's rejection-log comparison reports HAA-Simple 3x at 22.53% CAGR, 0.67 Sharpe above cash and -54.68% MaxDD from 1990-01 to 2026-11; these are source numbers, not this repository's results.
- **Status:** implementation added; CI and performance validation pending.

Source: BestFolio June 2026 changelog and November 2026 rejection-log comparison.
