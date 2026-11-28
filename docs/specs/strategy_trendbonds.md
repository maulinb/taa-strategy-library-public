# Implementation Spec — Trend Following Bonds (Paul Novell)

**File:** `strategy_trendbonds.py` (class `TrendFollowingBonds`)
**Registry constant:** `TRENDBONDS_MODE_REGISTRY` (single mode; not named
`MODE_REGISTRY` — discovered via the runner's `registry_for_class`).
**Source:** Paul Novell (2019), "Tactical bond strategy" (investingforaliving.us);
rules per AllocateSmartly
(https://allocatesmartly.com/paul-novells-tactical-bond-strategy/); card
https://www.portfoliodb.com/portfolios/trend-following-bonds-by-paul-novell.
**Replication status:** labeled reconstruction.
**Spec scope:** the single `trendbonds_top3` mode. Antonacci-style dual momentum on
a global bond universe: relative top-3 selection + absolute dual filter.

## 1. Modes

| Mode | Funds | top_n | lookback_months | Cash |
|---|---|---|---|---|
| `trendbonds_top3` | TLT, LQD, HYG, EMB, IEF, TIP, BNDX, BWX | 3 | 6 | BIL |

## 2. Tickers and roles

| Role | Tickers |
|---|---|
| Ranked bond funds | TLT, LQD, HYG, EMB, IEF, TIP, BNDX, BWX (registry `"funds"` list) |
| Cash | BIL (`"tickers": {"cash": "BIL"}`) |

`all_assets = funds + [cash]`; `investable = sorted(set(all_assets))`.
`DATA_SOURCES["yahoo"] = ["BIL","BNDX","BWX","EMB","HYG","IEF","LQD","TIP","TLT"]`.
(AllocateSmartly's version uses SHY instead of BWX; this file implements the
card's average-allocation set — BWX, no SHY — for validation against the card; A2.)

## 3. Data inputs and timing

- **Prices:** daily adjusted closes (Yahoo). Month-end closes = last trading-day
  row per calendar month (`groupby(period("M")).tail(1)` on rows with any data).
- **Momentum:** `mom6 = prices_m[funds].pct_change(6)`; `cash_mom6 = prices_m[cash].pct_change(6)`
  — 6-month total returns at month-end.

## 4. Signal computation (per month-end `date`)

1. Drop funds with NaN 6M momentum; if fewer than `top_n` remain **or** BIL's 6M
   momentum is NaN → **100% BIL** that month.
2. Else: top 3 by 6M return (`sort_values(ascending=False)[:3]`); each gets
   `slice_w = 1/3` **iff** its 6M return is **both positive AND greater than BIL's
   6M return** (A3: AllocateSmartly's exact dual condition); otherwise that third
   goes to BIL.
3. Every monthly row sums to exactly 1.0 (else `RuntimeError`).

## 5. Execution timing

`run_daily_direct`: monthly weights reindexed onto `monthly_weights.index ∪
daily_index`, forward-filled onto the daily index from `compute_valid_start_date`;
daily weights checked to sum to 1.0 on active rows (tolerance 1e-10), else
`RuntimeError`. **Convention A** — B holds decision-date weights; the runner's
`B.shift(1)` applies the one-day execution lag ("positions applied to the NEXT
month (no lookahead)"). `run(S)` strips via `strip_until_all_tickers_valid(S)` first.

## 6. Warmup, validity, panel contract

- `min_history_months = 8` (constructor).
- `compute_valid_start_date`: requires `(lookback_months + 2) × 21 = 8 × 21 = 168`
  daily observations per asset; track record starts at the max across assets.
  Raises `ValueError` on missing assets or short history.
- **Panel contract:** no `prepare_panel` override → runner default panel, plus
  internal strip-to-all-valid in `run()` and the 168-observation start in
  `run_daily_direct`.

## 7. Rebalance schedule

Monthly, on the last trading day of the month; the full 3-sleeve book is
recomputed and forward-filled daily.

## 8. Reference results (for validation, not for fitting)

- **Ours: 3.06% CAGR / 0.51 Sharpe / −12.57% MaxDD** (2014-01-31 → 2026-10-12;
  re-run 2026-10-12 after the Convention-A timing fix).
- PortfolioDB card (57y): 7.31% / 0.47 / −8.8% — Sharpe near-exact; CAGR not
  directly comparable (57y card window vs our 2014+ real-data window).
  1Y: ours −0.78% vs card −1.2%. Avg cash 23.0% vs 24.9%.
- Strategy-specific: `data/portfoliodb_replication.csv`. Paper map:
  `data/paper_algorithm_map.csv`; full library run: `data/final_summary_report.csv`.

## 9. Known deviations / ambiguity flags

1. **Superseded figures:** "WHEN IT WORKS" quotes 2.85%/0.47 (→ 2026-10-08) —
   superseded by the 2026-10-12 re-run in §8 (3.06%/0.51).
2. **A1:** top-3 is from AllocateSmartly's spec; the card says only "top performers".
3. **A2:** universe = card avg-allocation table (BWX, not SHY) — deliberate, for
   card validation.
4. **A3:** absolute filter = 6M positive AND above BIL 6M (equivalent to the
   card's "failing to beat cash" whenever BIL's 6M is positive).

## 10. Pseudocode

```
INPUT: daily panel P
S = strip_until_all_tickers_valid(P)
M = month-end closes
for each month-end t in M:
    mom6 = 6m total returns; cashm = BIL 6m return
    if < 3 funds valid or cashm NaN: w = 100% BIL
    else:
        top3 = 3 funds with largest mom6
        for a in top3: w[a] = 1/3 if mom6[a] > 0 and mom6[a] > cashm else w[BIL] += 1/3
    assert sum(w) == 1
start = max over assets of 168th daily observation
B_d = monthly weights ffilled onto trading days >= start
# runner: returns = (B.shift(1) * (X-1)).sum(axis=1)
```

**Maintenance:** logic/threshold/universe/rebalance/data changes → update the
docstring sections per the file's maintenance note.
