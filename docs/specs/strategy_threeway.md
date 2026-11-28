# Implementation Spec — Three-Way Model (Ned Davis via Faber)

**File:** `strategy_threeway.py` (class `ThreeWayModel`)
**Registry constant:** `THREEWAY_MODE_REGISTRY` (single mode; note: the constant is
*not* named `MODE_REGISTRY` — the runner's `registry_for_class` discovers it via
`from_registry` source/probing).
**Source:** Ned Davis (via Mebane Faber) (2015), "Ned Davis three-way model (via Faber)";
strategy card https://www.portfoliodb.com/portfolios/three-way-model-by-ned-davis.
**Replication status:** verified.
**Spec scope:** the single `threeway_standard` mode.

## 1. Modes

| Mode | Assets | Fast / slow SMA | Cash leg | Label |
|---|---|---|---|---|
| `threeway_standard` | SPY, TLT, GLD | 3-month / 10-month | BIL | Three-Way Model (Ned Davis: 3M/10M SMA) |

## 2. Tickers and roles

| Role | Ticker |
|---|---|
| Trend assets (ranked/qualified) | SPY (US stocks), TLT (long Treasuries), GLD (gold) |
| Cash | BIL |

Registry: `"tickers": {"cash": "BIL"}`, `"assets": ["SPY", "TLT", "GLD"]`.
`self.all_assets = assets + [cash]`; `investable = sorted(set(all_assets))`.
`DATA_SOURCES["yahoo"] = ["BIL", "GLD", "SPY", "TLT"]`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (Yahoo `auto_adjust=True`).
- **Signal calendar:** month-end closes = last trading-day row within each calendar
  month: `px[px.notna().any(axis=1)].groupby(index.to_period("M")).tail(1)`.
- **SMA windows:** rolling means of the month-end closes (Faber convention):
  `sma_fast = prices_m[assets].rolling(3).mean()`,
  `sma_slow = prices_m[assets].rolling(10).mean()`.

## 4. Signal computation (per month-end `date`)

`qualifiers = [a for a in assets if sma_fast.loc[date,a] notna and sma_slow.loc[date,a] notna and sma_fast > sma_slow]`
(strict `>`; NaN on either side disqualifies). Row weights: `1/len(qualifiers)`
each if any qualify; else `row[cash] = 1.0`. Every monthly row sums to exactly 1.0
(else `RuntimeError`).

## 5. Portfolio construction and execution timing

- `run_daily_direct`: monthly weights reindexed onto
  `monthly_weights.index ∪ daily_index`, forward-filled onto the daily index from
  `compute_valid_start_date` (see §6). Daily weights checked to sum to 1.0 on all
  active rows (tolerance 1e-10), else `RuntimeError`.
- **Convention A:** `B` holds decision-date weights; the runner's `B.shift(1)`
  applies the one-day execution lag. (Docstring: "positions applied to the NEXT
  month (no lookahead)".)
- `run(S)`: strips via `strip_until_all_tickers_valid(S)` then `run_daily_direct`.

## 6. Warmup, validity, and start of track record

- `min_history_months=12` (constructor).
- `compute_valid_start_date`: requires `(slow_months + 2) × 21 = 12 × 21 = 252`
  daily observations per asset; the track record starts at the max of each asset's
  252nd observation date. Raises `ValueError` on missing assets or short history.
- **Panel contract:** no `prepare_panel` override → runner default panel.
  Additionally, `run()` internally strips to the first all-tickers-valid date, and
  `run_daily_direct` starts positions at the 252-observation valid date. The monthly
  signal grid itself is computed on the (already stripped) panel.

## 7. Rebalance schedule

Monthly, on the last trading day of each month; fully rebalanced every month
(weights are recomputed and forward-filled daily).

## 8. Reference results (for validation, not for fitting)

- **Ours: 9.55% CAGR / 0.79 Sharpe / −23.03% MaxDD** (2008-05-28 → 2026-10-12;
  re-run 2026-10-12 after the Convention-A timing fix; pre-fix figures were t+2
  execution).
- Card (PortfolioDB, 57y): 11.39% / 0.59 / −24.9%. YTD +2.05% vs card +1.89%
  (near-exact); 10Y CAGR 8.70% vs 8.17%; 1Y ours +17.1% (to Jun-2026) vs +18.3%.
- Strategy-specific validation: `data/portfoliodb_replication.csv`. Paper map:
  `data/paper_algorithm_map.csv`; full library run: `data/final_summary_report.csv`.

## 9. Known deviations / ambiguity flags

1. **Superseded figures in the docstring:** the "WHEN IT WORKS" section quotes
   9.11%/0.75/−21.9% (2008-05-28 → 2026-10-08) — this is superseded by the
   2026-10-12 re-run (9.55%/0.79/−23.03%). Use the §8 numbers.
2. No material deviations from the source per the docstring ("None material").
3. `main()` runs `yf.download` and prints stats — standalone validation path.

## 10. Pseudocode

```
INPUT: daily adjusted-close panel P
S = strip_until_all_tickers_valid(P)
M = month-end closes (last trading-day row per calendar month)
for each month-end t in M:
    qual = {a in [SPY,TLT,GLD] : SMA3(a,t) > SMA10(a,t)}   # strict, non-NaN
    w[a] = 1/|qual| for a in qual; w[BIL] = 1 if qual empty
    assert sum(w) == 1
start = max over assets of 252nd daily observation
B_d = monthly weights ffilled onto trading days >= start
# runner: portfolio return = (B.shift(1) * (X-1)).sum(axis=1)
```

**Maintenance:** logic/threshold/universe/rebalance/data changes → update the
docstring sections per the file's maintenance note.
