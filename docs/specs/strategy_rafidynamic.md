# Implementation Spec — RAFI Dynamic Multi-Factor (partial reconstruction)

**File:** `strategy_rafidynamic.py` (class `RAFIDynamicMultiFactor`)
**Source:** Research Affiliates, RAFI Dynamic Multi-Factor Index methodology
(2017; index family tracked e.g. by PIMCO RAFI Dynamic Multi-Factor U.S.
Equity ETF, MFUS, inception Aug 31 2017). Methodology from the SEC
prospectus filings for the PIMCO RAFI Dynamic Multi-Factor ETFs and the
Solactive RAFI Multi-Factor Index Series guideline.
**Replication status:** partial reconstruction — factor construction
(selection cutoffs, fundamental weighting, quarterly rebalance) follows the
published prospectus language; the DYNAMIC tilt composite is proprietary
and undisclosed, so our composite is a documented reconstruction.
**Spec scope:** the single registry mode.

## 1. Modes

| Mode | Factors | Dynamic allocation |
|---|---|---|
| `rafidynamic` | value, lowvol, quality, momentum, size | Starts at equal weight (20% each) plus a momentum/reversal tilt capped at ±15 percentage points (factor weights ∈ [5%, 35%]) |

`RAFI_DYNAMIC_MODE_REGISTRY` has one mode (`MODE_REGISTRY` mirrors it).
Module constants: `BASE_W = 0.20`, `TILT_CAP = 0.15`,
`SEL_CUT = {value: 0.25, lowvol: 0.25, quality: 0.25, momentum: 0.50}`,
`MIN_FUND_MONTHS = 36`, `FIRST_FORMATION = "2019-03-31"`,
`MOM_SKIP_D = 21`, `MOM_D = 252`, `LOWVOL_D = 1260`,
`REV_MIN_M = 24`, `REV_MAX_M = 60`.

## 2. Tickers and roles

- Per-algorithm ticker role: **`"cash"` → `BIL`**. **AMBIGUITY (flagged):**
  BIL is declared in `DATA_SOURCES["yahoo"]` and in the mode's
  `"tickers"`, but the strategy NEVER uses it — the portfolio is fully
  invested across the five factor sleeves and stock weights sum to 1.0.
  There is no cash leg in the code. Follow the code (no cash).
- **Stock universe:** dynamic — S&P 500 point-in-time membership
  (`data/membership/sp500.csv` spells: `date_added ≤ q < date_removed`)
  intersected with the price panel and the fundamentals cache. No fixed
  ticker list.

## 3. Data inputs and point-in-time timing

Self-loaded via `ensure_cache` (the runner's price panel is IGNORED —
`run(S)` calls `run_daily_direct(None)`):

| Input | File | Content |
|---|---|---|
| Prices | `data/sp500_prices.parquet` | Daily PIT panel |
| Membership | `data/membership/sp500.csv` | date_added / date_removed spells |
| Fundamentals | `data/fundamentals_ttm_pit.parquet` | TTM PIT: equity, rev_ttm, cfo_ttm, shares, ta (total assets), gp_ttm |
| Div yields | `data/divyield_ttm.csv` | TTM dividend yield |

## 4. Fundamental weight (at each quarterly formation q)

RAFI fundamental weight = mean of four metric SHARES (each metric as the
company's share of the eligible-universe total):

- **Book:** current book value (`equity` at q).
- **Sales:** 5-year average of `rev_ttm` at December year-ends (min 3 years).
- **Cash flow:** 5-year average of `cfo_ttm` at December year-ends (min 3 years).
- **Dividends:** 5-year average of dividend DOLLARS =
  `divyield × price × shares` at December year-ends (min 3 years).
  **Buybacks are NOT included** (unavailable in the fundamentals cache;
  RAFI's "dividends + buybacks" metric uses dividends only — documented).

Eligibility: book / sales / cash flow must be positive (a share of the
universe total is defined only for a positive measure). A zero dividend
does NOT exclude: per the FTSE RAFI Ground Rules (5.7.1D/5.7.2) the
company's dividend share is zero and its fundamental weight is the
average of the three remaining metric shares. ≥ 20 names required, else
`None` (no formation that quarter). Fewer than 3 December observations →
`None`. (Before Nov 2026 the screen required all four metrics positive,
silently excluding every non-dividend payer; corrected to the Ground
Rules treatment.)

## 5. Factor formation (at each quarter-end q, all PIT)

Selection helper `_select_by_fundw(score, fundw, cutoff)`: rank by factor
score descending; take names in order until CUMULATIVE FUNDAMENTAL WEIGHT
reaches `cutoff`; weight the selected names by fundamental weight
(renormalized). (Edge: if the first name alone exceeds the cutoff, still
takes at least one.)

- **value:** score = fundamental-weight share / market-cap share
  (mkt cap = month-end price × PIT shares at q); cutoff 25%.
- **lowvol:** score = 1 / (5y daily return std × √252), log-return diffs
  over `LOWVOL_D = 1260` trading days (min 504); cutoff 25%. Requires ≥200
  daily price observations and a valid last price.
- **quality:** score = zscore(gp/ta) − zscore(invest), where
  `invest = (ta − ta_12m)/ta_12m` (12-month asset growth); PIT month-end
  fundamentals; cutoff 25%. (If no 12-month-ago observation exists, the
  quality sleeve is empty.)
- **momentum:** 12-1 month return = `P(idx−21) / P(idx−252) − 1`
  (skip the most recent 21 trading days); cutoff 50%.
- **size:** reconstruction for an S&P 500-only universe (RAFI's 86–98%
  small-cap band does not map onto large-cap membership): bottom quartile
  by fundamental weight ∩ the union of the other four sleeves'
  selections; the four sleeve sub-weights (fundw-normalized within the
  intersection) are averaged, then renormalized.

Empty sleeves are allowed (quality/size can be empty Series); the dynamic
tilt only allocates to non-empty sleeves via `w.add(sw × dw[f])`.

## 6. Dynamic factor allocation (reconstruction of the proprietary composite)

At each quarter-end q, using MONTHLY factor returns (buy-and-hold within
each quarter, weights decided at q effective the next trading day):

- `mom_f` = 12-1m relative factor return (factor vs the 5-factor composite):
  `(1+r_f).prod()/(1+r_comp).prod() − 1` over the last 11 months, skipping
  the most recent month.
- `rev_f` = NEGATIVE of the trailing relative return over up to 60 months
  (min 24 months of factor history).
- `tilt_f = 0.15 × (z(mom) + z(rev)) / max|z(mom) + z(rev)|` — tilts sum to
  zero and the strongest signal hits exactly ±15pp. (If all signals are
  zero or any signal is NaN → tilt 0 or skip the quarter.)
- Factor weight `w_f = 0.20 + tilt_f`, renormalized to sum 1, clipped at
  lower 0. Returns `None` if factor history < 24 months.

This matches every published property of the rule (equal-weight start,
momentum + reversal inputs, ±15% caps, quarterly cadence); the exact
aggregation is ours.

## 7. Portfolio construction

- Composite stock weight at q:
  `w_stock = Σ_f sleeve_w_f(stock) × dyn_w_f`, renormalized to 1.0.
- Quarterly rebalance at calendar quarter-ends (month-ends Mar/Jun/Sep/Dec;
  fundamentals-panel quarter-ends ≥ 2019-03-31). RAFI's staggered 4-tranche
  roll is NOT implemented (quarterly full rebalance; turnover-control only,
  immaterial to a frictionless backtest).
- Monthly frame: quarterly weights forward-filled across months
  (`reindex` on month-ends + ffill), trimmed to the first quarter with a
  non-zero row.
- Daily: `B_d` = monthly weights ffill'd to the daily index (Convention A —
  decision-date weights; the runner's `B.shift(1)` applies them the next
  day); `X_d` = daily gross returns of the held stocks.

## 8. Warmup and start of track record

- Constructor: `min_history_months = MIN_FUND_MONTHS + 24 = 60`.
- Fundamental weight needs ≥3y of December fundamentals before the first
  formation (2019-03-31).
- Dynamic tilts need ≥24 months of factor-return history → first dynamic
  quarters in ~2021. Reference track record: **2021-03-31 → 2026-10-09**
  (docstring says "Ours (2021-07 -> 2026-10)" in SOURCE and "2021-03-31 ->
  2026-10-09" smoke validation — the smoke-validation window governs).
- **Panel contract:** the strategy does NOT override `Algo.prepare_panel` —
  the contract is effectively MOOT. `run(S)` ignores the runner's panel and
  self-loads its own PIT data end-to-end.

## 9. Rebalance schedule

- **Rebalance frequency:** quarterly, at calendar quarter-end closes;
  weights effective the next trading day (Convention A). No intra-quarter
  trading (buy-and-hold drift within the quarter).

## 10. Reference results (for validation, not for fitting)

Smoke validation (2021-03-31 → 2026-10-09, S&P 500 PIT universe,
Convention A shift):

- `rafidynamic`: **15.58% CAGR / 1.14 Sharpe / −17.37% MaxDD**
  vs SPY 14.51% / 0.87 / −24.50% on the same window.
  (Nov 2026 zero-dividend fix; previously 15.63% / 1.16 / −17.33% on
  the payer-only universe.)

No published point figures exist for the dynamic US index to replicate
against (RAFI publishes index levels via licensees, not a free history).
Published reference for plausibility only: RAFI Multi-Factor U.S. ~13.9%
10-yr annualized vs 12.9% for median multi-factor peers (10y through ~2026;
static multi-factor, not the dynamic variant). Window and universe differ —
plausibility check only.

## 11. Known deviations from the source

1. Universe is the S&P 500 (PIT membership) rather than RAFI's broad
   top-98%-by-fundamental-weight US universe.
2. Buybacks unavailable → "dividends + buybacks" metric uses dividends only.
3. RAFI's proprietary de-levering of sales/cash-flow omitted.
4. Low-volatility residual variance replaced by plain 5y return variance.
5. Size factor rebuilt for an S&P 500 universe (bottom quartile by
   fundamental weight) since RAFI's 86–98% small-cap band does not map
   onto large-cap-only membership.
6. Quarterly full rebalance instead of the staggered 4-tranche roll.
7. Dynamic tilt composite is our reconstruction (see §6).

## 12. Ambiguity flags

1. **BIL cash role unused:** declared but never held; the portfolio is
   fully invested. Follow the code.
2. **FIRST_FORMATION vs first dynamic weights:** formations can start
   2019-03-31, but `_dynamic_weights` returns `None` until 24 months of
   factor history exist — quarters with no tilt are SKIPPED (not held at
   equal weight).
3. **Quality sleeve edge case:** if no 12-month-ago total-assets
   observation exists, the quality sleeve is empty and receives zero
   dynamic weight that quarter.
4. **Rebalance date ≠ RAFI's:** we use quarter month-ends throughout;
   RAFI uses last business day of Mar/Jun/Sep and the 3rd Friday of Dec
   for the annual reconstitution cycle.

## 13. Pseudocode

```
for each fundamentals quarter-end q >= 2019-03-31:
    members = PIT S&P 500 members at q
    fundw = mean(book_share, sales5y_share, cf5y_share, div5y_share)  # §4
    if fundw is None: continue
    form 5 factor sleeves (fundamental-weighted selections)           # §5
    formations[q] = sleeves
compute daily factor returns (buy-and-hold within quarter, Convention A)
frets_m = monthly factor returns
for each formation quarter q (chronological):
    dw = dynamic_weights(q, frets_m)   # §6; None if <24m history -> skip
    w = Σ_f sleeves[q][f] * dw[f];  w /= w.sum()
    stock_weights[q] = w
B_m = quarterly weights ffill'd to month-ends, trimmed to first non-zero row
B_d = B_m ffill'd to daily (decision-date); X_d = daily gross returns
```
