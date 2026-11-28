# Implementation Spec — Guppy Multiple Moving Average (GMMA)

**File:** `strategy_ma_guppy.py` (class `GuppyGMMA`)
**Source:** Daryl Guppy, "Trend Trading" (1998) — the GMMA charting
framework: 6 short-term EMAs ("traders": 3, 5, 8, 10, 12, 15) and 6
long-term EMAs ("investors": 30, 35, 40, 45, 50, 60). All EMAs are
causal here via pandas `ewm(span=..., adjust=False)`.
**Replication status:** LABELED RECONSTRUCTION — do-not-attribute.
Guppy published a chart-reading framework, not a coded rule set or a
backtest; there are no published performance figures to validate
against. The three modes are our operationalizations of his described
concepts (full trader/investor agreement, band separation as a
trend-strength meter, compression-then-breakout entries).

## 1. Modes

| Mode | Rule | Equity weight |
|---|---|---|
| `gmma_trend` | Classic Guppy: ALL 6 short EMAs above ALL 6 long EMAs (i.e. all 36 short-vs-long pairs agree) | 1.0 if agree else 0.0 |
| `gmma_grad` | Graduated: w = (# of 36 short-vs-long pairs with short > long) / 36 — the "trend compression meter" | continuous [0, 1] |
| `gmma_grad_ext` | Graduated: same 36-pair meter; remainder in the DTB3-accrued TBILL series (§10) | continuous [0, 1] |
| `gmma_compression` | Squeeze-breakout: ENTER when short-group compression < trailing 63-day 20th percentile AND close > max(short); EXIT when any short EMA < any long EMA (min(short) < max(long)). Stateful, starts flat. | 1.0 / 0.0 |

Comparisons are strict `>` (ties bearish). Note `gmma_trend` is exactly
`gmma_grad == 1.0` made binary.

## 2. Universe (exact tickers and roles)

Every mode uses the identical roles dict:

- `equity`: `SPY`
- `cash`: `BIL`

`MODE_REGISTRY` = `GUPPY_MODE_REGISTRY`; each entry carries
`{"tickers": {"equity": "SPY", "cash": "BIL"}, "label", "citation"}`.
B[equity] = w, B[cash] = 1 − w; row sums enforced to 1.0 within
1e-10 (`RuntimeError` otherwise).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (standalone reads
  `data/taa_prices.csv`; runner passes its panel). `_compute_weights`
  takes `[equity, cash]`, drops all-NaN rows (calendar-day cache →
  **trading-day panel**), requires ≥ `WARMUP_DAYS + 2` = 65 rows.
- **EMA panels (causal):** 12 EMAs via `ewm(span=n, adjust=False)` —
  shorts at spans (3, 5, 8, 10, 12, 15), longs at (30, 35, 40, 45, 50,
  60).
- **Warmup:** the first `WARMUP_DAYS = 63` rows are forced invalid;
  weights start at the first valid signal (covers the longest span,
  60, plus the compression-quantile lookback).
- **Compression metric:** compression = (max(short) − min(short)) /
  min(short); threshold = rolling 63-day 20th percentile of
  compression (`COMPRESSION_QUANTILE = 0.2`). "Compressed" when
  compression < threshold. The compression mode's validity additionally
  requires the threshold to be non-NaN.
- **Same-day conflict:** if enter and exit fire on the same day, EXIT
  wins (defensive priority) — code sets `pos[enter_sig] = 1.0` first,
  then `pos[exit_sig] = 0.0`, then ffill (starts flat, init 0).
- **Signal → execution:** `B[t]` = position decided at close t; the
  runner's `(B.shift(1) × (X − 1))` executes from the next trading day
  (Convention A). The old internal `w.shift(1)` was removed Oct 2026 —
  B[t] carries NO internal shift.

## 4. Rebalance schedule

Daily signal evaluation; positions flip only when the rule fires
(the graduated mode rebalances smoothly every day as the 36-pair
fraction changes).

## 5. Costs

No transaction-cost model in the code. Results are gross of costs.

## 6. Panel contract

DEFAULT — the strategy does **not** override `Algo.prepare_panel`, so
the runner trims to the common valid period (`dropna(how="any")`)
before `run()`. EMAs are computed on the trimmed panel and the track
record is trimmed internally at the first valid signal. Pre-trim
history (SPY before BIL's 2007-05-30 inception) is not used — a 63-day
warmup, so no override is needed.

## 7. Reference results (for validation, not for fitting)

Standalone `__main__` validation runs (B shifted one day = Convention
A), written to `data/ma_guppy_validation_20261012.csv`. ⚠️ The file's
SOURCE section documents a data incident: after the validation run,
`data/taa_prices.csv` was overwritten by another process
(truncated/rewritten mid-session). The figures below are from the
pre-incident run — **re-run before quoting**:

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `gmma_trend` | 2007-08-29 → 2026-10-12 | 5.14% | 0.53 | −21.26% |
| `gmma_grad` | 2007-08-29 → 2026-10-12 | 8.06% | 0.74 | −19.01% |
| `gmma_compression` | 2007-08-29 → 2026-10-12 | 2.53% | 0.33 | −24.57% |

SPY buy-hold over the same window (in-file): 11.15% / 0.57 / −55.19%.
Per-episode peak/trough/recovery dates are marked NEEDS REVIEW
in-file (same cache incident); only depths are firm. Lesson (depths
only): graduation shallows the worst episode vs the binary rule
(−19.01% vs −21.26%); compression's stop-start entries deepen it
(−24.57%) despite spending the most time in cash.

## 8. Known deviations from Guppy

1. **Mechanical rules are ours** — Guppy's GMMA is a visual
   chart-reading framework; the binary agreement rule, the 36-pair
   meter, and the squeeze-breakout (trailing-quantile detector +
   breakout trigger + stateful position) are original
   operationalizations.
2. **Exit rule for compression** ("any short < any long") is our
   mechanical definition of the trader/investor agreement breaking.
3. Execution is next-trading-day (Convention A); ties bearish.

## 9. Pseudocode

```
INPUT: daily adjusted-close panel P (common-period trimmed), cols SPY, BIL
px = P[[SPY, BIL]] with all-NaN rows dropped          # trading-day panel
shorts = 6 EMAs (spans 3,5,8,10,12,15); longs = 6 EMAs (30,35,40,45,50,60), ewm adjust=False
valid = rows after the first 63
per mode:
  gmma_trend: w = (min(shorts) > max(longs))          where valid
  gmma_grad:  w = sum over 36 pairs of (short_i > long_j) / 36   where valid
  gmma_compression:
      comp = (max(shorts)-min(shorts))/min(shorts)
      thr  = rolling_63(comp).quantile(0.2); valid_c = valid & thr.notna()
      enter = (comp < thr) & (close > max(shorts)) & valid_c
      exit  = (min(shorts) < max(longs)) & valid_c
      pos = 1.0 on enter, 0.0 on exit (exit wins ties), ffilled (init 0), masked to valid_c
B[SPY] = w (from first valid day); B[BIL] = 1 - w
assert row sums == 1.0 (1e-10)
# Runner applies B.shift(1) for next-day execution.
```

## 10. Low-drawdown `_ext` mode (Nov 25, 2026, batch D1)

Same 36-pair graduated meter; only the remainder changes from BIL
to TBILL, the synthetic DTB3-accrued T-bill series (FRED DTB3,
monthly rate accrued at the prior month-end rate, spread
geometrically over the month's trading days — the `strategy_ivy.py`
pattern; DTB3 in `data/fred_cache.csv` covers 1954-01-04→2026-11-06).
TBILL earns 1.52%/yr vs BIL 1.41%/yr over 2007-05-30→2026-11-23
(gross). The runner's panel never contains TBILL; `run_daily_direct`
and `_load_prices` (standalone `main()` path) inject it, and
`_compute_signal` dispatches on the base mode name
(`self.mode.removesuffix("_ext")`).

| Mode | Remainder | Full window (total-return leg) | Overlap window 2007-08-27→2026-11-23 |
|---|---|---|---|
| `gmma_grad_ext` | TBILL | 7.23% / 0.67 / −33.86% / −31.83%, 1993-04-28→2026-11-23 | 7.83% / −20.25% / −18.48% vs original 7.76% / −20.15% / −18.35% (+0.07pp) |

Figures are CAGR / Sharpe / MaxDD-daily / MaxDD-monthly from the
FILE_FILTER trial grading output (55 ran, 0 omitted). The deeper
full-window MaxDD (−33.86% vs the original's −20.15%) is a genuine
long-window drawdown (the extended window includes the 2000–02 bear),
not a cash effect: on the shared window the `_ext` reproduces the
original to +0.07pp. Graded start 1993-04-28 (63d warmup from the
1993-01-29 panel start), two days after the build list's 1993-04-26.
