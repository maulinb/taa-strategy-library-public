# Implementation Spec — Volatility Carry (listed proxy; Khalfallah & Tessaromatis FAJ 2026)

**File:** `strategy_volcarry.py` (class `VolCarry`)
**Source:** Khalfallah & Tessaromatis (2026), Financial Analysts Journal —
"Volatility Carry Strategies Across Global Asset Classes" (as cited in the
FAJ 2026 survey; second-tier academic candidate, concept-level spec).
**Replication status:** LABELED RECONSTRUCTION. The authors' implementation
is OTC (variance swaps / OTC option structures); their exact carry
definitions, thresholds, and weighting rules are undisclosed. Everything
here beyond the broad idea is a listed-proxy choice — do NOT attribute
numbers to Khalfallah & Tessaromatis.
**Spec scope:** the `VolCarry` implementation and its single registry mode
`volcarry`.

## 1. Modes

| Mode | Structure |
|---|---|
| `volcarry` | Two 50% sleeves: (A) equity vol carry via VIX term-structure slope → SVXY/VIXY/BIL; (B) cross-asset vol-compression ranking over SPY/TLT/GLD. Monthly rebalance. |

Label: "Volatility Carry (listed proxy: SVXY/VIXY term-structure + cross-asset vol ranking)".

## 2. Universe (exact tickers and roles)

Per-algorithm ticker roles (`VOLCARRY_MODE_REGISTRY["volcarry"]["tickers"]`):

| Role | Ticker | Purpose |
|---|---|---|
| `shortvol` | `SVXY` | short-vol ETP (0.5x inverse short-term VIX futures post-Feb-2018; 1x inverse before) |
| `longvol` | `VIXY` | long-vol hedge ETP |
| `eq` | `SPY` | cross-asset candidate |
| `bond` | `TLT` | cross-asset candidate |
| `gold` | `GLD` | cross-asset candidate |
| `cash` | `BIL` | cash leg |

`self.investable = sorted({SVXY, VIXY, SPY, TLT, GLD, BIL})` =
`["BIL","GLD","SPY","SVXY","TLT","VIXY"]`. There is no
`required_tickers()` method — discovery uses `DATA_SOURCES` (yahoo:
`BIL, GLD, SPY, SVXY, TLT, VIXY`). The VIX term-structure inputs
(`VIX`, `VIX3M`) are NOT in the registry tickers; they come from caches
(§3).

## 3. Data inputs and point-in-time timing

- `_load_inputs()` (via `ensure_cache`): `taa_prices.csv` (SPY, TLT,
  GLD, BIL), `volcarry_etf_cache.csv` (SVXY, VIXY), `vix_cache.csv`
  (^VIX spot), `vix3m_cache.csv` (VIX3M). Fails loudly if a cache is
  missing. Raises `ValueError` if `taa_prices.csv` lacks SPY/TLT/GLD/BIL.
- Index convention: `taa_prices.csv` is on a **calendar-day index**
  (weekends/holidays present as NaN); `_load_inputs` does `.ffill()` on
  the joined frame, so weekend rows are forward-filled and rolling
  windows treat them as zero-change days. Leading NaNs (pre-inception
  SVXY/VIXY) are preserved for the valid-start logic.
- Signal calendar: `m_ends` = last row of each calendar month with any
  non-NaN (`groupby(period).tail(1)` on the ffilled frame) — i.e.
  effectively the last calendar day of the month (may be a weekend row
  after ffill; see quirk §13).
- **Self-loading:** `run(S)` replaces S with `_load_inputs()` whenever S
  is None or lacks `VIX`/`VIX3M` columns — in library runs the panel
  always lacks them (VIX3M is stripped as junk), so the strategy always
  self-loads. Panel contract: strategy-declared self-load, NOT the
  runner default.
- All rolling statistics (slope z over 252d; 21d/252d realized vols) are
  trailing-only through day t.

## 4. Signal computation (per month-end t)

**Parameters** (all practitioner choices, OUR SPEC):

| Parameter | Value | Meaning |
|---|---|---|
| `SLOPE_Z_LONG` | +0.5 | slope z above → short vol (carry attractive) |
| `SLOPE_Z_HEDGE` | −1.5 | slope z below → long-vol hedge |
| `SLOPE_Z_LOOKBACK` | 252 | trading days for the slope z-score |
| `SVXY_VOL_TARGET` | 0.15 | annualized vol target for the SVXY leg |
| `RV_SHORT` | 21 | short realized-vol window (days) |
| `RV_LONG` | 252 | long realized-vol window (days, median) |
| `SLEEVE_A` / `SLEEVE_B` | 0.50 / 0.50 | sleeve weights |
| `VIXY_HEDGE_FRAC` | 0.50 | fraction of sleeve A in VIXY when hedging |

- `slope(d) = VIX3M(d) − VIX(d)`; `slope_z(t)` = z-score over trailing
  252 days (rolling mean / sample std).
- `rv_short(t)` = 21d rolling std of daily returns × √252 (annualized),
  per investable ticker; `rv_long_med(t)` = 252d rolling MEDIAN of that
  series, per ticker.

**Sleeve A (equity vol carry), evaluated on `slope_z(t)` = z:**

- If `z > +0.5`: short vol. SVXY weight = vol-scaled:
  `w = min(0.50, 0.50 × 0.15 / sig)` where `sig = rv_short(t, SVXY)`;
  if `sig` is NaN or ≤ 1e-8, `w = 0.50` (unscaled). Rest of sleeve A
  (`0.50 − w`) in BIL.
- elif `z < −1.5`: carry hostile → long-vol hedge: `0.50 × 0.50 = 0.25`
  in VIXY, remaining `0.25` in BIL.
- else (band −1.5 ≤ z ≤ +0.5): whole sleeve A (`0.50`) in BIL.

**Sleeve B (cross-asset vol-carry ranking):** for each of SPY/TLT/GLD,
`pressure = rv_short / rv_long_med − 1` at t (both must be non-NaN and
long-med > 1e-8). If at least one asset has a valid pressure: hold the
most vol-compressed market (`min` pressure) at the full sleeve weight
`0.50`. Ties: `min()` over the dict → first-insertion order, i.e. **SPY
wins ties** (cross_assets = [SPY, TLT, GLD]). If NO asset has a valid
pressure: the whole sleeve B goes to BIL.

Comparisons are strict (`>` / `<`).

## 5. Portfolio construction (per month-end t)

- Sleeve A rows: `{SVXY: w, BIL: 0.50−w}` / `{VIXY: 0.25, BIL: 0.25}` /
  `{BIL: 0.50}`.
- Sleeve B: `{pick: 0.50}` or `{BIL: 0.50}` (no valid pressure).
- Total BIL = sleeve-A cash + sleeve-B cash. Book always sums to 1.0;
  `run_daily_direct` enforces this with a hard `RuntimeError` (atol
  1e-10) on any active day whose weights deviate.
- No leverage; no shorts. SVXY's own −0.5x inverse exposure is inside
  the ETP.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| `z == +0.5` / `z == −1.5` exactly | Middle band → sleeve A all cash |
| Sleeve-B pressure tie | SPY (insertion order) wins |
| SVXY vol unknown | Unscaled 50% sleeve weight |
| No valid pressure anywhere | Sleeve B → BIL |

## 7. No additional gate

The slope z-score is the only regime input.

## 8. Warmup, validity, and start of track record

- `min_history_months = 14` (class-level).
- **Valid start (as coded):** `need_days = 252 + 252 + 21 + 30 = 555`
  business days after the first date where ALL investable columns are
  non-NaN (`px.dropna().index[0]`); `start_date` = first panel index ≥
  that. In practice the binding leg is SVXY inception (2011-10-03) →
  start ≈ 555 BDays later ≈ late 2013 (docstring: "observed in-sample,
  2013-11").
- `B_m` is additionally kept from `start_date − 2 calendar months` so
  the ffill has a signal to carry into the start (the runner trims
  leading all-zero rows).
- Note the warmup formula double-counts: the 252d slope window and the
  252d RV-median window overlap in reality, but the code simply sums
  them plus 30 BDays of slack — conservative by construction.

## 9. Rebalance schedule and execution timing

- **Frequency:** monthly. Signal at month-end t; weights forward-filled
  to daily (`B_m.reindex(combined).ffill()`) and held through the month.
- **Signal → execution:** Convention A — B is decision-date; the
  runner's `B.shift(1)` executes from the next trading day. The code
  does NOT pre-shift. `main()` replicates with `res.B.shift(1)` and
  additionally trims to the first active day before computing stats.
- `X_d` = daily gross returns on the six investable tickers.
- `main()` writes `data/volcarry_validation.csv` (CAGR/Sharpe/MaxDD/
  window per mode).

## 10. Worked example

Month-end t: slope z = +1.2 (steep contango); SVXY 21d realized vol =
0.60 (60% ann.); pressures: SPY +0.10, TLT −0.30, GLD −0.05.

- Sleeve A: `z > 0.5` → short vol: `w = min(0.50, 0.50×0.15/0.60) =
  0.125` in SVXY, `0.375` in BIL.
- Sleeve B: lowest pressure = TLT (−0.30) → 0.50 in TLT.
- Book: SVXY 12.5%, TLT 50%, BIL 37.5%. Effective next trading day.

## 11. Reference results (for validation, not for fitting)

- Strategy-specific: `data/volcarry_validation.csv` (written by
  `__main__`). The paper-map row was NOT edited by the build (docstring:
  "add a row manually if you want this strategy mapped").
- Documented episodes (observed in-sample, 2013-11 → 2026-10): MaxDD
  −42.5% (Mar 2020 → Sep 2022); 2021 −19.3% (SVXY whipsaw); 2022 −13.6%
  (Sleeve B sat 50% in GLD through gold's −22% drawdown); 2024 −14.1%
  (Sleeve B held TLT 8/12 months while TLT −8%, GLD +27%); Feb 2018
  Volmageddon: the term-structure gate had already cut SVXY before
  Feb 5–6 and the VIXY hedge offset part — full-year 2018 printed
  +3.4%.

## 12. Known deviations / OTC-to-listed gap (from the docstring)

1. The paper's carry is implied-minus-realized vol on OTC variance
   swaps; we observe no implied vol for bonds/gold, so Sleeve B is a
   realized-vol-compression ranking — a vol-timing tilt, NOT a literal
   short-vol position. Only Sleeve A is genuinely short vol.
2. SVXY is a 0.5x inverse VIX-futures ETP (1x before the Feb-2018
   reset), not a variance swap; it has compounding drag and termination
   risk (XIV died Feb 2018; SVXY itself was deleveraged then).
3. No delta hedging, no transaction-cost model; static monthly sleeves.
4. All thresholds (slope z +0.5/−1.5, 15% vol target, 21d/252d windows,
   50/50 sleeves) are our practitioner choices.

## 13. Pseudocode

```
INPUT: daily closes SPY, TLT, GLD, BIL (taa_prices.csv, ffilled incl. weekends);
       SVXY, VIXY (volcarry_etf_cache.csv); daily VIX, VIX3M
slope(d) = VIX3M(d) − VIX(d);  z(t) = zscore(slope, 252d)
rvS(t) = 21d ann. realized vol per ticker; rvL(t) = 252d median of rvS
for each month-end t (last calendar row with data):
    # Sleeve A (0.50 of book)
    if z > +0.5:  w = min(0.50, 0.50*0.15/rvS(SVXY,t)) (0.50 if rvS unknown)
                  A = {SVXY: w, BIL: 0.50−w}
    elif z < −1.5: A = {VIXY: 0.25, BIL: 0.25}
    else:          A = {BIL: 0.50}
    # Sleeve B (0.50 of book)
    pressure(a) = rvS(a,t)/rvL(a,t) − 1 for a in {SPY, TLT, GLD}
    B = {argmin pressure: 0.50} if any valid else {BIL: 0.50}   # ties → SPY
    row(t) = A + B     # sums to 1.0; hard-checked
# track record starts 555 BDays after first all-investable date
# B is monthly decision-date; ffill to daily; execution t+1 via runner's B.shift(1)
portfolio daily return: r(d) = Σ_i B_i(d−1) × (X_i(d) − 1)
```

**CODE QUIRKS (as-is):**
- `m_ends` is computed on the ffilled calendar-day frame, so the
  "month-end" signal row can be a weekend/holiday row whose values are
  Friday's carried forward — the signal is still PIT (uses data through
  that date), but the recorded signal date may be a non-trading day.
- The 555-BDay warmup double-counts overlapping windows (conservative).
- `run()` self-loads whenever the panel lacks `VIX`/`VIX3M` — the
  library case always — so the runner-passed panel is unused in
  practice.
