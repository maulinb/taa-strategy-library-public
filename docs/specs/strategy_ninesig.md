# Implementation Spec — 9Sig (Jason Kelly's Signal system), BestFolio corrected engine

**File:** `strategy_ninesig.py` (class `NineSig`)
**Source:** Jason Kelly's 9Sig (Signal) system, via BestFolio blog:
"9Sig Backtest: Kelly's TQQQ Rules Since 1999"
(https://bestfolio.app/blog/kelly-signal-danger) and
"9Sig reached practical ruin... 200-day override..."
(https://bestfolio.app/blog/9sig-deep-history-sma-override).
**Replication status:** verified replication of BestFolio's corrected engine.
**Spec scope:** the two registry modes `ninesig_base` and
`ninesig_sma200_override` in `NINESIG_MODE_REGISTRY`.

## 1. Modes

| Mode | `target_q` | `start_stock_w` | `use_override` | Label |
|---|---|---|---|---|
| `ninesig_base` | 0.09 | 0.60 | False | 9Sig base (Kelly quarterly mechanics) |
| `ninesig_sma200_override` | 0.09 | 0.60 | True | 9Sig + 200-day Nasdaq-100 SMA override |

Both modes share identical quarterly mechanics and ticker roles; the only
difference is the daily SMA override on the stock sleeve (mode 2).

## 2. Universe (exact tickers and roles)

Per-algorithm ticker roles, declared in `NINESIG_MODE_REGISTRY` (both modes
identical):

| Role | Ticker | Purpose |
|---|---|---|
| `stock` | TQQQ | Leveraged (3×) Nasdaq-100 stock sleeve |
| `bond` | AGG | Bond reservoir (funding source + shock absorber) |
| `cash` | BIL | Cash destination when the SMA override fires |
| `sma_ticker` | QQQ | Unleveraged Nasdaq-100 used for the 200-day SMA signal |

No universe expansion beyond these 4 tickers. `BIL` inception
(2007-05-30) is irrelevant in practice: real TQQQ data begins Feb 2010,
which binds the window.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (Yahoo, `auto_adjust=True`),
  forward-filled in `main()`; the strategy uses adjusted closes for
  sleeve growth (`pct_change`).
- **Engine:** dollar-based sleeve simulation, NOT weight-based. The
  signal line is a dollar target, so `s_val` (stock sleeve $) and
  `b_val` (bond sleeve $) are tracked in dollars and converted to
  weights at the end of each day.
- **No contributions** (pure buy-and-hold of the two sleeves between
  rebalances).

## 4. Signal computation and portfolio construction (quarterly mechanics)

State: `s_val` (stock sleeve $), `b_val` (bond sleeve $),
`signal` (the signal line, $), `td_active` / `td_skips` / `td_quarters`
(30-Down state). Initialize `s_val = start_stock_w × wealth`,
`b_val = (1 − start_stock_w) × wealth`, `signal = s_val`.

**Step 0 — daily sleeve growth.** Each trading day the sleeves compound
by that day's return: the stock sleeve grows at TQQQ's return (or at
BIL's return while the SMA override is active), the bond sleeve at AGG's
return. (Daily mechanics never touch `signal` or the 30-Down state.)

**Step 1 — record weights BEFORE the quarter-end rebalance.** On each
day, weights recorded are the portfolio actually held during that day
(pre-rebalance): `w_stock = s_val/total` (or 0 while the override is
active, with the sleeve value shown in `w_cash`), `w_bond = b_val/total`.

**Step 2 — quarter-end mechanics** (quarter-ends = last trading day of
Mar/Jun/Sep/Dec; rebalance decided at the close, effective next trading
day):

1. **30-Down trigger.** Let `qpos` be the quarter-end index and
   `roll_high` = max TQQQ close over the 8 prior quarter-ends
   (`tqqq_q[qpos−8:qpos]`). If not already in 30-Down and
   `TQQQ_close ≤ 0.70 × roll_high` → `td_active = True, td_skips = 2,
   td_quarters = 0`.
2. **30-Down bookkeeping.** Each quarter `td_quarters += 1`. Exit on
   recovery (`TQQQ_close > 0.70 × roll_high`), or forced base reset
   after 8 quarters (snap to 60/40, `signal = s_val`, exit 30-Down).
3. **Spike reset.** If a quarter's TQQQ return ≥ +100% and NOT in
   30-Down → snap to 60/40 and reset `signal = s_val`.
4. **Normal rebalance.**
   - If `s_val ≥ signal` (sell signal): if in 30-Down and skips
     remain, decrement `td_skips` and skip the sell; otherwise move
     the surplus `s_val − signal` into bonds. Base reset: after a
     sell quarter, if `b_val/total > 0.30` → snap to 60/40 and reset
     `signal = s_val`.
   - If `s_val < signal` (buy signal): pull the shortfall from
     bonds, capped at `min(shortfall, 0.90 × b_val, b_val − 0.10 ×
     total)` — i.e. buys are capped at 90% of bond value (Kelly's
     throttle) and bonds never fall below 10% of the portfolio (floor).
5. **Signal-line advance.** `signal ×= (1 + target_q)` — 9% per
   quarter, compounding, never adjusted down — except on reset
   quarters (30-Down forced reset, spike reset, base reset), where
   `signal` is set to the new stock-sleeve value and does NOT grow
   that quarter.

**SMA override** (`use_override=True` only): daily. `below_sma = QQQ
close < 200-day SMA of QQQ`; `override_active = below_sma.shift(1)`.
While active, the stock sleeve compounds at BIL's return and its value
is recorded in `w_cash` (weight conversion shows stock→cash); the
quarterly mechanics keep running unchanged. Assumption A4: buys during
an override go into the sleeve's current holding (cash). Execution is
on the next close after the signal (already built into the
`shift(1)`).

**Ruin guard:** if `s_val + b_val ≤ 0`, both sleeves are zeroed and the
day records 100% cash.

## 5. Per-mode parameter table

| Parameter | `ninesig_base` | `ninesig_sma200_override` |
|---|---|---|
| `target_q` (quarterly signal growth) | 0.09 | 0.09 |
| `start_stock_w` (initial stock weight) | 0.60 | 0.60 |
| `use_override` | False | True |
| Buy cap | 90% of bond value | 90% of bond value |
| Bond floor | 10% of portfolio | 10% of portfolio |
| 30-Down trigger | TQQQ ≤ 70% of 8-quarter rolling high | same |
| 30-Down skips | 2 sell skips | 2 sell skips |
| 30-Down forced exit | after 8 quarters (base reset) | same |
| Base-reset trigger | bonds > 30% after a sell quarter | same |
| Spike-reset trigger | TQQQ +100% in one quarter outside 30-Down | same |
| Override signal | — | QQQ close < 200-day SMA, next-close execution |

## 6. Rebalance schedule and execution timing

- **Rebalance frequency:** quarterly (last trading day of
  Mar/Jun/Sep/Dec); the portfolio is fully recomputed every quarter.
- **SMA override:** daily (only in `ninesig_sma200_override`).
- **Signal → execution:** quarter-end mechanics are decided at the
  quarter-end close and take effect the next trading day. The weight
  matrix `B` is returned in the runner's decision-aligned form: the
  Oct 2026 timing fix records pre-rebalance holdings during each day
  and then shifts the whole series back one day (`B.shift(-1)`) so the
  runner's `B.shift(1)` credits each day's return to the portfolio
  actually held that day. `main()` uses `B.shift(1)` on top.

## 7. Warmup and start of track record

`min_history_months = 15` (constructor). `compute_valid_start_date`
requires: 201 trading days of QQQ history (`s_sma.index[200]`; enough for the SMA
  value at the 200th index position), 10 quarter-ends of TQQQ history (`qends.index[9]`)
history (8-quarter rolling high + current), and valid history for all 3
traded assets. In practice real TQQQ data (inception Feb 2010) binds the
start; there is no synthetic pre-2010 TQQQ reconstruction.

## 8. Panel contract

The strategy does **not** override `Algo.prepare_panel` — it relies on
the runner's default panel (trim to the common valid period), and its
`run()` calls `strip_until_all_tickers_valid(S)` before running. This
is appropriate: the engine needs concurrently-valid data on only 4
tickers, and its warmup is expressed via `compute_valid_start_date`
rather than pre-trim history.

## 9. Reference results (for validation, not for fitting)

BestFolio's published numbers (source, cited in the docstring — these
are BestFolio's, not our own measured figures):

- Base: real TQQQ 2010-02 → 2026-04: **39.4% CAGR / 0.82 Sharpe /
  −72.1% MaxDD**; extended 1999-07 → 2026-04: **8.28% / 0.44 /
  −99.73%**.
- With SMA override: extended 1999 → : **22.05% CAGR / −68.68%
  MaxDD** (vs 8.91% / −99.73% without); 2010 window: 39.86% → 31.53%
  with override.

Our own measured numbers: not recorded in the docstring — run
`main()` (or the full-library run) and re-run before quoting.

## 10. Known deviations from the source

1. Real TQQQ only (Feb 2010+); BestFolio's extended 1999 backtest uses
   a synthetic TQQQ reconstruction we do not attempt.
2. No contributions.
3. Override cash = BIL; BestFolio used era overnight rates.
4. Timing fixed Oct 2026: `B` is decision-aligned (was execution-aligned
   / pre-rebalance recording, which double-lagged under the runner's
   `B.shift(1)`).

## 11. Honest ambiguity flags

- **A1 (flagged in docstring):** the 30-Down trigger is evaluated at
  quarter-ends on TQQQ quarter-end closes vs the prior 8 quarter-end
  closes — BestFolio's phrasing is "8-quarter rolling high of the plan's
  own stock ETF". Follow the code in case of doubt.
- **A2 (flagged):** on reset quarters the signal line is set to the new
  stock sleeve value and does not additionally grow 9% that quarter.
- **A3 (flagged):** override cash = BIL; BestFolio used era overnight
  rates — small economic difference in low-rate eras.
- **A4 (flagged):** buys during an active override go into the sleeve's
  current holding (cash); quarterly mechanics otherwise unchanged.
- **A5 (flagged):** quarter-ends = last trading day of Mar/Jun/Sep/Dec.
- The `roll_high` window `tqqq_q[qpos−8:qpos]` is the 8 quarter-ends
  strictly before the current one — it excludes the current quarter-end.

## 12. Pseudocode

```
INPUT: daily adjusted closes for TQQQ, AGG, BIL, QQQ
s = 0.6*W; b = 0.4*W; signal = s          # dollar sleeves
sma200 = rolling(200) mean of QQQ closes
below = QQQ < sma200; override = below.shift(1)
for each trading day d (in order):
    r_s = BIL ret if override[d] else TQQQ ret
    s *= 1+r_s; b *= 1+r_bond
    record w_stock = 0 (in_cash) else s/(s+b); w_bond = b/(s+b)
    if d is a quarter-end:
        roll_high = max TQQQ close over prior 8 quarter-ends
        if not td_active and TQQQ <= 0.7*roll_high: enter 30-Down (2 skips)
        if td_active: quarters+=1; exit on recovery or forced base reset at 8
        if TQQQ quarter return >= 100% and not td_active: spike reset (60/40)
        else if s >= signal: sell surplus (skip if td_skips>0);
                            base reset if bonds > 30% after sell
        else: buy shortfall, capped at min(shortfall, 0.9*b, b-0.1*total)
        if not reset_this_quarter: signal *= 1.09
shift B back one day (decision-aligned for the runner's B.shift(1))
```
