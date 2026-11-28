# Algorithm Strat: Kryptera Dip-Buy — "The Strategy That Lost the Race but Survived the Crash" (krypteradip)

Source: Kryptera, Medium, 2026-10-20, "The Strategy That Lost the Race but Survived the Crash".
Literature: `docs/literature/web/kryptera-dipbuy/` (source.md + retrieved lead text; NO full-page PDF — Medium blocked direct fetch).
Build: `research/sandbox/sandbox_strategy_krypteradip.py`.
Status: sandbox only. LABELED RECONSTRUCTION, verdict HONEST NEGATIVE (confirmed) — per-trade edge is real (PF 2.04, mirror control loses money) but the strategy loses the Sharpe race (0.436 vs B&H 0.647) because it is invested only 5.8% of days. Promotion NOT recommended as a standalone strategy.

## Data

- `data/substack_ohlc.parquet` via `ensure_cache` (SPY daily adjusted OHLC 1993-01-29–2026-10-23).

## Signals (daily; signal at close t, execution at next open — NOT month-end)

- Wilder's RSI(14) on daily adjusted closes.
- Entry: close-to-close return ≤ −0.5% AND RSI(14) < 35.
- Exit: at the open after the first green day (close > prior close).
- Single position; signals ignored while in a trade.
- Costs: 0.01% fees + 0.02% slippage per fill (3bp/fill).
- Mirror control: close-to-close return ≥ +0.5% AND RSI(14) > 65; exit at the open after the first red day.

## Modes (one row per mode; modes are never collapsed)

| Mode | Rule | Exit |
|---|---|---|
| `kryptera_dip` | −0.5% day + RSI(14) < 35 | Open after first green day |
| `kryptera_dip_mirror` | +0.5% day + RSI(14) > 65 | Open after first red day |

## Portfolio construction

- 100% SPY while in a trade, cash otherwise. One position at a time.

## Validation (2026-10-27, SPY 1993-01-29–2026-10-23, daily, rf=0)

| Mode | Ours CAGR / Sharpe / MaxDD | Trades / Win / Avg trade / Avg hold / PF / Invested |
|---|---|---|
| kryptera_dip | 3.31% / 0.436 / −17.73% | 192 / 65.1% / +0.60% / 2.6d / 2.04 / 5.8% |
| kryptera_dip_mirror | −1.11% / −0.340 / −35.13% | 420 / 41.0% / −0.09% / 3.1d / 0.77 / 15.0% |
| B&H SPY (same window) | 10.80% / 0.647 / −55.19% | — / — / — / — / — / 100% |

Published: 192 trades (ours: 192 — EXACT match); MaxDD 17.7% vs ~55% B&H (ours: −17.73% vs −55.19% — match); "lost the Sharpe race" (ours: 0.436 < 0.647 — confirmed). Rule-reading variants were tested against the 192-trade anchor: open-to-close −0.5% gives 174 trades; exit at the green close gives 159 trades; the close-to-close / open-after-green-day reading is the unique match on both anchors. Distinct from strategy_rsi2.py (RSI(2) probability-weighted, 5 assets), sandbox_strategy_connorsrsi.py (RSI(4) < 25 + SMA200 guard, RSI exit), strategy_ibsmeanrev.py (IBS-based, QQQ).
