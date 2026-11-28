# Source capture — Quantora "Q Market Breadth" (PANIC END x2)

- **Source:** Quantora, "Q Market Breadth" (TradingView indicator, open-source script)
- **URL:** https://www.tradingview.com/script/l8YeBG3G-Q-Market-Breadth/
- **Captured:** 2026-10-24 (page text via browser fetch; no PDF version exists — TradingView script pages have no PDF export)
- **Surfaced via:** Quantocracy Quant Mashup (community lane), Oct 2026

## Rule (complete, from the page text)

Breadth = INDEX:S5FI, the percentage of S&P 500 stocks trading above their
50-day moving average; states read from the previous daily close (no intraday
repainting): NORMAL >= 30, WEAK < 30, PANIC < 20, PANIC+ < 15.

PANIC END x2 fires when ALL THREE hold:
1. Breadth climbs back above 20 for the second time within 60 calendar days.
2. No confirmed recovery in between (3 consecutive days at or above 30 resets the chain).
3. The S&P 500 is in a correction: SPY at least 10% below its 52-week high.

Cycle: start at the close of the x2 day. Hold until breadth reaches 60. A new
dip into PANIC before that does not end it. When breadth reaches 60: if the
gain is below 2%, the cycle ends. Otherwise a stop locks 50% of the gain.
After that, the cycle ends at the stop or at the next PANIC.

Costs: 0.2% per cycle (hypothetical, before taxes). Sample: 9 completed cycles
on SPY over the full available history (since 1993). The author warns the
sample is small and the table is "an illustration of historical behavior, not
a forecast". The same cycle is calculated live on SPY, QQQ, DIA, XLK and OEF.

## Published numbers

No headline CAGR/Sharpe/MaxDD. The indicator publishes only a live
track-record table (cycles completed, share positive, average return per
completed cycle) whose values are rendered on the chart, not in the page
text. The only hard published target is the cycle count: 9 completed cycles
on SPY since 1993.

## Build

Sandbox build: `research/sandbox/sandbox_strategy_panicend2.py` (modes
`panicend2_spy`, `panicend2_qqq`). Spec: `docs/specs/panicend2.md`.
Measured (2026-10-24): SPY mode CAGR 2.10% / Sharpe 0.33 / MaxDD -26.68%,
14 completed cycles in 1996-2026 (vs published 9 since 1993 — gap disclosed
in-file, not tuned away); QQQ mode 2.82% / 0.33 / -32.81%, 13 cycles.
Verdict: PARTIAL-STRUCTURAL; promotion recommendation HOLD (trails B&H by
~8pp/yr; turning-point marker, not a return engine).
