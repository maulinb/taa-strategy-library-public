# QuantifiedStrategies — "Best ETF for Mean Reversion" — source record

- **Page:** https://quantifiedstrategies.substack.com/p/best-etf-for-mean-reversion-strategies
- **Published:** 2026-10-21T07:48:03+00:00
- **Captured:** 2026-10-23 (watchlist recheck) — the full article text is
  now openly readable end-to-end (643 lines fetched; no paywall cut).
- **Verdict:** DIAGNOSTIC-ONLY / RESOLVED-DEAD as a build candidate. The
  article publishes a *ranking methodology*, not a strategy: 75 ETFs × 20
  mean-reversion entry families × 4 exits = 6,000 backtests, ranked by
  the **median** profit factor across qualified tests. The 20 entry
  families are described only qualitatively (RSI oversold, consecutive
  declining closes, short-term % declines, distance below a moving
  average, ROC weakness, Williams %R, Stochastic, short-term lows,
  Bollinger weakness, ATR pullbacks, gap-downs, pullbacks inside an
  uptrend) — exact thresholds/definitions are NOT published, and no
  follow-up post with them was found on 2026-10-23. Nothing buildable;
  the underlying QQQ mean-reversion system remains the Quantitativo IBS
  build already in the sandbox (`sandbox_strategy_ibsmeanrev.py`).

## Published ranking numbers (full sample, median across qualified tests)

- **MTUM #1:** median PF 2.68, median avg trade 0.85%, 100% of qualified
  systems profitable, 94.7% above PF 1.50, ~97 median trades. After
  10bp round-trip costs: median PF ≈ 2.41, still #1. Final-30% holdout:
  median PF ≈ 6.37 (~37 median trades — authors flag as unreliable),
  still #1.
- SMH #2: median PF 2.36, median avg trade 1.01%. QQQ #3: median PF 2.31,
  avg trade 0.81%, 100% profitable. SPY: median PF 1.83, avg trade 0.52%,
  100% profitable. IGV #4, XLK #5.
- Common-period (2016+) top-5: SMH, MTUM, XLK, IGV, QQQ (SMH median PF
  ≈ 2.52 on the robustness ranking; MTUM ≈ 2.62).
- Weakest: MUB median PF 0.30 (no positive-avg-trade systems), BKLN 0.49,
  USO 0.83, VIXY 0.86, UNG 0.89.
- Strongest entry family: large five-day decline (median PF ≈ 1.55).
  Strongest exit: close above previous day's high (median PF ≈ 1.35).
  All entries at next session's open; no overlapping positions within a
  backtest.
