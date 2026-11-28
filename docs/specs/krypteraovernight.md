# Algorithm Strat: Kryptera Overnight 10-Day Low — "The Strategy That Only Works 7% of the Time" (krypteraovernight)

Source: Kryptera, Medium, 2026-10-21, "The Strategy That Only Works 7% of the Time (And Why That's the Point)".
Literature: `docs/literature/web/kryptera-overnight/` (source.md + retrieved lead text; NO full-page PDF — Medium blocked direct fetch; article's Python code block not retrievable).
Build: `research/sandbox/sandbox_strategy_krypteraovernight.py`.
Status: sandbox only. LABELED RECONSTRUCTION, verdict HONEST NEGATIVE (confirmed) — the Sharpe tie is real (0.692 vs B&H 0.647) but vacuous: CAGR 1.74% vs B&H 10.80% at 7.5% exposure cannot compound. Promotion NOT recommended as a standalone strategy; keep as a documented negative and conditional-overnight reference.

## Data

- `data/substack_ohlc.parquet` via `ensure_cache` (SPY daily adjusted OHLC 1993-01-29–2026-10-23).

## Signals (daily; signal at close t, buy at close t, sell at next open — NOT month-end)

- Entry: close is the lowest close of the trailing N closes (headline N = 10) AND close > 200-day SMA.
- Execution: buy the signal close, sell the next morning's open. One-night holds; consecutive signals give consecutive independent one-night trades.
- No stop loss, no indicator stack.
- Costs: 1bp fees + 2bp slippage per fill (3bp/fill).

## Modes (one row per mode; modes are never collapsed)

| Mode | Lookback N | Universe |
|---|---|---|
| `kryptera_overnight10` | 10 (headline) | SPY |
| `kryptera_overnight5` | 5 (sweep) | SPY |
| `kryptera_overnight15` | 15 (sweep) | SPY |
| `kryptera_overnight20` | 20 (sweep) | SPY |

## Portfolio construction

- 100% SPY for one night when the signal fires, cash otherwise.

## Validation (2026-10-27, SPY 1993-01-29–2026-10-23, daily, rf=0)

| Mode | Ours CAGR / Sharpe / MaxDD | Trades / Win / Avg trade / PF / Invested |
|---|---|---|
| kryptera_overnight10 | 1.74% / 0.692 / −6.54% | 635 / 61.1% / +0.093% / 1.59 / 7.5% |
| kryptera_overnight5 | 1.71% / 0.537 / −12.21% | 1192 / 58.9% / +0.049% / 1.30 / 14.0% |
| kryptera_overnight15 | 1.24% / 0.563 / −7.60% | 427 / 61.6% / +0.099% / 1.60 / 5.0% |
| kryptera_overnight20 | 0.82% / 0.412 / −6.13% | 320 / 60.3% / +0.088% / 1.50 / 3.8% |
| B&H SPY (same window) | 10.80% / 0.647 / −55.19% | — / — / — / — / — / 100% |

Published: Sharpe ties B&H (ours: 0.692 vs 0.647 — tie, confirmed); CAGR loses badly (ours: 1.74% vs 10.80% — confirmed); 7% time in market (ours: 7.5% — match). N=10 is the best Sharpe of the sweep; the edge decays as N grows. Distinct from strategy_overnight.py (unconditional overnight legs / Haghani overnight-only / sector overnight momentum) and strategy_nightmom.py (cross-sectional stock-level overnight momentum, monthly) — this build is a conditional single-index overnight dip-buy.
