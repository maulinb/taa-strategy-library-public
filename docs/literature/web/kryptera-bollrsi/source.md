# I Added a Bollinger Band Filter to My RSI Strategy — source record

- **Article:** https://medium.com/@Kryptera/i-added-a-bollinger-band-filter-to-my-rsi-strategy-removing-it-made-the-strategy-better-3b1c42843a8d
- **Title:** "I Added a Bollinger Band Filter to My RSI Strategy. Removing It Made the Strategy Better"
- **Author:** Kryptera (Medium)
- **Published:** 2026-10-16
- **Captured:** 2026-10-27 (lead text only — see Retrieval note below)

## Rules + claims (verbatim from the retrieved text)

1. "A tweaked Bollinger filter: the close must be below the lower band."
2. "RSI applied twice: RSI is below 15 and lower than the day before."
3. "A market regime filter: only trade when the close is above the 200-day moving average."
4. "An indicator-based exit: sell when RSI climbs back to 70."
- "The article claimed an 86% win rate. It didn't say what RSI length to use, so I assumed RSI(2)..."
- "I coded it in Python with vectorbt, added fees and slippage, and filled trades at the next day's open..."
- The author's finding (title): removing the Bollinger filter made the strategy better.

## Retrieval note (2026-10-27)

Full article text beyond the lead was NOT retrievable in this session: Medium serves the remainder behind JS/paywall loading; no full-page PDF could be produced from this environment (no live browser / headless Chromium available to this worker). The retrieved lead text is saved in `page-text.md` in this folder.

Validation: the with-vs-without ordering confirms exactly (ours: removing the filter doubles CAGR 3.29% → 6.21% and lifts Sharpe 0.692 → 0.791); the 86% win-rate claim does NOT match (ours: 77.8% with filter). The "tweaked" Bollinger parameters are unspecified — the build uses the standard 20-period, 2σ bands (labeled D1). See the strategy file's SOURCE section.
