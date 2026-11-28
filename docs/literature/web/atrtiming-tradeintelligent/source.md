# ATR Backtests on SPY and QQQ

- **URL:** https://tradeintelligent.substack.com/p/atr-backtests-on-spy-and-qqq-worth
- **Authors:** Trade Intelligent
- **Captured:** 2026-10-17
- **PDF:** `paper-page.pdf` (in this folder)
- **Used by:** strategy_atrtiming.py

## What the source claims

- Paper/site: TradeIntel (Substack), "ATR backtests on SPY and QQQ worth a look" (2026-10-03). - URL: https://tradeintelligent.substack.com/p/atr-backtests-on-spy-and-qqq-worth - Status: rule-replicated from the article text (NOT "verified replication" of their numbers). The article states the rules in words: "Enter only after the average true range has been above its own recent average for five days. Exit when ATR falls back and the range starts to compress." The ATR period and the "recent average" lookback are not specified; the article's own backtest numbers are shown only as chart images (85 trades, ~3-month average hold; "14 crashes of 10% or more in the SPY since 1994 and this backtest only got caught in 3 of them"). - What we implemented: ATR(14) (Wilder's smoothing) vs its own 50-d
