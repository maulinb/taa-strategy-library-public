# Implementation Spec — Morningstar Target Momentum WAFFR

**File:** `strategy_waffr.py` (class `WaffrMomentum`)
**Source:** Morningstar, "Morningstar Target Value and Momentum Indexes"
(May 2022, Alex Bryan) — the Target Momentum construction — plus the
live construction summary "Morningstar Target Momentum Indexes"
(indexes.morningstar.com, (c) 2025).
**Replication status:** LABELED RECONSTRUCTION (do-not-attribute).
**VINTAGE CAVEAT:** the six factors are confirmed in the May 2022 paper
and the 2025 summary, but neither publishes the factor WEIGHTS. The
code uses the weights from the older "Construction Rules for the
Morningstar Canada Target Momentum Index" (Oct 2014). Weights may have
changed since 2014.
**Spec scope:** the single mode `waffr`.

## 1. Modes

| Mode | Rule |
|---|---|
| `waffr` | Each quarter-end: rank PIT S&P 500 members by WAFFR (six-factor composite, §4); hold the top 100 equal-weight with incumbency buffer + sector cap; reconstitute quarterly. |

## 2. Universe (exact tickers and roles)

- **Dynamic holdings:** point-in-time S&P 500 members via
  `members_on("sp500", quarter-end date)` from
  `data/investable_universe.py`. No fixed tickers are declared for
  holdings ("Holdings are dynamic PIT S&P 500 members").
- **Roles (per-algorithm `_TICKERS`):** `cash = "BIL"` — the fallback
  when no eligible cohort forms ("should be rare").
- `investable` is set inside `_compute_monthly_weights` to
  `all price-panel columns + [BIL]` (potentially hundreds of columns).
- `DATA_SOURCES` yahoo lists only `SPY` (for the runner price loader);
  prices/fundamentals/sectors come from the files in §3.

## 3. Data inputs and point-in-time timing

Self-loaded (the strategy does NOT use the runner's price panel — see
§9):

- `data/sp500_prices.parquet` + `data/sp500_pit_prices.parquet`
  (`load_stock_panel`; extra PIT-only columns appended).
- `data/fundamentals_ttm_pit.parquet` — PIT TTM panel (via
  `ensure_cache`): fields `ni_ttm`, `equity` (→ ROE).
- `data/earnrev_revision.parquet` — field `rev_3m` (FMP analyst
  recommendation-grade revisions; **D2 proxy** for the paper's "3-month
  fiscal EPS estimate revision"; available from 2011-12 — before that
  the factor drops out and weights renormalize).
- `data/pead_sue.parquet` — field `sue` (time-series seasonal
  random-walk earnings surprise; **D3 proxy** for the paper's "latest
  fiscal period earnings surprise").
- `data/sp500_sectors.csv` — **CURRENT** GICS sector mapping, not PIT
  (**D6**; "sector membership is sticky so the distortion is minor").
- Monthly closes: `groupby(index.to_period("M")).tail(1)` — actual last
  trading day of each month. **Signal dates must be trading days**
  (code comment).
- Quarter-ends with fewer than 12 prior month-ends of price history are
  skipped (the 12m-high factor needs 12 month-ends ending at Q).
- `_panel_at`: for PIT panels, takes the latest row ≤ quarter-end Q —
  PIT-safe by construction of the panels.

## 4. Signal computation (per quarter-end Q)

### WAFFR composite (per eligible member)

Price factors (from monthly closes; higher = better throughout):
- `12m_high = P(Q) / max(P over last 12 month-ends ending at Q) − 1`
- `ret_9m = P(Q)/P(Q−9 month-ends) − 1` (requires ≥ 9 prior month-ends)
- `ret_3m = P(Q)/P(Q−3 month-ends) − 1` (requires ≥ 3 prior month-ends)

Fundamental factors (PIT panels at Q):
- `roe = ni_ttm / equity` (±inf → NaN); available from 2016-01 — before
  that the factor drops out and weights renormalize (**D4**).
- `eps_rev = rev_3m` (D2 proxy), `surprise = sue` (D3 proxy).

Eligibility: all three PRICE factors non-NaN (no zero-fill through
warmup); fewer than `MIN_ELIGIBLE = 50` eligible → empty frame (quarter
skipped, prior cohort carried).

Ranking: each factor is percentile-ranked 0–100 across eligible stocks
(`rank(pct=True) × 100`, higher = better). WAFFR is the WEIGHTED mean
over factors with available (non-NaN) values; weights renormalize over
available factors:

| Factor | Weight (2014 Canada rules — vintage caveat) |
|---|---|
| trailing ROE | 0.20 |
| 3m fiscal EPS estimate revision (D2 proxy) | 0.30 |
| latest earnings surprise (D3 proxy) | 0.10 |
| price change from month-end 3m ago | 0.10 |
| price change from month-end 9m ago | 0.10 |
| % change from 12m high | 0.20 |

### Selection (incumbency buffer + sector cap)

`target_n = 100`, `buffer = 25`, `max_per_sector = 30`.
- Rank all scored members by WAFFR descending.
- **Pass 1** (in rank order): keep an incumbent if ranked ≤ 125
  (target + buffer); take a newcomer if ranked ≤ 100 — subject in both
  cases to the sector cap (a sector already at 30 picks blocks further
  adds).
- **Pass 2:** fill remaining slots strictly by rank (cap still
  applies).
- Weights: `1/len(picks)` equal-weight; if `picks` is empty → 100% BIL
  that quarter.
- The paper's liquidity/market-cap screens are not separately applied —
  S&P 500 PIT membership is treated as the screen (**D5**).

## 5. Portfolio construction

- `B` is a MONTHLY frame indexed by month-ends, but only quarter-end
  rows carry weights; non-quarter rows are 0.
- **Carry-forward:** `B = B.mask(B.sum(axis=1) <= 1e-12).ffill()` —
  each quarter's picks are carried across the non-rebalance months
  (a zero row means "no signal this month", not "go to cash"; without
  this the daily ffill would wipe weights to cash mid-quarter).
- Trim: the frame starts at the first quarter with non-zero weights
  (no zero-filling before the first formed cohort).
- Weight-sum validation: on every rebalanced quarter, weights must sum
  to 1.0 within 1e-8, else `RuntimeError`.
- `investable` columns = all panel tickers + BIL (the cash column is
  all-zero except on empty-pick quarters).

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| WAFFR ties | pandas `sort_values` descending (deterministic) |
| Sector cap binding | First-come in rank order wins the slot |
| Missing fundamental factor | Dropped; remaining weights renormalize |
| `< 50` eligible | Quarter skipped; prior cohort persists |
| Empty picks | 100% BIL that quarter |

## 7. Warmup, validity, and start of track record

- `min_history_months = 24` (constructor; informational — the strategy
  loads its own panel).
- Effective warmup: 12 month-ends of price history (12m-high factor) +
  PIT fundamentals availability (ROE from 2016-01; rev_3m from 2011-12).
- Track record starts at the first quarter-end with a formed cohort.
- `PRICE_TYPE = "absolute"`.

## 8. Rebalance schedule and execution timing

- **Quarterly** reconstitution (March/June/September/December
  month-ends); holdings constant within the quarter.
- **Convention A:** `run_daily_direct` forward-fills the monthly frame
  to daily with NO internal shift; the runner's `B.shift(1)` applies
  the one-day execution lag.
- The file's own `main()` computes stats with `res.B.shift(1)` —
  consistent with Convention A.
- No transaction costs modeled (the paper notes ~100%+/yr turnover —
  a real-world cost this backtest ignores).

## 9. Panel contract

- **SELF-LOADING — runner panel ignored:** `run(S)` ignores its
  argument entirely and calls `load_stock_panel()` internally. (The
  class does NOT set `PIT_MANAGED_UNIVERSE`; it simply never reads S.)
- `run_daily_direct(prices_daily)` DOES use the passed panel — the two
  entry points differ; the runner path (`run`) is the self-loading one.
- **CODE QUIRK — cash column can be silently dropped:**
  `run_daily_direct` keeps only `investable ∩ px.columns`. The
  self-loaded stock panel contains no BIL column, so on an empty-pick
  quarter (100% BIL), the cash weight is dropped by the `keep` filter
  and the row becomes all-zero (out of market earning 0%, not BIL
  return). The code comment says this "should be rare" — but the spec
  must record that the BIL fallback is not actually reachable on the
  self-loaded path.
- `ensure_cache` is called at import time for the three PIT parquet
  files (they are built on demand if missing).

## 10. Worked example

At Q = 2023-12-29: 480 PIT members have full price history; 430 have
all three price factors (≥ 50 → proceed). Each factor is
percentile-ranked 0–100; a stock at the 90th percentile on all six
with full data gets WAFFR = 90. Top-100 by WAFFR: incumbents ranked ≤
125 stay (subject to the 30/sector cap); the rest fill by rank. Each
pick gets 1/100. Weights hold through 2024-03-31.

## 11. Reference results (for validation, not for fitting)

- The paper reports index-level wealth/relative charts and factor
  regressions, not a single replicable CAGR/Sharpe/MaxDD for an S&P 500
  implementation — **no published headline to validate against**.
- Our measured stats: `data/waffr_validation.csv` (written by
  `__main__`); paper-map row to be added by the map maintainer
  (search "waffr").
- Observed drawdowns (1996-03-29 → 2026-10-09, in-file): GFC
  −51.5% (peak 2008-06-20 → trough 2009-03-09, recovered 2011-02-04);
  COVID −37.5% (2020-03-05 → 2020-03-23, recovered 2020-06-08);
  2002 double-dip −24.2%/−21.9%; 2022 −21.2%.

## 12. Known deviations from the source

1. **D1:** PIT S&P 500 universe vs Morningstar US Market (top 97%).
2. **D2:** EPS-revision factor is an FMP recommendation-revision proxy
   (not I/B/E/S fiscal EPS estimates); absent before 2011-12.
3. **D3:** earnings-surprise factor is a time-series SUE proxy (not
   analyst surprises).
4. **D4:** ROE from the PIT TTM panel; absent before 2016-01.
5. **D5:** no separate liquidity/market-cap screens.
6. **D6:** 30-per-sector cap on the CURRENT (not PIT) sector map.
7. **D7:** incumbency buffer (retain incumbents ranked ≤ 125 while
   filling to 100) — the paper's buffer parameters are unpublished.
8. **VINTAGE CAVEAT:** factor weights are the 2014 Canada rules; the
   2022 paper / 2025 summary confirm the six factors but not weights.
9. Cash leg: BIL fallback (paper has its own index cash treatment).

## 13. Pseudocode

```
INPUT: self-loaded panels (sp500 prices, PIT fundamentals, earnrev, SUE, sectors)
M = month-ends (last trading days); Q = Mar/Jun/Sep/Dec month-ends with >=12 prior month-ends
for each quarter-end Q:
    members = members_on("sp500", Q)                        # PIT
    compute 12m_high, ret_9m, ret_3m (price) + roe, eps_rev, surprise (PIT panels)
    eligible = members with all 3 price factors (>= 50 else skip quarter)
    rank each factor 0-100 (pct); WAFFR = renormalized weighted mean
        weights: roe .20 / eps_rev .30 / surprise .10 / ret_3m .10 / ret_9m .10 / 12m_high .20
    picks = top-100 by WAFFR with incumbency buffer (<=125) + 30/sector cap
    w = 1/len(picks) each (or 100% BIL if empty)
CARRY: ffill each quarter's weights across non-rebalance months; trim pre-first-cohort
DAILY: ffill to trading days; runner applies t+1 execution lag
```
