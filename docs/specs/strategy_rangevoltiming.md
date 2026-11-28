# Implementation Spec — Range-Based Volatility Timing (Lehnert 2023)

**File:** `strategy_rangevoltiming.py` (class `RangeVolTiming`)
**Source:** Lehnert, T., "Range-Based Volatility Timing", Journal of
Portfolio Management, 2023, doi: 10.3905/jpm.2023.1.569.
**Replication status:** rule-replicated (paywalled paper; rules from the
build spec — the paper's exact baseline/median window and clip bounds are
not publicly documented; 21d/252d and [0.25, 1.5] are the spec's concrete
choices).
**Spec scope:** the single registry mode.

## 1. Modes

| Mode | Equity | Cash | rv_window | med_window | Clip |
|---|---|---|---|---|---|
| `rangevol_timing` | SPY | BIL | 21 | 252 | [0.25, 1.50] |

`RANGEVOL_MODE_REGISTRY` has one mode (`MODE_REGISTRY = RANGEVOL_MODE_REGISTRY`).

## 2. Universe (exact tickers and roles)

Per-algorithm ticker roles (single place of definition, `_TICKERS`):

| Role | Ticker |
|---|---|
| equity (timed leg) | SPY |
| cash (remainder / leverage funding leg) | BIL |

`exposure > 1` implies **leverage**: BIL weight = 1 − exposure goes negative
(borrowing at the bill rate). Weights always sum to exactly 1.0 (hard
`RuntimeError` otherwise).

## 3. Data inputs and point-in-time timing

- **OHLC for the range estimator:** `data/sgtrend_etf_ohlc.parquet`
  (SPY daily OHLC, 1993→), loaded via `ensure_cache` — the runner's price
  panel carries closes only, so the range estimator reads this registered
  cache. `_get_spy_ohlc` prefers high/low columns if the SUPPLIED panel
  carries them (MultiIndex `(SPY, High/Low)`, or `SPY_High/SPY_Low`, or
  `High/Low`) with >100 rows; otherwise it falls back to the disk cache.
  In the runner, the disk cache is the normal path.
- **Prices for returns:** the runner's close panel (`SPY`, `BIL`).
- **All inputs are trailing-only** — no lookahead.

## 4. Signal computation

1. Daily Parkinson (1980) sigma from high/low:
   `σ_d = sqrt( (ln(H/L))² / (4·ln 2) )` (decimal, daily).
2. `rv21 = 21-trading-day rolling MEAN of σ_d × √252` (annualized).
3. `med252 = 252-trading-day rolling MEDIAN of rv21`.
4. `exposure = clip(med252 / rv21, 0.25, 1.50)` — inverse scaling against
   the strategy's own year-long norm (relative, not absolute, vol targeting).
5. At each trading-day month-end of the OHLC calendar (`groupby(period
   "M").tail(1)`; a trailing partial month is dropped), record the signal:
   `W[SPY] = exposure`, `W[BIL] = 1 − exposure`. Months before the first
   valid exposure are dropped (**no pre-history emission**).

Behavior checks (from `main()`): 2008Q4 mean exposure 0.39x, 2017 1.22x,
Mar–Apr 2020 0.29x; clip bounds respected everywhere.

## 5. Portfolio construction and execution

- Monthly signal weights are ffill'd to the daily calendar; Convention A —
  the signal known at close t is held from the next trading day (the
  runner's `B.shift(1)`).
- `compute_valid_start_date` = first valid exposure month-end + 1 day;
  the price panel is trimmed to start there before daily execution.

## 6. Warmup and start of track record

- Warmup = `med_window + rv_window − 1` = **272 trading days** of daily
  sigma before the first exposure value; then the first full month-end.
- **Panel contract:** the strategy does NOT override `Algo.prepare_panel` —
  it relies on the runner's default panel handling for the close panel.
  Its OHLC signal input is self-loaded from the registered parquet cache
  regardless of what panel the runner passes (signal warmup is therefore
  immune to runner trimming).
- Reference track record starts **1994-03-01**.

## 7. Rebalance schedule

- **Rebalance frequency:** monthly. The signal at each month-end close is
  held for the next month. No intra-month trading.

## 8. Reference results (for validation, not for fitting)

Measured (1994-03-01 → 2026-10-14):

- `rangevol_timing`: **11.47% CAGR / 0.75 Sharpe / −48.42% MaxDD**.

No published strategy-level figures are available to match (paywalled).
Exposure behaves as designed (§4 checks).

## 9. Known deviations from the source

- [D1] 21d/252d windows and the [0.25, 1.5] clip are the build spec's
  concrete choices; the paper's exact baseline/median window and clip
  bounds are not publicly documented.
- [D2] Remainder is BIL (cash earns the bill rate); exposure > 1 implies
  borrowing at the bill rate (BIL weight negative).
- [D3] OHLC from `data/sgtrend_etf_ohlc.parquet` (SPY, 1993→) because the
  runner's price panel carries closes only.

## 10. Ambiguity flags

1. **OHLC source precedence:** if a caller supplies a panel with high/low
   columns (>100 rows), it overrides the disk cache. Document the source
   when quoting numbers.
2. **Leverage funding:** borrowing is assumed at the bill rate with no
   spread — an idealization; real levered exposure would cost more.

## 11. Pseudocode

```
INPUT: SPY daily H/L (sgtrend_etf_ohlc.parquet), SPY/BIL daily closes
σ_d = sqrt((ln(H/L))^2 / (4 ln 2))           # daily Parkinson sigma
rv21 = mean(σ_d, 21d) * sqrt(252)             # trailing, annualized
med252 = median(rv21, 252d)
exposure_d = clip(med252 / rv21, 0.25, 1.50)  # trailing-only
for each trading-day month-end m (drop trailing partial month):
    w_SPY(m) = exposure_d(m);  w_BIL(m) = 1 - exposure_d(m)
drop months before first valid exposure
B_d = monthly weights ffill'd to daily (effective T+1 via runner shift)
X_d = daily gross returns of SPY, BIL
r(d) = Σ_i B_d,i(d-1) * (X_d,i(d) - 1)
```
