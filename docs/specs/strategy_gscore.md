# Implementation Spec — Mohanram G-Score (Growth-Stock Financial Statement Analysis)

**File:** `strategy_gscore.py` (class `GScore`)
**Source:** Partha Mohanram (2005), "Separating Winners from Losers among
Low Book-to-Market Stocks using Financial Statement Analysis," Review of
Accounting Studies 10: 133–170.
**Replication status:** labeled reconstruction — the paper uses annual
Compustat, NYSE breakpoints, industry medians, and annual formation with
a 1-year hold; ours uses PIT TTM/quarterly data, cross-sectional
medians, the PIT S&P 500 growth quintile, and monthly rebalance (all
documented in §12).
**Spec scope:** the `GScore` class and its 2 modes (`gscore_long`,
`gscore_hedge`).

## 1. Modes

| Mode | `hedge` | Construction |
|---|---|---|
| `gscore_long` | False | Long-only: G-score ≥ 5, top 30 by (score desc, ROA desc), equal weight |
| `gscore_hedge` | True | Dollar-neutral: long leg = score ≥ 5 top 30 (50%); short leg = score ≤ 1 bottom 30 (50%) |

`LEG_N = 30`. `min_history_months = 62`.

## 2. Universe (exact tickers and roles)

**No static tickers.** The per-mode `"tickers"` dict is **empty**
(`{"tickers": {}}` in `MODE_PARAMS`) — flagged for reviewer as
intended: the universe is dynamic single stocks managed point-in-time,
so there are no fixed ticker roles to declare.

- **Membership:** point-in-time S&P 500 members from
  `data/investable_universe.py` (`members_on("sp500", T)`), intersected
  with PIT-valid panel members (`sp.pit_members`).
- **Growth segment:** each month, the **bottom quintile of
  book-to-market** within the PIT membership: `B/M = lvl_equity / mcap`,
  `mcap = PIT shares × close(T)`; keep stocks with `B/M ≤ 20th
  percentile`, requiring B/M > 0 and non-NaN mcap, and at least 20
  candidates or the month is skipped.
- **Price panel:** `data/sp500_ohlcv.parquet` (own panel — see §8).
- **Fundamentals:** `data/fundamentals_pit_q.csv` via `stock_pit`
  panels (`ttm`, `lvl`, `qstd` kinds), all statement rows filtered to
  `acceptedDate ≤ T` (PIT discipline, no lookahead).
- **SURVIVORSHIP BIAS WARNING (from the docstring, Oct 11, 2026):** the
  price panel covers only 672 of 1177 ever-members. Treat all CAGRs below
  as **UPPER BOUNDS**.

## 3. Data inputs and point-in-time timing

- Monthly formation dates from `sp.monthly_index()`; the scoring loop
  starts at `months[60:]` (~5 years of history needed for the 20-quarter
  variability signals).
- Signals use only data with `acceptedDate ≤ T`; market cap uses
  `close(T)`.
- Execution is **next-open** (`sp.execute_next_open(closes, opens, B_m,
  gamma)`), cost parameter `gamma = GAMMA` from `stock_pit` (docstring:
  2bps half-turnover cost).

## 4. Signal computation (per formation month T)

Eight paper signals; **6 implemented** (R&D intensity and advertising
intensity are UNAVAILABLE — the FMP PIT file has no R&D or advertising
fields; score is out of 6). Each signal is 1 if true else 0, scored
against the **cross-sectional median of the growth universe at T**
(the paper uses industry averages — deviation, §12):

1. `ROA = TTM netIncome / totalAssets` above median
2. `CFROA = TTM operatingCashFlow / totalAssets` above median
3. Accrual: `TTM operatingCashFlow > TTM netIncome`
4. ROA variability (20-quarter std of quarterly ROA) **below** median
5. Sales-growth variability (20-quarter std of YoY quarterly revenue
   growth) **below** median
6. *(R&D intensity — omitted, no data)*
7. Capex intensity = `TTM capitalExpenditure / totalAssets` above median
8. *(Advertising intensity — omitted, no data)*

Rows with any NaN among the 6 inputs are dropped before scoring.

**Leg construction:**

- Long candidates: `score ≥ 5`, sorted by (`score` desc, `roa` desc),
  top 30 → each gets `1/n_longs` (long-only mode).
- Hedge mode: longs as above but each gets `0.5/n_longs`; shorts:
  `score ≤ 1`, sorted by (`score` asc, `roa` asc), top 30 → each gets
  `−0.5/n_shorts`. Dollar-neutral by construction (engine handles signed
  weights: wealth evolves as `1 + Σ w_i×(rel_i − 1)`).
- Empty legs contribute nothing (no division by zero — guarded by
  `if longs:` / `if shorts:`).

## 5. Portfolio construction

- Monthly target matrix `B_m` (months × tickers), forward-filled to daily
  (`reindex(closes.index, method="ffill")`).
- `AlgoResult(X_d, B_d)` with `X_d` = daily price relatives;
  `res.execution = "open"`; `res.equity_net` = the next-open executed
  equity; `res.daily_turnover` recorded.
- Weights are share counts × prices in the execution engine, not
  constant-weight holding.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Growth cutoff | `B/M ≤ 20th percentile` of PIT membership at T (bottom quintile) |
| Signal threshold | Strict `>` / `<` vs the cross-sectional median |
| Long rank | (`score` desc, `roa` desc), `head(30)` |
| Short rank | (`score` asc, `roa` asc), `head(30)` |
| Score ties at rank 30 | pandas `sort_values` order (not specially broken) |
| Fewer than 20 B/M candidates | Month skipped |

## 7. Warmup, validity, and start of track record

- The loop starts at `months[60:]` — 20-quarter variability needs ~5
  years of quarterly history. Coverage starts when the variability
  panels are available (~2021 in the validation window).
- `min_history_months = 62` (class-level; the class manages its own
  panel so this is advisory).

## 8. Panel contract (Oct 18, 2026)

**PIT_MANAGED_UNIVERSE = True** — per `Algo.prepare_panel`, the runner
returns the panel **untrimmed** for such strategies: point-in-time stock
pickers manage their own universe, and the common-period filter would
wipe out the panel. The class ignores the runner panel entirely
(`run(S=None)` loads `sp500_ohlcv.parquet` + PIT fundamentals itself).
`DATA_SOURCES` declares only `parquet: ["sp500_ohlcv.parquet"]` and
`csv: ["fundamentals_pit_q.csv"]` — no yahoo/fmp names.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly (formation at month-end `T`).
- **Execution:** next trading day's **open** (`execute_next_open`),
  with `GAMMA` transaction-cost parameter (docstring: 2bps
  half-turnover).
- Between formations: positions held (forward-filled).

## 10. Worked example

At formation month T: 480 PIT S&P 500 members; 430 with valid B/M > 0;
bottom quintile = 86 growth stocks; 79 with complete 6-signal data.
Median ROA = 4.1%. Stock X: ROA 7.2% (1), CFROA 8.0% (1), OCF > NI (1),
ROA-var below median (1), SG-var above median (0), capex-int above
median (1) → score 5/6 → long candidate. Ranked 12th by (score, ROA) →
in the top 30 → weight 1/30 ≈ 3.33% (long mode). Executed at next
open.

## 11. Reference results (for validation, not for fitting)

Measured validation 2026-10-11, PIT S&P 500 growth quintile,
Jan 2020 → Oct 2026, monthly rebalance, next-open, 2bps
(`data/gscore_validation_20261011.csv`):

- `gscore_long`: **12.47% CAGR / 0.68 Sharpe / −30.98% MaxDD / 1.8×
  turnover/yr**
- `gscore_hedge`: **−1.55% CAGR / −0.12 Sharpe / −24.08% MaxDD / 2.3×
  turnover/yr**

The long leg is the best risk-adjusted of the single-stock family in
this window. The hedge **lost** money: shorting the worst G-score
growth stocks backfired in the 2020–2021 speculative melt-up — the
opposite of the paper's 1979–2002 finding that the short side drove
returns (regime + missing R&D/advertising signals + tiny short book).
All CAGRs are UPPER BOUNDS (survivorship caveat, §2).

## 12. Known deviations from Mohanram (2005)

1. **R&D and advertising intensity omitted** — no R&D/advertising fields
   in the FMP PIT file. Score is out of 6, not 8. (Capex intensity, the
   third investment signal, IS included.)
2. **Annual → TTM-quarterly signals;** 5-year variability on quarterly
   series (20 quarters) instead of annual (5 years).
3. **Industry average → cross-sectional median** of the growth universe
   at T (no PIT industry mapping available).
4. **Monthly rebalance** vs the paper's annual formation / 1-year hold.
5. **Universe:** PIT S&P 500 growth quintile vs the paper's low-B/M
   NYSE/AMEX/NASDAQ sample.
6. Long threshold ≥ 5/6 (~ paper's 6–8 of 8); short ≤ 1/6 (~ paper's 0–1
   of 8).

## 13. Pseudocode

```
INPUT: none from runner (PIT_MANAGED_UNIVERSE — §8)
closes, opens = sp.load_ohlcv()                       # data/sp500_ohlcv.parquet
months = sp.monthly_index()
panels = sp.build_panels(specs, months)               # acceptedDate ≤ T only
closes_m = month_end(closes, "last")
B_m = 0
for T in months[60:]:
    members = pit_members(members_on("sp500", T), closes_m, panels)
    bm = lvl_equity/mcap;  ok = bm.notna() & (bm>0) & mcap.notna()
    if len(bm[ok]) < 20:  continue
    growth = bottom quintile of bm
    g = {roa, cfroa, accrual, roa_var, sg_var, capex}.dropna()
    med = g.median()
    score = (roa>med)+(cfroa>med)+accrual+(roa_var<med)+(sg_var<med)+(capex>med)
    longs  = score>=5 sorted (score↓, roa↓) head 30
    shorts = score<=1 sorted (score↑, roa↑) head 30      # hedge mode only
    B_m[T, longs]  = 1/n  (long mode)  or  0.5/n  (hedge)
    B_m[T, shorts] = -0.5/n                              # hedge
eq, turnover = execute_next_open(closes, opens, B_m, GAMMA)
```

**MAINTENANCE NOTE FOR AI AGENTS:** modifying logic/thresholds/universe/
rebalance/data MUST update the matching sections above; stale docs are
worse than no docs; mark "needs review" over wrong.
