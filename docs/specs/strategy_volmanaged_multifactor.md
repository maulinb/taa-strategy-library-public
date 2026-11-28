# Implementation Spec — Conditional Vol-Managed Multifactor (DeMiguel–Martin-Utrera–Uppal 2024)

**File:** `strategy_volmanaged_multifactor.py` (class `ConditionalVolManaged`)
**Source:** Victor DeMiguel, Alberto Martin-Utrera & Raman Uppal (2024),
"A Multifactor Perspective on Volatility-Managed Portfolios", Journal of
Finance, Vol. 79 No. 5 (October 2024); URL:
https://lbsresearch.london.edu/id/eprint/3716/ (working PDF verified
Oct 2026).
**Replication status:** LABELED RECONSTRUCTION. The paper's conditional
multifactor portfolio (factor weights conditioned on the
market-volatility state) is reconstructed as an ETF-sleeve version; the
paper's academic long/short factors, conditioning specification, and
net-of-cost tests are NOT replicated. Do not attribute specific numbers
to the paper.
**Spec scope:** the `ConditionalVolManaged` implementation and its 2
registry modes. (File-name note from the docstring: the task spec asked
for `strategy_volmanaged.py`, but that filename was already taken by the
Moreira & Muir (2017) implementation, hence this filename.)

## 1. Modes

| Mode | `managed` | Rule |
|---|---|---|
| `volmanaged` | True | Equal-weight VTV/MTUM/QUAL sleeve, scaled by 1 / predicted conditional vol to a 10% target, clip [0.2, 1.5]; remainder BIL |
| `multifactor_plain` | False | Same 1/3-each sleeve, unscaled, always fully invested (baseline) |

Both modes share universe, warmup, and calendar; both use the same
37-month warmup so their windows match. Labels per registry.

## 2. Universe (exact tickers and roles)

Per-algorithm ticker roles (both registry entries carry the same
`"tickers"` dict):

| Role | Ticker | Purpose |
|---|---|---|
| `value` | `VTV` | value leg (1/3 of sleeve) |
| `momentum` | `MTUM` | momentum leg (1/3 of sleeve) |
| `quality` | `QUAL` | quality leg (1/3 of sleeve) |
| `market` | `SPY` | conditioning market (variance predictor) |
| `cash` | `BIL` | remainder / defensive leg |

**IVE → VTV substitution (Oct 2026, documented):** the original spec
used IVE (iShares S&P 500 Value), but IVE is not in the repo's price
panel (`data/taa_prices.csv`); VTV (Vanguard Value ETF, CRSP US Large
Cap Value, corr > 0.99 with IVE) is the proxy. History is limited by
MTUM/QUAL inception (2013) in either case.

Constants: `FACTOR_ETFS = ["VTV", "MTUM", "QUAL"]`;
`UNIVERSE = ["VTV", "MTUM", "QUAL", "SPY", "BIL"]`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (yfinance; `DATA_SOURCES` yahoo =
  `BIL, MTUM, QUAL, SPY, VTV`).
- **Panel handling:** `run()` does
  `S.reindex(columns=self.universe).sort_index().ffill()`, then
  `valid_start` = first row where ALL tickers are non-NaN (raises
  `ValueError` if none); panel sliced `S.loc[valid_start:]`.
- **Month-ends:** `trading_calendar.month_end(S.index.to_series(), "max")`
  — true last trading day of each calendar month (NOT calendar
  month-end ∩ trading-day, which silently skips ~30% of months when
  month-end falls on a weekend/holiday; the docstring documents this
  explicitly). Note: it applies `month_end(..., "max")` to a Series of
  the index itself, i.e. `resample("ME").max()` of dates relabeled to
  the last date in the index that month.
- **Monthly realized variance:** `_monthly_realized_var` groups daily
  returns by calendar month (`pd.Grouper(freq="ME")`) and computes
  `var(ddof=1) × 252` — annualized monthly realized variance.
  The resulting bins are asserted 1:1 with `monthly_dates`
  (`assert len(sleeve_var_m) == len(monthly_dates)`).
- **Point-in-time:** the conditioning regression at signal date T uses
  monthly variances through month T only; the prediction uses the latest
  (month-T) market variance.

## 4. Signal computation (per month-end T)

**Conditional scale** (`_conditional_scale`, only for the `volmanaged`
mode; plain mode uses scale = 1.0):

1. Take the trailing `COND_WINDOW_MONTHS = 36` months of sleeve
   variance `y` (equal-weight VTV/MTUM/QUAL daily-return variance) and
   market variance lagged one month `x = mkt_var.shift(1)` aligned to
   y's months; drop NaN pairs.
2. If fewer than `w // 2 = 18` observations → return **1.0** (fallback,
   unscaled).
3. OLS `y = α + β·x` (`np.linalg.lstsq`); **slope floored at 0**
   (`max(beta[1], 0.0)` — vol can't be anti-market here).
4. Predict next month's sleeve variance: `pred_var = α + β·x_now`
   with `x_now` = latest market variance; floored at 1e-6.
5. `scale = VOL_TARGET / sqrt(pred_var)` with `VOL_TARGET = 0.10`
   (10% annualized), clipped to `[SCALE_MIN, SCALE_MAX] = [0.2, 1.5]`.

**Weights at T (both modes):** each factor gets `scale/3`; cash gets
`max(0.0, 1 − scale)`. So:

- scale = 1.0 → 1/3, 1/3, 1/3, 0% BIL (the plain baseline).
- scale < 1 → factors `scale/3` each, rest BIL (de-risked).
- scale > 1 → factors `scale/3` each summing to `scale`, **BIL weight 0**
  — leverage is represented as factor weights summing above 1.0 with no
  explicit funding leg.
- The loop runs only when `len(sv) ≥ 37` months (36 + 1); earlier
  month-ends keep **zero weights** (warmup). Both modes share the
  37-month warmup (`min_history_months = 37`) so their windows match.

## 5. Portfolio construction (per month-end T)

- `B_monthly[T, factors] = scale/3` each; `B_monthly[T, BIL] = max(0,
  1 − scale)`. Weights sum to `scale` when scale > 1 (levered) and to
  1.0 otherwise — **the sum is NOT normalized to 1** (documented
  behavior; the runner treats >1 sums as leverage).
- Daily: `B_daily = B_monthly.reindex(S.index).ffill().fillna(0.0)` —
  buy-and-hold between month-end rebalances (constant forward-filled
  weights).
- `X_daily = S.pct_change().add(1.0).fillna(1.0)`.

## 6. Tie-breaking and comparison-edge summary (normative)

No ranking. Edge rules: OLS slope floored at 0; predicted variance
floored at 1e-6; scale clipped [0.2, 1.5]; cash floored at 0 (never
negative); < 18 regression observations → scale 1.0; < 37 months of
history → zero weights.

## 7. No additional gate

No recession gate. The conditioning regression is the only signal.

## 8. Warmup, validity, and start of track record

- Class-level `min_history_months = 37` (36-month regression + 1).
- Leading month-ends carry zero weights until 37 monthly variances
  exist; the daily track record's leading zero rows are trimmed by the
  runner / by `main()` (which trims to the first active allocation:
  "flat zero-weight days would dilute CAGR").
- Practical start ≈ 37 months after the first date all five tickers
  trade (MTUM/QUAL inception 2013 → live ~2016-07).

## 9. Rebalance schedule and execution timing

- **Frequency:** monthly. Signal at month-end T; forward-filled daily
  (buy-and-hold between rebalances); no intra-month trading.
- **Signal → execution:** B is decision-date; the runner / `main()`
  applies `B.shift(1)` (Convention A, t+1). `run()` does NOT pre-shift.
- Library entry point is **`run()`** (overridden; there is no
  `run_daily_direct`). `init_weights()` returns `None` ("unused —
  run() is overridden"). **QUIRK:** `from_registry` does NOT lowercase
  the mode (`if mode not in VOLMANAGED_MF_MODE_REGISTRY`) — unlike
  every other strategy in this batch, the lookup is **case-sensitive**.
  `"VolManaged"` raises `ValueError`.
- `main()` prints per-mode CAGR/MaxDD/Sharpe (via
  `taa_common.metrics.compute_perf_summary`), trims to first active
  allocation, and optionally calls `plot_standard_dashboard`.

## 10. Worked example

Month-end T: trailing-36m OLS of sleeve variance on lagged market
variance gives `α = 0.004`, `β = 0.6` (floored at 0); latest market
variance `x_now = 0.03` (30% vol).

- `pred_var = 0.004 + 0.6 × 0.03 = 0.022`; `sqrt = 0.1483`.
- `scale = 0.10 / 0.1483 = 0.674` → each factor 22.5%, BIL 32.6%.
- Weights recorded at T, effective T+1, held through next month-end.

## 11. Reference results (for validation, not for fitting)

Oct 2026 smoke test, yfinance daily, Convention A t+1, true
last-trading-day monthly signals (from the SOURCE block — two vintages
are quoted; the second supersedes the first):

- First vintage (2016-07-29 → 2026-10-13): `volmanaged` **9.41% /
  0.90 / −22.56%**; `multifactor_plain` **14.12% / 0.80 / −34.98%**.
- **Updated vintage (IVE→VTV substitution, repo price panel,
  2016-07-31 → 2026-10-14): `volmanaged` 11.01% / 0.74 / −26.90%;
  `multifactor_plain` 14.37% / 0.71 / −34.84%.** "Same pattern holds":
  the conditional management beats the baseline on Sharpe with much
  lower drawdown (COVID: −22.56% vs −34.98%; 2022: −5.75%/−10.67% vs
  −14.89%/−24.06%), at the cost of CAGR (the 10% vol target keeps
  average scale ~0.5 and the BIL drag forfeits bull-market compounding).

Quote the updated vintage as current; the first vintage is superseded
but retained in the docstring for provenance.

## 12. Known deviations from the paper / assumptions

1. ETF proxies (long-only US large-cap: VTV/MTUM/QUAL) instead of the
   paper's academic long/short factors.
2. 10% vol target and [0.2, 1.5] leverage clip are our practitioner
   choices (the paper's managed portfolios are unconstrained).
3. BIL cash leg; monthly signals; no transaction-cost model.
4. History limited by MTUM/QUAL inception (2013) vs the paper's 1963+
   sample.
5. The paper's actual econometrics (conditional factor risk prices,
   spanning tests) are not re-implemented — we implement the
   implementable portfolio rule the paper's conclusion motivates.

## 13. Pseudocode

```
INPUT: daily closes VTV, MTUM, QUAL, SPY, BIL
S = panel reindexed to universe, sorted, ffilled; trim to first all-valid row
monthly_dates = last trading day of each calendar month in S
sleeve_daily = mean(VTV, MTUM, QUAL daily returns)
sleeve_var_m = monthly var(sleeve_daily, ddof=1) × 252, indexed by monthly_dates
mkt_var_m    = monthly var(SPY daily returns, ddof=1) × 252
for each month-end T:
    if fewer than 37 monthly variances through T: emit zero weights; continue
    if mode == volmanaged:
        y = last 36 sleeve_var_m;  x = mkt_var_m.shift(1) aligned to y; drop NaN
        if len < 18: scale = 1.0
        else: (α, β) = OLS(y on x); β = max(β, 0)
              pred = max(α + β × mkt_var_m(T), 1e-6)
              scale = clip(0.10 / sqrt(pred), 0.2, 1.5)
    else: scale = 1.0
    W[T, each factor] = scale/3;  W[T, BIL] = max(0, 1 − scale)
# B_monthly is decision-date; ffill to daily (buy-and-hold between rebalances)
# execution is t+1 via runner's B.shift(1)
portfolio daily return: r(d) = Σ_i B_i(d−1) × (X_i(d) − 1)
```

**CODE QUIRKS (as-is):**
- `from_registry` mode lookup is case-sensitive (no `.lower()`).
- Weights are not normalized: when scale > 1 the book sums to `scale`
  (> 1.0) with zero cash weight — leverage with no funding leg in B.
- `_monthly_realized_var` uses `pd.Grouper(freq="ME")` calendar-month
  bins while `monthly_dates` come from `trading_calendar.month_end`;
  the assert enforces 1:1 binning but a month whose last trading day
  differs from the calendar month-end still bins correctly since
  grouping is by calendar month.
- The first partial calendar month in S can produce a NaN/degenerate
  variance bin (single observation, ddof=1) — tolerated by the
  dropna/regression guards.
