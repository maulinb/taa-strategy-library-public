# Algorithm Strat: Kryptera SPY Dip-Buy — "The Strategy That Lost the Race but Survived the Crash" (Kryptera, Medium, Oct 20, 2026) (krypteradipbuy)

Source: Kryptera, Medium, Oct 20, 2026 — https://medium.com/@Kryptera/the-strategy-that-lost-the-race-but-survived-the-crash-a7f1e18138f5
Literature: `docs/literature/` (NO PDF — web source; article text verified from the Medium URL, 2026-10-28).
Build: `research/sandbox/sandbox_strategy_krypteradipbuy.py`.
Status: sandbox only. LABELED RECONSTRUCTION, verdict HONEST NEGATIVE — both published anchors reproduce exactly (192 trades, MaxDD 17.7% vs ~55% B&H), and the author's verdict ("lost the Sharpe race") is confirmed: Sharpe 0.402 vs 0.583 B&H, CAGR 3.30% vs 10.79%. The drawdown cut is not worth the return given up.

## Data

- `data/substack_ohlc.parquet` via `ensure_cache` (SPY daily adjusted OHLC 1993-01-29–2026-10-23, 8,492 trading days). The brief points at `data/taa_prices.csv`, but that panel is close-only and this rule needs opens for next-open execution; its SPY closes agree with the OHLC panel to within ~0.3% (dividend-adjustment vintage). Window ends 2026-10-23, three trading days past the article date.

## Signals (daily; signal at close t, execution at next open)

- Wilder's RSI(14) on daily closes (alpha 1/14 — standard RSI; smoothing not specified in the article, labeled inference).
- Day return = close_t / close_{t-1} − 1. A "green day" is a close above the prior close (the article's language is close-to-close: "closes down" / "closes red").
- Entry (dip_buy): day return ≤ −0.5% AND RSI(14) < 35, both at the same close. Buy at the next day's open.
- Entry (mirror_control): day return ≥ +0.5% AND RSI(14) > 65 ("big up day" read as the symmetric +0.5%; the article gives no number). Buy at the next day's open.
- Exit (both modes): after the next green day — the first close after entry with close above the prior close — sell at the following open. The entry day itself can be that green day (1-day hold). No stop loss, no pyramiding, one trade at a time; cash while flat.
- Costs: 0.01% fees + 0.02% slippage = 0.03% per fill, applied at entry and at exit (the exit day also captures the overnight gap from the last held close to the exit open).
- A trade still open at the end of the data is closed at the last close for stats (none occurs in this window).

## Modes (one row per mode; modes are never collapsed)

| Mode | Universe | Entry | Exit |
|---|---|---|---|
| `dip_buy` | SPY | Day ≤ −0.5% AND RSI(14) < 35 | Open after next green close |
| `mirror_control` | SPY | Day ≥ +0.5% AND RSI(14) > 65 | Open after next green close |

## Portfolio construction

- Single sleeve: 100% SPY while in a trade, cash while flat. Dip-buy is invested 3.6% of days; mirror control 12.7%.

## Validation (2026-10-28, SPY 1993-01-29–2026-10-23; repo stats: CAGR by calendar years, Sharpe = CAGR/vol)

| Mode | Ours CAGR / Vol / Sharpe / MaxDD | Trades / Win / Avg trade / Avg hold / PF / Invested |
|---|---|---|
| dip_buy | 3.30% / 8.22% / 0.402 / −17.74% | 192 / 65.1% / +0.60% / 2.58d / 2.04 / 3.6% |
| mirror_control | −1.51% / 4.56% / −0.332 / −43.12% | 543 / 50.1% / −0.14% / 2.98d / 0.67 / 12.7% |
| SPY buy-and-hold (same window) | 10.79% / 18.52% / 0.583 / −55.19% | — |

Published anchors (article text): 192 trades — EXACT match. MaxDD 17.7% vs ~55% B&H — match (−17.74% vs −55.19% ours). Author's verdict "lost the Sharpe race" — CONFIRMED (0.402 vs 0.583). CAGR/Sharpe are in the article's charts, not its text, and were not recoverable — the figures above are ours-only measurements, never the author's numbers.

Interpretation check: four readings of (green-day definition × exit timing) were tested. Only close-above-prior-close + exit at the next open reproduces BOTH anchors (192 trades and −17.74% MaxDD); the alternatives give 190 trades and/or −17.2% to −20.7% MaxDD. The verdict is robust to the ambiguity: even the most favourable reading (exit at the green day's close) gives Sharpe 0.541, still below B&H 0.583.

What the numbers say: the per-trade edge is real but tiny — +0.60% per trade, 65.1% win rate, profit factor 2.04 — and the mirror control loses money (−0.14% per trade), so dip-buying genuinely beats buying strength. But the strategy is invested only 3.6% of days, so the edge compounds to just 3.30% CAGR against 10.79% for doing nothing. The worst single trade (−8.26%, entered Fri Sep 7, 2001, held across the 9/11 market closure) is a reminder the 2.6-day average hold still carries gap risk.

## Drawdown anatomy (observed)

- Worst: peak 2018-10-16 → trough 2020-03-23, −17.74%. A 17-month grind: losing dip-buys into Dec 2018 (−5.19% on the Dec 18 entry), small losers through 2019, then the COVID waterfall (Mar 12 entry −5.85%, Mar 17 −3.65%).
- Near-tie: peak 2008-09-30 → trough 2008-10-10, −17.73% in ten days — dip-buys chained into the post-Lehman crash leg (RSI < 35 stays pinned in a crash, so the filter fires repeatedly into a falling market).
- Worst single trade: 2001-09-07 entry, −8.26% (9/11 gap).
