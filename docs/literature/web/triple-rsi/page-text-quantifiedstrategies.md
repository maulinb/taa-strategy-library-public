# Triple RSI — Quantified Strategies excerpt

Captured 2026-11-24 from
https://quantifiedstrategies.substack.com/p/12-mean-reversion-trading-strategies
("12 Mean Reversion Trading Strategies With Backtests", published
2026-11-20). This file holds ONLY the Triple RSI section of that
12-strategy article (the full article covers 12 setups; the other 11
are not part of this build). The article's numbered Trading Rules
appendix was not present in the fetched page text; the rule below is
as stated in the article body and is fully replicated, trade by
trade, in the Nullius article saved as `page-text-nullius.md`.

Mean reversion trading strategies look for a rebound after a market moves far enough in one direction. The backtests below use different ways to define that stretch, including oversold RSI, a jump in the VIX, a run of lower closes and a close near the bottom of the day's range.

Triple RSI waits for several days of weakening momentum within a longer-term uptrend. "Triple" refers to the sequence of conditions, not three unrelated indicators.

**Historical results** the original write-up reports 103 trades since 1993, a 90% win rate, a 1.2% average gain per trade, and a profit factor of 4. The precise test endpoint and transaction-cost assumption are not stated in the accompanying text.

The small trade count is part of the strategy's character. It waits for a specific pullback rather than producing a daily signal. A 90% historical win rate does not mean future losses will be small or rare.

[Triple RSI on SPY historical backtest equity curve.]

The sequence of weakening readings makes this a selective version of an RSI pullback. The 90% win rate came from 103 trades, and a few additional losses would materially change that percentage.

See rule 2 in the Trading Rules section at the bottom. [Note: the Trading Rules appendix was not retrievable in the fetched page text. The rule as given by the original write-up and replicated by Nullius is: close above the 200-day average; RSI(5) below 30, down 3 days in a row, below 60 three days ago; buy at the close; exit when RSI(5) crosses above 50, at the close.]

*Historical results do not guarantee future performance. Educational content only.*

## Additional Details

- **Description:** Compare 12 backtested mean reversion setups for SPY, QQQ and Nasdaq stocks, with trading rules, historical results and equity curves.
- **Published:** 2026-11-20T09:47:14+00:00
