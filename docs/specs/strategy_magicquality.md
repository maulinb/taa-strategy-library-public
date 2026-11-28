# Implementation Spec — Magic Quality (QuanterLab 2026: Greenblatt's two ranks, tested apart)

**File:** `strategy_magicquality.py` (class `MagicQuality`)
**Source:** QuanterLab Research, Serhat Girgin (2026), "One Half of the Magic
Formula Beat the Whole Thing: Greenblatt's Two Ranks, Tested Apart"
(https://quanterlab.com/research/one-half-of-the-magic-formula-beat-the-whole-thing-greenblatt-s-two-ranks-tested).
**Replication status:** labeled reconstruction.
**Spec scope:** the `MagicQuality` class and its 3 registry modes
(`MODE_PARAMS` / `MODE_REGISTRY`). The file's `main()` validation driver is
out of scope except as the source of the reference figures in §10.

## 1. Modes

| Mode | `leg` | Selection rule at each December anchor |
|---|---|---|
| `magic_quality` | `quality` | Rank ROIC descending, top 30, equal weight (paper's winning arm) |
| `magic_cheap` | `cheapness` | Rank EBITDA/EV descending, top 30, equal weight (paper's losing arm) |
| `magic_combo` | `combo` | Average of cross-sectional z-scores of the two legs, rank descending, top 30, equal weight (paper's combination arm) |

Shared parameters: `TOP_N = 30`, `GAMMA_PAPER = 0.002`.

## 2. Universe (exact tickers and roles)

**Registry `tickers` dict:** `{}` (empty) for all three modes — the strategy
does not declare per-mode tickers. The universe is **point-in-time managed**:
at each December anchor `T`, members = `investable_universe.members_on("sp500", T)`
(sorted), intersected with names having price + fundamentals coverage
(`stock_pit.pit_members(closes_m, panels)`).

**Declared data sources** (`DATA_SOURCES`): no yahoo/fmp names; parquet
`sp500_ohlcv.parquet` (786 tickers); csv `fundamentals_pit_q.csv`
(point-in-time quarterly fundamentals).

**Class flags:** `PIT_MANAGED_UNIVERSE = True` (loads its own panel; the
runner's panel is ignored), `PRICE_TYPE = "absolute"`.

## 3. Data inputs and point-in-time timing

- **Prices:** `stock_pit.load_ohlcv()` → daily closes and opens from
  `sp500_ohlcv.parquet`. The engine's price panel is UNADJUSTED
  (`FMP historical-price-eod`): price-only returns — dividends are NOT
  credited, so measured CAGRs miss ~1.5–2pp/yr vs the paper's total-return
  figures (§10, §11).
- **Fundamentals:** `stock_pit.build_panels(stock_pit.full_panel_specs(),
  months=months)` on `fundamentals_pit_q.csv`. PIT discipline: only
  statement rows with `acceptedDate <= T` enter the panel at anchor `T`
  (`stock_pit.build_panels`); market cap = PIT `lvl_shares × close(T)` —
  no lookahead.
- **TTM construction:** TTM operating income and TTM EBITDA require 4
  consecutive valid quarters; availability date = max `acceptedDate` over
  the 4 input quarters.
- **Anchors:** December last-trading-day rows of the monthly index only
  (`months = trading_calendar.last_trading_days(closes.index)`;
  `anchors = [T for T in months if T.month == 12]`). The paper's anchors
  are year-end windows; exact anchor dates undisclosed — December
  month-end is the labeled choice. (FIX 2026-11-14, #16: `months` was
  `stock_pit.monthly_index()` — calendar month-ends.)
- **Signal computation runs on the strategy's own full panel** (loaded
  inside `run()`); nothing is trimmed before scoring.

## 4. Signal computation (per December anchor T)

Let `members` be the sorted PIT S&P 500 members with price + fundamentals
coverage at T.

**Step 1 — cross-sectional scores** (`_score`):

- Invested capital: `icap = lvl_equity + lvl_debt` (book equity + total
  debt — the standard alternate ROIC denominator; the paper's
  net-working-capital + net-PPE denominator is unavailable in the PIT
  cache, §11).
- Quality leg: `q = ttm_opinc / icap`, kept only where non-NaN **and**
  `icap > 0` (minimal sanity gate).
- Enterprise value: `ev = mcap + lvl_debt − lvl_cash`, with
  `mcap = lvl_shares × close(T)`.
- Cheapness leg: `c = ttm_ebitda / ev`, kept only where non-NaN **and**
  `ev > 0` (minimal sanity gate).
- No $1B size floor, no financials exclusion, no positive-earnings gate —
  the paper describes none; negative EBIT/EBITDA rank at the bottom
  naturally.

**Step 2 — selection:**

- `quality`: `q.dropna().sort_values(ascending=False, kind="mergesort")`,
  take top 30.
- `cheapness`: `c.dropna().sort_values(ascending=False, kind="mergesort")`,
  take top 30.
- `combo`: inner-join names valid on both legs, z-score each leg
  cross-sectionally (`(x − mean)/std`), average the two z-scores, sort
  descending (mergesort), take top 30. This is the paper's
  average-of-standardised-scores combination (not Greenblatt's rank-sum).

**Step 3 — weights:** `B.loc[T, picks] = 1.0 / len(picks)` — equal weight
over the selected names (30 if the full book is eligible; fewer if fewer
names pass the gates). All-zero December rows are dropped
(`B = B.loc[(B != 0).any(axis=1)]`): **only December anchors trade**.

**Ties:** deterministic — stable mergesort over ticker-sorted members.

## 5. Portfolio construction

- **Target weights** live on December month-end rows only (`B_m`).
- **Between Decembers the paper buy-and-holds; the engine replicates this:**
  `sp.execute_next_open(closes, opens, B_m, gamma)` — the signal at
  December month-end T trades at the **next open**; the old portfolio earns
  close_T → open_{T+1}; holdings then drift daily exactly like the paper's
  buy-and-hold vintages (the engine only trades on `B_m` rows).
- **Costs** are charged inside `execute_next_open` (§9).
- The returned `AlgoResult` carries `res.execution = "open"`,
  `res.equity_net` (costed equity), and `res.daily_turnover`.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Score ranking ties | Deterministic: stable mergesort over ticker-sorted members |
| Invested-capital gate | Strict `icap > 0`; `icap ≤ 0` or NaN excluded from the quality leg |
| EV gate | Strict `ev > 0`; `ev ≤ 0` or NaN excluded from the cheapness leg |
| Combo eligibility | Name must be valid on BOTH legs (inner join before z-scoring) |
| Fewer than 30 eligible | Equal-weight over however many pass (`1/len(picks)`) |
| Anchor with zero members | Skipped (no row emitted) |

## 7. Warmup, validity, start of track record, and panel contract

- **Warmup:** TTM legs need 4 consecutive valid quarters; the first
  December anchor with full PIT coverage is December 2016 in the
  reference data (PIT price panel starts 2015) — measured window
  Jan 2016 → Oct 2026.
- **`min_history_months = 14`** (class-level; the binding constraint is
  the December-anchor + TTM availability above).
- **Panel contract:** `PIT_MANAGED_UNIVERSE = True`. The strategy does
  **not** override `Algo.prepare_panel`; the default hook returns the
  runner panel untrimmed for `PIT_MANAGED_UNIVERSE` classes — and the
  strategy ignores the runner panel entirely anyway: `run(S=None)` loads
  its own price and fundamentals panels via `stock_pit`. The runner must
  not assume the runner-panel columns have any relation to this
  strategy's holdings. (Self-loading contract.)

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** annual. One full reselection per year at the
  December month-end; holdings drift (buy-and-hold) between Decembers.
- **Signal → execution:** December month-end signal T trades at the
  **next open** (`execute_next_open`); the signal does not earn the
  close_T → open_{T+1} move on the new book — no lookahead.
- **Turnover:** one full reselection per year by construction; measured
  0.4×/yr (quality) and 0.6×/yr (cheap/combo) in the Oct 11 validation.

## 9. Costs

- `gamma = 0.002` × half-turnover charged at each trade (entry and each
  annual reselection), inside `execute_next_open`. Calibration:
  20bps × half-turnover ≈ 1.0 at full reselection ≈ the paper's 10bps
  one-way per $1 traded (paper: 10bps per dollar traded one-way at entry
  and each reselection). Matches by construction.
- Reference figures in §10 are NET of this cost model (via
  `res.equity_net`), but GROSS of dividends (price-only panel).

## 10. Reference results (for validation, not for fitting)

Measured 2026-10-11, PIT S&P 500, Jan 2016 → Oct 2026, annual December
rebalance, next-open execution, 10bps-equivalent cost, PRICE-ONLY returns
(`data/magicquality_validation_20261011.csv`). Note: figures predate the
Oct-13 T+1 execution standardization, but this strategy already used
next-open execution, so likely unaffected — re-run to confirm before
quoting as runner figures:

| Mode | CAGR | Sharpe | MaxDD | Turnover/yr |
|---|---|---|---|---|
| `magic_quality` | 13.64% | 0.80 | −35.77% | 0.4× |
| `magic_cheap` | 6.68% | 0.39 | −56.78% | 0.6× |
| `magic_combo` | 10.67% | 0.62 | −36.89% | 0.6× |

**FIX 2026-11-14 (#16, MONTHEND):** December anchors moved from calendar month-ends to
last trading days (see §3). Runner trial on the frozen Nov 10, 2026 snapshot:
`magic_quality` 13.82% → 13.62% / 0.76 → 0.75 / −35.50% MaxDD; `magic_cheap` 8.06% →
8.13% / 0.32 → 0.33 / −57.44%; `magic_combo` 11.35% → 11.29% / 0.57 → 0.56 / −37.33%
(2016-01-04 → 2026-10-09). The Oct-11 standalone figures above are pre-fix; re-measure
at the next validation run.

The paper's core claim REPLICATES directionally on a disjoint window:
quality > combo > cheap on CAGR, Sharpe and MaxDD alike. Paper's
published (2006–2025, total return): quality +818.9% total / 11.73%/yr /
Sharpe 0.65 / −52.9% MaxDD; combo +520.1% / 9.55% / 0.52 / −64.0%; cheap
+389.8% / 8.27% / 0.43 / −66.1%; equal-weight benchmark +515.1% / 9.51% /
0.54 / −60.7%.

**Caveats:** our MaxDDs are shallower (no GFC in our window) and our CAGRs
are price-only (missing ~1.5–2pp/yr of dividend yield) — the ORDERING is
the finding. **Survivorship/data-coverage warning:** membership is
point-in-time but the PIT fundamentals file misses many delisted
ever-members; the backtest can only trade names with price +
fundamentals coverage, so measured CAGRs are UPPER BOUNDS.

## 11. Known deviations from the paper

1. **ROIC denominator:** paper's ROC = EBIT/(net working capital + net
   PPE); our PIT cache has no net-PPE field → proxied by book equity +
   total debt (standard alternate ROIC denominator). Direction of bias
   unknown, likely small.
2. **Anchors:** paper's exact year-end anchor dates undisclosed; we use
   December month-end, next-open execution.
3. **Total vs price return:** paper measures total return (dividends
   credited on ex-date, held as cash); our panel is unadjusted
   FMP closes — CAGRs miss ~1.5–2pp/yr and are not directly comparable.
4. **Window:** paper 2006–2025; ours 2016–2026 (PIT price panel starts
   2015) — a large-cap growth decade, hostile to the cheapness leg and
   friendly to quality.
5. **Costs:** paper 10bps one-way per $ traded; ours gamma=0.002 ×
   half-turnover — calibrated to match (§9).
6. **Gates:** minimal sanity gates only (EV > 0, invested capital > 0);
   no size floor / financials exclusion / positive-earnings gate.

## 12. Pseudocode

```
INPUT: PIT S&P 500 membership (investable_universe), sp500_ohlcv.parquet,
       fundamentals_pit_q.csv  (all loaded inside run(); runner panel unused)
months = monthly index of the OHLCV panel
panels = PIT quarterly panels built with acceptedDate <= T discipline
closes_m = month-end closes
B_m = zeros(months x tickers)
for each December month-end T in months:
    members = sorted PIT S&P 500 members at T with price+fundamentals coverage
    if none: continue
    mcap = lvl_shares(T) * close(T);  ev = mcap + lvl_debt - lvl_cash
    icap = lvl_equity + lvl_debt
    q = ttm_opinc / icap   where icap > 0        # quality leg
    c = ttm_ebitda / ev    where ev > 0          # cheapness leg
    if leg == quality:   s = q sorted desc (mergesort)
    if leg == cheapness: s = c sorted desc (mergesort)
    if leg == combo:     s = mean(zscore(q), zscore(c)) over names valid on both, sorted desc
    picks = top 30 of s
    B_m[T, picks] = 1 / len(picks)
B_m = B_m with all-zero rows dropped          # December rows only
equity, turnover = execute_next_open(closes, opens, B_m, gamma=0.002)
    # signal at Dec close T; old book earns close_T -> open_{T+1};
    # trade at open_{T+1} paying gamma * half-turnover; drift between Decembers
```

**Maintenance note for AI agents:** modifying logic/thresholds/universe/
rebalance/data MUST update the matching docstring sections in
`strategy_magicquality.py`; stale docs are worse than no docs — mark
"needs review" over wrong.
