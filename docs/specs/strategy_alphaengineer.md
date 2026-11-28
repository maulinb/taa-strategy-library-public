# Algorithm Strat: Alpha Engineer Multifactor — The Alpha Engineer (2026)

Source: The Alpha Engineer (with Toby of The Intellectual Edge),
"Multifactor Investing: 5 Factors Combined Over 15 Years" (Part 2),
2026-10-18.
https://thealphaengineer.substack.com/p/multifactor-investing
Build: `strategy_alphaengineer.py` (root). PROMOTED 2026-10-18 with the
two Part-2 models only: `ae_vm` (value+momentum) and `ae_vmq`
(value+momentum+quality). The post's 5-factor version (adding growth
and size) is NOT built — the exact Part-1 definitions of growth and
size were not retrievable in this sweep.
Status: web post with full test setup and bucket-ladder results, but
no academic paper; implemented as a labeled rule replication from
Part 2 plus the captured source record. The post's test universe
(Russell 3000) is NOT the implemented universe (large-cap PIT panel)
— see assumption A8.
Literature: `docs/literature/web/alpha-engineer/` (`source.md` with
the post's claims, `paper-page.md`, `paper-page.pdf`; captured
2026-10-18). No academic PDF exists for this source. The
pre-promotion build is
`research/sandbox/sandbox_strategy_alphaengineer.py`.
Verdict: MIXED (validation below). The docstring's own promotion
recommendation was WEAK ("unless the 5-factor version is built and
re-validated") — but the strategy was promoted 2026-10-18 anyway;
see the docstring-staleness notes in Maintenance.

The bet, in one sentence: no single factor beats the index, but
averaging percentile ranks across factors — rather than screening on
any one of them — lets a strong score on one factor compensate for a
weaker one, so a stock reaches the top bucket only by scoring well
on several fronts at once; value and momentum cancel each other's
characteristic mistakes, and quality separates cheap-good from
cheap-bad.

## Universe

No fixed ticker list. The universe is membership-driven and
point-in-time: the union of S&P 500, Nasdaq 100, and Dow 30 members
as of each selection date, from the repo membership files
`data/membership/{sp500,nasdaq100,dow30}.csv` (columns `ticker`,
`date_added`, `date_removed`, `source` — the files carry all four
columns, but `_load_membership` reads only the first three; the
`source` column is present in the files and never used). A ticker is a member at date
t iff `date_added <= t` AND (`date_removed` is null OR
`date_removed > t`). Membership in ANY of the three indexes counts.
The docstring puts the working universe at ~1,000 names.

Price panels (self-loaded, not the runner panel):
`data/{sp500,nasdaq100,dow30}_ohlcv.parquet` — daily OHLCV with
MultiIndex columns (field, ticker); only `Close` and `Volume` are
used. The three panels are concatenated column-wise and duplicate
tickers across indexes are dropped keeping the FIRST panel's series
(S&P 500 > Nasdaq 100 > Dow 30). Zero closes are replaced with NaN.
Weekend rows are dropped in `_load_prices` only
(`dayofweek < 5`); `_load_volumes` applies no weekday filter. (The
panels carry no weekend rows — verified 0 weekend rows in all three,
2015-01-02 → 2026-10-09 — so the filter is defensive and the two
loaders align.) The S&P 500 panel
verified 2015-01-02 → 2026-10-09. The portfolio is long-only in
single stocks; there is no cash sleeve by design, no leverage, and no
benchmark holding — but a skipped selection date leaves all weights
at zero, i.e. the book sits in cash (flat equity) until the next
successful date (see Signal computation step 7 and Portfolio
construction).

Screens applied at every selection date, in order:

1. PIT membership (above).
2. Price: selection-date close strictly greater than $3.00
   (`PRICE_MIN = 3.0`).
3. Liquidity: 90-trading-day average daily dollar volume >= $100,000
   (`ADV_MIN = 100_000`). Dollar volume is approximated as
   close x volume, averaged with a NaN-tolerant mean over rows
   j−89..j (90 trading days ending on the selection date). A name
   whose dollar volume is all-NaN over the window gets ADV = −1 and
   fails the screen.
4. PIT fundamentals available (see Data inputs): the name must appear
   in the point-in-time TTM table as of the selection date.

Each screen has a 50-name floor (see Signal computation): if fewer
than 50 names survive any stage, the whole selection date is skipped
and the book goes to CASH (all-zero weights forward-filled — see the
mechanism in Portfolio construction), not hold. The fundamentals
floor is checked as `len(use) < 50`, where `use` is the liquid names
present in the PIT table — i.e. AFTER the liquidity screen, not on
all PIT members (finding 9 ordering).

## Data inputs

- Prices/volumes: the three repo OHLCV parquet panels above
  (Yahoo OHLCV cached in the repo). The strategy declares
  `DATA_SOURCES` with empty `yahoo` / `fmp` / `fred` lists — it makes
  NO live API calls at runtime; everything is read from repo files.
- Membership: the three CSVs above.
- Fundamentals: `data/fundamentals_pit_q.csv` (PIT quarterly
  statements; columns `symbol, stmt, date, acceptedDate, fiscalYear,
  period, revenue, grossProfit, operatingIncome, ebitda, netIncome,
  epsDiluted, weightedAverageShsOutDil, totalStockholdersEquity,
  totalAssets, totalCurrentAssets, totalCurrentLiabilities,
  totalDebt, cashAndCashEquivalents, operatingCashFlow,
  capitalExpenditure`). One row per statement type per quarter.
  Point-in-time is enforced by `acceptedDate`: only rows with
  `acceptedDate <= t` are visible at selection date t (ASSUMPTION
  A3). TTM values are the sum of the last 4 income-statement rows
  per symbol by statement `date`, with NO minimum-quarter
  requirement — `_pit_ttm` uses `groupby.tail(4)`, so a symbol with
  only 1–3 PIT income-statement rows gets a TTM that is the sum of
  whatever rows exist. Balance-sheet items
  (`totalAssets`, `totalDebt`, `cashAndCashEquivalents`) are the
  latest PIT quarter's values; shares outstanding
  (`weightedAverageShsOutDil`, diluted) are taken from the latest
  PIT income-statement row — likewise with no minimum.
- Costs: none anywhere in the code. The source leaves costs out "for
  now"; the replication does the same.

## Signal computation

All signals are computed at selection-date closes. Everything below
is strictly non-anticipative: the weights decided at selection date d
use only prices through d and fundamentals with `acceptedDate <= d`,
and apply from the NEXT trading day (see Rebalance schedule).

1. **Selection dates.** Let `idx` be the weekday-filtered daily
   price index (starting 2015-01-02) and `j` the positional index
   of a selection date. The first selection date is
   `idx[MOM_LOOKBACK + MOM_SKIP + 5]` = `idx[278]`
   (252 + 21 + 5). Subsequent dates step 28 calendar days from the
   last SNAPPED date (`t = tc + 28 days`), each snapped back to the
   last trading day on or before the nominal date
   (`tc = idx[idx <= t].max()`). A defensive duplicate guard skips
   a date if it equals the previous selection date. (ASSUMPTION A2:
   the 28-day cadence is measured from the snapped date, and the +5
   is a 5-trading-day buffer in the code with no source basis.)
2. **Momentum (12-1).** At selection date position j:
   `mom = px[j − 21] / px[j − 273] − 1`, i.e. the price 21 trading
   days ago divided by the price 273 trading days ago, minus 1 — a
   252-trading-day formation window that skips the most recent 21
   trading days (`MOM_LOOKBACK = 252`, `MOM_SKIP = 21`).
   Non-finite values become NaN. (ASSUMPTION A10: all lookbacks are
   trading-day counts, not calendar months.)
3. **Value (EBIT yield).** `ebit_yield = operatingIncome_ttm / EV`,
   where `EV = market_cap + totalDebt − cashAndCashEquivalents` and
   `market_cap = selection-date close × weightedAverageShsOutDil`
   (diluted shares from the latest PIT income statement). Higher is
   better. (ASSUMPTION A1: Greenblatt-style EBIT/EV; the post
   cites Greenblatt's Magic Formula as "the same idea", but if Part 1
   defines EBIT yield as EBIT/market-cap instead, adjust on review.)
4. **Quality (gross profitability).**
   `quality = grossProfit_ttm / totalAssets`, with totalAssets from
   the latest PIT balance-sheet quarter. Higher is better.
5. **Percentile ranks — populations differ by factor.** Momentum
   is ranked over `cand` — ALL point-in-time members present in the
   price columns, before the price/ADV/fundamentals screens
   (non-NaN only). Value and quality are ranked over `use` — only
   liquid names (price > $3 and ADV ≥ $100k) that are present in
   the PIT fundamentals table. For each factor in the mode's factor
   list, drop NaN; require at least 50 names in that factor's OWN
   population or the date is skipped — so momentum's floor is
   counted over all PIT members, value/quality's over `use`.
   Rank with pandas `rank(pct=True) * 100.0` — percentiles 0–100,
   average rank for ties, ascending (higher factor value = higher
   rank). The composite is the equal-weighted MEAN of the factor
   ranks, restricted to the INTERSECTION of names present in every
   factor's rank series (a name missing any factor is excluded
   entirely — it is NOT averaged over its available factors).
   Require at least 50 names in the intersection or the date is
   skipped. (ASSUMPTION A4.)
6. **Buckets.** `pd.qcut(composite, 5, labels=1..5)` — five
   equal-COUNT quintiles, label 1 lowest to label 5 highest. If
   `qcut` raises ValueError (e.g. duplicate bin edges from ties),
   the date is skipped. (ASSUMPTION A5.)
7. **Skip rules (summary).** A selection date produces no new
   weights — and the book goes to CASH (all-zero weights) until the
   next successful date — if: fewer than 50 PIT members; fewer than
   50 liquid names; fewer than 50 names with PIT fundamentals
   (checked as `len(use) < 50`, where `use` is the liquid names
   present in the PIT table — after the liquidity screen, not on
   all PIT members); fewer than 50 names in any factor's non-NaN
   set (momentum's set is all PIT members; value/quality's is
   `use`); fewer than 50 names in the factor intersection; `qcut`
   fails; or the top bucket is empty.
   (ASSUMPTION A6: skipped dates go to cash — the all-zero row is
   forward-filled — never hold.)

Note on the docstring's shorthand: "rank every stock 0-100 on each
factor" is true literally only for momentum, which is ranked over
every PIT member in the price columns. Value and quality are ranked
over the liquid-plus-fundamentals subset (`use`). The composite is
then the mean of the per-factor ranks restricted to the
intersection — a name is scored only if it has a rank on every
factor in the mode.

## Portfolio construction

- The traded book holds ONLY the top bucket (label 5), equal-weighted
  at `1 / len(top)`. All other buckets get zero weight in the traded
  book. Bucket books for all five buckets are computed the same way
  (equal-weighted within each bucket) but only the top bucket is
  traded; the five bucket equity series are computed only for the
  3-factor mode (see below).
- The daily weight frame is `B = monthly_w.reindex(idx,
  method="ffill").fillna(0.0)` — selection-date weights
  forward-filled to every trading day — then trimmed to start at the
  first selection date whose weight row sums to more than 1e-12 (the
  first SUCCESSFUL selection date). Mechanism (skip = cash):
  `monthly_w` is initialized all zeros and every skip path is a bare
  `continue`, so a skipped date's row stays all zeros; the
  forward-fill propagates that all-zero row, so the book sits in
  cash (flat equity) from the day after the skipped date until the
  day after the next successful date, when the new book first
  applies via `B.shift(1)`. Skips before the first successful date
  are trimmed away by the start-trim above and never appear.
- `X` is the gross-return frame: `prices.pct_change().add(1.0)`,
  NaN filled with 1.0, restricted to `B`'s index.
- Execution: `Be = B.shift(1).fillna(0.0)` — next-close execution
  (ASSUMPTION A7). Daily portfolio return is
  `sum(Be * (X − 1))` across holdings; equity is
  `cumprod(1 + port)`. The first row of `Be` is all zeros, so the
  equity starts flat for one day.
- The returned `AlphaEngineerResults` carries `B` (the
  decision-date-aligned book — fixed 2026-11-10, issue #81; it
  previously carried the SHIFTED execution weights `Be`, see the
  Double-shift discrepancy section below), `X = Xg` (gross
  returns), `equity`, and `bucket_equity` — a dict 1..5 → equity
  Series, computed ONLY when `factors == ["value", "momentum",
  "quality"]` (the `ae_vmq` mode); for `ae_vm` it is an empty dict.
  Each bucket equity uses the same forward-fill / trim / shift-1
  machinery as the traded book.
- Long-only, fully invested whenever a selection succeeded; a
  skipped date leaves the book fully in cash until the next success;
  no leverage, no costs. The base class is constructed with
  `min_history_days = MOM_LOOKBACK + 30 = 282`, but that is inert:
  `run()` ignores the runner panel entirely (see Panel contract).

## Rebalance schedule and execution timing

- Every 28 calendar days from the last snapped selection date (see
  Signal computation step 1), snapped back to the last trading day
  on or before the nominal date. First selection date `idx[278]`
  (~Feb–Mar 2016 on the panel starting 2015-01-02; the docstring
  puts the effective start at ~2016-03, the first successful
  selection date).
- Execution is next-close: weights decided at selection date d apply
  from the next trading day via `B.shift(1)` (library PIT
  convention, docstring deviation D4) — in the standalone `equity`
  AND in the runner (fixed 2026-11-10, issue #81; the runner
  previously applied them one trading day later — see the
  Double-shift discrepancy section below). There is no intra-period
  trading; a skipped selection date leaves the book in cash until
  the next successful selection date's weights take effect (the
  trading day after that date).
- Return type: `run()` returns the `AlphaEngineerResults` dataclass
  (`B`, `X`, `equity`, `bucket_equity` — code lines 298-302, 326, 444), NOT the runner's `AlgoResult`. `B` is the
  decision-date-aligned book (fixed 2026-11-10, issue #81;
  previously the SHIFTED execution weights `Be = B.shift(1)`),
  `X` the gross daily returns, `equity` the standalone equity
  series, and `bucket_equity` the five bucket equities for `ae_vmq`
  only (empty dict for `ae_vm`).

## Double-shift discrepancy (runner vs standalone) — FIXED 2026-11-10 (issue #81)

`run()` USED TO return a PRE-SHIFTED B, so the runner applied each
book one trading day later than the standalone equity did. Fixed
2026-11-10: `run()` now returns the decision-date-aligned `B`, and
the runner's single shift supplies next-close execution — both
paths now apply books from t+1.

- Pre-fix code line 407: `Be = B.shift(1).fillna(0.0)` (next-close
  execution). Pre-fix code line 420 returned
  `AlphaEngineerResults(B=Be, X=Xg, equity=equity,
  bucket_equity=bucket_equity)`. The returned B was execution
  weights, NOT decision-date-aligned weights.
- The runner treats the returned B as decision-date aligned and
  shifts it once more. Generic path: `run_all_strategies.py` line
  1647 calls `_portfolio_returns(B, X)`, whose formula (lines 338,
  360) is `(B.shift(1) * (X - 1)).sum(axis=1)` — the same formula
  written inline at lines 1920 and 1984 for the LAA/GTT special
  cases.
- Pre-fix consequence: each selection-date book applied one trading
  day later in runner equity (t+2) than in the standalone `equity`
  computed inside `run()` (t+1, where `port = (Be * (Xg -
  1.0)).sum(axis=1)`). This violated Convention A (B must be
  decision-date aligned; the runner's single shift is the execution
  lag). The skip-date cash window was likewise delayed one extra day
  in runner equity.
- Pre-fix magnitude was ONE TRADING DAY per book — not a month. This
  is a daily strategy with 28-day rebalances, so each book's returns
  were captured starting one day later (and the prior book held one
  day longer) in the runner. (The "a month late" form of this defect
  applies to monthly strategies such as clenow; here it was one
  day.) The same pattern was found in `strategy_clenow.py` only; a
  sibling check found 14 other files with shifted-B variables return
  the unshifted decision-date book or a synthetic constant B.
- Observed figures, same window, both sources labeled. Standalone
  smoke run 2026-10-18 (~2016-03 → 2026-10-09, from the strategy's
  own `equity`, t+1): `ae_vm` 11.56% / 0.70 / −37.18%, `ae_vmq`
  13.18% / 0.77 / −35.96%. Runner, Nov 1, 2026 full-library run
  (`data/final_summary_report.csv`, 2016-02-11 → 2026-10-09, t+2):
  `ae_vm` 11.22% / 0.62 / −37.42%, `ae_vmq` 12.84% / 0.71 /
  −36.14%. On that vintage the runner prints were lower by ~0.34pp
  CAGR for both modes, with slightly lower Sharpe and slightly
  deeper MaxDD.
- Post-fix figures (standalone re-run + runner trial 2026-11-10,
  5 modes planned, 0 skipped; window 2016-02-10 → 2026-10-09):
  standalone `ae_vm` 11.30% / 0.66 / −43.01% (the MaxDD move is
  the market-cap fix, issue #82 — see the next section, not the
  shift), `ae_vmq` 13.26% / 0.77 / −36.79%; runner `ae_vm` 11.28%
  / 0.59 / −43.01%, `ae_vmq` 13.24% / 0.72 / −36.79%. Runner and
  standalone now match to the second decimal on CAGR — the timing
  is identical; the small gaps are the Sharpe/CAGR conventions
  (runner Sharpe = CAGR/vol; smoke Sharpe = daily mean/std ×
  √252). Verification: rebuilding returns from the fixed B/X
  reproduces the standalone equity exactly (ratio 1.0000, max
  relative difference 0.0000) for both modes.

## Market-cap scramble (value factor) — FIXED 2026-11-10 (issue #82)

Found by the §4.4 re-review of this spec: the value factor's market
cap used the wrong stock's price.

- Mechanism: `last_px` is cand-ordered (positions within the full
  PIT-member list `cand`), but `liq_idx.get_indexer(use)` returns
  positions within `liq_cand` (the liquidity-screened subset).
  Pre-fix code line 362 indexed the cand-ordered array by the
  subset positions, so every name after the first screened-out
  member got its neighbour's price. Toy example: cand = [A, B, C,
  D], liquid = [T, F, T, T] → liq_cand = [A, C, D], get_indexer =
  [0, 1, 2] → last_px[[0, 1, 2]] = prices of A, B, C. C's market
  cap used B's price, D's used C's.
- Scope: value ONLY. Momentum is cand-indexed (unaffected) and
  quality uses `prows` only (no price, unaffected). `ae_vm` had
  its value half scrambled, `ae_vmq` its value third. EV → EBIT
  yield → value ranks → composite → top bucket → measured results
  were all downstream of the scrambled prices. Sibling check: no
  other root file indexes a superset-ordered array by subset
  positions.
- Fix (2026-11-10): market cap now uses each name's own close —
  `pd.Series(last_px, index=cand).loc[use].values`. The spec's
  intended formula (selection-date close × weightedAverageShsOutDil)
  is now what the code computes.
- Post-fix figures (standalone re-run + runner trial 2026-11-10):
  standalone `ae_vm` 11.30% / 0.66 / −43.01% (was 11.56% / 0.70 /
  −37.18%), `ae_vmq` 13.26% / 0.77 / −36.79% (was 13.18% / 0.77 /
  −35.96%); 3-factor ladder 11.86 / 9.97 / 12.37 / 12.68 / 13.26%
  (was 11.54 / 10.42 / 11.56 / 13.16 / 13.18%). Runner trial:
  `ae_vm` 11.28% / 0.59 / −43.01%, `ae_vmq` 13.24% / 0.72 /
  −36.79%. The scrambled prices had flattered the value leg:
  `ae_vm` MaxDD deepened −37.18% → −43.01% on the fix.
- The single-factor value B5 figure (11.51% / 0.66, ad-hoc run) is
  stale — it was computed with scrambled market caps and needs a
  re-run. Momentum (14.66% / 0.77) and quality (12.88% / 0.74)
  single-factor figures are unaffected by this fix.

## Panel contract

- The strategy is SELF_LOADING (`PIT_MANAGED_UNIVERSE = True`): it
  ignores the runner panel entirely — `run(price_df=None)` never
  uses its argument — and loads its own full, untrimmed daily
  panels from `data/*.parquet` plus the membership and fundamentals
  CSVs.
- Compute-then-trim ordering: signals and weights are computed on
  the FULL panels first; only the output B/X frames are trimmed to
  the first successful selection date. The panel MUST contain at
  least 279 trading days (index 278 must exist) or the first
  selection date raises IndexError, and the 12-1 momentum reaches
  back 273 trading days from the first selection date. Pre-trimming
  any self-loaded panel to the traded window would break the
  momentum warmup and shift the track record's start — the
  PAA-precedent class of defect the §4.4 review exists to catch.
  The runner panel is ignored entirely — `run(price_df=None)`
  never uses its argument — so there is nothing for the runner to
  trim. The load-bearing requirement is on the SELF-LOADED panels:
  they must stay full and untrimmed (the strategy's warmup is
  defined against the full panel from 2015-01-02).

## Per-mode parameter table

`MODE_REGISTRY` (`AE_MODE_REGISTRY`) has exactly TWO entries. The
table below covers both; the mode list equals the registry keys
exactly (`ae_vm`, `ae_vmq`).

Shared parameters (identical in both modes): `REBAL_DAYS = 28`;
`PRICE_MIN = 3.0`; `ADV_MIN = $100,000` (90-trading-day average
daily dollar volume, close x volume); `MOM_SKIP = 21` trading days;
`MOM_LOOKBACK = 252` trading days; `N_BUCKETS = 5` equal-count
quintiles; top bucket (B5) traded, equal-weighted; next-close
execution (`B.shift(1)`); no costs; PIT membership union of
S&P 500 / Nasdaq 100 / Dow 30; 50-name floors at every stage.

| Mode | Factors | Factor weights | Traded book | Bucket equities | Measured (smoke re-run 2026-11-10 after the market-cap fix, ~2016-03 → 2026-10-09, large-cap PIT, no costs; pre-fix figures in Measured results below) |
|---|---|---|---|---|---|
| `ae_vm` | value, momentum | 50 / 50 | top quintile (B5), equal-weighted | not computed (`{}`) | 11.30% CAGR / 0.66 Sharpe / −43.01% MaxDD |
| `ae_vmq` | value, momentum, quality | thirds (1/3 each) | top quintile (B5), equal-weighted | all 5 buckets, B1..B5 ladder 11.86 / 9.97 / 12.37 / 12.68 / 13.26% | 13.26% CAGR / 0.77 Sharpe / −36.79% MaxDD |

Factor definitions (both modes): value = EBIT yield =
TTM operating income / EV, EV = market cap + total debt − cash;
momentum = 12-1 month price return (price 21 trading days ago /
price 273 trading days ago − 1); quality (ae_vmq only) = gross
profitability = TTM gross profit / total assets.

## Measured results (builder's own, NOT published)

Smoke run 2026-11-10 (re-run after the market-cap fix, issue #82),
~2016-03 → 2026-10-09, large-cap PIT universe, no costs. Stats
convention (ASSUMPTION A9): computed by the file's `_stats` on the
DAILY equity series — CAGR = `eq[-1]^(252/n) − 1` with n = number of
daily equity points; Sharpe = mean/std of daily returns × √252;
MaxDD = `min(eq / cummax − 1)`.

Source (2011–2025, Russell 3000, no costs; tests run on
Portfolio123, late Sep / early Oct 2026): 2-factor B5 13.42%/yr
(value alone 12.54%, momentum alone 11.88%, bottom bucket 4.97%);
3-factor B5 14.02%/yr, buckets 4.07 / 8.63 / 10.28 / 12.22 /
14.02; average stock 9.97%/yr; IWV (iShares Russell 3000)
13.32%/yr.

Ours (same window as above):

| | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `ae_vm` (2-factor B5) | 11.30% | 0.66 | −43.01% |
| `ae_vmq` (3-factor B5) | 13.26% | 0.77 | −36.79% |
| 3-factor bucket ladder B1..B5 | 11.86 / 9.97 / 12.37 / 12.68 / 13.26% | — | — |
| Single-factor B5, same window (ad-hoc runs, NOT registry modes): value 11.51% / 0.66 [PRE-FIX, stale — needs re-run]; momentum 14.66% / 0.77; quality 12.88% / 0.74 | — | — | — |

Pre-fix (2026-10-18 smoke): `ae_vm` 11.56% / 0.70 / −37.18%,
`ae_vmq` 13.18% / 0.77 / −35.96%; ladder 11.54 / 10.42 / 11.56 /
13.16 / 13.18%.

Runner, targeted trial 2026-11-10 (5 modes planned, 0 skipped;
2016-02-10 → 2026-10-09; runner Sharpe = CAGR/vol): `ae_vm`
11.28% / 0.59 / −43.01%, `ae_vmq` 13.24% / 0.72 / −36.79%
(pre-fix runner, Nov 1: `ae_vm` 11.22% / 0.62 / −37.42%,
`ae_vmq` 12.84% / 0.71 / −36.14%).

Verdict: MIXED (per the strategy docstring). What replicates: top-
bucket power (B5 is the best bucket in the 3-factor ladder) and
factor additivity (3-factor beats 2-factor by +2.0pp — quality
adds value, the "1+1=4" machinery works). What does NOT replicate:
(a) the full monotonic ladder — B1–B3 are flat ~10.0–12.4% on a
large-cap-only universe (the source's bottom-bucket spread is
driven by small-cap junk we don't hold); (b) the headline "no
factor beats the index alone" — in our 2016–2026 window momentum
ALONE (14.66%) beats both composites. The docstring attributes
both gaps to window/universe (mega-cap momentum 2017–2021 /
2023–2025; the source window includes the 2011/2015 momentum
drawdowns), not to a logic error — but it means the composite's
incremental value is negative in our test window. The docstring's
promotion recommendation was WEAK unless the 5-factor version
(growth+size from Part 1) is built and re-validated; the strategy
was nevertheless promoted 2026-10-18. The 5-factor version remains
unbuilt (Part-1 definitions not retrievable).

Paper-map row: `data/paper_algorithm_map.csv` line 1021
(`strategy_alphaengineer.py`, labeled reconstruction), with the
same ours-vs-source figures quoted above.

## Drawdown anatomy

- 2022 factor/market drawdown. [to be observed — per the
  docstring; no dated episode is recorded in the file.] Mechanism
  as stated in the docstring: momentum crashes and value traps
  compound in fast rotations; the 28-day rebalance churns into the
  rotation. Measured MaxDDs from the smoke run (post-fix, 2026-11-10
  re-run) are −43.01% (`ae_vm`) and −36.79% (`ae_vmq`), but the
  file records no peak/trough dates for them — do NOT invent dates
  for these drawdowns.
- 2018–2020 value winter (outside our window). [inferred — per the
  docstring.] Mechanism: the EBIT-yield leg drags for years while
  momentum/quality partially offset — the composite survives but the
  value sleeve bleeds.
- Lesson [inferred, per the docstring]: the 0.70pp edge over the
  index the 3-factor model shows in the source is pre-cost; with
  costs the 3-factor top bucket is roughly index-like.

## Maintenance

- Any change to factors, factor weights, lookbacks, thresholds
  (price/ADV), bucket count, or rebalance cadence → SOURCE
  validation targets + PAPER-UNIQUE ITEMS + the parameter table
  above + WHERE TO FIND RESULTS in the strategy docstring.
- Any change to the PIT fundamentals construction (TTM window,
  balance-sheet vintage, shares definition) → assumption A3 + the
  Data inputs section above.
- Any change to the ranking/composite/bucket mechanics → assumptions
  A4/A5 + the Signal computation section above.
- Any change to the return type or the shift (finding 10) → the
  Double-shift discrepancy section + the Rebalance schedule section
  above.
- Any change to the market-cap construction (which price indexes
  which name) → the Market-cap scramble section above + the
  value-factor definition in Signal computation + assumption A1.
- Any change to execution timing (shift, costs) → assumption A7 +
  the Rebalance schedule section above.
- New validation run → update WHERE TO FIND RESULTS with new file
  paths and the Measured results section above; never delete the
  published source targets.
- New drawdown episode observed → append to DRAWDOWN ANATOMY with
  its dates, depth, and mechanism; the 2022 episode above is still
  marked "to be observed" — dating it is open work.
- Labeled assumptions: A1 EBIT yield = operating income / EV
  (Greenblatt-style; Part-1 definition may differ); A2 28-day
  cadence from the last snapped selection date + 5-trading-day
  warmup buffer; A3 PIT TTM = sum of the last up-to-4 quarters by
  statement date (no minimum-quarter requirement), balance sheet =
  latest PIT quarter, shares = latest IS row; A4 percentile ranks
  (average ties) averaged over the factor intersection — momentum
  ranked over all PIT members, value/quality over the
  liquid-plus-fundamentals subset; A5 qcut equal-count quintiles,
  date skipped on ValueError; A6 skipped dates go to cash
  (all-zero row forward-filled), never hold; A7 next-close
  execution via B.shift(1), no costs; A8 large-cap PIT universe,
  not the post's Russell 3000; 5-factor version not built;
  A9 _stats convention on the daily equity series (252 trading
  days/yr); A10 all lookbacks/windows are trading-day counts.

### Docstring staleness (flagged, not silently resolved)

- WHERE TO FIND RESULTS said "Paper map row: added only if/when
  promoted." — FIXED in this PR: the line now reads that the row
  was added on promotion (line 1021) and was updated 2026-11-10
  with post-fix runner numbers.
- WHERE TO FIND RESULTS said "Our smoke-run numbers: filled in after
  the first run below." — FIXED in this PR: the stale placeholder
  line was removed.
- The docstring's promotion recommendation is WEAK (pending the
  5-factor build), but the file was promoted 2026-10-18 (commit
  702f9ec2). The spec records both facts; reconciling the
  recommendation with the promotion decision is for the strategy
  owner, not for this spec to settle.
- The value-factor formula now agrees: the market-cap fix (issue
  #82, 2026-11-10) made the code compute the spec's stated formula
  (each name's own close × shares). The code, the docstring's
  factor/universe/rebalance descriptions, and the paper-map row
  agree on the rules as specified above.
