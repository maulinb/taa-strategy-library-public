# AlphaPilot — Chip Momentum Rotation

- **URL:** https://www.alphapilot.tech/playbooks/chip-momentum-rotation-428-backtest-on-10-semiconductor-perps-ac308b
- **Captured:** 2026-11-22 (page fetched live; full text in
  `page-text.md`; full-page PDF in `paper-page.pdf`, rendered
  from the server-side HTML via headless Chromium — the live
  page load through the VM proxy fails, so the PDF is a print
  of the fetched HTML, not a live-browser screenshot; text
  verified complete, 5 pages, 1,287 words)
- **Author:** an AlphaPilot user (practitioner strategy page)
- **Published:** 2026-10-30T18:25:37Z

## The rule (exact, as published)

Ten chip stocks, one question every Monday: which ones are still
climbing? Holds up to four semiconductor perpetuals with the
strongest six-month trend; the rest in cash.

1. **Measure the trend.** For each chip, compute the price
   change from 125 trading days ago to 5 trading days ago —
   roughly a six-month return that leaves out the most recent
   week. `mom_i = P(i,t−5)/P(i,t−125) − 1`.
2. **Drop the losers.** Any chip with a zero or negative score
   is out.
3. **Pick the leaders.** Rank the remaining chips and keep the
   top four.
4. **Fill four equal slots.** Each pick gets 25% of the account.
   If fewer than four chips qualify, the empty slots stay in
   cash.
5. **Repeat next Monday.** No trading between rebalances.

Universe: NVDA, AMD, TSM, MU, INTC, AVGO, AMAT, ASML, MRVL,
QCOM — traded as USDC-margined perpetuals. Data: daily bars,
2022-01-01 to 2026-10-28. Long only, 1x leverage.

## Published results (Jan 2022 → Oct 28, 2026)

| | |
|---|---|
| Total return | +428.48% (benchmark +325%) |
| Annual return | +41.18% |
| Sharpe | 1.02 |
| Max drawdown | 45.41%, mostly in the 2022 chip bear market |
| Costs | 438 trades, 2.2% of capital at 0.03% friction per trade; no funding cost |
| Exposure | 84.7% of capital invested on average; fully in cash Jul–Oct 2022 |
| Hit rate | 32 of 58 months positive; best Apr 2026 +43.6%, worst Jul 2026 −29.9% |

$10,000 grew to about $52,800. By end-2025 the account was up
only ~112%; most of the remaining gain came in 2026, when four
months returned between 25% and 44%. 2022: January −19.7%,
April −17.1%; Jul–Oct 2022 every chip had a negative six-month
score, so the strategy held only cash. Early 2025: about −29%
Feb–Apr. Jul 2026: −29.9%.

## Author's caveats (as published, quoted)

- "Historical backtest results do not predict future returns.
  Not investment advice."
- "Keep the risks in mind. The strategy holds one sector with
  four concentrated positions, and a large share of the gain
  came from one exceptional year. A 45% drawdown is a real
  possibility with this design."

## Ideas to improve it (page's own proposals, NOT implemented)

- **Idea 1:** Size positions by volatility — scale down each
  pick when its recent volatility is high.
- **Idea 2:** Blend fast and slow momentum — average three
  windows of about 1, 3 and 6 months, all skipping the last
  week, so the score turns negative sooner when a trend breaks.
