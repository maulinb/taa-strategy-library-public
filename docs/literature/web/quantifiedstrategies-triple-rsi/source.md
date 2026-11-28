# Triple RSI — Quantified Strategies

- **URL:** https://quantifiedstrategies.substack.com/p/12-mean-reversion-trading-strategies
- **Authors:** Quantified Strategies
- **Published:** 2026-11-20T09:47:14+00:00
- **Captured:** 2026-11-24
- **PDF:** none — no live browser available at promotion time to render a full-page PDF (recorded gap, same as the vermeulen promotion)
- **Used by:** strategy_triplersi.py

## What the source claims

- Quantified Strategies (Substack), "12 Mean Reversion Trading Strategies With Backtests" (2026-11-20). Rule 2 in the article is Triple RSI on SPY.
- "Triple RSI waits for several days of weakening momentum within a longer-term uptrend. 'Triple' refers to the sequence of conditions, not three unrelated indicators."
- Historical results (rule 2, as published): **103 trades since 1993, 90% win rate, 1.2% average gain per trade, profit factor 4.** "The precise test endpoint and transaction-cost assumption are not stated in the accompanying text."
- "The small trade count is part of the strategy's character. It waits for a specific pullback rather than producing a daily signal. A 90% historical win rate does not mean future losses will be small or rare."
- "The sequence of weakening readings makes this a selective version of an RSI pullback. The 90% win rate came from 103 trades, and a few additional losses would materially change that percentage."
- The article also notes (rule 1, same page) that moving an entry to the next open lowered the average gain from 0.8% to 0.6% in its comparison — execution assumptions matter and are kept attached to the results.
- The article's numbered Trading Rules section at the bottom was NOT present in the fetched text (crawler text extraction ends before it; possibly image/paywalled). The four Triple RSI conditions are carried via the Nullius Research replication, which quotes them verbatim ("filter: close above the 200-day average; entry: 5-day RSI below 30, down 3 days in a row, below 60 3 days ago, buy at the close; exit: 5-day RSI crosses above 50, at the close") — see `../nulliusresearch-triple-rsi-90-claimed/`.

## What we implemented

- The canonical four-condition Triple RSI rule exactly as quoted by Nullius (see strategy_triplersi.py SOURCE, D1-D4): SPY only; close above 200-day MA; RSI(5) < 30 after three consecutive daily RSI declines with RSI < 60 three days ago; buy at the close; exit when RSI(5) crosses above 50, at the close. No stop, no target.
- Status: LABELED RECONSTRUCTION (practitioner blog backtest, no paper). The rule is fully specified and independently replicated trade-by-trade by Nullius Research.

## Validation vs this source

- Ours, full window (first signal Nov 1993): 92 trades vs QS 103, win 89.1% vs 90%, avg/trade +1.36% vs +1.2%, PF 6.90 vs 4. KNOWN DISCREPANCY D5b: QS's 103-trade count is not trade-by-trade verifiable from the article (no trade list published) and most likely reflects a different window/RSI seeding; the Nullius replication is the tighter target and it matches within 2 trades.
