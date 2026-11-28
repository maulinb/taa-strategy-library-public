# Implementation Spec — Defensive vs Cyclical Sector Spread + Sector Rotation

**File:** `strategy_defcyc.py` (class `DefCycTactical`)
**Source:** Original research — the user's defensive/cyclical spread
direction (Oct 10, 2026). Academic basis cited in-file: late-cycle
defensive rotation (Stovall, S&P Capital IQ); the value-vs-momentum
sector question follows Asness et al. on value/momentum across asset
classes.
**Replication status:** original research (paper map: "unmapped").
**Spec scope:** the four modes `defcyc_warning`, `defcyc_binary`,
`defcyc_valuation`, `defcyc_sector_mom`.

## 1. Modes

| Mode | Type | Rule |
|---|---|---|
| `defcyc_warning` | Spread timing (SPY/BIL) | spread > +5% → 50% SPY / 50% BIL; spread < −5% → 100% SPY; else 80% SPY / 20% BIL |
| `defcyc_binary` | Spread timing (SPY/BIL) | spread > +3% → 100% BIL; else 100% SPY |
| `defcyc_valuation` | Annual sector rotation | Equal-weight the constituents of the 3 cheapest sectors by P/E z-score; rebalance each March |
| `defcyc_sector_mom` | Annual sector rotation | Equal-weight the constituents of the 3 best 12m-momentum sectors; rebalance each February |

Spread thresholds (+5%/−5%, +3%) are the implementer's spec (A1), chosen
as ~1-sigma-ish 3m spread moves, not fit to returns. The valuation
framework (z-score, 3-cheapest/3-best, rebalance timing) is the
implementer's spec (A2).

## 2. Universe (exact tickers and roles)

**Spread modes:**
- Spread baskets: defensive `XLU` (utilities) + `XLP` (staples) + `XLV`
  (healthcare), equal-weighted; cyclical `XLK` (tech) + `XLY`
  (discretionary) + `XLI` (industrials), equal-weighted. All six XL*
  ETFs launched Dec 1998.
- Timing legs: `SPY` (equity), `BIL` (T-bill cash).
- `DATA_SOURCES` yahoo: `["SPY", "BIL", "XLU", "XLP", "XLV", "XLK",
  "XLY", "XLI"]`. Sector ETF closes also cached in
  `data/sector_etf_prices.parquet`.

**Rotation modes:**
- Constituent panel: `data/sp500_prices.parquet` (daily closes).
- Sector mapping + P/E history: `data/sector_pe_cache.csv`
  (long format: symbol, date, pe, sector — FMP annual P/E; committed to
  main Oct 17, 2026). Constituent list: `data/sp500_constituents.csv`.
- **Survivorship note (A5):** the sector mapping uses the CURRENT FMP
  sector per constituent applied backward (sector drift not modeled) and
  the constituent list is the current S&P 500 — survivorship bias,
  documented in-file.

## 3. Data inputs and point-in-time timing

- **Spread:** computed from daily XL* closes. Monthly grid =
  `resample("ME").last()` (last observation of the calendar month).
- **P/E panel:** annual sector median P/E (positive P/E only — A4;
  median, not mean, for robustness). The **current (incomplete) calendar
  year is excluded** (A9 — using partial-year annual P/E would be
  lookahead). Note: the exclusion uses `pd.Timestamp.now().year`, so the
  panel's end year depends on the run date.
- **P/E history depth** varies by stock (~1995+ for old names); a sector
  needs ≥ 7 of the trailing 10 years for a z-score, else it is skipped
  that year (A3).
- **Timing:** monthly signals, positions applied next trading day
  (Convention A — a 2026-10-13 audit fix removed an inner `.shift(1)`
  that had double-lagged signals to t+2 under the runner).

## 4. Signal computation

### Spread modes (per month-end T)

spread(T) = 3m total return of the defensive basket − 3m total return of
the cyclical basket, where each basket is the **equal-weighted mean of
the three XL* closes** (price-mean, then `pct_change(3)` on the monthly
series — spread of basket returns, not return of a spread portfolio).

- `defcyc_warning`: SPY weight = 0.8 default; **0.5** if spread > +0.05;
  **1.0** if spread < −0.05. BIL = 1 − SPY weight.
  (Comparisons are strict `>` / `<`; spread exactly ±5% → 80/20.)
- `defcyc_binary`: SPY weight = 1.0; **0.0** if spread > +0.03
  (strict); BIL = 1 − SPY weight.
- Months before the first valid spread get zero rows → mapped to
  **100% BIL** in `run_daily_direct` (`zero = B_d.sum(axis=1) < 1e-12`
  → cash = 1.0).

### Rotation modes (annual)

**Valuation (`defcyc_valuation`):**
1. `pe_med`: annual sector median P/E (positive only), indexed by year.
2. `z`: z-score of each sector's median P/E vs its trailing 10-year mean
   and std (`rolling(10, min_periods=7)`); std of 0 → NaN (skipped).
3. **Filing-lag shift (A6):** the z-score index is shifted **+14 months**,
   so the z for year YYYY lands on **March 1, YYYY+1** — safely after
   10-K filings.
4. Each March 1 (month == 3): pick the **3 lowest z-scores** (cheapest
   sectors; need ≥ 3 valid that year).
5. Equal-weight the panel constituents mapped to the 3 picked sectors
   (1/N_members each).

**Sector momentum (`defcyc_sector_mom`):**
1. Monthly equal-weight sector index = mean of member closes per sector;
   12m return per sector.
2. Each **February**: pick the **3 highest 12m sector returns**
   (need ≥ 3 valid).
3. Equal-weight the constituents of the 3 picked sectors.

**Signal-date alignment:** signal dates (Mar 1 / Feb 1) are usually
non-trading days; `_to_daily` unions the signal index with the price
index and ffill's, so the signal takes effect on the first trading day
on/after the signal date (a direct reindex-before-ffill would drop them).

## 5. Portfolio construction

- Spread modes: two-asset (SPY/BIL) timing sleeve; weights from §4.
- Rotation modes: equal-weighted multi-stock sector sleeve; fully
  invested in the picked sectors' constituents (no cash leg); held one
  year, re-formed annually.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Spread exactly at threshold | Strict `>`/`<` — equality keeps the default (80/20 or 100% SPY) |
| Valuation z-score ties | `sort_values()` default quicksort — tie order not deterministic (flagged) |
| Sector momentum ties | Same — not deterministic (flagged) |
| < 3 valid sectors at a rebalance | Skip that year's rebalance (no picks emitted) |
| Non-positive P/E | Excluded from sector medians (A4) |
| Signal date on a non-trading day | Union + ffill → effective the next trading day |

## 7. Gates/filters

- The spread itself is the timing gate (late-cycle warning); no
  additional filter.
- The valuation mode's filing-lag shift (+14 months to March) is the
  point-in-time discipline for fundamentals (A6, A9).

## 8. Warmup, validity, and start of track record

- `min_history_months = 6` (class-level).
- **Spread modes:** the spread needs 3 months of XL* history (available
  from 1999-03); the binding constraint for *positions* is BIL
  (inception 2007-05-30). Reference start **2007-08-31**.
- **Rotation modes:** `defcyc_valuation` first March rebalance
  **2003-03-03**; `defcyc_sector_mom` first February rebalance
  **1996-02-29**.
- **Panel contract — SPLIT, with a code follow-up pending:**
  - **Spread modes (`defcyc_warning`, `defcyc_binary`): CODE FOLLOW-UP
    PENDING.** The strategy's own `run()` calls
    `strip_until_all_tickers_valid(S)` — stripping to BIL's first-valid
    date (~2007-05-30) — **before** `run_daily_direct` computes the
    3-month spread, destroying 3 months of XL* history the signal needs.
    The warmup-correct computation (spread on the full panel) would
    produce its first live signal at the **2007-05-31** month-end; the
    stripped computation first signals at **2007-08-31**, holding
    **100% BIL for June–July 2007** instead of the spread-based
    allocation — a genuine signal difference, not just a start-date
    shift. The Oct 17, 2026 reference numbers below reflect the
    post-strip computation. Recommended contract: hand the strategy the
    full panel and let it compute signals before trimming (the PAA
    `prepare_panel` pattern) — but a runner-side opt-out alone is
    **insufficient**, because `run()` strips internally; the strategy
    code itself must be reordered (compute spread on the full panel,
    then align). **Do not modify the code in this spec pass — flagged
    for a branch + PR + Maulin's merge per §7.1.**
  - **Rotation modes (`defcyc_valuation`, `defcyc_sector_mom`):
    SELF-LOADING.** `_quarterly_rotation_weights` ignores the passed
    panel entirely and loads the constituent panel + P/E cache itself;
    the runner pre-trim is inapplicable.

## 9. Rebalance schedule and execution timing

- **Spread modes:** monthly; decision-date monthly weights ffilled to
  daily; **Convention A** — the runner's `B.shift(1)` applies the
  one-day execution lag (fixed 2026-10-13; the file header notes the old
  figures need re-validation after this fix — the §11 numbers are the
  post-fix Oct 17 run).
- **Rotation modes:** annual (March / February); `_to_daily` union+ffill
  onto the constituent panel; Convention A via the runner's shift.

## 10. Worked example (illustrative, not backtest output)

At month-end T: defensive basket 3m return = +2.1%, cyclical basket 3m
return = −4.4% → spread = +6.5%.
- `defcyc_warning`: spread > +5% → **50% SPY / 50% BIL** for the next
  month (effective next trading day).
- `defcyc_binary`: spread > +3% → **100% BIL**.
Valuation example: for year YYYY, sector z-scores: Energy −1.8,
Financials −0.9, Utilities −0.4, … → March 1, YYYY+1: equal-weight all
panel constituents mapped to Energy, Financials, Utilities (1/N each),
held one year.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `defcyc_warning`: **10.20% CAGR / 0.71 Sharpe / −35.29% MaxDD**
  (2007-08-31 → 2026-10-16).
- `defcyc_binary`: **10.98% CAGR / 0.83 Sharpe / −33.72% MaxDD**
  (2007-08-31 → 2026-10-16).
- `defcyc_valuation`: **16.36% CAGR / 0.88 Sharpe / −44.61% MaxDD**
  (2003-03-03 → 2026-10-09).
- `defcyc_sector_mom`: **13.06% CAGR / 0.74 Sharpe / −45.16% MaxDD**
  (1996-02-29 → 2026-10-09).

In-sample finding (file header): sector value 16.22%/0.87/−44.86% beats
sector momentum 14.50%/0.78 (2003→2026); the spread is
regime-confirming, NOT a leading warning.

## 12. Known deviations

1. **Thresholds and framework are the implementer's spec** (A1–A9):
   spread thresholds, z-score construction, 3-cheapest/3-best selection,
   March/February rebalance timing, +14-month filing shift, current-year
   P/E exclusion, current-sector-applied-backward mapping (A5 —
   survivorship bias, documented).
2. **Pre-BIL history (A7):** the spread signal is computable from 1999
   but return stats start 2007 (BIL inception); no returns are claimed
   pre-2007.
3. **The current-year P/E exclusion keys off the run date**
   (`pd.Timestamp.now().year`) — re-running in a later year extends the
   panel by construction; a builder pinning a fixed end year must pass it
   explicitly (code change).
4. **Tie order** in the 3-sector picks is not deterministic (§6).
5. **Spread-mode warmup defect** — see §8 (code follow-up pending); the
   §11 spread-mode numbers reflect post-strip computation.

## 13. Pseudocode

```
# ---- spread modes ----
INPUT: daily closes for SPY, BIL, XLU, XLP, XLV, XLK, XLY, XLI
etf panel -> monthly last-observation closes
def_basket = mean(XLU, XLP, XLV);  cyc_basket = mean(XLK, XLY, XLI)
spread(T) = pct_change(def_basket, 3) - pct_change(cyc_basket, 3)
for each month-end T with valid spread:
    warning: spy_w = 0.8;  if spread > 0.05: 0.5;  elif spread < -0.05: 1.0
    binary:  spy_w = 1.0;  if spread > 0.03: 0.0
    B[T, SPY] = spy_w;  B[T, BIL] = 1 - spy_w
pre-signal months -> 100% BIL
# daily: ffill; Convention A via runner B.shift(1)

# ---- rotation modes (self-loaded) ----
panel = constituent daily closes;  pe_long = FMP annual P/E cache
valuation:
    pe_med = annual sector median P/E (pe > 0 only; drop current year)
    z = (pe_med - trailing-10y mean) / trailing-10y std   # min 7y history
    z.index += 14 months                                 # -> Mar 1, YYYY+1
    each March 1: picks = 3 lowest z-scores; equal-weight their constituents
sector_mom:
    sector_idx = monthly mean close per sector; mom12 = 12m returns
    each February: picks = 3 highest mom12; equal-weight their constituents
# signal dates unioned with the trading calendar, ffilled; Convention A via runner B.shift(1)
```
