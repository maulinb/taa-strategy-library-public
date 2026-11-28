# Algorithm Strat: Adaptive Hedge — Renevier (BestFolio, 2026-09-15) (adaptivehedge)

Source: BestFolio, "Adaptive Hedge" (original publication 2026-09-15), strategy page bestfolio.app/strategies/adaptive-hedge; listed in BestFolio, "8 New Strategies for November, Plus 5 From October" (2026-10-26).
Literature: `docs/literature/web/bestfolio-adaptive-hedge/` (source.md + retrieved page text; NO full-page PDF — page is JS-rendered).
Build: `research/sandbox/sandbox_strategy_adaptivehedge.py`.
Status: sandbox only. LABELED RECONSTRUCTION, verdict PARTIAL — MaxDD is in the right ballpark (−28.35% vs published −32.0%) and the worst episode is the same kind of event (2022–2024 bond bear market), but CAGR is 1.7pp below the anchor (4.37% vs 6.1%) on a window that starts 21 months later and misses the pre-GFC hedge run-up; the published series uses simulated pre-inception histories. Promotion NOT recommended on these numbers alone.

## Data

- `data/scoutd_oct2026_daily.parquet` via `ensure_cache` (AdjClose, daily, 1993-01-29–2026-10-27), resampled to month-end closes. Stand-ins: DBC for PDBC pre-2014-11-07 (same DBIQ index family); GLD for GLDM pre-2018-06-26. SH from inception (no simulated inverse-SPY stand-in).

## Signals (monthly, month-end closes)

- Universe: TLT, PDBC, GLDM, UUP, FXF, SH (+ BIL as cash).
- Score: mean of 1/3/6/9/12-month total returns.
- Hold: top 2 at 50% each.
- Trend test: a held fund keeps its slot only while at least 3 of the 5 lookback returns are positive; a failing slot goes to BIL.
- Incumbency: an incumbent hedge keeps its place while it still ranks in the top 3 AND passes the trend test, displacing the lower-ranked top-2 member that is not itself an incumbent.
- Costs: 10bp one-way on traded notional (BestFolio convention).

## Modes (one row per mode; modes are never collapsed)

| Mode | Rule |
|---|---|
| `adaptivehedge` | Top 2 by mean 1/3/6/9/12m returns, 3-of-5 trend test, top-3 incumbency |
| `adaptivehedge_noincumb` | Same WITHOUT incumbency (pure top-2 rotation) |

## Portfolio construction

- 50% in each of the two held hedges (or BIL for a failing slot). Monthly rebalance at month-end closes.

## Validation (2026-10-27, live funds only, 2008-03–2026-10, monthly, rf=0)

| Mode | Ours CAGR / Sharpe / MaxDD | Months / Cash-sleeve months |
|---|---|---|
| adaptivehedge | 4.37% / 0.424 / −28.35% | 224 / 12.5% |
| adaptivehedge_noincumb | 4.32% / 0.426 / −28.90% | 224 / 12.9% |

Published: since SH launch (Jun 2006) 6.1%/yr, −32.0% MaxDD; full history since 1973 9.3%/yr, −32.0% (simulated pre-inception histories — not reproducible from live funds). Ours: MaxDD −28.35% vs −32.0% (same ballpark, same episode type); CAGR 4.37% vs 6.1% (1.7pp below, on a window starting Mar 2008 vs Jun 2006). Incumbency barely matters (+0.05pp CAGR, −0.55pp MaxDD) — the rule rarely binds. Worst drawdown: peak 2022-05 → trough 2024-02 → recovered 2025-11 (2022–2024 bond bear market — TLT bled while no hedge trended hard enough to replace it). Distinct from strategy_ocrp.py (Varadi/Kapler correlation-regime portfolio — different construction).
