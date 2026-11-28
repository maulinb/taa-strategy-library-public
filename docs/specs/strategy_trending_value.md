# Implementation Spec — O'Shaughnessy Trending Value

**File:** `strategy_trending_value.py` (class `TrendingValue`)
**Source:** James P. O'Shaughnessy (2012), "What Works on Wall Street",
4th ed. (McGraw-Hill), Ch. 27 (Trending Value). Also AAII Journal, Oct
2013 (revised composite — NOT implemented; we implement the book's 4th-ed
composite; documented in §12).
**Replication status:** labeled reconstruction (book rules are prose
with Compustat/CRSP backtests; monthly cadence and PIT adaptations are
our spec).
**Spec scope:** the `TrendingValue` class and its 2 registry modes
(`tv_25`, `tv_50`), plus the local helpers in `stock_pit.py` that the
strategy calls directly.

## 1. Modes

| Mode | `top_n` | Rule |
|---|---|---|
| `tv_25` | 25 | Cheapest decile by Value Composite Two → top 25 by 6-month momentum, equal-weight |
| `tv_50` | 50 | Same screen → top 50 by 6-month momentum, equal-weight |

Both modes share identical screening logic; they differ only in how
many momentum leaders are bought from the value pool.

## 2. Universe (exact tickers and roles)

The traded universe is **dynamic**: PIT S&P 500 members at each
month-end T, via `data/investable_universe.py::members_on("sp500",
tstr)`, intersected with names that have BOTH price coverage in
`data/sp500_ohlcv.parquet` AND fundamental coverage in the PIT panels
(`stock_pit.pit_members` — members missing from either are dropped, so
delisted ever-members absent from the FMP fundamental file never enter
the screen).

- There are no fixed per-mode ticker roles: `MODE_PARAMS` carries
  `"tickers": {}` (empty) for both modes. (Per-algorithm ticker roles
  still apply — this algorithm's roles are empty and its picks are
  dynamic.)
- `$200M` nominal market-cap floor (`MCAP_FLOOR = 200e6`) — non-binding
  for S&P 500 (the book inflation-adjusts; moot here, documented).
- `required_tickers()` returns `["SPY"]` — a stub so the runner hands
  the strategy a non-empty panel; the real data is self-loaded (see
  §8).

⚠️ SURVIVORSHIP CAVEAT (from the docstring, Oct 11 2026): membership is
PIT, but the price panel covers only 672 of 1177 ever-members —
delisted tickers are mostly missing from FMP history. Measured impact
on the sibling stock-picker family: momentum-only 24.26% CAGR on
current constituents → 13.74% on ever-members (−10.5pp). **Treat all
CAGRs below as UPPER BOUNDS.**

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes AND opens from `data/sp500_ohlcv.parquet`
  via `stock_pit.load_ohlcv()` (self-loaded; the runner's `S` argument
  is ignored — `run(S=None)`).
- **Fundamentals:** PIT quarterly panels from
  `data/fundamentals_pit_q.csv` via
  `stock_pit.build_panels(stock_pit.full_panel_specs(), months=months)`
  — all statement rows satisfy `acceptedDate <= T` (no lookahead);
  derived pickle cache `data/stock_pit_panels.pkl` may be used.
- **Signal calendar:** `months = stock_pit.monthly_index()` — calendar
  month-ends from 2015-01-31 (`closes.resample("ME").last()` labels);
  `closes_m = trading_calendar.month_end(closes, "last")` — last
  trading day of each calendar month.
- **Market cap:** `stock_pit.mcap_panel(lvl_shares, closes_m)` = PIT
  latest-known diluted shares × close(T). No lookahead.
- **TTM fields:** `ttm_ni`, `ttm_revenue`, `ttm_ebitda`, `ttm_ocf`
  (trailing-twelve-month, PIT); level fields: `lvl_equity`
  (totalStockholdersEquity), `lvl_debt` (totalDebt), `lvl_cash`
  (cashAndCashEquivalents).

## 4. Signal computation (per month-end T)

Let mc(T) = PIT market cap at T, ev(T) = mc(T) + debt(T) − cash(T).

**Step 1 — the five Value Composite Two ratios** (all PIT as of T):

| Ratio | Formula | Validity requirement |
|---|---|---|
| P/E | mc / TTM netIncome | TTM netIncome > 0 |
| P/B | mc / totalStockholdersEquity | equity > 0 |
| P/S | mc / TTM revenue | TTM revenue > 0 |
| EV/EBITDA | ev / TTM ebitda | TTM ebitda > 0 AND ev > 0 |
| P/CF | mc / TTM operatingCashFlow | TTM ocf > 0 |

**Step 2 — eligibility:** a member enters the screen iff
`mc ≥ $200M`, all five ratios are non-NaN, and all five validity
requirements hold. (Strictness is documented: the book is silent on
missing data; this implementation requires all five.)

**Step 3 — composite:** each ratio is ranked ascending (lower multiple
= cheaper = better rank); the composite = the **mean of the five
ranks**. The value pool = the cheapest decile:
`decile_n = max(1, int(len(composite) × 0.10))` names with the lowest
composite (ties in the mean rank broken by pandas sort order —
`sort_values()` default quicksort; no explicit tie-break specified).

**Step 4 — momentum:** `mom6 = closes_m.shift(1) / closes_m.shift(7) −
1.0` — the six-month return ending one month ago (T−1m vs T−7m, the
standard 6-1 skip convention). Within the value pool only, rank by
`mom6` descending and take the top `top_n` (25 or 50). If the pool is
smaller than `top_n`, all pool names with valid momentum are bought.
If no pool name has valid momentum, the month is skipped (zero row).

**Step 5 — weights:** `B[T, picks] = 1.0 / len(picks)` (equal-weight).

The screen loop runs over `months[6:]` (the first 6 calendar month-ends
are skipped outright); months with no members, no eligible names, or
no valid momentum keep a zero row. `self._picks[T]` and
`self._coverage[T] = (n_members, n_eligible)` are stored per month.

## 5. Portfolio construction (per month-end T)

- `B_m` is a month-end × ticker frame (tickers = all closes columns);
  each live month holds `1/len(picks)` in each pick, 0 elsewhere.
- Execution is delegated to `stock_pit.execute_next_open(closes,
  opens, B_m, gamma=GAMMA)` with `GAMMA = 0.0002` (2bps half-turnover):
  the signal at month-end T trades at the **next trading day's open**;
  the old portfolio earns close(T) → open(T+1); the new portfolio
  earns open → close daily. Turnover cost `gamma × half-turnover` is
  charged on trade days. **The reported equity (`res.equity_net`) is
  NET of these costs.**
- `res.execution = "open"`; `res.daily_turnover` holds the daily
  turnover series; `AlgoResult` is built on `X_d`/`B_d` aligned to the
  traded window (`X_d.loc[eq.index]`).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Composite ranking ties | Not specified — pandas `sort_values()` default (quicksort, not stable) |
| Decile size | `max(1, int(0.10 × n_eligible))` — floor, minimum 1 name |
| Momentum ranking ties | Not specified — pandas `sort_values(ascending=False)` default |
| Pool smaller than `top_n` | Buy all valid-momentum pool names |
| Missing any of the 5 ratios | Name excluded from the screen entirely |
| Ratio validity (e.g. negative earnings) | Excluded (`> 0` required on each denominator input) |

## 7. Mode-specific gates / overlays

None — both modes run the identical two-factor screen; only `top_n`
differs.

## 8. Warmup, validity, and start of track record

- **Panel contract:** SELF-LOADING. `run(S=None)` ignores the runner
  panel and loads `data/sp500_ohlcv.parquet` (prices) and
  `data/fundamentals_pit_q.csv` (PIT fundamentals) via `stock_pit`.
  No `prepare_panel` override; the runner's pre-trim is irrelevant.
  `min_history_months = 14` (base-class attribute; effective warmup is
  the fundamentals + 7-month momentum pipeline).
- **Coverage start:** signals need 7 month-ends of prices for `mom6`
  and PIT fundamentals from 2015-01; the loop starts at `months[6:]`
  and the first live month is when the screen first yields picks
  (validation: Aug 2016).
- **`execute_next_open` trims the leading pre-signal period** (no
  non-zero allocation yet) — the reported track record starts at the
  first traded day.
- **Survivorship:** see §2 — PIT membership intersected with
  price+fundamental coverage; delisted names mostly absent → CAGRs are
  upper bounds.

## 9. Rebalance schedule and execution timing

- **Rebalance:** monthly. The full portfolio is re-formed every live
  month-end (two-factor rotation; turnover reported per mode:
  tv_25 ~3.3x/yr, tv_50 ~1.8x/yr).
- **Signal → execution:** month-end T close signal → trade at the next
  trading day's OPEN (T+1 open), paying 2bps half-turnover. This is
  stricter than the library's usual next-close (t+1) convention —
  the strategy earns the overnight gap from close(T) to open(T+1) on
  the OLD portfolio.
- **Between signals:** the executed portfolio is held; daily
  open→close and close→open returns accrue to the held positions.

## 10. Worked example

At month-end T, suppose 480 PIT members have price+fundamental
coverage; 390 pass the $200M floor and all five ratio-validity checks.
Each of the 390 gets five ascending ranks; composite = mean rank.
Decile: `max(1, int(390 × 0.10)) = 39` cheapest names form the value
pool. Their 6-1 momentum (`closes_m(T−1m)/closes_m(T−7m) − 1`) is
ranked; tv_25 buys the top 25 at 4% each, tv_50 the top 50 at 2% each.
At the next trading day's open the trades execute (2bps on
half-turnover); the portfolio is held until the next month-end screen.

## 11. Reference results (for validation, not for fitting)

Validation 2026-10-11, PIT S&P 500, Aug 2016 → Oct 2026, monthly
rebalance, next-open execution, 2bps costs (NET figures;
`data/trending_value_validation_20261011.csv`):

- `tv_25`: **9.18% CAGR / 0.49 Sharpe / −55.85% MaxDD / 3.3x turnover**
- `tv_50`: **8.86% / 0.47 / −57.87% / 1.8x**

Book (1964–2009, Compustat/CRSP "All Stocks"): Trending Value
25-stock 21.19%/yr vs All Stocks 11.22%/yr; $1,000 → $6.9M (25-stock) /
$4.1M (50-stock); MaxDD 50.5%; value-composite-only 17.3%/yr;
momentum-only 14.5%/yr; beat All Stocks in 100% of rolling 5-year and
99% of rolling 3-year periods. Gap vs our window is window-driven (the
2016–2026 large-cap growth regime punished the cheap decile) plus
universe (S&P 500 large-cap vs All Stocks) and rebalance (monthly vs
the book's 12 overlapping annual cohorts). Directionally consistent:
25-stock beats 50-stock; +30.1% in the 2021 value rotation.
**CAGRs are UPPER BOUNDS (survivorship caveat, §2).**

## 12. Known deviations from the paper / write-up

1. **Rebalance:** monthly re-formation vs the book's 12 overlapping
   monthly-formed annual portfolios (ours turns over more).
2. **Momentum definition:** 6-month return with a one-month skip
   (T−1m/T−7m); the book says "price appreciation over the past six
   months" without specifying the skip.
3. **Universe:** PIT S&P 500 large-cap vs the book's "All Stocks"
   (mcap ≥ $200M inflation-adjusted, incl. ADRs) — the value premium
   is historically stronger in smaller caps; expect attenuation.
4. **Composite:** the book's 4th-ed five ratios (P/E, P/B, P/S,
   EV/EBITDA, P/CF) — NOT the Oct-2013 AAII revision (which dropped
   P/B and substituted FCF/EV).
5. **Costs:** 2bps half-turnover at next-open execution (the book is
   gross).

## 13. Pseudocode

```
INPUT: months = calendar month-ends ≥ 2015-01-31
LOAD: closes, opens = stock_pit.load_ohlcv()          # sp500_ohlcv.parquet
      panels = stock_pit.build_panels(full specs)      # PIT, acceptedDate ≤ T
closes_m = last trading day of each month in closes
mcap = PIT shares × closes_m;  ev = mcap + debt − cash
mom6 = closes_m.shift(1)/closes_m.shift(7) − 1         # 6m, 1m skip
for each month-end T in months[6:]:
    members = pit_members(members_on("sp500", T), closes_m, panels)
    eligible = {m: mc≥$200M and all 5 ratios valid (denominators > 0)}
    ranks = [ascending rank of each ratio over eligible]
    composite = mean of the 5 ranks
    pool = max(1, int(0.10×|eligible|)) cheapest by composite
    m = mom6[T, pool].dropna(); skip month if empty
    picks = top top_n of m (25 or 50)
    B_m[T, picks] = 1/len(picks)
equity_net, turnover = execute_next_open(closes, opens, B_m, gamma=0.0002)
    # trade at next trading day's OPEN; 2bps half-turnover; trim pre-signal
```

## 14. Known code quirks / bugs (as-is behavior)

1. **`MODE_REGISTRY` maps mode → CLASS, not config:**
   `MODE_REGISTRY = {k: TrendingValue for k in MODE_PARAMS}` — unlike
   every other strategy file where the registry maps mode → config
   dict. Any runner code expecting `MODE_REGISTRY[mode]` to be a dict
   (e.g. reading `["tickers"]`) will break on this file. CODE-SMELL —
   works only because the runner special-cases it or calls
   `from_registry`.
2. **Tie-breaking unspecified** (composite and momentum sorts use
   pandas quicksort defaults) — a reimplementation must choose a
   deterministic rule and will not be byte-identical on ties.
3. **`B_m` is indexed by calendar month-ends** (`monthly_index()`,
   `resample("ME")` labels) while `closes_m` uses last-trading-day
   labels; `execute_next_open` maps each T to the next trading day via
   `searchsorted(T, side="right")` — consistent, but a builder must not
   "align" the two indexes.
4. **The docstring's validation window ("Aug 2016 → Oct 2026") is the
   first-live-month, not a fixed start** — it shifts with data
   availability; the survivorship caveat (§2) dominates any comparison.
