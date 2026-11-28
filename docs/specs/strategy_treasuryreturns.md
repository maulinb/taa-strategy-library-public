# Implementation Spec — Predicting US Treasury Returns (Baltussen/Martens/Penninga)

**File:** `strategy_treasuryreturns.py` (class `TreasuryReturns`)
**Registry constant:** `TREASURYRET_MODE_REGISTRY` (single mode; not named
`MODE_REGISTRY`).
**Source:** Baltussen, Martens & Penninga, "Predicting Bond Returns: 70 Years of
International Evidence"; ETF implementation via BestFolio card
(https://bestfolio.app/strategies/predicting-treasury).
**Replication status:** labeled reconstruction.
**Spec scope:** the single `treasury_4signal` mode. Monthly 4-signal bond-timing
ensemble mapped to a continuous IEF↔BIL allocation.

## 1. Modes

| Mode | zscore_window | trend_months | Mapping |
|---|---|---|---|
| `treasury_4signal` | 120 (months) | 12 (months) | `w_IEF = (avg_signal + 1)/2`, clipped [0,1]; `w_BIL = 1 − w_IEF` |

## 2. Tickers and roles

| Role | Ticker |
|---|---|
| bond_asset | IEF (intermediate Treasuries — the duration leg) |
| cash_asset | BIL (T-bills — "Allocate…" card text was truncated; remainder→BIL is our assumption, A5) |
| equity_asset | SPY (inverted equity-returns signal) |
| commodity_asset | ^SPGSCI (S&P GSCI, inverted commodity-returns signal; from 1998) |

`investable = sorted({IEF, BIL}) = ["BIL", "IEF"]`.
`DATA_SOURCES`: yahoo `["BIL","IEF","SPY","^SPGSCI"]`; fred `["DGS10","DGS3MO"]`;
csv `["data/treasury_inputs.csv"]`.

## 3. Data inputs and signal panel

`load_treasury_inputs(tickers)`: builds a **monthly** signal panel with columns
`spread, ief, spy, gsci`:
- If `data/treasury_inputs.csv` exists → used as-is (cached).
- Else: FRED `DGS10 − DGS3MO` (via `pandas_datareader`, from 1985-01-01),
  month-ended ("last") → `spread`; yfinance download of IEF/SPY/^SPGSCI/BIL from
  1995-01-01, month-ended → `ief, spy, gsci`. Concatenated, sorted, written to the
  CSV cache. **Fresh runs without the cache CSV hit FRED + yfinance at runtime**
  (not via `ensure_cache`) — see §8.

## 4. Signal computation (monthly; all four signals required — no partial-signal months)

1. **Yield proxy:** `z(spread level, 120m)`, clipped [−1, +1].
   (A1: 10Y−3M term-spread level z-scored over 120 months; positive spread →
   positive signal — OUR assumption; the card doesn't specify.)
2. **Bond trend:** binary `+1/−1` = sign of trailing **12m IEF total return**
   (`≥ 0 → +1`; A2 — assumed).
3. **Inverted equity:** `−z(12m SPY total return, 120m)`, clipped [−1, +1] (A3).
4. **Inverted commodity:** `−z(12m ^SPGSCI total return, 120m)`, clipped [−1, +1]
   (A3, A4: ^SPGSCI assumed; the card's 1988 backtest start used stand-ins we do
   not replicate — real data only).
- `avg = mean of the 4`; `w_IEF = ((avg + 1)/2).clip(0, 1)`; `w_BIL = 1 − w_IEF`.
  `sig.dropna()` first — a month with any missing signal emits no weights.

## 5. Execution timing

`run_daily_direct`: monthly weights reindexed onto `monthly_weights.index ∪
daily_index`, forward-filled onto the daily index from `compute_valid_start_date`.
Daily weights checked to sum to exactly 1.0 on active rows (tolerance 1e-10), else
`RuntimeError`. **Convention A** — B holds decision-date weights; runner `B.shift(1)`
applies t+1 execution ("positions applied to the NEXT month (no lookahead)").
`run(S)` strips via `strip_until_all_tickers_valid(S)` first.

## 6. Warmup, validity, panel contract

- `min_history_months = zscore_window + 13 = 133`.
- Effective: the 120m z-score needs 120 months of spread (FRED from 1985) and of
  12m returns — **^SPGSCI (from 1998) binds** → first signal **2007-05-31**.
- `compute_valid_start_date` = later of (first valid signal, all IEF/BIL prices
  valid); raises `ValueError` on missing assets or empty signals.
- **Panel contract:** no `prepare_panel` override → runner default panel, plus
  internal strip-to-all-valid in `run()`.

## 7. Rebalance schedule

Monthly: signals on month-end closes; the continuous IEF/BIL allocation is
recomputed every month and forward-filled daily.

## 8. Reference results (for validation, not for fitting)

- **Ours: 2.95% CAGR / 0.70 Sharpe / −10.14% MaxDD** (2007-05-31 → 2026-10-12;
  re-run 2026-10-12 after the Convention-A timing fix).
- Card: 4.6% CAGR / −10.4% MaxDD **from 1988** (stand-ins we do not replicate) —
  not directly comparable to our real-data-only window.
- Paper map: `data/paper_algorithm_map.csv`; full library run:
  `data/final_summary_report.csv`.

## 9. Known deviations / ambiguity flags

1. **Stale placeholder in docstring:** the "WHEN IT WORKS" section quotes
   "Ours ?/0.69/? (2007-05-31→2026-10-08)" — superseded by the §8 figures
   (2.95%/0.70/−10.14%).
2. **Assumptions A1–A5 are all ours** (flagged in the docstring): term-spread
   level z-score as yield proxy; binary trend = sign(12m IEF); 12m returns for
   the z-scored legs; ^SPGSCI as the commodity leg; remainder → BIL.
3. **Runtime network dependency:** without `data/treasury_inputs.csv`, signal
   computation downloads FRED series via `pandas_datareader` and yfinance —
   unlike most strategies it does not go through `ensure_cache`. Pin the cache
   CSV for reproducibility.
4. Tickers sorted: `investable = ["BIL", "IEF"]`.

## 10. Pseudocode

```
INPUT: daily panel P (BIL, IEF); signal cache data/treasury_inputs.csv (or build from FRED+yfinance)
panel = monthly(spread, ief, spy, gsci)
for each month m with all inputs valid:
    s_yield = z(spread,120).clip(-1,1)
    s_trend = +1 if ret12(ief) >= 0 else -1
    s_eq    = -z(ret12(spy),120).clip(-1,1)
    s_cm    = -z(ret12(gsci),120).clip(-1,1)
    if any NaN: skip
    w_IEF = clip((mean(s_yield,s_trend,s_eq,s_cm)+1)/2, 0, 1); w_BIL = 1 - w_IEF
start = max(first signal, all prices valid)
B_d = monthly weights ffilled onto trading days >= start
# runner: returns = (B.shift(1) * (X-1)).sum(axis=1)
```

**Maintenance:** logic/threshold/universe/rebalance/data changes → update the
docstring sections per the file's maintenance note.
