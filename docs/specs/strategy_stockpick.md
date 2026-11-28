# Implementation Spec — Piotroski F-Score + Momentum Stock-Pick Sleeve

**File:** `strategy_stockpick.py` (class `StockPick`)
**Source:** Piotroski (2000, *Journal of Accounting Research*) — 9-signal
F-score; Chan, Jegadeesh & Lakonishok (1996, *JF*) — price + fundamental
momentum; Asness, Moskowitz & Pedersen (2013, *JF*) — value+momentum combo.
**Replication status:** verified rules; UNIVERSE HAS LABELED SURVIVORSHIP BIAS
(A1) — see the PIT sibling `strategy_stockpick_pit.py` for the corrected
edition.
**Spec scope:** all 9 modes in `STOCKPICK_MODE_REGISTRY`. This is a
single-stock sleeve: it self-loads its own constituent price panel and
fundamentals (the runner's ETF frame is ignored).

## 1. Modes (9)

| Mode | mom_lookback | rebalance | quality (F>=7) | Notes |
|---|---|---|---|---|
| piotroski_momentum | 12 | annual (May) | yes | base mode |
| piotroski_momentum_q | 12 | quarterly (Feb/May/Aug/Nov) | yes | TTM F-scores |
| piotroski_momentum_m | 12 | monthly | yes | momentum re-rank monthly; F universe refreshed quarterly |
| piotroski_only | 12 (unused) | annual | yes | no momentum: rank by F-score desc, tie-break lowest P/B (no_momentum=True) |
| momentum_only | 12 | annual | no | no F filter; comparison mode |
| pm_3m_q | 3 | quarterly | yes | sensitivity grid cell |
| pm_6m_q | 6 | quarterly | yes | sensitivity grid cell |
| pm_3m_m | 3 | monthly | yes | sensitivity grid cell |
| pm_6m_m | 6 | monthly | yes | sensitivity grid cell |

Shared constants: TOP_N = 20, F_MIN = 7 (module-level). No per-mode ticker
roles exist — the traded universe is the dynamic stock panel (see Section 2).
The `index` constructor arg defaults to "sp500" (point-in-time membership
via members_on); all registry modes use the default.

## 2. Universe and roles

No static per-algorithm tickers. The candidate universe at each rebalance
date rdate = point-in-time index members: `members_on("sp500", rdate)` from
`data.investable_universe` — no survivorship bias in membership BY
CONSTRUCTION. `required_tickers()` returns ["SPY"] only as a benign runner
gate (the class has `PIT_MANAGED_UNIVERSE = True`); the runner's ETF price
frame is ignored — `run()` calls `load_constituent_panel()` and prices are
never taken from S.

**LABELED SURVIVORSHIP BIAS (A1):** membership is PIT, but the price panel
(`sp500_prices.parquet`, current constituents, full history) has no price
history for delisted names — tickers without price data drop out via dropna.
The docstring measures the impact at -10.5pp for momentum-only (see Section 8).

## 3. Data inputs and point-in-time timing

- **Prices:** `data/sp500_prices.parquet` (via `ensure_cache`; tickers
  normalized BRK.B -> BRK-B), sorted daily closes. `DATA_SOURCES["parquet"]`.
- **Fundamentals:** FMP-built caches — `data/fundamentals_cache.csv` (annual)
  and `data/fundamentals_quarterly.csv` (quarterly) (`DATA_SOURCES["csv"]`).
  Statement frames are pivoted from (symbol, stmt, date) rows.
- **Membership:** `data/membership/*.csv` via `members_on()` (`#25` flag:
  loads own panel; runner supplies minimal frame).
- **F-score caches:** `data/annual_fscores.parquet` (+ `annual_bookps.parquet`
  for the P/B tie-break) and `data/ttm_fscores.parquet`; rebuilt when the
  source CSV is newer than the cache (FX-FSCORE-CACHE-01 rule).

**Signal calendar:** monthly. Month-ends are the actual last trading day of
each calendar month (last-tradable-day labels via `groupby(to_period("M")).
tail(1)`, not `resample("ME")`).

## 4. F-score computation

**Annual** (`compute_annual_fscores`): per (fiscal year, symbol), from
income/balance-sheet/cash-flow statements aligned on fiscal year; needs >= 2
fiscal years. Nine binary signals (1 point each):

1. ROA > 0 (netIncome / totalAssets)
2. operatingCashFlow > 0
3. dROA > 0 (year-over-year change)
4. operatingCashFlow > netIncome (accruals)
5. d(leverage) < 0, where leverage = longTermDebt (falling back to totalDebt) / totalAssets
6. d(current ratio) > 0 (currentAssets / currentLiabilities)
7. no new shares: `shares.diff() <= 0 OR shares.diff()/shares.shift(1) < 0.01`
   — see Section 8 FLAG (code allows up to 1% growth; docstring says "no new
   shares issued")
8. d(gross margin) > 0 (grossProfit / revenue)
9. d(asset turnover) > 0 (revenue / totalAssets)

A fiscal year scores only if netIncome, totalAssets, operatingCashFlow,
revenue, grossProfit are all non-NaN. Also returns book value per share
(totalStockholdersEquity / weightedAverageShsOut) for the `piotroski_only`
P/B tie-break (sort by F-score desc, then lowest P/B).

**TTM** (`compute_ttm_fscores`): per quarter-end, TTM = rolling-4 sum of
income/cash-flow fields; balance sheet = latest quarter (ffilled onto the
income timeline); changes compare against the TTM ending 4 quarters prior.
Same nine signals (roa > roa_p, etc.). Result cached to
`data/ttm_fscores.parquet`.

**F-universe at rebalance date:**
- annual: fiscal year = rdate.year - 1 (A2: May rebalance uses the FY ending
  the prior calendar year; 10-Ks due ~Mar — conservative, no lookahead).
  Tickers with F >= F_MIN.
- quarterly/monthly: TTM F-score through the quarter ending 2 months before
  rdate (A3: ~2-month reporting lag; quarterly rebalances Feb/May/Aug/Nov use
  the quarter ending 2 months prior; monthly uses the latest available under
  the same 2-month lag — note both code branches are identical).

## 5. Momentum and selection

**Momentum** (`momentum_panel`): `mom(T) = p(T-1)/p(T-n) - 1` on month-end
closes, with n = mom_lookback in {3, 6, 12}. The most recent month is
SKIPPED (Jegadeesh-Titman reversal; A5) — the formation window is the
n-month return ENDING one month before the signal date. Needs price at both
endpoints (dropna handles missing).

**Selection per rebalance date rdate:**
1. Candidate set = PIT members on rdate (`members_on`), intersected with the
   F >= 7 universe (quality modes) — annual modes use the FY F-universe;
   monthly modes reuse the F-universe computed for the current quarter
   (funiv_cache keyed by quarter).
2. `piotroski_only` (`no_momentum`): rank candidates by F-score desc,
   tie-break lowest P/B; take top 20 among tickers with price data.
3. `momentum_only` (`quality=False`): rank PIT members by momentum desc; take
   top 20.
4. Quality + momentum modes: among the F >= 7 candidates, rank by momentum
   desc; take top 20.
5. If no picks (data gap), hold the previous rebalance's picks.
6. Equal weight: each pick gets 1/len(picks) on the monthly frame; picks are
   forward-filled across non-rebalance months (held between rebalances, A6).
7. No transaction costs in the backtest (turnover reported separately via
   `turnover_annualized()` — one-way, from pick changes).

## 6. Rebalance schedule and execution timing

- **Rebalance:** annual in May; quarterly at Feb/May/Aug/Nov month-ends;
  monthly at every month-end (momentum re-rank monthly, F-universe refreshed
  quarterly). Fully rebalanced at each rebalance date.
- **Execution:** Convention A — the monthly weight row at month-end T is the
  decision at T; the runner's `B.shift(1)` puts it into effect the next
  trading day. Daily frame = monthly weights forward-filled.

## 7. Warmup and panel contract

- No class-level `min_history_months` is passed (constructor leaves it to the
  base default).
- `compute_valid_start_date`: start = max(first rebalance date,
  (mom_lookback+1)-th month-end); for quarterly/monthly modes additionally
  max with (first TTM F-score quarter-end + 3 months) — TTM needs 8 quarters
  of statement history.
- **Panel contract:** the strategy does NOT override `Algo.prepare_panel` and
  effectively IGNORES the runner's panel: `run()` loads its own constituent
  panel via `load_constituent_panel()` and calls `run_daily_direct(panel)`.
  The runner's default pre-trim is therefore moot (the contract question does
  not apply — the strategy self-loads). `PIT_MANAGED_UNIVERSE = True` flags
  this; `required_tickers()` returns ["SPY"] only so the runner's non-empty
  panel gate passes.

## 8. Reference results (for validation, not for fitting) — STALE, re-run pending

From the docstring (measured pre-fix, see caveat):

- momentum-only: 24.26% CAGR; Piotroski+momentum: 18.03% CAGR — both are
  UPPER BOUNDS inflated by the A1 survivorship bias.
- PIT sibling (strategy_stockpick_pit) measures: momentum-only 13.74%,
  Piotroski+momentum 12.72% — bias measured at -10.5pp / -5.3pp.

**FIX Oct 13 2026 (docstring):** `main()`/`_run_mode` now use the runner's
B.shift(1) (T+1 execution); the numbers above were computed with same-day
execution (`res.equity`) and are further inflated — re-run pending. Do not
quote these figures as current.

## 9. Known deviations / ambiguities

1. **A1 (labeled):** membership is PIT but price coverage is not — delisted
   names without price history drop out via dropna. Remaining upward bias;
   use stockpick_pit for the honest version.
2. **FLAG — "no new shares" signal vs docstring:** the docstring's F-score
   list says "(7) no new shares issued", but the code awards the point when
   `sh.diff() <= 0 OR sh.diff()/sh.shift(1) < 0.01` (annual) — i.e. share
   growth up to 1% still earns the point. Follow the CODE: the signal is
   "shares did not grow by more than 1%", not "strictly no new shares".
   Same construction in the TTM version (`sh <= sh_p OR sh_growth < 0.01`).
3. **FLAG — quarterly vs monthly F-universe lag:** `_f_universe` has
   identical branches for "quarterly" and "monthly" (both use a 2-month
   reporting lag); the docstring's A3 distinguishes them in prose but the
   code does not. Follow the code.
4. A2: annual May rebalance uses the FY ending the prior calendar year
   (10-Ks due ~Mar; most S&P 500 are Dec year-end).
5. A4: TTM = rolling-4 sums; balance sheet = latest quarter; changes vs the
   prior 4-quarter block (8 quarters of history).
6. A6: no transaction costs; turnover reported separately.
7. A7: Piotroski's 23% is 1976-1996 high-B/M equal-weighted; expect decay on
   large-cap recent data. The improvement over momentum_only is the test.
8. A8: FMP fundamentals via data/pull_fundamentals.py; cached CSVs.

## 10. Pseudocode

```
INPUT: self-loaded panel — daily closes from data/sp500_prices.parquet;
       annual/quarterly fundamentals CSVs; membership via members_on()
F_annual[sym, fy] = 9-signal F-score (Section 4); F_ttm[sym, qe] likewise
M = last trading day of each calendar month
mom(T) = close(T-1m) / close(T-n) - 1, n in {3,6,12}
for each rebalance date R (annual=May, quarterly=Feb/May/Aug/Nov, monthly=each):
    pit = members_on("sp500", R)                     # PIT membership
    funiv = {tickers with F >= 7 usable at R}         # annual: FY=R.year-1;
                                                      # quarterly/monthly: TTM thru qe(R-2m)
    if no_momentum: picks = top-20 by F-score desc (tie-break lowest P/B), intersected pit+prices
    elif not quality: picks = top-20 PIT members by mom desc
    else: picks = top-20 of (funiv intersect pit) by mom desc
    if not picks: picks = previous picks
    emit 1/len(picks) per pick for month R
# daily: forward-fill monthly weights; weights at month-end T held from T+1
```
