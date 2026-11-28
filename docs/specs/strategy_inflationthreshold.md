# Implementation Spec — Inflation Threshold Sector Rotation (Valadkhani et al. 2025, labeled reconstruction)

**File:** `strategy_inflationthreshold.py` (class `InflationThreshold`)
**Source:** Valadkhani, A., O'Mahony, M. & Marashdeh, H., "Inflation Threshold
Sector Rotation", Journal of Investing (Alternative Investments), 2025,
doi: 10.3905/jai.2025.1.244.
**Replication status:** LABELED RECONSTRUCTION. The paper is paywalled; only
the headline facts are public (nine US sectors each have a specific
annual-inflation threshold in the 1.14%–3.44% band; below its threshold a
sector benefits from inflation, above it the effect reverses). The exact
per-sector thresholds, sector definitions, and portfolio construction are NOT
publicly documented.
**Spec scope:** the `InflationThreshold` class and its single registry mode.

## 1. Modes

| Mode | Description |
|---|---|
| `inflationthreshold` | 9-sector threshold tilt, monthly (the only mode) |

Registry parameters (from `INFLATIONTHRESHOLD_MODE_REGISTRY`):
`w_tailwind = 2.0`, `w_headwind = 0.5`.

## 2. Universe (exact tickers and roles)

Ticker roles (registry `"tickers"`, `{"sectors": SECTORS}`):
- `"sectors"`: the **9 Select Sector SPDRs**, in threshold order (lowest first):
  `XLU, XLP, XLV, XLY, XLK, XLF, XLI, XLB, XLE`

Per-sector inflation thresholds (**[D1] — interpolated, NOT from the paper**):
`np.linspace(1.14, 3.44, 9) / 100`, assigned in the documented
economic-sensitivity order (utilities lowest — hurt first by inflation;
energy highest — benefits most):

| Sector | Threshold |
|---|---|
| XLU | 1.14% |
| XLP | 1.4275% |
| XLV | 1.715% |
| XLY | 2.0025% |
| XLK | 2.29% |
| XLF | 2.5775% |
| XLI | 2.865% |
| XLB | 3.1525% |
| XLE | 3.44% |

The ordering is our judgment (labeled reconstruction); the band endpoints
(1.14%–3.44%) are the paper's published band.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes for the 9 sector ETFs (Yahoo via
  `load_prices_with_fallback` in `main`; runner panel in library runs).
- **Inflation:** monthly CPI YoY (decimal) from `data/fred_cache.csv`
  (`CPIAUCSL`, month-end stamped, `cpi/cpi.shift(12) − 1`).
- **Signal calendar:** last valid trading day of each calendar month
  (`groupby(to_period("M")).tail(1)` on rows with any valid price).
  **Partial-month hygiene** (ported from strategy_jpmduration [R7], fixed
  2026-10-13): the last calendar month is dropped **only** when its last
  trading day is more than 3 days before the calendar month-end; a complete
  month ending on a Friday is kept (the old exact-equality check dropped it,
  leaving stale prior-month weights via ffill).
- **PIT CPI rule [D3]:** at signal month-end M, only CPI through M−1 is
  knowable (released mid-M+1), so the signal uses
  `π = yoy.loc[(M − 1 month).to_timestamp("M")]`.
  Months with no knowable CPI emit nothing (warmup).

## 4. Signal computation (per signal month-end T)

For each sector s with threshold τ_s (§2 table):

```
π = CPI YoY known at T (through T-1 month)
tilt_s = 2.0  if π < τ_s        (tailwind)
tilt_s = 0.5  if π > τ_s        (headwind)
tilt_s = 1.0  if π == τ_s       (knife-edge; base weight)
w_s = tilt_s / Σ_tilt           (normalized to sum 1.0)
```

**[D4]:** when inflation is above ALL thresholds (e.g. 2022, >3.44%) every
sector is 0.5x → the portfolio is effectively **equal-weight**; when below all
thresholds, also effectively equal-weight. The rule only discriminates when π
sits inside the band.

## 5. Portfolio construction

- Always ~100% long the 9 equity sectors; the tilts only reshape the
  cross-section (relative-return strategy — its drawdowns are the market's
  drawdowns).
- Any month whose weights do not sum to 1.0 within 1e-10 raises `RuntimeError`.
- **Costs:** none modeled.

## 6. Comparison-edge summary (normative)

| Decision | Rule (as coded) |
|---|---|
| Threshold comparison | strict `<` (tailwind) / strict `>` (headwind); exact equality → 1.0x |
| CPI vintage | M−1 at signal month-end M (publication lag, no lookahead) |
| Partial last month | dropped only if >3 days before calendar month-end |
| No CPI yet | no emission (warmup), not zero-filled |

## 7. Warmup, validity, and start of track record

- Track record starts at `monthly_weights.index[0] + 1 day` (the first month
  with knowable CPI); `start_date = first emission + 1 day`.
- Inactive rows (sum < 1e-12) are excluded before the sum check and the daily
  build.
- **Panel contract (Oct 18, 2026):** the class does **not** override
  `prepare_panel` and sets neither `PIT_MANAGED_UNIVERSE` nor `SELF_LOADING`,
  so the runner applies the **default contract — trim to the common valid
  period** (`panel.dropna(how="any")`). All signals (month-end closes, CPI
  through M−1) need only concurrently-valid data, so the default trim is
  correct here.

## 8. Rebalance schedule and execution timing

- **Monthly.** Decision-month weights stored under Repo Convention A
  (`B[t]` = decided at close t, no internal shift — comment cites Convention A
  explicitly); the runner's `B.shift(1)` applies them from the next trading
  day. Forward-filled daily between signals; no intra-month trading.

## 9. Worked example

Suppose at month-end T (signal uses CPI through T−1): π = 2.5%.

- Tailwind (π < τ): XLF (2.5775%), XLI (2.865%), XLB (3.1525%), XLE (3.44%) → 2.0x each
- Headwind (π > τ): XLU, XLP, XLV, XLY, XLK → 0.5x each
- Σ tilt = 4·2.0 + 5·0.5 = 10.5 → XLF/XLI/XLB/XLE get 2/10.5 ≈ 19.05% each;
  the other five get 0.5/10.5 ≈ 4.76% each.

## 10. Reference results (for validation, not for fitting)

- **9.37% CAGR / 0.55 Sharpe / −52.98% MaxDD (1999-01-04 → 2026-10-14).**
- Not validatable against published numbers (paywalled; no public figures).
  Tilt direction verified against the threshold rule on sampled months;
  2022-06 (inflation above all thresholds) correctly collapses to ~equal-weight
  (asserted in `main()`).
- Paper-map row: `data/paper_algorithm_map.csv` (search
  `strategy_inflationthreshold.py`).

## 11. Known deviations from the paper (labeled reconstruction)

1. **[D1]** Per-sector thresholds are interpolated (`linspace(1.14, 3.44, 9)`);
   the sector *ordering* is our economic-sensitivity judgment.
2. **[D2]** Tilt sizes (2x / 0.5x) are our construction choice; the paper does
   not publish its weighting scheme.
3. **[D3]** "Annual inflation" = CPI YoY % with a 1-month publication lag.
4. **[D4]** Outside-the-band behavior (collapses to equal-weight) is a
   consequence of our tilt choice, not the paper's.
5. No transaction costs.

## 12. Pseudocode

```
INPUT: daily closes for the 9 sector ETFs; monthly CPIAUCSL
yoy = CPI/CPI.shift(12) - 1  (month-end stamped)
for each signal month-end T (last valid trading day; drop partial last month if >3d short):
    π = yoy at (T - 1 month)              # latest knowable CPI
    if π missing or non-finite: emit nothing; continue
    for each sector s: tilt_s = 2.0 if π<τ_s else 0.5 if π>τ_s else 1.0
    w_s = tilt_s / Σ tilt                 # sums to 1.0
    assert Σw == 1.0 (1e-10)
    emit w as decision-month weights (Convention A)
daily: ffill month-end weights; start track record at first emission + 1 day
```
