# Implementation Spec — Paul Novell's Bond UI1 (verified replication)

**File:** `strategy_bondui1.py` (class `BondUI1`)
**Source:** Paul Novell, investingforaliving.us — "Enhancing Returns of
TAA Bond Strategies" (Jul 2019), "Using Economic Indicators to Time the
Market" (May 2016), "Adding Zero-Yield Assets to TAA Bond Strategies"
(Aug 2019). AllocateSmartly member table: monthly, 8 assets traded, 30Y
5.4% CAGR / 0.49 Sharpe / −19.5% MaxDD (blog: "uses the US unemployment
rate to switch between a portfolio of either credit risk bonds, or US
government bonds/gold").
**Replication status:** verified replication of the public spec.
**Spec scope:** the two registry modes below.

## 1. Modes

| Mode | Risk-ON basket (25% each) | Risk-OFF basket |
|---|---|---|
| `bondui1_base` | HYG, EMB, BNDX, LQD | SHY, IEF, TLT (1/3 each) |
| `bondui1_hedge` | HYG, EMB, BNDX, LQD | SHY, IEF, TLT, GLD (1/4 each) |

`bondui1_base` = the AllocateSmartly-tracked version. `bondui1_hedge` =
Novell's later "UI1 Hedge" refinement adding GLD to risk-off (the variant
that evolved into Bond-COMP).

## 2. Universe (exact tickers and roles)

- `bondui1_base`: risk_on = [HYG, EMB, BNDX, LQD]; risk_off = [SHY, IEF, TLT].
- `bondui1_hedge`: risk_on = [HYG, EMB, BNDX, LQD]; risk_off = [SHY, IEF, TLT, GLD].
- `all_assets` = risk_on + risk_off (7 or 8 tickers). There is NO cash leg —
  the portfolio is always 100% in bonds (risk-on or risk-off).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes from the runner panel.
- **Unemployment rate:** monthly FRED UNRATE, passed in as `ue_rate`
  (constructor/from_registry; the strategy raises `ValueError` without
  it). Normalized: `resample("ME").last().ffill()`, 12-month SMA via
  `rolling(12).mean()`.
- **One-month reporting lag (no lookahead):** at month-end M the signal
  is `risk_off = (ue_m.shift(1) > sma12.shift(1))` — UNRATE through
  month M−1 vs its 12m SMA through M−1 (the latest vintage actually
  published as of month-end M).
- The monthly signal is reindexed onto the price month-ends and
  forward-filled (`risk_off_m.reindex(prices_m.index).ffill()`).

## 4. Signal computation (per signal date T = month-end of month M)

Let U(M) = UNRATE for month M (month-end normalized), SMA12(M) = mean of
U(M−11..M).

- `risk_off(M) = (U(M−1) > SMA12(M−1))` — strictly greater.
- If the signal is NaN at T (insufficient UNRATE history): no position
  (zero row).
- If True: weight 1/3 (base) or 1/4 (hedge) to each risk_off ticker.
- If False: weight 1/4 to each risk_on ticker.

## 5. Portfolio construction (per signal date T)

- Binary regime: 100% of capital in exactly one basket, equal-weighted
  within the basket (4 × 25% risk-on; 3 × 33.33% or 4 × 25% risk-off).
- Invariant enforced in code: every nonzero monthly row sums to exactly
  1.0 (tolerance 1e-10; `RuntimeError` otherwise); repeated on the daily
  forward-filled weights.
- Daily execution: monthly weights reindexed to the union of monthly and
  daily indices, forward-filled, reindexed to daily, `fillna(0.0)`.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| UNRATE vs SMA | Strict `>` → risk-off; equality stays risk-on |
| NaN signal | Zero weights (warmup) — never a default basket |
| Daily leading gaps | `fillna(0.0)` |

## 7. Gates/filters

The UNRATE regime switch is the only gate. No additional filters, no
momentum confirmation, no volatility sizing.

## 8. Warmup, validity, and start of track record

- **Signal warmup:** 13 months of UNRATE for the lagged 12m SMA
  (12-month SMA shifted by the 1-month reporting lag). `min_history_months
  = 15`.
- **Track-record start:** `compute_valid_start_date` = max(first-valid
  date across all 7/8 ETFs, ~252 daily observations each, first month-end
  with a valid UNRATE signal). **Binding constraint: BNDX inception
  2013-06-04** — the real-ticker backtest starts ~2013-07-31 (vs
  AllocateSmartly's 30Y stats, which use extended/proxy history we do not
  replicate).
- **Panel contract (Oct 18, 2026):** default (runner trims to the common
  valid period) is sufficient. The strategy's only panel-dependent
  warmup is price validity (binding: BNDX 2013); the regime signal comes
  from the FRED UNRATE cache, not from the price panel, so no rolling
  price indicator consumes pre-trim history. No follow-up pending.

## 9. Rebalance schedule and execution timing

- **Frequency:** monthly, fully rebalanced each month-end.
- **Signal → execution:** Convention A — `B_d[t]` = weights decided at
  month-end close *t* (using the UNRATE signal through month M−1);
  the runner's `B.shift(1)` applies the one-day execution lag
  (2026-10-13 fix removed the stacking in-code shift). Positions
  effective the first trading day of month M+1, held all month.

## 10. Worked example (`bondui1_base`)

Month-end M = 2020-03-31. UNRATE through Feb 2020 = 3.5%; its 12m SMA
through Feb = 3.6%. 3.5 ≤ 3.6 → risk-off = False → 25% each in HYG, EMB,
BNDX, LQD for April 2020.
If U(M−1) = 14.7% (Apr 2020 print, seen at May month-end) > SMA ≈ 4.5% →
risk-off → 33.33% each in SHY, IEF, TLT for June 2020 (hedge mode would
use 25% each incl. GLD).

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, File =
`strategy_bondui1.py`):

- `bondui1_base`: **1.42% CAGR / 0.24 Sharpe / −23.73% MaxDD**
  (2013-07-31 → 2026-10-16).
- `bondui1_hedge`: **2.44% CAGR / 0.37 Sharpe / −23.86% MaxDD**
  (2013-07-31 → 2026-10-16).

AllocateSmartly's 30Y published figures (5.4%/0.49/−19.5%) are NOT
comparable to this window — they use extended/proxy history (incl.
pre-2013 bonds); ours is constrained by BNDX's 2013 inception.
Docstring quotes (base 1.23%/0.19/−26.3%, hedge 2.49%/0.37/−24.6%) pre-date
the 2026-10-13 timing fix and are superseded.

## 12. Known deviations from the source

1. **One-month UNRATE reporting lag** is our assumption (A1) — Novell's
   posts do not state the lag explicitly; this is the platform-standard
   treatment of monthly economic data.
2. **Risk-off mix:** SHY/IEF/TLT equal weight per Novell's article (A2);
   AllocateSmartly's exact member-only risk-off mix is unverifiable.
3. **Window:** BNDX inception 2013 constrains our start (A3); AS's 30Y
   stats use proxy history we do not replicate. AllocateSmartly lists 8
   assets traded vs 7 ETFs in the article; the 8th is unverifiable.

## 13. Pseudocode

```
INPUT: daily closes for the 7/8 tickers; monthly UNRATE series U
U_m = U resampled to month-end, ffilled; SMA12 = rolling(12).mean()
for each month-end T of month M:
    risk_off = (U(M-1) > SMA12(M-1))      # one-month reporting lag
    if NaN: emit zero row; continue
    if risk_off: w = 1/3 (base) or 1/4 (hedge) each in [SHY,IEF,TLT(,GLD)]
    else:        w = 1/4 each in [HYG,EMB,BNDX,LQD]
assert nonzero rows sum to 1.0
trim track record to max(first-valid-price, first-valid-signal); ffill to daily
weights decided at month-end T; effective next trading day (runner shift)
```

---

**Spec metadata:** author batch_006, 2026-10-18. Reviewer: pending
(independent review per AGENT_PROCEDURES §4.4). Code ambiguities flagged:
none — the double-shift `(ue_m.shift(1) > sma12.shift(1))` matches the
documented M−1 timing exactly.
