# Implementation Spec — Carter "The 12% Solution" (2017)

**File:** `strategy_carter12.py` (class `Carter12`)
**Source:** David Alan Carter, "The 12% Solution" (CreateSpace, Sep 2017).
Rules reconstructed from secondary summaries (Jason Kelly's shepherd.com
review; the DividendGrowthForum thread); no copy of the book's text was
used.
**Replication status:** LABELED RECONSTRUCTION (never verified against the
book itself).
**Spec scope:** the `Carter12` class and its single registry mode
`carter12`.

## 1. Modes

| Mode | Equity sleeve (60%) | Bond sleeve (40%) | Cash trigger |
|---|---|---|---|
| `carter12` | Top-1 of SPY/QQQ/IWM/MDY by 3m momentum; → SHY if all four 3m momentums < 0 | Top-1 of TLT/JNK by 3m momentum (no cash trigger) | All-four-negative → 60% to SHY |

Parameters (single config):

| Parameter | Value |
|---|---|
| `MOM_MONTHS` | 3 (calendar months, on month-end closes) |
| `EQ_W` / `BOND_W` | 0.60 / 0.40 |
| `COST_BPS` | 0.0002 (2 bps on traded value — our assumption; the book's numbers are gross) |
| `min_history_months` | 6 |
| Ticker roles | `equity1..4` = SPY/QQQ/IWM/MDY, `bond1..2` = TLT/JNK, `cash` = SHY |

## 2. Universe (exact tickers and roles)

**Equity candidates:** `SPY` (large-cap), `QQQ` (Nasdaq-100), `IWM`
(small-cap), `MDY` (mid-cap). **Bond candidates:** `TLT` (long Treasury),
`JNK` (high-yield). **Cash parking:** `SHY` (1–3y Treasury, equity-leg
trigger only). `required_tickers()` returns all seven; a missing column in
the price panel raises `ValueError` (fail loudly).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (total return). Standalone:
  `data/taa_prices.csv` via `_load_prices()`; in the library, the runner
  panel (`run(S)` → `run_daily_direct(S)`).
- **Calendar cleaning (strategy-side, always applied):** keep trading days
  only (`dayofweek < 5`); then `dropna(how="all")` to remove stub rows
  (weekends/holidays/future dates) where the whole universe is NaN. Without
  this, `pct_change` zeroes multi-day returns spanning holidays, which
  flattered this backtest by ~1pp CAGR / ~4pp MaxDD in testing. Most library
  strategies do NOT do this — cross-strategy comparisons are not apples to
  apples.
- **Signal calendar:** the last tradable row of each calendar month
  (`groupby(period("M")).tail(1)` on rows with any valid price).
- **Momentum:** 3-month momentum on month-end closes, PIT:
  `mom = mc / mc.shift(3) − 1` (calendar months; a 63-trading-day lookback is
  materially identical per the file).

## 4. Signal computation (per signal date T = month-end)

Let `m_i(T)` be the 3m momentum of ticker i at T.

1. If any of the six ranked ETFs (4 equity + 2 bond) has NaN momentum, or
   SHY's close is not finite → **no weights** that month (no zero-fill).
2. **Cash trigger (spec phrasing):** `all four equity momentums < 0`
   (strict). If true → equity pick = SHY. (Alternate phrasing from a
   secondary summary — "none of the four outperform SHY's 3m momentum" — is
   computed as a diagnostic only; `__main__` reports the months where the two
   phrasings disagree.)
3. Otherwise the equity pick is `argmax` of the four equity momentums.
4. The bond pick is `argmax` of TLT/JNK momentums — **no cash trigger on the
   bond leg** ("no cash trigger is needed for the hedge trade").

## 5. Portfolio construction (per signal date T)

- `w[equity_pick] = 0.60`, `w[bond_pick] = 0.40`, all else 0.
- Weights are asserted to sum to 1.0 (atol 1e-10) on every active month;
  violation raises `RuntimeError`.
- **Costs:** turnover = `B_s.diff().abs().sum(axis=1)/2` where
  `B_s = B_d.shift(1)`; portfolio return =
  `(B_s·(X_d − 1)).sum(axis=1) − turnover × 0.0002`. (This costed return
  series is stored as `res.port_rets_`.) **Cost policy (explicit,
  2026-11-14):** 2 bps on traded value is our assumption; the book's
  numbers are gross. The cost was always in the honest engine — the
  runner previously recomputed from plain X and never saw it. X is
  now FILL-AWARE (#177 pattern): the exact costed honest daily return
  is encoded uniformly into X, so the runner's `(B.shift(1)*(X-1))`
  reproduces the honest costed equity to machine precision (verified:
  max daily-return difference 0.0, terminal ratio 1.000000).
  `res.execution = "open"`; `res.equity_net` carries the honest costed
  equity; `res.n_cash_mismatch_days = 0`.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Winner-take-all picks | `idxmax` — first column in universe order wins exact ties (order: SPY, QQQ, IWM, MDY, TLT, JNK, SHY) |
| Cash trigger | Strict `< 0` on all four; a 0.0 momentum does NOT trigger |
| Missing momentum | Month skipped (no weights), not defaulted |

## 7. Gates/filters

The all-four-negative cash trigger (§4) on the equity leg only. No other
gates, no volatility filter, no bond-leg defense.

## 8. Warmup, validity, and start of track record

- **Warmup:** no weights before the first month-end with full 3m momentum
  for all six ranked ETFs. JNK's price history starts Dec 2007 (Yahoo
  adjusted), so the first tradeable signal is **2008-03-31** (positions
  effective next trading day). Pre-history months are trimmed
  (`B.loc[first_r:]`).
- **Panel contract:** DEFAULT — the runner trims to the common valid period
  (JNK's Dec-2007 inception binds). The 3-month momentum needs only 4
  month-end closes, all of which lie after the trim date, so the pre-trim
  destroys **no** history the signal needs (bucket (a) — benign). No
  `prepare_panel` override; none needed.
- Class-level `min_history_months = 6`.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly — fully rebalanced every month on the
  signal calendar (2–4 trades by construction).
- **Signal → execution:** Convention A. `res.B` holds the weights **decided**
  at each month-end close (unshifted); the single execution lag is applied in
  returns (`B_d.shift(1)`), so positions earn returns from the **next
  trading day**. Exactly one shift anywhere — no double-shift. (The
  strategy's internal `port_rets_` applies the same single shift; the runner
  applies its own.)
- Between signals, target weights are forward-filled daily; no intra-month
  trading.

## 10. Worked example

At month-end T, 3m momentums: SPY +4.1%, QQQ +7.8%, IWM −2.0%, MDY +1.5%,
TLT +3.2%, JNK +5.9%.

- Cash trigger? Not all four equity momentums are negative (three are
  positive) → no trigger.
- Equity pick: QQQ (highest, +7.8%) → w_QQQ = 0.60.
- Bond pick: JNK (+5.9% > +3.2%) → w_JNK = 0.40.
- Portfolio: 60% QQQ / 40% JNK, effective next trading day.

If instead all four equity momentums were negative (e.g. −3%, −8%, −1%,
−5%): equity leg → 60% SHY; bond leg still picks max(TLT, JNK) for 40%.

## 11. Reference results (for validation, not for fitting)

**Nov 14, 2026 worktree trial, post fill-aware-X fix** (data through
2026-11-13; honest = runner, max daily-return difference 0.0):

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `carter12` | 2008-03-31 → 2026-11-13 | **11.82%** | **1.03** | **−20.48%** |

Runner-before (Nov 11, 2026 full run, close-to-close X, cost
invisible to the runner): 11.92% / 1.04 / −20.40%. The 0.10pp
CAGR drop is the 2 bps turnover cost now reaching the runner.
Consistent with the strategy-side validation (holiday rows dropped, single
shift, 2 bps): 12.06% / 1.03 / −20.48% full-window to 2026-10-09; book-window (to
2017-09-30) 14.13% vs the book's ~12%/yr claim; 2008 (from first signal)
+9.13% vs SPY −30.32%; Great Recession MaxDD −11.39%; 2020 +36.93%.
Without the holiday-row drop the same code prints 13.11% / 1.17 / −16.59% —
the ~1pp gap is the zeroed holiday-spanning returns (§3).

## 12. Known deviations from the source

1. **Labeled reconstruction** from secondary summaries; the "all four
   negative" trigger phrasing varies between summaries (diagnostic counts
   the disagreements — rare, so the reconstruction is robust).
2. **Window:** JNK's Dec-2007 inception forces a Mar-2008 start; the book's
   10-year window starts a few months earlier.
3. **Costs:** 2 bps on turnover is our assumption; book figures are gross.
4. **Holiday-row drop** (§3) is our choice and flatters vs the raw panel
   most library strategies use (~+1pp CAGR).

## 13. Pseudocode

```
INPUT: daily adjusted closes for SPY,QQQ,IWM,MDY,TLT,JNK,SHY
px = panel[trading days only].dropna(how="all")     # drop holiday stub rows
M  = last valid row of each calendar month          # signal dates
mc = px.loc[M];  mom = mc / mc.shift(3) - 1         # 3m momentum, PIT
for each T in M:
    if any NaN among the 6 ranked moms at T, or SHY close not finite:  emit zero weights; continue
    eq = moms of SPY,QQQ,IWM,MDY at T;  bd = moms of TLT,JNK at T
    eq_pick = SHY if all(eq < 0) else argmax(eq)     # strict < 0; ties -> first in universe order
    bd_pick = argmax(bd)                             # no cash trigger on the bond leg
    w[eq_pick] = 0.60; w[bd_pick] = 0.40
    assert sum(w) == 1.0
    emit w as signal-date weights for T              # Convention A: runner's shift(1) executes next trading day
trim pre-history before the first non-zero month; ffill monthly weights to daily
portfolio return: (B_d.shift(1) * (X_d - 1)).sum(axis=1) - turnover*0.0002,
    turnover = B_d.shift(1).diff().abs().sum(axis=1)/2
```
