# Implementation Spec — Sloan Accruals Anomaly

**File:** `strategy_accruals.py` (class `Accruals`)
**Source:** Richard G. Sloan (1996), "Do Stock Prices Fully Reflect
Information in Accruals and Cash Flows about Future Earnings?", *The
Accounting Review* 71(3): 289–315.
**Replication status:** labeled reconstruction (NOT "verified replication").
**Spec scope:** both registry modes (`accruals_ls`, `accruals_long`).

## 1. Modes

| Mode | Sleeve | Formation | Portfolio | Costs | Engine |
|---|---|---|---|---|---|
| `accruals_ls` | `ls` | Annual, December | Long bottom accruals **decile** / short top accruals **decile**, 0.5/0.5 dollar-neutral | None (paper short) | `_run_ls`: monthly weights ffill'd to daily via `AlgoResult` |
| `accruals_long` | `long` | Annual, December | Long-only bottom accruals **quintile**, equal-weight, positions ride all year | 2 bps half-turnover (`GAMMA = 0.0002`) | `_run_open`: honest next-open simulation encoded into `X_d` |

Labels: "Sloan accruals: long low decile / short high decile" /
"Sloan accruals: long-only low quintile". Registry tickers role: `{"cash": None}`
(fully-invested sleeves; an empty signal means cash).

## 2. Universe (exact tickers and roles)

**Dynamic PIT universe — no fixed tickers.** Membership is point-in-time via
`data/investable_universe.py::members_on("sp500", tstr)`: the S&P 500
constituent list as of each December formation date T. The price panel
(`data/sp500_ohlcv.parquet`) covers 786 S&P 500 names from 2015; the
fundamentals panel (`data/fundamentals_ttm_pit.parquet`) carries PIT TTM
series. Delisted ever-members missing from FMP history cannot be traded —
**reported CAGRs are UPPER BOUNDS** (survivorship caveat, disclosed in the
file docstring).

At each formation, candidates = PIT members ∩ price-panel columns ∩
fundamentals-panel columns with finite accruals; a formation is skipped
unless ≥ 20 names have valid accruals.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes + opens from `data/sp500_ohlcv.parquet`
  (self-loaded via `load_ohlcv()`; the runner's panel is ignored).
- **Fundamentals:** PIT TTM panel from `data/fundamentals_ttm_pit.parquet`
  (`ni_ttm`, `cfo_ttm`, `ta`). Accruals at December T use only TTM flows
  whose 4-quarter availability date (`max acceptedDate`) is ≤ T —
  strictly point-in-time, no lookahead.
- **Signal calendar:** one formation per year, at December month-ends.
  Month-ends are actual last trading days (`trading_calendar.month_end(closes, "last")`;
  the PIT fundamentals panels are relabelled to the same trading-day labels via
  `relabel_month_end`). The first eligible formation is the first December
  month-end at index ≥ 12 of the monthly price index (≥ 13 month-ends of
  history). (FIX 2026-11-14, #17: was `resample("ME").last()` — calendar labels.)
- **Self-loaded panels:** the strategy loads its own price and fundamentals
  data inside `run()`; it does not consume the runner's price panel.

## 4. Signal computation (per formation date T, December month-end)

Let `ni`, `cfo` be PIT TTM net income and operating cash flow at T, and
`ta` total assets.

**Step 1 — accruals:**

avg_ta = (ta[T] + ta[T − 12 months]) / 2  (Sloan's average-total-assets convention)

accruals_i = (ni_i[T] − cfo_i[T]) / avg_ta_i

(cash-flow-statement definition; see §12 for the deviation from Sloan's
balance-sheet definition.) Drop non-finite values.

**Step 2 — cross-sectional breakpoints** (decile/quantile of the
formation-date cross-section, not NYSE breakpoints):

- `accruals_ls`: `lo` = 10th percentile, `hi` = 90th percentile.
  Longs = {accruals ≤ lo}; shorts = {accruals ≥ hi}. Both legs must be
  non-empty, else the formation emits zero weights.
- `accruals_long`: `q20` = 20th percentile.
  Longs = {accruals ≤ q20}; must be non-empty.

**Step 3 — target weights** (rows of the monthly weight matrix `B_m`,
indexed by formation date, columns = all price-panel tickers):

- `accruals_ls`: `w = +0.5 / N_longs` on longs,
  `w = −0.5 / N_shorts` on shorts (dollar-neutral 0.5/0.5 gross each leg).
- `accruals_long`: `w = 1.0 / N_longs` on longs.

## 5. Portfolio construction

- **`accruals_ls`:** the December target weights are forward-filled to
  daily (`B_m.reindex(daily_index, method="ffill")`); the hedge is held
  with monthly ffill granularity (positions do not ride continuously —
  the ffill re-asserts the same target weights each day, so the dollar
  exposure drifts with prices between Decembers). Dollar-neutral:
  +0.5 long / −0.5 short. No borrow costs, no turnover costs (paper short).
- **`accruals_long`:** the annual cohort is bought once and **rides all
  year** — no intra-year rebalancing. The honest engine (§9) tracks the
  drifting position day by day.

Weight invariant: LS rows sum to 0.0 net (0.5/−0.5); long-only rows sum
to 1.0 when a formation exists.

## 6. Tie-breaking and edge cases (normative)

| Decision | Rule |
|---|---|
| Breakpoint equality | `≤` / `≥` are inclusive: names exactly at the 10th/90th/20th percentile are included |
| Empty leg | Formation emits zero weights (LS needs both legs; long needs ≥ 1 name) |
| < 20 valid accruals | Formation skipped (zero weights) |
| NaN accruals | Dropped before breakpoints |
| B=0 but honest return ≠ 0 (long-only, e.g. cash-entry day) | Cannot be encoded in zero weights; counted in `n_cash_mismatch_days`; the runner records 0 for those days (rare, documented) |

## 7. Gates/filters

- Accruals-validity gate: ≥ 20 names with finite accruals per formation
  (§4 Step 2), else zero weights.
- No market, volatility, or absolute-accrual filter — the sort is purely
  cross-sectional.

## 8. Warmup, validity, and start of track record

- **Warmup:** the first eligible December formation needs ≥ 13 month-ends
  of price history (`T >= months[12]`) plus PIT TTM availability (4
  quarters of statements with `acceptedDate ≤ T`).
- **Track record start:** leading zero-weight periods are trimmed.
  - `accruals_ls`: trimmed to the first date with non-zero gross exposure.
  - `accruals_long`: trimmed to the first traded day (day after the first
    December formation with a non-empty cohort).
- Reference track records start **2018-01-02** (§11).
- **Panel contract (Oct 18, 2026): EXEMPT — PIT-managed universe.**
  `PIT_MANAGED_UNIVERSE = True`: the strategy self-loads its price and
  fundamentals panels and manages its own point-in-time membership. The
  default `prepare_panel` honors this exception and returns the runner's
  panel untrimmed (trimming it would be pointless — the strategy ignores
  the runner's panel entirely). No code follow-up needed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** annual. One formation per December; no
  intra-year signal updates.
- **`accruals_ls` (Convention A):** `B_d[t]` = weights decided at close t
  (unshifted after the 2026-10-13 audit fix removed the extra `.shift(1)`).
  The runner's `B.shift(1)` applies the one-day execution lag. Standalone
  `equity_net` is computed with the lag applied explicitly
  (`(B_d.shift(1) * (X_d − 1)).sum(axis=1)` → cumprod) for honest stats.
  `X_d` = close-to-close gross returns. `daily_turnover` = 0.
- **`accruals_long` (honest next-open engine, `_run_open`):** for each
  December formation T with non-zero weights, the trade executes at the
  **OPEN of the first trading day after T**
  (`idx.searchsorted(T, side="right")`). Day-by-day accounting:
  - Overnight: `W *= b_hat · (O[d]/P[d−1]) + (1 − b_hat.sum())` — the
    overnight gap belongs to the OLD position.
  - At the open on a trade day: drift the old position to the open
    (`b_open`), zero-out names with non-finite open/close, renormalize the
    target weights, charge `turnover = |w − b_open|.sum()/2` at
    `GAMMA = 0.0002` (2 bps half-turnover): `W *= 1 − gamma·turnover`.
  - Intraday: `W *= b_hat · (P[d]/O[d]) + (1 − b_hat.sum())` — the new
    position earns only the intraday move.
  - **Fill-aware X encoding** (2026-10-15, #197): the exact honest daily
    return `R[d]` is encoded uniformly into `X_d[d] = 1 + R[d]/w_sum`
    (where `w_sum = B_d.shift(1)[d].sum()`) so the runner's standard
    `(B.shift(1)·(X−1))` accounting reproduces the honest simulation to
    machine precision — including the overnight-gap attribution and the
    2 bps costs the runner would otherwise miss.
- **Costs:** LS leg — none. Long-only leg — 2 bps half-turnover on trades.

## 10. Worked example

December 2023 formation, 400 PIT members with valid accruals.
`accruals_ls`: 10th percentile = −0.061, 90th percentile = +0.084.
40 names ≤ −0.061 → each `+0.5/40 = +0.0125`; 40 names ≥ +0.084 → each
`−0.5/40 = −0.0125`. Held via monthly ffill through November 2024.
`accruals_long`: 20th percentile = −0.038; 80 names ≤ −0.038 → each
`1/80 = 0.0125`, bought at the open of the first trading day of January
2024 (2 bps on the entry turnover), ridden all year.

## 11. Reference results (for validation, not for fitting)

From the **Nov 14, 2026 runner trial** (frozen Nov 10 snapshot, post-fix #17;
`data/final_summary_report.strategy_accruals.csv`):

- `accruals_ls`: **3.97% CAGR / 0.84 Sharpe / −7.40% MaxDD**
  (2017-12-29 → 2026-10-09).
- `accruals_long`: **12.96% CAGR / 0.65 Sharpe / −38.20% MaxDD**
  (2018-01-02 → 2026-10-09).

Pre-fix (Oct 17, 2026 full-library run): 3.92% / 0.83 / −7.36% (LS) and 12.96% / 0.65 /
−38.20% (long).

**History:** the strategy-specific validation
(`data/accruals_validation_20261012.csv`) predates the Oct-13/15 audit
fixes (Convention A timing, fill-aware X); the figures above are the
current baseline.

## 12. Known deviations from the paper

1. **Accrual definition:** cash-flow-statement `(NI − CFO)/avg TA` instead
   of Sloan's balance-sheet definition (ΔWC − depreciation). Labeled as
   our choice (Hribar & Collins 2002: cleaner, avoids M&A artifacts).
2. **TTM-quarterly accruals** (needs 4 quarters) vs Sloan's annual.
3. **Formation in December** on latest PIT TTM vs Sloan's 4-months-after-
   fiscal-year-end.
4. **Universe:** PIT S&P 500 large-cap vs Sloan's NYSE/AMEX broad sample
   (1962–1991) — expect a weaker, decayed anomaly on 2018+ large caps.
5. **Breakpoints:** formation-date cross-sectional deciles/quintiles, not
   NYSE breakpoints.
6. **LS leg mechanics:** monthly-ffill'd annual hedge, no borrow or trade
   costs (paper short).

## 13. Pseudocode

```
INPUT: self-loaded closes/opens (sp500_ohlcv.parquet), PIT TTM fundamentals
months = actual last trading day of each month in closes
rebals = [T in months : T.month == 12 and T >= months[12]]
for each formation date T in rebals:
    members = PIT S&P 500 members on T's date ∩ price cols ∩ fundamentals cols
    avg_ta  = (ta[T] + ta[T-12m]) / 2
    acc     = ((ni_ttm[T] - cfo_ttm[T]) / avg_ta).dropna().finite
    if len(acc) < 20: emit zero weights; continue
    if mode == accruals_ls:
        lo, hi = acc.quantile(0.1), acc.quantile(0.9)
        longs  = acc[acc <= lo]; shorts = acc[acc >= hi]
        if longs and shorts: w = +0.5/len(longs) on longs, -0.5/len(shorts) on shorts
    else:  # accruals_long
        q20   = acc.quantile(0.2)
        longs = acc[acc <= q20]
        if longs: w = 1.0/len(longs) on longs
if mode == accruals_ls:
    B_d = B_m ffill'd to daily; trim leading zero-gross
    X_d = close-to-close gross returns
    equity_net = (1 + (B_d.shift(1)*(X_d-1)).sum(axis=1)).cumprod()  # standalone honest stats
else:  # accruals_long — honest next-open engine
    trade at OPEN of first trading day after each December T
    overnight gap -> old position; intraday -> new position; 2bps on turnover
    encode exact honest daily returns R[d] into X_d[d] = 1 + R[d]/B_d.shift(1)[d].sum()
    (fill-aware X so runner accounting matches to machine precision)
```
