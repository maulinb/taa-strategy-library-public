# Implementation Spec — Yield-Curve (10Y–2Y) Equity Timing

**File:** `strategy_yieldcurve.py` (class `YieldCurveTiming`)
**Source:** practitioner synthesis. Predictive power of the yield curve for
equity returns is documented in Bauer & Mertens (2018), FRBSF Economic Letter
2018-07 ("Information in the Yield Curve about Future Recessions"), and
Nyberg (2012), "Risk-Return Tradeoff in U.S. Stock Returns over the Business
Cycle" (*J. Financial & Quantitative Analysis* 47(1)).
**Replication status:** practitioner synthesis — no single paper owns this
rule; the defensive-trigger thresholds and the gradual ramp are the
library's own specification.
**Spec scope:** the `YieldCurveTiming` class and its 3 registry modes
(`binary_bil`, `binary_ief`, `gradual`), defined in
`YIELDCURVE_MODE_REGISTRY`.

## 1. Modes

| Mode | Style | Equity | Defensive leg | Defensive destination |
|---|---|---|---|---|
| `binary_bil` | binary | SPY | `cash` → BIL | 100% BIL when triggered |
| `binary_ief` | binary | SPY | `bond` → IEF | 100% IEF when triggered |
| `gradual` | gradual | SPY | `cash` → BIL | BIL share = 1 − equity weight |

All modes share the ticker-role dict `_TICKERS = {equity: SPY, cash: BIL,
bond: IEF}`; the registry's `"tickers"` entry is that shared dict and
`"defensive"` selects the role (`"cash"` or `"bond"`). `self.defensive_ticker`
resolves the role to the ticker. `self.investable = [equity, defensive]`
(two tickers per mode).

## 2. Universe (exact tickers and roles)

- **Risk asset:** `SPY` (all modes).
- **Defensive legs:** `BIL` (T-bill; binary_bil, gradual) and `IEF`
  (intermediate Treasury; binary_ief).
- `DATA_SOURCES`: yahoo `["BIL", "IEF", "SPY"]`; csv `["taa_prices.csv",
  "yieldcurve_spread.csv"]` (parquet/fmp/fred empty).
- **Yield-curve spread (auxiliary, self-loaded):**
  `data/yieldcurve_spread.csv`, column `spread_10y2y` — monthly 10Y–2Y
  Treasury spread in **percentage points** (e.g. 0.84 = 84 bp), FRED
  DGS10−DGS2, last observation of each month, 1976-06-30 → 2026-10-31
  (605 months). Built by `data/pull_yieldcurve_spread.py` from FRED daily
  yields (no API key); regenerated on demand via `ensure_cache`. Loaded
  inside `run_daily_direct` via `_load_spread()` — it does NOT come from the
  runner's price panel. FRED yields are rarely revised, so the series is
  treated as effectively point-in-time.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes (the runner's panel; `main()` uses
  `data/taa_prices.csv` via `ensure_cache`).
- **Month-end definition:** the actual last trading day of each calendar
  month of the price panel — `groupby(index.to_period("M")).tail(1)` on
  rows where any ticker is non-NaN — NOT `resample("ME")`.
- **Spread timing (point-in-time):** for a signal at month-end T (a
  Timestamp), `pos = spread_index.searchsorted(T, side="right") − 1` picks
  the latest monthly spread with date ≤ T — i.e. the spread for calendar
  month M is first usable at month-M's end. A signal requires `pos ≥ 1`
  (current AND previous month's spread must exist); otherwise the month-end
  gets no allocation (warmup). NaN in either → skip.
- **Panel contract:** no `prepare_panel` override — the runner's default
  trims to the common valid period. `run()` calls
  `strip_until_all_tickers_valid(S)`. Note `run_daily_direct` begins with
  `px = prices_daily[self.investable].dropna(how="all")` (keeps rows where
  at least one ticker is valid); `run()`'s strip makes this a no-op on the
  runner path, while `main()` instead does `px[algo.investable].ffill()`.

## 4. Signal computation (per month-end T)

Let `curr` = 10Y–2Y spread (pp) for month M (the month containing T),
`prev` = spread for month M−1.

**Binary modes** (`binary_bil`, `binary_ief`) — defensive trigger:

```
defensive(T) = (curr < 0.0)  OR  (curr < 0.5 AND curr < prev)
```

- `INVERTED_LEVEL = 0.0`: outright inversion → defensive.
- `FLAT_LEVEL = 0.5`: spread below 50 bp **and falling** month-over-month →
  defensive (the "flat and falling" early-warning condition).
- All comparisons strict. Edge cases: `curr == 0.0` exactly is NOT inverted
  (first clause false); `curr == prev` fails the "falling" test (second
  clause false).

**Gradual mode** — continuous equity scaling:

```
eq_w(T) = clip(curr / 1.0, 0.0, 1.0)     # GRADUAL_FULL = 1.0 (100 bp)
```

spread ≥ 100 bp → 100% SPY; spread ≤ 0 → 0% SPY (100% BIL); linear in
between. Units are percentage points, so `curr / 1.0` is the fraction of
the 1-pp full-equity threshold.

## 5. Portfolio construction (per month-end T)

- **Binary:** defensive → `w[defensive_ticker] = 1.0`; else `w[SPY] = 1.0`.
- **Gradual:** `w[SPY] = eq_w`, `w[BIL] = 1.0 − eq_w`.
- Weights always sum to 1.0 on signal months by construction.
- Warmup/skip month-ends keep NaN in the monthly frame; the daily
  forward-fill turns them into zeros via
  `B_d.mask(sums < 1e-12).ffill().fillna(0.0)` — leading all-zero rows are
  trimmed by the runner (`trim_to_first_position`); `main()` trims with
  `(res.B.sum(axis=1) > 1e-12).idxmax()`.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Inversion | Strict `curr < 0.0` |
| Flat-and-falling | Strict `curr < 0.5` AND strict `curr < prev` |
| Gradual scaling | `clip(curr/1.0, 0, 1)`; ties impossible (continuous) |
| Missing spread history | No allocation (warmup skip, not a default leg) |

## 7. Warmup, validity, and start of track record

- No class-level `min_history_*` warmup parameter is set (Algo defaults).
- Binding warmup is the per-mode ticker strip: the track record starts when
  the mode's two tickers are both valid — BIL inception binds
  `binary_bil`/`gradual` (2007-06-01 in the reference run), IEF binds
  `binary_ief` (2002-08-01). The spread series (from 1976) is never binding,
  and its 2-observation requirement (`pos ≥ 1`) is satisfied everywhere in
  the equity window.
- `run()` strips with `strip_until_all_tickers_valid(S)` (per-mode tickers,
  so binary_ief's history is not truncated by BIL's later inception).

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, on the signal schedule (full rebalance
  every month-end, positions or not).
- **Signal → execution (Convention A):** the code comment states it
  explicitly — `B_d[t]` = weights **decided** at close t; the runner's
  `B.shift(1)` applies the one-trading-day execution lag. The signal from
  month-end T's close is effective T+1 and held (forward-filled) until the
  next month-end. No intra-month trading.
- **Daily returns accounting:** `X_d = px.pct_change(fill_method=None)
  .add(1.0).fillna(1.0)`; the runner computes
  `(B.shift(1) * (X − 1)).sum(axis=1)`. `main()` mirrors with
  `(res.B.shift(1) * (res.X − 1)).sum(axis=1)`.

## 9. Worked example

At month-end T: spread = −0.35 pp (inverted), previous month −0.10 pp.
Binary: `curr < 0` → defensive → `binary_bil` holds 100% BIL, `binary_ief`
holds 100% IEF, effective next trading day. Gradual: `eq_w = clip(−0.35, 0,
1) = 0` → 100% BIL. If instead spread = +0.60 pp and rising (+0.45 pp
previous): binary stays 100% SPY (not inverted; ≥ 0.5); gradual holds
60% SPY / 40% BIL. If spread = +0.30 pp and falling (+0.55 pp previous):
binary goes defensive (below 0.5 and falling).

## 10. Reference results (for validation, not for fitting)

From the docstring SOURCE block (measured, strategy as coded):

- `binary_bil`: **8.76% CAGR / 0.55 Sharpe / −55.19% MaxDD**
  (2007-06-01 → 2026-10-11)
- `binary_ief`: **7.96% / 0.50 / −55.19%** (2002-08-01 → 2026-10-11)
- `gradual`: **8.34% / 0.61 / −53.78%** (2007-06-01 → 2026-10-11)
- SPY buy-and-hold over 2007→: 9.79% / 0.61 / −55.19%
- Crisis years: 2008: **−36.2%** (all modes — in equities); 2020:
  +14.8% / +17.3% / +18.8% (bil/ief/gradual); 2022: −14.4% / −26.3% / −5.4%.
- Paper-map row 1009 confirms: `binary_bil` 8.76%/0.55/−55.19%
  (2007–2026); `binary_ief` 7.96%/0.50/−55.19% (2002–2026).

Verdict per the docstring: mixed — the timing helps in 2022 but the 10Y–2Y
signal failed the GFC (re-steepened early; rode the full drawdown). The
gradual mode's 2022 −5.43% is the strategy's best crisis print.

## 11. Known deviations from the sources

1. **Practitioner synthesis, not a replication:** no single publication
   specifies "inverted OR <0.5%-and-falling → defensive". The thresholds
   (0% inversion, 0.5% falling trigger, 1%→0% gradual ramp) are the
   library's parameterization.
2. **10Y–2Y vs 10Y–3M:** Bauer & Mertens (2018) prefer the 10Y–3M spread;
   this implementation uses the market-watched 10Y–2Y (DGS10−DGS2, available
   from 1976). The docstring flags the 10Y–3M variant as the natural fix
   for the GFC failure mode (spread data already supports it).
3. **Execution timing:** T+1 (library no-lookahead convention).

## 12. Known quirks (documented as-is)

- **Same-month spread usability:** the month-M spread value is used at
  month-M's end. The monthly FRED series' last observation of month M is
  published after month-end in real time; the code treats the monthly
  series as point-in-time (FRED yields are rarely revised). This is a
  modeling choice, not a lookahead bug in the code's terms — recorded here
  so a reviewer can judge it.
- **`dropna(how="all")` vs strip:** `run_daily_direct` keeps rows where any
  ticker is valid, but `run()` pre-strips to all-valid, so on the runner
  path month-ends are computed on the fully-valid panel. `main()`'s ffill
  path can emit signal rows earlier — the two entry points can disagree on
  the track-record start by the strip length. Minor; runner path is
  canonical.

## 13. Pseudocode

```
INPUT: daily price panel P for the mode's 2 tickers; monthly spread series
       S (10Y-2Y, pp, month-end dates) from data/yieldcurve_spread.csv
M = actual last trading day of each calendar month in P
for each month-end T in M (chronological, T in calendar month Mm):
    pos = S.index.searchsorted(T, side="right") - 1   # latest spread ≤ T
    if pos < 1:  emit no allocation; continue          # warmup
    curr, prev = S[pos], S[pos-1]
    if either is NaN:  emit no allocation; continue
    if style == "binary":
        defensive = (curr < 0.0) or (curr < 0.5 and curr < prev)  # strict
        w = 100% defensive_ticker if defensive else 100% SPY
    else:  # gradual
        eq = clip(curr / 1.0, 0.0, 1.0)
        w = {SPY: eq, BIL: 1 - eq}
    record w at T                                       # Convention A
# Daily: forward-fill each month-end's w; runner's B.shift(1) makes it
# effective T+1, held constant until the next month-end
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) - 1)
```
