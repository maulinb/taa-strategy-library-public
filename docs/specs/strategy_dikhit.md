# Implementation Spec — Dikhit 12-0 vs 12-1 Sector Momentum

**File:** `strategy_dikhit.py` (class `DikhitMomentum`)
**Source:** Dikhit (2026), "The Informational Role of the Most Recent Month
in Industry-Level Momentum Strategies," SSRN 6009657 (Jan 2026). The paper
tests Fama-French 48 industry portfolios, 1975–2024: standard 12-1 momentum
(skip most recent month) vs 12-0 (include it), long-only.
**Replication status:** LABELED RECONSTRUCTION — SPDR-sector adaptation of
the paper's FF48 industries (the paper is an informational-role study, not a
strategy horse race; we implement both formations as a clean comparison).
**Spec scope:** the `DikhitMomentum` class and its 2 registry modes
(`dikhit_12_1`, `dikhit_12_0`).

## 1. Modes

| Mode | `include_recent` | Formation window | Label |
|---|---|---|---|
| `dikhit_12_1` | False | months t−12..t−1 (skip most recent) | Standard 12-1 |
| `dikhit_12_0` | True | months t−11..t (include most recent) | 12-0 |

Both modes share identical universe, ranking, weighting, and execution;
they differ only in the formation window's endpoint.

## 2. Universe (exact tickers and roles)

Nine SPDR sector ETFs, in this fixed order (order matters only for
deterministic tie-breaking, §6):

`XLE, XLF, XLK, XLV, XLI, XLP, XLY, XLU, XLC`

(`SECTORS` list order; labeled adaptation of the paper's FF48 industries.)
No cash leg, no benchmark ticker in the engine. `self.tickers`,
`self.investable`, and `self.all_assets` are all this 9-ticker list.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (Yahoo `auto_adjust=True`) for the
  nine sectors.
- **Monthly closes:** `month_end(px, "last")` from `trading_calendar` —
  calendar-month resample taking the last observation, **re-labeled with
  the actual last trading day** (not the calendar month-end). Monthly
  returns `rets_m = px_m.pct_change()` inherit these trading-day labels.
- **Signal dates:** actual last trading day of each calendar month
  (groupby-period tail(1) on the daily index), restricted to
  `month_ends >= px_m.index[12]` (13 monthly closes of history).
- **Critical labeling detail (2026-10-12 fix):** the formation window is
  sliced from `rets_m` by the signal month's **calendar month-end label**
  (`me + MonthEnd(0)`), because `rets_m` is indexed by calendar month-end
  labels in the slicing context. Previously the raw last-trading-day stamp
  was used, which silently excluded the signal month's return on ~30% of
  months (weekend month-ends) — making 12-0 compute 12-1 and 12-1 compute
  12-2.
- `run()` strips via `strip_until_all_tickers_valid`; `run_daily_direct`
  called standalone does NOT strip (the docstring's 2000-start validation
  ran the unstripped path — see §11).

## 4. Signal computation (per signal date T)

Let `me_label` = calendar month-end label of signal month T.

**Step 1 — formation window.** For each sector s, take
`hist = rets_m[s].loc[:me_label]`:
- `dikhit_12_1`: `window = hist.iloc[-13:-1]` — the 12 monthly returns for
  months t−12..t−1 (most recent month skipped).
- `dikhit_12_0`: `window = hist.iloc[-12:]` — the 12 monthly returns for
  months t−11..t (most recent month included).

**Step 2 — validity.** Skip the sector unless `len(window) == 12` and no
NaN in the window (a per-ticker try/except logs and skips on failure).

**Step 3 — score.** `score_s = Π(1 + window) − 1` — the 12-month total
return over the formation window.

**Step 4 — selection.** If fewer than 3 sectors scored → no allocation that
month (skip). Else **top 3 by score, equal-weight 1/3 each**.

There is no absolute-momentum filter and no cash leg: the strategy is
always 100% invested in the top-3 sectors once live.

## 5. Portfolio construction (per signal date T)

- Each live month-end: the three highest-scoring sectors at 1/3 each, 0%
  to the other six. Rows sum to 1.0 by construction.
- Dead months (< 3 valid scores): all-NaN monthly row → 0% invested after
  daily expansion.
- No leverage, no shorting, no cash buffer.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Top-3 ranking ties | `sorted(scores, key=scores.get, reverse=True)[:3]` — Python's sort is stable, so exact ties break by dict insertion order = `SECTORS` order (XLE first) |
| Formation endpoint | `12_1`: `iloc[-13:-1]` (excludes signal month); `12_0`: `iloc[-12:]` (includes it) — replicate the slice, not the prose |
| NaN in window | Sector skipped for that month (not zero-filled) |
| < 3 scored sectors | Whole month skipped (zero weights) |
| Month label for slicing | Calendar month-end label (`me + MonthEnd(0)`), never the trading-day stamp |

## 7. Formation-window edge cases

- **Weekend month-ends:** the signal date T is the last *trading* day, but
  the return slice uses the calendar month-end label so the signal month's
  return is always included/excluded exactly as the mode specifies
  (2026-10-12 fix — the single subtlest correctness point in this file).
- **New tickers:** XLC (inception Jun 2018) has NaN windows before then and
  is skipped per-month; the runner path additionally strips the whole panel
  to XLC's inception via `run()` → `strip_until_all_tickers_valid`, so the
  runner track record effectively ranks 9 sectors only from mid-2018.
- **Partial early history:** months where only 3–8 sectors score still
  produce a top-3 (the `< 3` skip is the only gate).

## 8. Warmup, validity, and start of track record

- **Warmup:** 13 monthly closes (12-1 needs t−12, i.e., 13 month-ends
  including T; 12-0 needs 12). Signal months are restricted to
  `month_ends >= px_m.index[12]`.
- **Runner-path start:** XLC inception (2018-06-19) + formation warmup =
  **2019-07-31** (`dikhit_12_1`), **2019-06-28** (`dikhit_12_0`) in the
  reference data — the one-month gap between modes is exactly the
  include/exclude-recent-month difference.
- **Panel contract (Oct 18, 2026):** DEFAULT — trim to the common valid
  period. The runner's pre-trim binds on XLC's inception (Jun 2018), which
  is also the binding date of the strategy's own strip; the 12/13-month
  formation windows at the first live signals need only post-trim history
  (the other eight sectors' pre-2018 history is not consumed for any live
  signal). No warmup history is destroyed (bucket (a)).

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, on the last trading day of each
  calendar month. Full rotation to the new top-3 every month.
- **Signal → execution:** Convention A — `run_daily_direct` returns B_d[t] =
  weights decided at close t; the runner's `B.shift(1)` applies the one-day
  execution lag (T+1). (The standalone `main()` applies the same shift;
  the pre-2026-10-12 main had a 1-day lookahead.)
- **Between signals:** month-end weights forward-filled onto each trading
  day; pre-first-signal days masked to 0.0.
- **Daily returns accounting:** r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1).

## 10. Worked example

Suppose at month-end T the 12-month formation total returns (mode
`dikhit_12_1`, window t−12..t−1) are: XLE +18%, XLF +4%, XLK +22%,
XLV +9%, XLI +6%, XLP −2%, XLY +11%, XLU +3%, XLC +7%.
Top-3: XLK (22%), XLE (18%), XLY (11%) → **1/3 each in XLK, XLE, XLY**,
effective next trading day, held until the next month-end. In
`dikhit_12_0` the same month's scores would use t−11..t — if XLE spiked
+15% in month t, its 12-0 score could overtake XLK and change the top-3.

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv` — Oct 17, 2026 full-library run
(runner path, T+1 execution):

- `dikhit_12_1`: **18.02% CAGR / 0.93 Sharpe / −31.50% MaxDD**
  (2019-07-31 → 2026-10-16)
- `dikhit_12_0`: **19.77% CAGR / 1.04 Sharpe / −31.50% MaxDD**
  (2019-06-28 → 2026-10-16)

**Window caveat (builder-relevant):** the docstring's standalone validation
(10.12%/0.55/−44.58% for 12-1, 2000-01-31→2026-10-12) ran
`run_daily_direct` directly on the unstripped panel — XLC simply scores NaN
and is skipped, so the early track record ranks 8 sectors from 2000. The
runner path (`run()` → strip to XLC inception) starts in 2019 and ranks 9.
The CSV figures above are the runner-path reference. Both are "correct"
for their path; do not compare them as the same backtest.

## 12. Known deviations from the paper / write-up

1. **SPDR sectors vs FF48:** labeled adaptation (9 liquid sector ETFs, not
   48 industries).
2. **Informational study, not a horse race:** the paper asks whether month
   t adds information; we implement both formations as a clean strategy
   comparison (documented).
3. **Execution timing:** T+1 (library convention).

## 13. Pseudocode

```
INPUT: daily adjusted closes P for the 9 SPDR sectors (SECTORS order)
px_m   = month_end(P, "last")            # last-trading-day labels
rets_m = px_m.pct_change()              # monthly returns
M = actual last trading day of each calendar month, restricted to ≥ px_m.index[12]
for each signal date T in M (chronological):
    me_label = T + MonthEnd(0)          # calendar month-end label for slicing
    for each sector s:
        hist = rets_m[s].loc[:me_label]
        window = hist.iloc[-13:-1]  (12_1)  or  hist.iloc[-12:]  (12_0)
        if len(window) < 12 or any NaN:  skip s
        score[s] = prod(1 + window) - 1
    if fewer than 3 scored:  emit zero weights; continue
    top3 = 3 largest scores (ties → SECTORS order)
    emit w = 1/3 for each of top3, 0 elsewhere
# Daily expansion (Convention A):
B_d = month-end weights forward-filled onto trading days (leading zeros trimmed)
each month's top-3 takes effect from the next trading day (runner B.shift(1))
portfolio daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```
