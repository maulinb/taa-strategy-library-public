# Algorithm Strat: Trinity As Published (dynamic-only) — Meb Faber (2016 white paper), via BestFolio (trinitypub)

Source: Faber, "The Trinity Portfolio" (2016 white paper, mebfaber.com/wp-content/uploads/2017/10/Trinity_WP_122816_A.pdf); BestFolio, "Trinity As Published", bestfolio.app/strategies/trinity-as-published; listed in BestFolio, "8 New Strategies for November, Plus 5 From October" (2026-10-26).
Literature: `docs/literature/web/bestfolio-trinity-as-published/` (source.md + retrieved page text + white-paper PDF reference; NO full-page PDF of the BestFolio page — page is JS-rendered).
Build: `strategy_trinitypub.py` (promoted 2026-10-27 from `research/sandbox/sandbox_strategy_trinitypub.py`, kept as a record).
Status: PROMOTED, DYNAMIC-ONLY. LABELED RECONSTRUCTION, verdict PARTIAL — directionally consistent with the published anchors given the window and the omitted tilts (dynamic-only 8.45% vs 8.9% with ~2pp/yr of tilts omitted; Sharpe 1.035 vs 0.77 and MaxDD −9.90% vs −21.5% better than published because the window starts Oct 2008, excluding the 1987 crash and the worst GFC leg). Not a verification. Do NOT claim the published 8.9% / 0.77 / −21.5% as a replication.

## Mode surgery at promotion (2026-10-27, Maulin's order: DYNAMIC-ONLY)

The sandbox built two modes. Only `trinity_dynamic` was promoted — it beats the 50/50 blend on all three metrics, so the static half was dropped, not carried over. The blend is recorded below as measured-not-promoted; no blend mode exists in the promoted file.

| Mode | Status | Ours CAGR / Sharpe / MaxDD (2008-10–2026-10, 217m) |
|---|---|---|
| `trinity_pub` (50% static GMP + 50% dynamic) | MEASURED, NOT PROMOTED | 7.72% / 0.970 / −14.22% |
| `trinity_dynamic` (100% dynamic) | PROMOTED | 8.45% / 1.035 / −9.90% |

## Data

- `data/scoutd_oct2026_daily.parquet` via `ensure_cache` (AdjClose, daily, 1993-01-29–2026-10-27), resampled to month-end closes. Month-end labels are the last TRADING day of each month (§2.2); values are that day's closes.
- Panel contract (§4.4): SELF_LOADING — the runner's panel is ignored. The engine self-loads the scoutd parquet, computes the 12-month momentum scores and 10-month SMAs on the FULL monthly panel, then trims to the first month with a complete score (2008-10). No runner-side pre-trim applies.

## Signals (monthly, month-end closes)

- 10 funds: SPY, EFA, EEM, LQD, TLT, BWX, TIP, DBC, GLD, VNQ.
- Dynamic (100% of the portfolio): monthly, rank all 10 funds by the average of their 1/3/6/12-month total returns, take the top 5; each selected fund is held (20% sleeve) only if its close is above its 10-month SMA, otherwise that 20% sleeve goes to BIL.
- The static GMP half (Faber podcast weights, normalized from 102%: SPY 17.65%, EFA 13.24%, EEM 4.41%, LQD 19.61%, TLT 13.73%, BWX 14.71%, TIP 1.96%, DBC 4.90%, GLD 4.90%, VNQ 4.90%, December reset) defines the 10-fund universe only — the promoted mode holds no static sleeve.
- Faber's value/momentum tilts on the stock funds are OMITTED — index funds cannot copy them; BestFolio credits them ~2pp/yr (labeled D2).
- Costs: 10bp one-way on traded notional (sum of positive weight changes; BestFolio convention).

## Modes (one row per mode; modes are never collapsed)

| Mode | Rule |
|---|---|
| `trinity_dynamic` | 100% dynamic half — rank by mean 1/3/6/12m returns, top 5, 20% sleeves, held only above 10m SMA else BIL |

## Portfolio construction

- 100% dynamic. Five 20% sleeves; a sleeve is either its fund or BIL (when the fund is below its 10-month SMA). Fully invested at all times after warmup (weights sum to 1.0 every month, including all-BIL months). Monthly rebalance at month-end closes; the decision at month-end k is held during month k+1. No zero-filling through the warmup: the track record starts at the first month with a complete 12-month score (2008-10).

## Runner encoding

The library runner recomputes returns from B/X with no per-month cost term, so returning the real B/X would print GROSS numbers in the runner — hiding the 10bp cost the validation targets are net of. `run()` therefore returns a synthetic single-column B/X (B = 1.0 on "TRINITYPUB", X = 1 + net monthly return; etfrot / techrot / Schwarz-Darvas precedent): the runner reproduces the standalone net equity EXACTLY. The real per-name decision-date-aligned weights are in `res.weights`; runner tax stats for this mode are computed on the synthetic B and are not meaningful.

## Validation (2026-10-27, live funds only, 2008-10–2026-10, monthly, rf=0)

| Mode | Ours CAGR / Sharpe / MaxDD | Months / Cash-sleeve months |
|---|---|---|
| trinity_dynamic | 8.45% / 1.035 / −9.90% | 217 / 29.5% |

Published (BestFolio): 8.9% CAGR / 0.77 Sharpe / −21.5% MaxDD from Oct 1987 (full backtest 8.86%, −21.52%, 1987-10-30 → 2026-10-26). Faber's full version with value/momentum tilts: 13.7%/yr, 1973–2015. Ours: CAGR 0.45pp below the anchor — but the tilts alone are credited ~2pp/yr, so the implementable core runs ahead of the no-tilt expectation; Sharpe and MaxDD better than published in the expected direction (window excludes the 1987 crash and most of the GFC). Worst drawdowns (observed): 2015-01 → 2016-01, −9.90%, recovered 2017-07 (commodity/EM selloff); 2018-01 → 2018-12, −7.87%, recovered 2019-08 (Q4 selloff); 2021-12 → 2023-02, −7.41%, recovered 2024-03 (stock-bond drawdown). Distinct from strategy_trinity.py (3-fund VTI/VEU/AGG 200-day-SMA "Three-Asset Trend" — a different strategy sharing the name). Runner validation 2026-10-27 (FILE_FILTER with gem4 as control + solo --strategy confirmatory run, both exit 0, 0 omitted): runner trinity_dynamic 8.49% / 1.036 / −9.90% vs standalone 8.45% / 1.035 / −9.90%; equity IDENTICAL (max rebased diff 0.0, final 4.3337x both); MaxDD identical, CAGR differs only by the §7.1 calendar-year annualization convention.
