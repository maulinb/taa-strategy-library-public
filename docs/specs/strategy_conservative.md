# Implementation Spec — Conservative Formula (van Vliet & Blitz)

**File:** `strategy_conservative.py` (class `ConservativeFormula`)
**Source:** van Vliet, P. & Blitz, D. (2018), "The Conservative Formula:
Quantitative Investing Made Easy", *Journal of Portfolio Management*
(100-stock spec); Schwartz, M. & Hanauer, M. (Dec 2024), "Formula
Investing" (40-stock DIY spec).
**Replication status:** labeled reconstruction (rank definitions are the
papers'; universe/weighting/cost choices are the library's — see §12).
**Spec scope:** both registry modes, `conservative40` and
`conservative100`.

## 1. Modes

| Mode | `top_n` | Source spec |
|---|---|---|
| `conservative40` | 40 | Schwartz & Hanauer (2024) DIY: 40-stock long-only (weighting simplified to equal weight — §12) |
| `conservative100` | 100 | van Vliet & Blitz (2018) original: 100-stock |

Both modes share identical universe, legs, ranking, anchors, and
execution; they differ only in `top_n`. Weights are always equal among
picks (1/N).

## 2. Universe (exact tickers and roles)

**Dynamic PIT universe:** point-in-time S&P 500 members at each anchor
(`members_on("sp500", tstr)` from `data/investable_universe.py`,
filtered through `stock_pit.pit_members` against available closes and
fundamental panels). The ticker set changes every quarter; it is NOT a
fixed list.

**Declared runner ticker:** `SPY` only (`required_tickers()` returns
`["SPY"]`) — the runner frame is a placeholder. The strategy
**self-loads its entire panel** (see §3) and ignores the runner's
price panel `S` (`run(S=None, ...)` never touches `S`).

**Panels (all self-loaded):**
- `data/sp500_ohlcv.parquet` — daily closes + opens, 786 tickers,
  from 2015-01-02 (`stock_pit.load_ohlcv()`).
- PIT fundamental panels via `stock_pit.build_panels(...)` on the
  strategy's monthly index: `lvl_shares`, `lag4_shares` (diluted
  shares outstanding, point-in-time; `acceptedDate <= T`).
- `data/divyield_ttm.csv` — trailing-12m cash-dividend yield panel
  (dividends / month-end close), via `ensure_cache`.

## 3. Data inputs and point-in-time timing

- **Closes/opens:** `sp500_ohlcv.parquet` (2015-01-02 → present).
- **Monthly index:** `trading_calendar.last_trading_days(closes.index)` =
  last trading days from 2015-01-31. (FIX 2026-11-14, #17: was
  `stock_pit.monthly_index()` — calendar month-ends.)
- **Fundamentals:** strictly PIT — share counts from filings with
  `acceptedDate <= T`; dividend yields from cash-dividend history
  (cash events, never revised).
- **Anchors:** only Mar/Jun/Sep/Dec month-ends. `B_m` contains anchor
  rows only; the engine drifts holdings daily between anchors
  (buy-and-hold vintages).
- **Costs:** `gamma = 0.0002` (2bps half-turnover) applied by the
  execution engine on every trade.

## 4. Signal computation (per anchor T ∈ {Mar, Jun, Sep, Dec} month-ends)

For the PIT member set M(T) at anchor T, with
`closes_m` = month-end closes, `vol_m` = month-end 36m-vol panel,
`divy` = dividend-yield panel, `shares`/`lag4` = PIT share panels:

**Leg 1 — vol36 (lower better):**
`vol36_i = std(daily simple returns of i over trailing 756 trading
days)`, computed with `min_periods=756` (a full 3 years required; no
partial windows). Ranked on `−vol36` (negated so "higher = better").

**Leg 2 — mom12_1 (higher better):**
`mom12_1_i = closes_m[T−1mo]_i / closes_m[T−12mo]_i − 1`
(the 11-month return ending one month before formation). The anchor is
skipped unless `T − 12mo` exists in `closes_m`.

**Leg 3 — npy, net payout yield (higher better):**
`npy_i = divy[T]_i + (lag4_shares[T]_i − lvl_shares[T]_i) /
lag4_shares[T]_i`
(TTM dividend yield + net buyback %; positive buyback = shares
shrank). Missing dividend yields are filled with 0.0
(`divy.reindex(months).fillna(0.0)`).

**Eligibility:** members missing ANY leg are dropped that quarter
(`legs.dropna()`).

**Rank-sum:** per-leg rank with `rank(axis=0, ascending=False,
method="first")` — rank 1 = best (highest leg value), ties broken by
row order (which is the alphabetically sorted member list —
deterministic). Total = sum of the three ranks; sort ascending with
stable mergesort (ties keep member order); **picks = top `top_n`**.

## 5. Portfolio construction (per anchor T)

- Each pick gets `w = 1 / len(picks)`; non-picks get 0.
  (`len(picks)` = `top_n` whenever ≥ `top_n` members are eligible;
  if fewer are eligible, all eligible names share equally.)
- `B_m` holds anchor rows only (non-anchor months absent).
- Daily weights: `B_d = B_m.reindex(closes.index, method="ffill")`
  — buy-and-hold drift between anchors (positions are NOT rebalanced
  to equal weight intra-quarter; the engine's `b_hat` drift handles
  this).
- The authoritative track record is `res.equity_net` from the
  next-open engine (§9), not a `B×X` reconstruction.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Per-leg rank ties | `method="first"` on the alphabetically sorted member list — deterministic, lowest ticker first |
| Rank-sum ties | Stable mergesort keeps member-list order |
| Member missing any leg | Ineligible that quarter (dropped, not zero-filled) |
| Anchor with no eligible members | Skipped (no row in `B_m`) |
| Fewer eligible than `top_n` | All eligible held, equal-weighted |

## 7. Gates/filters

None — there is no market-regime gate, no volatility filter, and no
cash leg. The portfolio is always fully invested in the latest
quarter's picks (buy-and-hold between anchors).

## 8. Warmup, validity, and start of track record

- **Warmup is panel-relative and binding:** `vol36` needs 756 trading
  days ending at the anchor's month-end. With closes from 2015-01-02,
  the first valid vol panel is ~Jan 2018; the first quarterly anchor
  with all three legs valid is **Mar 2018**.
- Anchors before Mar 2018 are skipped (no `vol_m` row → member fails
  the `dropna` eligibility).
- The execution engine trims the leading pre-signal period: the
  reported track record starts on the first traded day — 2018-04-02
  (first trading day after the Mar-2018 anchor; Mar 30, 2018 was Good
  Friday).
- **Panel contract (Oct 18, 2026): SELF-LOADING — the runner panel is
  not consumed.** `run()` ignores its `S` argument entirely and builds
  everything from `sp500_ohlcv.parquet` + PIT fundamentals +
  `divyield_ttm.csv`. The runner's pre-trim cannot affect this
  strategy (it is in the pre-trim analysis's exempt bucket:
  `PIT_MANAGED_UNIVERSE = True`). `required_tickers()` returns
  `["SPY"]` only to give the runner a non-empty frame. **No code
  follow-up needed.**

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** quarterly, at Mar/Jun/Sep/Dec month-ends.
  One reselection per quarter (turnover ~1.8×/yr for 40-stock,
  ~1.3×/yr for 100-stock, per the Oct 11, 2026 validation).
- **Execution:** `stock_pit.execute_next_open(closes, opens, B_m,
  gamma=0.0002)` — **next-open**: the signal at month-end T's close
  trades at the next trading day's open; the old portfolio earns
  close_T → open_{T+1}, the trade pays `gamma × half-turnover`, and
  the new portfolio earns open → close daily thereafter.
- `res.execution = "open"`; `res.equity_net` / `res.daily_turnover`
  are the net-of-cost track record and turnover series.

## 10. Worked example

At the Mar-2024 anchor (hypothetical leg values for three members):

| Member | vol36 | mom12_1 | npy |
|---|---|---|---|
| TRV | 0.18 | +0.22 | 0.061 |
| BNY | 0.24 | +0.31 | 0.048 |
| XOM | 0.29 | +0.12 | 0.074 |

Ranks (1 = best): vol: TRV 1, BNY 2, XOM 3; mom: BNY 1, TRV 2, XOM 3;
npy: XOM 1, TRV 2, BNY 3. Totals: TRV 5, BNY 6, XOM 7 → TRV ranks
first. In `conservative40`, the 40 lowest totals each get 2.5%,
effective at the next trading day's open (2024-04-01), held with
buy-and-hold drift until the Jun-2024 anchor.

## 11. Reference results (for validation, not for fitting)

Nov 14, 2026 runner trial (frozen Nov 10 snapshot, post-fix #17;
`data/final_summary_report.strategy_conservative.csv`):

- `conservative40`: **8.97% CAGR / 0.52 Sharpe / −39.99% MaxDD**
  (2018-04-02 → 2026-10-09)
- `conservative100`: **9.48% CAGR / 0.55 Sharpe / −40.11% MaxDD**
  (2018-04-02 → 2026-10-09)

Pre-fix (Oct 17, 2026 full-library run): 8.83% / 0.510 / −39.99% (40) and 9.46% / 0.545 /
−40.11% (100).

Runner after the Nov 14 #100 fill-aware-X fix (Nov 11 data vintage;
verified to reproduce the honest next-open equity_net to machine
precision; the MaxDDs match the Oct-11 standalone figures exactly):

- `conservative40`: **8.59% CAGR / 0.50 Sharpe / −39.83% MaxDD**
- `conservative100`: **9.13% CAGR / 0.53 Sharpe / −39.87% MaxDD**

The old close-to-close X overstated both modes by ~0.4pp (the #17
trial figures above are superseded).

(End date 2026-10-09 = staleness of the `sp500_ohlcv.parquet` cache at
run time, not a strategy choice. Standalone Oct 11, 2026 validation:
40 → 8.55%/0.56/−39.83%, 100 → 9.08%/0.59/−39.87%, Mar 2018 → Oct
2026, next-open, 2bps — see `data/conservative_validation_20261011.csv`.
CAGRs are price-only, UPPER BOUNDS per the coverage caveat, §12.)

## 12. Known deviations from the papers / data caveats

1. **Universe:** PIT S&P 500 (large-cap, ~500 names) vs the papers'
   broad US universe ex microcaps. Ranks are computed within large
   caps only.
2. **Weighting:** equal weight in both modes; the 2024 DIY spec is
   value-weighted capped at the 80th NYSE percentile (library keeps
   its equal-weight convention for stock screens).
3. **Price-only returns:** dividends are missing from the return
   computation (~1.5–2pp/yr); reported CAGRs are UPPER BOUNDS.
4. **Survivorship/coverage warning (Oct 11, 2026):** membership is
   PIT, but the price panel (786 tickers) and the PIT fundamentals
   file miss many delisted ever-members — the backtest can only trade
   names with price + fundamental coverage.
5. **Costs:** the 2024 paper's DIY section states no cost assumption;
   the library applies gamma=0.0002 (2bps half-turnover).
6. **Window:** Mar-2018 start (36m-vol warmup on the 2015+ panel) vs
   the papers' 1963+/2000+ windows.

## 13. Pseudocode

```
INPUT: (self-loaded) closes+opens from data/sp500_ohlcv.parquet (2015-01-02+)
months = last trading days from 2015-01-31 (trading_calendar.last_trading_days)
panels = PIT fundamental panels (lvl_shares, lag4_shares; acceptedDate <= T)
closes_m = month-end closes
vol_m   = rolling-756d std of daily returns (min_periods=756) → month-end, reindexed to months
divy    = data/divyield_ttm.csv reindexed to months, NaN → 0.0
buyback = (lag4_shares - lvl_shares) / lag4_shares        # PIT, + = net buyback
B_m = empty
for each anchor T in months with T.month in {3,6,9,12}:
    if (T - 12mo) not in closes_m.index:  continue
    members = sorted PIT S&P 500 members at T with available data
    v   = -vol_m[T, members]                              # lower vol → higher rank
    m   = closes_m[T-1mo, members] / closes_m[T-12mo, members] - 1
    npy = divy[T, members] + buyback[T, members]
    legs = DataFrame({vol: v, mom: m, npy: npy}).dropna() # missing any leg → ineligible
    if legs empty:  continue
    ranks = legs.rank(axis=0, ascending=False, method="first")  # 1 = best; ties by member order
    picks = ranks.sum(axis=1).sort_values(kind="mergesort").head(top_n)
    B_m[T, picks] = 1.0 / len(picks)
B_m = B_m[(B_m != 0).any(axis=1)]                          # keep anchors with picks only
eq, turnover = execute_next_open(closes, opens, B_m, gamma=0.0002)
    # signal at T's close → trade at next trading day's open (old earns close→open,
    # new earns open→close); turnover cost gamma × half-turnover; buy-and-hold drift
    # between anchors; leading pre-signal period trimmed
res.equity_net = eq   # authoritative net-of-cost track record (starts 2018-04-02)
```
