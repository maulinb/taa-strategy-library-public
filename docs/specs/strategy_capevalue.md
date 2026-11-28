# Implementation Spec — Faber CAPE Country Value (10y-reversal proxy)

**File:** `strategy_capevalue.py` (class `CapeCountryValue`)
**Source:** Faber (2012), "Global Value: Building Trading Models with the
10-Year CAPE" (Cambria; basis for the GVAL ETF),
https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2129474.
**Replication status:** labeled reconstruction — "cheap" = worst trailing
10-year price performer (10y reversal), NOT true CAPE (price / 10y average
real earnings). Labeled approximation A1; results read as "10y-reversal
value," not CAPE.
**Spec scope:** the `CapeCountryValue` class and its single registry mode.

## 1. Modes

| Mode | Selection | Rebalance | Weighting |
|---|---|---|---|
| `cape_quartile` | Cheapest quartile by 10y trailing price return | Annual, December month-end | Equal weight |

`top_n = max(2, len(funds) // 4)` = max(2, 2) = **2** of the 10 ETFs.
`from_registry` lowercases the key and raises `ValueError` on unknown modes.

## 2. Universe (exact tickers and roles)

`CAPE_UNIVERSE` (fixed, in this order):
`EWA, EWG, EWJ, EEM, EWC, EWS, EWU, EWP, EWI, EWL`
(10 liquid iShares country ETFs). `investable = sorted(set(funds))`.
No cash role — the strategy is always fully invested once live.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for the 10 country ETFs.
- **Month-end closes:** `groupby(index.to_period("M")).tail(1)` — last
  trading day of each month.
- **CAPE proxy:** `ret10y = prices_m.pct_change(120)` — trailing 10-year
  price return at each month-end. "Cheap" = LOWEST 10y return (worst
  performer). Requires 120 valid month-ends of price history per asset.
- **Signal dates:** December month-ends only. All quantities use prices ≤
  the December close (no lookahead).

## 4. Signal computation (per signal date T = December month-end)

1. Take the 10y trailing return row `ret10y.loc[T]`; drop NaN.
2. **Warmup gate:** if fewer than all 10 funds have a valid 10y return,
   skip (no signal that December).
3. Rank ascending (cheapest = lowest return first); `picks` = the first
   `top_n` (= 2) tickers.
4. Weight `w = 1 / len(picks)` each (equal weight; `len(picks)` is always
   2 when a signal fires).
5. Write the signal into the monthly weights frame twice (Oct 12/13, 2026
   audit fixes):
   - `B.loc[T] =` full-row replace with the new weights — the December
     month-end row itself carries the new portfolio, so with the runner's
     `B.shift(1)` the rotation takes effect the NEXT trading day
     (previously only next-year rows were written, which delayed every
     rotation to Feb 1 and left a stale January).
   - Next calendar year's Jan–Nov month-end rows are set to the same
     weights (each written exactly once; December rows belong to their own
     signal iteration).
   - (Oct 13 fix: an extra in-code `.shift(1)` was removed — it had
     stacked with the runner's shift into a two-day stale signal.)
6. **Invariant:** every non-zero row sums to 1.0 within `1e-10`, else
   `RuntimeError`.

## 5. Portfolio construction (per signal date T)

- 2 cheapest-quartile country ETFs, 50% each, held January–December.
- Fully invested at all times once live; no cash, no leverage, no shorting.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| 10y-return ties | `sort_values(ascending=True)` — pandas default (quicksort, order among exact ties not contractual); ties at the 2nd/3rd boundary are not specially handled |
| Incomplete cross-section | Whole December signal skipped (needs all 10 valid) |
| Row-sum invariant | `1e-10` tolerance; violation is a hard `RuntimeError` |

## 7. Gates/filters

None. There is no valuation-threshold gate (e.g. CAPE < 10) — the rule is
purely relative (cheapest quartile), so the portfolio always holds 2
markets even when all are expensive.

## 8. Warmup, validity, and start of track record

- **Warmup:** 121 months of valid price history per asset
  (`min_history_months=121`; `compute_valid_start_date` requires 121
  monthly observations per fund and takes the max across funds — EEM,
  incepted 2003-04, binds in the reference run).
- **Track record:** `run_daily_direct` starts the daily panel at the valid
  start date; the first December signal on/after it begins the invested
  history (2013-12-31 in the reference run). Earlier rows are not
  zero-filled.
- **Panel contract:** DEFAULT (runner's `dropna(how="any")` pre-trim is
  benign). Reasoning: `run()` applies `strip_until_all_tickers_valid`
  itself and `compute_valid_start_date` enforces the 121-month per-asset
  requirement — the runner's pre-trim converges to the same start, and the
  10-year lookback is measured panel-relative after the strip either way.
  No code follow-up needed.
- **Window caveat (A2):** the backtest covers barely one independent
  10-year holding period (starts ~2013); the paper's 12.3% figure is a
  10y-forward average across many country-years and cannot be replicated
  by this statistic.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** annual. One rotation per year at the December
  month-end close.
- **Signal → execution:** Convention A — the December row carries the new
  weights (full-row replace); the runner's `B.shift(1)` makes the rotation
  effective the next trading day; held through the next December.
- **Between signals:** weights held constant (forward-filled daily).

## 10. Worked example (illustrative)

December 2020 month-end. 10y trailing returns: EWA +12%, EWG −8%, EWJ +5%,
EEM +41%, EWC +19%, EWS +33%, EWU −14%, EWP +7%, EWI −2%, EWL +9%.
Cheapest 2: EWU (−14%), EWG (−8%) → 50% each. `B.loc[2020-12-31] =
{EWU: 0.5, EWG: 0.5}`; Jan–Nov 2021 month-end rows likewise. Effective
2021-01-04 (next trading day), held until the December 2021 signal.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, matched by
File column `strategy_capevalue.py`):

| Mode | Start | End | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|---|
| `cape_quartile` | 2013-12-31 | 2026-10-16 | 7.45% | 0.38 | −44.54% |

The file docstring's post-audit standalone figures (7.59% / −44.54%,
2014-01-02 → 2026-10-13) are consistent within window/rounding.

## 12. Known deviations from the paper

1. **A1 (labeled):** 10y price reversal STANDS IN for 10y CAPE. True CAPE
   needs 10y average real earnings per country — unavailable. The proxy
   captures "beaten-down markets" but misses earnings-driven cheapness.
2. **A3:** 10 ETFs, not the paper's 30–40 countries.
3. **A2:** window covers ~one independent 10y holding period; reported
   CAGR is buy-and-hold of the rotating quartile, not the paper's
   forward-10y average.
4. **Execution:** rotation effective T+1 (library no-lookahead convention).

## 13. Pseudocode

```
INPUT: daily close panel P for the 10 country ETFs
Pm = last trading day close of each calendar month in P
ret10y = Pm.pct_change(120)                              # 10y trailing return
B = zeros(index=Pm.index, columns=sorted(ETFs))
for each December month-end T in Pm.index:
    row = ret10y.loc[T].dropna()
    if len(row) < 10: continue                           # warmup gate
    picks = row.sort_values(ascending=True).index[:2]     # cheapest 2
    w = 1/2
    B.loc[T, picks] = w                                  # signal row: full replace
    yr = T.year + 1
    for each month-end M with M.year == yr and M.month != 12:
        B.loc[M, picks] = w
assert all non-zero rows sum to 1.0 (tol 1e-10)
start = max over ETFs of (121st valid month-end)
B_d = B ffill'd to daily from start onward; X_d = P.pct_change()+1
portfolio daily return: r(d) = Σ_i B_d[i](d-1) × (X_d[i](d) − 1)  # runner shift(1)
```
