# Implementation Spec — Trend Factor (Han, Zhou & Zhu 2016)

**File:** `strategy_trendfactor.py` (class `TrendFactor`)
**Source:** Yufeng Han, Guofu Zhou & Yingzi Zhu (2016), "A Trend Factor:
Any Economic Gains from Using Information over Investment Horizons?",
Review of Financial Studies 29(5), 1155–1196. Construction verified
against the working paper Han & Zhou (2012), SSRN 2182667, Section 2,
equations (1)–(4).
**Replication status:** faithful reconstruction of the paper's portfolio
construction on a different universe (S&P 500 PIT large-caps 1995+
instead of all CRSP domestic common stocks 1926–2012).
**Spec scope:** the `TrendFactor` class and its 3 registry modes
(`tf_ls`, `tf_long`, `tf_reframed`), plus the module-level validation
helpers (`main`, `_momentum_ablation`, `_annual_turnover`).

## 1. Modes

| Mode | Construction | Gross exposure |
|---|---|---|
| `tf_ls` | Long top forecast quintile / short bottom forecast quintile, equal-weight within each leg | 1.0 (0.5 long / 0.5 short, dollar-neutral) — the paper's trend-factor spread analog |
| `tf_long` | Long top forecast quintile only, equal-weight | 1.0 |
| `tf_reframed` | Long top quintile 0.5 gross every month (identical to `tf_ls` long leg); short bottom quintile 0.5 gross only when the crash gate (§7) is clear | 1.0 when gate on; 0.5 when gate off (short notional sits in implicit cash) |

All three modes share identical universe, signal, and forecast logic;
they differ only in which legs are held.

## 2. Universe (exact tickers and roles)

The traded universe is **dynamic**: PIT S&P 500 members at each
month-end, via `data/investable_universe.py::members_on("sp500", date)`.
There are no fixed per-mode ticker roles beyond:

- `tickers: {"cash": "BIL"}` in every registry entry — **declared but
  never used by the weighting logic** (no mode ever assigns a cash
  weight; the registry key exists for runner bookkeeping only).
- `"index": "sp500"` — the PIT membership universe key.
- `"long_only": False / True / "gated"` — controls leg construction
  (`"gated"` sets `self.gated=True`, `self.long_only=False`).

Signal inputs come from the self-loaded panel
`data/sp500_prices.parquet` (1995+ daily closes; see §3/§8). The
`tf_reframed` crash gate reads `SPY` from the same panel (falls back to
`data/taa_prices.csv` if absent).

If a month's PIT membership file is missing, `members_on` raises
`FileNotFoundError`, re-raised as `RuntimeError` (fail loudly).

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes from `data/sp500_prices.parquet`
  (`run()` ignores its `S` argument entirely and loads the parquet via
  `data/ensure_cache.py::ensure_cache`; `run_daily_direct(px)` takes the
  panel as an argument for the smoke test). The runner's price panel is
  NOT used.
- **Signal calendar:** the **last trading day of each calendar month**
  (`trading_calendar.last_trading_days`). Monthly returns are
  last-trading-day → last-trading-day.
- **Signal timing (paper footnote 4):** all trend signals are computed
  on the **second-to-last trading day** of each month (`_signal_days`):
  `A(j,t,L) = mean of daily closes over the L trading days ending on
  the second-to-last day d`, then normalized
  `A~(j,t,L) = A(j,t,L) / P(j,d)` [paper eq. (1)–(2)]. A signal month
  with fewer than 2 trading days before its month-end gets no signal
  day and is skipped.
- **No lookahead:** the cross-sectional regression for month t uses
  month-t returns on end-of-(t−1) signals; the forecast at end of
  month t uses only coefficient history through month t and signals at
  end of month t. The month-t return is last-trading-day(t−1) →
  last-trading-day(t); the signals used to explain it are computed on
  the second-to-last day of month t−1.

## 4. Signal computation (per month-end T)

Let `d` = second-to-last trading day of month T, `P(j,d)` the close of
stock j at d.

**Step 1 — MA/price ratios (7 lags):**

For each lag L ∈ {3, 5, 10, 20, 50, 100, 200} trading days:

A~(j,T,L) = mean(P(j, d−L+1 … d)) / P(j,d)

Requirements per (j, L): `P(j,d) > 0` and non-NaN; a **full** L-day
window of valid closes (`win.notna().all()`); if `i+1 < L` (fewer than
L rows up to d), the lag is skipped for that month. A month whose
signal frame has fewer than 7 lag columns is skipped downstream.

(The paper also lists a 1-day lag; it is identically 1.0 for every
stock and is absorbed by the regression intercept, so it cannot affect
rankings — omitted, documented in the docstring.)

**Step 2 — cross-sectional OLS (per month):**

For each month-end `me_k` (k ≥ 1): regress month-`me_k` returns `y`
on the 7 end-of-`me_{k-1}` signals `X` plus intercept:

r(j, me_k) = a + Σ_i b(i, me_k) · A~(j, me_{k-1}, L_i) + e(j)

via `np.linalg.lstsq` (with intercept column). Only stocks with valid
`y` and all 7 signals are used; **months with < 50 common stocks are
skipped** (no coefficients stored). `betas[me_k]` = coefficient vector
`[intercept, b_3, b_5, b_10, b_20, b_50, b_100, b_200]`.

**Step 3 — forecast (Haugen & Baker 1996 estimator):**

For each month-end `me` at position k ≥ 12 (`BETA_WINDOW = 12`):

- Take the last 12 regression months ≤ me
  (`reg_window = [m for m in beta_months if m <= me][-12:]`);
  if fewer than 12 exist, skip the month.
- `bbar = mean of betas over reg_window`.
- Forecast: `f(j, me) = Σ_i bbar[i] · A~(j, me, L_i)` — the
  **intercept is dropped** (common to all stocks in a cross-section,
  irrelevant for ranking).
- Intersect the forecast names with PIT S&P 500 members
  (`members_on("sp500", me)`); if **< 50 candidates**, skip the month.

**Step 4 — quintile sort:**

Rank candidates by forecast, descending. `n = max(1, len(ranked)//5)`
(names per leg). Top leg = first `n`; bottom leg = last `n`.

## 5. Portfolio construction (per month-end T)

- `tf_ls`: `B[T, top] = 0.5/len(top)`; `B[T, bot] = −0.5/len(bot)`.
- `tf_long`: `B[T, top] = 1.0/len(top)`.
- `tf_reframed`: `B[T, top] = 0.5/len(top)` always; `B[T, bot] =
  −0.5/len(bot)` **only if the crash gate is clear** (§7); if the
  gate is off, no short leg is placed (gross = 0.5, remainder is
  implicit cash — no explicit cash weight is recorded).
- Months that fail any Step-3/Step-4 gate keep a zero row and are
  dropped afterwards: `B = B.loc[B.abs().sum(axis=1) > 1e-12]`.
- `self._picks[T] = {"long": top, "short": [...]}` is stored per live
  month (diagnostic); `self._betas` holds the monthly coefficient
  matrix (diagnostic).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Forecast ranking ties | **Not specified in code** — `Series.sort_values(ascending=False)` uses the pandas default `kind="quicksort"`, which is not stable; tied forecasts have no deterministic order. CODE-GAP, see §14 |
| Quintile size | `n = max(1, len // 5)` — integer floor; e.g. 500 members → 100 per leg |
| Crash gate comparison | Strict `> 0` on the 24-month SPY return; exactly 0.0 → gate closed |
| Momentum sign in `_sleeve_weights` | n/a (this file has no sleeve-weight helper) |
| Zero-signal months | Row stays all-zero and is dropped from `B` |

## 7. Crash gate (`tf_reframed` only)

`_crash_gate(month_ends, closes)`: True iff SPY's trailing 24-month
return at month-end > 0 (PIT). Implementation: SPY daily closes
(preferring the panel's `SPY` column, else `data/taa_prices.csv`),
resampled to month-end via `trading_calendar.month_end(spy, "last")`,
`ret24 = spy_m / spy_m.shift(24) − 1`; gate value for month-end `me`
is the last non-NaN `ret24` at/before `me`; **if no data is available
the gate defaults to True (gate open)**. Rationale (Daniel &
Moskowitz 2016): momentum crashes concentrate after bear markets when
past losers rebound; the gate keeps the short leg off exactly when
crash risk is elevated. Long leg is identical to `tf_ls` in all
months.

## 8. Warmup, validity, and start of track record

- **Warmup:** first forecast requires 12 months of regression
  coefficients, each requiring a prior month's signals and ≥50 stocks;
  signals require up to 200 trading days of history ending on the
  second-to-last day. Docstring: first forecast 1996-11 on the
  reference panel.
- **Panel contract:** SELF-LOADING. `run(S)` ignores `S` and loads
  `data/sp500_prices.parquet` via `ensure_cache` (the registry builder
  downloads it if missing). There is no `prepare_panel` override and
  no reliance on the runner's pre-trim: the panel is used untrimmed.
  `min_history_months = 3` (base-class attribute; the effective warmup
  is the ~22-month signal/beta pipeline above).
- **Track-record start:** `run_daily_direct` trims the daily panel to
  the first month with non-zero weights (`first =
  B_d.abs().sum(axis=1).gt(1e-12).idxmax()`); if `B_m` is empty it
  raises `ValueError("No valid trend-factor signals in sample.")`.

## 9. Rebalance schedule and execution timing

- **Rebalance:** monthly, full rebalance to the target legs on every
  live month-end.
- **Signal → execution:** the signal computed at month-end T's close
  is decision-recorded at T; the strategy earns from the **next
  trading day** (T+1) — no lookahead. In `run_daily_direct`, `B_d` is
  the forward-filled decision-date weights and `X_d` is the gross
  daily return panel; the runner applies the one-day lag
  (Convention A — the code does NOT pre-shift; contrast §14 note on
  the smoke test).
- **Between signals:** weights are held constant (forward-filled) on
  each daily trading day until the next signal month-end.
- **Daily returns accounting:** `X_d = pct_change().add(1).fillna(1)`;
  the smoke test computes returns as `B.shift(1)·(X−1)` and cumulates.

## 10. Worked example

Suppose at month-end T = 2019-01-31 (second-to-last trading day
2019-01-30) the panel has 505 PIT S&P 500 members with full signals,
12 prior regression months exist, and the 12-month-averaged
coefficient vector is
`bbar = [a, −0.02, −0.01, +0.03, +0.05, +0.04, −0.01, −0.02]`
(short-horizon reversal, medium-horizon momentum, long-horizon
reversal — the typical pattern). Each stock's forecast is the dot
product of its 7 MA/price ratios with `bbar[1:]`. Ranked descending,
n = 505//5 = 101: top 101 → long leg, bottom 101 → short leg.
`tf_ls`: each long name gets +0.5/101 ≈ +0.495%, each short name
−0.495%. `tf_long`: each of the top 101 gets 1/101 ≈ 0.99%.
`tf_reframed`: long leg as `tf_ls`; the short leg is placed only if
SPY's 24-month trailing return at 2019-01-31 > 0. Weights take
effect the next trading day and are held through February.

## 11. Reference results (for validation, not for fitting)

From the docstring SOURCE/validation section (S&P 500 PIT, first
forecast 1996-11 → 2026-10, gross, next-trading-day execution;
validation table at `data/trendfactor_validation.csv`, written by
`main()`):

- `tf_ls`: **−1.47% CAGR / −0.18 Sharpe / −44.37% MaxDD** (documented
  negative — the LS premium does not survive the large-cap filter).
- `tf_long`: **15.59% / 0.69 / −53.09%** vs PIT equal-weight 14.56% /
  0.77 (mild long-leg tilt, lower Sharpe than the benchmark).
- Same-universe 12-1 momentum LS ablation: −1.61% / −0.16 / −64.10%
  (the paper's RELATIVE edge over momentum also fails on this
  universe; the trend spread is less crash-prone: −44% vs −64%
  MaxDD).
- Paper (1926-09 → 2012-12, CRSP all stocks, long-short quintile
  spread): 1.61%/month average (~19.3%/yr), monthly Sharpe 0.29
  (~1.0 ann.), MaxDD −58.8%, skew 1.80; crisis 2007-09: +1.65%/month
  while momentum (UMD) lost −1.33%/month; corr with UMD 0.02.

Minor doc inconsistency: the DRAWDOWN ANATOMY window is stated as
1996-10-31 → 2026-10-09 while the validation window is "first forecast
1996-11 → 2026-10"; figures are the same series.

## 12. Known deviations from the paper / write-up

1. **Universe:** S&P 500 PIT large-caps 1995+ vs the paper's all-CRSP
   domestic common stocks 1926–2012. The LS premium does not survive
   this filter (documented negative).
2. **Weighting:** paper sorts NYSE-breakpoint quintiles
   value-weighted; we equal-weight within quintile on S&P 500 PIT.
3. **Signal day:** per the paper's footnote 4 we use the
   second-to-last trading day (conservative; last-day signals test
   even stronger).
4. **Costs:** headline engine is gross of costs; turnover is reported
   (`_annual_turnover`: mean monthly |ΔW| × 12) so the drag can be
   judged.
5. **`tf_long` / `tf_reframed`** are our adaptations, not the paper's
   (the paper's headline result is the long-short spread).

## 13. Pseudocode

```
INPUT: daily close panel P (S&P 500 PIT names), calendar trading days
ME = last trading day of each calendar month in P
for each me in ME: d[me] = second-to-last trading day of that month
for each me in ME (d = d[me]):
    for each lag L in {3,5,10,20,50,100,200}:
        if fewer than L closes ≤ d: skip lag
        A~[j,me,L] = mean(P[j] over L days ending at d) / P[j,d]
            (require P[j,d] > 0, non-NaN, full L-day valid window)
    store signal frame S[me]  (skip if < 7 lag columns)
R[me] = month-me returns (last-trading-day to last-trading-day)
for k = 1..len(ME)-1:
    if S[ME[k-1]] complete and ≥50 stocks have (R[ME[k]], S[ME[k-1]]) valid:
        betas[ME[k]] = lstsq(R[ME[k]] ~ 1 + S[ME[k-1]])   # 8-vector
for k = 12..len(ME)-1:
    me = ME[k]
    reg_window = last 12 beta months ≤ me; skip if < 12
    bbar = mean(betas over reg_window)
    f[j] = S[me][j] · bbar[1:]          # no intercept
    cand = {j: f[j] valid} ∩ PIT-SP500(me); skip if < 50
    ranked = cand sorted by f desc; n = max(1, len//5)
    top, bot = ranked[:n], ranked[-n:]
    tf_ls:       w[top] = +0.5/n; w[bot] = -0.5/n
    tf_long:     w[top] = 1.0/n
    tf_reframed: w[top] = +0.5/n; w[bot] = -0.5/n iff SPY_ret24(me) > 0
    record picks; store monthly weight row at me
drop all-zero months; ffill monthly rows onto daily index from first live month
returns: r(d) = Σ_j w_j(d-1) × (P_j(d)/P_j(d-1) − 1)   # next-trading-day execution
```

## 14. Known code quirks / bugs (as-is behavior)

1. **Tie order not deterministic (CODE-GAP):** ranking uses
   `Series.sort_values(ascending=False)` with the pandas default
   `kind="quicksort"` (not stable). Stocks with exactly equal
   forecasts have no specified order — a builder reproducing this
   must either match pandas quicksort or, preferably, impose a
   deterministic tie-break (and then it would NOT be byte-identical).
2. **`run(S)` ignores the runner panel:** `run` loads
   `data/sp500_prices.parquet` via `ensure_cache` regardless of what
   the runner passes. `run_daily_direct(px)` is the injectable path.
3. **Crash-gate default-True:** `_crash_gate` returns True (gate open)
   for any month-end with no SPY 24-month history rather than
   abstaining.
4. **Smoke-test double-shift note:** `main()` computes returns with
   `res.B.shift(1)` itself while the runner ALSO applies the t+1 lag
   (Convention A) — the printed smoke-test figures are the
   decision-date-B path; treat `main()` output as diagnostic, and
   note `strategy_tsmboundaries.py::main` does NOT shift (inconsistent
   smoke-test conventions across the library).
5. **`tickers: {"cash": "BIL"}` is vestigial:** no mode ever assigns a
   cash weight; the key exists for registry/runner bookkeeping only.
