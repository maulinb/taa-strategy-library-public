# Implementation Spec — VIX Term-Structure Equity Timing

**File:** `strategy_vixterm.py` (class `VIXTerm`)
**Source:** PRACTITIONER SYNTHESIS — do NOT attribute to a published
paper. Motivation: the widely-replicated practitioner finding that equity
months starting in VIX-term backwardation have a left-skewed return
distribution (Johnson-type analysis). CBOE VIX3M index methodology:
https://www.cboe.com.
**Replication status:** LABELED SYNTHESIS (original construction). All
rules are the builder's choices; there are no published figures to
validate against.
**Spec scope:** the `VIXTerm` implementation and its 4 registry modes.

## 1. Modes

| Mode | Rule (`"rule"`) | Defensive state | Risk-on state |
|---|---|---|---|
| `vixterm_binary` | `binary` | slope < 0 → 100% BIL | else 100% SPY |
| `vixterm_zscore` | `zscore` | 252d slope z < −1 → 100% BIL | else 100% SPY |
| `vixterm_gradual` | `gradual` | — (continuous) | SPY weight = 252d percentile of slope, rest BIL |
| `vixterm_longvol` | `longvol` | slope < 0 → 100% VIXM (RISKY — see §5) | else 100% SPY |

All four modes share the same universe, signal calendar, and execution;
they differ only in how the term-slope signal maps to weights.

## 2. Universe (exact tickers and roles)

Per-algorithm ticker roles (shared `_TICKERS` dict, referenced by every
registry entry):

| Role | Ticker | Purpose |
|---|---|---|
| `equity` | `SPY` | risk-on asset |
| `cash` | `BIL` | defensive asset |
| `longvol` | `VIXM` | long-volatility sleeve (longvol mode only) |
| `spot` | `^VIX` | VIX spot index — front point of the term slope (signal only) |
| `mid` | `VIX3M` | CBOE 3-month VIX — back point of the term slope (signal only) |

B/X columns in the result: `sorted({SPY, BIL, VIXM})` =
`["BIL", "SPY", "VIXM"]` (all three investable tickers are always
columns, even in modes that never use one). `run()` falls back to
`_load_prices()` when the `VIX`/`VIX3M` columns are absent from the
panel (the runner case); `_load_prices()` raises `ValueError` only if
`taa_prices.csv` lacks SPY/BIL. There is no general missing-column
check — a supplied panel that has `VIX`/`VIX3M` but lacks other columns
raises `KeyError` from pandas indexing, not `ValueError`. There is no
`required_tickers()` method, so discovery uses `DATA_SOURCES`
(yahoo: `BIL, SPY, VIXM, ^VIX`).

## 3. Data inputs and point-in-time timing

- **Term slope:** `slope(t) = VIX3M(t) − VIX(t)`, computed on daily closes.
  Backwardation ⟺ `slope < 0`.
- **VIX3M:** `data/vix3m_cache.csv` (built by `data/pull_vix3m_cache.py`,
  registered in `data/ensure_cache.py`; history 2006-07-17 → present).
- **^VIX spot:** `data/vix_cache.csv` (1990 → present).
- **VIXM:** `data/vixterm_cache.csv` (from 2011-01-04; ETN prices are
  total-return, reverse splits corrected via auto_adjust in the builder).
- **SPY/BIL:** `taa_prices.csv`.
- **Signal calendar:** the LAST VALID observation of each calendar month
  (the panel can carry NaN weekend/holiday rows, so a literal `tail(1)`
  is not used; implementation drops NaN first, then takes the last row
  per calendar month, de-duplicated).
- **Point-in-time:** the z-score and percentile are computed on the DAILY
  slope series through day t (252-trading-day rolling window); month-end
  snapshots are taken afterwards. The z-score uses `ddof=1` sample std.
- **Self-loading fallback (code comment #26):** the runner strips `VIX3M`
  as a junk ticker (`_NON_TICKERS`), so it is absent from the supplied
  panel. `_compute_monthly_signals` detects the missing `spot`/`mid`
  columns and falls back to `_load_prices()`, which builds the full panel
  from the four caches above. In practice the library path is always the
  self-loaded path. `_load_prices` inner-joins SPY/BIL with ^VIX and
  VIX3M (rows missing any are dropped), then left-joins VIXM.

## 4. Signal computation (per month-end signal date T)

`slope(T)` = VIX3M month-end close − VIX month-end close (last valid
obs of the month).

- `z(T)` = (slope − mean(slope, trailing 252 trading days)) /
  std(slope, trailing 252 trading days, ddof=1), snapshotted at T.
  Requires a full 252-day window (`min_periods=252`).
- `pct(T)` = trailing-252-day percentile rank of the current slope =
  rank of the last value within the window, `/252`, snapshotted at T
  (so `pct ∈ [1/252, 1.0]`; implemented via
  `rolling(252, min_periods=252).apply(lambda w: rank(pct=True).iloc[-1])`).

Rules per mode (evaluated only if `slope(T)` is non-NaN; for
`zscore`/`gradual` additionally only if `z(T)` and `pct(T)` are non-NaN):

- **binary:** `slope < 0` → {BIL: 1.0}; else {SPY: 1.0}.
- **zscore:** `z < −1.0` → {BIL: 1.0}; else {SPY: 1.0}. (More sensitive
  than binary: catches flattening before full inversion.)
- **gradual:** SPY weight = `clip(pct, 0, 1)`; BIL = 1 − that. Steep
  contango ≈ 100% SPY; deep backwardation ≈ 0% SPY.
- **longvol:** `slope < 0` → {VIXM: 1.0}; else {SPY: 1.0}. Skipped (zero
  row) on any date where VIXM has no price history yet — **even when the
  signal would assign SPY** — so the mode's track record starts with the
  VIXM series.

Strict comparisons: `slope < 0` (exactly 0 → SPY); `z < −1.0` (exactly
−1 → SPY).

## 5. Portfolio construction (per month-end T)

- binary/zscore: 100/0 SPY↔BIL by rule.
- gradual: `w_SPY = pct`, `w_BIL = 1 − pct`.
- longvol: 100% VIXM in backwardation, 100% SPY in contango —
  **RISK WARNING (from the docstring):** long volatility in
  backwardation is a contrarian, high-risk position. Backwardation means
  realized vol is elevated NOW; if vol mean-reverts, VIXM bleeds both
  decay (contango roll on the 5m strip) and falling spot. ETN decay means
  long-vol sleeves lose money most of the time they are NOT in a crisis.
  Included as a documented risk trade, not a defensive one.
- Weights sum to 1.0 on every emitted row (each rule writes a complete
  {asset: 1.0} or two-leg row); pre-warmup rows stay 0 and are excluded
  from the run (§8).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| `slope == 0` exactly | Contango branch → SPY |
| `z == −1.0` exactly | Not defensive → SPY |
| Percentile at all-time high | `pct = 1.0` (rank includes current value) |
| VIXM unavailable (longvol) | Whole row skipped, even if the rule would pick SPY |

## 7. No additional gate

No recession gate. The slope / z-score / percentile is the only signal.

## 8. Warmup, validity, and start of track record

- VIX3M history starts 2006-07-17 → binary/longvol first signal
  2006-07-31 (first month-end with a slope).
- zscore/gradual need 252 trading days of slope history → first signals
  mid-2007.
- longvol needs VIXM history (from 2011-01-04) → first signal January
  2011 month-end.
- Rows before warmup completes stay 0 (never NaN); `run_daily_direct`
  trims to the first signal date (`first_sig`), so the daily track
  record starts at the first nonzero monthly row. `min_history_months =
  1` (class-level; the real gating is the NaN logic above).

## 9. Rebalance schedule and execution timing

- **Frequency:** monthly. Signal at month-end T; the monthly weights are
  forward-filled to daily (`monthly.reindex(combined).ffill()`) and held
  constant within the month — no intra-month trading.
- **Signal → execution:** Convention A — B is decision-date, the runner's
  `B.shift(1)` executes from the next trading day (no lookahead). The
  code does NOT pre-shift. `main()` replicates with
  `res.B.shift(1)`.
- `X_d` = daily gross returns (`pct_change + 1`, NaN→1.0) on
  `["BIL", "SPY", "VIXM"]`.
- `main()` writes `data/vixterm_validation.csv` with per-mode
  CAGR/Sharpe/MaxDD/window.

## 10. Worked example

Month-end T: VIX3M = 24.0, VIX = 26.0 → `slope = −2.0` (backwardation).
Trailing-252d slope z = −1.4, percentile = 0.06.

- **binary:** slope < 0 → 100% BIL from the next trading day.
- **zscore:** −1.4 < −1.0 → 100% BIL.
- **gradual:** SPY = 6%, BIL = 94%.
- **longvol:** 100% VIXM (with the §5 risk warning).

## 11. Reference results (for validation, not for fitting)

- Strategy-specific: `data/vixterm_validation.csv` (written by
  `__main__`). The docstring's WHERE TO FIND RESULTS lists the paper-map
  row and full-library CSV as pending at build time; the map CSV edit is
  explicitly deferred.
- No published figures exist (original synthesis); validation is
  end-to-end (no lookahead, weights sum to 1, warmup emits zeros) plus
  the docstring's documented episodes: binary went defensive
  2008-09-30 (after eating September), re-entered SPY 2008-12-31; Aug
  2011's intra-month backwardation was MISSED by the month-end snapshot
  (slope +0.05 on Aug 31); Mar 2020 triggered defensive, re-entered SPY
  at the Apr-30 signal.

## 12. Known deviations from a source / assumptions

There is no paper to deviate from (labeled synthesis). Construction
choices that are OURS: slope = VIX3M − VIX month-end level; z < −1 on a
252-day window; percentile-over-252d scaling; month-end cadence; BIL as
the defensive asset; VIXM as the long-vol sleeve. The longvol mode is a
documented risk trade, not a defensive one.

## 13. Pseudocode

```
INPUT: daily closes SPY, BIL, VIXM; daily ^VIX and VIX3M
       (self-loaded from caches when the panel lacks VIX3M — the runner case)
slope(d) = VIX3M(d) − VIX(d)
z(d)   = (slope − mean(slope, 252d)) / std(slope, 252d, ddof=1)     # daily, min_periods=252
pct(d) = percentile rank of slope(d) within trailing 252d window
for each month-end T (last valid observation of the month):
    if slope(T) is NaN: continue
    if rule in (zscore, gradual) and (z(T) or pct(T)) is NaN: continue
    if rule == longvol and VIXM(T) is NaN: continue
    binary:   W = {BIL:1} if slope(T) < 0 else {SPY:1}
    zscore:   W = {BIL:1} if z(T) < −1 else {SPY:1}
    gradual:  W = {SPY: clip(pct(T),0,1), BIL: 1 − clip(pct(T),0,1)}
    longvol:  W = {VIXM:1} if slope(T) < 0 else {SPY:1}
# B is monthly decision-date; ffill to daily; execution is t+1 via runner's B.shift(1)
portfolio daily return: r(d) = Σ_i B_i(d−1) × (X_i(d) − 1)
```

**CODE QUIRKS (as-is):**
- In the library runner path the strategy always falls back to
  `_load_prices()` because the runner strips `VIX3M` — the passed panel
  `S` is effectively unused there (comment #26 documents this).
- `main()`'s defensive-day counts (`n_def`, `n_lv`) count *monthly*
  rows, not days, despite the "days" label in the print.
- `_load_prices()` joins VIXM with `how="left"` — early rows have NaN
  VIXM, which the longvol rule turns into whole-row skips (§4).
