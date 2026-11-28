# Implementation Spec — Optimum3 (labeled reconstruction)

**File:** `strategy_optimum3.py` (class `Optimum3`)
**Source:** AllocateSmartly, "Financial Mentor's Optimum3 Strategy" (Todd Tresidder);
concept reference: Varadi, Kapler & Bee (2012), "The Minimum Correlation Algorithm".
Local PDF not on file; page URL in module docstring.
**Replication status:** LABELED RECONSTRUCTION — do NOT attribute to
Tresidder/FinancialMentor. AllocateSmartly explicitly withholds the exact
rules; every parameter below is our spec (assumptions A1–A5 in the module
docstring).
**Spec scope:** `OPTIMUM3_MODE_REGISTRY` and its single mode. (Note: this
file defines no plain `MODE_REGISTRY` alias — the registry object is named
`OPTIMUM3_MODE_REGISTRY`; see §10.)

## 1. Modes

| Mode | Description |
|---|---|
| `optimum3_reconstruction` | The only mode: dual-momentum screen → top 7 by 126d return (positive only) → hold the 3 with lowest 60d mean correlation vs the screened set, equal-weighted. |

### Per-mode parameter table

| Parameter | `optimum3_reconstruction` |
|---|---|
| `mom_days` | 126 trading days (≈6m) total return |
| `top_n` | 7 (roughly top half of the 15-ETF universe) |
| `select_n` | 3 (min-correlation trio) |
| `corr_days` | 60 trading days (correlation window) |

## 2. Universe (exact tickers and roles)

**Risk universe (15 ETFs, order as declared):**
`SPY, QQQ, VNQ, REM, IEF, TLT, TIP, VGK, EWJ, SCZ, EEM, RWX, BWX, DBC, GLD`

**Roles (per-algorithm, from `OPTIMUM3_MODE_REGISTRY["tickers"]`):**

| Role | Ticker | Meaning |
|---|---|---|
| `fallback` | `BIL` | Cash fallback: 100% when fewer than `select_n` assets pass the dual-momentum screen (assumption A4) |

The universe list is role-less (never merged into `tickers`). Missing-data
handling: a ticker missing from the price panel raises no explicit error;
momentum/correlation rows simply `dropna()`. The Yahoo DATA_SOURCES list
contains the 16 tickers (15 + BIL).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (Yahoo, auto_adjust=True style), via
  the runner's panel. `main()` downloads tickers from 2005-01-01.
- **Signal calendar:** last trading day of each calendar month (grouped by
  `index.to_period("M")`, `.tail(1)`), computed on the full daily panel.
- **Momentum:** `mom = px[universe] / px[universe].shift(126) − 1.0`,
  evaluated at month-end (A1).
- **Correlation:** daily log returns; at each signal date, trailing
  `corr_days`=60 days of log returns for the screened set (A3).
- No lookahead: `mom` and the correlation window are causal through the
  signal date.

## 4. Signal computation (per signal date T)

1. **Dual-momentum screen:** take the 126d-return row at T, drop NaNs
   (warmup), keep strictly positive values (`> 0`). If fewer than
   `select_n`=3 assets pass → **100% BIL** for the month (A4).
2. **Relative screen:** of the positive-momentum assets, take the top
   `top_n`=7 by 126d return (`nlargest(min(top_n, len(positive)))`) (A2).
3. **Min-correlation trio:** on the trailing 60 trading days of daily log
   returns through T, compute the Pearson correlation matrix of the
   screened assets. Each asset's score = its mean correlation vs all
   *other* screened assets (self excluded). Select the 3 lowest scores
   (`nsmallest(3)`). If fewer than 60 days are available → 100% BIL.
4. **Weights:** 1/3 to each of the trio; all other assets 0. Weights sum
   to 1.0 exactly (hard error, tolerance 1e-10, if violated on any
   non-zero row).

## 5. Portfolio construction

- Risk sleeve: equal 1/3 to each of the 3 selected assets.
- Cash fallback: 100% BIL when the screen or the correlation window
  fails.
- The strategy is long-only, fully invested every month (no zero rows
  after warmup).

## 6. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly; full rebalance each month.
- **Signal → execution:** decision-aligned (Convention A): the signal
  computed from month-end T's close becomes effective on the **next
  trading day** (T+1) via the runner's `B.shift(1)`. (NOTE 2026-10-13:
  the file's own internal `.shift(1)` was removed because it double-lagged
  under the runner.)
- Between signals: target weights held constant (forward-filled daily).

## 7. Warmup

- Effective warmup = `mom_days` + `corr_days` = 186 trading days before
  the first signal can have full inputs. No `min_history_months`
  parameter is set; `run_daily_direct` trims the daily track record to
  the first month-end with non-zero weights
  (`(monthly_weights.sum(axis=1) > 1e-12).argmax()`).
- Reference validation window starts 2008 (per docstring; exact start
  date not stated — §10).

## 8. Panel contract

- **No `prepare_panel` override.** The strategy relies on the runner's
  default panel: trim-to-common-valid-period (via `strip_until_all_tickers_valid`
  in `run()`), then computes monthly signals on the trimmed panel.
- Not PIT_MANAGED, not SELF_LOADING. Data comes from the runner's price
  panel (Yahoo tickers per DATA_SOURCES). The contract is active here:
  the 126d/60d windows are trailing, so trimming before signal
  computation does not destroy needed history beyond the 186-day warmup,
  which is absorbed in the trim.

## 9. Reference results (for validation, not for fitting)

Docstring (Oct 13, 2026): **reconstruction 12.52% CAGR / 1.03 Sharpe /
−18.47% MaxDD (window "2008→2026" — exact start date not stated)**
vs Maulin-supplied actuals 15.2% CAGR / 1.24 Sharpe (30-year window):
gap −2.7pp CAGR / −0.21 Sharpe. No public figures exist to match
(AllocateSmartly member-only track record). Full-library numbers live in
`data/final_summary_report.csv`.

## 10. Known deviations / ambiguity flags

1. **Everything parametric is assumed (A1–A5):** 126d momentum lookback,
   top-7 screen, 60d correlation window, BIL fallback, next-month
   application. The source discloses none of these.
2. **Imprecise reference window:** docstring quotes "2008→2026" with no
   exact start date — re-run before quoting.
3. **No `MODE_REGISTRY` alias:** the file defines
   `OPTIMUM3_MODE_REGISTRY` only; code looking for the plain
   `MODE_REGISTRY` name will not find it (unlike sibling files that set
   `MODE_REGISTRY = <X>_MODE_REGISTRY`). The runner must use
   `OPTIMUM3_MODE_REGISTRY` directly. Builder note: add the alias if
   registry discovery expects it.
4. **Warmup fallback branch is silent:** before enough history exists,
   months emit 100% BIL (not zero weights). Note: these rows are NON-zero,
   so the "first non-zero month" trim (item 5) does not remove them — the
   warmup 100%-BIL months pre-date the first-live date but remain in the
   track record.
5. In `run_daily_direct`, monthly weights are computed on the full
   passed panel but the daily record starts at the first non-zero month —
   month-end signals before that are discarded, not forward-filled.

## 11. Pseudocode

```
INPUT: daily adjusted-close panel P for the 15 ETFs + BIL
M = last trading day of each calendar month in P
mom_126[d] = P[d]/P[d-126] - 1 for each universe asset         # A1
for each signal date T in M:
    row = mom_126(T), drop NaN
    positive = {i: mom > 0}
    if len(positive) < 3:  w = 100% BIL; emit; continue        # A4
    screened = top 7 of positive by mom_126 (nlargest)         # A2
    window = trailing 60 trading days of log returns through T
    if len(window) < 60:  w = 100% BIL; emit; continue         # A4
    corr = window[screened].corr()
    score_i = mean(corr_i vs all other screened assets)        # A3
    trio = 3 assets with lowest score (nsmallest)
    w = 1/3 to each of trio; 0 elsewhere
    assert sum(w) == 1.0 (tol 1e-10) on non-zero rows
# Track record starts at first non-zero-weight month-end;
# each signal effective from next trading day (T+1), held all month
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
