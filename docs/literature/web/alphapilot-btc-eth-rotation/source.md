# AlphaPilot — BTC/ETH Rotation Long-Short: Ride the Leader, Short the Laggard

- **URL:** https://www.alphapilot.tech/playbooks/btc-eth-rotation-with-a-trend-filter-274-backtest-983773
- **Captured:** 2026-11-24 (page fetched live; full text in
  `page-text.md`; full-page PDF in `paper-page.pdf`, rendered
  from the server-side HTML via headless Chromium — the live
  page load through the VM proxy fails, so the PDF is a print
  of the fetched HTML, not a live-browser screenshot; text
  verified complete, 7 pages, all headline figures present)
- **Author:** an AlphaPilot user (practitioner strategy page)
- **Published:** 2026-11-19T04:52:52Z; **Updated:** 2026-11-19T05:04:11Z

## The rule (exact, as published)

Two coins, one decision each day: own the leader when it is
trending up, short the laggard when it is trending down, and
hold cash when the signals disagree.

1. **Measure.** Every day, for each coin, from daily closing
   prices: `mom = close / delay(close, 20) - 1` (20-day return)
   and `trend = close / mean(close, 50) - 1` (distance from the
   50-day average).
2. **Rank.** The coin with the higher 20-day return is the
   leader; the other is the laggard.
3. **Go long if you can.** If the leader trades above its
   50-day average, put 100% of equity long the leader.
4. **Otherwise go short if you can.** If the leader is below
   its average but the laggard is also below *its* average, put
   100% of equity short the laggard.
5. **Otherwise hold cash.** The strategy trades only when the
   target position changes. It always holds one full-size
   position or no position.

**The detail that stops whipsaw: a switching band.** The
strategy keeps the current leader until the other coin's
20-day return is **more than 2 percentage points** higher.
The band only applies while a position is open. From cash, the
coin with the higher momentum becomes the leader.

Universe: BTC and ETH, traded as USDC-margined perpetuals
(BTC-USDC-PERP, ETH-USDC-PERP). Data: daily bars, 23 March
2025 to 18 November 2026. Starting capital $10,000. 0.03%
friction rate on each trade.

## Published results (Mar 23, 2025 → Nov 18, 2026)

| | |
|---|---|
| Total return | +344.05% (benchmark −17.1%) |
| Annual return | +145.45% |
| Sharpe ratio | 1.90 |
| Max drawdown | 24.28% |
| Best month | August 2026, +31.9% |
| Worst month | March 2026, −18.8% |
| Positive months | 14 of 21 |
| Trades | 101 (~1 every six days) |
| Average long exposure | 60% |
| Average short exposure | 34% |
| Cash | ~6% (remainder) |

## What it cost to run (page's own cost section)

Trading fees reduced the return by 6.4%. Perpetual funding
reduced it by 14.0%, more than twice the fees. "This matters
for a strategy that is long perps most of the time, because
long positions pay funding when demand for longs is high."

## Claims ledger (what we checked)

- Benchmark −17.1% = equal-weight BTC/ETH buy-and-hold on the
  same window (verified exactly in our run) — the page never
  defines its benchmark, but the equal-weight reading matches
  to the tenth.
- Monthly extremes match (ours best +32.6% vs +31.9%, worst
  −19.4% vs −18.8%, same months).
- Trade count reconciles exactly: 100 leg-trades + the initial
  entry = 101.
- KNOWN DISCREPANCIES (annotated in the strategy docstring,
  spec, and paper-map row, not hidden): MaxDD ours −32.47%
  vs −24.28% (−8.2pp deeper); total/CAGR ours +362.2% /
  151.97%/yr vs +344.05% / +145.45%/yr (+18.2pp / +6.5pp
  high); state mix ours long 59% / short 41% / cash 0% vs
  page 60% / 34% / ~6%. Leading suspect for the gaps:
  unmodeled perp funding (page: −14.0%) plus perp-vs-spot
  price differences around the Feb–Aug 2026 drawdown.
- CORRECTION to the sandbox note: the sandbox docstring said
  funding was "not quantified on the page". The live page DOES
  quantify it (funding −14.0%, fees −6.4% — see "What it cost
  to run" above). The promoted docstring corrects this; funding
  remains unmodeled in the build.

## Merge note (attempt-39 integration, 2026-11-24)

Two independent captures of this source existed: the literature-coverage capture (main — a 4-page ReportLab text-rendered PDF and a shorter source.md) and the promotion capture (branch — a 7-page Chromium print of the server-side HTML and the fuller source.md/page-text.md above). The promotion capture supersedes the literature capture for the PDF and the source summary; the sandbox library-build note from the earlier capture is superseded by the promoted file's SOURCE section and the paper-map row (corrected figures +362.2% / 151.97%/yr / Sharpe 2.96 / MaxDD -32.47%).
