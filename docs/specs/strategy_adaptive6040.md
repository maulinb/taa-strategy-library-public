# Implementation Spec — Carlson's Adaptive 60/40

**File:** `strategy_adaptive6040.py` (class `Adaptive6040`)
**Source:** Tom Carlson (2025), "Adaptive 60/40 Portfolio"; construction
rules per portfoliooptimizer.io (2026), "Tom Carlson's Adaptive 60/40
Portfolio: Momentum-based Selection of Stock Diversifiers" (verified
Oct 9, 2026); BestFolio strategy card (scoreboard Sep 2026).
**Replication status:** labeled reconstruction.
**Spec scope:** both registry modes.

## 1. Modes

| Mode | equity_weight | defensive_assets | momentum_months | cash_filter | cash asset |
|---|---|---|---|---|---|
| `adaptive6040_standard` | 0.60 | [TLT, GLD, DBC] | [1, 3, 6, 12] | False | SHY |
| `adaptive6040_cash_filter` | 0.60 | [TLT, GLD, DBC] | [1, 3, 6, 12] | True | SHY |
| `adaptive6040_standard_ext` | 0.60 | [TLT, GLD, PCRIX] | [1, 3, 6, 12] | False | SHY |
| `adaptive6040_cash_filter_ext` | 0.60 | [TLT, GLD, PCRIX] | [1, 3, 6, 12] | True | SHY |

Both modes: 60% SPY static + 40% into the best-ranked defensive asset.
`cash_filter` (bonus variant by the implementer): the 40% sleeve goes to
SHY when the winning defensive asset's aggregated momentum is ≤ 0.

**Batch E2 `_ext` modes (Nov 25, 2026; low-drawdown audit §2):** the two
`_ext` modes are the same rules with DBC→PCRIX in the defensive-asset
list (different commodity index + TIPS collateral — a labeled PROXY, not
a same-index splice). Seam: PCRIX first valid 2002-07-01; windows start
2005-11-30 (GLD 2004-11-18 + 252d lookback). Measured overlap cost
(total-return legs, 2006-02-06→2026-11-23): PCRIX trails DBC by
−0.53pp/yr CAGR, monthly-return corr 0.907. Stress throttle 0.5
inherited from the originals (Oct-10 test IMPROVED; see
`throttle_additions_E2.csv`). Runner-verified (FILE_FILTER trial run 2,
Nov 25, 2026, EXIT=0, 79 runs, 0 omitted), daily leg:
`adaptive6040_standard_ext` 2005-11-30→2026-11-23, 11.75%/1.00/MaxDD-d
−25.46% (MaxDD-m −20.01%); `adaptive6040_cash_filter_ext` same window,
11.70%/1.00/MaxDD-d −25.46% (MaxDD-m −20.01%). Overlap vs originals
(2007-02-28→2026-11-23): −1.02pp / −0.93pp CAGR — FAIL (bar 0.30pp).
Decomposed by the T3 method (standalone reproduction to 0.0
max|diff|): clean swap gap −1.00pp / −0.92pp, throttle interaction
−0.02pp / −0.01pp (negligible). Cause: defensive-sleeve SELECTION
flips — holdings differ in 96/237 and 86/237 overlap months (the mode
picks one defensive asset by momentum; PCRIX's momentum profile flips
the winner). KNOWN DISCREPANCY: the `_ext` modes trail their originals
by ~1pp/yr on the overlap — the PCRIX proxy is a worse defensive sleeve
in this rule, not just a worse leg.

## 2. Universe (exact tickers and roles)

| Role | Ticker | Purpose |
|---|---|---|
| equity | `SPY` | Static 60% US-stocks leg |
| defensive candidates | `TLT`, `GLD`, `DBC` | Ranked monthly; winner takes the 40% sleeve |
| cash | `SHY` | iShares 1–3 Year Treasury Bond ETF — only used by the `cash_filter` mode when the winner's momentum ≤ 0 |

Investable set (both modes) = `{SPY, TLT, GLD, DBC, SHY}` (sorted).
`DATA_SOURCES.yahoo` declares exactly these five. Note: in this repo's
`data/taa_prices.csv` the SHY series extends back to 2002-07-30, so SHY
never binds the trim — DBC (2006-02-06) does.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for the five tickers (from the runner
  panel).
- **Signal calendar:** month-ends = actual last trading days
  (`groupby(index.to_period("M")).tail(1)`).
- **Momentum is strictly trailing:** `pct_change(m)` for m in [1,3,6,12]
  on month-end closes — the signal at month-end T uses closes ≤ T only.
  No lookahead.
- **Warmup gating:** `compute_valid_start_date` requires
  `max(momentum_months)+1 = 13` valid month-ends per required asset
  (SPY + the three defensive assets; SHY excluded from the gate).

## 4. Signal computation (per month-end T)

**Step 1 — aggregated defensive momentum.** For each defensive asset a:

agg_a(T) = ( r_1m(a,T) + r_3m(a,T) + r_6m(a,T) + r_12m(a,T) ) / 4

where `r_mm` = month-end-close pct_change over that many months
(equally-weighted average of ABSOLUTE returns — no month skip, no
volatility adjustment).

**Step 2 — winner selection.** `winner(T) = argmax_a agg_a(T)` over the
assets with non-NaN `agg` that month. (Ties → first in `defensive_assets`
order, i.e. TLT > GLD > DBC — pandas `idxmax` returns the first maximum.)

**Step 3 — pre-start fallback.** If all three `agg` values are NaN
(before the 12m leg exists): the 40% sleeve is split equally,
`w = 0.40/3` on each of TLT/GLD/DBC. (In the reference run this branch is
never reached — the valid-start gate binds later — but it is the coded
behavior on a longer panel.)

**Step 4 — cash filter** (`cash_filter` mode only): if
`agg_winner(T) ≤ 0`, the 40% sleeve goes to SHY instead of the winner.

## 5. Portfolio construction (per month-end T)

- `w_SPY(T) = 0.60` always.
- Defensive sleeve (0.40):
  - standard mode → 0.40 on `winner(T)`;
  - `cash_filter` mode → 0.40 on SHY if `agg_winner(T) ≤ 0`, else 0.40 on
    `winner(T)`;
  - pre-start fallback → 0.40/3 on each of TLT/GLD/DBC.
- Rows always sum to 1.0 (verified to 1e-10; violation raises
  `RuntimeError`).

## 6. Tie-breaking and edge cases (normative)

| Decision | Rule |
|---|---|
| Winner tie | First maximum in `[TLT, GLD, DBC]` order (`idxmax`) |
| `agg_winner == 0` (cash_filter) | `≤ 0` → SHY (exactly 0.0 goes to cash) |
| All `agg` NaN | Equal 40/3 split (pre-start fallback) |
| Missing ticker column | `compute_valid_start_date` raises `ValueError` |

## 7. Gates/filters

- **Cash filter** (`adaptive6040_cash_filter` only): absolute-momentum
  gate on the 40% sleeve — SHY when the winner's aggregated momentum ≤ 0.
  The vanilla mode has NO absolute-momentum filter (per Carlson's spec;
  the author notes such a filter exists only in his separate "Defense
  First" framework).

## 8. Warmup, validity, and start of track record

- `run()` applies `strip_until_all_tickers_valid` to the panel it receives
  (all passed columns).
- `compute_valid_start_date` = the 13th valid month-end of the required
  assets (SPY, TLT, GLD, DBC). DBC's 2006-02-06 inception binds →
  **2007-02-28**.
- `run_daily_direct` forward-fills monthly weights to daily from that
  start date.
- **Panel contract (Oct 18, 2026): DEFAULT — runner trims to the common
  valid period (benign).** The strategy self-strips to first-all-valid and
  gates its first signal on the 13-month momentum warmup; the runner's
  pre-trim binds on the same ticker (DBC, 2006-02-06 — SHY's series in
  `taa_prices.csv` runs from 2002-07-30 and does not bind), so the trim
  destroys no history the 12m momentum leg needs. Results are identical on
  the full vs trimmed panel for all dates ≥ 2007-02-28. No code follow-up
  needed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The defensive-sleeve winner is
  re-selected at each month-end; the full portfolio is rebalanced to
  60/40 every month.
- **Signal → execution (Convention A, standardized 2026-10-12):**
  `B_d[t]` = weights DECIDED at close t (the old in-code
  `.ffill().shift(1)` double-shift was removed — this file was missed by
  the earlier batches). The runner's `B.shift(1)` applies the one-trading-
  day execution lag. No lookahead.
- **Between signals:** target weights held constant (ffill) on each daily
  trading day.

## 10. Worked example

Month-end T = 2026-09-30. Aggregated momenta: TLT −0.021, GLD +0.083,
DBC +0.047. Winner = GLD.
- `adaptive6040_standard`: 60% SPY / 40% GLD, effective next trading day,
  held through October.
- `adaptive6040_cash_filter`: GLD's agg > 0 → same 60/40 SPY/GLD. Had all
  three been ≤ 0, the sleeve would have gone 40% SHY.

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv`, **Oct 17, 2026 full-library run**
(2007-02-28 → 2026-10-16):

- `adaptive6040_standard`: **13.03% CAGR / 1.10 Sharpe / −26.06% MaxDD**.
- `adaptive6040_cash_filter`: **12.89% CAGR / 1.09 Sharpe / −26.06% MaxDD**.

**History:** the file docstring's post-Convention-A validation
(2007-02-28 → 2026-10-12) reported standard 12.82% / 0.95 / −35.33% and
cash_filter 12.67% / 0.95 / −35.33% — the MaxDD discrepancy vs the figures
above (−26.06%) is unexplained and **flagged for review** (different
drawdown convention or window artifact; the pre-fix figures were
12.87% / 0.96 / −35.08%). BestFolio scoreboard cross-check (Sep 2026):
ours +1.16% vs scoreboard +1.20% for the month — excellent.

## 12. Known deviations from the source

1. **Cash-filter variant** is a bonus extension by the implementer, not
   Carlson's rule (the vanilla rule has no absolute-momentum filter).
2. **Execution timing:** next-trading-day application (library-wide
   no-lookahead convention).
3. **Tie-breaking:** the source does not specify ties; this implementation
   takes the first maximum in TLT/GLD/DBC order.
4. Pre-start equal-split fallback (§4 Step 3) is the implementer's choice
   for months before the 12m leg exists (never reached in the reference
   run).

## 13. Pseudocode

```
INPUT: daily panel P for SPY, TLT, GLD, DBC, SHY   # runner-trimmed to common valid period (§8)
STRIP P to first all-valid date (DBC binds: 2006-02-06)
M = actual last trading day of each month in P
for each month-end T in M:
    for a in [TLT, GLD, DBC]:
        agg[a] = mean(pct_change(T,1), pct_change(T,3), pct_change(T,6), pct_change(T,12))
    row = {SPY: 0.60, others: 0.0}
    if all agg NaN:            row[TLT] = row[GLD] = row[DBC] = 0.40/3
    else:
        winner = argmax agg (ties -> first in [TLT, GLD, DBC])
        if cash_filter and agg[winner] <= 0: row[SHY] = 0.40
        else:                                row[winner] = 0.40
    assert sum(row) == 1.0 (tol 1e-10)
    emit row as target weights decided at close T
start = 13th valid month-end of SPY/TLT/GLD/DBC (2007-02-28)
ffill monthly weights to daily from start; each month's weights take effect next trading day
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
