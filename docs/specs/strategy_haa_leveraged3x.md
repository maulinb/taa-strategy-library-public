# HAA Leveraged 3x

- **Signal base:** BestFolio-style HAA Standard G9/T4; same TIP canary, monthly 13612U ranking and defensive rules as standard HAA.
- **Execution:** SPY→UPRO, QQQ→TQQQ and TLT→TMF at the same capital weights. Other risk assets and the defensive sleeve remain 1x.
- **Data:** real ETF prices only; no synthetic pre-inception leverage chain. A mapped 3x ETF is used only when its actual price exists on the decision date; otherwise that sleeve remains in its underlying 1x asset. The common start is driven by the underlying HAA signal history.
- **Timing:** parent HAA month-end decision and single next-session execution lag.
- **Risk note:** 3x daily-reset products add substantial path-dependent volatility and drawdown. BestFolio's Nov 2026 comparison reports 2x CAGR 26.56% / MaxDD -36.16% versus 3x CAGR 24.08% / MaxDD -45.23% on its full synthetic/real history; higher leverage reduced compound return while deepening drawdown. Those are source figures, not this repository's results.
- **Status:** implementation and tests cover mapped substitutions plus 1x fallback when optional leveraged-price columns are absent; CI and local backtest validation pending.

Source: BestFolio June 2026 changelog and HAA 2x-vs-3x research note.
