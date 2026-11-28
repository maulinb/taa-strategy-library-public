# Implementation Spec — Dividend & Growth Allocation (DGA)

**File:** `strategy_dga.py` (class `DividendGrowthAllocation`)
**Source:** Paul Choi (2023), "Dividend & Growth Allocation"
(AllocateSmartly). No paper figure on file.
**Replication status:** verified replication.
**Spec scope:** the `DividendGrowthAllocation` class and its single
registry mode (`dga`).

## 1. Modes

| Mode | Offensive | Defensive | Crash triggers |
|---|---|---|---|
| `dga` | QQQ vs SCHD (momentum) | top-1 of BIL/TLT/DBC, else 100% BIL | TIP 12m-SMA canary; S&P 500 div yield < 1.6%; yield-curve inversion 7–15m ago |

Single mode. Registry declares the `cash: BIL` and `canary: TIP` roles;
offensive (`["QQQ", "SCHD"]`) and defensive (`["BIL", "TLT", "DBC"]`)
defaults live in `__init__`.

## 2. Universe (exact tickers and roles)

| Role | Ticker | Description |
|---|---|---|
| offensive | `QQQ` | Nasdaq 100 (growth leg) |
| offensive | `SCHD` | Dow Jones U.S. Dividend 100 (dividend leg) |
| defensive | `BIL` | 1–3m T-Bills (also the cash fallback) |
| defensive | `TLT` | 20-year Treasuries |
| defensive | `DBC` | Commodities |
| `canary` | `TIP` | US Treasury Inflation-Linked Bond ETF (crash canary) |
| `cash` | `BIL` | Ultimate fallback (100% when nothing qualifies) |

Note: the file's prose header says "PDBC (commodities)" in the defensive
universe, but the code's default is `defensive=["BIL", "TLT", "DBC"]` — the
code's DBC governs. `DATA_SOURCES` also lists SPY and VFINX (benchmark /
dividend-yield fallback inputs).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (Yahoo `auto_adjust=True`) for
  QQQ, SCHD, TIP, BIL, TLT, DBC. Monthly series = last daily close of each
  calendar month (`resample("ME").last()`), forward-filled.
- **Dividend yield** (monthly, ratio units): FRED `M1346BUSM156NNBR`
  (percent → divided by 100 when median > 1.0), resampled to month-END
  labels, tz-naive; fallback = VFINX trailing-12-month dividends / price via
  yfinance (the old monthly Dividends/Close fallback was wrong — fixed
  2026-10-15). Loaded via `_default_div_yield()`; the runner may inject its
  own series through its bespoke block.
- **Yield curve** (monthly, FRED percent units): `TB3MS − GS10`, month-end
  labels, tz-naive (the old month-start labels never matched month-end
  lookups — fixed 2026-10-15).
- **Warmup loop:** `for date in monthly.index[15:]` — the first 15 calendar
  month-end labels are skipped (needs 12m + buffer).
- `run()` strips the panel via `strip_until_all_tickers_valid` before
  `run_daily_direct`; `div_yield`/`yield_curve` default to the FRED loaders
  when not passed.

## 4. Signal computation (per signal date T)

T is a calendar month-end label (the signal is executed on the last *trading*
day of that month — see §9). All three crash triggers are evaluated; **any
one firing → defensive month**.

**Trigger 1 — dividend yield:** `dy_overbought = div_yield(T) < 0.016`
(S&P 500 yield below 1.6% = overbought). If T is missing from the yield
index → False.

**Trigger 2 — yield-curve inversion:** for each lag L in 7..15 months:
if `yield_curve(T − L months) < −0.5` → inversion fired. The threshold is
**−0.5 in FRED percent units = 50bp of inversion** (a 2026-10-15 fix
corrected the old −0.005, which fired on any inversion deeper than 0.5bp).
Any single inverted month in the 7–15m-ago window suffices.

**Trigger 3 — TIP canary:** `canary_bear = TIP(T) < mean(TIP over trailing
12 month-ends including T)`. Strictly below the 12-month SMA. If fewer than
12 TIP month-ends exist through T → 100% cash that month.

**Regime:** `defensive_mode = dy_overbought or inv_flag or canary_bear`.

**Offensive selection (no trigger):** score each of QQQ, SCHD by the
1-3-6-9-12 momentum score `r1 + r3 + r6 + r9 + r12` (a SUM of the five
horizon returns, equally weighted — not an average). Requires ≥13 monthly
observations, else 100% cash. **100% to the top scorer** (`idxmax`); NaN
scores dropped; empty → cash.

**Defensive selection (trigger fired):** rank BIL/TLT/DBC by 6-month return
(`pct_change(6).iloc[-1]`); requires ≥7 monthly observations, else cash.
Take the top-1; then the **absolute-momentum check**: if the winner's last
close < its trailing 6-month SMA → 100% BIL (cash), else 100% the winner.

## 5. Portfolio construction (per signal date T)

- Exactly one 100% position each live month: the offensive winner, the
  defensive winner, or BIL. No blending, no partial weights.
- The fixed-shares daily engine (§9) converts monthly targets into drifted
  daily weights; a zero-weight signal month holds the existing position
  (never liquidates to zero — a zero target with the old engine collapsed
  wealth to 0, fixed 2026-10-12).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Momentum ranking | `idxmax` — first in column order on exact ties (QQQ before SCHD) |
| Defensive 6m ranking | `idxmax` — first in list order on ties (BIL, TLT, DBC) |
| Canary | Strict `<` vs 12m SMA; equality stays offensive |
| Defensive absolute check | Strict `<` vs 6m SMA; equality holds the winner |
| Div-yield trigger | Strict `< 0.016`; missing date → False |
| Inversion trigger | Strict `< −0.5` (percent units); any of lags 7–15 |
| Missing data in selection | Falls back to 100% BIL (never a partial/NaN row) |

## 7. Crash-protection triggers (detail)

The three triggers are deliberately heterogeneous — a valuation trigger
(div yield), a macro trigger (curve inversion with a 7–15 month lead
window), and a market trigger (TIP absolute momentum). Units matter:

- Div yield is in **ratio** units (0.016 = 1.6%); the FRED series arrives in
  percent and is divided by 100.
- The yield curve is in **FRED percent units** (2.5 = 2.5%); the inversion
  threshold −0.5 is in the same units (50bp). The ratio-unit −0.005 bug
  (2026-10-15, issue #191) made the gate ~100× too sensitive; corrected to
  −0.5 added +2.84pp CAGR on 2013-04-30→2026-10-15 (12.09% → 14.93%).
- The inversion lookback (7–15 months) encodes the empirical lead time of
  inversions before recessions — an inversion 6 or 16 months ago does NOT
  fire the gate.

## 8. Warmup, validity, and start of track record

- **Warmup:** the signal loop starts at the 16th calendar month-end of the
  (stripped) panel; offensive selection needs 13 monthly observations, the
  canary 12, defensive 7. `min_history_months=15`.
- The track record starts at the first non-zero rebalance: **2013-01-31**
  in the reference data (SCHD launched Oct 2011; the strip binds on SCHD
  inception, +15 months).
- **Panel contract (Oct 18, 2026):** DEFAULT — trim to the common valid
  period. The runner's pre-trim binds on SCHD's inception (Oct 2011), which
  is exactly the binding date of the strategy's own
  `strip_until_all_tickers_valid` and of the offensive selection (SCHD has
  no history before it exists). The macro inputs are self-loaded from FRED
  and unaffected by the panel trim; the 12-month momentum/SMA windows at
  the first live signals need only post-trim history. No warmup history is
  destroyed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. Each calendar month-end label in
  `B_m` is mapped to the **actual last trading day** of that calendar
  month, derived from the price index (`td_of_month`); only month-ends
  with non-zero target weights become rebalance events. (A 2026-10-12 fix:
  comparing trading days to calendar month-end labels silently skipped
  ~30% of rebalances when month-end fell on a weekend.)
- **Execution engine — fixed shares (differs from Convention-A B_d):**
  on each rebalance day, shares = (target weight × current value) / price;
  between rebalances, shares are held constant and the *reported* daily
  weights drift with prices (`B_d = shares×price / value`). The engine's
  own return series uses `B_d.shift(1)` internally (one-day lag). The
  returned `AlgoResult` carries the drifted B_d and X_d from the first
  rebalance date; `res._equity` holds the engine's equity curve.
- **No lookahead:** the signal uses closes through the rebalance day; the
  position earns returns from the next trading day.

## 10. Worked example

Suppose at month-end T (no trigger fired): QQQ's 1/3/6/9/12 returns are
+2/+5/+9/+14/+21 (score 51), SCHD's are +1/+3/+5/+8/+12 (score 29) →
**100% QQQ** next month. Suppose instead the div yield printed 1.4%
(< 1.6%) → defensive: 6m returns BIL +2.5%, TLT −4%, DBC +8% → top-1 DBC;
DBC's last close vs its 6m SMA: above → **100% DBC**; below → **100%
BIL**. If the curve was inverted (−0.8) 10 months ago, the same defensive
branch fires even with a normal div yield.

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv` — Oct 17, 2026 full-library run
(runner path, window 2013-01-31 → 2026-10-16):

- `dga`: **14.76% CAGR / 0.90 Sharpe / −24.29% MaxDD**

Docstring trail (standalone, yfinance + FRED cache, 2013-04-30→2026-10-15):
0.76%/0.49/−2.50% (broken yield inputs) → 12.09%/0.84/−24.72% (inputs
fixed) → **14.93%/0.91/−24.29%** (inversion threshold −0.005 → −0.5).
The CSV's 14.76% is the same code on the runner path with the slightly
earlier start. No paper figure on file for comparison.

## 12. Known deviations from the paper / write-up

1. **PDBC vs DBC:** the file's prose says PDBC; the code trades DBC.
   Replicate the code.
2. **Execution:** fixed-shares daily engine with T+1 effect (library
   convention); the write-up's execution description is coarser.
3. **Div-yield fallback:** VFINX trailing-12m dividends/price when FRED
   `M1346BUSM156NNBR` is unavailable (documented choice).
4. **FRED vintage:** the cache holds latest vintages, not as-published —
   mild lookahead via revisions (flagged).

## 13. Pseudocode

```
INPUT: daily closes P for QQQ,SCHD,TIP,BIL,TLT,DBC; monthly div_yield (ratio); monthly yield_curve (%, TB3MS-GS10)
MTH = calendar month-end closes (resample ME, ffill)
for each month-end T in MTH[15:] (chronological):
    dy_hit  = div_yield(T) < 0.016  (False if T missing)
    inv_hit = any(yield_curve(T - L months) < -0.5 for L in 7..15)
    tip_bear = TIP(T) < mean(TIP[T-11..T])  (needs 12 obs; else 100% BIL)
    if dy_hit or inv_hit or tip_bear:                       # defensive
        cands = 6m returns of BIL,TLT,DBC  (needs ≥7 obs; else 100% BIL)
        win = argmax(cands)
        emit 100% BIL if P_win(T) < mean(P_win[T-5..T]) else 100% win
    else:                                                    # offensive
        score[i] = r1+r3+r6+r9+r12 for i in {QQQ,SCHD}  (needs ≥13 obs; else 100% BIL)
        emit 100% argmax(score)
# Execution — fixed shares:
for each calendar month-end label with non-zero target: rebal[ last trading day of that month ] = target
shares = 0; on each rebal day: shares = (target × value)/price
daily B_d = shares×price/value (drifted); position effective next trading day
portfolio daily return: r(d) = Σ_i B_d[i](d-1) × (P_i(d)/P_i(d-1) − 1)
```
