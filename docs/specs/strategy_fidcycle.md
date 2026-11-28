# Implementation Spec — Fidelity Business Cycle Sector Tilt Matrix (AART reconstruction)

**File:** `strategy_fidcycle.py` (class `FidCycle`)
**Source:** Fidelity Investments (Asset Allocation Research Team), "Business
Cycle Approach to Sector Investing". Published sector × cycle chart: 11 GICS
sectors × 4 phases (Early / Mid / Late / Recession), each cell rated ++ / + /
(blank) / − / −− based on 1962–2021 sector returns. Chart verified
2026-10-13 against two independent Fidelity-published sources that agree
cell-for-cell: institutional.fidelity.com (as of 9/30/25) and
clearingcustody.fidelity.com (as of 5/31/26).
**Replication status:** MATRIX VERIFIED from Fidelity's published chart; the
cycle-phase CLASSIFIER and the tilt-to-weight mapping are an ORIGINAL labeled
construction (Fidelity publishes tilts, not portfolio weights or a real-time
phase-dating rule). Overall: labeled reconstruction. Fidelity publishes no
strategy-level backtest for the matrix (it is an allocation framework, not a
product), so there is no published return figure to replicate.
**Spec scope:** the single mode. This is NOT a Conover variant: Conover
(2008) is a BINARY monetary rule (Fed-funds direction → 6 cyclicals vs 4
defensives, rebalanced only on policy turns); this file is a FOUR-PHASE
business-cycle classifier driving CONTINUOUS 11-sector tilts, rebalanced
monthly with all sectors always held.

## 1. Modes

| Mode | Rule |
|---|---|
| `fidcycle` | Monthly macro phase classifier × 11-sector Fidelity tilt matrix → equal-weight baseline × tilt multipliers, renormalized; monthly rebalance |

## 2. Universe (exact tickers and roles)

The mode's `tickers` dict is descriptive
(`{"sectors": "11 Select Sector SPDRs (XLC/XLRE gated at inception)"}`); the
operative universe is the module-level `TILTS` dict:

| Ticker | Sector | Early | Mid | Late | Recession |
|---|---|---|---|---|---|
| XLF | Financials | + | | | − |
| XLRE | Real Estate | ++ | − | + | −− |
| XLY | Cons. Discretionary | ++ | | −− | |
| XLK | Info Technology | + | + | − | −− |
| XLI | Industrials | ++ | | | −− |
| XLB | Materials | + | −− | | − |
| XLP | Cons. Staples | −− | − | + | ++ |
| XLV | Health Care | −− | | | ++ |
| XLE | Energy | −− | | ++ | −− |
| XLC | Comm. Services | + | | | − |
| XLU | Utilities | −− | − | + | ++ |

(Double signs = consistent signal across Fidelity's three metrics:
full-phase average, median monthly difference, cycle hit rate.) All 11
sectors are ALWAYS held (tilts are relative, never zero). XLC (incepted
2018-06-19) and XLRE (incepted 2015-10-08) enter the investable set at
inception with weights renormalized — no proxy splices, PIT-honest (repo
9-ETF convention for pre-2015 history).

## 3. Data inputs and point-in-time timing

- **Sector prices:** `data/sector_etf_prices_11.parquet` (daily), loaded by
  the strategy itself via `_load_sector_panel()` (`ensure_cache`);
  weekday-filtered.
- **Macro data:** `data/fred_cache.csv` (monthly resample, last observation):
  - `yc` = DGS10 − DGS2 (market data, no lag; DGS2 is sparsely populated in
    the shared cache, so it is forward-filled — a 2y Treasury yield is
    continuous, documented as the honest fill)
  - `cs` = BAMLH0A0HYM2 (ICE BofA US HY OAS, market data, no lag)
  - `u12` = 12-month change in UNRATE, **shifted 1 month** (publication lag)
  - `cpi` = 12-month % change in CPIAUCSL, **shifted 1 month** (publication
    lag), × 100
  - `cs_p50` / `cs_p75` = trailing-36-month percentiles of the spread
    (`min_periods=24`)
- **Phase classifier** (original, evaluated at each month-end close;
  priority order):
  1. **recession** if `u12 > 0.5` OR (`yc < −0.25` AND `cs > cs_p75`)
  2. else **early** if `yc > 1.0` AND `cs < cs_p50`
  3. else **late** if `yc < 0.25` OR `cs > cs_p75` OR `cpi > 4.0`
  4. else **mid**
  
  Months with any of yc/cs/u12 missing → NaN phase (dropped). Warmup: the
  percentile gates use `rolling(36, min_periods=24)`, so they are valid after
  24 months of spread history → first phase ≈ Nov 1998 (given the 1996-12
  spread start).
- **Tilt → weight:** `w_i = MULT(tilt_i, phase)`, renormalized over the
  sectors with price history at that month-end:
  `MULT = {++: 1.50, +: 1.25, blank: 1.00, −: 0.75, −−: 0.50}`.
  The multiplier values are OURS (Fidelity publishes direction/conviction
  only); the equal-weight baseline is our labeled choice (Fidelity's chart
  is benchmark-relative).

## 4. Signal computation (per signal month-end T)

1. Classify the phase at T from the macro frame (ffill-reindexed to the
   month-end calendar; priority rules above).
2. For each sector with valid price history at T: look up its tilt for the
   phase; weight = `MULT(tilt)`; renormalize over available sectors so
   weights sum to 1.0.
3. If no sector has history at T (cannot happen once XLC/XLRE exist; guarded
   with `continue`), the month is skipped.

## 5. Portfolio construction (per signal month-end T)

- **Always fully invested across all available sectors** — the tilts are
  mild by construction (max 1.5× / 0.5×), so even a correct phase call adds
  only modest active return. This is an active-return framework, NOT crash
  protection: in "recession" the portfolio is still 100% equity (staples /
  utilities / health-care overweights).
- Weights sum to 1.0 after renormalization.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Phase priority | recession > early > late > mid (first match wins) |
| Band edges | Strict inequalities throughout (`>`, `<`) |
| Missing macro inputs | Phase = NaN → month dropped from the phase series |
| XLC/XLRE pre-inception | Excluded; weights renormalized over the available sectors |

## 7. Warmup, validity, and start of track record

- **Warmup:** 24 months of spread history (the `min_periods=24` on the
  36-month rolling percentile gates) + 13 months of macro lags before
  the first phase call (~Nov 1998). The file's `main()` reports the track
  record from 1998-12-31 (first price dates) — months before the first valid
  phase carry no signal; the daily frame masks sub-1e-12 weight rows and
  forward-fills.
- **Panel contract:** SELF-PROVIDED — the runner panel is UNUSED. `run(S)`
  ignores its argument and loads the strategy's own daily panel from
  `data/sector_etf_prices_11.parquet` (plus `fred_cache.csv` for phases), so
  results do not depend on the runner's ticker union. The class is not
  formally flagged `SELF_LOADING` (the default `prepare_panel` trim is
  therefore applied to the runner panel and then ignored — harmless but
  pointless). **Reviewer note:** consider setting `SELF_LOADING = True` to
  document the intent; behavior is correct either way. What the runner MUST
  provide: nothing price-related — but the two cache files above must exist
  and be fresh (both registered in `data/ensure_cache.py`).

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, on month-end phase classifications.
- **Signal → execution:** Convention A — `B_d[t]` = weights decided at the
  month-end close t; the runner's `B.shift(1)` applies the one-day execution
  lag. No pre-shift inside the file. No lookahead (macro series carry their
  documented 1-month publication lags).
- **Between signals:** weights held constant (forward-filled). No intra-month
  trading.
- **Costs:** none modeled (gross of costs).

## 9. Worked example

At month-end T: yc = 1.35 (> 1.0), cs = 3.1% (< cs_p50 = 3.4%), u12 = −0.2 →
not recession; early (yc > 1.0 AND cs < cs_p50). Tilts for "early": XLF +,
XLRE ++, XLY ++, XLK +, XLI ++, XLB +, XLP −−, XLV −−, XLE −−, XLC +, XLU −−.
Multipliers: 1.25, 1.50, 1.50, 1.25, 1.50, 1.25, 0.50, 0.50, 0.50, 1.25,
0.50 → sum = 11.50 → XLY = 1.50/11.50 = 13.04%, XLP = 0.50/11.50 = 4.35%,
etc. (assuming all 11 trading).

## 10. Reference results (for validation, not for fitting)

Our run, 1998-12-31 → 2026-10-09, gross of costs, Convention A:

- `fidcycle`: **9.72% CAGR / 0.56 Sharpe / −48.24% MaxDD**
- Equal-weight 11-sector basket (same window): 8.37% / 0.53 / −44.90%
- SPY buy-and-hold (same window): 8.73% / 0.50 / −55.19%

+1.35pp/yr over the EW basket, +0.99pp over SPY, MaxDD between the two.
Phase-conditioned annualized returns (phase at month-end t applied to month
t+1): recession (n=70) strat +2.72% vs SPY −1.62% (+4.34pp — the defensive
tilt works); early (n=91) +17.02% vs +16.25% (+0.77pp); late (n=106) +8.92%
vs +7.31% (+1.61pp); mid (n=67) +8.83% vs +12.43% (−3.60pp — the strategy's
drag is mid-cycle, where the mild tilts underweight the strongest momentum
sectors). Classifier spot-checks: all three recessions (2001-12, 2008-12,
2020-06) correctly flagged; 2004-06 classifies "early" (steep curve, tight
spreads — defensible) and 2019-06 "late" (flat/inverting curve — defensible).

## 11. Known deviations from the Fidelity framework

1. **Phase-dating rule is original** (Fidelity's is qualitative/descriptive).
2. **Tilt multipliers (1.50/1.25/1.00/0.75/0.50) are ours** (Fidelity gives
   only direction/conviction); **equal-weight baseline is ours** (Fidelity's
   chart is benchmark-relative).
3. **XLC/XLRE gated at inception**, renormalized — no proxy splices
   (PIT-honest; repo 9-ETF convention for pre-2015 history).
4. **Macro publication lags** (UNRATE, CPIAUCSL shifted 1m) are our
   no-lookahead construction.
5. **Execution:** month-end signal applied from the next trading day (library
   no-lookahead convention). **No costs modeled.**

## 12. Pseudocode

```
INPUT: none from the runner (self-provided — §7)
px = sector panel (11 SPDRs, daily, weekdays) from sector_etf_prices_11.parquet
fred = fred_cache.csv resampled to month-end (last)
yc  = (DGS10 - DGS2).ffill()                        # DGS2 sparse: ffill
cs  = BAMLH0A0HYM2.ffill()
u12 = UNRATE.ffill().shift(1).diff(12)              # 1m publication lag
cpi = CPIAUCSL.ffill().pct_change(12).shift(1)*100  # 1m publication lag
cs_p50/cs_p75 = cs.rolling(36, min_periods=24).quantile(0.50/0.75)
month_ends = last trading day of each calendar month in px
phases = classify(month_ends):                      # priority order
    recession if u12 > 0.5 or (yc < -0.25 and cs > cs_p75)
    elif yc > 1.0 and cs < cs_p50:      early
    elif yc < 0.25 or cs > cs_p75 or cpi > 4.0: late
    else: mid                                       # NaN if inputs missing
for each month-end T with a valid phase:
    avail = sectors with price history at T         # XLC/XLRE gated
    w[i] = MULT[TILTS[i][phase(T)]] for i in avail
    w = w / sum(w)                                  # renormalize
    emit w for T
# Daily (Convention A — runner applies the one-day execution lag):
B_d = monthly weights forward-filled; sub-1e-12 rows masked then ffilled
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
