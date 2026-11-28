# The Quiet Strategy — source record

- **Article:** https://medium.com/@Kryptera/the-quiet-strategy-what-happens-when-you-only-buy-the-s-p-500s-worst-days-d575512d9ecf
- **Title:** "The Quiet Strategy: What Happens When You Only Buy the S&P 500's Worst Days"
- **Author:** Kryptera (Medium)
- **Published:** 2026-10-13
- **Captured:** 2026-10-27 (lead text only — see Retrieval note below)

## Rules + claims (verbatim from the retrieved text)

1. "Structural filter — only trade when price is above its 200-day moving average."
2. "Entry trigger — a 2-period RSI dropping below 15."
3. Exit: the strategy "steps back out the moment price reclaims its short-term average" (paraphrased from the lead; read as the first close above the 5-day SMA — the standard Connors exit, labeled D1 in the strategy file).
- Published numbers: "a rule-based backtest of a 2-period RSI dip buyer on SPY, 1993–2026 — and why 633 trades and a 70% drawdown cut matter more than the CAGR gap." Anchors: 633 trades; MaxDD cut ~70% vs B&H.

## Retrieval note (2026-10-27)

Full article text beyond the lead was NOT retrievable in this session: Medium serves the remainder behind JS/paywall loading; no full-page PDF could be produced from this environment (no live browser / headless Chromium available to this worker). The retrieved lead text is saved in `page-text.md` in this folder.

Validation gap (honest): the MaxDD-cut claim confirms (ours: 73.6% cut) but the 633-trade anchor does NOT reproduce — our build gives 392 trades, and 12 rule-reading variants (Wilder vs SMA RSI(2); 200-day SMA vs EMA vs no filter; exits at 5/10/20-day MA, RSI 50–70, prior high) give 361–1,180 trades, none 633. The member-only remainder likely holds a different exit or entry detail. See the strategy file's SOURCE section.
