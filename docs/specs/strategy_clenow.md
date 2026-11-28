# Algorithm Strat: Clenow Stocks on the Move — Clenow (2015) via Quanter Lab (2026)

Source: Serhat Girgin, Quanter Lab, "Clenow's Stocks on the Move, Tested
Apart Ten Years After the Book" (2026-10-15).
https://quanterlab.com/research/clenow-s-stocks-on-the-move-tested-apart-ten-years-after-the-book
Original: Andreas Clenow (2015), "Stocks on the Move" (book — no PDF; the
Quanter Lab post is the rule reference).
Build: `strategy_clenow.py` (root). PROMOTED 2026-10-18 with all three
modes (`clenow_A`, `clenow_B`, `clenow_C`). Sandbox original:
`research/sandbox/sandbox_strategy_clenow.py`.
Status: RULE REPLICATION of the Quanter Lab Version A (their faithful copy
of the book's rules), plus their Versions B (no market rule) and C (no
smoothness) as sensitivity modes. The book itself was never the direct
source — every rule below is Quanter Lab's stated version of the book.
Literature: `docs/literature/web/clenow-quanterlab/` (`source.md`,
`paper-page.md`, `paper-page.pdf`; post captured 2026-10-18).
Verdict: VALIDATED as an honest negative (validation below). Over the
source's 20 years every version trailed buy-and-hold SPY; our window
reproduces the pattern, the ordering (B > A post-2015), and the Sharpe /
MaxDD levels.

The bet, in one sentence: the smoothest, fastest 90-day risers in the
S&P 500 keep rising (the R^2 term penalizes jumpy charts), a 200-day
market gate keeps you out of protracted bear markets, and inverse-vol
sizing tames single-stock blowups — and the honest finding is that the
gate's entire pre-2015 value was the 2008 cash episode, while
post-2015 the gate cost ~2.5pp/yr by sitting out V-shaped recoveries.

## Universe

S&P 500 point-in-time constituents, from `data/membership/sp500.csv`
(1,177 ever-members), intersected at each month-end with the tickers
present in the price panel (786 tickers). A stock is a candidate at
selection date t only if `date_added <= t` AND (`date_removed` is
missing OR `date_removed > t`). There is no fixed ticker list: the
universe is whatever the index held on that date, as recorded in the
membership file. The portfolio holds at most 20 names, always stocks
(never an index fund, never a sector ETF). SPY is a supporting series
only — the 200-day market gate — never a holding. Cash is not a
column in the weight frame; it is the uninvested residual
(1 − sum of weights) and earns 0%.

## Data inputs

- `data/sp500_ohlcv.parquet`: daily OHLCV panel, 2,961 trading days ×
  786 tickers, 2015-01-02 → 2026-10-09, weekdays only, no duplicate
  dates. The strategy uses the `Close` level only (multi-index columns
  are (field, ticker)). Zero closes are treated as missing:
  `run()` loads the panel as `prices = _load_panel().replace(0,
  np.nan)` before any computation, so a 0 close never enters a
  log-return or regression window — a builder treating a 0 close as
  a valid price would break the 90-day log regression on `log(0)`.
  **Price-only: there is no Adj Close column, so
  dividends are excluded** — deviation D2, ~1.5–2pp/yr drag on our CAGR
  vs the source. The panel is gitignored by design (ever-member price
  panels are not checked in); the strategy reads it directly at
  `run()` time and fails if it is missing. There is no `ensure_cache`
  linkage for this panel — unlike the Asym spec, no builder is
  registered to regenerate it inside the strategy. (`data/clenow/`
  holds only the SPY vendor file below.)
- `data/membership/sp500.csv`: point-in-time membership with
  `date_added` / `date_removed` per ticker (1,177 rows). Read at
  `run()` time; dates parsed with `errors="coerce"`.
- `data/clenow/clenow_SPY_daily.csv`: vendored Yahoo SPY daily OHLCV,
  2014-01-02 → 2026-10-16, 3,217 rows, yfinance two-row header
  (Price/Ticker). Built by `data/clenow/build_clenow_data.py`
  (`yf.download("SPY", period="max", auto_adjust=False)`, raw closes).
  Only the `Close` / `SPY` column is used, for the 200-day gate.
  Deviation D5: the source used its own index feed; both sides put
  the 200-day MA on raw closes.
- Costs: 0.1% per trade (COST = 0.001), applied to the standalone
  equity only — see Discrepancies D-1. The runner path applies no
  transaction cost. (D-1 fixed 2026-11-10: the timing gap is gone,
  the cost gap remains.)
- The book's rule 1 says "once a week"; Quanter Lab tested with
  monthly checks and this build selects monthly at month-end
  (deviation D1 — the source's cadence was "first close of each year
  and then every month", effectively monthly; same spirit, library
  month-end convention).

## Signal computation

All signals are computed from closes on or before the selection date
t. Everything below is strictly non-anticipative: the book decided at
month-end t uses only data through t.

Notation: `j` is the row index (in the daily panel) of the selection
close; `px` is the daily close frame (dates × tickers); `rets` is the
daily log-return frame, `rets[k] = log(px[k+1] / px[k])`, so `rets`
has one row fewer than `px`.

1. **Selection dates.** Month-ends from `prices.resample("ME").last()`,
   each mapped to the last available trading close on or before that
   calendar month-end (ASSUMPTION A7 — point-in-time mapping). The
   first selection date is the first month-end at or after the warmup
   index `warm = idx[max(SPY_MA + GATE_CONFIRM, LOOKBACK_MA) + 2]`
   = `idx[207]` (ASSUMPTION A9). On the current panel that is
   2015-10-30. No selection is ever made before the warmup index.
2. **Candidate set.** At date t, candidates are the panel tickers
   that are PIT members at t (Universe above). If fewer than 20
   candidates exist, the month is skipped with a zero weight row
   (the book goes to cash until the next successful selection) —
   unreachable in practice with ~500 members. The skip is a bare
   `continue` (`if len(ci) < HOLD_N: continue`): it leaves `held`
   untouched, so the next successful month can resurrect the old
   book via the keep band (step 5) if its names still rank in the
   top 100.
3. **Eligibility filters** (all must hold; a stock failing any one is
   excluded from ranking that month):
   - **Full history:** the last 90 closes contain no NaN, and the
     last 100 closes contain no NaN. (The 100-day MA window is the
     binding constraint — a stock needs 100 consecutive valid closes.)
   - **100-day MA filter:** last close above the arithmetic mean of
     the last 100 closes (`ma_win = px[j-99 : j+1]`, mean over the
     window).
   - **15% single-day-move veto:** over the last 89 daily moves
     (`rwin = rets[j-89 : j]`, the returns implied by the 90 closes),
     the largest absolute simple daily move `max |exp(r) − 1|` must be
     ≤ 0.15, up or down (ASSUMPTION A2 — 89 moves, not 90, because
     90 closes yield 89 returns). Any NaN in the window fails the
     stock.
4. **Trend score (the rank).** For each eligible stock, fit an OLS
   line to the logs of the last 90 closes (`win = px[j-89 : j+1]`,
   `logp = log(win)`), with `x = 0..89`:
   - `slope/day = (xc · yc) / Σ xc²`, where `xc = x − mean(x)` and
     `yc = logp − mean(logp)` (per stock).
   - `slope_ann = slope/day × 252`.
   - `R² = 1 − SS_res / SS_tot`, with `ŷ = slope·xc + mean(logp)`,
     `SS_res = Σ(logp − ŷ)²`, `SS_tot = Σ yc²`; `R²` clipped to
     [0, 1]; `SS_tot = 0` gives `R² = 0`.
   - `score = slope_ann × R²` for modes A and B; `score = slope_ann`
     (R² ignored) for mode C. Only stocks with `slope_ann > 0` are
     ranked; non-positive slopes get score −inf and are excluded.
   - Ranking is descending score with a stable argsort (ties keep
     panel column order — in practice exact ties do not occur except
     among excluded −inf scores).
5. **Keep band.** `ranked` is the list of positive-slope eligible
   stocks in descending score order. `kept = [h for h in held if h in
   set(ranked[:100])]` — a held stock survives while it ranks in the
   top 100 (the book's "sell when out of the top fifth"). A held
   stock that fails any eligibility filter, or whose slope turned
   non-positive, is not in `ranked` and is dropped. `held` is the
   previous month's book.
6. **Market gate.** SPY is reindexed to the panel's weekday index
   and forward-filled (ASSUMPTION A6). `spy_ma` is the 200-day
   rolling mean of SPY closes (`min_periods=200`); `gate_raw` is
   `SPY > spy_ma`; `gate_ok` is true only when `gate_raw` held on
   EACH of the last 5 days including the selection day
   (`rolling(5).sum() == 5`). For mode B the gate is ignored
   (`can_buy` is always true). The gate NEVER forces a sale: it only
   blocks new buys.
7. **Few-qualifiers path.** If fewer than 20 stocks are eligible
   (`len(ecand) < 20`), no ranking happens: `held` shrinks to the
   eligible survivors, and if any survive they are held at EQUAL
   weights `min(1/n, 0.15)` each (ASSUMPTION A4 — equal weights,
   not inverse-vol, and the gate is not consulted on this path). If
   fewer than 7 names qualify, `1/n > 0.15`, each gets 0.15 and the
   residual stays in cash. If no survivors, the row stays zero
   (cash). This path is the only place cash appears while the book
   is non-empty, apart from the cap-redistribution break below.

## Portfolio construction

- **Book assembly (main path, ≥ 20 eligible).** `new_names` fills
  from `ranked` (skipping names already kept) until
  `len(kept) + len(new_names) = 20`, but only if the gate is open
  (modes A/C) — when the gate is closed, `new_names` is empty and
  the book is just `kept`. `book = (kept + new_names)[:20]`;
  `held = book`. If the book is empty (gate closed and no kept
  holdings), the row stays zero — cash.
- **Inverse-vol weights.** For the book names, `vols` is the
  population standard deviation (numpy `nanstd`, ddof=0) of the same
  89 daily log returns used by the veto (ASSUMPTION A1 — the source's
  "Portfolio Sigma" setting is proprietary; this is deviation D4).
  Zero or NaN vols are replaced by the median of the finite vols in
  the book (ASSUMPTION A3). Degenerate case: if ALL vols in the
  book are non-finite, the median of the empty finite set is NaN
  (`np.nanmedian` of an empty array), so every weight is NaN; the
  cap loop exits at once (NaN comparisons are False) and the NaN
  row is written to `monthly_w` — but the final `B =
  monthly_w.reindex(idx, method="ffill").fillna(0.0)` converts it
  to a zero row, so the month ends in cash. There is no explicit
  all-degenerate fallback in the code; the zero row is a side
  effect of the final `fillna(0.0)`. In practice unreachable: a
  zero 89-day vol needs 90 identical closes, and a book name must
  also pass the strict above-MA filter, so all 20 names would have
  to step up and then sit flat for 90 days at once. Raw weights
  `w = (1/vols)`, normalized to sum 1.
- **15% cap (iterative).** Up to 10 iterations: any `w > 0.15` is
  set to 0.15 and the excess is redistributed proportionally to the
  under-cap names (`w[under] *= 1 + excess / sum(w[under])`). If
  there are no under-cap names with positive weight, the loop breaks
  and the remainder stays in cash (weights sum < 1). With a full
  20-name book this break is unreachable (at most 6 names can sit
  at the cap); it only bites on small books.
- **Cash.** The book is fully invested (weights sum to 1) whenever
  it is non-empty on the main path. Cash arises only when (a) the
  book is empty, (b) fewer than 7 names qualify on the
  few-qualifiers path, or (c) the cap-redistribution break fires.
  Note this contradicts the docstring's "sale proceeds sit in cash"
  — see Discrepancies D-2: when the gate is closed and holdings
  drop out, the code reinvests the proceeds into the survivors
  (re-weighting them to sum 1) instead of holding cash.
- **Costs (standalone only).** Turnover on day d is
  `Σ |Be[d] − Be[d−1]|` across names, where `Be` is the
  execution-shifted weight frame (below); the day's portfolio
  return is reduced by `turnover × 0.001`. A full rotation costs
  ~2.0 × 0.1% = 0.2%; a partial monthly rotation costs
  proportionally less. The runner path does NOT apply this cost
  (Discrepancies D-1).

## Rebalance schedule and execution timing

- **Monthly.** Selection at the month-end close (mapped to the last
  trading close on or before the calendar month-end, A7). The book
  decided at month-end t is held through the next month-end, when
  it is re-selected. The first selection is 2015-10-30; the first
  return day is 2015-11-02.
- **Standalone execution (what `run()` itself computes): next-close.**
  `B` is the decision-date-aligned monthly weight frame, forward-
  filled to daily. `Be = B.shift(1)` — the weights decided at t
  apply from t+1. `Xg = pct_change + 1` (gross return factors,
  first row 1.0), aligned to `B`'s index. Standalone portfolio
  return on day d is `(Be[d] · (Xg[d] − 1)) − turnover[d] × 0.001`
  and `equity = cumprod(1 + port)`. `run()` returns
  `ClenowResults(B=B, X=Xg, equity=equity)` — the decision-date
  book; the runner's single shift supplies next-close execution
  (fixed 2026-11-10, issue #81; it previously returned the
  pre-shifted `Be`).
- **Runner execution: same timing as standalone, gross of costs.**
  The runner's canonical path computes
  `rets = (B.shift(1) * (X − 1)).sum(axis=1)` — it shifts `B`
  once. `run()` returns the decision-date-aligned `B` (fixed
  2026-11-10, issue #81), so the runner now applies the book
  decided at t from t+1, matching the standalone equity — but it
  applies no transaction cost. The runner's Clenow numbers are
  therefore above the standalone numbers by the accumulated cost
  term only. See Discrepancies D-1 and the two measured-results
  columns below. The dataclass comment in the code ("B: daily
  weights (applied t -> t+1 via shift in runner)") describes
  Convention A (no inner shift), which the code now complies with.
- **Warmup trimming.** `B` is trimmed to start at the first
  month-end whose weight row sums to more than 1e-12
  (`B.loc[first.index.min():]`), so no zero rows are carried
  through the warmup. The runner's first return day is 2015-11-02
  (the runner's single shift drops the first row); the standalone equity
  index starts 2015-10-30 with a flat first day.

## Panel contract

- The strategy is PIT-managed and self-loading: `PIT_MANAGED_UNIVERSE
  = True` and `run()` ignores its `price_df` argument entirely,
  loading all three data files itself. The base `Algo.prepare_panel`
  returns the runner panel UNTRIMMED for `PIT_MANAGED_UNIVERSE`
  (and `SELF_LOADING`) strategies — the common-valid-period trim
  would wipe out a stock-picker panel — and the runner passes that
  untrimmed panel to `run()`, which discards it.
- Compute-then-trim ordering: all signals are computed on the FULL
  self-loaded panel (2,961 trading days) first — the 100-day MA,
  the 90-day regression, and the 200-day SPY gate all reach back
  into pre-selection history — and only then is the track record
  trimmed to the first selection month-end (2015-10-30). Pre-trimming
  the panel to the traded window would destroy the warmup the
  indicators need (the PAA-precedent class of defect the §4.4 review
  exists to catch). `__init__` declares `min_history_days = 210`
  (200 + 5 + 5); it is not load-bearing on the self-loaded path.
- Data freshness: the panel ends 2026-10-09 and the SPY file ends
  2026-10-16 (vendored). A rerun on a stale panel reproduces the
  smoke numbers; a refreshed panel extends the window and moves them.

## Per-mode parameter table

Three modes in `MODE_REGISTRY` (`CLENOW_MODE_REGISTRY`), and three
rows here — verified by import. Every other parameter is shared
across modes (see the constants): `LOOKBACK_REG = 90`,
`LOOKBACK_MA = 100`, `VETO_MOVE = 0.15`, `HOLD_N = 20`,
`KEEP_N = 100`, `MAX_W = 0.15`, `COST = 0.001`, `SPY_MA = 200`,
`GATE_CONFIRM = 5`.

| Mode | Label | use_smoothness | use_gate | Source version |
|---|---|---|---|---|
| `clenow_A` | Clenow book rules (Quanter Lab Version A, headline) | True | True | Version A — 90d slope × R² rank, 100d MA + 15% veto, top-20/top-100 band, inverse-vol 15%-capped, 200d SPY gate (5d confirm) |
| `clenow_B` | Clenow without market rule (Quanter Lab Version B) | True | False | Version B — Version A with the market rule held open (buys whatever SPY does) |
| `clenow_C` | Clenow without smoothness (Quanter Lab Version C) | False | True | Version C — Version A ranked by 90d slope only (no R² term); gate on |

Mode C still applies the positive-slope filter (only `slope_ann > 0`
is ranked) and all three filters (MA, veto, history); it only drops
the R² multiplier from the score. Mode B still applies the keep band
and all filters; it only drops the gate. No mode changes the
universe, lookbacks, thresholds, cap, or cost.

## Measured results

Two columns, because standalone nets 0.1%/trade and the runner is
gross of costs. Before the 2026-11-10 fix they also differed by one
month of execution lag (Discrepancies D-1, now FIXED); the remaining
gap is costs only. Do not quote one column as the other.

**Standalone smoke run (docstring, 2026-10-18):** window
2015-10-30 → 2026-10-09, price-only, net of 0.1%/trade, t+1
execution. Sharpe here is the smoke script's: daily mean/std ×
√252 on the standalone equity.

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `clenow_A` | 9.50% | 0.54 | −34.21% |
| `clenow_B` | 12.23% | 0.66 | −30.57% |
| `clenow_C` | 9.74% | 0.54 | −36.54% |

**Runner, targeted trial 2026-11-10 (post-fix, FILE_FILTER trial,
5 modes planned, 0 skipped):** window 2015-10-30 → 2026-10-09,
price-only, gross of costs, t+1 execution (lag fixed — see D-1).
Sharpe here is the runner's: CAGR / vol, with CAGR annualized by
calendar years — a different convention from the smoke Sharpe
above, so the two Sharpe columns are not comparable
point-for-point.

| Mode | CAGR | Sharpe | MaxDD | Worst month | Max monthly DD |
|---|---|---|---|---|---|
| `clenow_A` | 10.41% | 0.50 | −34.13% | −15.67% | −19.14% |
| `clenow_B` | 13.18% | 0.64 | −30.49% | −13.78% | −19.66% |
| `clenow_C` | 10.63% | 0.50 | −35.27% | −16.13% | −22.55% |

**Runner, pre-fix (full-library run, Nov 1,**
`data/final_summary_report.csv`): window 2015-11-02 → 2026-10-09,
price-only, gross of costs, t+2 execution (one extra month of lag).

| Mode | CAGR | Sharpe | MaxDD | Worst month | Max monthly DD |
|---|---|---|---|---|---|
| `clenow_A` | 8.39% | 0.40 | −33.12% | −15.85% | −22.14% |
| `clenow_B` | 11.66% | 0.56 | −30.66% | −14.05% | −21.28% |
| `clenow_C` | 8.50% | 0.40 | −35.96% | −16.23% | −26.05% |

**Source (Quanter Lab, with dividends):** Version A 2006–2025:
$1 → $6.11 (SPY $1 → $7.80); 2006–2014 12.0%/yr vs SPY 7.7%;
2015–2025 7.5%/yr vs SPY 13.4%; Sharpe A 0.57 vs SPY 0.61;
MaxDD 30% (Mar 2020) vs SPY 55%. Version B 2015–2025 9.9%/yr,
Sharpe 0.53. Version C 2015–2025 5.8%/yr.
**Verdict: VALIDATED as an honest negative.** Sharpe (0.54 vs
0.57) and MaxDD (−34% vs −30%) match; the yearly pattern matches
(strong 2021, weak 2022, flat 2018); the B > A ordering replicates
(the market gate costs ~2.5pp/yr post-2015). Our CAGR runs ~2pp
hotter — expected from the documented deviations (price-only,
inverse-vol metric, universe coverage, and the compounding
convention — see Discrepancies D-3, which the docstring cites as
D6 without defining it). The 2008 cash episode is outside our
window and remains unvalidated by us. Paper-map row status:
`verified` (row 1020).

## Discrepancies and open items

- **D-1 — Execution timing and costs: standalone vs runner —
  FIXED 2026-11-10 (GitHub issue #81).** `run()` USED to return `B`
  already shifted (`Be = B.shift(1)`, next-close execution) and
  nets 0.1% × turnover into its own `equity`. The runner's
  canonical `_portfolio_returns` computes `(B.shift(1) * (X − 1))`,
  shifting once more, and applies no cost — so the runner's Clenow
  applied each month-end book from t+2, gross of costs, while the
  standalone applied it from t+1, net of costs (A: 9.50% / 0.54
  standalone vs 8.39% / 0.40 runner, Nov 1 run). The fix returns
  the decision-date-aligned `B` from `run()`; the runner's single
  shift now supplies the execution lag and books apply from t+1 in
  both paths. The dataclass comment ("B: daily weights (applied t
  -> t+1 via shift in runner)") describes Convention A — no inner
  shift — which the code now complies with. Post-fix runner
  (targeted trial 2026-11-10, 5 modes planned, 0 skipped): A
  10.41% / 0.50 / −34.13%, B 13.18% / 0.64 / −30.49%, C 10.63% /
  0.50 / −35.27%. The runner now sits above standalone by the cost
  term only. Verification: rebuilding returns from the fixed B/X
  reproduces the standalone timing (the remaining gap is the
  accumulated 0.1% × turnover cost, ~9.5–10% of final wealth over
  the 11-year window).
- **D-2 — "Sale proceeds sit in cash" is not what the code does.**
  The docstring's SOURCE summary says below the gate the book keeps
  qualifying holdings and "sale proceeds sit in cash". The code
  re-weights the surviving book to sum to 1 on the main path, so
  proceeds from a dropout are reinvested into the survivors; cash
  appears only when the book empties, when fewer than 7 names
  qualify, or when the cap-redistribution break fires. This
  deviation is not listed in D1–D5. The Quanter Lab platform
  behavior (proceeds sit in cash as the book shrinks) would leave
  the book partially invested; ours does not.
- **D-3 — D6 is cited but never defined.** WHERE TO FIND RESULTS
  attributes the ~2pp hotter CAGR to "D1/D2/D4/D6 (continuous
  compounding vs their yearly-restart walk, price-only, inverse-vol
  metric, universe coverage)". The SOURCE block defines D1–D5 only.
  D6 presumably covers the compounding convention and/or universe
  coverage, but no D6 entry exists. The docstring needs a D6
  definition (or the citation corrected).
- **D-4 — Stale paper-map line in the docstring — FIXED in this
  PR.** The line now reads "added on promotion
  (data/paper_algorithm_map.csv line 1020); updated 2026-11-10
  with post-fix runner numbers."
- **D-5 — Vestigial smoke-run line (minor) — FIXED in this PR.**
  The stale "Our smoke-run numbers: filled in after the first run
  below." line was removed from the docstring.
- **Open:** our window's MaxDD trough dates are not recorded in the
  docstring or the map row (magnitudes only, −34.21% / −30.57% /
  −36.54% standalone). The Drawdown anatomy below uses the source's
  dated episodes; do not quote a date for our own MaxDD without
  running the backtest.

## Drawdown anatomy

- 2008 GFC, source window [observed by source]. Version B (no
  gate) −40.5% vs Version A −0.5% (SPY −36.8% for calendar 2008).
  Mechanism: without the market rule the book rode momentum names
  straight into the GFC; with the gate, new buys stopped while SPY
  sat below its 200-day MA and the book went to cash. This is the
  strategy's raison d'être and its entire pre-2015 edge — and it is
  OUTSIDE our window (panel starts 2015), so it is unvalidated by
  us, not reproduced by us.
- Mar 2020, source −30% (Version A) [observed by source]. Fast
  crash-recovery: the gate was slow to re-enter, and the 20-stock
  book held pre-crash momentum names into the drawdown. Lesson: the
  gate protects against slow bears, not vertical ones. Our window's
  MaxDD is deeper (A −34.21% standalone / −34.13% runner, post-fix
  trial) — magnitudes only; the trough date is not recorded (see
  D-5/open item above), so this spec does not assert our MaxDD is
  the Mar 2020 episode.
- 2011, source −9.4% (A) in a flat SPY year (+1.9%) [observed by
  source]. Whipsaw year: momentum names churned without trend; the
  15% veto and 100-day MA filters could not prevent rotation
  losses.
- Lesson [inferred from the source's decomposition]: the drawdown
  profile is dominated by the gate's timing, not the stock ranks —
  B's MaxDD (48% in the source's full window) vs A's (30%) is the
  whole story. The return ordering holds in our window (B 12.23%
  vs A 9.50% standalone) — the gate cost ~2.5pp/yr post-2015. The
  MaxDD ordering flips in our window (B −30.57% vs A −34.21%
  standalone; B −30.49% vs A −34.13% in the runner numbers,
  post-fix trial), so B is shallower than A here — the reverse of
  the source's full window — because no slow bear arrived in our
  window for the gate to protect against.

## Maintenance

- Any change to lookbacks (90/100/200), thresholds (15% veto, 15%
  cap, top-20/top-100), the gate (5-day confirmation), or the cost
  (0.1%) → PAPER-UNIQUE ITEMS + SOURCE validation targets +
  WHERE TO FIND RESULTS in the strategy docstring, the parameter
  table above, and the paper-map row.
- Any change to the execution convention (inner shift in `run()`
  vs Convention A) → Discrepancies D-1 + the rebalance section +
  both measured-results columns (standalone and runner numbers will
  both move).
- Any change to the cash rule (reinvest-proceeds vs sit-in-cash) →
  Discrepancies D-2 + Portfolio construction + ALGORITHM INTUITION.
- Any change to the data sources (panel, membership, SPY vendor) →
  Data inputs + the SOURCE deviations (D2/D5) + WHERE TO FIND
  RESULTS.
- New validation run → WHERE TO FIND RESULTS with new file paths
  and both the standalone and runner columns; never delete the
  published targets. D-4/D-5 docstring fixes landed in this PR
  (map-row line corrected, vestigial line dropped); D-3 (define D6)
  remains open.
- Labeled assumptions: A1 inverse-vol metric (population std of
  log returns); A2 veto/vol window is 89 moves; A3 zero/NaN vol →
  median of finite vols (all-non-finite → NaN weights → zero row
  via final fillna(0.0), no explicit fallback); A4 few-qualifiers path (equal weights,
  gate not consulted); A5 gate-closed dropouts reinvested into
  survivors; A6 SPY reindex + ffill, 5-day gate confirmation;
  A7 month-end → last trading close mapping; A8 turnover cost on
  the day the new book takes effect (standalone only); A9 100
  valid closes required, warmup index 207.
