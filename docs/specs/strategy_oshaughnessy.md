# Implementation Spec — O'Shaughnessy Screens

**File:** `strategy_oshaughnessy.py` (class `OShaughnessy`)
**Source:** James P. O'Shaughnessy, "What Works on Wall Street", 4th ed.
(McGraw-Hill, 2012); 3rd-ed figures via Stockopedia/AAII writeups.
**Replication status:** LABELED RECONSTRUCTION. Universe substitutions
(PIT S&P 500 / S&P 600), median-for-mean filters, TTM-quarterly
fundamentals, and 12-1 momentum for 52-week relative strength are OUR
SPEC (documented below).
**Spec scope:** `MODE_PARAMS` (aliased as `MODE_REGISTRY` for the classes)
and its three modes.

## 1. Modes

| Mode | Screen | Universe | Picks |
|---|---|---|---|
| `os_cornerstone_value` | Market Leaders filter → top 50 by TTM dividend yield | PIT S&P 500 | 50 |
| `os_cornerstone_growth` | EPS YoY up + P/S < 1.5 → top 50 by 12m momentum | PIT S&P 500 | 50 |
| `os_tiny_titans` | P/S < 1 + $500k/day liquidity → top 25 by 12m momentum | PIT S&P 600 | 25 |

### Per-mode parameter table

| Parameter | `os_cornerstone_value` | `os_cornerstone_growth` | `os_tiny_titans` |
|---|---|---|---|
| `universe` | `sp500` | `sp500` | `sp600` |
| `screen` | `value` | `growth` | `titans` |
| `top_n` | 50 | 50 | 25 |
| `gamma` (half-turnover cost) | 0.0002 (2 bps) | 0.0002 | 0.0002 |

## 2. Universe (exact tickers and roles)

- No fixed ticker list: the universe is **point-in-time index membership**
  from `data/investable_universe.py` `members_on("sp500"/"sp600", date)`,
  restricted to tickers present in the self-loaded OHLCV panel.
- Price panels: `sp500_ohlcv_tr.parquet` (786 names, 2015+) and
  `sp600_ohlcv_tr.parquet` (886 names, 2019+) — total-return OHLCV
  (Nov 2026; raw panels excluded dividends).
- Roles: `_TICKERS = {"cash": None}` — fully-invested screens; an empty
  signal yields cash (zero weight), not a cash ticker. No cash ticker
  role is populated.

## 3. Data inputs and point-in-time timing

- **Prices:** self-loaded daily OHLCV from the two total-return parquet
  panels (Nov 2026; the raw panels excluded dividends — see §11). The
  file ignores the runner's price panel `S` except via `required_tickers`
  → `["SPY"]`, which only gives the runner a non-empty frame.
- **Fundamentals:** point-in-time TTM quarterly fields from
  `data/fundamentals_ttm_pit.parquet` (built by
  `data/build_fundamentals_ttm_pit.py`); at month-end T only rows with
  `acceptedDate <= T` are visible.
- **Dividends:** TTM dividend yield panel `data/divyield_ttm.csv`.
- **Membership:** `members_on(universe, T)` — PIT index constituents.
- **Liquidity (titans):** trailing-20-day mean dollar volume computed
  strictly before T (`volumes.rolling(20).mean()` at month-end T).
- Market cap at T = PIT quarterly shares × close(T). P/S = mktcap / TTM
  revenue. Momentum = close(T−1m)/close(T−12m) − 1 (12-1, raw price,
  not index-relative — a labeled deviation).

## 4. Signal computation (December month-end T only)

Rebalance dates: December month-ends with T ≥ the 13th month-end of the
panel (`months[12]`); sp600 modes additionally require T ≥ 2020-12-31.
First signal with picks: Dec-2016 (value); growth's EPS-up filter first
binds Dec-2017; sp600: Dec-2020.

**Common pre-filter:** candidates = members with non-NaN 12-1 momentum
AND non-NaN P/S.

- **Value (Market Leaders):** above-median mktcap, above-median shares
  outstanding, above-median CFO-per-share, sales > 1.5× median; of those,
  top 50 by TTM dividend yield, strictly positive yield required
  (zero-yield is treated as a data hole). (Book: "above average" → our
  median cutoffs; CFO/share = operating-cash-flow per share, proxying the
  book's (income+depreciation)/shares; 4th-ed shareholder yield →
  dividend yield only.)
- **Growth:** TTM net income at T > TTM net income 12 months earlier
  AND P/S < 1.5; top 50 by 12-1 momentum.
- **Tiny Titans:** P/S < 1 AND P/S > 0 AND trailing-20d dollar volume >
  $500,000/day; top 25 by 12-1 momentum. ($25–250M mktcap band DROPPED:
  S&P 600 members are ~$1B+; book's utility exclusion dropped: no PIT
  industry map.)

Selected picks are equal-weighted (1/N each). Between December
rebalances, positions ride (no monthly churn); between signals B rows
are forward-filled.

## 5. Portfolio construction

- Equal weight across picks; no leverage; weights sum to 1.
- No cash leg: when the screen yields no picks, the month carries no
  position (cash = zero weight).

## 6. Rebalance schedule and execution timing

- **Rebalance frequency:** annual, December month-ends only (book: yearly).
- **Execution:** signal at December close → trade at the **next open**
  (`_run_open` custom simulator), paying `gamma` = 2 bps half-turnover
  on turnover: overnight leg (close→open), trade at open, intraday leg
  (open→close). Positions are fractional-share drift-adjusted between
  rebalances (weights drift with price movement, renormalized).
- Result exposes `res.equity_net` (cost-adjusted), `res.daily_turnover`,
  `res.execution = "open"`.

## 7. Warmup

- No `min_history_months` set. Effective warmup: 12+ months of price
  history for 12-1 momentum plus TTM fundamentals availability;
  rebalance dates start at `months[12]` (13th month-end) and, for sp600,
  not before 2020-12-31 (panel starts 2019).

## 8. Panel contract

- **No `prepare_panel` override; NOT PIT_MANAGED/SELF_LOADING in name,
  but in practice self-loading:** `run()` ignores the runner's panel
  and loads its own OHLCV, fundamentals, and dividend-yield panels from
  the parquet/csv files. The runner's panel contract is effectively
  moot — `required_tickers()` returns `["SPY"]` solely to hand the
  runner a non-empty frame. (Sibling file `strategy_oshaughnessy_mlv.py`
  formalizes this pattern as `PIT_MANAGED_UNIVERSE = True`; this file
  predates that flag.)
- Data sources: parquet `sp500_ohlcv.parquet`, `sp600_ohlcv.parquet`,
  `fundamentals_ttm_pit.parquet`; csv `divyield_ttm.csv`; yahoo `SPY`
  (runner frame only).

## 9. Reference results (for validation, not for fitting)

**Our own results (total-return panel, Nov 2026; also in
`data/oshaughnessy_validation_20261012.csv`, written by `main()`):**
`os_cornerstone_value` 13.67%/0.78/−40.47% (2019-01-02 → 2026-10-09,
10 rebalances); `os_cornerstone_growth` 11.83%/0.60/−45.13%
(2020-01-02 → 2026-10-09, 10 rebalances); `os_tiny_titans`
30.00%/1.08/−24.00% (2021-01-04 → 2026-10-09, 6 rebalances).
Raw-panel figures were 10.75%/9.47%/29.52% — the total-return panel
added +2.92pp/+2.36pp/+0.48pp CAGR (dividends were excluded).

**Published targets (source figures, NOT ours):** Tiny Titans ~17.7%/yr
1927–2009 (4th ed; ~19% real 1951–2004 per Stockopedia); Cornerstone
Value 15.78%/yr 1952–2003 (Sharpe 0.65), 17.09% buyback-adjusted
(Sharpe 0.73). Our windows (2018+/2020+) and universes differ
enormously — expect direction, not levels, to rhyme.

**Survivorship caveat:** CAGRs are UPPER BOUNDS — delisted ever-members
missing from FMP history cannot be traded (measured on the sibling
stock-picker family, Oct 2026: momentum-only 24.26% on current
constituents → 13.74% on ever-members).

## 10. Known deviations / ambiguity flags

1. **Labeled deviations (documented in SOURCE):** PIT S&P 500/600 for
   "All Stocks"/"Large Stocks"; median-for-mean Market-Leader cutoffs;
   CFO/share proxy; dividend yield for shareholder yield; mktcap band
   dropped; 12-1 raw momentum for 52-week index-relative strength; no
   utility exclusion.
2. **Drawdown-anatomy attribution is inferred** (episode decomposition
   not yet run as of the Oct 12 validation) — do not present inferred
   attributions as observed.
3. `MODE_REGISTRY` here is `{mode: OShaughnessy class}` (filled after
   the class definition); mode params live in `MODE_PARAMS`. Builders
   should read params from `MODE_PARAMS`.
4. The `_row` helper for titans' liquidity: `month_end(volumes.rolling(20).mean(), "last")`
   — the 20-day window ends at (and is computed strictly before) T's
   close; no lookahead, but builders reimplementing should note the
   rolling mean is evaluated on the daily series then month-end snapped.
5. **Nov 2026 correction:** price panels switched to total-return OHLCV
   (`sp500_ohlcv_tr.parquet`, `sp600_ohlcv_tr.parquet`); the raw panels
   excluded dividends, understating these value screens by ~3-4pp/yr
   (see §3).

## 11. Pseudocode

```
INPUT: sp500/sp600 daily OHLCV panels (Close, Open, Volume), PIT TTM fundamentals, TTM div yield, PIT membership
for each December month-end T (T >= 13th month-end; sp600: T >= 2020-12-31):
    members = PIT members at T present in panel
    mktcap = shares(T) * close(T);  P/S = mktcap / rev_ttm(T)
    mom = close(T-1m)/close(T-12m) - 1
    cand = members with non-NaN mom and P/S
    value:   leaders = cand with mktcap>median & shares>median & cfo/share>median & sales>1.5*median
             picks = top 50 of leaders by div yield (yield > 0)
    growth:  qual = cand with ni_ttm(T) > ni_ttm(T-12m) and P/S < 1.5
             picks = top 50 of qual by mom
    titans:  qual = cand with 0 < P/S < 1 and 20d dollar volume > $500k
             picks = top 25 of qual by mom
    w = 1/len(picks) each (0 weight if empty)
# Execution: signal at T's close; position earns close_T -> open_{T+1},
# trade at open_{T+1} paying 2bps half-turnover; hold with drift to next December
```
