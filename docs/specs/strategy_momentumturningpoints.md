# Implementation Spec — Momentum Turning Points ("Simple" long-only adaptation)

**File:** `strategy_momentumturningpoints.py` (class `MomentumTurningPoints`)
**Source:** Christian L. Goulding, Campbell R. Harvey, Michele G. Mazzoleni
(2020), "Momentum Turning Points" (SSRN 3489539); AllocateSmartly's "Simple"
long-only adaptation (allocatesmartly.com/momentum-turning-points).
**Replication status:** verified replication of the **"Simple" adaptation** —
the paper itself is long/short; our long-only SPY/BIL mapping is the
AllocateSmartly adaptation, not the paper's portfolio.
**Spec scope:** the single registry mode `mtp_simple`.

## 1. Modes

| Mode | slow_months | fast_months | blend_a | Description |
|---|---|---|---|---|
| `mtp_simple` | 12 | 1 | 0.5 | AS "Simple": long-only SPY/BIL four-state system |

## 2. Universe (exact tickers and roles)

Registry `tickers` dict: `{equity: SPY, cash: BIL}`. The class reads
`self.equity`/`self.cash` from config; `investable = sorted({SPY, BIL})`
(alphabetical: `[BIL, SPY]` column order). Missing tickers → `ValueError`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for SPY and BIL (runner panel;
  `DATA_SOURCES["yahoo"] = [BIL, SPY]`).
- **Monthly closes:** last trading day of each calendar month
  (`groupby(period("M")).tail(1)` on rows with any data).
- **Monthly excess returns:** `excess_m = (SPY_m/SPY_{m-1} − 1) − (BIL_m/BIL_{m-1} − 1)`
  — SPY total return minus the BIL (T-bill proxy) return.
- **SLOW signal (12m):** `sig12 = excess.rolling(12).mean()` — the **arithmetic
  mean of the twelve individual monthly excess returns**, NOT the compounded
  12-month return (paper convention, explicitly flagged in code).
- **FAST signal (1m):** `sig1 = excess.rolling(1).mean()` (= the most recent
  month's excess).
- **Sign convention:** `>= 0` counts as the positive branch, matching the
  paper's "nonnegative" convention.
- **Signal at month-end M applies to month M+1** (no lookahead). Convention A:
  B is decision-aligned; the runner's `B.shift(1)` moves each decision to the
  next trading day. (Oct 13, 2026 note: an internal `.shift(1)` was removed —
  it had been double-lagging every monthly rebalance by a day.)
- **Warmup:** 12 monthly excess returns = 13 month-ends; `min_history_months =
  13`. No weights before both signals are valid (NaN state → zero row).

## 4. The four states and their allocations

| State | sig12 | sig1 | Paper w_MED | Our long-only mapping (A1) |
|---|---|---|---|---|
| Bull | ≥ 0 | ≥ 0 | +1 | 100% SPY |
| Correction | ≥ 0 | < 0 | 0 (flat) | 50% SPY + 50% BIL |
| Bear | < 0 | < 0 | −1 (short) | 100% BIL |
| Rebound | < 0 | ≥ 0 | 0 (flat) | 50% SPY + 50% BIL |

The 50/50 transition states preserve the paper's 0.5 blending magnitudes
(`w_MED = 0.5·w_SLOW + 0.5·w_FAST`, fixed `blend_a = 0.5`) inside a long-only
wrapper. Correction and Rebound are the paper's "flat" states; Bear is the
paper's "short" state mapped to cash.

## 5. Position sizing and rebalancing

- Monthly rebalance to the state-implied weights, whether or not the state
  changed.
- Weight invariant: every non-zero row sums to exactly 1.0 — verified twice
  (monthly and daily) to 1e-10; violation raises `RuntimeError` (hard error,
  not silent renormalize).
- `compute_valid_start_date` = max(first valid SPY date, first valid BIL date,
  first month-end with both signals); the daily track record is cut to start
  there (BIL inception 2007 → backtest starts ~2008).
- Daily: monthly weights forward-filled; no intra-month trading.

## 6. Costs

No explicit transaction-cost model.

## 7. Panel contract

Does NOT override `Algo.prepare_panel` → **default contract applies**: the
runner trims to the common valid period (`dropna(how="any")`) over SPY+BIL
before the strategy runs. Additionally `run()` applies
`strip_until_all_tickers_valid(S)`, and `run_daily_direct` enforces
`compute_valid_start_date` (≥252 daily observations per asset + 13 month-ends
of signal history). Warmup is panel-relative to the trimmed panel.

## 8. Reference results (for validation, not for fitting)

- **Paper fidelity target:** MED (a=1/2) Sharpe **0.51** (1969–2018,
  long/short on US Mkt-RF, Internet Appendix Tables D.1/D.2). Our long-only
  adaptation is **not directly comparable** — validate directionally. The
  file's `main()` includes a paper-exact long/short MED check
  (`w = {Bull:+1, Bear:−1, Correction/Rebound:0}`; Sharpe of `w_{t-1}·excess_t`
  on monthly excess) to measure against the 0.51 target on our data —
  see its printed output; the docstring records no single "our number."
- **Our long-only numbers are not recorded in the docstring** — the paper map
  row should have the measured figures; **re-run before quoting any number
  for `mtp_simple`**.
- BIL stands in for the T-bill risk-free rate (A2); backtest starts ~2008
  (BIL inception 2007) vs the paper's 1969.

## 9. Pseudocode

```
INPUT: daily adjusted closes px[SPY, BIL]
prices_m = last trading day of each month
excess = pct_change(SPY_m) − pct_change(BIL_m)
sig12 = excess.rolling(12).mean()     # arithmetic mean — paper convention
sig1  = excess.rolling(1).mean()
state = Bull       if sig12>=0 and sig1>=0
        Correction if sig12>=0 and sig1<0
        Bear       if sig12<0  and sig1<0
        Rebound    if sig12<0  and sig1>=0
        NaN (warmup) otherwise
weights: Bull → {SPY:1}; Bear → {BIL:1}; Correction/Rebound → {SPY:0.5, BIL:0.5}
# B decision-aligned at month-end; runner B.shift(1) → next-day execution
```

## 10. Known deviations / maintenance notes

1. **Long-only** (paper is long/short on Mkt-RF with w ∈ {−1,0,+1}).
2. **SPY/BIL data** instead of French factors; BIL as the RF proxy.
3. **Fixed a=1/2** instead of AllocateSmartly's walked-forward 5-year optimal
   blending weight (A3).
4. **Fixed 50/50 in Correction/Rebound** (the paper walks the blend weight
   forward on 5-year windows).
5. **SPY-only universe** per AllocateSmartly "Simple" (A4).
6. Docstring DRAWDOWN ANATOMY Mar-2020 episode is **inferred from state logic**
   (flagged "needs review"), not observed from a measured run.
