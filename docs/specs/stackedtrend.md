# Algorithm Strat: Stacked Trend Allocator — r/LETFs (Aug 2026), via BestFolio (stackedtrend)

Source: r/LETFs (Aug 2026), as catalogued by BestFolio ("Established Funds" default), strategy page bestfolio.app/strategies/stacked-trend-allocator; listed in BestFolio, "8 New Strategies for November, Plus 5 From October" (2026-10-26).
Literature: `docs/literature/web/bestfolio-stacked-trend/` (source.md + retrieved page text; NO full-page PDF — page is JS-rendered).
Build: `strategy_stackedtrend.py` (promoted to the library Oct 27, 2026 from `research/sandbox/sandbox_strategy_stackedtrend.py`, kept as record).
Status: PROMOTED Oct 27, 2026 (local main, on Maulin's order). LABELED RECONSTRUCTION, verdict VALIDATED-STRUCTURAL — the live-funds mode's CAGR matches the published anchor within 0.35pp (13.35% vs 13.7%) on a window starting 32 years later; Sharpe (0.980 vs 0.63) and MaxDD (−28.60% vs −45.1%) differ in the expected direction because the 2005+ window excludes the Mar 1980 gold crash that supplies the published −45.1%. Promotion candidate on measured numbers — strongest build of this hunt — but the published −45.1% warns what the leverage does in a gold parabola reversal; Maulin's call.

## Data

- `data/scoutd_oct2026_daily.parquet` via `ensure_cache` (AdjClose, daily, 1993-01-29–2026-10-27), resampled to month-end closes; 200-day SMA on daily closes.
- Panel contract (§4.4): SELF_LOADING — the runner's panel is ignored; the strategy self-loads the scoutd parquet via `ensure_cache`, computes the 200-day SMA on daily closes, then resamples to month-end. No runner-side pre-trim applies.
- Deviations (from the docstring): (D3) BIL before 2007-05-30 earns 0 — the window starts 2005-06, so the 0-on state before BIL exists earns nothing, a small drag on the earliest years. (D4) Composite monthly returns are computed from monthly leg returns (0.9×rSPY + 0.9×rGLD etc.), ignoring intra-month compounding of the overlay.

## Signals (monthly, month-end closes)

- Gates: each of SPY, GLD, IEF is ON if its close is above 1.03× its 200-day SMA, OFF if below 0.97× its 200-day SMA, unchanged otherwise (hysteresis band).
- Holdings for the next month: 1 on → that fund alone; 2 on → stocks+gold = GDE, stocks+Treasuries = NTSX, gold+Treasuries = 50/50 GLD+IEF; 3 on → 50% NTSX + 50% GDE; 0 on → BIL.
- Composites (verified against WisdomTree fund pages): GDE = 90% US large-cap equities + 90% gold futures (1.8× notional, inception 2022-03-17); NTSX = 90% equities + 60% Treasury futures (1.5× notional, inception 2018-08-02). Composite proxies before launch: GDE ≈ 0.9×SPY + 0.9×GLD; NTSX ≈ 0.9×SPY + 0.6×IEF (total-return, monthly; borrowing costs/fees ignored — labeled D1).
- Costs: 10bp one-way on traded notional (BestFolio convention).

## Modes (one row per mode; modes are never collapsed)

| Mode | Rule |
|---|---|
| `stackedtrend` | Gates + composite GDE/NTSX throughout (frictionless overlays) |
| `stackedtrend_live` | Gates + live GDE/NTSX where available, composites before launch |

## Portfolio construction

- Per the holdings table above; monthly rebalance at month-end closes. 3 gates on 39.5% of months, 2 on 36.0%, 1 on 22.1%, 0 on 2.4%.

## Validation (2026-10-27, live funds only, 2005-09–2026-10, monthly, rf=0)

| Mode | Ours CAGR / Sharpe / MaxDD | Months / Final |
|---|---|---|
| stackedtrend | 14.29% / 1.041 / −24.44% | 254 / 16.89x |
| stackedtrend_live | 13.35% / 0.980 / −28.60% | 254 / 14.18x |

Runner validation (2026-10-27, `FILE_FILTER=stackedtrend`, exit 0, 2/2 modes OK, 0 omitted): stackedtrend 14.35% / 1.037 / −24.44%, stackedtrend_live 13.40% / 0.968 / −28.60%. MaxDD identical to standalone on both modes; the CAGR (+0.05–0.06pp) and Sharpe gaps are the disclosed §7.1 runner convention (calendar-year annualization, Sharpe = CAGR/vol) — the equity curves are identical. Runner path (D5, added at promotion): `run_daily_direct()` returns `AlgoResult` with monthly decision-date B and fill-aware X; the runner's `(B.shift(1) * (X − 1))` reproduces the monthly returns exactly (max diff ~1e-16, asserted in `main()` and `tests/test_stackedtrend.py`), with the 10bp cost folded into X on the first holding month. No signal, weight, or return logic changed at promotion.

Published: 13.7% CAGR / 0.63 Sharpe / −45.1% MaxDD from 1973 (full backtest 13.53%, −45.08%, 1973-01-02 → 2026-10-26). Ours (live mode): CAGR 13.35% vs 13.7% (within 0.35pp ✓); Sharpe 0.980 vs 0.63 and MaxDD −28.60% vs −45.1% differ in the expected direction (window excludes the Mar 1980 gold event and the volatile 1970s–80s). The composite-vs-live gap (14.29% vs 13.35%) is the funds' fees/financing the frictionless composites ignore — the live mode is the honest number. Worst drawdown (live): peak 2021-12 → trough 2023-02 → recovered 2024-05 (2022 bear market — gates stayed on into a joint stock-bond decline at 1.5–1.8× notional). Distinct from strategy_200dmadefense.py / strategy_targetvol.py (single-asset 200-day defenses / vol targeting).

## `_ext_gcf` modes (low-drawdown extension, Nov 25, 2026)

Same gates, holdings and composites; the gold leg is a CHAIN-LINKED
series — GC=F (COMEX gold futures) daily closes before GLD's first
valid date (seam 2004-11-18), GLD closes after it; the "GLD" column
carries the spliced series, built in `_data(gold="GOLD")` from the
parquet + `taa_prices` GC=F. GDE/NTSX composites UNCHANGED. The mode
holds a futures contract, not bullion, before the seam — roll/contract
difference disclosed; the `_gcf` tier label marks it.

| Mode | New start | CAGR / Sharpe / MaxDD-d / MaxDD-m | Overlap vs original |
|---|---|---|---|
| `stackedtrend_ext_gcf` | 2003-05-31 | 14.24% / 1.087 / -24.44% / -24.44% | dCAGR -0.51pp, dMaxDD 0.00pp, 13 diff days — FAIL vs 0.3pp bar (IEF gate memory, see below) |
| `stackedtrend_live_ext_gcf` | 2003-05-31 | 13.39% / 1.022 / -28.60% / -28.60% | dCAGR -0.51pp, dMaxDD 0.00pp, 13 diff days — FAIL (same cause) |

Window end 2026-10-31 (monthly curve; the self-loading data's last
month-end). KNOWN DISCREPANCY: all 13 differing days are the Oct
2005-Oct 2006 month-ends — the IEF hysteresis-gate memory episode
(the `_ext` gate carries pre-2005 IEF history the original, starting
flat, did not have; on 2005-10-31 the original holds 100% GDE, the
`_ext` 50% GDE / 50% NTSX). Post-2008 the overlap is digit-exact
(max diff 2.2e-16). Gold-independent; disclosed, not tuned.
CORRECTION to the audit's predicted start 2003-06-30: measured
2003-05-31 (the 200-trading-day SMA completes in May 2003).
Figures standalone, runner-equivalent panel, canonical
`compute_stats`; runner-trial verified (coordinator-run FILE_FILTER trial, Nov 25, 2026: 45 ran, 0 omitted).
