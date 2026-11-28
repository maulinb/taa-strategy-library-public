# Implementation Spec — Median-Performer Sector Rotation (MDPI JRFM 2026, US adaptation)

**File:** `strategy_mediansector.py` (class `MedianSector`)
**Source:** "Sector Rotation Strategies in the TSX 60," *J. Risk
Financial Manag.* 2026, 19, 70
(https://mdpi-res.com/d_attachment/jrfm/jrfm-19-00070/article_deploy/jrfm-19-00070.pdf)
— US SPDR adaptation of the Canadian paper.
**Replication status:** verified replication of the rule; the US
adaptation underperforms the paper's TSX figures (see §10).
**Spec scope:** the `MedianSector` class and its single registry mode.
`MODE_PARAMS = {"median_sector_qtr": {}}` (empty per-mode dict) and
`MODE_REGISTRY = {k: MedianSector for k in MODE_PARAMS}` (mode → class
mapping). **There is no per-mode `tickers` dict** — the 9 SPDRs are set
as `self.tickers = list(SECTORS)` in `__init__`.

## 1. Modes

| Mode | Rule |
|---|---|
| `median_sector_qtr` | Each quarter-end, rank 9 SPDR sectors by trailing 6-month momentum; hold the median 3 (ranks 4–6 of 9) at 1/3 each. Equal-weight; quarterly rebalance. |

## 2. Universe (exact tickers and roles)

The 9 SPDR sectors, in `SECTORS` order
`[XLE, XLF, XLK, XLV, XLI, XLP, XLY, XLU, XLC]`
(energy, financials, tech, health care, industrials, staples,
discretionary, utilities, communication services). No role subdivision —
all nine are rank candidates; `self.investable = self.all_assets =
self.tickers`. Declared in `DATA_SOURCES["yahoo"]`: XLC, XLE, XLF, XLI,
XLK, XLP, XLU, XLV, XLY.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (Yahoo `auto_adjust=True`) for
  the 9 SPDRs.
- **Signal calendar:** quarterly month-ends — month-ends whose month ∈
  {3, 6, 9, 12} (`qtr_ends`), restricted to `me >= px_m.index[6]`
  (need 6 monthly returns of history).
- **Momentum input:** monthly returns from calendar month-end closes
  (`trading_calendar.month_end(px, "last")`, `rets_m =
  px_m.pct_change()`).
- **Calendar-label fix (2026-10-12):** quarter-end trading-day labels
  are rolled to the calendar month-end (`me + pd.offsets.MonthEnd(0)`)
  before slicing the 6-month window — slicing by the raw trading-day
  label had made the 6m window one month stale. The 6m momentum is
  `(1 + rets_m[s].loc[:me_cal].iloc[-6:]).prod() − 1`, fully causal.

## 4. Signal computation (per quarter-end T)

1. For each of the 9 sectors: `r6 = prod(1 + last 6 monthly returns
   through the calendar month-end) − 1`; skip the sector if NaN (a
   warning is logged).
2. If fewer than 9 valid scores → **skip the quarter** (Bm row stays
   NaN). **Behavioral note:** the NaN row is forward-filled in
   `run_daily_direct`, so a skipped quarter **holds the previous
   quarter's allocation** rather than going to cash — observed code
   behavior, flagged for the reviewer.
3. Else rank the 9 sectors by 6m momentum descending
   (`sorted(scores, key=scores.get, reverse=True)` — Python stable sort,
   so ties break by `SECTORS` order, deterministic); take
   `ranked[3:6]` (ranks 4–6 of 9).
4. `Bm.loc[T, median3] = 1/3` each.
5. Daily `B_d` = `Bm` forward-filled onto the trading-day index; then
   `B_d.mask(sums < 1e-12).ffill().fillna(0.0)` — all-zero rows (only
   possible pre-first-signal, since ffill already carries allocations
   through decided months) are masked to NaN and forward-filled, with
   leading NaNs → 0.0. No zero-filling through the warmup.

## 5. Portfolio construction

- Each quarter holds exactly the median-3 sectors at 1/3 each; weights
  sum to 1.0 by construction. Fully invested; no cash, no leverage.
- The median-performer idea: hold the middle of the momentum ranking —
  avoids both momentum-chasing (top ranks) and contrarian tails
  (bottom ranks).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| 6m-momentum ties | Deterministic — Python stable sort, ties broken by `SECTORS` list order |
| Sector with NaN 6m score | Skipped for that quarter (logged); quarter skipped entirely if < 9 valid |
| Skipped quarter | Previous quarter's allocation persists via ffill (not cash) |
| Pre-6-month history | Quarter-ends before `px_m.index[6]` excluded |

## 7. Warmup, validity, start of track record, and panel contract

- No explicit `min_history_months` (Algo default 0); the binding warmup
  is the **6-month momentum window** — quarter-ends start at
  `px_m.index[6]`.
- In the reference data: track record starts **1999-06-30** (XLC
  inception Dec 1998 is the binding SPDR).
- **Panel contract:** the strategy does **not** override
  `Algo.prepare_panel` → the **default** applies: runner trims to the
  common valid period (`dropna(how="any")` over the 9 SPDR columns).
  `run(S)` additionally calls `strip_until_all_tickers_valid(S)`
  (keyed off `S.columns`) — redundant under the runner, load-bearing
  standalone. `run_daily_direct` also opens with
  `px.dropna(how="all")`.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** quarterly (Mar/Jun/Sep/Dec month-ends), full
  rebalance each quarter-end.
- **Signal → execution (Convention A):** `B[t]` = weights decided at
  quarter-end close t; the runner applies the single execution shift
  `B.shift(1)` — no internal shift. (2026-10-12: `main()` was fixed to
  use `B.shift(1)`; the same-day execution in the scratch validation
  had been a 1-day lookahead — 9.50% → 9.35% CAGR.)

## 9. Costs

- No transaction-cost term in the code. Reported figures are **gross of
  costs** (quarterly rotation; turnover is low but unmodeled).

## 10. Reference results (for validation, not for fitting)

Measured 2026-10-12, 1999-06-30 → 2026-10-12, runner convention
(`B.shift(1)` next-day execution):

- `median_sector_qtr`: **9.35% CAGR / 0.55 Sharpe / −49.80% MaxDD**.
- Paper (TSX 60, 2000–2025): median/EW/quarterly 15.30% vs 10.35%
  buy-and-hold, Sharpe 0.922 vs 0.624 (+48%), MaxDD −30.45% vs −35.93%;
  OOS 2020–2025: 16.94% vs 15.53%.

**Status:** the 9.35%/0.55/−49.80% figures postdate the Oct-12
calendar-label and execution-timing fixes (the file documents the
9.50% → 9.35% correction), so they are the best available baseline —
quote with the 2026-10-12 date. The US adaptation materially
underperforms the paper's TSX figures (different universe, different
window). Re-verify after any runner change; the Oct-18 panel-contract
change is default-trim, matching this strategy's own strip, so no
behavior change is expected.

## 11. Known deviations from the source

- **US adaptation of a Canadian paper** (9 SPDRs for the TSX 60
  sectors) — labeled; underperforms the paper.
- **Skipped-quarter behavior** (§4 step 2): holds the previous
  quarter via ffill rather than any documented rule — implementation
  edge, not from the paper.
- **Calendar-label roll** (`me + MonthEnd(0)`): implementation fix for
  trading-day vs calendar-month labeling; the paper is silent.

## 12. Pseudocode

```
INPUT: daily closes for the 9 SPDRs (default-trimmed panel)
px_m = calendar month-end closes; rets_m = monthly pct changes
month_ends = last trading day per calendar month
qtr_ends = [me in month_ends: me.month in {3,6,9,12} and me >= px_m.index[6]]
Bm = empty (indexed by qtr_ends)
for each quarter-end me:
    me_cal = me + MonthEnd(0)                       # calendar-label fix
    scores[s] = prod(1 + rets_m[s].loc[:me_cal].iloc[-6:]) - 1   for s in 9 SPDRs
    if any score NaN (fewer than 9 valid): continue  # quarter skipped; prior quarter persists via ffill
    ranked = sectors sorted by score desc (stable; ties by SECTORS order)
    median3 = ranked[3:6]                            # ranks 4-6 of 9
    Bm[me, median3] = 1/3 each
B_d = Bm forward-filled on trading days; all-zero rows masked, ffilled, leading NaN -> 0.0
# runner applies B.shift(1): quarter-end weights effective from next trading day
portfolio daily return: r(d) = sum_i B_d[i](d-1) * (P_i(d)/P_i(d-1) - 1)
```

**Maintenance note for AI agents:** modifying logic/thresholds/universe/
rebalance/data MUST update the matching docstring sections in
`strategy_mediansector.py`; stale docs are worse than no docs — mark
"needs review" over wrong.
