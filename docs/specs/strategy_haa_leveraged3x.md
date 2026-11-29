# HAA Leveraged 3x

- **Signal base:** BestFolio-style HAA Standard G9/T4; same TIP canary, monthly 13612U ranking and defensive rules as standard HAA.
- **Execution:** SPY→UPRO, QQQ→TQQQ and TLT→TMF at the same capital weights. Other risk assets and the defensive sleeve remain 1x.
- **Data:** real ETF prices only; no synthetic pre-inception leverage chain. Usable history is constrained by the mapped 3x ETFs.
- **Timing:** parent HAA month-end decision and single next-session execution lag.
- **Risk note:** 3x daily-reset products add substantial path-dependent volatility and drawdown. BestFolio's Nov 2026 comparison reports 2x CAGR 26.56% / MaxDD -36.16% versus 3x CAGR 24.08% / MaxDD -45.23% on its full synthetic/real history; higher leverage reduced compound return while deepening drawdown. Those are source figures, not this repository's results.
- **Status:** implementation and unit tests added; CI and local backtest validation pending.

Source: BestFolio June 2026 changelog and HAA 2x-vs-3x research note.
