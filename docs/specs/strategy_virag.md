# Implementation Spec — Virag Momentum Based Balancing (2014 NAAIM Wagner Award)

**File:** `strategy_virag.py` (class `MomentumBasedBalancing`)
**Source:** Mark Virag (2014), "Momentum Based Balancing (NAAIM Wagner
Award)"; local: `docs/literature/priority/allocatesmartly-virag-momentum-based-balancing.pdf`.
**Replication status:** labeled reconstruction — the four model STRUCTURES
are Virag's; the universe, momentum window, and weighting are ours.
**Spec scope:** the `MomentumBasedBalancing` class and its 4 registry modes
(`mbb_model1`…`mbb_model4`). Standalone `main()` is OUT of scope.

## 1. Modes

| Mode | `mode` int | Structure |
|---|---|---|
| `mbb_model1` | 1 | Equal Balance — all ETFs equal weight |
| `mbb_model2` | 2 | Winners Only — positive 1m return, equal weight (paper: 3m) |
| `mbb_model3` | 3 | Drop One — drop the worst, equal weight the rest |
| `mbb_model4` | 4 | Drop Two — drop the two worst, equal weight the rest |

## 2. Universe (exact tickers and roles)

- **Universe (14 ETFs)** from `universe8.VIRAG["model1"]["assets"]`
  (identical for all four modes):
  `VFINX, EFA, EEM, IYR, RWX, DBC, GLD, TLT, LQD, VFIAX, IEF, TIP, IWM, XLB`.
- **Synthetic cash:** `CASH` — constant price 1.0, 0% return. Added as a
  column to the monthly frame (`monthly["CASH"] = 1.0`) and injected into
  the daily panel in `run_daily_direct` via `assign(CASH=1.0)` if absent.
  It is NOT a downloadable ticker and never carries weight in the current
  code (see §12 quirk).
- **Benchmark:** `VFIAX` (module-level constant `BENCHMARK`); `SPY` in `main()`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for the 14 ETFs.
- **Monthly frame:** `trading_calendar.month_end(prices, "last")` —
  resampled month-ends with last-trading-day labels —
  `.dropna(how="all").ffill()`; synthetic CASH column appended.
- **Momentum:** 1-month total return on the monthly frame:
  `returns_1m = monthly.loc[date] / monthly.loc[prev_month] − 1`, where
  prev_month is the previous monthly row (CASH forced to 0.0 in the
  returns calc and excluded from selection).
- **Panel contract:** no `prepare_panel` override; `run()` applies
  `strip_until_all_tickers_valid(S)` (runner default panel).

## 4. Signal computation (per month-end T, from the 12th monthly row on)

Warm-up: the first 12 monthly rows (index 0–11) keep zero weights.
For each month-end T from `monthly.index[12]`:

- Compute 1m returns vs the previous month-end.
- **Model 1:** w = 1/14 on each of the 14 ETFs.
- **Model 2:** winners = ETFs with return > 0 (strict); w = 1/#{winners}
  each. If no winners: reuse the PRIOR month's weights (Virag rule);
  special case at the first signal month → 1/14 each (prior row is all
  zeros).
- **Model 3:** drop the single worst ETF; w = 1/13 on the remaining 13.
  (Code computes `shifted = returns − min(returns)` and drops
  `shifted.idxmin()` — mathematically identical to dropping the minimum
  raw return; the "baseline shift" is Virag's paper framing, a no-op for
  selection.)
- **Model 4:** drop the two worst ETFs; w = 1/12 on the remaining 12.
  (Shift by the second-worst return, drop `nsmallest(2)` — likewise
  identical to dropping the two minimum raw returns.)
- Rows reindexed to `universe + [CASH]` (missing → 0.0).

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
| Winners cutoff | strict `> 0`; exactly 0.0 is NOT a winner |
| Drop selection | minimum (model 3) / two minima (model 4) of raw 1m returns |
| Model 2, no winners | carry forward prior month's weights (Virag rule) |
| Model 2, first signal month with no winners | 1/14 equal weight |
| Return ties | `idxmin`/`nsmallest` take the first in column order |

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

Month-end T 1m returns: best EEM +6%, …, worst XLB −4%, second-worst
IYR −3%, all others mixed.
- Model 1: 1/14 ≈ 7.14% in each of the 14 ETFs.
- Model 2: suppose 9 ETFs > 0 → 1/9 ≈ 11.11% each; the other 5 get 0.
- Model 3: drop XLB → 1/13 ≈ 7.69% in the other 13.
- Model 4: drop XLB and IYR → 1/12 ≈ 8.33% in the other 12.

## 10. Reference results (for validation, not for fitting)

- `mbb_model1`: **6.03% CAGR / 0.4811 Sharpe / −39.68% MaxDD**
  (2008-06-02 → 2026-10-08) vs SPY B&H 11.85% / 0.60 / −50.7% and
  SPY-200D 9.79% / 0.78 / −24.4% (same window). No paper figure on file
  (code ≠ paper: 14 ETFs / 1m momentum / equal weight vs paper's
  10 assets + cash / 3m / rank-weighted).

## 11. Known deviations from the paper

1. **Universe:** 14 ETFs vs the paper's 10 assets + cash.
2. **Momentum window:** 1-month vs the paper's 3-month.
3. **Weighting:** equal weight within the selected set vs the paper's
   rank-weighting.
4. **Cash:** synthetic 0%-return CASH column vs the paper's cash asset
   (in the current code CASH never receives weight — see §12).
5. **Execution:** t+1 via Convention A (paper's execution unspecified).

## 12. Pseudocode

```
INPUT: daily adjusted closes for the 14 VIRAG ETFs
M = month-end frame (last-trading-day labels), dropna(how=all), ffill; add CASH=1.0
for each month-end T from M[12]:
    r = M[T]/M[prev] - 1            # 1-month returns; CASH excluded
    model 1: w = 1/14 each
    model 2: winners = {r > 0}; w = 1/#winners each; none -> prior month's w (first month: 1/14)
    model 3: drop argmin(r); w = 1/13 on rest
    model 4: drop 2 smallest(r); w = 1/12 on rest
    B_m[T] = w (reindexed to universe + CASH)
# daily: start = M[12]; share-simulate: on B_m dates retarget shares at close; B_d = share weights
# runner B.shift(1) => t+1 execution
```

**CODE COMMENT QUIRK (flagged):** the model-1 code comment says "all 9
ETFs + CASH = 10% each", but the code computes `1.0/len(etf_returns)` =
1/14 ≈ 7.14% per ETF and assigns CASH 0.0 (weights are reindexed from
the ETF-only series with `fillna(0.0)`). The comment is stale — CASH
never receives weight in any mode, and the per-ETF weight is 1/14, not
10%. The code behavior (not the comment) is authoritative.
