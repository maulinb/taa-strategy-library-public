# Implementation Spec — Crisis-Proof Alpha (Melnyk 2025, Module 1)

**File:** `strategy_crisisalpha.py` (class `CrisisAlpha`)
**Source:** Aleksandr Melnyk (2025-05-05), "Crisis-Proof Alpha
Portfolio: Dynamic Sector Rotation Strategy with Adaptive Leverage
for Crisis-Resilient Alpha" (paperswithbacktest.com; practitioner
paper, not peer-reviewed — "community spec").
**Replication status:** community spec — Module 1 rules are explicit
and implementable; see the replication gap in §11.
**Spec scope:** both registry modes, `crisisalpha_weekly` and
`crisisalpha_monthly`.

## 1. Modes

| Mode | `rebalance` | Signal period |
|---|---|---|
| `crisisalpha_weekly` | `weekly` | Friday-to-Friday (last trading day of week) closes |
| `crisisalpha_monthly` | `monthly` | month-end closes (library-convention variant, A1) |

Both modes: `weight_per_sector = 0.10`; identical universe, dual
filter, and BIL-residual construction. They differ only in the
rebalance cadence.

## 2. Universe (exact tickers and roles)

**Sectors (10, fixed order):**
`XLY, XLP, XLE, XLK, XLV, XLI, XLB, XLU, XBI, XRT`
(XBI biotech and XRT retail are sub-industry ETFs, included per the
paper's specified 10-ETF universe — A3.)

**Roles** (per-mode `"tickers"`):
- `benchmark` = `SPY` — relative-strength benchmark (never held as a
  position)
- `cash` = `BIL` — residual parking

`self.investable` = the 10 sectors + SPY + BIL (sorted). `run()`
strips the input to the first date on which all 12 are valid; the
binding (youngest) ticker is **BIL** (incepted 2007-05-30).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for the 12 tickers (Yahoo
  `auto_adjust=True`).
- **Signal calendar:**
  - weekly: `groupby(Period("W")).tail(1)` — the last trading day of
    each week ending Sunday (normally Friday);
  - monthly: `groupby(Period("M")).tail(1)` — the last trading day of
    each calendar month.
- Period returns are simple returns (`pct_change`) between
  consecutive period closes — trailing-only, no lookahead.

## 4. Signal computation (per rebalance date T)

Let `R_s(T)` = period return of sector s over the period ending at T,
`R_SPY(T)` = SPY's period return over the same period.

```
if any sector/SPY return is NaN at T:   100% BIL        # warmup
else:
    qualifiers = [s for s in sectors if R_s(T) > 0 and R_s(T) > R_SPY(T)]
    w[s] = 0.10 for each qualifier
    w[BIL] = max(0.0, 1.0 − 0.10 × len(qualifiers))      # remainder to cash
```

**The dual filter** (the paper's core): a sector must pass BOTH
absolute strength (`R > 0`, strictly) AND relative strength
(`R > R_SPY`, strictly). A positive-but-trailing sector is excluded;
a negative sector is excluded.

**Fixed 10% sizing** (not equal-weight among selected): 0 qualifiers
→ 100% BIL; 10 qualifiers → 100% sectors (BIL residual = 0).
The `max(0.0, …)` is a safety — with 10 sectors × 10% the residual
can never go negative.

Every row sums to exactly 1.0 (asserted within 1e-10, `RuntimeError`
otherwise).

## 5. Portfolio construction (per rebalance date T)

- Each qualifying sector gets exactly 10%; BIL absorbs the remainder.
  SPY is never held (benchmark only).
- The BIL residual is the automatic risk dial: few qualifiers →
  mostly cash; all 10 qualify → fully invested.
- Monthly/weekly target weights forward-filled to daily between
  rebalance dates.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Dual filter | Both strict: `R_s > 0` **and** `R_s > R_SPY`; equality on either leg → excluded |
| Any NaN in the period-return row | Entire row → 100% BIL (warmup behavior) |
| Residual | `max(0.0, 1 − 0.10·n)` — never negative |

## 7. Gates/filters

None beyond the dual filter itself. There is no volatility gate, no
Sahm/macro confirmation, and no leverage (Module 2 is not
implemented — §12.1).

## 8. Warmup, validity, and start of track record

- **Warmup:** one full period return needs two consecutive period
  closes. `compute_valid_start_date` = first period-end with an
  all-non-NaN return row.
- On the stripped panel (strip at BIL inception 2007-05-30):
  - weekly: first valid Friday-to-Friday return → **2007-06-08**;
  - monthly: first valid month-end return → **2007-06-29**.
  (Matches the reference starts exactly.)
- Earlier periods emit 100% BIL rows; the daily track record is
  trimmed to the first valid signal date.
- **Panel contract (Oct 18, 2026): DEFAULT — runner pre-trim to the
  common valid period is benign.** Rationale: the signal needs a
  single trailing period return, and the binding trim ticker (BIL)
  starts at the trim date — there is no usable pre-trim history for
  the dual filter. The code's own `strip_until_all_tickers_valid` in
  `run()` reproduces the runner trim. **No code follow-up needed.**

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** weekly (`crisisalpha_weekly`) or monthly
  (`crisisalpha_monthly`), at the period close.
- **Signal → execution:** Convention A — the period-end-T signal is
  decision-aligned and takes effect on the next trading day (T+1) via
  the runner's `B.shift(1)`. For the weekly mode this is the paper's
  "Monday rebalance applies the prior week's (Friday-close) signal"
  (A4). No lookahead.
- **Between signals:** weights held constant (forward-filled daily).

## 10. Worked example

Weekly mode. Week ending Friday T: SPY +1.2%.

| Sector | Week return | Qualifies? |
|---|---|---|
| XLK | +2.1% | yes (> 0 and > 1.2%) |
| XLV | +0.8% | no (positive but trails SPY) |
| XLE | −0.5% | no (negative) |
| XLU | +1.2% | no (equal to SPY, not strictly greater) |
| (6 others) | ≤ +1.2% or ≤ 0 | no |

Portfolio: XLK 10%, BIL 90%, effective the next trading day
(Monday), held until the next Friday close.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `crisisalpha_weekly`: **4.36% CAGR / 0.598 Sharpe / −15.93% MaxDD**
  (2007-06-08 → 2026-10-16)
- `crisisalpha_monthly`: **4.94% CAGR / 0.697 Sharpe / −13.27% MaxDD**
  (2007-06-29 → 2026-10-16)

**Replication gap (honest):** the paper claims Module 1 at 12.89%
CAGR / 1.62 Sharpe / −7.59% MaxDD (2010-01-01 → 2025-04-30). This
implementation measures ~4.4% / 0.60 / −15.9% on the library window —
roughly 7–8pp below the claimed CAGR. The gap is documented, not
explained away; candidate contributors (not verified): different
sample window, the paper's figures possibly reflecting Module 2
leverage selection or survivorship/universe differences. Do not
quote the paper's numbers as this implementation's.

## 12. Known deviations from the paper

1. **Module 2 (adaptive 2x leverage) is NOT implemented** (A2) — this
   library does not use leverage. Only Module 1 (the rotation) is
   built; the paper's Module-1-only numbers are the validation
   target.
2. **Monthly variant** (`crisisalpha_monthly`) is a library-convention
   addition for comparability (A1); the paper rebalances weekly.
3. **Execution:** period-end signal, T+1 execution (library
   Convention A); the paper's intra-week timing is approximated by
   the Friday→Monday mapping (A4).
4. XBI/XRT included per the paper's universe despite being
   sub-industry ETFs (A3).

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for the 12 tickers (stripped to first all-valid)
if rebalance == "weekly":  period closes = P.groupby(Period("W")).tail(1)   # Fridays
else:                      period closes = P.groupby(Period("M")).tail(1)   # month-ends
R = period closes .pct_change()                    # simple period returns
for each period-end T in chronological order:
    row = zero vector over investable
    if any NaN in R.loc[T]:       row[BIL] = 1.0; emit; continue   # warmup
    spy = R[SPY](T)
    Q = [s in sectors if R[s](T) > 0 and R[s](T) > spy]           # dual filter (strict)
    for s in Q:  row[s] = 0.10
    row[BIL] = max(0.0, 1.0 - 0.10 * len(Q))
    assert sum(row) == 1.0 (tol 1e-10)
    emit row as target weights for period-end T
trim daily track record to first period-end with a full return row
forward-fill period weights to daily
runner shifts B by 1 trading day (T+1 execution; weekly = Monday rebalance)
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
