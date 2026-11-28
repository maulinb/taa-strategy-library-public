# Implementation Spec — Merton Rule 1 (intentionally mis-scaled γσ variant)

**File:** `strategy_merton_rule.py` (class `MertonRule1Algo`)
**Source:** Robert C. Merton (1969), "Lifetime Portfolio Selection under
Uncertainty," *Review of Economics and Statistics*.
**Replication status:** labeled reconstruction — this file INTENTIONALLY
implements the rule mis-scaled vs the paper: `w = (EY − r) / (γ·σ)` instead of
the paper's `w = (EY − r) / (γ·σ²)`. The correctly-scaled variant is
`strategy_merton_rule2.py` ("Merton rule2"); this file ("rule1") is kept as the
documented mis-scaled version (user's own implementation).
**Spec scope:** the single-registry-mode `MertonRule1Algo` path only. The file
also carries standalone `__main__` validation/plotting helpers and the
hard-coded `FULL_CAPE` table; those are research tooling, not runner-path.

## 1. Modes

| Mode | Formula | Equity leg | Safe leg | γ | rf source |
|---|---|---|---|---|---|
| `merton1_standard` | w = (EY − r) / (γ·σ), clipped [0,1] | SPY | TIP | 2.0 | DFII10 (FRED 10y real yield), 1.5% fallback |

The registry entry exposes overrides: `gamma`, `rf_source` (`DFII10` or
`DLTIIT` FRED series IDs), and the `tickers` dict.

## 2. Universe (exact tickers and roles)

Registry `tickers` dict for `merton1_standard`: `{equity: SPY, safe: TIP}`.
Algo logic reads roles from `self.config["tickers"]`, never literals
(`self.equity_ticker`, `self.safe_ticker`). Missing tickers → `KeyError` from
the column selection (fail loudly).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for SPY and TIP (Yahoo,
  `DATA_SOURCES["yahoo"] = ["SPY", "TIP"]` — note rule1 does NOT list `^GSPC`;
  it prices off the SPY ETF itself).
- **Earnings yield:** `EY = 1 / CAPE`, from the hard-coded `FULL_CAPE` dict in
  the file (monthly CAPE values, 1950-01-31 → 2026-01-31), reindexed to calendar
  month-ends with `ffill().bfill()`. All values are in the past at build time
  but the table is fixed at module import — updates require a code edit.
- **Real risk-free rate:** FRED series `DFII10` (default; `DLTIIT` allowed) via
  `load_fred_with_fallback`, divided by 100, resampled to last-of-month and
  `ffill().bfill()`-filled. If FRED is unavailable, falls back to a flat 1.5%
  series. **Caveat:** `ffill()` on a month-end series means a decision date
  early in month M uses month M−1's yield — no lookahead; late data only.
- **Volatility forecast (QC-style):** for each decision date, blended variance
  = 0.75 × var(121-day window) + 0.25 × var(25-day window), where var is
  annualized daily-return variance (`rets.std() * sqrt(252)`, then squared);
  vol = sqrt(blended variance). Windows are trailing-only, strictly ≤ the
  decision date. Warmup: < 25 days of history → vol = 0.16. Non-finite/non-positive
  vol → 0.16.
- **Decision calendar:** the actual last trading day of each calendar month
  (group daily rows by month, take last — NOT calendar `freq="ME"`). EY/RF are
  calendar month-end indexed; the code maps each decision date to its calendar
  month (`to_period("M").to_timestamp("M")`) before reading EY/RF.

## 4. Signal computation (per decision date T)

```
vol(T)  = QC-style blended forecast from SPY daily closes ≤ T   (§3)
me      = calendar month of T
EY      = 1 / CAPE(me)
r       = real 10y yield(me)   (or 1.5% fallback)
w_raw   = (EY − r) / (γ × vol(T)),  γ = 2.0
w_SPY   = clip(w_raw, 0.0, 1.0)
w_TIP   = 1 − w_SPY
```

Note the intentional mis-scaling: the paper divides by γσ²; this code divides
by γσ. With γ=2 and σ≈0.16, the raw signal overstates the paper's weight by
~1/σ ≈ 6×, so the [0,1] clip binds often and the strategy spends long stretches
pinned at 100% SPY or 0% SPY (binary, not the paper's smooth sizing).

## 5. Position sizing and rebalancing

- Monthly rebalancing: every month-end the portfolio is reset to the
  `[w_SPY, w_TIP]` computed that month, regardless of prior weights.
- Weight invariant: rows sum to exactly 1.0 by construction (`w` and `1−w`).
- Execution timing (Convention A): `run_daily_direct` returns B indexed by the
  decision date (month-end close, no lookahead); the runner's `B.shift(1)`
  applies the single trading-day execution lag. **No inner shift** — the old
  bespoke `run()` applied one and it was removed Oct 15, 2026 (#198) because it
  would double-lag under the runner.
- Between decision dates, weights are forward-filled daily (no intra-month
  trading).

## 6. Costs

No explicit transaction-cost model — rebalancing is assumed frictionless.
Turnover stats come from the base Algo's FIFO tax-lot machinery, not from a
cost deduction.

## 7. Panel contract

Does NOT override `Algo.prepare_panel` → **default contract applies**: the
runner trims the input panel to the common valid period (`dropna(how="any")`)
before calling the strategy. Signals computed from the trimmed panel only;
no warmup history reaches before the first all-tickers-valid date.

## 8. Reference results (for validation, not for fitting)

From the module docstring (validation runs; report verbatim):

- `merton1_standard`: **3.87% CAGR / 0.6705 Sharpe / −14.90% MaxDD**
  (2008-01-02 → 2026-10-15, Yahoo SPY/TIP, registry path via `MertonRule1Algo`)
  vs SPY B&H 9.88% / 0.50 / −51.82% (same window).
- **Superseded:** 7.66% / 0.8455 / −20.46% was measured on the buggy vol
  annualization (`sqrt(12)` treated daily returns as monthly → vol ~4.58× too
  small) — superseded Oct 15, 2026 (#198). Do not quote.

The Oct-15 #198 promotion also moved month-ends from calendar `freq="ME"` to
last trading day and removed the inner `.shift(1)`.

## 9. Pseudocode

```
INPUT: daily adjusted closes px[SPY, TIP]; hard-coded CAPE table; FRED real yield
EY_m = 1/CAPE reindexed to calendar month-ends, ffilled
r_m  = FRED DFII10/100 monthly-last (fallback flat 1.5%), ffilled
for each last-trading-day-of-month T in px:
    vol = sqrt(0.75*var_121d(T) + 0.25*var_25d(T))   # var = (std*sqrt(252))^2
    if insufficient history: vol = 0.16
    w = clip(((EY[me(T)] − r[me(T)]) / (2.0 * vol)), 0, 1)
    emit decision-date weights {SPY: w, TIP: 1−w} at T
# daily: forward-fill decisions; runner applies B.shift(1) for execution
```

## 10. Known deviations / maintenance notes

1. **Intentional mis-scaling** vs Merton (1969): γσ not γσ² — the file's entire
   reason for existing; correctly-scaled variant is `strategy_merton_rule2.py`.
2. **Docstring drawdown-anatomy section describes full-Kelly/drawdown-scaler
   dynamics** (Thorp/Ziemba literature) — this code has NO drawdown scaler and
   is not Kelly sizing per se; that section appears generic and should be
   reviewed for relevance before quoting (needs review).
3. **FRED fallback:** if the FRED cache is missing/unavailable the real-yield
   series silently becomes flat 1.5% — verify the runner environment has the
   FRED cache when validating.
