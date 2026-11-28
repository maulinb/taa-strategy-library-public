# Algorithm Strat: Kryptera Quiet RSI Dip — "The Quiet Strategy" (krypteraquietrsi)

Source: Kryptera, Medium, 2026-10-13, "The Quiet Strategy: What Happens When You Only Buy the S&P 500's Worst Days".
Literature: `docs/literature/web/kryptera-quietrsi/` (source.md + retrieved lead text; NO full-page PDF — Medium member-only).
Build: `research/sandbox/sandbox_strategy_krypteraquietrsi.py`.
Status: sandbox only. LABELED RECONSTRUCTION, verdict PARTIAL — the published "~70% drawdown cut" confirms (ours: 73.6% cut) and the per-trade edge is strong (PF 2.32, 73.5% win, Sharpe 0.713 > B&H 0.647), but the 633-trade anchor does NOT reproduce (ours: 392 across 12 rule-reading variants). Promotion NOT recommended until the 633 gap is resolved against the full article text.

## Data

- `data/substack_ohlc.parquet` via `ensure_cache` (SPY daily adjusted OHLC 1993-01-29–2026-10-23).

## Signals (daily; signal at close t, execution at next open — NOT month-end)

- Wilder's RSI(2) on daily adjusted closes.
- Entry: RSI(2) < 15 AND close > 200-day SMA.
- Exit: at the open after the first close above the 5-day SMA (headline) / at that close (variant). "Reclaims its short-term average" is read as the 5-day SMA — the standard Connors exit (labeled D1).
- Single position; signals ignored while in a trade.
- Costs: 3bp per fill (author's house convention, labeled).

## Modes (one row per mode; modes are never collapsed)

| Mode | Rule | Exit | Fill |
|---|---|---|---|
| `kryptera_quietrsi` | RSI(2) < 15 + close > 200d SMA | Open after first close > 5d SMA | Next open |
| `kryptera_quietrsi_closefill` | Same | At the close > 5d SMA | Signal close |

## Portfolio construction

- 100% SPY while in a trade, cash otherwise. One position at a time.

## Validation (2026-10-27, SPY 1993-01-29–2026-10-23, daily, rf=0)

| Mode | Ours CAGR / Sharpe / MaxDD | Trades / Win / Avg trade / Avg hold / PF / Invested |
|---|---|---|
| kryptera_quietrsi | 5.03% / 0.713 / −14.59% | 392 / 73.5% / +0.43% / 4.3d / 2.32 / 20.0% |
| kryptera_quietrsi_closefill | 5.21% / 0.736 / −14.30% | 392 / 73.2% / +0.45% / 4.3d / 2.40 / 20.0% |
| B&H SPY (same window) | 10.80% / 0.647 / −55.19% | — / — / — / — / — / 100% |

Published: 633 trades; MaxDD cut ~70% vs B&H. Ours: MaxDD cut −14.59% vs −55.19% = 73.6% (confirms ✓); trades 392 vs 633 (NOT matched ✗). Twelve rule-reading variants tested against the 633 anchor: Wilder vs SMA-based RSI(2); 200-day SMA vs EMA vs no filter; exits at close > 5/10/20-day MA, RSI > 50/55/60/65/70, close > prior high — closest were SMA-RSI(2) + 200-day filter + 5-day-MA exit (738) and Wilder RSI(2) with NO 200-day filter + RSI>50 exit (584). No faithful reading of the retrieved rules reproduces 633; the member-only remainder likely holds a different exit or entry detail. Worst drawdown: peak 2011-07-13 → trough 2011-08-08 → recovered 2013-01-02 (2011 debt-ceiling selloff). Distinct from sandbox_strategy_qlrsi2dips.py (stock-level PIT S&P 500 RSI(2)-dip rule), strategy_rsi2.py (RSI(2) probability-weighted 5-asset rotation), sandbox_strategy_connorsrsi.py (RSI(4) < 25).
