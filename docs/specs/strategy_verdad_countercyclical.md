# Implementation Spec — Verdad Countercyclical (Verdad Capital 2021)

**File:** `strategy_verdad_countercyclical.py` (class `VerdadCountercyclical`)
**Source:** Verdad Capital (Dan Rasmussen et al.), "Designing a
Countercyclical Strategy," Verdad Capital research archive, 2021.
URL: https://verdadcap.com/archive/designing-a-countercyclical-strategy
**Replication status:** labeled reconstruction (Verdad publishes the
framework and indicator logic; exact portfolio weights per sleeve are our
implementation of their described sub-portfolios).
**Spec scope:** the `VerdadCountercyclical` class and its 2 registry modes.
Standalone `main()` smoke-run is OUT of scope.

## 1. Modes

| Mode | `variant` | Description |
|---|---|---|
| `verdad_countercyclical` | `full` | Regime tree + 200-day/5-day trend overlay |
| `verdad_nooverlay` | `nooverlay` | Regime tree only (no circuit breaker) |

## 2. Universe (exact tickers and roles)

Module-level sleeve definitions (all liquid US ETFs):

- **GROWTH** (counter-cyclical equity load): `VBR` (small-cap value),
  `SPY` (broad equity) — 50/50.
- **INFLATION** (real assets): `GLD` (gold), `DBC` (broad commodities) —
  50/50.
- **SLOWDOWN** (duration): `IEF` (intermediate Treasuries), `LQD` (IG
  corporates) — 50/50.
- **RISKY** (sleeves subject to the overlay): GROWTH + INFLATION =
  `VBR, SPY, GLD, DBC`.
- **FALLBACK** (overlay destination, 10Y Treasury proxy): `IEF`.
- **ALL_TICKERS** (traded set): `DBC, GLD, IEF, LQD, SPY, VBR` (sorted).
- Within-sleeve weights are equal-weight — our spec; Verdad does not
  publish exact sleeve weights.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for the 6 ETFs.
- **FRED indicators** (`data/fred_cache.csv` via `ensure_cache`,
  `_load_fred_panel`, monthly):
  - `spread` = BAMLH0A0HYM2 (HY option-adjusted spread).
  - `slope` = DGS10 − DGS1 (yield-curve slope).
  - `spread_med`, `slope_med` = trailing-**120-month** medians,
    `min_periods=120` (10-year trailing medians, robust to 2008/2020
    spikes).
- **1-month publication lag:** the signal for calendar month M reads the
  FRED row labeled M−1 (month-start label). The panel itself is NOT
  shifted; the lag is applied at lookup time in `_regime_for_month`.
  Trailing medians likewise use data through M−1 only.
- **Panel contract:** no `prepare_panel` override; `run()` applies
  `strip_until_all_tickers_valid(S)` (runner default panel).

## 4. Signal computation — the two-stage regime tree

For calendar month M (evaluated at M's month-end, using FRED labeled
M−1):

1. **Stage 1 — credit fear gauge:** if spread(M−1) > spread_med(M−1) →
   regime = **growth** (wide spread = counter-cyclical BUY risk). This is
   INVERTED vs conventional risk models — the paper's signature.
2. **Stage 2 — inflation question** (spread tight): if slope(M−1) <
   slope_med(M−1) → regime = **inflation** (flat curve = rising-inflation
   expectations → real assets); else → **slowdown** (steep curve =
   falling inflation expectations → duration).
3. Comparisons are strict: spread == median → not growth; slope ==
   median → slowdown.
4. If the FRED label is missing or any value is NaN → regime None →
   parked 100% in FALLBACK (IEF) on that month-end (stripped by the valid
   start date in practice).

Monthly weights: regime growth → 0.5 VBR + 0.5 SPY; inflation → 0.5 GLD +
0.5 DBC; slowdown → 0.5 IEF + 0.5 LQD. Every non-zero row sums to 1.0
(verified; `RuntimeError` otherwise).

## 5. Portfolio construction and the 200-day overlay (`full` variant only)

- Monthly regime weights are unioned with the daily index and
  forward-filled (Convention A, no inner shift).
- **Overlay (full variant):** on the DAILY book —
  - sma200 = trailing-200-trading-day SMA per RISKY ticker
    (`min_periods=200`).
  - below = close < sma200 (strict).
  - trigger = 5 CONSECUTIVE closes below the 200d SMA
    (`rolling(5, min_periods=5).sum() == 5`).
  - On trigger days for ticker t: `B_d[t] −= B_d[t]` (set to 0) and
    `B_d[IEF] +=` the moved weight. When the trigger clears, weights
    revert to the regime book (forward-fill).
  - Note the overlay moves the whole regime sleeve weight of t (e.g.
    0.5) into IEF — it is all-or-nothing per ticker per day, not
    proportional to overshoot.
- **nooverlay variant:** skips this block entirely; regime weights pass
  through unchanged.
- Daily rows verified to sum to 1.0 wherever active.

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Spread vs median | strict `>` → growth |
| Slope vs median | strict `<` → inflation; else slowdown |
| Overlay trigger | 5 consecutive closes strictly below 200d SMA |
| Missing FRED | park in IEF (no regime) |

## 7. Warmup, validity, and start of track record

- `min_history_months = 122` (120 + 2).
- `compute_valid_start_date` = max(first month-end with a valid
  120m spread median, first month-end with all 6 ETFs valid).
- In the reference data the FRED medians bind: HY spread history
  (BAMLH0A0HYM2 from 1996-12) + 120 months → first regime months in
  2006; the docstring's smoke validation window starts 2006-11-30.

## 8. Rebalance schedule and execution timing

- **Rebalance:** monthly — the regime is re-evaluated every month-end;
  sleeve membership changes only when the tree output changes (plus
  daily overlay moves in the full variant).
- **Signal → execution:** Convention A — B_d[t] is the decision at t's
  close; the runner's `B.shift(1)` (and `AlgoResult._recalculate`)
  applies the t+1 lag. `run_daily_direct` applies no inner shift.
- **Overlay timing note:** the overlay trigger is evaluated on daily
  closes and moves weights on the trigger day itself (Convention A
  then lags it one day like everything else).

## 9. Worked example

End of month M: FRED labeled M−1 shows HY spread 5.8% vs trailing-120m
median 4.9% → wide → **growth**: 50% VBR + 50% SPY for month M+1.
Suppose instead spread 3.9% (< 4.9% median) and slope (DGS10−DGS1)
1.1% vs median 1.6% → flat → **inflation**: 50% GLD + 50% DBC.
If slope had been 2.2% (> 1.6%) → **slowdown**: 50% IEF + 50% LQD.
Full variant: if SPY then closes below its 200d SMA for 5 straight days,
SPY's 0.5 moves to IEF until the trigger clears.

## 10. Reference results (for validation, not for fitting)

Smoke validation, 2006-11-30 → 2026-10-13 (local taa_prices):

- `verdad_countercyclical`: **9.13% CAGR / 0.91 Sharpe / −24.06% MaxDD**.
- `verdad_nooverlay`: **11.18% CAGR / 0.71 Sharpe / −53.88% MaxDD**.
- The overlay costs ~2pp CAGR for ~30pp less drawdown — the intended
  trade. Not yet validated vs Verdad's published figures (their 1970–2020
  backtest predates the ETF universe).

## 11. Known deviations from the paper

1. Small-value composite → `VBR` + `SPY` (Verdad uses their own
   small-value composites).
2. Within-sleeve equal weights are our spec (Verdad does not publish
   exact sleeve weights).
3. IEF as the 10Y Treasury proxy (overlay destination and slowdown
   sleeve leg).
4. Monthly regime cadence with t+1 execution (paper's trading cadence
   unspecified).
5. FRED 1-month publication lag is our PIT implementation.

## 12. Pseudocode

```
INPUT: daily closes for VBR, SPY, GLD, DBC, IEF, LQD; monthly FRED (BAMLH0A0HYM2, DGS10, DGS1)
spread_med = spread.rolling(120, min_periods=120).median()
slope = DGS10 - DGS1;  slope_med = slope.rolling(120, min_periods=120).median()
for each month-end T in calendar month M:
    row = FRED labeled M-1                      # 1-month publication lag
    if row missing/NaN: B[T] = 100% IEF; continue
    if row.spread > row.spread_med:   B[T] = 50% VBR + 50% SPY
    elif row.slope < row.slope_med:   B[T] = 50% GLD + 50% DBC
    else:                             B[T] = 50% IEF + 50% LQD
# daily: union + ffill (no inner shift)
if variant == full:
    for t in [VBR, SPY, GLD, DBC]:
        trig = 5 consecutive closes < trailing-200d SMA
        on trig days: move B_d[t] -> B_d[IEF]
# runner B.shift(1) => t+1 execution
```

## 13. Panel contract and data dependencies

- **No `prepare_panel` override.** `run()` = `strip_until_all_tickers_valid`
  → `run_daily_direct` (runner default panel).
- **yahoo:** DBC, GLD, IEF, LQD, SPY, VBR.
- **fred:** BAMLH0A0HYM2, DGS1, DGS10 via `data/fred_cache.csv`
  (declared `csv: ["fred_cache.csv"]`).
