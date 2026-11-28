# Implementation Spec — Piard Annual Seasonality

**File:** `strategy_piardseasonality.py` (class `PiardSeasonality`)
**Source:** Fred Piard's country seasonality research ("Investing for a
Lifetime", Wiley), as implemented by AllocateSmartly, "Piard's Annual
Seasonality" (https://allocatesmartly.com/piards-annual-seasonality/) —
two of Piard's country-specific "Sell in May"-style rules, 50% of the
portfolio in each sleeve.
**Replication status:** verified replication (rules fully specified).
**Spec scope:** the single registry mode `piardseasonality_standard`.

## 1. Modes

| Mode | Rule |
|---|---|
| `piardseasonality_standard` | Pure-calendar two-sleeve seasonality; month-end signal applies to the following calendar month |

Per-mode parameter table (from `PIARDSEASONALITY_MODE_REGISTRY`):

| Mode | `tickers` | `sleeve1` | `sleeve2` |
|---|---|---|---|
| `piardseasonality_standard` | `{sleeve1_a: EWS, sleeve1_b: EWZ, sleeve2: EWG, cash: BIL}` | `[EWS, EWZ]` (Nov–Apr 25%/25%, else cash) | `[EWG]` (Oct–Dec & Mar–Apr 50%, else cash) |
| `piardseasonality_standard_ext` | `{sleeve1_a: EWS, sleeve1_b: EWZ, sleeve2: EWG, cash: TBILL}` | `[EWS, EWZ]` (Nov–Apr 25%/25%, else cash) | `[EWG]` (Oct–Dec & Mar–Apr 50%, else cash) |

## 2. Universe (exact tickers and roles)

| Role | Ticker | Notes |
|---|---|---|
| `sleeve1_a` | EWS | Singapore; required |
| `sleeve1_b` | EWZ | Brazil; **optional** (A2 fallback if absent) |
| `sleeve2` | EWG | Germany; required |
| `cash` | BIL | cash; required |

`_universe()` raises `ValueError` if a required ticker is missing; EWZ
is optional — if absent, sleeve 1 holds 50% EWS during its active
months (A2 pre-1988 fallback; moot with real ETF data since EWS starts
1996, EWZ 2000 — the backtest starts when all tickers are valid).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for EWS, EWZ, EWG, BIL (Yahoo).
- **Signal calendar:** last trading day of each calendar month (actual
  last observed row per month via `trading_calendar.month_end_rows` —
  not `resample("ME")`).
- **Pure-calendar strategy:** no price-momentum warmup beyond common
  data validity.

## 4. Signal computation

`_weights_for_held_month(held_month, has_ewz, tickers)` — target
weights **active DURING calendar month** `held_month` (1–12). The row
written at month-end M uses `held_month = (M.month % 12) + 1`, i.e. the
signal at month-end M applies to month M+1:

| Held months | Weights |
|---|---|
| Nov, Dec (11, 12) | 25% EWS + 25% EWZ + 50% EWG |
| Jan, Feb (1, 2) | 25% EWS + 25% EWZ + 50% BIL |
| Mar, Apr (3, 4) | 25% EWS + 25% EWZ + 50% EWG |
| May–Sep (5–9) | 100% BIL (cash) |
| Oct (10) | 50% EWG + 50% BIL |

Sleeve view: sleeve 1 (50% of portfolio) holds 25% EWS + 25% EWZ Nov–Apr
and sits in cash May–Oct; sleeve 2 (50%) holds 50% EWG Oct–Dec and
Mar–Apr, cash Jan–Feb and May–Sep.

Every monthly row must sum to 1.0 (hard `RuntimeError` at atol 1e-10
otherwise).

## 5. Portfolio construction

- Daily mapping: `B_d = monthly_weights.reindex(combined).ffill()
  .shift(1).reindex(px.index)` — note the **internal `.shift(1)`** (see
  §9).
- `run()` calls `run_daily_direct(S)` directly (no pre-strip in
  `run`); `run_daily_direct` applies `strip_until_all_tickers_valid`
  itself and restricts the panel to the common-valid period.
- Daily active rows must sum to 1.0 (atol 1e-10, hard error).

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Calendar only | No price comparisons; no ties possible |
| EWZ absent | Sleeve 1 → 50% EWS in active months (A2) |

## 7. Not applicable

No momentum, no regime gate — pure calendar.

## 8. Warmup, validity, and start of track record

- Class-level warmup: `min_history_months = 0` — pure-calendar: no
  price-history warmup beyond the common-validity trim.
- Track record starts at the first common-valid date
  (`strip_until_all_tickers_valid`); no weights are emitted before the
  first common-valid month-end.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at the last trading day's close.
- **Signal → execution:** `run_daily_direct` applies an **internal
  `.shift(1)`** on the daily index after ffill — the month-end M row
  (weights for held month M+1) takes effect on the next trading day.
  The runner then applies its own `B.shift(1)` on top, so under the
  runner the position is effectively T+2 — **one trading day later
  than Convention A (T+1)**, which the Oct-13 cleanup established for
  peer strategies by removing their internal shifts. This file kept its
  internal shift; the docstring's "month-end signals apply to the
  following calendar month via the library's ffill+shift(1) daily
  mapping" describes the T+1 mapping, not the T+2 the runner produces.
  Flagged as a deviation from Convention A (follow the code: internal
  shift present). `main()` mirrors the runner with `res.B.shift(1)`.

## 10. Worked example

Row at month-end Oct 2024 (held_month = 11 = Nov): 25% EWS + 25% EWZ +
50% EWG. After ffill+internal shift, these weights are effective from
the first trading day of November 2024 (second trading day under the
runner's additional shift) and held through November.

## 11. Reference results (for validation, not for fitting)

Not recorded in docstring — re-run before quoting. (`main()` prints a
schedule audit for 2024 plus CAGR/Sharpe/MaxDD/Vol; DRAWDOWN ANATOMY is
marked "needs review — populate from a validation run".)

## 12. Known deviations from the source

1. **Execution:** Piard tested entering at the open of the first
   trading day; AllocateSmartly expects no material difference, so this
   implementation uses the month-end close (last trading day),
   consistent with the rest of the library (A1).
2. **EWZ fallback (A2):** pre-1988, the rule sends the whole 50%
   EWS/EWZ sleeve to EWS when EWZ is absent — implemented but moot
   with real ETF data.

## 13. Pseudocode

```
INPUT: daily adjusted closes for EWS, EWZ, EWG, BIL
Tm = last trading day of each calendar month
for each month-end M in Tm:
    held = (M.month % 12) + 1
    B[M] = _weights_for_held_month(held, has_ewz)   # §4 table; sums to 1.0
strip panel to first common-valid date
B_d = B reindexed to daily, ffill'd, then .shift(1)  # internal T+1
runner: rets = (B.shift(1) * (X-1)).sum(axis=1)       # +1 day -> T+2
```

## 14. Panel contract

The strategy does **not** override `Algo.prepare_panel` — the runner's
default (trim to the common valid period, `dropna(how="any")`) applies.
Month-end rows are computed on the passed (trimmed) panel; with no
price warmup needed, the trim only sets the track-record start.

## 15. Notes for builders

- `DATA_SOURCES`: yahoo `[BIL, EWG, EWS, EWZ]`; no parquet/csv.
- `PRICE_TYPE = "absolute"`. `from_registry(mode)` takes no
  ticker/universe kwargs (universe fixed by the registry).
- `main()` includes a schedule-audit block (2024 held-month weights,
  May–Sep BIL check) useful for verifying the calendar mapping.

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
| `piardseasonality_standard_ext` | 2000-08-01->2026-11-23 | 9.31% / 0.7685 / -28.23% | +0.05pp | Throttle 0.5 inherited; decomposition reproduces runner curve to 0.0 max|diff|. |
