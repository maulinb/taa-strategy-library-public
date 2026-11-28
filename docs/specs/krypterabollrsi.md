# Algorithm Strat: Kryptera Bollinger RSI Dip — "Removing It Made the Strategy Better" (krypterabollrsi)

Source: Kryptera, Medium, 2026-10-16, "I Added a Bollinger Band Filter to My RSI Strategy. Removing It Made the Strategy Better".
Literature: `docs/literature/web/kryptera-bollrsi/` (source.md + retrieved lead text; NO full-page PDF — Medium member-only).
Build: `research/sandbox/sandbox_strategy_krypterabollrsi.py`.
Status: sandbox only. LABELED RECONSTRUCTION, verdict MIXED — the article's central finding CONFIRMS exactly (removing the Bollinger filter roughly doubles CAGR, 3.29% → 6.21%, and lifts Sharpe 0.692 → 0.791), but the claimed 86% win rate does NOT match (ours: 77.8% with filter, 75.6% without). Promotion NOT recommended as a standalone strategy.

## Data

- `data/substack_ohlc.parquet` via `ensure_cache` (SPY daily adjusted OHLC 1993-01-29–2026-10-23).

## Signals (daily; signal at close t, execution at next open — NOT month-end)

- Wilder's RSI(2) on daily adjusted closes; Bollinger Bands (20-day SMA ± 2σ — textbook default; the article calls the filter "tweaked" without saying how, labeled D1).
- Entry: close < lower Bollinger Band AND RSI(2) < 15 AND RSI(2) lower than the day before AND close > 200-day SMA.
- Exit: at the open after the first close with RSI(2) ≥ 70.
- Single position; signals ignored while in a trade.
- Costs: 3bp per fill (author's house convention, labeled).

## Modes (one row per mode; modes are never collapsed)

| Mode | Rule | Exit |
|---|---|---|
| `kryptera_bollrsi` | Bollinger(20,2) + RSI(2)<15 falling + >200d SMA | Open after first close with RSI(2) ≥ 70 |
| `kryptera_bollrsi_nofilter` | Same WITHOUT the Bollinger filter | Same |

## Portfolio construction

- 100% SPY while in a trade, cash otherwise. One position at a time.

## Validation (2026-10-27, SPY 1993-01-29–2026-10-23, daily, rf=0)

| Mode | Ours CAGR / Sharpe / MaxDD | Trades / Win / Avg trade / Avg hold / PF / Invested |
|---|---|---|
| kryptera_bollrsi | 3.29% / 0.692 / −7.20% | 99 / 77.8% / +1.12% / 5.8d / 5.28 / 6.8% |
| kryptera_bollrsi_nofilter | 6.21% / 0.791 / −14.07% | 365 / 75.6% / +0.57% / 5.6d / 2.68 / 23.8% |
| B&H SPY (same window) | 10.80% / 0.647 / −55.19% | — / — / — / — / — / 100% |

Published: 86% win rate claimed (original recipe); removing the Bollinger filter made the strategy better (author's finding). Ours: with-vs-without ordering confirms exactly (CAGR 3.29% → 6.21%, Sharpe 0.692 → 0.791); win rate 77.8% vs claimed 86% (NOT matched — the claim was for "the original recipe" on an undisclosed window). The filter's value is per-trade quality (PF 5.28 vs 2.68, avg trade +1.12% vs +0.57%); its cost is idleness (invested 6.8% vs 23.8%). Worst drawdowns: with-filter peak 2025-02-28 → trough 2025-03-13 → recovered 2026-02-06 (Feb–Mar 2025 tariff selloff); no-filter peak 2011-07-20 → trough 2011-08-08 → recovered 2012-07-13. Distinct from sandbox_strategy_krypteraquietrsi.py (RSI(2) < 15 + 200-day SMA with a 5-day-MA exit — no Bollinger filter, no falling-RSI condition, different exit) and sandbox_strategy_qlrsi2dips.py (stock-level PIT rule).
