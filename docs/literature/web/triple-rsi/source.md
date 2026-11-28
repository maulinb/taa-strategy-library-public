# Triple RSI on SPY

- **Sources (two):**
  - (1) Quantified Strategies, "12 Mean Reversion Trading Strategies With Backtests", https://quantifiedstrategies.substack.com/p/12-mean-reversion-trading-strategies (published 2026-11-20). Triple RSI section saved in `page-text-quantifiedstrategies.md`.
  - (2) Nullius Research, "Triple RSI: 90% Claimed, 89.9% on SPY. Before 1993: 70.6% and No Gain.", https://nulliusresearch.substack.com/p/triple-rsi-90-claimed-899-on-spy (published 2026-11-14). Full text saved in `page-text-nullius.md`.
- **Captured:** 2026-11-24 (both pages fetched live; full-page PDF in `paper-page.pdf`, rendered from the Nullius text plus the QS Triple RSI excerpt)
- **Authors:** Quantified Strategies (original write-up); Nullius Research (independent replication)

## The rule (canonical QS version, as independently replicated trade-by-trade by Nullius)

- Universe: SPY only (single-asset short-term mean reversion).
- Filter: close above the 200-day moving average.
- Entry (all four conditions, at the close): RSI(5) < 30 AND RSI declined 3 consecutive days AND RSI < 60 three days ago. Buy at the close. No stop, no target.
- Exit: RSI(5) crosses above 50, at the close.
- The QS Facebook variant (RSI(2) < 10 + RSI(5) < 20 + RSI(14) < 30) is the same family with a different parameterisation — NOT built; the Nullius version is the one replicated trade-by-trade.

## Published results

- QS original: 103 trades since 1993, 90% win, +1.2%/trade, profit factor 4. (QS also cites a video version: 83 trades, ~90% win, ~1.4%/trade. The two QS counts do not match each other — see Nullius.)
- Nullius replication (SPY, 1994–2026): 89 trades, 89.9% win, +1.29%/trade, profit factor 6.08); passed all four pre-set checks vs a random control after costs (2bp/round trip, no dividends; with dividends 91 trades, 90.1%, +1.38%). Average trade 4.9 days, longest 15; in market 433 of 8,256 days (~5.1%). $100k → $307,364 compounded vs SPY B&H +1,499% over the same days.
- **Pre-1993 failure (must stay in the docstring):** same rule on the S&P 500 price index 1950–Jan 1993: 143 trades, 70.6% win, −0.03%/trade, profit factor 0.97, percentile 4.2 vs random control — below a random day in the same uptrend. $100k → $91,787.

## Retrieval note

The QS article's numbered Trading Rules appendix (referred to as "rule 2" in the body) was not present in the fetched page text, and the article's equity-curve images are not retrievable as text. The Triple RSI rule itself is fully stated in the article body and in the Nullius replication, so nothing needed for the build is missing. The QS file here is an excerpt (Triple RSI section only) of the 12-strategy article.

## Library build

`sandbox_strategy_triplersi.py` (2026-11-24 sweep). Ours, Nullius window 1994–2026: 91 trades / 89.0% win / +1.36%/trade / PF 6.86 vs targets 89 / 89.9% / +1.29% / ~5.5. Full window 92 trades vs QS 103 (gap documented — likely QS window/RSI-seeding difference; Nullius is the tighter target). Equity standalone (cash 0%): 3.62%/yr, Sharpe 0.71, MaxDD −13.79%, in market 5.1% of days. Verdict VALIDATED, HOLD. See the strategy file's SOURCE section for the labeled deviations (close-based execution per the sources, not next-close; "declined 3 consecutive days" read as three daily declines; Wilder's RSI(5)).
