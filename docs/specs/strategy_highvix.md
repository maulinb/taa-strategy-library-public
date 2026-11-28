# Implementation Spec — High-VIX Threshold Contrarian Timing

**File:** `strategy_highvix.py` (class `HighVIX`)
**Source:** Bansal & Stivers (2023), "Time-Varying Equity Premia with a
High-VIX Threshold and Sentiment" (SSRN 4477652); companion Bansal,
Connolly & Stivers (2022), "Beta and Size Equity Premia Following a
High-VIX Threshold"; Bollerslev, Tauchen & Zhou (2009) as corroborating
direction.
**Replication status:** labeled reconstruction (the paper's sentiment
leg is omitted; the implementation is a binary timing rule on the paper's
threshold finding, not the paper's forecasting regressions).
**Spec scope:** the `HighVIX` class and its 4 registry modes.

## 1. Modes

| Mode | Rule | Cash trigger |
|---|---|---|
| `highvix_contra` | VIX > 80th pct → 100% SPY; else 100% SHY | VIX ≤ 80th pct (ungated) |
| `highvix_tilt` | VIX > 80th pct → 100% SPY; else 60% SPY / 40% SHY | VIX ≤ 80th pct (ungated) |
| `highvix_contra_sahm` | As `highvix_contra` | VIX ≤ 80th pct **AND** Sahm Rule signals recession |
| `highvix_tilt_sahm` | As `highvix_tilt` | VIX ≤ 80th pct **AND** Sahm Rule signals recession |

The `_sahm` twins (added 2026-10-15, ticket #78, per Maulin's decision)
are generated programmatically: each base mode gets a twin identical in
every respect except the defensive (cash) leg is gated by the Sahm Rule.
Existing modes are untouched.

## 2. Universe (exact tickers and roles)

All four modes share one tickers dict:

`tickers = {"equity": "SPY", "cash": "SHY", "spot": "^VIX"}`

- `equity`: SPY (risk-on leg).
- `cash`: SHY (dashboard convention: 3-month T-bill proxy — the
  defensive leg).
- `spot`: ^VIX (the threshold signal series; never held).

## 3. Data inputs and point-in-time timing

- **Prices:** daily SPY/SHY closes plus the daily ^VIX spot series
  (`data/vix_cache.csv`, 1990→).
- **Threshold:** month-end VIX vs its **expanding-window 80th
  percentile**, `min_periods=252` trading days (`vix.expanding(min_periods=252).quantile(0.80)`).
- **Signal calendar:** month-ends from the VIX series itself
  (last VIX observation per calendar month).
- **Sahm gate (sahm twins only):** `data.sahm_gate.sahm_trigger_at(vix_m.index)`
  — Sahm ≥ 0.5 on monthly UNRATE with the one-month release lag (the
  same module PAA uses; see strategy_paa2 spec §7).
- **Panel contract (Oct 18, 2026):** the class does **not** override
  `Algo.prepare_panel` — the runner applies the **default trim** (common
  valid period) to the passed panel. Additionally, `run_daily_direct`
  trims the panel to start at the **first signal date** (first month-end
  with non-zero weights, i.e. once 252 VIX days exist). `run(S)` with
  `S = None` (the `__main__` path) self-loads
  `taa_prices.csv` + `vix_cache.csv` instead; the runner always passes a
  panel, so the runner path uses the trimmed runner panel.

## 4. Signal computation (per month-end T)

Constants: `WARMUP_DAYS = 252`, `PCT = 0.80`.

**Step 1:** `th(T)` = 80th percentile of ^VIX over the expanding window
ending at T (min 252 trading days; earlier month-ends get NaN → skipped,
emitting zero weights).

**Step 2:** `fear(T)` = `vx(T) > th(T)` — **strict** greater-than; VIX
exactly at the percentile is NOT fear.

**Step 3 (sahm twins only):** if not `fear(T)`, recompute
`fear(T) = NOT sahm_trigger(T)`. Net effect:

| VIX vs threshold | Sahm recession? | Allocation |
|---|---|---|
| Above (fear) | either | 100% SPY (risk-on) |
| Below | Yes (≥ 0.5) | Defensive (cash leg applies) |
| Below | No | 100% SPY (risk-on — gate open) |

So the defensive allocation happens only when the strategy's own
defensive signal fires (VIX below threshold) **AND** the Sahm Rule
signals a recession; otherwise it stays risk-on.

**Step 4 — weights:**
- `contra`: fear → {SPY: 1.0, SHY: 0.0}; else {SPY: 0.0, SHY: 1.0}.
- `tilt`: fear → {SPY: 1.0, SHY: 0.0}; else {SPY: 0.6, SHY: 0.4}.
- Unknown `rule` raises `ValueError`.

## 5. Portfolio construction

- Monthly weights on the (SPY, SHY) columns only; ^VIX never appears in
  the weight frame.
- Between month-ends: forward-filled and held constant daily.
- Long-only; weights sum to 1.0 by construction.

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Fear test | Strict `vx > th`; equality → not fear (defensive branch) |
| NaN VIX or threshold | Month skipped (zero weights) — covers the first 252 trading days |
| Sahm trigger missing | `sahm_trig.get(date, False)` → False → risk-on |

## 7. Sahm recession gate (sahm twins only)

Identical module/mechanics to PAA's gate: binary recession indicator
from monthly UNRATE with a one-month release lag; missing values
default to no-recession. Research note in the file
(research/beargate_reentry/, Oct 2026): +0.7pp to +3.7pp CAGR across
the 10 defensive algos, ~80% fewer false defensive months, at the cost
of a halved crisis hit rate. These figures are research-batch claims,
not re-validated per mode.

## 8. Warmup, validity, and start of track record

- First signal needs **252 trading days** of ^VIX: 1991-01-02 onward
  (^VIX from 1990-01-02). The track record starts at the first month-end
  with valid threshold and signal.
- `min_history_months=1` in the constructor is nominal; the 252-day VIX
  warmup is the binding gate.

## 9. Rebalance schedule and execution timing

- **Rebalance:** monthly, fully rebalanced each month-end.
- **Signal → execution:** B[t] = weights decided at close t; the runner
  applies the single execution shift (T+1). No lookahead. (The paper's
  own "temporal gap" between signal and return window makes next-day
  execution a faithful approximation.)

## 10. Reference results (for validation, not for fitting)

From the file docstring / paper map (1994-01-31 → 2026-10-09):

- `highvix_contra`: **6.25% CAGR / 0.43 Sharpe / −41.11% MaxDD** — holds
  SPY only ~30% of days; sitting in SHY 70% of the time forfeits the
  equity premium.
- `highvix_tilt`: **9.17% / 0.57 / −48.15%** — better CAGR from the 60%
  baseline but rides crashes at 100% SPY when VIX spikes.
- Sahm twins: no per-mode figures quoted; expect fewer defensive months
  and higher CAGR per the beargate research (unverified per mode —
  re-run before quoting).

Lesson (docstring): the paper's edge is about *conditional expected
returns*, not a binary timing rule; the premium is real but the entry
takes the left tail (VIX crosses the threshold *during* the crash).

## 11. Known deviations from the paper

1. **Sentiment term omitted** (Baker-Wurgler index: monthly,
   low-frequency, not in the repo's price framework). The paper's
   featured model is threshold + sentiment; ours is threshold-only — a
   documented lower bound.
2. **Binary timing rule** vs the paper's 1/3/6/12-month forecasting
   regressions (the paper predicts excess returns; we implement a
   portfolio rule on the threshold).
3. **Execution:** next-day execution (approximates the paper's temporal
   gap).
4. **Sahm-gated twins** are a library extension (Oct 2026), not from the
   paper.

## 12. Pseudocode

```
INPUT: daily ^VIX spot series V, daily closes for SPY/SHY (runner-trimmed to common valid period)
th = V.expanding(min_periods=252).quantile(0.80)     # 80th pct threshold
M = month-ends of the VIX series
for each month-end T in M:
    vx, thr = V(T), th(T);  if either NaN: emit zero weights; continue
    fear = vx > thr                                          # strict
    if mode is sahm-gated and not fear:
        fear = not sahm_trigger(T)                          # defensive only in recession
    if rule == contra:  w = {SPY:1, SHY:0} if fear else {SPY:0, SHY:1}
    else:               w = {SPY:1, SHY:0} if fear else {SPY:0.6, SHY:0.4}
    emit w as decided-at-close-T weights (runner applies T+1)
trim panel to first non-zero signal month; forward-fill monthly weights daily
```
