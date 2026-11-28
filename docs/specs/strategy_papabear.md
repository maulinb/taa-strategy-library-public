# Implementation Spec — Papa Bear Portfolio (Livingston)

**File:** `strategy_papabear.py` (class `PapaBearPortfolio`)
**Source:** Brian Livingston (2018), "Muscular Portfolios" (BenBella Books);
strategy rules at muscularportfolios.com/papa-bear (verified Oct 9, 2026);
a clone of Mebane Faber (2013) / "The Ivy Portfolio" framework. Via the
PortfolioDB strategy card
(https://www.portfoliodb.com/portfolios/papa-bear-portfolio).
**Replication status:** labeled reconstruction.
**Spec scope:** `PAPABEAR_MODE_REGISTRY` and its single mode.

## 1. Modes

| Mode | Description |
|---|---|
| `papabear_standard` | Top 3 of the 14-asset menu by mean(3m, 6m, 12m) total returns, equal-weight 1/3 each, no cash filter — the top 3 are held even if their momentum is negative. Monthly. |

### Per-mode parameter table

| Parameter | `papabear_standard` |
|---|---|
| `funds` | 14 tickers (see §2) |
| `top_n` | 3 |
| `score_months` | [3, 6, 12] |
| `min_history_months` | 13 (constructor) |

## 2. Universe (exact tickers and roles)

**Fund menu (14 tickers, declared order):**
`EEM, IWF, VNQ, IWN, IWO, TLT, GLD, DBC, IWD, EFA, IEF, LQD, BNDX, BWX`

**Roles:** the registry carries no role dict — the menu is a role-less
`funds` list (never merged into tickers). No cash role: there is no cash
filter. `investable` = sorted set of the 14. Missing-ticker handling:
`compute_valid_start_date` raises `ValueError` if any fund is missing
from the panel; `_compute_monthly_weights` would raise KeyError on a
missing column (fail loudly).

**Assumption A1 (flagged):** universe = the 14 tickers on the PortfolioDB
card. The card's philosophy text says "13 asset classes" but its
allocation table lists 14; Livingston's own current list differs
slightly (VTV/VUG/VIOV/VIOG/VEA/VWO/VNQ/PDBC/IAU/EDV/VGIT/VCLT/BNDX).
Implemented with the card's 14 since validation is against the card's
numbers.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (Yahoo, auto_adjust=True style),
  via the runner's panel. `main()` downloads the 14 tickers from 2005-01-01.
- **Signal calendar:** last trading day of each calendar month
  (grouped by `index.to_period("M")`, `.tail(1)`).
- **Score:** for each fund, the mean of its trailing 3m, 6m, and 12m
  total returns on the month-end series
  (`sum(prices_m[a].pct_change(m) for m in [3,6,12]) / 3`).
  Livingston: average gain over the past 63, 126, and 252 trading days —
  the monthly approximation is a labeled implementation choice.

## 4. Signal computation (per signal date T)

1. `score_a(T) = (ret_3m + ret_6m + ret_12m)/3` for each fund (NaNs in
   warmup dropped per-row).
2. Top `top_n`=3 by score, descending (`sort_values(ascending=False)`).
   No tie-break documented — pandas `sort_values` is stable on the
   row's index order (the column order of `score`, i.e. the declared
   `funds` order); ties are measure-zero in practice.
3. Weights: 1/3 to each of the top 3; all others 0.
   **Warmup fallback:** if no fund has a score (all NaN), the month is
   **equal-weight 1/14 across all funds** (not zero weights) — see §10.
4. Monthly weights always sum to 1.0 (hard error, tolerance 1e-10,
   otherwise).

## 5. Portfolio construction

- Equal 1/3 to the top-3 funds; fully invested every month; no cash
  filter — negative-momentum top-3 are still held.

**Not modeled** (Livingston's execution refinements): the 20%
rebalance band (skip rebalance unless a position is >20% off target)
and the 1% bid-ask spread check. The backtest rebalances cleanly each
month.

## 6. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly; full rebalance each month.
- **Signal → execution:** decision-aligned (Convention A): month-end T's
  signal effective from the **next trading day** (T+1) via the runner's
  `B.shift(1)`. (NOTE 2026-10-13: the file's own internal `.shift(1)`
  was removed — it had double-lagged every monthly rebalance by a day.)
- Between signals: weights forward-filled daily.

## 7. Warmup

- `min_history_months = 13` (constructor).
- `compute_valid_start_date`: requires `max(score_months) + 1 = 13`
  month-end observations per fund; the daily track record starts at the
  latest such date across funds (all funds must have 13 monthly closes).
- Reference window starts 2014-06-30 (per docstring; binding constraint
  is the latest-incepting fund).

## 8. Panel contract

- **No `prepare_panel` override.** The strategy relies on the runner's
  default panel: `run()` calls `strip_until_all_tickers_valid(S)` then
  `run_daily_direct` on the trimmed panel. Standard trim-to-common-valid
  contract.
- Not PIT_MANAGED, not SELF_LOADING. Data sources: yahoo for the 14
  funds.

## 9. Reference results (for validation, not for fitting)

Docstring (validated figures):

- **Ours: 7.36% CAGR / 0.53 Sharpe / −23.5% MaxDD
  (2014-06-30 → 2026-10-08)**
- PortfolioDB card (47y): 12.72% CAGR / 0.64 Sharpe / −20.80% MaxDD;
  trailing 1Y +27.4%; GFC CAGR +14.3%; dot-com CAGR +0.6%.
- Endpoint sensitivity: 1Y ours +15.0% (to Sep-2026) vs card +27.4%;
  ours +22.5% to +30.7% at Dec-25/Mar-26/Jun-26 endpoints.
- Strategy-specific: `data/portfoliodb_replication.csv`; full library:
  `data/final_summary_report.csv`.

## 10. Known deviations / ambiguity flags

1. **A1 universe choice** (card's 14 tickers vs card text "13" vs
   Livingston's own list) — flagged assumption; validation is against
   the card's numbers.
2. **Execution refinements not modeled:** 20% rebalance band and 1%
   spread check omitted.
3. **Monthly approximation** of Livingston's 63/126/252-trading-day
   averages (labeled implementation choice).
4. **Warmup fallback:** score-less months emit equal-weight 1/14, not
   zero weights. These months pre-date the valid start date and are
   trimmed from the track record, but a builder must replicate the
   `if not top: row[:] = 1.0/len(self.investable)` branch exactly.
5. Tie-break on equal scores is unspecified (stable pandas sort on
   declared fund order); measure-zero in practice.

## 11. Pseudocode

```
INPUT: daily adjusted-close panel P for the 14 funds (trimmed to common valid)
M = last trading day of each calendar month in P
score_a = (pct_change(3) + pct_change(6) + pct_change(12))/3 on the month-end series
for each signal date T in M:
    srow = score(T), drop NaN
    if srow empty:  w = 1/14 to every fund          # warmup fallback
    else:          top3 = 3 highest scores; w = 1/3 each
    assert sum(w) == 1.0 (tol 1e-10)
# trim daily track record to the 13th month-end across funds;
# each signal effective next trading day, held all month
portfolio daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```
