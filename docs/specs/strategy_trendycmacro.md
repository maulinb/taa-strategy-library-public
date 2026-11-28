# Implementation Spec — TrendYCMacro (Durian & Vojtko / AllocateSmartly)

**File:** `strategy_trendycmacro.py` (class `TrendYCMacro`)
**Source:** AllocateSmartly, "Testing TrendYCMacro from Durian & Vojtko
of Quantpedia"
(https://allocatesmartly.com/testing-trendycmacro-from-durian-and-vojtko-of-quantpedia/);
Quantpedia, "Avoid Equity Bear Markets with a Market Timing Strategy —
Revisiting our research"; Durian & Vojtko, original paper (SSRN).
**Replication status:** verified replication (rules fully specified by
AllocateSmartly).
**Spec scope:** the `TrendYCMacro` class and its single registry mode
`trendycmacro_standard`.

## 1. Modes

| Mode | Rule |
|---|---|
| `trendycmacro_standard` | Economic-strength maintenance rule + trend/Rachev/yield-curve entry rule; long SPY else BIL; monthly |

## 2. Universe (exact tickers and roles)

- **Equity:** `SPY` (role `"equity"`).
- **Cash:** `BIL` (role `"cash"`).
- **Macro inputs (FRED, latest vintage — NOT real-time ALFRED
  vintages; labeled deviation, see §12):** `RRSFS` (Real Retail & Food
  Services Sales), `INDPRO` (Industrial Production), `HOUST` (Housing
  Starts) — monthly; `DGS10` (10Y Treasury yield), `DTB3` (3M Treasury
  yield) — daily, month-end value.
- `investable` = [SPY, BIL]. The strategy is binary: 100% SPY or 100%
  BIL, never a mix.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes from the runner panel (yahoo: SPY, BIL;
  `DATA_SOURCES` declares exactly these 2 for yahoo plus the 5 FRED
  series).
- **FRED macro:** loaded in `from_registry` via
  `data_loader.load_fred_with_fallback(sid)` per series — tries a FRED
  download first, falls back to the local `./data/fred_cache.csv`; if a
  series is unavailable (None or empty) → `ValueError("TrendYCMacro
  needs FRED data: ...")`. **Fail loudly — no silent fallback.**
- **Signal calendar:** last trading day of each calendar month
  (`groupby(index.to_period("M")).tail(1)` on rows with any valid
  data). Macro is aligned on **calendar** month-end: for a price
  month-end at trading day `ts`, `mkey = ts + MonthEnd(0)` (FRED
  monthly is calendar month-end).
- **Reporting lag:** `_macro_monthly()` resamples each macro series to
  month-end-last, ffill's, then applies `.shift(1)` — a **1-month
  reporting lag** on RRSFS/INDPRO/HOUST. DGS10/DTB3 are NOT lagged
  (month-end values as of mkey).
- **Yield inputs:** DGS10 and DTB3 enter as month-end levels (no
  smoothing).

## 4. Signal computation (per month-end T, trading day ts)

State `is_long` persists across months (initial value: **False** —
the strategy starts in cash).

**Step 1 — economic-strength inputs (YoY, 1-month lag baked in):**

For each of RRSFS, INDPRO, HOUST: `YoY = v(mkey)/v(mkey−12m) − 1`
using the lagged series. `econ_ok = True` iff mkey and mkey−12m are
both in the macro index, neither value is NaN, `v_past != 0`, and
**all three YoY changes are strictly > 0**.

**Step 2 — trend / yield-curve inputs:**

- `above_200d`: SPY close at ts > 200-trading-day SMA of SPY daily
  closes ending at ts (strict `>`).
- `rachev`: 200-day Rachev ratio of daily **excess** returns
  (SPY daily % return minus BIL daily % return, BIL reindexed to the
  SPY window and ffilled) over the last 200 trading days ending at ts.
  AllocateSmartly's definition (NOT the tail-based academic Rachev):
  `mean(x[x > median]) / mean(x[x < median]) × (−1)`.
  Returns NaN if fewer than 190 observations, if either side of the
  median is empty, or if the below-median mean is ~0 and the
  above-median mean is ≤ 0 (returns +inf if above-median mean > 0).
- `curve_ok`: `DGS10(mkey) > DTB3(mkey)` (strict; non-inverted curve).
- `inputs_ok` requires: mkey in the macro index, SMA200/rachev/y10/y3m
  all non-NaN, and the SPY window has ≥ 200 rows.

**Step 3 — position update:**

```
if is_long and econ_ok:      is_long = True    # strength MAINTAINS, never initiates
elif inputs_ok and above_200d and rachev > 1.0 and curve_ok:
                             is_long = True    # entry needs ALL THREE
else:                        is_long = False
```

- The economic-strength rule can only **maintain** an existing long —
  it can never initiate one (initial state is cash).
- Entry requires all three of trend, Rachev > 1.0, and curve
  simultaneously. `rachev > 1.0` is strict; NaN → False → exit.
- The row written is `1.0` in SPY if `is_long` else `1.0` in BIL —
  **every month-end gets a decided 0/1 row** (no zero rows, no warmup
  NaNs in B).

## 5. Portfolio construction (per month-end T)

Binary: `w_SPY = 1.0, w_BIL = 0.0` when long; `w_SPY = 0.0, w_BIL =
1.0` when not. No partial positions, no mixing. (Warmup months resolve
to cash: with `is_long` starting False and `inputs_ok` False before
200 days of SPY history, the first branch can't fire and the entry
branch fails on `inputs_ok` → cash.)

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Macro YoY | Strict `> 0` for ALL THREE series; exactly 0.0 → `econ_ok = False` |
| SPY vs 200d SMA | Strict `>`; exactly equal → not above → entry blocked |
| Rachev | Strict `> 1.0`; NaN (incl. <190 obs) → entry blocked |
| Yield curve | Strict `10Y > 3M`; flat/inverted → entry blocked |
| Maintenance | All-three-positive maintains; a single non-positive macro YoY breaks maintenance only via the entry test failing (note: `is_long and econ_ok` keeps the position WITHOUT re-checking trend/Rachev/curve) |

## 7. Economic-strength maintenance rule

This is the strategy's signature mechanism and deserves its own
section: once long, the position is **maintained** month to month as
long as all three macro YoY changes stay positive — the trend, Rachev,
and curve conditions are NOT re-checked while maintained. The
maintenance rule therefore lets the strategy ride through
trend-indicator flickers during mid-cycle expansions, but it also
means **late-cycle overstay**: macro stays positive as the market
rolls over, so exits wait for either a macro YoY to turn non-positive
or (after maintenance breaks) the triple entry test to fail.

## 8. Warmup, validity, and start of track record

- **Valid start:** `compute_valid_start_date` requires ≥ 210 daily SPY
  observations (200-day SMA + Rachev window + buffer) AND ≥ 14 months
  of non-NaN lagged macro; returns the max of the 210th daily date and
  the 14th macro month. Raises `ValueError` if SPY/BIL missing, any
  FRED series missing, or history short.
- **Panel contract:** runner default (no `prepare_panel` override).
  `run(S)` strips leading rows until SPY and BIL are both valid
  (`strip_until_all_tickers_valid`), then `run_daily_direct` trims the
  daily track record to `start_date`. FRED series are loaded once in
  `from_registry` (network or local cache) and are NOT part of the
  price panel.
- **FRED vintages:** latest-vintage (revised) data, not real-time
  vintages — a labeled deviation (§12). The 1-month reporting lag
  (`shift(1)`) is the only PIT protection on the macro side.
- `min_history_months = 14` (base-class attribute).

## 9. Rebalance schedule and execution timing

- **Rebalance:** monthly. The binary position is re-evaluated every
  month-end; `is_long` carries forward otherwise.
- **Signal → execution:** month-end close signals apply to the
  following month (no lookahead). Monthly 0/1 rows are reindexed onto
  the daily calendar and forward-filled; the daily return uses the
  previous day's position (the smoke test applies `B.shift(1)` —
  Convention A, the runner applies the t+1 lag).
- **Between signals:** the position is held constant (forward-filled)
  each trading day until the next month-end. "Hold until the final
  trading day of M+1."

## 10. Worked example

At month-end T: SPY closes at 452, above its 200-day SMA of 431;
the 200-day Rachev of SPY-over-BIL excess returns is 1.35; DGS10 =
4.2% > DTB3 = 3.8% (curve not inverted). But the strategy is currently
in cash (`is_long = False`). Maintenance can't fire (not long), so
entry is tested: `inputs_ok` ✓, `above_200d` ✓, `rachev 1.35 > 1.0` ✓,
`curve_ok` ✓ → `is_long = True`, 100% SPY for the next month. Next
month-end: SPY drops below its 200d SMA and Rachev falls to 0.8, but
all three macro YoY changes are still positive → `is_long and
econ_ok` → stays 100% SPY (maintenance overrides the failed entry
test). The month a macro YoY turns ≤ 0, maintenance breaks and the
triple test (now failing) sends the strategy to BIL.

## 11. Reference results (for validation, not for fitting)

The docstring's DRAWDOWN ANATOMY is explicitly **"needs review —
populate from a validation run"** — no measured CAGR/Sharpe/MaxDD is
quoted in the file. Reference figures live in
`data/paper_algorithm_map.csv` (search "trendycmacro") and
`data/final_summary_report.csv`. Do not quote backtest numbers for
this strategy until a validation run is recorded.

## 12. Known deviations from the paper / write-up

1. **FRED vintages:** RRSFS/INDPRO/HOUST/DGS10/DTB3 are
   latest-vintage (revised), not real-time ALFRED vintages. The
   authors' unbiased test and AllocateSmartly's vintaged replication
   both use point-in-time data — this implementation does not.
2. **Rachev definition:** AllocateSmartly's explicit
   upper/lower-partial-moment ratio (mean above median / mean below
   median × −1), NOT the academic tail-based Rachev ratio.
3. **"200-day average"** = 200-trading-day simple moving average of
   SPY daily closes.
4. **Initial state = cash** (maintenance never initiates) — our spec
   of the write-up's rule.

## 13. Pseudocode

```
INPUT: daily closes P[SPY], P[BIL]; FRED series RRSFS, INDPRO, HOUST (monthly), DGS10, DTB3 (daily)
macro_m = each series resampled to calendar month-end, ffilled
lagged[s] = macro_m[s].shift(1) for s in {RRSFS, INDPRO, HOUST}   # 1m reporting lag
is_long = False
for each price month-end T (trading day ts), mkey = calendar month-end of T:
    econ_ok = (mkey and mkey−12m in macro index, values non-NaN, v_past≠0,
               and YoY > 0 for all three of RRSFS/INDPRO/HOUST on lagged series)
    above_200d = P_SPY(ts) > SMA200_SPY(ts)
    excess = pct_change(P_SPY over last 200 days ≤ ts) − pct_change(P_BIL aligned)
    rachev = mean(excess[>median]) / mean(excess[<median]) × (−1)   # NaN if <190 obs
    curve_ok = DGS10(mkey) > DTB3(mkey)
    inputs_ok = mkey in macro index and all of (SMA200, rachev, DGS10, DTB3) valid and 200 rows
    if is_long and econ_ok:        is_long = True
    elif inputs_ok and above_200d and rachev > 1.0 and curve_ok: is_long = True
    else:                          is_long = False
    w = 1.0 SPY if is_long else 1.0 BIL
hold w constant daily; returns: r(d) = w(d-1)·(P_SPY(d)/P_SPY(d-1) − 1) (+ BIL leg)
```

## 14. Known code quirks / bugs (as-is behavior)

1. **`from_registry` loads FRED at construction time** (network call
   inside `from_registry` unless `./data/fred_cache.csv` satisfies the
   fallback). A builder reproducing this offline must pre-populate the
   FRED cache or inject `econ={...}` directly.
2. **`_rachev_ratio` accepts 190–199 observations** ("allow small
   gaps") while the docstring says "200 trading days" — the window is
   the last 200 closes (199 returns); the 190 floor tolerates NaN gaps
   in the panel.
3. **Every month-end row is decided (0/1)** — there are no NaN/zero
   warmup rows in `B`; pre-signal months are simply cash rows, and the
   track record is trimmed by `compute_valid_start_date`, not by
   weight inspection.
4. **DRAWDOWN ANATOMY is unpopulated** ("needs review") — the spec
   cannot describe the strategy's realized drawdown episodes from the
   file; see §11.
