# Implementation Spec — RSI(2) Mean-Reversion (Connors-style)

**File:** `strategy_rsi2.py` (class `RSI2MeanReversion`, results dataclass
`RSI2Results`)
**Source:** Larry Connors & Cesar Alvarez, "Short Term Trading Strategies
That Work" (RSI(2) mean-reversion research); Connors/Cain, "The Alpha
Formula" (probability-weighted entry — Ch. 6 diversification, Ch. 4
capital preservation); Paul Tudor Jones / Alpha Formula regime filter
(price vs 200-day SMA).
**Replication status:** verified replication of the rules; converted from
the user-supplied `RSI2.py` ("The Alpha Formula" annotated implementation)
Oct 9, 2026.
**Spec scope:** the `RSI2MeanReversion` class and its 2 registry modes
(`rsi2_standard`, `rsi2_aggressive`).

## 1. Modes

| Mode | Label | `rsi_period` | `sma_period` | `bands` (RSI threshold → weight) |
|---|---|---|---|---|
| `rsi2_standard` | "RSI(2) Standard" | 2 | 200 | (5, 1.00), (10, 0.60), (15, 0.25) |
| `rsi2_aggressive` | "RSI(2) Aggressive" | 2 | 200 | (10, 1.00), (20, 0.60), (30, 0.25) |

Bands are evaluated in ascending threshold order: the first band whose
threshold strictly exceeds the asset's RSI wins (RSI < 5 → 1.00;
5 ≤ RSI < 10 → 0.60; 10 ≤ RSI < 15 → 0.25; RSI ≥ 15 → 0.00 in standard
mode). The vectorized implementation iterates bands in reverse so
tighter bands overwrite wider ones — same result.

## 2. Universe (exact tickers and roles)

The registry declares `"tickers"` as a **flat list, not a role dict**
(deviation from the library's per-algorithm ticker-role convention —
flagged in §12):

| Ticker | Role in logic |
|---|---|
| SPY | Rotation candidate (ETF proxy for original VFINX) |
| QQQ | Rotation candidate (ETF proxy for original FOCPX) |
| GLD | Rotation candidate (ETF proxy for original GC=F) |
| TLT | Rotation candidate (ETF proxy for original VUSTX) |
| VEA | Rotation candidate (ETF proxy for original VWIGX) |

All five play the identical role (mean-reversion candidate); there are no
distinct per-asset roles and no cash ticker — unallocated weight is idle
(earns 0%). Any tickers absent from the input panel are silently dropped
from `cols`; if none remain, `run()` raises `ValueError`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (dividend-/split-adjusted; Yahoo
  `auto_adjust=True`), declared via `DATA_SOURCES`
  (`"yahoo": [GLD, QQQ, SPY, TLT, VEA]`).
- **Signal calendar:** DAILY. Signals are computed on day t's close.
- **RSI definition (simple, per the original — NOT Wilder's):**
  RSI(2) = 100 − 100/(1 + RS), where RS = (mean of positive day-over-day
  changes over 2 days) / (mean of absolute negative changes over 2 days),
  both via simple rolling means. A zero-loss window yields NaN RS →
  NaN RSI → no weight (guard below).
- No lookahead: all indicators use closes through day t.

## 4. Signal computation (per signal date t, for each asset)

**Step 1 — band weight:** w = weight of the first band with RSI < threshold
(§1), else 0.

**Step 2 — regime guard:** signal is **ignored unless C(t) > SMA200(t)**
(price above its 200-day simple moving average) — never buy a dip in a
long-term downtrend. Strict `>`.

**Step 3 — data-sufficiency guard:** weight forced to 0 wherever RSI or
SMA200 is NaN.

**Step 4 — normalize to ≤ 100% exposure:** if the cross-asset weight sum
> 1.0, all weights are divided by the sum; otherwise kept as-is. The
remainder is idle cash at 0% (the original script credited ~4% T-bill
yield on cash — NOT replicated here; the runner measures price return
only).

## 5. Portfolio construction (per signal date t)

- Daily probability-weighted positions across the 5 candidates, capped at
  100% total exposure; remainder idle.
- No cross-asset ranking: each asset's weight is independent (multiple
  assets can be held simultaneously; normalization only binds when the
  sum exceeds 1.0).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| RSI bands | Strict `<` per threshold, ascending order |
| Regime guard | Strict `>`: price must exceed the 200d SMA |
| Over-exposure | Pro-rata scale-down only when Σw > 1.0 |

## 7. Warmup and start of track record

- Declared class-level warmup: `min_history_days = sma_period + 5 = 205`.
- In the code, warmup is enforced by the data-sufficiency guard (§4 Step
  3): no weights until RSI(2) and the 200d SMA are both valid (~200
  trading days). Leading no-position rows are then trimmed: B and X start
  at the first day with any positive absolute weight ("never emit
  pre-data weights").

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** daily. Positions are recomputed every trading
  day from that day's close.
- **Signal → execution:** signals computed on day t apply from **day t+1**
  (no lookahead). The returned `RSI2Results.B` holds signal-day weights
  (decided at close t); the library convention is that the runner applies
  the one-day execution lag (`B.shift(1)` in `_portfolio_returns`).
  `run()`'s own equity line computes `w.shift(1) × (X − 1)` consistently.

## 9. Panel contract

Does **not** override `Algo.prepare_panel`. Relies on the runner's
default contract (trim to the common valid period before `run()`).
**Note:** the class also does **not** implement `run_daily_direct` — it
overrides `run(price_df)` directly and returns the `RSI2Results`
dataclass (`B`, `X`, `equity`), not `AlgoResult`. The runner consumes
`res.B` / `res.X` from it. A caller expecting `run_daily_direct` will
fail — the method does not exist on this class.

## 10. Reference results (for validation, not for fitting)

Docstring validation (Oct 2026), **mode not labeled in the docstring** —
re-run per mode before quoting:

- Ours: **6.73% CAGR / 0.62 Sharpe / −17.6% MaxDD, 1993 → 2026**
  (no published figure to validate against).

## 11. Known deviations from the source / write-up

1. **ETF proxies for the original mutual funds:** VFINX→SPY, FOCPX→QQQ,
   GC=F→GLD, VUSTX→TLT, VWIGX→VEA.
2. **Idle cash earns 0%** here; the original credited ~4%/yr T-bill yield.
3. **Simple (SMA-based) RSI** kept for fidelity to the original (not
   Wilder's smoothed RSI).

## 12. Honest ambiguity flags

1. **Validation mode unlabeled:** 6.73%/0.62/−17.6% does not state which
   mode produced it.
2. **Flat ticker list, no roles:** `"tickers"` in the registry is a list,
   not a role→ticker dict — a deviation from the library's ticker-role
   convention (documented as-is; follow the code).
3. **`run()` returns `RSI2Results`, not `AlgoResult`**, and there is no
   `run_daily_direct`. The runner handles this via `res.B`/`res.X`, but
   any tooling that expects `AlgoResult` (or calls `run_daily_direct`)
   will break.
4. RSI with zero 2-day loss → NaN → no position (the code does not cap
   RSI at 100 in that case).

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for [SPY, QQQ, GLD, TLT, VEA]
for each trading day t (in chronological order):
    for each asset a:
        rsi = 100 − 100/(1 + mean(gains,2)/mean(losses,2))   # simple means
        w_a = first band weight with rsi < threshold, else 0  # §1
        if NOT (C_a(t) > SMA200_a(t)): w_a = 0               # regime guard
        if rsi or SMA200 is NaN: w_a = 0
    if Σ w > 1.0: w = w / Σ w
    emit w for signal date t
# trim leading all-zero rows; returned B is signal-day weights
# execution: positions apply from t+1 (runner shifts B by one day)
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
