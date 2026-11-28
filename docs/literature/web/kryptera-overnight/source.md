# The Strategy That Only Works 7% of the Time (And Why That's the Point) — source record

- **Article:** https://medium.com/@Kryptera/the-strategy-that-only-works-7-of-the-time-and-why-thats-the-point-76a34a956942
- **Title:** "The Strategy That Only Works 7% of the Time (And Why That's the Point)"
- **Author:** Kryptera (Medium)
- **Published:** 2026-10-21T12:01:02Z
- **Captured:** 2026-10-27 (lead text only — see Retrieval note below)

## Rules + claims (verbatim from the retrieved text)

- "Most backtest stories end with a hero equity curve. This one doesn't. It ends with a strategy that **ties Buy & Hold on Sharpe** and **loses badly on CAGR**."
- "## The Idea"
- "I found a simple overnight idea in a trading article:"
  1. "SPY closes at a **new 10-day closing low**."
  2. "SPY is still **above its 200-day moving average**, so the long-term trend is intact."
  3. "**Buy the close. Sell the next morning's open.**"
- "There's no stop-loss, no indicator stack and no holding period. The position lasts one night, from the 4:00 PM close to the 9:30 AM open."
- "The article didn't disclose its lookback window, so I picked N = 10 and built a sweep to test the others. I assumed 1bp in fees and 2bps in slippage on every fill, entry and exit, and ran 1993 to 2025 on SPY."

## Published numbers

- Subtitle: "It matched Buy & Hold's Sharpe with 7% exposure. The other 93% is where it gets interesting."
- Ties B&H on Sharpe; loses badly on CAGR; in the market 7% of the time (93% cash).
- The article contains a full Python code block — not retrievable (see below).

## Retrieval note (2026-10-27)

Full article text and the Python code block were NOT retrievable in this session: Medium serves the remainder behind JS/paywall loading; direct fetch is blocked by Cloudflare; no full-page PDF could be produced from this environment (no live browser / headless Chromium available to this worker). The retrieved lead text is saved in `page-text.md` in this folder.

The build does not depend on the unretrieved code: the stated rules (steps 1–3 + costs + N=10) pin the implementation, and the summary claims validate it — our build gives 7.5% time in market (published 7%), Sharpe 0.692 vs B&H 0.647 (published "ties B&H on Sharpe"), CAGR 1.74% vs B&H 10.80% (published "loses badly on CAGR"). See the strategy file's SOURCE section.

## Build

- `research/sandbox/sandbox_strategy_krypteraovernight.py` — modes `kryptera_overnight10` (headline N=10), `kryptera_overnight5/15/20` (N-sweep).
- Spec: `docs/specs/krypteraovernight.md`.
- Measured (SPY 1993-01-29–2026-10-23, daily, rf=0): N=10: 1.74% CAGR / 0.692 Sharpe / −6.54% MaxDD, 635 trades, 61.1% win, +0.093% avg trade, PF 1.59, invested 7.5%. N=5: 1.71% / 0.537 / −12.21% (1192 trades, 14.0%). N=15: 1.24% / 0.563 / −7.60% (427 trades, 5.0%). N=20: 0.82% / 0.412 / −6.13% (320 trades, 3.8%). B&H: 10.80% / 0.647 / −55.19%.
- Verdict: HONEST NEGATIVE (confirmed) — the Sharpe tie is real but vacuous (tiny volatility, not competitive return); CAGR 1.74% vs B&H 10.80% at 7.5% exposure cannot compound. Promotion: NOT recommended as a standalone strategy; keep as a documented negative and as the overnight-dip-buy reference (the conditional-overnight pattern is distinct from the library's unconditional overnight legs).
