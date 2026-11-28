# Implementation Spec — Virag Momentum Based Balancing (2014 NAAIM Wagner Award)

**File:** `strategy_virag.py` (class `MomentumBasedBalancing`)
**Source:** Mark Virag (2014), "Momentum Based Balancing for the
Diversified Portfolio" (NAAIM Wagner Award); local:
`docs/literature/priority/naaim-virag-momentum-based-balancing-2014.pdf`
(36 pp.). The Allocate Smartly test summary is also on file.
**Replication status:** labeled reconstruction — the paper's pro-rata
rank-weighting mechanism is implemented (Nov 2026 rebuild); the
universe is ours (14 ETFs vs the paper's 9 ETFs + cash).
**Spec scope:** the `MomentumBasedBalancing` class and its 4 registry modes
(`mbb_model1`…`mbb_model4`). Standalone `main()` is OUT of scope.

## 1. Modes

| Mode | `mode` int | Structure |
|---|---|---|
| `mbb_model1` | 1 | Equal Balance — all 15 candidates (14 ETFs + cash) equal weight |
| `mbb_model2` | 2 | Winners Only — positive 1m return, PRO-RATA to returns (paper pp. 5–6); cash never allocates |
| `mbb_model3` | 3 | Drop One — baseline-shift to worst return, PRO-RATA (paper pp. 7–9); cash ranked in |
| `mbb_model4` | 4 | Drop Two — baseline-shift to second-worst return, PRO-RATA (paper pp. 10–11); cash ranked in |

## 2. Universe (exact tickers and roles)

- **Universe (14 ETFs)** from `universe8.VIRAG["model1"]["assets"]`
  (identical for all four modes):
  `VFINX, EFA, EEM, IYR, RWX, DBC, GLD, TLT, LQD, VFIAX, IEF, TIP, IWM, XLB`.
- **Synthetic cash:** `CASH` — constant price 1.0, 0% return. Added as a
  column to the monthly frame (`monthly["CASH"] = 1.0`) and injected into
  the daily panel in `run_daily_direct` via `assign(CASH=1.0)` if absent.
  It is NOT a downloadable ticker. Cash is a RANKED candidate with
  return exactly 0.0 in every mode's ranking: Model 1 gives it 1/15
  always; Model 2 NEVER allocates to it (paper p. 6, explicit);
  Models 3/4 give it its pro-rata rank weight
  `w_cash = (0 − baseline) / Σ adjusted returns` whenever it is not
  the weakest issue (see §4). Measured on the 2007-12-31→2026-11-20
  panel: M1 mean 6.66% (100% of months), M3 mean 5.68% (82.2% of
  months, max 17.71%), M4 mean 5.26% (79.8% of months, max 19.22%).
- **Benchmark:** `VFIAX` (module-level constant `BENCHMARK`); `SPY` in `main()`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for the 14 ETFs.
- **Monthly frame:** `trading_calendar.month_end(prices, "last")` —
  resampled month-ends with last-trading-day labels —
  `.dropna(how="all").ffill()`; synthetic CASH column appended.
- **Momentum:** 1-month total return on the monthly frame:
  `returns_1m = monthly.loc[date] / monthly.loc[prev_month] − 1`, where
  prev_month is the previous monthly row. 1m MATCHES the paper's base
  models ("Each model looks back only to the prior month", p. 1); the
  3-month window is the paper's sensitivity variant Model #3A (p. 22).
  CASH is forced to 0.0 in the returns calc and ranked as a candidate
  in Models 1/3/4 (never a candidate in Model 2, per the paper).
- **Panel contract:** no `prepare_panel` override; `run()` applies
  `strip_until_all_tickers_valid(S)` (runner default panel).

## 4. Signal computation (per month-end T, from the 12th monthly row on)

Warm-up: the first 12 monthly rows (index 0–11) keep zero weights.
For each month-end T from `monthly.index[12]`:

- Compute 1m returns vs the previous month-end, over ALL 15
  candidates (14 ETFs + CASH at 0.0).
- **Model 1:** w = 1/15 on each of the 15 candidates (paper: 1/10).
- **Model 2:** winners = ETFs with return > 0 (strict); w_i = r_i /
  Σ r_winners (paper pp. 5–6 pro-rata; worked example XLB 5.2/20.9 =
  24.9%). Cash NEVER allocates (paper p. 6, explicit). If no winners:
  reuse the PRIOR month's weights (Virag rule); special case at the
  first signal month → 1/14 each over ETFs (prior row is all zeros).
- **Model 3:** baseline = minimum return over all 15 candidates
  (incl. cash); adjusted = returns − baseline (the worst gets 0);
  w = adjusted / Σ adjusted (paper pp. 7–9). Cash receives an
  allocation whenever at least one ETF makes a loss (baseline < 0);
  if all ETFs gain, cash is weakest and gets 0. Degenerate month
  with Σ adjusted = 0 (all returns identical) falls back to 1/15 each.
- **Model 4:** baseline = second-smallest return over all 15
  candidates; adjusted = max(returns − baseline, 0) (the two weakest
  get 0; ties at the baseline also get 0); w = adjusted / Σ adjusted
  (paper pp. 10–11; worked example cash 1.7/24.4 ≈ 6.9%). Same
  degenerate fallback to 1/15 each.
- Rows reindexed to `universe + [CASH]` (missing → 0.0); every signal
  row sums to 1.0.

## 5. Portfolio construction

- **Monthly book B_m:** one row per month-end; first 12 rows all zero;
  signal rows sum to 1.0.
- **Daily book (`run_daily_direct`):** share-based simulation from
  `start_date = B_m.index[12]`:
  - On each daily date that is a B_m index date, retarget share counts
    to B_m's weights at that day's closes.
  - Equity = Σ shares × price; B_d rows = realized share-implied
    weights (so intra-month drift is reflected in B_d, unlike pure
    target books).
  - CASH price pinned at 1.0 with zero return (`X_d[CASH] = 1.0`).
- `AlgoResult(X_d, B_d)`; no inner shift — Convention A via the runner's
  `B.shift(1)`.
- Minor dead code (flagged, harmless): `run_daily_direct` computes local
  `rets`/`eq` (with its own `B_d.shift(1)`) but never attaches them to
  the result; `AlgoResult` derives equity itself.

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Winners cutoff | strict `> 0`; exactly 0.0 is NOT a winner (so cash, at 0.0, never wins in Model 2 — paper-explicit) |
| Drop selection | Model 3: minimum return over all 15 candidates is baselined to 0; Model 4: second-smallest is the baseline, both weakest get 0 |
| Baseline ties | ties at the baseline get adjusted return 0 (Model 4: all issues tied at the second-smallest value get 0, so more than two can be dropped) |
| Degenerate month | Σ adjusted = 0 (all 15 returns identical) → 1/15 each (code fallback; paper silent) |
| Model 2, no winners | carry forward prior month's weights (Virag rule) |
| Model 2, first signal month with no winners | 1/14 equal weight over ETFs |
| Return ties | `min`/`nsmallest` take the first in column order |

## 7. Warmup, validity, and start of track record

- Fixed warm-up: signals start at `B_m.index[12]` (the 13th month-end of
  the monthly frame); `min_history_months=2` is set but the binding
  constraint is the hard-coded `start_idx = 12`.
- Daily execution starts at that month-end; the first trading day trades
  to the first target weights.

## 8. Rebalance schedule and execution timing

- **Rebalance:** monthly — the full selection logic runs on every
  month-end from the 13th; shares are retargeted only on B_m dates
  (weights drift between signals in the share simulation).
- **Signal → execution:** Convention A — B_m[T] is the decision at T's
  close; the runner's `B.shift(1)` applies the t+1 lag. The daily loop
  retargets shares at T's close, consistent with decision-at-T.
- No costs charged.

## 9. Worked example

Paper's March 2004 example (pp. 7–11), 1m returns over the paper's
10 issues (SPY −1.7%, EFA 0.1%, IEF 1.0%, TIP 1.7%, EEM 0.6%,
IWM 1.0%, XLB −2.6%, IYR 5.4%, TLT 1.0%, Cash 0.0%). Code reproduces
these allocations from the printed (1-decimal) returns:
- Model 3: baseline −2.6% → adjusted total 32.6% → cash 2.6/32.6 =
  7.98%; XLB 0.0%; IYR 8.0/32.6 = 24.5%.
- Model 4: baseline −1.7% → adjusted total 24.4% → cash 1.7/24.4 =
  6.97% (paper prints 6.9%); IYR 7.1/24.4 = 29.1% (paper prints
  29.4% — the paper's allocations were computed from full-precision
  returns, so 1-decimal inputs reproduce them to ~0.3pp).
- Model 2 (p. 5 example month, all positive): XLB 5.2/20.9 = 24.9%,
  cash 0.0%.

Code-universe illustration (same month, 14 ETFs + cash; SPY is not a
code holding, so the two weakest are XLB and the 0.0% tie group):
- Model 1: 1/15 ≈ 6.67% in each candidate incl. cash.
- Model 3: cash 2.6/47.2 = 5.51%; XLB 0.0%.
- Model 4: baseline 0.0% (second-smallest is the 0.0% tie) → cash
  0.0%; only the 7 positive-return ETFs get weight.

## 10. Reference results (for validation, not for fitting)

- Paper (119-month window, 9 ETFs + cash, Table p. 13):
  M1 **5.3% / 0.40 / −44.7%**, M2 **13.2% / 0.86 / −19.6%**,
  M3 **8.1% / 0.63 / −35.0%**, M4 **8.8% / 0.67 / −31.7%**
  (CAGR / Sharpe / MaxDD). Sensitivity Model #3A (3m lookback, p. 22):
  9.9% / 0.76 / −34.2%.
- Ours, AFTER the Nov 2026 rank-weighted-cash rebuild
  (14 ETFs + cash, 2007-12-31 → 2026-11-20, yfinance panel, canonical
  library stats): M1 **5.38% / 0.4568 / −38.82%**, M2 **9.08% /
  0.6244 / −32.10%**, M3 **6.94% / 0.6203 / −29.16%**, M4 **7.06% /
  0.6161 / −24.86%**.
- Ours, BEFORE the rebuild (same panel, equal-weight / cash never
  weighted): M1 5.73% / 0.4530 / −41.06%, M2 8.68% / 0.7074 /
  −26.82%, M3 5.82% / 0.4689 / −40.24%, M4 5.91% / 0.4836 / −38.16%.
  Direction matches the paper: the pro-rata models beat equal balance
  on Sharpe (paper M3 0.63 vs M1 0.40; ours M3 0.62 vs M1 0.46), and
  Model 2 is the highest-CAGR but most concentrated mode.
- Superseded: the pre-rebuild 6.03%/0.4811/−39.68% (mbb_model1,
  2008-06-02→2026-10-08) is replaced by the figures above.

## 11. Known deviations from the paper

1. **Universe:** 14 ETFs vs the paper's 9 ETFs + cash (paper:
   SPY/EFA/IEF/TIP/EEM/IWM/XLB/IYR/TLT + cash; code uses VFINX/VFIAX
   for SPY and adds RWX/DBC/GLD/LQD).
2. **Momentum window:** 1-month, MATCHING the paper's base models
   ("Each model looks back only to the prior month", p. 1). The
   3-month window is the paper's sensitivity variant Model #3A (p. 22)
   and Allocate Smartly's test choice — not the base rule. An earlier
   spec/docstring version wrongly called 3m the paper window
   (corrected Nov 2026).
3. **Weighting:** none — the Nov 2026 rebuild implements the paper's
   baseline-shift pro-rata weighting in Models 2–4 and equal balance
   incl. cash in Model 1.
4. **Cash:** ranked 0%-return candidate in Models 1/3/4 per the paper
   (Model 2 never holds cash — paper p. 6, explicit). Cash yield 0%
   is paper-faithful (paper-specified zero-yield cash). The pre-rebuild
   gap (code never weighted cash in any mode) is closed.
5. **Execution:** t+1 via Convention A (paper's execution unspecified).

## 12. Pseudocode

```
INPUT: daily adjusted closes for the 14 VIRAG ETFs
M = month-end frame (last-trading-day labels), dropna(how=all), ffill; add CASH=1.0
for each month-end T from M[12]:
    r = M[T]/M[prev] - 1            # 1-month returns, all 15 candidates; CASH = 0.0
    model 1: w = 1/15 each (incl. CASH)
    model 2: winners = {r > 0} over ETFs; w_i = r_i / sum(r_winners); none -> prior month's w (first month: 1/14); CASH always 0
    model 3: baseline = min(r); adj = r - baseline; w = adj / sum(adj) (fallback 1/15 if sum = 0)
    model 4: baseline = 2nd smallest(r); adj = max(r - baseline, 0); w = adj / sum(adj) (fallback 1/15 if sum = 0)
    B_m[T] = w (reindexed to universe + CASH)
# daily: start = M[12]; share-simulate: on B_m dates retarget shares at close; B_d = share weights
# runner B.shift(1) => t+1 execution
```

**CODE COMMENT QUIRK (fixed Nov 2026):** the model-1 code comment used
to say "all 9 ETFs + CASH = 10% each", but the old code computed
`1.0/len(etf_returns)` = 1/14 ≈ 7.14% per ETF and assigned CASH 0.0.
The Nov 2026 rebuild replaced that with the paper's mechanism: Model 1
is now 1/15 ≈ 6.67% per candidate including CASH, and Models 2–4 are
pro-rata (not equal-weight) — see §4. CASH now receives weight in
Models 1/3/4 and never in Model 2 (paper-explicit).
