# Algorithm Strat: Connors RSI(4) — RSI25, Connors & Alvarez (2009) (connorsrsi)

Source: Connors & Alvarez (2009), *High Probability ETF Trading*, RSI25 chapter; Quantified Strategies 2025 recap.
Literature: `docs/literature/connors_rsi25_2009/` (source.md; NO PDF — commercial book).
Build: `research/sandbox/sandbox_strategy_connorsrsi.py`.
Status: sandbox only. LABELED RECONSTRUCTION (SPY/QQQ, 1993–2026), verdict PARTIAL — per-trade edge replicates in direction at ~1/3 the book's size; exit-55 beats exit-75 as the recap claims.

## Data

- `data/substack_ohlc.parquet` via `ensure_cache` (SPY/QQQ daily adjusted closes 1993-01-04–2026-10-23).

## Signals (daily; signal at close t, execution at next open)

- Wilder's RSI(4); 200-day SMA on close.
- Entry: close > 200-day SMA AND RSI(4) < 25.
- Exit: RSI(4) > 55 (base / recap) or > 75 (Connors' original).
- Aggressive: add a second unit while RSI(4) < 20.
- No stop loss.

## Modes (one row per mode; modes are never collapsed)

| Mode | Universe | Exit | Aggressive |
|---|---|---|---|
| `spy_exit55` | SPY | RSI(4) > 55 | No |
| `qqq_exit55` | QQQ | RSI(4) > 55 | No |
| `ew_exit55` | SPY+QQQ EW sleeves | RSI(4) > 55 | No |
| `spy_aggr` | SPY | RSI(4) > 55 | Yes (add unit < 20) |
| `qqq_aggr` | QQQ | RSI(4) > 55 | Yes (add unit < 20) |
| `spy_exit75` | SPY | RSI(4) > 75 | No |

## Portfolio construction

- Per-ETF sleeve: 0/1 unit (2 units while RSI(4) < 20 in aggressive modes); cash when flat. EW mode averages the two sleeves.

## Validation (2026-10-24, SPY/QQQ 1993–2026)

| Mode | Ours CAGR / Sharpe / MaxDD | Trades / Win / Avg trade / Avg hold / PF |
|---|---|---|
| spy_exit55 | 1.67% / 0.310 / −12.65% | 201 / 67.7% / +0.30% / 5.2d / 1.54 |
| qqq_exit55 | 1.83% / 0.257 / −20.59% | 161 / 65.2% / +0.33% / 5.9d / 1.55 |
| ew_exit55 | 1.87% / 0.320 / −13.00% | — |
| spy_aggr | 2.71% / 0.322 / −23.43% | 201 / 75.1% / +0.50% / 5.2d / 1.65 |
| qqq_aggr | 3.67% / 0.315 / −29.65% | 161 / 70.8% / +0.68% / 5.9d / 1.76 |
| spy_exit75 | 0.69% / 0.123 / −30.55% | 154 / 57.8% / +0.18% / 15.8d / 1.21 |

Book (20 ETFs): 77% winners, +1.06% average trade, ~6-day average hold, 786 signals. Ours: win rate 65–75% (direction right), avg trade +0.30–0.68% (~1/3 of the book's), avg hold 5.2–5.9d (matches ~6d). Gap is consistent with next-open execution (vs the book's signal-close trades) plus a 2-ETF universe vs the book's 20. The recap's 5-position figures (76% / 8.5% CAGR / 16.2% MaxDD / PF 1.76) are UNVERIFIED — not a validation target for this 2-ETF build. Distinct from strategy_rsi2.py (RSI(2), probability-weighted entry, 5-day-MA exit).
