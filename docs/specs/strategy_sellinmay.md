# Implementation Spec — Sell in May / Halloween Indicator

**File:** `strategy_sellinmay.py` (class `SellInMay`)
**Source:** Bouman & Jacobsen (2002) Halloween effect (36 of 37 countries);
AllocateSmartly seasonality archive (textbook monthly implementation —
AllocateSmartly's exact member-page variant is gated; this is the textbook
version their description matches).
https://allocatesmartly.com/category/taa-analysis/seasonality/
**Replication status:** needs review (AS member-page variant is gated).
**Spec scope:** the single registry mode `sellinmay_standard`.

## 1. Modes

| Mode | Rule | Parameters |
|---|---|---|
| `sellinmay_standard` | 100% SPY for Nov–Apr; 100% BIL for May–Oct; switches at Oct/Apr month-end closes | equity_months=[11, 12, 1, 2, 3, 4] |
| `sellinmay_standard_ext` | 100% SPY for Nov–Apr; 100% TBILL (DTB3-accrued) for May–Oct; switches at Oct/Apr month-end closes | equity_months=[11, 12, 1, 2, 3, 4] |

Two trades per year. `equity_months` is registry-configurable
(`from_registry` passes `cfg["equity_months"]`).

## 2. Universe (exact tickers and roles)

| Role | Ticker | Notes |
|---|---|---|
| `equity` | `SPY` | held Nov, Dec, Jan, Feb, Mar, Apr (A1 — our assumption) |
| `cash` | `BIL` | held May–Oct (A1) |

`all_assets = [equity, cash]`; `investable = sorted({SPY, BIL})`.
DATA_SOURCES declares yahoo: ["BIL", "SPY"].

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes of SPY and BIL from the runner's panel.
- **Signal calendar:** month-ends = `groupby(to_period("M")).tail(1)` on rows
  with `notna().any(axis=1)` — actual last trading day of each month.
- The signal at month-end M determines the HOLDING month M+1:
  `holding_month = (date + MonthBegin(1)).month`. E.g. the October month-end
  signal applies to November (equity); the April month-end signal applies to
  May (cash). Pure calendar rule — no data warmup beyond price history.

## 4. Signal computation (per month-end T)

For each month-end T:
- `holding_month` = calendar month of the month AFTER T.
- If `holding_month ∈ {11, 12, 1, 2, 3, 4}` → row = 100% SPY.
- Else → row = 100% BIL.
- Hard invariant: row sums to 1.0 within 1e-10, else `RuntimeError`.

## 5. Portfolio construction

`run_daily_direct(prices_daily)`:
- Monthly weights B (signal-date weights, Convention A).
- `start_date` = `compute_valid_start_date`: for each asset, first valid
  date; requires ≥63 daily observations per asset (raises `ValueError`
  otherwise); start = max of the two first-valid dates.
- `B_d` = monthly weights reindexed onto the union of month-ends and daily
  dates, ffilled, reindexed to daily, NaN→0, columns = investable.
- Daily weight-sum check on active rows (1.0 ± 1e-10, `RuntimeError` on
  violation).
- Returns `AlgoResult(X_d, B_d)` with `X_d` = daily gross returns.
- `run(S)` first applies `strip_until_all_tickers_valid`.

## 6. Tie-breaking and comparison-edge summary (normative)

None — the rule is a pure calendar partition with no comparisons or
thresholds. Every month maps to exactly one leg.

## 7. Warmup, validity, and start of track record

- Constructor: `min_history_months=3`.
- Effective warmup: each of SPY/BIL needs ≥63 daily observations;
  start = the later of the two first-valid dates. BIL (2007-05 inception)
  binds: start ≈ 2007-05.
- No signal warmup: the first month-end with both assets valid already
  produces a 100%/0% row (calendar rule needs no history).

## 8. Rebalance schedule and execution timing

- **Rebalanced twice a year** in practice (at the Oct and Apr month-ends;
  the monthly loop rewrites identical weights in between).
- **Execution:** Convention A — B_d[t] is the decision at close t; the
  runner's `B.shift(1)` applies the one-day lag. (Fixed Oct 13 2026: was
  pre-shifted, which the runner then shifted a second day.)

## 9. Panel contract

- The strategy does NOT override `Algo.prepare_panel`; it consumes the
  runner's price panel directly (Yahoo SPY/BIL per DATA_SOURCES).
- `run(S)` applies `strip_until_all_tickers_valid` itself; the runner's
  default trim-to-common-valid-period is consistent. No panel subtlety.

## 10. Reference results (for validation, not for fitting)

**Not recorded in docstring — re-run before quoting.**
(WHERE TO FIND RESULTS points only at `data/paper_algorithm_map.csv` and
`data/final_summary_report.csv`.) The docstring's DRAWDOWN ANATOMY is
explicitly "needs review — populate from a validation run."

## 11. Known deviations and ambiguity flags

1. **Textbook, not AS-exact:** AllocateSmartly's member-page variant is
   gated; this implements the textbook monthly version (status: needs review).
2. **A1/A2 assumptions:** SPY/BIL legs and month-end execution are our spec.
3. **Two trades a year** means transaction costs are negligible; none are
   charged in-code.

## 12. Pseudocode

```
INPUT: daily closes SPY, BIL
for each month-end T:
    holding = month after T
    B(T) = 100% SPY if holding in {11,12,1,2,3,4} else 100% BIL
start = later of (first 63-obs-valid date of SPY, of BIL)
daily: ffill B onto trading days >= start; runner applies B.shift(1)
```

## _ext modes (Nov 25, 2026 — low-drawdown batch D2)

Held BIL cash legs are replaced by the synthetic DTB3-accrued T-bill series
(`TBILL`, built from FRED DTB3 via `load_fred_with_fallback(force_local=True)`,
monthly rate DTB3%/12 spread geometrically across trading days, PIT-fixed;
same construction as `strategy_shu_jump.py`). Signals, thresholds and
allocations are identical to the originals; the only changes are the cash
leg (and, where noted, same-index fund swaps). Originals untouched.
All figures are total-return legs from the trial-2 FILE_FILTER grading run
(end 2026-11-23); overlap is the overlap-window (original's window) CAGR
difference vs the original's throttled runner figure.

| Mode | Window | CAGR / Sharpe / MaxDD-d | Overlap dCAGR | Notes |
|---|---|---|---|---|
| `sellinmay_standard_ext` | 1993-01-29->2026-11-23 | 7.09% / 0.7042 / -27.58% | +0.06pp | Throttle 0.5 inherited; decomposition reproduces runner curve to 0.0 max|diff|. |
