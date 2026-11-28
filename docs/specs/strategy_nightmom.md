# Implementation Spec — Overnight Stock Momentum ("Night Moves")

**File:** `strategy_nightmom.py` (class `OvernightMomentum`)
**Source:** Victor Haghani, Vladimir Ragulin & Richard Dewey, "Night Moves: Is the
Overnight Drift the Grandmother of All Market Anomalies?", Journal of Investment
Management 22(2), 2024 (SSRN 2022, DOI 10.2139/ssrn.4139328); 2024 Harry M. Markowitz Award.
**Replication status:** LABELED ADAPTATION (stock-level, our rule choices). The paper's
headline — ~38%/yr before costs, t-stat ~17 since 1995, stock-level long-short overnight
on a broad US universe — is not expected to match numerically; the comparison is
qualitative (does overnight momentum exist in large caps 2015+?).
**Spec scope:** both registry modes (`overnight_mom_top10`, `overnight_mom_longshort`).

## 1. Modes

| Mode | Book | Rule |
|---|---|---|
| `overnight_mom_top10` | Long-only | Top decile of PIT S&P 500 by trailing-252d compounded overnight return, equal-weight; held ONLY overnight (buy close, sell next open — zero intraday exposure); monthly rebalance |
| `overnight_mom_longshort` | Long/short, 0.5/0.5 gross, dollar-neutral, daily-reset | Same formation; long top decile (0.5 gross), short bottom decile (0.5 gross) |

Per-mode parameter table (from `NIGHTMOM_MODE_REGISTRY`):

| Parameter | overnight_mom_top10 | overnight_mom_longshort |
|---|---|---|
| `tickers.cash` | `BIL` | `BIL` |
| `index` | `sp500` | `sp500` |
| `long_only` | True | False |

## 2. Universe (exact tickers and roles)

| Role | Value |
|---|---|
| `tickers.cash` | `BIL` — declared role; **never receives weight** (see §11) |
| traded universe | **PIT S&P 500 members** on each signal date via `data.investable_universe.members_on("sp500", T)` — no survivorship bias |

The weight columns of `B` = the OHLCV panel's tickers (intersected with `X_d`'s columns).
There are no fixed equity ticker roles — the basket is selected monthly from the screen.

## 3. Data inputs and point-in-time timing

- **Prices:** self-loaded `data/sp500_ohlcv.parquet` via `stock_pit.load_ohlcv()`
  (closes AND opens) — see §7. **Overnight leg** `on[t] = Open_t / Close_{t−1}`
  (NaN where either side is missing); both legs from the same OHLCV pull (never
  adjusted-Close mixed with raw Open).
- **Formation:** at each month-end close T, the trailing **252 trading days** of
  compounded overnight legs: `form = exp(Σ log(on) over legs [i−251, i]) − 1`,
  requiring a **full 252 valid legs** (`win.notna().all(axis=0)`); eligibility also
  requires PIT membership on T and ≥ 100 eligible names (else no signal that month).
- `X` in the returned `AlgoResult` = **overnight-leg relatives** (`on.fillna(1.0)`);
  a missing leg earns nothing that night (relative 1.0).
- **Position timing:** signal formed at month-end close T; the book holds the
  overnight legs of days (T, next month-end] — buy at close, sell at open, daily.
  `B_d` is decision-aligned and the runner applies `B.shift(1)`, so the first leg
  earned is `Open_{T+1}/Close_T` — no lookahead.
- `DATA_SOURCES`: yahoo `BIL` (gate only), csv `nightmom_validation.csv`.

## 4. Signal computation (per month-end T)

```
months = last trading day of each calendar month
       (NOT calendar month-end — a weekend month-end would silently skip the signal)
i = position of T in the daily index; skip if i < 252          # warmup
members = PIT S&P 500 members on T
elig = members ∩ panel tickers with 252/252 valid overnight legs
skip if len(elig) < 100
form(ticker) = exp(sum of log overnight legs over [i−251, i]) − 1
ranked = sort(form) ascending
d = max(1, n // 10)                                            # decile size
longs  = top d (highest overnight drift)
shorts = bottom d
```

## 5. Portfolio construction

- **Long-only:** `w[longs] = 1/len(longs)` (equal-weight top decile).
- **Long/short:** `w[longs] = +0.5/len(longs)`, `w[shorts] = −0.5/len(shorts)`
  (0.5/0.5 gross, dollar-neutral, daily-reset book).
- `B` is month-end × tickers; rows with no signal are dropped
  (`B.loc[B.abs().sum(axis=1) > 1e-12]`).
- `_picks[T] = {"long": [...], "short": [...]}` recorded for diagnostics
  (avg names/signal).
- **Turnover accounting:** each held name turns over 2x gross per day
  (close buy + open sell); reported as annual turnover.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Decile size | `d = max(1, n // 10)` (floor division; ≥1) |
| Ranking ties | `sort_values` ascending — pandas first-occurrence order |
| < 100 eligible | no signal that month (book goes flat) |
| < 252 valid legs | ticker ineligible that month |

## 7. Warmup, validity, and start of track record

- Class-level `min_history_months = 14` (~252 trading days + membership data).
- Effective warmup: 252 full overnight legs → first signal **2016-01** (OHLCV panel
  starts 2015). The daily frame is trimmed to the first valid signal
  (`first = B_d.abs().sum(axis=1).gt(1e-12).idxmax()`).
- **Panel contract (Oct 18, 2026):** does NOT override `Algo.prepare_panel`. The strategy
  **self-loads its OHLCV panel** (`sp.load_ohlcv()`) in `run(S)` and ignores the runner's
  price frame. The runner's trim-to-common-valid-period default is **moot**.
- **Lookahead fix (2026-10-12, docstring NOTE):** `net_equity()` previously used `res.r`
  (same-day weights), letting each monthly signal earn its own signal-day overnight leg
  `on[T] = Open_T/Close_{T−1}` — a 1-day lookahead (top10 21.75% → 20.24% CAGR). Fixed to
  `B.shift(1)` (runner convention); validation CSV/map numbers were already on the
  shifted convention and reproduce exactly.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly (formation at each month-end; the book is re-formed
  monthly even though positions are entered/exited daily).
- **Signal → execution:** the month-end-T signal earns overnight legs from day T+1
  onward (`B.shift(1)`); the FIRST leg earned is `Open_{T+1}/Close_T`, decided exactly
  at the signal. Using same-day weights would be a 1-day lookahead (§7 note).
- **Costs (diagnostic only):** the book turns over 2x gross every day (buy close, sell
  open); `net_equity()` reports a net-of-cost diagnostic: `cost = GAMMA × 2.0 ×
  gross_exposure` per day (2 bp half-turnover). The paper reports BEFORE costs; gross
  is the paper-comparable number, net is the honest implementation number.

## 9. Reference results (for validation, not for fitting)

Measured (docstring; gross = before costs, PIT, 2016-01 → 2026-10; validation file
`data/nightmom_validation.csv`):

- `overnight_mom_top10` gross: **20.24% CAGR** (post-lookahead-fix, 2016-01 → 2026-10
  validation window) → net (2 bp half-turnover, 2x daily churn) **8.78% CAGR**.
  The docstring's drawdown-anatomy section quotes **20.29% gross** on its
  2016-02 → 2026-10 window — same series, slightly different start month.
  Pre-lookahead-fix gross was 21.75%; the fixed figures reproduce the
  validation CSV exactly.
- `overnight_mom_longshort` gross: **7.91% CAGR** → net **−2.42% CAGR**
  (costs erase the gross edge; short leg has unmodeled borrow costs).
- At 2 bp half-turnover the 2x-daily-churn book loses ~11–12pp/yr; annual turnover is
  in the hundreds of x (top10 ~8 bp/day drag ≈ 19%/yr per docstring).
- Paper: ~38%/yr before costs, t-stat ~17, stock-level L/S overnight since 1995 —
  compare qualitatively, not numerically (large caps, shorter window, monthly cadence).
- Drawdowns (observed, 2016-02 → 2026-10): COVID overnight gap crash −30.4%
  (peak 2020-02-12, trough 2020-03-19, recovered 2020-06-05); LS −7.5% max
  (trough 2025-04-11 tariff shock).

## 10. Known deviations from the paper

1. S&P 500 large-cap 2015+ vs the paper's broader universe since 1995.
2. Trailing-252d formation and monthly rebalance are OUR choices (the paper tests
   several horizons).
3. Paper's 38%/yr is BEFORE costs; ours reported gross too, with a net diagnostic.
4. No short rebate / borrow fee modeled (LS short leg).

## 11. Ambiguity flags (code is normative; say so)

1. **BIL is declared but never held:** `tickers.cash = "BIL"` appears in the registry and
   `DATA_SOURCES["yahoo"]`, but no code path assigns BIL weight — flat months are
   literal zero weights (the overnight-leg `X` earns 1.0 on zero weight = nothing).
   Builders must NOT substitute BIL yield into flat periods.
2. **`X` is overnight-leg relatives, not close-to-close:** a builder wiring the
   returned `B` into a standard close-to-close engine would misattribute returns.
   The authoritative track record is `net_equity()`'s gross/net series.
3. **`_compute_monthly_weights(closes, opens, on)` ignores its `opens` argument:**
   the ranking uses the passed `on` frame (correct), but a reimplementation must
   pass the same `on` used to build `X_d`.

## 12. Pseudocode

```
INPUT: self-loaded sp500_ohlcv.parquet (closes C, opens O)
on[t] = O[t] / C[t−1]                                  # overnight legs
for each month-end T (last trading day of month):
    i = index position of T; skip if i < 252
    elig = PIT sp500 members(T) ∩ tickers with 252/252 valid legs
    skip if len(elig) < 100
    form = exp(Σ_{k=i−251}^{i} log on[k]) − 1 per eligible ticker
    d = max(1, len(elig)//10)
    longs = top-d by form; shorts = bottom-d
    long-only:  w[longs] = 1/d
    long/short: w[longs] = +0.5/d; w[shorts] = −0.5/d
    emit w for T
B_d = monthly w ffilled to daily; X_d = on.fillna(1.0); trim pre-first-signal
apply B.shift(1): signal at T earns legs from T+1 onward (first: O_{T+1}/C_T)
gross daily rel = 1 + Σ_i (X_d − 1)·B.shift(1); net subtracts 2·GAMMA·gross_exposure/day
```
