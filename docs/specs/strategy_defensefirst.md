# Implementation Spec — Defense First (Carlson 2025)

**File:** `strategy_defensefirst.py` (class `DefenseFirstExact`)
**Source:** Thomas D. Carlson (2025), "Defense First"
(AllocateSmartly specification; codebase ref
`14_carlson_defense_first.pdf`).
**Replication status:** verified replication.
**Spec scope:** the single registry mode `defensefirst_standard`.

## 1. Modes

| Mode | Defensive pool | Fallback | Hurdle | Tier weights |
|---|---|---|---|---|
| `defensefirst_standard` | TLT, GLD, DBC, UUP | SPY | BIL | 40 / 30 / 20 / 10 by momentum rank |

Registry entry carries `tickers: {fallback: "SPY", hurdle: "BIL"}`;
the class reads them from `config["tickers"]`, never literals.
Also consumed by `strategy_dfzweig.py` (its thrust override was already
signal-date — consistent after the 2026-10-13 timing fix).

## 2. Universe (exact tickers and roles)

**Defensive pool (ranked):** `TLT` (long Treasuries), `GLD` (gold),
`DBC` (broad commodities — **intentional PDBC proxy**, retained as the
historical proxy per AllocateSmartly's own usage before PDBC existed),
`UUP` (US dollar).
**Fallback asset:** `SPY` — receives any rank slot whose momentum fails
the hurdle.
**Hurdle:** `BIL` — absolute-momentum (T-bill) hurdle.

Full traded universe = the 6 tickers. `get_signals` raises `ValueError`
if any of the 6 is missing from the input panel (fail loudly). No
forward-fill is applied before the monthly conversion — momentum is
computed on actual observed prices.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (total-return; the standalone test
  uses yfinance `auto_adjust=True`).
- **Month-end observations:** the **last actual trading observation of
  each calendar month** (`groupby(index.to_period("M")).tail(1)` —
  handles weekends/holidays correctly).
- **Momentum:** Carlson's 13612 — the equal-weighted average of 1-, 3-,
  6- and 12-month **total returns**:

  MOM(T) = (r1 + r3 + r6 + r12) / 4,  r_k = pct_change(k) on month-end closes

  computed for TLT, GLD, DBC, UUP, and BIL. **SPY momentum is never
  computed** — SPY is only the fallback asset.
- **Signal → execution:** the signal is determined from the closing price
  on the final trading day of the month and becomes effective on the
  **next trading day** — exactly one trading-day execution lag, no
  lookahead (Convention A; fixed 2026-10-13 — previously an inner
  `.shift(1)` double-lagged signals to t+2 under the runner).

## 4. Signal computation (per month-end T)

**Step 1 — validity:** T is usable iff all of TLT, GLD, DBC, UUP, BIL
have valid MOM(T) (12 trailing month-ends each); months failing this are
dropped (`dropna(how="any")` on the five momentum columns).

**Step 2 — rank** the four defensive assets by MOM(T), descending.
Ties are broken **deterministically by ticker ascending** (the list is
pre-sorted by ticker, then Python's stable `sort` is applied on the
score — the secondary key only matters on exact ties).

**Step 3 — allocate 40/30/20/10 by rank.** For each rank slot in order
(0.40, 0.30, 0.20, 0.10) with its asset:

if asset_mom(T) < BIL_mom(T)  →  the slot goes to **SPY**
else                          →  the slot goes to the defensive asset

**Equality passes the hurdle** (the spec says "less than" BIL) — a slot
with momentum exactly equal to BIL's stays in the defensive asset.
NaN momenta cannot reach this step (dropped in Step 1).

**Step 4 — hard invariant:** weights on every signal date must sum to
exactly 1.0 (tolerance 1e-10); violation raises `ValueError` — never a
silent renormalize.

## 5. Portfolio construction (per signal date T)

- Four rank slots × 40/30/20/10, each independently routed to its
  defensive asset or to SPY by the BIL hurdle.
- Fully invested at all times (Σw = 1.0 exactly); there is no cash leg
  and no volatility scaling.
- Rebalanced monthly — the full 40/30/20/10 ranking is recomputed every
  month-end.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Momentum-rank ties | Deterministic: ticker ascending (stable sort) |
| Hurdle comparison | Strict `<` fails to SPY; **equality stays defensive** |
| Missing momentum (any of the 5) | Whole month dropped (no signal) |
| Missing price column | Hard `ValueError` |
| Weight sum ≠ 1.0 | Hard `ValueError` (atol 1e-10) |

## 7. Gates/filters

- **BIL absolute-momentum hurdle** per rank slot (§4 Step 3) — the only
  gate. There is no breadth count, no volatility filter, no drawdown
  brake.

## 8. Warmup, validity, and start of track record

- The 12-month momentum needs 12 trailing month-ends for all five
  momentum tickers. The binding ticker is **BIL** (inception 2007-05-30)
  → first live signal month-end **2008-05-30**; the daily track record
  is trimmed to the first date with non-zero (active) weights.
- **Panel contract:** DEFAULT — the runner trims to the first common-valid
  date. Benign: BIL has no pre-trim history, so the 12-month momentum
  warmup loses nothing to the trim. No override needed.

## 9. Rebalance schedule and execution timing

- **Monthly, full rebalance** on the last trading day of each month.
- **Convention A:** `run()` returns decision-date daily weights
  (`B_d[t]` = weights decided at close t, monthly signals ffilled to
  daily); the library runner applies the single one-day lag via
  `B.shift(1)`. (Pre-2026-10-13 `run()` applied the lag internally and
  the runner double-lagged to t+2 — fixed; the standalone check in
  `__main__` now uses the runner convention explicitly, with a long
  comment warning that unshifted equity would be a 1-day lookahead.)
- Daily returns accounting: r(d) = Σ_i B_d,i(d−1) × (P_i(d)/P_i(d−1) − 1).

## 10. Worked example (illustrative, not backtest output)

At month-end T, 13612 momenta: TLT +6.0%, GLD +9.5%, DBC −2.0%,
UUP +1.5%, BIL +1.2%. Rank: GLD (40%), TLT (30%), UUP (20%), DBC (10%).
Hurdle check vs BIL +1.2%: GLD, TLT, UUP pass → keep their slots;
DBC −2.0% < 1.2% → its 10% slot goes to **SPY**.
Final: GLD 40%, TLT 30%, UUP 20%, SPY 10%. Effective next trading day,
held one month.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `defensefirst_standard`: **9.39% CAGR / 1.03 Sharpe / −16.96% MaxDD**
  (2008-05-30 → 2026-10-16).

Note: the file header's older validation (9.40%/0.9282/−24.05%,
2008-06-02→2026-10-08) **predates the 2026-10-13 execution-timing fix
and is superseded** (the header itself says "Re-validate before quoting
the figures above"); the Oct 17 run is the post-fix measurement.
Benchmarks from the old validation window (for context): SPY B&H
11.85%/0.60/−50.7%, SPY-200D 9.79%/0.78/−24.4%.

## 12. Known deviations

1. **None material** — implemented per the AllocateSmartly/Carlson
   specification. Replication status: verified.
2. **DBC as PDBC proxy** is intentional and documented (matches
   AllocateSmartly's own historical stand-in).
3. Execution timing: Convention A (t+1) per library convention; the
   spec's "effective on the next trading day" matches exactly.

## 13. Pseudocode

```
INPUT: daily adjusted closes for TLT, GLD, DBC, UUP, SPY, BIL (runner pre-trimmed to first all-valid date)
M = last trading-day close of each calendar month        # no ffill
MOM[i](T) = (pct_change(M[i],1) + pct_change(M[i],3) + pct_change(M[i],6) + pct_change(M[i],12)) / 4
for each month-end T with all of TLT/GLD/DBC/UUP/BIL momenta valid:
    ranked = [TLT, GLD, DBC, UUP] sorted by MOM desc, ties -> ticker asc
    for (tier, asset) in zip([0.40, 0.30, 0.20, 0.10], ranked):
        dest = SPY if MOM[asset](T) < MOM[BIL](T) else asset   # strict <; equality stays defensive
        w[dest] += tier
    assert sum(w) == 1.0 (tol 1e-10)
    emit w as decision-date weights for T
# daily: ffill monthly signals; trim to first active date
# consumer: B.shift(1) — signals effective next trading day
```
