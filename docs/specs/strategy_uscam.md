# Implementation Spec — US Cross-Asset Momentum (Pitkäjärvi/Suominen/Vaittinen via AllocateSmartly)

**File:** `strategy_uscam.py` (class `USCrossAssetMomentum`)
**Source:** Pitkäjärvi, Suominen & Vaittinen, "Cross-Asset Signals and
Time Series Momentum" (SSRN 2891434), as implemented by AllocateSmartly
(long-only, unlevered US version):
https://allocatesmartly.com/cross-asset-signals-and-time-series-momentum/
**Replication status:** verified replication. AllocateSmartly's public
specification is fully specified (rules below); their backtest runs
from 1954 net of costs, ours on real tickers from ~2008 (A2).
**Spec scope:** the `USCrossAssetMomentum` class and its single
registry mode.

## 1. Modes

| Mode | Description |
|---|---|
| `uscam_standard` | 12m excess-momentum cross-asset switch: SPY / IEF / BIL |

Single-mode strategy. Registry entry: `{"tickers": {"stocks": "SPY",
"bonds": "IEF", "cash": "BIL"}, "lookback_months": 12}`.

## 2. Universe (exact tickers and roles)

- `stocks` = **SPY**, `bonds` = **IEF**, `cash` = **BIL** (A1: cash =
  BIL, as the spec names BIL as the T-bill proxy).
- `self.investable = sorted(set(all_assets))` = **[BIL, IEF, SPY]**
  (alphabetical — column order in B; cosmetic only).
- Missing assets raise `ValueError` in `compute_valid_start_date`
  (fail loudly).

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes for SPY/IEF/BIL from the input panel
  (`run(S)` strips to `strip_until_all_tickers_valid(S)` first).
- **Month-ends:** last row with any non-NaN data per calendar month
  (`groupby(period).tail(1)` on `px[px.notna().any(axis=1)]`).
- **12-month total returns** at month-end M:
  `ret12 = prices_m.pct_change(12)` — needs 13 month-ends.
- **Excess returns:** `exc_stocks = ret12[SPY] − ret12[BIL]`,
  `exc_bonds = ret12[IEF] − ret12[BIL]` (per spec: 12m total return in
  excess of BIL).
- **Signal at month-end M → held for month M+1** (no lookahead).
  Monthly weights are forward-filled to daily over
  `monthly_weights.index ∪ px.index`; under Convention A
  (`AlgoResult`'s internal `B.shift(1)`) the decision is effective
  from the next trading day.

## 4. Signal computation (per month-end M)

Mutually exclusive conditions on the 12m excess returns:

```
es = excess_12m(SPY vs BIL) at M,   eb = excess_12m(IEF vs BIL) at M
if isnan(es) or isnan(eb):      no position (warmup; zero row)
elif es > 0 and eb > 0:         100% SPY for month M+1
elif es < 0 and eb > 0:         100% IEF for month M+1
else:                           100% BIL for month M+1   # incl. es==0 or eb==0
```

Edge semantics (code as-is): exact-zero excess falls through to
**cash** (strict `>`/`<` comparisons). `es > 0, eb < 0` → cash;
`es < 0, eb < 0` → cash.

## 5. Portfolio construction

- Monthly B rows are 0/1 single-asset (weights sum to 1.0 on every
  non-warmup month-end; a hard `RuntimeError` fires if a nonzero row
  does not sum to 1.0 within 1e-10 — monthly and daily).
- Daily: `B_d` = monthly weights reindexed over the union of monthly
  and daily indexes, forward-filled, then reindexed to the daily
  index; zero rows (warmup) forward-fill as zeros and are explicitly
  allowed by the daily weight-sum check (`active = sums > 1e-12`).
- `X_d` = daily price relatives for [BIL, IEF, SPY] from
  `start_date` onward.

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Excess exactly 0 | Falls through to 100% BIL (strict inequalities) |
| NaN excess (warmup) | Zero row — no position |
| Weight sums | Hard error if a nonzero row ≠ 1.0 (1e-10) |

## 7. Warmup, validity, and start of track record

- `compute_valid_start_date`: each asset needs `≥ (lookback_months +
  2) × 21 = 294` daily observations; start = max over assets of the
  294th valid date (`s.index[need*21 − 1]`), else `ValueError`. With
  BIL from 2007-05-25 this gives a valid start ≈ 2008-07 — about 14
  calendar months after BIL inception (A2: "real-ticker start ~2008
  (BIL inception 2007 + 12m lookback)").
- The signal additionally needs 13 month-ends for `pct_change(12)`;
  month-ends before that emit zero rows (warmup).
- `min_history_months = 15` (class parameter).
- **Panel contract:** no `prepare_panel` override — the runner's
  default panel contract applies. `run(S)` applies the base
  `strip_until_all_tickers_valid(S)` (first date on which all three
  tickers are valid), then `run_daily_direct`.
- **Doc gap (flagged, not a code bug):** the docstring's DRAWDOWN
  ANATOMY section reads "needs review — populate from a validation
  run." No drawdown episodes are documented in the file.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly — the single-asset position is
  re-decided at every month-end and held all month.
- **Signal → execution:** month-end M signal → held month M+1,
  effective from the next trading day via Convention A. `main()` uses
  the same `B.shift(1)` convention.

## 9. Worked example

At month-end M = 2022-12-30: 12m total returns SPY = −18.2%, IEF =
−14.6%, BIL = +1.6%. Excess: es = −19.8% < 0, eb = −16.2% < 0 →
falls to the else branch → **100% BIL** for January 2023 (the joint
stock/bond drawdown case: both excess negative → cash, which earns
nothing but avoids the drawdown). At M = 2019-12-31: es = +28.9% >
0, eb = +12.4% > 0 → **100% SPY** for January 2020.

## 10. Reference results (for validation, not for fitting)

- No strategy-level CAGR/Sharpe/MaxDD figures are quoted in the
  docstring (DRAWDOWN ANATOMY is "needs review"). Validation figures
  live in `data/paper_algorithm_map.csv` (search this filename — has
  the file's result vs the source's claimed result) and
  `data/final_summary_report.csv` (full library run). `main()` prints
  a live-`yfinance` validation (2007-01-01 → latest) but does not
  store it.
- AllocateSmartly's claimed backtest (for context): from 1954, net of
  costs — "beat buy & hold while reducing the worst drawdowns; low
  correlation diversifier."

## 11. Known deviations from the source

Per the docstring: "none material." Flagged assumptions: A1 (cash =
BIL per spec); A2 (real-ticker start ~2008 vs AllocateSmartly's 1954
index-data backtest).

## 12. Pseudocode

```
INPUT: daily closes for SPY, IEF, BIL (panel stripped to all-valid)
prices_m = last valid row of each calendar month
ret12 = prices_m.pct_change(12)
es = ret12[SPY] - ret12[BIL];  eb = ret12[IEF] - ret12[BIL]
for each month-end M:
    if isnan(es[M]) or isnan(eb[M]): B[M] = 0 (warmup)
    elif es[M] > 0 and eb[M] > 0: B[M, SPY] = 1
    elif es[M] < 0 and eb[M] > 0: B[M, IEF] = 1
    else:                         B[M, BIL] = 1
B_d = B forward-filled from month-ends to daily (union index)
# Convention A: decision at M effective from next trading day
assert every nonzero row sums to 1.0 (1e-10) else RuntimeError
daily return: r(d) = B_d.shift(1)(d) . (X(d) - 1)
```
