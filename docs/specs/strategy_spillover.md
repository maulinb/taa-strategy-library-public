# Implementation Spec — Equity→Bond Momentum Spillover (Gebhardt–Hvidkjaer–Swaminathan)

**File:** `strategy_spillover.py` (class `Spillover`)
**Source:** Gebhardt, Hvidkjaer & Swaminathan (2005), "Stock and Bond Market
Interaction: Does Momentum Spill Over?", *Journal of Financial Economics* —
an ETF adaptation (labeled reconstruction). Dor et al. (2021) "EMC" (Equity
Momentum in Credit) is the later productization cited in the docstring.
**Replication status:** labeled reconstruction — the paper is a cross-market
SIGNAL paper, not a packaged backtested strategy, so there is no published
strategy CAGR/Sharpe to replicate. Validation: "not yet validated vs paper
figures".
**Spec scope:** the single mode `spillover_credit`.

## 1. Modes

| Mode | Signal | Risk-on sleeve | Risk-off sleeve |
|---|---|---|---|
| `spillover_credit` | SPY trailing 6-month total return | 60% HYG / 40% LQD | 100% IEF |

All parameters live in `SPILLOVER_MODE_REGISTRY["spillover_credit"]`:
`lookback_months = 6`, `credit_weights = {credit_hy: 0.60, credit_ig: 0.40}`,
`defensive = {bond: 1.00}`. There are no parameter variations.

## 2. Universe (exact tickers and roles)

| Role (per-algorithm) | Ticker |
|---|---|
| `signal` | SPY (drives the gate; also its price must be present) |
| `credit_hy` | HYG (60% when risk-on) |
| `credit_ig` | LQD (40% when risk-on) |
| `bond` | IEF (100% when defensive) |

The investable set is the sorted union {HYG, IEF, LQD, SPY}; all four must be
present in the panel (`compute_valid_start_date` raises `ValueError` if any
is missing). There is no cash leg: the active weight always sums to 1.0
between the two sleeves.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (Yahoo `auto_adjust=True`).
  `DATA_SOURCES["yahoo"] = ["HYG", "IEF", "LQD", "SPY"]`; no FRED/parquet/CSV.
- **Signal calendar:** month-end closes via `groupby(index.to_period("M")).tail(1)`
  — actual last trading day of each calendar month, NOT `resample("ME")`.
- **Signal:** SPY's 6-month total return at month-end T:
  `mom(T) = SPY(T) / SPY(T−6m) − 1` (`pct_change(6)` on month-ends).
- **Gate (strict):** `mom > 0` → credit sleeve; `mom ≤ 0` OR `mom` NaN → IEF
  (A3: zero/negative signal → defensive; binary gate, no neutral). NaN during
  warmup emits zero weights (never zero-fills).
- **Execution:** Convention A — `B_d[t]` = decision at month-end close t; the
  runner applies the one-day execution lag via `B.shift(1)` (next trading day).

## 4. Signal computation (per month-end T)

```
mom = pct_change(6) of SPY on month-end closes
if isna(mom):   emit zeros (warmup)
elif mom > 0:   w[HYG] = 0.60, w[LQD] = 0.40
else:           w[IEF] = 1.00
```

Monthly weights are forward-filled onto the daily index: the month-end T
target is held constant each trading day until the next signal. Weight-sum
invariant: any non-zero monthly row must sum to 1.0 within 1e-10, and any
non-zero daily row within 1e-10, else `RuntimeError`.

## 5. Warmup and panel contract

- `min_history_months = lookback_months + 1 = 7` (class-level; i.e. 6-month
  lookback + 1 base observation).
- `compute_valid_start_date` requires ≥7 valid month-ends for EACH of the four
  assets and returns the max of their 7th valid dates — the runner trims the
  daily panel to start there. Note this is the month-end T at which the first
  6-month momentum is computable; weights at T apply from T+1.
- **Panel contract:** the strategy does NOT override `Algo.prepare_panel`; it
  uses the runner's default panel (pre-trimmed to the common valid period via
  `strip_until_all_tickers_valid`, called in `run()`). The 6-month momentum
  only needs the trimmed panel to extend 6 months back — which the runner's
  own trim provides by construction (the start date IS the 7th valid
  month-end). Pre-trim is benign here.

## 6. Reference results (for validation, not for fitting)

Not recorded in the docstring — re-run before quoting. The docstring states
explicitly "not yet validated vs paper figures" and that the ETF rotation
(HYG/LQD vs IEF) is the authors' own construction, not the paper's.

## 7. Known deviations / assumptions (labeled A1–A3 in docstring)

1. **A1:** The 6-month formation window is OUR choice (the paper tests several
   windows; 6m is its headline formation).
2. **A2:** The HYG/LQD vs IEF rotation is OUR ETF construction; the paper's
   effect is on individual corporate bonds, strongest in high-yield.
3. **A3:** Zero/negative signal → defensive (IEF). Binary gate, no neutral.
4. **DRAWDOWN ANATOMY** in the docstring describes a generic 2021–2022
   regime-misidentification episode (inferred type-level); no strategy-specific
   measured episode.

## 8. Pseudocode

```
INPUT: daily adjusted closes for [SPY, HYG, LQD, IEF]
M = last trading day of each calendar month
mom(T) = SPY month-end(T) / SPY month-end(T-6) - 1
for each month-end T:
    if mom(T) is NaN:  emit zero weights; continue
    w = {HYG: 0.6, LQD: 0.4} if mom(T) > 0 else {IEF: 1.0}
    emit w for T
# daily: forward-fill each month's weights; month-end T weights held from T+1
# (runner applies the one-day lag via B.shift(1))
```
