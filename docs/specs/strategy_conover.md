# Implementation Spec — Conover Monetary Sector Rotation

**File:** `strategy_conover.py` (class `ConoverMonetary`)
**Source:** Conover, Jensen, Johnson & Mercer (2008), "Sector Rotation and
Monetary Conditions", *Journal of Investing* 17(1):34–46.
**Replication status:** verified replication.
**Spec scope:** the single registry mode `conover_monetary` (class
`ConoverMonetary`).

## 1. Modes

| Mode | Signal | Expansive leg | Restrictive leg |
|---|---|---|---|
| `conover_monetary` | FRED DFF MoM direction | 6 cyclicals, equal weight | 4 defensives, equal weight |

`MODE_PARAMS = {"conover_monetary": {}}` — one mode, no parameters.

## 2. Universe (exact tickers and roles)

**Cyclicals (6, expansive regime):** `XLY, XLC, XLI, XLK, XLF, XLB`
(in this fixed order).

**Defensives (4, restrictive regime):** `XLE, XLP, XLV, XLU`
(in this fixed order).

**Cash:** `BIL` — declared in `self.tickers` (and in `DATA_SOURCES`) but
**never assigned a weight by the current logic** (see §12.1). All weight
is always in sectors.

Full declared universe = the 11 tickers above. `run()` strips the input
frame to the first date on which all 11 are non-NaN
(`strip_until_all_tickers_valid`); the binding (youngest) ticker is
**XLC** (incepted June 2018), which sets the track-record start.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for the 11 tickers (Yahoo
  `auto_adjust=True`). Used only for return computation and for the
  month-end signal grid — the regime signal itself comes from FRED.
- **Fed funds rate:** FRED series **DFF** (effective federal funds rate,
  daily, in percent, e.g. 4.33) via `load_fred_with_fallback("DFF")`,
  reduced to month-end last values (`month_end(..., "last")`) and
  forward-filled. This is the ONLY signal input.
- **Signal calendar:** actual last trading day of each calendar month
  (groupby calendar month, take last row — not `resample("ME")`).
- The regime loop iterates over the month-ends of the (stripped) price
  panel; at each month-end it reads the DFF month-end value for that
  same calendar month-end from the independently loaded FRED series.
  If a panel month-end is absent from the FRED month-end index, the
  regime is left unchanged for that month (no update, no error).

## 4. Signal computation (per signal date T = month-end)

Let F(T) = DFF month-end value for calendar month containing T (percent),
F(T−1m) = DFF month-end value for the previous calendar month.

```
if F(T) and F(T-1m) both non-NaN:
    if F(T) < F(T-1m) - 0.01:  regime = "expansive"    # easing: cut > 1bp
    elif F(T) > F(T-1m) + 0.01: regime = "restrictive" # tightening: hike > 1bp
    else: regime unchanged                             # |Δ| ≤ 1bp: hold
else: regime unchanged
```

- **Initial regime:** `"expansive"` (cyclicals) before the first
  month-end with usable DFF data.
- **Rebalance only on turns:** the regime is a persistent state; weights
  change only when the MoM direction crosses the ±0.01 (±1bp) threshold.
  Small moves and flat prints keep the prior regime.
- **DFF unavailable:** if `load_fred_with_fallback("DFF")` raises, the
  strategy silently assumes easing forever (regime stays `"expansive"`);
  see §12.2.

## 5. Portfolio construction (per signal date T)

- Regime `"expansive"`: `w = 1/6` each in `XLY, XLC, XLI, XLK, XLF, XLB`;
  0 elsewhere.
- Regime `"restrictive"`: `w = 1/4` each in `XLE, XLP, XLV, XLU`;
  0 elsewhere.
- `BIL` weight is always 0 (declared but unused).
- Weights sum to exactly 1.0 on every signal date. Monthly target
  weights are forward-filled onto the daily index between signals.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Easing vs tightening | Strict ±0.01 (1bp) bands; `curr < prev − 0.01` → easing, `curr > prev + 0.01` → tightening |
| Exactly ±0.01 move | No regime change (both strict inequalities fail) |
| Missing DFF at T or T−1m | Regime unchanged (no update) |
| Panel month-end missing from FRED month-end index | Regime unchanged |
| DFF load failure | Fallback: regime pinned to `"expansive"` (silent) |

## 7. Gates/filters

None. There is no secondary gate, no momentum filter, and no cash
trigger — the regime state alone determines the sleeve.

## 8. Warmup, validity, and start of track record

- **No indicator warmup:** the signal needs only the current and prior
  month-end DFF values, both drawn from the full, independently loaded
  FRED series. There is no rolling window over prices.
- `run()` strips the input panel to the first date on which all 11
  declared tickers are valid (binding: XLC, June 2018) and computes
  signals on the stripped panel.
- The first signal month-end on/after the strip date sets the first
  weights; the reported track record starts there (2018-06-29 in the
  reference data), with returns earned from the next trading day.
- **Panel contract (Oct 18, 2026): DEFAULT — runner pre-trim to the
  common valid period is benign.** Rationale: the strategy's only
  history-dependent input is the FRED DFF series, which is loaded
  independently with full history; the price panel supplies only the
  return series and the month-end grid. The binding trim ticker (XLC)
  has no pre-trim history to destroy, and the code's own
  `strip_until_all_tickers_valid` in `run()` reproduces the runner
  trim identically. No warmup history is consumed from the price panel.
  **No code follow-up needed.**

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly check; actual trades occur only on
  regime turns (infrequent by design).
- **Signal → execution:** Convention A — the month-end-T signal is
  decision-aligned (recorded at T) and takes effect on the next trading
  day (T+1) via the runner's `B.shift(1)`. No lookahead.
- **Between signals:** target weights held constant (forward-filled
  daily). No intra-month trading.

## 10. Worked example

DFF month-ends: Dec 2022 = 4.10, Jan 2023 = 4.33, Feb 2023 = 4.57,
Mar 2023 = 4.83, Apr 2023 = 4.83, May 2023 = 5.02.

- End-Jan 2023: 4.33 > 4.10 + 0.01 → `restrictive` →
  XLE/XLP/XLV/XLU at 25% each.
- End-Feb: 4.57 > 4.33 + 0.01 → stays `restrictive` (no trade).
- End-Apr: 4.83 vs 4.83 → |Δ| = 0 ≤ 0.01 → regime unchanged
  (`restrictive`, no trade).
- End-May: 5.02 > 4.83 + 0.01 → stays `restrictive`.
- Suppose end-Jun prints 4.75: 4.75 < 5.02 − 0.01 → `expansive` →
  trade to XLY/XLC/XLI/XLK/XLF/XLB at 1/6 ≈ 16.67% each, effective
  the next trading day.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `conover_monetary`: **13.55% CAGR / 0.674 Sharpe / −35.93% MaxDD**
  (2018-06-29 → 2026-10-16). Track record starts at XLC inception
  (the youngest cyclical).

**History:** the docstring's older figures (11.24% / 0.60 / −37.26%,
2018-06-29 → 2026-10-09) pre-date the Oct 12, 2026 fixes (missing
`run()` method added; execution standardized to Convention A t+1) —
do not use. The figures above are post-fix.

## 12. Known deviations from the paper / code observations

1. **BIL is declared but never held.** `self.tickers` includes `BIL`
   (and `DATA_SOURCES` lists it), but the weighting logic assigns it
   0.0 on every signal date — the portfolio is always 100% in one of
   the two sector sleeves. A builder replicating from this spec must
   reproduce this (BIL weight = 0 always), not "fix" it.
2. **Silent easing fallback:** if the FRED DFF load fails, the
   strategy pins the regime to `"expansive"` with only a caught
   exception — no loud error. (Runner-data-boundary rules would prefer
   a loud failure; the code as written falls back silently.)
3. **FRED DFF proxy:** the paper's signal is turning points in the
   Fed *discount* rate; this implementation uses the effective Fed
   funds rate (FRED DFF) MoM direction with a ±1bp dead band.
4. **Execution timing:** month-end signal, T+1 execution (library
   Convention A).
5. Durham (2005) methodological critique is acknowledged in the
   docstring and labeled, not implemented.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for the 11 tickers; FRED DFF daily series
FED_m = month-end-last values of DFF, forward-filled      # percent units
M = actual last trading day of each calendar month in P   # stripped panel
regime = "expansive"
for each signal date T in M (chronological):
    if T in FED_m.index:
        curr = FED_m[T]; prev = FED_m[previous month-end in FED_m.index]
        if both non-NaN:
            if curr < prev - 0.01:      regime = "expansive"
            elif curr > prev + 0.01:    regime = "restrictive"
            # else: hold regime
    w = zero vector over the 11 tickers
    if regime == "expansive":  w[XLY,XLC,XLI,XLK,XLF,XLB] = 1/6
    else:                      w[XLE,XLP,XLV,XLU] = 1/4
    # BIL stays 0.0 always (§12.1)
    emit w as target weights for signal date T
forward-fill monthly weights to daily; runner shifts B by 1 trading day (T+1)
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
