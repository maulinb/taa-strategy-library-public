# Implementation Spec — Excess Earnings Yield Dynamic (Elm Wealth)

**File:** `strategy_eydynamic.py` (class `ExcessEarningsYieldDynamic`)
**Source:** White & Haghani (Elm Wealth) (2024), "Excess Earnings Yield
Dynamic" via AllocateSmartly,
https://allocatesmartly.com/excess-earnings-yield-dynamic-valuation-strategy/
(based on White & Haghani, "Man Doth Not Invest by Earnings Yield Alone";
CAPE data via Professor Shiller: shillerdata.com).
**Replication status:** verified replication (AllocateSmartly's public
specification — fully specified).
**Spec scope:** the `ExcessEarningsYieldDynamic` implementation and both
modes in `EEY_MODE_REGISTRY`.

## 1. Modes

| Mode | `with_momentum` | Rule |
|---|---|---|
| `eey_valuation` | False | Monthly Merton SPY/TIP split on excess earnings yield (valuation only) |
| `eey_momentum` | True | Same + the ±2% momentum overlay on inflation- and risk-premium-discounted 12m SPY closes |

Both modes share universe, CAPE/TIPS sourcing, and execution; the momentum
overlay is the only difference.

## 2. Universe (exact tickers and roles)

Per the Oct 10, 2026 ticker-role convention, roles live in the registry:

- `stocks` = **SPY**.
- `tips` = **TIP**.

`investable = all_assets = [SPY, TIP]`. No cash/T-bill third option — when
both stocks and TIPS fall (e.g. 2022) the strategy suffers. Missing either
ticker → `ValueError`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return (adjusted) closes for SPY and TIP.
- **CAPE:** `data/shiller_cape_monthly.csv` (Shiller ie_data.xls P/E10
  column; the file vintage runs through 2023-09 — refresh by
  re-downloading ie_data.xls and rebuilding the CSV). Loaded in
  `from_registry`; missing → `ValueError("EEY needs CAPE data")`.
- **Real TIPS yield:** FRED **DFII10** (10Y TIPS constant maturity),
  month-end value / 100, forward-filled (A2). Missing → `ValueError`.
- **CPI:** FRED **CPIAUCSL**, month-end, forward-filled (A5; momentum mode
  only).
- **Point-in-time CAPE (A1):** at month-end T, use the latest quarter-end
  (Mar/Jun/Sep/Dec) with quarter-month ≤ T_month − 3 (e.g. end-Jan → prior
  Sep; end-Apr → prior Dec) — the 3+ month lag prevents lookahead (AS's
  own addition). The exact quarter-end value must exist in the CAPE series
  (no stale-data reuse past the end of the CAPE file); otherwise the signal
  is NaN.
- **Signal calendar:** final trading day of each month.

## 4. Signal computation (per signal date T)

**Step 1 — inputs.**
cape_q(T) = quarter-end CAPE per A1 (NaN if unavailable or ≤ 0 → skip).
ty(T) = month-end DFII10/100 (NaN → skip).

**Step 2 — excess earnings yield.**
EEY(T) = 1/cape_q(T) − ty(T).

**Step 3 — momentum overlay (`eey_momentum` only, A3).**
Take the 12 most recent dividend-adjusted month-end SPY closes TR_{T−i},
i = 0…11. Discount each for inflation and a constant 4%/yr risk premium:
D_i = TR_{T−i} / (CPI_T / CPI_{T−i}) / 1.04^(i/12).
bump = +0.02 if D_0 > mean(D_0…D_11), else −0.02.
EEY(T) ← EEY(T) + bump. (Fewer than 12 closes or any NaN CPI → bump is
NaN → the month is skipped.)

**Step 4 — Merton rule (A4).**
w_SPY(T) = clip( EEY(T) / (2 × 0.182), 0.0, 1.0 ),
w_TIP(T) = 1 − w_SPY(T).
The divisor uses the constant 0.182 exactly as published (0.18 in the
paper's footnote; AS uses 0.182 in the formula).

## 5. Portfolio construction (per signal date T)

- Two legs only: w_SPY as computed, remainder to TIP.
- **Missing-signal policy:** the monthly weight frame is initialized with
  NaN (not 0.0) — months without a valid signal forward-fill the LAST
  valid allocation in `run_daily_direct` (deliberate: avoids blank white
  space in plots). Pre-first-signal months remain 0.0 after `fillna`.
- **Trailing stale-data guard:** the CAPE file ends 2023-09, so signals
  stop ~Feb 2024. The monthly frame is truncated at the last valid signal
  month, and the track record is cut at last_sig + 1 month (the signal's
  holding month) — the last allocation is never forward-filled past its
  holding month.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Momentum overlay equality | D_0 > mean → +2%; equality (or below) → −2% (strict `>`) |
| Merton clamp | Hard clip to [0, 1] (inclusive) |
| Missing CAPE quarter / TIPS yield | Month skipped (NaN → forward-fills last valid allocation) |
| Weight sums | Active rows sum to 1.0 (checked to 1e-6; hard `RuntimeError`) |

## 7. Momentum overlay anatomy

The overlay answers "is the recent discounted price above its own
12-month discounted average" — a slow absolute-momentum check on
real (CPI-deflated) SPY total return with a 4%/yr risk-premium haircut.
It shifts the excess earnings yield by ±200 bps BEFORE the Merton
division, so its weight impact is ±0.02/(2×0.182) = ±5.49pp of SPY
weight. It requires 12 month-ends of SPY and CPI history, which is why
`eey_momentum`'s track record starts ~11 months after `eey_valuation`'s.

## 8. Warmup, validity, and start of track record

- **Warmup:** `eey_valuation` needs 1 SPY month-end + a valid CAPE quarter
  + TIPS yield; `eey_momentum` needs 12 SPY month-ends for the overlay.
  `compute_valid_start_date` = max(first month with the required SPY
  month-ends, first month with CAPE-quarter + TIPS yield available).
  Class-level `min_history_months=13`.
- Reference data: `eey_valuation` first valid 2003-12-31; `eey_momentum`
  first valid 2004-11-30 (the 11-month overlay lag).
- **Panel contract (Oct 18, 2026):** DEFAULT — the runner may trim the
  price panel to the common valid period. The strategy self-strips to
  SPY/TIP validity (`run()` → `strip_until_all_tickers_valid`); the
  signal warmup lives on the external full-history series (CAPE CSV from
  Shiller, FRED DFII10/CPIAUCSL), not on the price panel; the 12-month
  SPY momentum warmup is post-trim by construction (trim binds on TIP,
  Dec 2002). Trimming destroys nothing the signal needs. No
  `prepare_panel` override; no code follow-up pending.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at the close of the final trading day.
- **Signal → execution:** Convention A — B holds decision-date weights
  (no inner shift; the comment in code cites the 2026-10-15 #170 fix);
  the runner's `B.shift(1)` applies the one-day execution lag. No
  intra-month trading; weights forward-filled daily (with the NaN
  forward-fill policy of §5).
- **Daily returns accounting:** r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1).

## 10. Worked example

`eey_valuation` at month-end T. Latest eligible quarter-end CAPE = 28.0
→ earnings yield 1/28 = 3.571%. Month-end DFII10 = 1.80% → ty = 0.0180.
EEY = 0.03571 − 0.01800 = 0.01771.
w_SPY = 0.01771 / (2 × 0.182) = 0.0487 → 4.87% SPY, 95.13% TIP.
`eey_momentum` with D_0 above its 12m discounted average: EEY = 0.03771 →
w_SPY = 10.36%, w_TIP = 89.64%. Effective next trading day, held all month.

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv` — the Oct 17, 2026 full-library run
(file written 2026-10-18). Both windows end 2024-03-29 (the CAPE
stale-data guard, §5):

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `eey_valuation` | 2003-12-31 → 2024-03-29 | 4.44% | 0.771 | −15.00% |
| `eey_momentum` | 2004-11-30 → 2024-03-29 | 4.60% | 0.794 | −14.88% |

(The file docstring's SOURCE block cites an older standalone run:
2.79%/0.60/−13.25% for 2004-01-02 → 2024-03-28, avg SPY weight 6.1% —
predates the trailing stale-data guard; use the CSV row as the current
baseline. AllocateSmartly's own 1973→ series is chart-only, no numbers to
match.)

## 12. Known deviations from the paper / write-up

1. **CAPE vintage:** Shiller file through 2023-09, so the window ends Mar
   2024 (AS's series runs from 1973).
2. **TIPS data quality (from the source):** US TIPS index data does not
   exist prior to 1997 — pre-1997 TIPS returns AND real yields are
   simulated ("extra-large grain of salt"). Our window uses real FRED
   DFII10 (from 2003) and real TIP (from 2002), so it starts ~2003.
3. **Merton divisor:** 0.182 exactly as published by AS (0.18 in the
   paper's footnote).
4. **SPY auto-adjusted closes** = dividend-adjusted prices; CPI = FRED
   CPIAUCSL month-end, forward-filled.

## 13. Pseudocode

```
INPUT: daily adjusted closes for [SPY, TIP]; CAPE monthly series (quarter-ends);
       FRED DFII10 (10Y TIPS real yield), FRED CPIAUCSL
strip P to first all-valid date of [SPY, TIP]
M = final trading day of each calendar month
for each month-end T in M:
    cape_q = latest quarter-end CAPE with quarter-month ≤ T_month − 3
             (exact quarter-end must exist in the series; else NaN → skip month)
    ty = month-end DFII10/100, ffill  (NaN → skip month)
    eey = 1/cape_q − ty
    if with_momentum:
        TR = last 12 month-end SPY closes ending at T   (need 12; else skip)
        D_i = TR_{T−i} / (CPI_T/CPI_{T−i}) / 1.04^(i/12), i = 0..11
        eey += +0.02 if D_0 > mean(D) else −0.02
    w_SPY = clip(eey / (2 × 0.182), 0, 1);  w_TIP = 1 − w_SPY
    emit w for T                                        # Convention A
# monthly frame starts NaN: months without signals ffill the last valid
# allocation; pre-first-signal months are 0.0; truncate the frame at the last
# valid signal month and cut the track record at last_sig + 1 month (§5)
# daily ffill; runner applies the one-day execution lag (B.shift(1))
portfolio daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```
