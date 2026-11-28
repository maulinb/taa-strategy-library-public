# Implementation Spec — BestFolio Multi-Horizon Sector Rotation

**File:** `strategy_bfsector.py` (class `BFSectorRotation`)
**Source:** BestFolio (2026), "GTAA and sector rotation use the same
filter", https://bestfolio.app/blog/gtaa-vs-sector-rotation-universe-choice
**Replication status:** VERIFIED replication.
**Spec scope:** both registry modes.

## 1. Modes

| Mode | `use_filter` | Rule |
|---|---|---|
| `bf_sector_multi` | True | Top-3 by multi-horizon score; each winner below its 200d MA → that 1/3 slot to BIL |
| `bf_sector_multi_nofltr` | False | Top-3 by multi-horizon score; always 3 held (no trend filter) |

Shared: `tickers = {"cash": "BIL"}`. Distinct from the library's Faber
3m-only versions — the multi-horizon average is a different signal.

## 2. Universe (exact tickers and roles)

**8 SPDR sectors (fixed order):** `XLE, XLF, XLK, XLV, XLI, XLP, XLY, XLU`.
**Cash:** `BIL`. XLU/XLP inception (Dec 1998) constrains the start.

## 3. Data inputs & point-in-time timing

- Daily adjusted closes of the 8 sectors + BIL.
- Monthly closes `px_m` via `trading_calendar.month_end(..., "last")`
  (last-TRADING-day labels); monthly returns `rets_m = px_m.pct_change()`.
- Signal month-ends are trading-day labels `me`. For the momentum windows,
  `me_cal = me + pd.offsets.MonthEnd(0)` rolls the label to the calendar
  month-end so that `.loc[:me_cal]` slices **include the decision month's**
  row (slicing by the trading-day label alone would be one month stale —
  fixed 2026-10-12). Only month-ends from `px_m.index[12]` on are signaled
  (12 monthly returns needed).
- 200d filter uses daily closes through the trading-day month-end `me`
  (PIT).

## 4. Signal computation (per month-end `me`, from the 13th valid month-end on)

For each sector s:
- `r1` = last monthly return ≤ me_cal; `r3`, `r6`, `r12` = compounded
  1+r over the last 3/6/12 monthly returns ≤ me_cal.
- Any of the four NaN → sector skipped that month.
- `score(s) = mean(r1, r3, r6, r12)`.

If fewer than 3 sectors score, the month is skipped (row stays NaN).

**Ranking:** top-3 by score descending (`sorted(scores, key=scores.get,
reverse=True)` — Python sort is stable, so exact ties keep `SECTORS`
order). Each gets 1/3.

**200d filter** (`bf_sector_multi` only): for each winner,
`hist = px[s].loc[:me].tail(200)` (daily closes through me);
- if `len(hist) < 200` → the slot is skipped (contributes 0; the 1/3 is
  NOT reassigned).
- `ma200 = hist.mean()`; current = close at me (or last of hist);
  if `curr < ma200` (strict) → that 1/3 slot goes to BIL.
- if the row sums to 0 (all filtered/skipped) → 100% BIL.

`bf_sector_multi_nofltr` skips the filter: always 1/3 × top-3.

## 5. Portfolio construction

- Equal-weight top-3 (33.33% each), long-only. 0–3 sectors held in the
  filter mode; the balance in BIL. Monthly rebalance.

## 6. Tie-breaking/edge cases

| Decision | Rule |
|---|---|
| Score ties for top-3 | Stable sort → earlier in `SECTORS` order wins |
| Winner below 200d MA | Its 1/3 slot → BIL (not redistributed) |
| < 200 daily obs for a winner | Slot skipped (0 weight) |
| All three slots filtered/skipped | 100% BIL |
| Price exactly on the 200d MA | Strict `<` → stays invested |

## 7. Gates/filters

The 200d MA per-winner gate IS the filter (`bf_sector_multi` only).
No portfolio-level gate.

## 8. Warmup/validity/start of track record + PANEL CONTRACT declaration

- `run(S)`: strips to the first date with all 9 tickers valid
  (`strip_until_all_tickers_valid`); XLU/XLP (Dec 1998) bind.
- Monthly signals start at the 13th valid month-end (≈12m of monthly
  returns); the 200d filter needs ~200 trading days of daily history.
- Reference track record starts **2008-05-30** (runner path). Note: the
  file's standalone `main()` path (no strip) starts 1999-12-31 and
  reports 8.39% / 0.58 / −33.69% (2026-10-09) — different window, not
  directly comparable to the runner-path table below.
- **Panel contract:** DEFAULT (runner trims to common valid period). The
  class re-strips internally to the same date; the runner pre-trim is
  benign — XLU/XLP inception binds regardless, and the 12m/200d warmups
  run on post-inception data either way.

## 9. Rebalance schedule & execution timing

- Monthly. `run_daily_direct`: monthly weights reindexed onto the daily
  index with forward-fill (NaN-initialized like the EEY fix);
  `B_d.mask(sums < 1e-12).ffill().fillna(0)` — all-zero-sum rows are
  masked and forward-filled (no lookahead: ffill carries the last decided
  weights). Convention A: `B_d[t]` = weights decided at close t; the
  runner's `B.shift(1)` applies the one-day lag (the 2026-10-12 C2/C3 fix
  removed an inner shift that had double-lagged).

## 10. Worked example

At month-end T the multi-horizon scores are: XLK 4.2%, XLE 3.8%, XLV
3.1%, XLF 2.0%, XLI 1.2%, XLY 0.5%, XLP −0.8%, XLU −1.5%.
Top-3: XLK, XLE, XLV.
- `bf_sector_multi_nofltr`: XLK/XLE/XLV 33.33% each.
- `bf_sector_multi`: suppose XLE's close is below its 200d MA while XLK
  and XLV are above → XLK 33.33%, XLV 33.33%, BIL 33.33%.

## 11. Reference results

Oct 17, 2026 full-library run (`data/final_summary_report.csv`), daily,
2008-05-30 → 2026-10-16:

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `bf_sector_multi` | 9.85% | 0.68 | −21.21% |
| `bf_sector_multi_nofltr` | 11.52% | 0.65 | −39.54% |

Paper: 10.1% / 0.78 / −34.5% (1986–2026; our window starts 1998/2008 due
to XLU/XLP inception). The docstring's 8.39% / 0.58 / −33.69% is the
standalone longer-window (1999-12-31 → 2026-10-09) figure.

## 12. Known deviations

1. XLU/XLP inception 1998 constrains the start (paper window 1986+ not
   replicable).
2. 2026-10-12 fix: the 1/3/6/12m momentum previously sliced
   trading-day-labeled monthly returns by trading-day labels (one month
   stale); labels now rolled to calendar month-end. Also added the
   standard `run()` (was `run_daily_direct`-only, skipped by the runner).
   The concurrent C2/C3 workstream removed the inner `.shift(1)` from the
   daily weight expansion (single 1-day lag via the runner's shift).

## 13. Pseudocode

```
INPUT: daily closes for XLE,XLF,XLK,XLV,XLI,XLP,XLY,XLU,BIL
S = strip_until_all_tickers_valid(S)
px_m = month_end(px, "last"); rets_m = px_m.pct_change()   # trading-day labels
for me in trading-day month-ends from px_m.index[12] on:
    me_cal = me + MonthEnd(0)                    # include decision month
    for s in SECTORS:
        r1 = rets_m[s][:me_cal].iloc[-1]
        r3 = prod(1+rets_m[s][:me_cal].iloc[-3:]) - 1
        r6 = prod(1+rets_m[s][:me_cal].iloc[-6:]) - 1
        r12 = prod(1+rets_m[s][:me_cal].iloc[-12:]) - 1
        if any NaN: skip s
        score[s] = mean(r1, r3, r6, r12)
    if len(score) < 3: continue
    top3 = 3 highest scores (ties -> SECTORS order)
    row = zeros
    for s in top3:
        if use_filter:
            hist = px[s][:me].tail(200)
            if len(hist) < 200: continue                 # slot lost
            if (close at me) < hist.mean(): row[BIL] += 1/3; continue
        row[s] = 1/3
    if row.sum() == 0: row[BIL] = 1.0
    Bm[me] = row
B_d = Bm reindexed/ffill onto daily index (Convention A; runner shifts)
```
