# Implementation Spec — Daniel-Moskowitz Bear-Indicator Dynamic (SPY Adaptation)

**File:** `strategy_dmbear.py` (class `DanielMoskowitzBear`)
**Source:** Daniel & Moskowitz (2016), "Momentum Crashes and the Behavior of
Momentum," Journal of Financial Economics 122(2):221–247.
https://doi.org/10.1016/j.jfineco.2015.12.002
**Replication status:** LABELED ADAPTATION — the paper is cross-sectional
WML momentum (bear-market indicator = 24m cumulative market return < 0;
ex-ante variance = 126d daily-return variance; dynamic weight scales with
the bear×variance interaction). This file adapts the bear-state logic to
single-asset SPY timing; it is NOT a replication (status corrected Oct 12,
2026).
**Spec scope:** the `DanielMoskowitzBear` class and its single registry
mode (`dm_bear_dynamic`).

## 1. Modes

| Mode | Normal (not bear) | Bear + low vol | Bear + high vol |
|---|---|---|---|
| `dm_bear_dynamic` | 100% SPY | 50% SPY / 50% BIL | 50% SH / 50% BIL |

Single mode. Registry roles: `long: SPY` (bear-indicator signal asset),
`short: SH` (inverse equity), `cash: BIL` (de-risked remainder).

## 2. Universe (exact tickers and roles)

| Role | Ticker | Description |
|---|---|---|
| `long` | `SPY` | Long equity leg; the 24m bear indicator and 126d vol are computed on SPY |
| `short` | `SH` | ProShares Short S&P 500 (−1× SPY) — the bear+high-vol leg |
| `cash` | `BIL` | T-bill cash (the de-risked remainder in both bear states) |

Full traded universe = `SPY, SH, BIL`. `self.tickers`, `self.investable`,
and `self.all_assets` are all this 3-ticker list.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (Yahoo `auto_adjust=True`) for
  SPY, SH, BIL.
- **Bear indicator:** `r24 = px_m[SPY].pct_change(24)` on calendar
  month-end closes (`resample("ME").last()` on the
  `dropna(how="all")`-filtered SPY/BIL panel) — the 24-month cumulative SPY
  return. `bear = r24 < 0` (strict).
- **Volatility:** `vol126 = SPY.pct_change().rolling(126).std() × √252`
  (126-trading-day realized vol, annualized), sampled at calendar
  month-ends; `vol_median = vol126_m.rolling(60).median()` — the trailing
  5-year monthly median. `high_vol = vol > median` (strict); if either is
  NaN → `high_vol = False`.
- **Label alignment (2026-10-12 fix):** signal month-ends are trading-day
  labels; `r24`/`vol126_m`/`vol_median` are calendar-month labeled. Each
  lookup rolls the trading-day stamp to the calendar month-end
  (`me + MonthEnd(0)`) before `.loc`. Previously the raw stamp raised
  `KeyError` → `continue` → **36.4% of months spuriously at 0% invested**;
  after the fix 7.8% of months are at zero, all warmup/NaN.
- `run()` strips via `strip_until_all_tickers_valid` before
  `run_daily_direct`.

## 4. Signal computation (per signal date T)

Signal month-ends are the actual last trading day of each calendar month,
restricted to `month_ends >= px_m.index[24]` (25 monthly closes of
history). For each T (rolled to its calendar month-end label for lookups):

**Step 1 — bear state.** `bear = (24m cumulative SPY return to T) < 0`.
NaN → skip the month (zero weights).

**Step 2 — vol state.** `high_vol = vol126(T) > vol_median(T)`; NaN on
either side → False.

**Step 3 — position.**

| State | Weights |
|---|---|
| not bear | 100% SPY |
| bear, low vol | 50% SPY / 50% BIL (de-risk) |
| bear, high vol | 50% SH / 50% BIL (invert) |

The bear+high-vol leg is **50% SH + 50% BIL = net −50% SPY exposure**
(the docstring's old "150% BIL" typo was corrected 2026-10-12). No
leverage beyond the −1× SH instrument itself; gross exposure is always
100%.

## 5. Portfolio construction (per signal date T)

- One of the three rows in §4, summing to 1.0 by construction (rows are
  built as `pd.Series(0.0)` with explicit assignments; no assertion, but
  the three branches are exhaustive and sum to 1.0).
- Warmup/skipped months (NaN bear, KeyError) get a zero row → 0% invested.
- No additional cash buffer or volatility scaling of the position size —
  the paper's continuous dynamic weight is discretized into the three
  states (labeled adaptation).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Bear indicator | Strict `< 0`; exactly 0.0 → not bear |
| High-vol | Strict `vol > median`; equality → low vol; NaN either side → low vol |
| Lookup miss | `KeyError` → skip month (zero weights), never imputed |
| NaN bear | Skip month |
| Month label | Trading-day signal stamp rolled to calendar month-end for scalar lookups |

## 7. Volatility state and the short leg (detail)

- The 126-day vol uses **daily** SPY returns (known through month-end T —
  no lookahead); the 5-year median uses **monthly-sampled** vol (60
  monthly observations, `min_periods=60` default → NaN until 5 years of
  vol exist, during which `high_vol` is always False and bear months get
  the 50/50 de-risk rather than the invert).
- SH (−1× SPY) is a **daily-reset** inverse ETF: 50% SH held across a month
  does not deliver exactly −50% of SPY's monthly return (compounding drag
  in volatile months). The backtest uses SH's actual total-return closes,
  so this is handled correctly — but a builder must use the SH instrument,
  not a synthetic −0.5× SPY short.
- The adaptation is asymmetric by construction: fast to defend (bear
  trigger), slow to re-risk (needs the 24m return to turn non-negative) —
  the documented 2020 V-recovery cost.

## 8. Warmup, validity, and start of track record

- **Warmup:** 25 monthly closes for the 24m indicator
  (`month_ends >= px_m.index[24]`); 126 trading days for vol; 60 months
  before the vol median is valid (non-binding — NaN → low vol).
- Track record starts **2009-06-30** in the reference data: the strip
  binds on BIL's inception (2007-05-30; SH starts 2006-06), + 25 monthly
  closes = Jun 2009.
- **Panel contract (Oct 18, 2026):** DEFAULT — trim to the common valid
  period. The runner's pre-trim binds on BIL's inception (May 2007), which
  is exactly the binding date of the strategy's own strip; the 24-month
  bear indicator at the first live signal (Jun 2009) needs SPY closes back
  to Jun 2007 — all present post-trim — and the 126d vol needs only ~6
  months. No warmup history the indicator needs is destroyed (bucket (a)
  in `pretrim_analysis.md`). The 5-year vol median's warmup is
  self-contained (NaN → treated as low vol) and unaffected by the trim
  date.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, on the last trading day of each
  calendar month. The full three-state position is re-applied every month.
- **Signal → execution:** Convention A — `run_daily_direct` returns B_d[t] =
  weights decided at close t; the runner's `B.shift(1)` applies the one-day
  execution lag (T+1). (The Oct-12 C2/C3 workstream removed the inner
  `.shift(1)` that had double-lagged signals to t+2.)
- **Between signals:** month-end weights forward-filled onto each trading
  day. No intra-month trading.
- **Daily returns accounting:** r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1).

## 10. Worked example

Suppose at month-end T: SPY's 24m cumulative return is −12% (< 0 → bear);
126d vol is 28% vs its 5-year median of 18% (28 > 18 → high vol) →
**50% SH / 50% BIL** next month (net −50% equity exposure). If instead
126d vol were 14% (< 18% median) → **50% SPY / 50% BIL**. If the 24m
return were +5% → **100% SPY** regardless of vol. Each state takes effect
on the next trading day and is held all month.

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv` — Oct 17, 2026 full-library run
(runner path, T+1 execution, window 2009-06-30 → 2026-10-16):

- `dm_bear_dynamic`: **14.00% CAGR / 0.87 Sharpe / −33.72% MaxDD**

Docstring validation (standalone, shifted/runner convention,
2002-01-31→2026-10-09): 8.70%/0.54/−42.23% — a much earlier window (the
standalone path predates the strip binding; the runner path starts at
2009-06-30 after BIL-inception strip + 24m warmup). Note the CSV MaxDD
(−33.72%) coincides with the SPY benchmark's MaxDD to 4 decimals — the
bear+high-vol invert leg did not keep the strategy out of the COVID crash
drawdown on this window; reported as-measured.

## 12. Known deviations from the paper / write-up

1. **Cross-sectional → single-asset:** the paper's WML bear/variance
   interaction is adapted to SPY timing with three discrete states (not a
   replication).
2. **Discretized sizing:** the paper's continuous dynamic weight becomes
   100% / 50-50 / −50% states (labeled).
3. **BAA-free vol proxy:** n/a — vol is SPY realized vol, as in the paper.
4. **Execution timing:** T+1 (library convention).

## 13. Pseudocode

```
INPUT: daily adjusted closes P for SPY, SH, BIL
px    = P[[SPY, BIL]].dropna(how="all")
px_m  = calendar month-end closes of px
r24   = px_m[SPY].pct_change(24)                       # 24m cumulative SPY return
vol   = SPY.pct_change().rolling(126).std()*sqrt(252)  # 126d ann. vol
vol_m = calendar month-end samples of vol
med   = vol_m.rolling(60).median()                     # 5yr trailing median
M = actual last trading day of each calendar month, restricted to ≥ px_m.index[24]
for each signal date T in M (chronological):
    Lc = T + MonthEnd(0)                               # calendar label for lookups
    try: bear = r24.loc[Lc] < 0; v = vol_m.loc[Lc]; m = med.loc[Lc]
    except KeyError:  emit zero weights; continue
    if isna(bear):  emit zero weights; continue
    high_vol = (v > m) if both non-NaN else False
    if not bear:             emit 100% SPY
    elif not high_vol:       emit 50% SPY / 50% BIL
    else:                    emit 50% SH / 50% BIL      # net −50% SPY
# Daily expansion (Convention A):
B_d = month-end rows forward-filled onto trading days (leading zeros trimmed)
each month's state takes effect from the next trading day (runner B.shift(1))
portfolio daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```
