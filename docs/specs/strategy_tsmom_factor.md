# Implementation Spec — Cross-Asset TSMOM Factor (Hurst, Ooi & Pedersen 2017)

**File:** `strategy_tsmom_factor.py` (class `TSMOMFactor`)
**Source:** Hurst, Ooi & Pedersen (2017), "A Century of Evidence on
Trend-Following Investing", Journal of Portfolio Management 44(1),
15–29; Moskowitz, Ooi & Pedersen (2012), "Time Series Momentum", JFE.
**Replication status:** labeled reconstruction. Long-short factor on a
6-ETF universe standing in for the paper's 67 markets.
**Spec scope:** the `TSMOMFactor` class and its mode `tsmom_factor`,
which is defined in `TSMOM_MODE_REGISTRY` but **deliberately OMITTED
from the active `MODE_REGISTRY`** (see §8/§14).

## 1. Modes

| Mode | Registry status | Rule |
|---|---|---|
| `tsmom_factor` | In `TSMOM_MODE_REGISTRY`; **NOT in `MODE_REGISTRY` (`{}`)** — excluded from library runs per the house rule "only run the ones that work" | Per asset: `w_i = sign(ret12_i) × (target_vol / vol36m_i) / N`, capped at ±`max_sleeve_weight`; long-short factor, weights may be negative and do not sum to 1; returns are P&L per $1 of capital |

## 2. Universe (exact tickers and roles)

- **Universe (6 sleeves, 4 asset classes):** `SPY` (US equity), `EFA`
  (developed equity), `TLT` (long Treasuries), `IEF` (intermediate
  Treasuries), `GLD` (gold), `DBC` (commodities) — in this fixed order.
- No cash ticker, no benchmark role. `investable` = the 6 ETFs.
- The 6-ETF universe stands in for the paper's 67 markets (assumption
  A2) — the docstring notes the 67-market diversification is where the
  paper's Sharpe comes from and 6 ETFs can't reproduce it.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes from the runner panel (yahoo: the 6
  tickers; `DATA_SOURCES` declares exactly these).
- **Signal calendar:** month-end closes = last row of each calendar
  month (`groupby(index.to_period("M")).tail(1)`).
- **Signal:** trailing 12-month return `ret12 =
  prices_m.pct_change(12)` — **including** the most recent month (no
  skip). (The paper's signal blends 1m/3m/12m horizons; the docstring
  notes the 12m-only signal performed better on the 6-ETF universe —
  less whipsaw — so the registry mode uses 12m.)
- **Vol scaler:** trailing 36-month realized vol of monthly returns,
  annualized: `vol = ret_m.rolling(36).std() × √12`. Causal.
- Per-sleeve cap: ±1.0 (`max_sleeve_weight`; assumption A1 — the paper
  has no cap; prevents pathological weights when trailing vol
  collapses).

## 4. Signal computation (per month-end T)

For each asset i:

```
w_i(T) = sign(ret12_i(T)) × (target_vol / vol36m_i(T)) / 6
```

- `target_vol = 0.10` (10% vol target per sleeve, then divided by N=6
  — equal-weight sleeves).
- `sign(0) = 0` → zero weight for an exactly-flat 12m return.
- Cap: `w_i` clipped to [−1.0, +1.0].
- **Warmup:** if ANY asset has NaN `ret12` or NaN/non-positive vol at
  T → the whole month is skipped (row stays 0.0). All six sleeves must
  be computable for any position that month.
- Sanity checks: all weights finite (else `RuntimeError`); gross
  exposure `Σ|w|` ≤ 6.0 (else `RuntimeError` — "6x sanity cap"). Note:
  with the ±1.0 per-sleeve cap, gross can never exceed 6.0, so the
  second check is vacuous by construction.

## 5. Portfolio construction (per month-end T)

- Long-short factor: weights are signed, do NOT sum to 1, and are not
  renormalized. Returns are P&L per $1 of capital (dollar P&L divided
  by capital, not a fully-invested portfolio return).
- Typical gross: each sleeve targets 10%/6 ≈ 1.67% vol contribution;
  a sleeve with 15% trailing vol gets `0.10/0.15/6 ≈ 11.1%` weight
  (signed by trend).
- No cash leg, no sum-to-1 assertion (long-short: no sum-to-1
  applies).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Trend sign | `np.sign(ret12)`; exactly 0.0 → zero weight (no position) |
| Vol ≤ 0 or NaN | Whole month skipped (all six sleeves must be valid) |
| Per-sleeve cap | Clip to [−1.0, +1.0] AFTER the vol scaling |
| Gross sanity | `Σ|w| ≤ 6.0` (vacuous given the ±1.0 cap — always passes) |

## 7. Mode-specific gates / overlays

None — a single mode with fixed parameters.

## 8. Warmup, validity, and start of track record

- **Valid start:** `compute_valid_start_date` requires
  `vol_lookback_months + 1 = 37` monthly observations per asset;
  returns the max over assets of the 37th monthly observation.
  Raises `ValueError` if any universe ticker is missing or short.
- **Panel contract:** runner default (no `prepare_panel` override).
  `run(S)` strips leading rows until all 6 tickers are valid
  (`strip_until_all_tickers_valid`), then `run_daily_direct` trims the
  daily track record to `start_date`.
- **REGISTRY EXCLUSION (critical):** the module ends with
  `MODE_REGISTRY = {}` — the mode `tsmom_factor` exists in
  `TSMOM_MODE_REGISTRY` and is constructible via
  `TSMOMFactor.from_registry("tsmom_factor")`, but the runner's active
  registry is empty, so **the strategy does not run in the library**.
  Reason (docstring): "the 6-ETF reduction does not replicate the
  paper (ours 1.63%/0.29/−14.60% on 2009–2026 vs paper 11.2%/1.0 on
  1880–2016)". Revisit only with a broader futures/ETF universe.
- `min_history_months = vol_lookback_months + 1 = 37` (base-class
  attribute).

## 9. Rebalance schedule and execution timing

- **Rebalance:** monthly. Sleeve weights are recomputed from each
  month-end's 12m signal and 36m vol.
- **Signal → execution:** month-end close signals; positions applied
  to the NEXT month (no lookahead). Monthly weights are reindexed onto
  the daily calendar and forward-filled; the daily return uses the
  previous day's weights (the smoke test applies `B.shift(1)` —
  Convention A, the runner applies the t+1 lag).
- **Between signals:** weights held constant (forward-filled) each
  trading day until the next month-end.

## 10. Worked example

At month-end T: 12m returns SPY +20%, EFA +12%, TLT −4%, IEF −2%,
GLD +8%, DBC +15% (all valid); 36m annualized vols 16%, 18%, 12%,
8%, 20%, 25%. Sleeve weights: SPY +0.10/0.16/6 = +10.4%; EFA
+0.10/0.18/6 = +9.3%; TLT −0.10/0.12/6 = −13.9%; IEF −0.10/0.08/6 =
−20.8%; GLD +0.10/0.20/6 = +8.3%; DBC +0.10/0.25/6 = +6.7%. All
within ±1.0. Net weight +0.0% (dollar-neutral this month by
coincidence), gross 69.4%. The weights take effect the next trading
day; the month's P&L per $1 capital = Σ w_i × r_i.

## 11. Reference results (for validation, not for fitting)

- Paper (1880–2016, 67 markets, net of costs): **11.2%/yr, vol ~9.7%,
  Sharpe ~1.0**; positive in 8 of the 10 worst 60/40 drawdowns;
  positive in every decade since 1880.
- Ours (docstring NOTE, 6-ETF, 2009–2026): **1.63% CAGR / 0.29 Sharpe
  / −14.60% MaxDD** — does not replicate the paper; crisis alpha
  partially held (2022 +6.3%) but 2020 whipsawed (−1.7%). Status:
  "not yet validated vs paper figures" (SOURCE block) — the NOTE's
  figures are the working comparison.
- The smoke test (`main()`) additionally prints calendar-year returns
  for 2008, 2020, 2022 as a crisis-alpha check.

## 12. Known deviations from the paper / write-up

1. **Long-short vs long-only (DOC CONTRADICTION — see §14):** the
   paper is long-short; the SOURCE block claims "Long-only ETF
   implementation" but the CODE is long-short (signed weights). The
   class docstring's "Long-short factor" paragraph describes the
   actual behavior.
2. **Universe:** 6 ETFs vs the paper's 67 markets (assumption A2).
3. **Signal:** 12m-only vs the paper's 1m/3m/12m blend (12m tested
   better on the 6-ETF universe).
4. **Per-sleeve cap** at ±100% (assumption A1; the paper has no cap).
5. **Window** excludes 2008 (the best TSMOM year) on real-ETF data.

## 13. Pseudocode

```
INPUT: daily close panel P for {SPY,EFA,TLT,IEF,GLD,DBC}
M = last trading day of each calendar month in P   (groupby tail(1))
rM = M.pct_change()                                  # monthly returns
ret12 = M.pct_change(12)                             # 12m signal, no skip
vol36 = rM.rolling(36).std() * sqrt(12)              # ann. trailing vol
for each month-end T in M:
    if any NaN in ret12[T] or any NaN/non-positive in vol36[T]: emit zero row; continue
    for each asset i:
        w = sign(ret12[i,T]) * 0.10 / vol36[i,T] / 6
        w = clip(w, −1.0, +1.0)
        B[T, i] = w
    assert all finite; assert Σ|w| ≤ 6.0
ffill monthly rows onto daily index from valid start date
P&L per $1: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)   # t+1 execution; signed
```

## 14. Known code quirks / bugs (as-is behavior)

1. **DOC-vs-CODE contradiction on long-only vs long-short
   (CODE-BUG in documentation, code is authoritative):** the SOURCE
   block says "What we implemented: Long-only ETF implementation"
   and ALGORITHM INTUITION describes "hold it when its trailing
   12-month return is positive, drop it when negative" — but the code
   computes SIGNED weights (`np.sign(ret12)`, negative for negative
   12m returns, i.e. SHORT positions) and the class docstring itself
   says "Long-short factor: weights may be negative and do not sum to
   1; returns are P&L per $1 of capital." **The code is long-short;
   the SOURCE/INTUITION "long-only" wording is wrong.** A builder must
   implement the signed version. Flagged for the fix wave (doc fix).
2. **PAPER-UNIQUE ITEMS contradicts SOURCE:** it claims "No documented
   deviations — implemented per source spec. Replication status:
   unmapped." while the SOURCE block documents deviations A1/A2, the
   12m-only signal change, and "labeled reconstruction" status. The
   SOURCE block is authoritative; the PAPER-UNIQUE ITEMS paragraph is
   stale boilerplate. Flagged for the fix wave (doc fix).
3. **`MODE_REGISTRY = {}` is deliberate, not an accident** — but any
   tooling that enumerates `MODE_REGISTRY` to discover modes will
   silently skip this strategy. The discoverable registry is
   `TSMOM_MODE_REGISTRY`. A builder wiring this into the runner must
   decide deliberately whether to re-add it.
4. **The 6x gross sanity cap is vacuous** given the ±1.0 per-sleeve
   cap — it can never trigger. Harmless.
5. **`main()` iterates `TSMOM_MODE_REGISTRY`** (not `MODE_REGISTRY`),
   so the smoke test runs even though the library registry is empty —
   correct, but a reader comparing "registered modes" across files
   must look at the right dict.
