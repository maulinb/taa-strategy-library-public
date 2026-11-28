# Implementation Spec — Permanent Portfolio (Gave)

**File:** `strategy_permgave.py` (class `PermanentPortfolioGave`)
**Source:** Charles Gave, "Permanent Portfolio (Gave)", via BestFolio
(published Aug 25, 2026):
https://bestfolio.app/strategies/permanent-portfolio-gave; BestFolio
batch post https://bestfolio.app/blog/five-new-strategies-september-2026.
**Replication status:** verified replication — fully specified; no
deviations.
**Spec scope:** the single registry mode `gave_standard`.

## 1. Modes

| Mode | Rule |
|---|---|
| `gave_standard` | Always 1/3 SPY + 1/3 BIL; the remaining third is GLD when the month-end GLD/IEF ratio exceeds its 84-month moving average, else IEF |

Per-mode parameter table (from `PERMGAVE_MODE_REGISTRY`):

| Mode | `tickers` | `third` | `ratio_ma_months` |
|---|---|---|---|
| `gave_standard` | `{equity: SPY, cash: BIL, gold: GLD, bond: IEF}` | 1/3 | 84 |

## 2. Universe (exact tickers and roles)

| Role | Ticker | Notes |
|---|---|---|
| `equity` | SPY | permanent 1/3 sleeve |
| `cash` | BIL | permanent 1/3 sleeve |
| `gold` | GLD | regime sleeve: held when GLD/IEF ratio > 84m MA |
| `bond` | IEF | regime sleeve: held otherwise; also the warmup parking asset |

`investable = sorted({SPY, BIL, GLD, IEF})`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for SPY, BIL, GLD, IEF (Yahoo).
- **Signal calendar:** month-end closes (last observed trading day of
  each calendar month).
- **Regime input:** month-end GLD/IEF ratio and its 84-month simple
  moving average, computed on `signal_prices` (see §14 for the
  pre-strip caveat).

## 4. Signal computation (per month-end T)

1. `ratio(T) = GLD(T) / IEF(T)` on month-end closes.
2. `ratio_ma(T) = mean(ratio over trailing 84 month-ends)`.
3. `gold_regime(T) = ratio(T) > ratio_ma(T)` — strict greater-than.
   NaN while the MA is warming up.
4. Weights row at T: `SPY = 1/3`, `BIL = 1/3`, and the third sleeve:
   - `gold_regime` True → `GLD = 1/3`;
   - `gold_regime` False → `IEF = 1/3`;
   - `gold_regime` NaN (warmup) → `IEF = 1/3` (parked in bonds;
     these rows predate the track-record start).
5. Every monthly row sums to exactly 1.0 (hard `RuntimeError` at
   atol 1e-10 otherwise).

## 5. Portfolio construction

- Fully invested at all times (no timing out of the market — the only
  "timing" is which asset fills the third sleeve).
- Daily mapping: `B_d = monthly_weights.reindex(combined).ffill()
  .shift(1).reindex(px.index)` — note the **internal `.shift(1)`** (see
  §9).

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Gold vs bond regime | Strict `ratio > ratio_ma`; equality → IEF (bond regime) |
| Warmup (MA NaN) | Third sleeve parked in IEF |

## 7. Not applicable

No recession gate.

## 8. Warmup, validity, and start of track record

- Class-level warmup: `min_history_months = ratio_ma_months + 1 = 85`.
- `compute_valid_start_date`: first date where every holding has valid
  data. `_ratio_valid_start`: first month-end where the 84-month ratio
  MA is valid — needs `ratio_ma_months + 1 = 85` monthly ratio
  observations on the signal panel.
- Track-record start = max(all-ticker first-valid, ratio-MA valid
  start). Real ETF data: GLD starts Nov 2004, so the 84m MA is first
  valid ~Dec 2011 on the untrimmed panel (see §14 for the runner-path
  caveat).

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at month-end closes.
- **Signal → execution:** `run_daily_direct` applies an **internal
  `.shift(1)`** on the daily index after ffill — the month-end T
  weights take effect on the next trading day. The runner then applies
  its own `B.shift(1)` on top, so under the runner the position is
  effectively T+2 — **one trading day later than Convention A (T+1)**,
  which the Oct-13 cleanup established for peer strategies by removing
  their internal shifts. This file kept its internal shift; the
  docstring's "positions applied to the NEXT month (no lookahead)"
  describes the T+1 mapping, not the T+2 the runner produces. Flagged
  as a deviation from Convention A (follow the code: internal shift
  present).
- `main()` mirrors the runner: `rets = (res.B.shift(1) * (res.X-1))`.

## 10. Worked example

At month-end T, GLD/IEF = 1.42 vs 84m MA = 1.31 → gold regime:
SPY 1/3, BIL 1/3, GLD 1/3, IEF 0 — effective the next trading day
(T+2 under the runner's additional shift). If the ratio were 1.25 <
1.31 → IEF 1/3 instead of GLD.

## 11. Reference results (for validation, not for fitting)

From the file docstring (2026-10-10 validation):

- **Ours:** **7.51% CAGR / 0.9922 Sharpe / −13.81% MaxDD**,
  2011-11-30 → 2026-10-08.
- **BestFolio card** (with stand-ins back to 1992): 7.86% CAGR,
  −23.03% max drawdown, 1992-02-28 → 2026-10-07.

Note the window mismatch: the card uses stand-in data back to 1992;
ours is real-ETF-only from the ratio-MA valid start.

## 12. Known deviations from the source

None — fully specified; real-data window starts ~2011 (GLD 2004 +
84m MA warmup) vs the card's 1992 stand-in window.

## 13. Pseudocode

```
INPUT: daily adjusted closes for SPY, BIL, GLD, IEF
Pm = month-end closes
ratio = Pm[GLD]/Pm[IEF]; ratio_ma = ratio.rolling(84).mean()
for each month-end T in Pm:
    w = {SPY: 1/3, BIL: 1/3, GLD: 0, IEF: 0}
    if ratio[T] > ratio_ma[T]: w[GLD] = 1/3
    else:                      w[IEF] = 1/3     # incl. warmup NaN
    assert sum(w) == 1.0
    emit w for T
start = max(first all-ticker-valid date, first valid ratio_ma date)
B_d = monthly weights ffill'd to daily, then .shift(1)   # internal T+1
px restricted to >= start; X_d = pct_change gross returns
runner: rets = (B.shift(1) * (X-1)).sum(axis=1)          # +1 day -> T+2
```

## 14. Panel contract

The strategy does **not** override `Algo.prepare_panel` — the runner's
default (trim to the common valid period) applies before `run(S)` is
called. **AMBIGUITY (follow the CODE):** `run()` passes its input `S`
as `signal_prices` to `run_daily_direct` with the comment "Pass the
pre-strip panel so the 84-month GLD/IEF ratio MA uses its full history
(both predate BIL)". But the runner already applied the default trim
(`prepare_panel`) before calling `run()`, so `S` is **not** pre-strip
under the runner — the 84m MA warmup restarts at the trim date. The
docstring's claim ("the ratio MA is computed on pre-strip history so
no signal history is wasted", window begins 2011-11-30) holds only on
the standalone path, not the runner path. Under the runner, BIL
(2007-05-30) binds the trim and the first valid ratio-MA signal lands
≈84 months later (~2014-06-30), not 2011-11-30. To honor the documented
intent, the strategy would need to override `prepare_panel` to return
the panel untrimmed.

## 15. Notes for builders

- `DATA_SOURCES`: yahoo `[BIL, GLD, IEF, SPY]`; no parquet/csv.
- `PRICE_TYPE = "absolute"`.
