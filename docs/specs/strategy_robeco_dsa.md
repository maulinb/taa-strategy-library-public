# Implementation Spec — Robeco Dynamic Strategic Allocation (DSA)

**File:** `strategy_robeco_dsa.py` (class `RobecoDSA`)
**Source:** Robeco "5-year Expected Returns: The Great Rewiring" (16th
ed., 22 Sep 2026); Robeco Monthly Market Monitor (short version);
IFA Magazine on the Flexible Allocation launch ("explicitly considers how
conditions vary significantly across the market cycle"). Citations with
URLs are in the file header. Robert Shiller CAPE (`data/cape_monthly.csv`)
is our earnings-yield proxy, not Robeco's.
**Replication status:** LABELED RECONSTRUCTION — Robeco publishes the
expected-returns framework and the "active allocation from 5y Exp. Returns"
concept, but NO formula mapping expected returns to allocation tilts. The
50/50 ±25pp tilt rule is our original, labeled reconstruction. (The file's
PAPER-UNIQUE ITEMS also says "Replication status: n/a (original research
synthesis on Robeco's concept)" — same meaning.)
**Spec scope:** both modes (`dsa_base`, `dsa_static`) — monthly
expected-return tilt overlay on a 50/50 SPY/AGG strategic baseline, and
the static 50/50 benchmark the tilt is measured against.

## 1. Modes

| Mode | tilt_k | tilt_cap | static | Description |
|---|---|---|---|---|
| `dsa_base` | 10.0 | 0.25 | False | Dynamic tilt: w_equity = 0.50 + clamp(10 × (1/CAPE − DGS10/100), ±0.25); w_bond = 0.50 − tilt |
| `dsa_static` | 0.0 | 0.0 | True | Static 50/50 SPY/AGG buy-and-hold (monthly rebalanced): the strategic benchmark the dynamic overlay is measured against |

Ticker roles per mode (from registry `tickers`):
- `equity` = `SPY`, `bond` = `AGG`, `cash` = `BIL`.
- ⚠️ `BIL` is declared in the role map but **never used**: `investable =
  [SPY, AGG]` and the book is always fully invested across the two legs.
  The cash role is dead config — reproduce as-is (see §14 note 1).

## 2. Signal (both modes; static ignores it)

At each month-end M (signal applies to month M+1, no lookahead):

```
E[R_equity] = 1 / CAPE_M          (earnings yield; Shiller CAPE)
E[R_bond]   = DGS10_M / 100       (nominal 10Y Treasury yield, percent units → decimal)
spread      = E[R_equity] − E[R_bond]
tilt        = clamp(k × spread, −tilt_cap, +tilt_cap)
w_equity    = 0.50 + tilt ;  w_bond = 0.50 − tilt
```

- `dsa_base`: k = 10 (1pp of valuation spread → 10pp equity tilt),
  cap ±25pp → w_equity ∈ [0.25, 0.75].
- `dsa_static`: w_equity = 0.50 always (monthly-rebalanced 50/50).
- Weights always sum to 1.0 (hard assertion, atol 1e-10, on monthly and
  daily weights).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for SPY and AGG (Yahoo).
- **CAPE:** monthly Shiller CAPE (`cape_monthly.csv` via `ensure_cache`;
  auto-loaded in the constructor when not passed).
- **DGS10:** 10Y Treasury yield, percent units (FRED series from
  `fred_cache.csv` via `ensure_cache`; auto-loaded when not passed).
  `DATA_SOURCES`: yahoo `["AGG","BIL","SPY"]`, fred `["DGS10"]`, csv
  `["cape_monthly.csv","fred_cache.csv","taa_prices.csv"]`.
- **Month-end alignment (Oct 13, 2026 audit fix):** CAPE/DGS10 calendar
  month-end labels are mapped to the panel's last trading day of each
  month BEFORE the signal read (`month_end(..., "last")` + explicit
  period→trading-day remap). Previously, the ~28% of months with weekend
  month-ends silently used the prior month's values (effect <0.05pp on
  CAGR: 8.33% → 8.32%).
- **Mild lookahead (A1, labeled):** CAPE for month M is treated as known
  at month-end M; Shiller publishes with a ~1–2 week lag in reality.
  Immaterial for a slow monthly tilt, but strictly a mild lookahead —
  reproduce as-is.

## 4. Signal computation detail

```
cape_m = month_end(CAPE, "last")          # monthly, calendar month-ends
dgs_m  = month_end(DGS10, "last") / 100
remap both to the price panel's last trading day per calendar month
er_eq  = (1/cape_m).reindex(prices_m.index).ffill()
er_bd  = dgs_m.reindex(prices_m.index).ffill()
spread = er_eq − er_bd
tilt   = (tilt_k × spread).clip(−tilt_cap, tilt_cap)
w_eq   = 0.50 + tilt   (or 0.50 if static)
```

- Signal NaN at T (no macro data) → no position that month (warmup skip).
- `compute_valid_start_date` = max(first valid price date per leg with
  ≥252 daily obs, first month-end with a valid tilt signal).

## 5. Portfolio construction

- `dsa_base`: w_SPY = 0.50 + tilt ∈ [0.25, 0.75]; w_AGG = 1 − w_SPY.
- `dsa_static`: 50/50 SPY/AGG, rebalanced monthly.
- Monthly weights forward-filled to daily, held all month.
- **Execution timing — 2-trading-day effective lag (§14 note 2):**
  `run_daily_direct` pre-applies `.ffill().shift(1)` to the monthly
  weights, and the runner applies its own Convention-A `B.shift(1)` on
  top (verified in `run_all_strategies.py::_portfolio_returns`). The
  module's `main()` likewise uses `res.B.shift(1)`, matching the runner.
  Net effect: the new month's targets start earning returns on the
  SECOND trading day of the month. Reproduce the code, not the prose.

## 6. Tie-breaking and edge-case rules

| Decision | Rule |
|---|---|
| spread == ±cap/k exactly | `.clip` — inclusive bounds, no tie concept |
| Missing CAPE/DGS10 at T | ffill from prior month (macro series are slow-moving) |
| No macro data at all (both None) | `ValueError` (fail loudly — the constructor warns-and-continues only on load exceptions, then raises here) |
| Weight-sum violation | `RuntimeError` (monthly atol 1e-10; daily same) |
| < 252 daily obs for a leg | `ValueError` from `compute_valid_start_date` |

## 7. Warmup, validity, and start of track record

- `min_history_months = 1`; the binding constraints are ≥252 daily
  observations per leg and macro-data availability (CAPE history is deep,
  so the price legs bind: ~12 months).
- **Panel contract:** no `prepare_panel` override — the runner default
  (trim to the common valid period) applies; `run()` additionally strips
  via `strip_until_all_tickers_valid`. The macro series (CAPE/DGS10) are
  **self-loaded from disk caches** inside the constructor — partially
  self-loading: runner-side panel changes affect only the SPY/AGG price
  panel, not the signal inputs.

## 8. Rebalance schedule

Monthly, at the last trading day of each month; target weights held
constant (forward-filled) between signals; daily returns
r(d) = Σᵢ wᵢ(d−1)·(Pᵢ(d)/Pᵢ(d−1) − 1) with the §5 execution timing.

## 9. Worked example (`dsa_base`)

At month-end T: CAPE = 25 → E[R_eq] = 4.0%; DGS10 = 4.5% → E[R_bd] = 4.5%.
spread = −0.5pp → tilt = 10 × (−0.005) = −0.05 → w_SPY = 45%, w_AGG = 55%,
effective per §5, held all month. At CAPE = 13 (GFC trough) with DGS10 =
2.5%: spread = 7.69% − 2.5% = 5.19pp → tilt = +0.519 → capped at +0.25 →
75% SPY / 25% AGG (the cap binds — the rule "screams cheap" but the
strategic anchor limits the bet).

## 10. Reference results

**Per-mode CAGR/Sharpe/MaxDD are not recorded as a formal validation in
the docstring — re-run before quoting.** What the docstring does record:

- The Oct 13, 2026 audit fix changed `dsa_base`'s CAGR by <0.05pp
  (8.33% → 8.32%) — an effect size, not a validation record (window
  unstated).
- DRAWDOWN ANATOMY (observed, `dsa_base`): GFC peak 2007-12-06 →
  trough 2009-03-09 (−36.8%), recovered 2010-04-14; COVID peak
  2020-02-19 → trough 2020-03-23 (−24.8%), recovered 2020-06-08; 2022
  peak 2021-12-27 → trough 2022-10-14 (−19.9%), recovered 2024-03-21.
- The validation target is the TILT'S MARGINAL CONTRIBUTION
  (`dsa_base` minus `dsa_static`), mirroring Robeco's claim that the
  dynamic overlay adds value over the static mix — `main()` prints it.
- WHERE TO FIND RESULTS notes the paper map row and full-library run
  were "not yet added / not included (uncommitted)" — possibly stale
  now that the file is in the repo (see §14 note 3).

## 11. Known deviations / labeled assumptions (from the docstring)

A1. CAPE for month M treated as known at month-end M (mild lookahead;
    Shiller publishes with ~1–2 week lag).
A2. Earnings yield (1/CAPE) and nominal 10Y yield as expected-return
    proxies are our choices, not Robeco's disclosed inputs.
A3. Tilt sensitivity k=10 and the ±25pp cap are our parameters; Robeco
    discloses neither.
A4. Legs are SPY/AGG (US-centric); Robeco's framework is global
    multi-asset — our US proxy for implementability.

Robeco publishes NO tilt formula and NO backtest number for this rule —
the validation is the marginal tilt contribution, labeled accordingly.

## 12. Pseudocode

```
INPUT: daily adjusted closes for SPY, AGG (common-valid panel)
       monthly CAPE series; DGS10 series (percent units)   # self-loaded from disk
cape_m = month_end(CAPE,"last") remapped to last trading day per calendar month
dgs_m  = month_end(DGS10,"last")/100 remapped likewise
for each month-end T (last trading day):
    er_eq = 1/cape_m(T)  (ffilled);  er_bd = dgs_m(T)  (ffilled)
    if either NaN:  emit nothing; continue
    tilt = clip(10 × (er_eq − er_bd), −0.25, +0.25)
    w = (0.50 + tilt in SPY, 0.50 − tilt in AGG)   # dsa_base
    # dsa_static: w = (0.50, 0.50)
    assert sum(w) == 1.0
    emit w for T
start = max(first date with ≥252 obs per leg, first T with valid tilt)
B_d = monthly weights ffilled to daily from start, then shifted 1 day   # §5 double-shift note
# runner/main: returns use B.shift(1)
r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```

## 13. Data sources

- Yahoo: `SPY, AGG` (+ `BIL` downloaded per `DATA_SOURCES` but never used).
- FRED `DGS10` via `data/fred_cache.csv` (self-loaded).
- `data/cape_monthly.csv` (self-loaded).
- `data/taa_prices.csv` (standalone `main()` price source).

## 14. Notes / ambiguities

1. **Dead cash role:** the registry declares `cash: BIL` but `investable =
   [SPY, AGG]` and no code path ever assigns BIL weight. A builder
   reimplementing from this spec must keep BIL out of the book (fully
   invested SPY/AGG) to match behavior — do not "complete" the cash leg.
2. **Double-shift execution — FIXED 2026-11-14 (Oct-19 forensic MINOR
   batch 1):** `run_daily_direct` previously pre-shifted B by one day
   AND the runner shifted again (Convention A), an effective lag of 2
   trading days. The pre-shift was removed; the monthly tilt now takes
   effect one trading day after month-end via the runner's single shift,
   as the docstring's "applies to NEXT month" requires. Do NOT
   reintroduce the pre-shift.
3. **Possibly stale WHERE TO FIND RESULTS:** the docstring says the paper
   map row and full-library run are "not yet added (this file is
   uncommitted work)" — the file now exists in the repo; check whether
   the row/run have since been added before trusting that note.
4. **Swallowed load exceptions:** the constructor wraps the CAPE/DGS10
   cache loads in try/except with only a logged warning; if both fail,
   the failure surfaces later as `ValueError` in
   `_monthly_equity_weight`. A reimplementation should preserve the
   fail-loud-at-signal-time behavior.
5. `main()` also prints tilt diagnostics (min/max/mean of the actually
   used tilt) and the marginal contribution — useful for validation.
