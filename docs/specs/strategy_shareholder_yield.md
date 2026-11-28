# Implementation Spec — Faber Shareholder Yield (buyback + debt-paydown)

**File:** `strategy_shareholder_yield.py` (class `ShareholderYield`)
**Source:** Faber, M.T. (2007/2013), "Shareholder Yield: A Better Approach to
Dividend Investing" (Wiley).
**Replication status:** labeled reconstruction (book formula is public; the
missing dividend leg, monthly cadence and PIT adaptations are OUR SPEC).
**Spec scope:** both registry modes (`sy_30`, `sy_trend`).

## 1. Modes

| Mode | Rule | Parameters |
|---|---|---|
| `sy_30` | Top-30 S&P 500 by shareholder yield (buyback + debt-paydown), equal-weight | trend=False, top_n=30 |
| `sy_trend` | Same sort, additionally requiring close(T) > 200-day MA (Faber's trend variant) | trend=True, top_n=30 |

Registry `tickers` dicts carry two roles (wired 2026-11-17; previously
EMPTY `{}`): `universe` = `"sp500"` — the PIT S&P 500 membership set
loaded from `data/investable_universe.py`, queried via
`members_on(self.tickers["universe"], ...)` — and `reference` = `"SPY"`.
The stock universe itself is point-in-time membership, not a fixed
ticker list. `required_tickers()` returns `[self.tickers["reference"]]`
only (to give the runner a non-empty panel so its ticker scan doesn't
misfire; the strategy self-loads).

## 2. Universe (exact tickers and roles)

- **Universe:** point-in-time S&P 500 members: `members_on("sp500", tstr)`
  filtered through `sp.pit_members(members, closes_m, panels)` (drops names
  without price/fundamental coverage at T). Columns = individual stock
  tickers from `data/sp500_ohlcv.parquet` (via `stock_pit.load_ohlcv()`).
- **No fixed roles:** there are no cash/bond legs — the book is 100%
  invested in the top-30 picks every live month (equal-weight 1/N; N=30
  normally, fewer if fewer names are eligible — `1.0/len(picks)`).
- **SURVIVORSHIP CAVEAT (docstring, Oct 11 2026):** membership is PIT, but
  the price panel covers only 672 of 1177 ever-members. **Treat all CAGRs
  below as UPPER BOUNDS** (see `strategy_piotroski.py` for the measured
  impact on the sibling stock-picker family).

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes + opens from `sp.load_ohlcv()`
  (`data/sp500_ohlcv.parquet`); `closes_m` = month-end closes
  (`resample("ME").last()`).
- **Fundamentals:** PIT quarterly statement panels from
  `sp.build_panels(sp.full_panel_specs(), months=months)`:
  - `lvl_shares` / `lag4_shares`: share count, latest known quarter (level)
    and the value 4 fiscal quarters earlier.
  - `lvl_debt` / `lag4_debt`: total debt, same structure.
  - PIT discipline: only statement rows with `acceptedDate <= T` are used
    (stock_pit 'lvl'/'lag4' panels) — no lookahead.
- **Yield components (YoY, quarter-vs-quarter-4 on PIT levels):**
  - net buyback yield = `1 − sh_T / sh_{T−4q}` = `1.0 − sh/sh4`
    (positive when the share count shrinks — rewards "cannibals").
  - net debt-paydown yield = `(debt_{T−4q} − debt_T) / mcap_T`,
    where `mcap = sp.mcap_panel(lvl_shares, closes_m)` = PIT shares × close(T).
  - shareholder yield = buyback yield + debt-paydown yield.
  - **DIVIDEND YIELD OMITTED** — no stock-level dividend history exists in
    the repo's PIT data (carry_divyields.csv is ETF-level only). This is a
    2-component shareholder yield; Faber's published numbers include
    dividends (documented deviation).
- **Eligibility:** a name needs BOTH components valid to be ranked
  (`sy = buyback + paydown` → NaN if either is NaN, then `dropna()`),
  plus `sh4 > 0`, `mcap` notna and `> 0`.
- **Trend filter (`sy_trend`):** `close(T) > 200-day MA` of daily closes
  (`closes.rolling(200, min_periods=200).mean()` resampled to month-end);
  names failing it (or with NaN MA) are ineligible that month.

## 4. Signal computation (per month-end T)

The loop runs over `months[4:]` (the first 4 months of the monthly index are
skipped — the lag-4 panels need history):

1. `members` = PIT S&P 500 members at T with price + fundamental coverage.
2. `y` = shareholder yield at T for members, dropna; apply the
   sh4>0 / mcap>0 filters.
3. (`sy_trend` only) keep names with `close(T) > MA200(T)` and MA notna.
4. Record `self._coverage[T] = (len(members), len(y))` (diagnostic).
5. If `len(y) == 0` → zero row that month (stays in B as zeros; the
   execution loop handles it).
6. Sort by `["sy", "by"]` descending (ties broken by higher buyback yield),
   take the top `top_n`=30 (or fewer if fewer eligible).
7. `B.loc[T, picks] = 1.0 / len(picks)`.

Deviations from Faber: YoY measured quarter-vs-quarter-4 (paper: annual
changes); monthly rebalance (book: lower frequency); PIT S&P 500 universe
(book: broad US).

## 5. Portfolio construction

`run()`:
- `closes, opens = sp.load_ohlcv()`; `months = sp.monthly_index()`;
  `panels = sp.build_panels(...)`; `B_m = self._monthly_weights(...)`.
- `eq, to = sp.execute_next_open(closes, opens, B_m, self.gamma)` —
  month-end signals execute at the NEXT OPEN (Convention A), gamma =
  `stock_pit.GAMMA = 0.0002` (2 bps half-turnover).
- Returns `AlgoResult(X_d, B_d)` with `res.execution = "open"`,
  `res.equity_net = eq`, `res.daily_turnover = to`.
- **Runner accounting (fill-aware X, fixed 2026-11-14, #177 pattern):**
  `X_d` encodes the EXACT honest daily return on every day (not
  close-to-close), so the runner's `(B.shift(1)*(X-1))` reproduces
  `res.equity_net` to machine precision (verified: max |daily-return
  diff| 1.4e-17, terminal-wealth ratio 1.0000, `n_cash_mismatch_days = 0`
  on both modes).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule (code) |
|---|---|
| Rank ties | Higher shareholder yield first; ties broken by higher buyback yield (`sort_values(["sy","by"], ascending=[False,False])`) |
| Fewer than 30 eligible | Hold all eligible, equal-weight 1/N (N < 30) |
| Zero eligible | Zero-weight row (100% implicit cash that month via execution loop) |
| Trend filter | Strict `close > MA200`; NaN MA → ineligible |

## 7. Warmup, validity, and start of track record

- Constructor: `min_history_months=14`.
- Effective coverage starts **2016**: YoY needs 4 quarters of PIT statement
  history; the trend mode additionally needs 200 trading days of prices.
  (The monthly loop also skips the first 4 months of the panel's monthly index.)

## 8. Rebalance schedule and execution timing

- **Monthly rebalance** at month-end closes; **next-open execution** via
  `stock_pit.execute_next_open`; 2 bps half-turnover cost (`GAMMA`).
- Turnover (measured Oct 11 2026): sy_30 ~2.2x/yr, sy_trend ~4.1x/yr.
- Re-measured 2026-11-14 (data through 2026-10-09, honest engine):
  sy_30 **9.42% CAGR / 0.50 Sharpe / −45.58% MaxDD**, sy_trend **10.47% /
  0.61 / −38.41%**; the runner path now reproduces these exactly
  (fill-aware X fix, §5) — before the fix the runner read 9.61% /
  −46.09% and 10.88% / −38.77%.

## 9. Panel contract

- `PIT_MANAGED_UNIVERSE = True` — the strategy loads its own panel; the
  runner supplies only a minimal frame.
- The strategy does NOT override `Algo.prepare_panel`. `run()` ignores any
  runner-supplied panel entirely (self-loads OHLC + PIT fundamentals via
  `stock_pit`). The runner's default trim-to-common-valid-period contract is
  **moot**.

## 10. Reference results (for validation, not for fitting)

Measured 2026-10-11, PIT S&P 500, 2016 → Oct 2026, monthly rebalance,
next-open, 2 bps:

| Mode | CAGR | Sharpe | MaxDD | Turnover/yr |
|---|---|---|---|---|
| `sy_30` | 9.42% | 0.50 | −45.58% | 2.2x |
| `sy_trend` | 10.47% | 0.61 | −38.41% | 4.1x |

Consistent with Faber's ordering (trend variant wins and clips the left
tail: −38.4% vs −45.6% MaxDD), but below his published ~15%/16.8% — the
missing dividend leg, the 2016–2026 growth regime, and the large-cap
universe all contribute. **CAGRs are UPPER BOUNDS (survivorship caveat).**

Book figures for context (not validation targets for this build):
~15%/yr since 1982 vs ~11% S&P 500; 16.8%/yr with the trend filter; Validea
live model (10 stocks, quarterly): 20.0% annualized 2009 → Sep 2026;
SYLD (live fund) 10-yr 13.2% vs 10.3% peer average.

## 11. Known deviations and ambiguity flags

1. **Dividend leg omitted** (documented) — 2-component shareholder yield.
2. **Survivorship:** price panel covers 672/1177 ever-members; CAGRs are
   upper bounds. Do not quote as clean PIT numbers.
3. YoY = quarter-vs-quarter-4 on PIT levels (paper: annual); monthly
   rebalance (book: lower frequency); PIT S&P 500 (book: broad US).
4. Drawdown episode attribution is inferred (MaxDD depths observed;
   "expect the worst episode around COVID Mar 2020 / 2022") — flagged
   "needs review" in the docstring.

## 12. Pseudocode

```
INPUT: PIT S&P 500 membership; daily OHLC (sp500_ohlcv.parquet);
       PIT quarterly shares & debt panels (acceptedDate <= T)
mcap(T)      = PIT shares(T) * close(T)
buyback_y(T) = 1 - shares(T)/shares(T-4q)
paydown_y(T) = (debt(T-4q) - debt(T)) / mcap(T)
sy(T)        = buyback_y + paydown_y
for each month-end T (from 5th month of index):
    members = PIT S&P 500 members with price+fundamental coverage at T
    y = sy(T) for members, dropna; require sh4>0, mcap>0
    if sy_trend: keep only close(T) > MA200(T)
    picks = top-30 by (sy desc, buyback_y desc)
    B(T)[picks] = 1/len(picks)     (fewer if fewer eligible; 0-row if none)
execute next-open with 2bps half-turnover (stock_pit.execute_next_open)
```
