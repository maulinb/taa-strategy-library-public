# Implementation Spec — Vanguard Dual Momentum (Carlson 2025)

**File:** `strategy_vanguard_dual2.py` (class `VanguardDual`)
**Source:** Thomas D. Carlson (2025), "Tactical Allocation for Vanguard
Investors"; codebase copy `15_VanguardDuel.pdf`.
**Replication status:** verified replication.
**Spec scope:** the `VanguardDual` class and its single registry mode
`vanguard_dual`. Plotting helpers and unit-test scaffolding are OUT of
scope.

## 1. Modes

| Mode | Funds (25% slots) | Cash leg | Evaluation |
|---|---|---|---|
| `vanguard_dual` | VWELX, VWINX, PRPFX, VMNFX | TBill (synthetic, built from ^IRX) | Bimonthly, even calendar months |

Single mode. (Note: `res.mode` is labeled `"vanguard_duel_monthly"` /
`"vanguard_duel_daily_direct"` — the "duel" spelling in result labels is a
harmless code typo; the registry mode is `vanguard_dual`.)

## 2. Universe (exact tickers and roles)

- **Funds (4):** `VWELX` (Wellington), `VWINX` (Wellesley Income), `PRPFX`
  (Permanent Portfolio), `VMNFX` (Market Neutral) — each occupies a fixed
  25% slot.
- **Cash:** `TBill` — a synthetic NAV column built from daily `^IRX`
  discount rates (§3); NOT a downloadable ticker.
- **VIX/input tickers:** `^IRX` (13-week T-bill discount rate, daily).
- **Benchmark:** `SPY` appears only in standalone `main()`; not traded.
- Traded universe in the daily frame: the 4 funds + `TBill` (+ `^IRX`
  carried in the panel but weightless after monthly preparation).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for the 4 funds + `^IRX`.
- **Synthetic T-bill NAV (daily), built identically in two places
  (`_build_tbill_nav_from_irx_daily` for the monthly frame and inline in
  `run_daily_direct` for the daily frame):**
  - d = ^IRX / 100 (decimal bank-discount rate).
  - BEY = 360·d / (360 − 91·d) (approx 91-day bond-equivalent yield).
  - daily_factor = 1 + BEY/365; TBill NAV = cumprod(daily_factor),
    starting at ~1.0 on the panel's first ^IRX day. The NAV base therefore
    depends on the panel start date; month-to-month comparisons (momentum)
    are unaffected.
- **Monthly frame:** `trading_calendar.month_end(S, "last").ffill()` —
  resampled month-ends with last-trading-day labels; the raw `^IRX`
  column is dropped after the synthetic `TBill` column is aligned onto the
  monthly index via ffill.
- **NAV for momentum:** `nav = (1 + monthly pct_change).cumprod()` per
  column (cumulative from the panel start).
- **Panel contract:** no `prepare_panel` override; `run()` applies
  `strip_until_all_tickers_valid(S)` (first date all panel columns valid),
  then the monthly path computes on that cleaned frame.

## 4. Signal computation (per rebalance month-end T)

**Step 1 — blended momentum.** For each fund and for TBill, on the monthly
NAV series:

blend(T) = (r1(T) + r3(T) + r6(T) + r12(T)) / 4

where rN(T) = pct_change(N) of monthly NAV. **The momentum is NOT
shifted**: it uses data through T itself ("No shift here" in code; the
runner applies `B.shift(1)` for execution timing).

**Step 2 — validity.** Requires all 4 funds' blend + TBill blend non-NaN
(12 full months of lookback).

**Step 3 — rebalance calendar.** `rebalance_mask = (month % 2 == 1)` then
`.shift(1)` → rebalancing happens on **even** calendar months (Feb, Apr,
…). On non-rebalance months the prior month's weights are carried
forward. The first monthly row is parked 100% in TBill.

**Step 4 — slot rule (rebalance months with valid momentum):**

cond_f = blend_f(T) > blend_TBill(T)   (strict >; ties → T-bills)

w_f(T) = 25% if cond_f else 0; w_TBill(T) = 25% × #{funds with cond false}.

Each of the 4 slots is independently fund-or-T-bills.

## 5. Portfolio construction

- **Monthly frame B_m:** one row per month-end; rows sum to 1.0
  (4×25% = 100% across funds+TBill); the very first row is 100% TBill.
- **Daily frame (`run_daily_direct`):** a share-based simulation —
  target weights come from B_m unioned with the daily index and
  forward-filled (no monthly-frame shift since the Oct 13, 2026 fix; a
  bare reindex is NOT used because weekend month-ends would be dropped).
  - On each daily date: if the target differs from the previous day's
    realized weights, retarget share counts at that day's closes.
  - If no rebalance has occurred yet, equity tracks the TBill NAV
    (parked in T-bills) and B_d = 100% TBill.
  - B_d rows = realized share-implied weights.
- `res.monthly_weights = B_m`; `res.start_date` = aligned start date.

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Fund vs T-bills | strict `>`; tie or missing momentum → T-bills |
| Rebalance months | even calendar months only (odd-month mask shifted by 1) |
| Slot weight | fixed 25% per fund slot; no ranking among funds |
| Weekend month-ends | union+ffill maps them to the next trading day |

## 7. Warmup, validity, and start of track record

- Blended momentum needs 12 monthly observations; before that, 100%
  T-bills.
- `self._start_date` = first monthly index date with any non-zero
  allocation (in practice the first monthly row, since it is 100% TBill);
  aligned forward to the next available daily trading day
  (`get_indexer(..., method="bfill")`).
- `min_history_months` is NOT set on this class (defaults from `Algo`).

## 8. Rebalance schedule and execution timing

- **Rebalance:** every even calendar month, on the month-end close;
  off-months carry weights forward (no trading).
- **Signal → execution:** Convention A — B_m[T] is the decision at T's
  close; the daily book forward-fills it and the runner's `B.shift(1)`
  (and `AlgoResult._recalculate`'s internal `B.shift(1)`) applies the t+1
  lag. The code applies NO extra shift (the pre-Oct-13 monthly
  `.shift(1)` that delayed every rebalance a full extra month was
  removed).
- **Docstring-vs-code discrepancy (flagged, not a runtime bug):** the
  SOURCE block still claims "Code lags momentum one extra month
  (shift(1)) vs paper's end-of-month NAV timing." In the current code the
  momentum itself is NOT lagged — `blended_momentum` has no shift and
  evaluates through the rebalance month-end. What IS offset is the
  evaluation calendar (even months, via the rebalance-mask shift).
  The deviation note appears stale relative to the Oct 13 fix and should
  be reworded to describe the even-month calendar, not a momentum lag.

## 9. Worked example

At Feb month-end T (rebalance month), blended 1/3/6/12m momenta:
VWELX +4.2%, VWINX +1.1%, PRPFX −2.3%, VMNFX +0.6%, TBill +1.0%.
cond: VWELX yes, VWINX yes, PRPFX no, VMNFX no →
w = 25% VWELX, 25% VWINX, 50% TBill. Held (forward-filled daily, t+1
execution) until the Apr month-end rebalance.

## 10. Reference results (for validation, not for fitting)

- `vanguard_dual`: **6.17% CAGR / 1.0921 Sharpe / −15.98% MaxDD**
  (2008-06-02 → 2026-10-08) vs paper 6.16% CAGR / 4.09% vol (2000–2025) —
  matches within 0.01pp on CAGR (note: paper window 2000–2025 differs
  from our window; paper Sharpe not quoted, vol basis differs).
- Pre-Oct-13-fix library figures are one-month-stale (extra monthly
  shift) and must not be used.

## 11. Known deviations from the paper

1. **Evaluation calendar:** bimonthly on even calendar months with
   same-month-end momentum; the paper's end-of-month NAV timing is on its
   own bimonthly schedule — the code's rebalance-month offset is the
   documented deviation (see §8 on the stale "momentum lag" wording).
2. **Cash:** synthetic T-bill NAV accrued from ^IRX discount rates
   (academically correct accrual), not a quoted T-bill index.
3. **Execution:** t+1 via Convention A; the write-up describes trading
   at the signal close.

## 12. Pseudocode

```
INPUT: daily closes for VWELX, VWINX, PRPFX, VMNFX, ^IRX
build TBill daily NAV: d=^IRX/100; BEY=360d/(360-91d); NAV=cumprod(1+BEY/365)
M = month-end frame (last-trading-day labels), ffill; align TBill by ffill
nav = cumprod(1 + pct_change) per column
blend = (pct_change(1)+pct_change(3)+pct_change(6)+pct_change(12))/4   # NOT shifted
B = zeros; B[first] = 100% TBill
for each month-end T after the first:
    B[T] = B[T-1]                                          # carry forward
    if T is an even calendar month and all blends valid at T:
        for f in funds: B[T,f] = 0.25 if blend_f(T) > blend_TBill(T) else 0
        B[T,TBill] = 0.25 * #{f: blend_f(T) <= blend_TBill(T)}
# daily: union B_m with trading days, ffill; share-simulate; runner B.shift(1) => t+1
```

## 13. Panel contract and data dependencies

- **No `prepare_panel` override.** `run()` = `strip_until_all_tickers_valid`
  → `run_daily_direct` (runner default panel).
- **yahoo:** VWELX, VWINX, PRPFX, VMNFX, ^IRX (SPY for `main()` only).
- `REPLACE_MISSING = True` (class attr) affects `_convert_prices` in the
  legacy `run_monthly` path only; the live path is `run_daily_direct`.
