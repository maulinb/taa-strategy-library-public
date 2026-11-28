# The Strategy That Lost the Race but Survived the Crash — source record

- **Article:** https://medium.com/@Kryptera/the-strategy-that-lost-the-race-but-survived-the-crash-a7f1e18138f5
- **Title:** "The Strategy That Lost the Race but Survived the Crash"
- **Author:** Kryptera (Medium)
- **Published:** 2026-10-20T12:01:02Z
- **Captured:** 2026-10-27 (lead text only — see Retrieval note below)

## Rules + claims (verbatim from the retrieved text)

- "I wanted to test one of the simplest versions of this idea: **buy SPY the day after it closes down, then sell after a green day**. I ran it on SPY from its 1993 inception through today."
- "The unfiltered rule fires constantly. SPY closes red on roughly 45% of all trading days, so the raw version produces thousands of trades with a tiny edge per trade. Fees and slippage eat most of it."
- "So I narrowed the entries to the red days that actually hurt:"
  - "SPY must fall **at least 0.5%** that day"
  - "RSI(14) must be **below 35**, meaning the market is truly oversold"
- "Entries happen at the next day's open to avoid lookahead bias, with 0.01% fees and 0.02% slippage on every fill. The exit comes after the next green day."
- "I also built a mirror-image strategy as a control: buy after a big *up* day with RSI above 65."

## Published numbers

- Subtitle: "A 192-trade backtest on SPY that lost the Sharpe race but cut the worst drawdown from 55% to 17.7%"
- 192 trades; MaxDD 17.7% vs ~55% buy-and-hold; author verdict "lost the Sharpe race" (lower Sharpe than B&H despite the drawdown cut).
- CAGR/Sharpe are in the article's charts, not its text — not retrievable (see below).

## Retrieval note (2026-10-27)

Full article text beyond the lead was NOT retrievable in this session: Medium serves the remainder behind JS/paywall loading; direct fetch is blocked by Cloudflare; no full-page PDF could be produced from this environment (no live browser / headless Chromium available to this worker). The retrieved lead text is saved in `page-text.md` in this folder.

The build does not depend on the unretrieved text: the rules above pin the implementation, and the two hard anchors validate it exactly — our build reproduces **192 trades** and **MaxDD −17.73%** (published 17.7%), and B&H MaxDD −55.19% (published ~55%). Rule-reading choices that the text leaves open (close-to-close −0.5%; green day = close > prior close; exit at the open after the green day) are the readings that reproduce both anchors; alternatives were tested and give 155–184 trades. See the strategy file's SOURCE section for the variant table.

## Build

- `research/sandbox/sandbox_strategy_krypteradip.py` — modes `kryptera_dip` (headline), `kryptera_dip_mirror` (control).
- Spec: `docs/specs/krypteradip.md`.
- Measured (SPY 1993-01-29–2026-10-23, daily, rf=0): headline 3.31% CAGR / 0.436 Sharpe / −17.73% MaxDD, 192 trades, 65.1% win, +0.60% avg trade, PF 2.04, invested 5.8%. Mirror: −1.11% / −0.340 / −35.13%, 420 trades, 41.0% win, PF 0.77. B&H: 10.80% / 0.647 / −55.19%.
- Verdict: HONEST NEGATIVE (confirmed) — the per-trade edge is real (PF 2.04, mirror loses money) but the strategy loses the Sharpe race (0.436 vs 0.647) because it is invested only 5.8% of days. Promotion: NOT recommended as a standalone strategy; keep as a documented negative / per-trade-expectancy reference.
