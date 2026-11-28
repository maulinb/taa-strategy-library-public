# Implementation Spec — Paired Switching (Lewis Glenn)

**File:** `strategy_pairedswitch.py` (class `PairedSwitching`)
**Source:** Lewis Glenn (2018), SSRN switching-strategy paper ("paired
switching"), via the PortfolioDB strategy card
(https://www.portfoliodb.com/portfolios/paired-switching-lewis-glenn).
**Replication status:** verified.
**Spec scope:** `PAIREDSWITCH_MODE_REGISTRY` and its single mode.

## 1. Modes

| Mode | Description |
|---|---|
| `pairedswitch_spy_tlt` | 100% SPY or 100% TLT — whichever had the higher 3-month total return at month-end; held the next month. |

### Per-mode parameter table

| Parameter | `pairedswitch_spy_tlt` |
|---|---|
| `assets` | `["SPY", "TLT"]` |
| `lookback_months` | 3 |
| `min_history_months` | 5 (constructor) |

## 2. Universe (exact tickers and roles)

**Pair (declared in registry, order matters — the fallback):**
`SPY` (assets[0]), `TLT` (assets[1]).

**Roles:** no role dict in the registry; the `assets` list is positional.
The code requires exactly two assets (raises otherwise). `investable` =
sorted set of the two. Missing-ticker handling: `_compute_monthly_weights`
raises `ValueError` if either asset is missing from the price panel; the
runner additionally trims via `strip_until_all_tickers_valid`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (Yahoo, auto_adjust=True style),
  via the runner's panel. `main()` downloads SPY/TLT from 2002-01-01.
- **Signal calendar:** last trading day of each calendar month
  (grouped by `index.to_period("M")`, `.tail(1)`).
- **Signal:** 3-month total return = `prices_m.pct_change(3)` on the
  month-end series — i.e. return from month-end T−3's close to month-end
  T's close. Causal by construction.

## 4. Signal computation (per signal date T)

1. Compute `mom3 = prices_m.pct_change(3)` for both assets.
2. If both `r0, r1` are non-NaN: hold 100% of the asset with the higher
   3M return: `row[a0 if r0 >= r1 else a1] = 1.0`.
   - **Ties resolve to SPY** (`r0 >= r1`; measure-zero in practice).
   - NaN rows (first 3 month-ends): **default to 100% SPY** (`else`
     branch) — see §10 flag.
3. Monthly weights always sum to 1.0 (hard error, tolerance 1e-10,
   otherwise).

## 5. Portfolio construction

- 100% in the selected asset, fully invested every month (no cash leg,
  no partial allocation).

## 6. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly; full rebalance each month.
- **Signal → execution:** decision-aligned (Convention A): month-end T's
  signal effective from the **next trading day** (T+1) via the runner's
  `B.shift(1)`. (NOTE 2026-10-13: the file's own internal `.shift(1)`
  was removed — it had double-lagged every monthly rebalance by a day.)
- Between signals: weights forward-filled daily.

## 7. Warmup

- `min_history_months = 5` (constructor).
- `compute_valid_start_date`: requires `(lookback_months + 2) × 21`
  trading days ≈ 105 days of daily history per asset before the daily
  track record starts; the monthly signal itself needs 4 month-end
  closes (pct_change(3)). Reference window starts 2002-12-26 (per
  docstring).

## 8. Panel contract

- **No `prepare_panel` override.** The strategy relies on the runner's
  default panel: `run()` calls `strip_until_all_tickers_valid(S)` then
  `run_daily_direct` on the trimmed panel. Standard trim-to-common-valid
  contract.
- Not PIT_MANAGED, not SELF_LOADING. Data sources: yahoo `SPY`, `TLT`.

## 9. Reference results (for validation, not for fitting)

Docstring (validated figures):

- **Ours: 9.51% CAGR / 0.63 Sharpe / −32.5% MaxDD
  (2002-12-26 → 2026-10-08)**
- PortfolioDB card (57y): 10.90% CAGR / 0.52 Sharpe / −30.77% MaxDD.
- Cross-checks: 1Y ours +11.8% (to Jun-2026) vs card +10.9%;
  2025 ours +7.5% vs card +11% (one-month rotation timing difference).
- Strategy-specific: `data/portfoliodb_replication.csv`; full library:
  `data/final_summary_report.csv`.

## 10. Known deviations / ambiguity flags

1. **None material** (per docstring): the PortfolioDB Technical Notes are
   fully specified; ties resolve to SPY.
2. **Undocumented warmup default:** when `mom3` is NaN (first 3
   month-ends), the code assigns 100% SPY rather than zero weights.
   These rows pre-date the valid start date and are trimmed from the
   track record, but a builder reimplementing `_compute_monthly_weights`
   must copy the `else: row[a0] = 1.0` branch exactly.
3. `min_history_months=5` is a constructor parameter; the operative
   warmup is the 105-trading-day `compute_valid_start_date`.

## 11. Pseudocode

```
INPUT: daily adjusted-close panel P for SPY, TLT (trimmed to common valid)
M = last trading day of each calendar month in P
mom3 = month-end prices pct_change(3)         # 3M total return, causal
for each signal date T in M:
    r0, r1 = mom3[SPY](T), mom3[TLT](T)
    if both non-NaN:  w = 100% to (SPY if r0 >= r1 else TLT)   # ties -> SPY
    else:             w = 100% SPY                              # warmup default
    assert sum(w) == 1.0 (tol 1e-10)
# trim daily track record to compute_valid_start_date (105 trading days in);
# each signal effective next trading day, held all month
portfolio daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```
