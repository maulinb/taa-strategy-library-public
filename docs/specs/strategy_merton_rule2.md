# Implementation Spec — Merton Rule 2 (correctly-scaled γσ² variant)

**File:** `strategy_merton_rule2.py` (class `MertonQCStyleAlgo`)
**Source:** Robert C. Merton (1969), "Lifetime Portfolio Selection under
Uncertainty," *Review of Economics and Statistics*.
**Replication status:** verified replication of the paper's rule — correctly
scaled `w = (EY − r) / (γ·σ²)`. The mis-scaled γσ variant lives in
`strategy_merton_rule.py`. **Deviation note:** the safe asset is a *synthetic*
TIP total-return index (built from the 10y real-yield CSV), not actual TIP
prices; equity prices come from `^GSPC`, not SPY.
**Spec scope:** the single-registry-mode `MertonQCStyleAlgo` path only.
Standalone `__main__`/plotting helpers are research tooling, not runner-path.

## 1. Modes

| Mode | Formula | Equity leg | Safe leg | γ |
|---|---|---|---|---|
| `merton2_standard` | w = (EY − r) / (γ·σ²), clipped [0,1] | `^GSPC` | TIP (synthetic total-return index) | 2.0 |

The registry entry exposes overrides: `gamma` and the `tickers` dict.

## 2. Universe (exact tickers and roles)

Registry `tickers` dict for `merton2_standard`:
`{equity: ^GSPC, safe: TIP}`. Algo logic reads roles from
`self.config["tickers"]`, never literals. Note the equity leg is the S&P 500
index series (`^GSPC`), not the SPY ETF — unlike rule1.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes for `^GSPC` and TIP (Yahoo,
  `DATA_SOURCES["yahoo"] = ["TIP", "^GSPC"]`).
- **Earnings yield:** `EY = 1 / CAPE` from the hard-coded `FULL_CAPE` dict
  (monthly, 1950-01-31 → 2026-01-31), reindexed to calendar month-ends with
  `ffill().bfill()`.
- **Real risk-free rate:** 10-year real yield from the bundled CSV
  `data/consolidated_tips_10yr_yield.csv` (`DATA_SOURCES["csv"]`), first column
  = date, second = yield in percent; converted to decimal and forced to
  month-end; reindexed over the run window with `ffill().bfill()`. No live FRED
  fetch, no flat fallback — the file is the source of truth.
- **Synthetic TIP index:** `tip_ret_m = real_yield_m / 12.0`; index =
  `cumprod(1 + tip_ret_m)`. The index is **spliced to real TIP**: at the first
  month-end where both the synthetic index and actual TIP closes exist, the
  synthetic series is multiplied by (real TIP / synthetic) at that date so
  levels match. In `run_daily_direct` the daily TIP column is **replaced** by
  this synthetic index (forward-filled to daily) — returns `X_d` therefore
  reflect the synthetic safe asset, not market TIP prices.
- **Volatility forecast (QC-style):** 0.75 × var(121-day) + 0.25 × var(25-day),
  daily-return variance annualized with `sqrt(252)` then squared; vol = sqrt of
  the blend. Trailing-only. Warmup: < 25 days history → 0.16; non-finite/≤0 →
  0.16.
- **Decision calendar:** actual last trading day of each calendar month (group
  daily rows by month, take last — NOT calendar `freq="ME"`; fixed Oct 15,
  2026, #187). EY/RF are calendar month-end indexed; decision dates are mapped
  to their calendar month via `to_period("M").to_timestamp("M")`.

## 4. Signal computation (per decision date T)

```
vol(T)  = QC-style blended forecast from ^GSPC daily closes ≤ T   (§3)
me      = calendar month of T
EY      = 1 / CAPE(me)
r       = real 10y yield(me) from CSV
w_raw   = (EY − r) / (γ × vol(T)²),  γ = 2.0
w_EQ    = clip(w_raw, 0.0, 1.0)
w_TIP   = 1 − w_EQ
```

This is the paper's rule correctly scaled. Post-fix (Oct 12, 2026) weights are
varied: mean 61% equity, 143 distinct monthly levels, 33% of months at 100%,
0.5% at 0%.

## 5. Position sizing and rebalancing

- Monthly rebalancing: portfolio reset to `[w_EQ, w_TIP]` every month-end.
- Weights sum to 1.0 by construction (`w` and `1−w`).
- Execution timing (Convention A): `run_daily_direct` returns B indexed by the
  decision date (no lookahead); the runner's `B.shift(1)` applies the single
  trading-day execution lag. **No inner shift** (removed Oct 15, 2026, #187 —
  the old bespoke `run()` had one, which would have double-lagged under the
  runner).
- Between decision dates, weights are forward-filled daily; no intra-month
  trading.

## 6. Costs

No explicit transaction-cost model; rebalancing assumed frictionless.

## 7. Panel contract

Does NOT override `Algo.prepare_panel` → **default contract applies**: runner
trims the panel to the common valid period (`dropna(how="any")`) before the
strategy sees it. All signals computed on the trimmed panel. Note that the
runner-side trim also bounds the synthetic-TIP history (it is built over the
trimmed window).

## 8. Reference results (for validation, not for fitting)

From the module docstring:

- `merton2_standard`: **5.60% CAGR / 0.5229 Sharpe / −26.72% MaxDD**
  (2008-01-02 → 2026-10-15, Yahoo ^GSPC/TIP, registry path via
  `MertonQCStyleAlgo`) vs SPY B&H 9.88% / 0.50 / −51.82% (same window).
- **Superseded:** 7.66% / 0.8455 / −20.46% measured on the buggy vol
  (`sqrt(12)` on daily returns → vol ~4.58× too small → weight blew past the
  1.0 clip and the strategy sat at 100% equity, degenerate) — superseded
  Oct 12, 2026. Do not quote.
- Oct 15, 2026 (#187): promoted from bespoke `MertonQCStyle` to Algo;
  month-ends aligned to last trading day; inner shift removed. Numbers
  re-measured on the registry path.

## 9. Pseudocode

```
INPUT: daily closes px[^GSPC, TIP]; hard-coded CAPE; real-yield CSV
ry_m = read CSV, %→decimal, force to month-end, ffill over window
synth_tip_m = cumprod(1 + ry_m/12); splice: synth_tip *= TIP_actual(t0)/synth(t0)
px_d[TIP] = synth_tip_m reindexed to daily (ffill)
EY_m = 1/CAPE (calendar month-ends, ffill)
for each last-trading-day-of-month T in px:
    vol = sqrt(0.75*var_121d(T) + 0.25*var_25d(T)); if bad: 0.16
    w = clip(((EY[me(T)] − ry[me(T)]) / (2.0 * vol²)), 0, 1)
    emit decision-date weights {^GSPC: w, TIP: 1−w} at T
# runner applies B.shift(1) for execution
```

## 10. Known deviations / maintenance notes

1. **Synthetic TIP:** the safe leg is `cumprod(1 + real_yield/12)` spliced to
   actual TIP at first overlap — a smooth accrual series, not market TIP
   returns (no duration/price volatility). This flatters the safe leg vs a
   real TIP investment; labeled throughout the code and docstring.
2. **Equity leg is `^GSPC`** (index), not SPY (ETF) — subtly different from the
   rule1 file's SPY choice; dividend treatment depends on the Yahoo `^GSPC`
   series' adjustment.
3. **Docstring drawdown-anatomy section is generic Kelly/drawdown-scaler
   literature** (Thorp/Ziemba); this file implements the plain Merton rule —
   verify relevance before quoting (needs review).
