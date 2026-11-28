# strategy_smad — Short-Term Moving Average Distance (Ko, Wang & Yang, 2025)

Builder-grade implementation spec. Source of truth for the code:
`strategy_smad.py` (root). Sandbox original (record):
`research/sandbox/sandbox_strategy_smad.py`.

## 1. Source

- **Paper:** Kuan-Cheng Ko, Yanzhi Wang & Nien-Tzu Yang (2025),
  "Short-Term Moving Average Distance and the Cross-Section of Stock
  Returns", *Financial Analysts Journal* 81(4), Q4 2025; online
  2025-08-06. DOI: 10.1080/0015198X.2025.2533099.
  Paper page: https://rpc.cfainstitute.org/research/financial-analysts-journal/2025/short-term-moving-average-distance
- **Replication status:** LABELED RECONSTRUCTION. FAJ is paywalled;
  the full text was NOT read. The build rests on the CFA Institute
  abstract plus a practitioner summary (the-wealth-expedition,
  captured 2026-10-19), archived at
  `docs/literature/web/ko_wang_yang_smad_2025/` (`source.md` claims
  ledger + `paper-page.pdf` abstract capture). The abstract publishes
  **no** CAGR/Sharpe/MaxDD — validation is directional (§9).
- **Abstract claims (verbatim substance):** SMAD = "the distance
  between the end-of-month price and past-10-day moving average";
  investors overreact to SMAD when extreme short-term prices are
  salient → **negative** return predictability (confirmed in the
  paper); salience theory is the explanation; SMAD predicts the
  return premia of mispricing anomalies.
- **Labeled assumptions (load-bearing — re-check if the full paper
  is ever read):**
  - **A1** Sort key is the *contextualized* SMAD: the percentile of
    the current month-end SMAD within the stock's own trailing-12-month
    month-end SMAD distribution — not the raw ratio. Supported by the
    practitioner summary's "values over the past year … outside its
    typical range" language; the abstract is silent.
  - **A2** The 12-month window *includes* the current month-end SMAD.
  - **A3** Portfolio construction is ours: decile legs, equal-weight
    within leg, monthly rebalance (§2, §5).
  - **A4** Universe is S&P 500 point-in-time membership (the paper
    used CRSP, per FAJ norms).
- **Promotion:** 2026-10-22 at Maulin's direction (the
  promote-genuinely-work set), after the recalibration ledger
  (row 74) marked the sandbox build the strongest candidate of the
  set — "none material, no fix needed". Promotion changes were
  plumbing only (§8). The root build reproduces the sandbox numbers
  **exactly** (§9).

## 2. Modes

| Mode | Book | Meaning |
|---|---|---|
| `smad_ls` | Long bottom SMAD-percentile decile (+0.5 gross) / short top decile (−0.5 gross), dollar-neutral | **Headline mode** — the paper's low-minus-high spread, the honest test of negative predictability. |
| `smad_longonly` | Long bottom decile only (+1.0 gross) | The long leg isolated. Its level is flattered by the delisted-constituent coverage gap (§3) — not a headline. |

Registry: `SMAD_MODE_REGISTRY` in `strategy_smad.py`, aliased as
`MODE_REGISTRY`. Both modes share every signal parameter; they differ
only in `long_only`.

### Per-mode parameters — `smad_ls`

| Parameter | Value |
|---|---|
| long_only | False |
| tickers.cash | `BIL` (declared role; no cash position is ever taken — uninvested weight is simply absent, see §5 step 8) |
| MA window | 10 trading days |
| history window | 12 month-end SMAD readings (incl. current) |
| min eligible (pre- and post-PIT filter) | 100 names, else the month is skipped (§5 steps 5–6) |
| decile size | `d = max(1, n_candidates // 10)` per leg |
| leg weights | longs `+0.5/d` each; shorts `−0.5/d` each (net 0, gross 1.0) |
| rebalance | monthly, at the last trading day of each month |
| costs | 0 bp (gross) |

### Per-mode parameters — `smad_longonly`

Identical to `smad_ls` except:

| Parameter | Value |
|---|---|
| long_only | True |
| leg weights | longs `+1.0/d` each; no short leg (net = gross = 1.0) |

## 3. Universe and ticker roles

- **Point-in-time S&P 500.** At each signal date T the candidate set
  is intersected with `data.investable_universe.members_on("sp500",
  T)` — membership as of T (no survivorship bias in *selection*).
- The price panel is `data/sp500_prices.parquet`: daily closes for
  503 tickers (the panel's columns, "." replaced by "-" at load,
  e.g. `BRK.B` → `BRK-B`, so panel columns match membership tickers),
  1995-01-03 → 2026-10-09 on the current cache.
- Per-mode `tickers = {"cash": "BIL"}` is the only declared role.
  The strategy logic never reads it (there is no cash leg: skipped
  months carry the previous book, §5 step 8); it exists for the
  per-algorithm ticker-role convention.
- **Coverage caveat (labeled, not fixed):** the price panel's
  delisted-constituent coverage is incomplete — some bankrupt names'
  final declines are missing, which dodges losers for any long book.
  This flatters `smad_longonly` (20.26% CAGR) in particular. The L/S
  spread is far less exposed (both legs draw from the same panel)
  and is the honest headline.

## 4. Data

- `data/sp500_prices.parquet` — daily close panel (index = trading
  days, columns = tickers). Builder: `data/pull_sp500_prices.py`,
  already registered in `data/ensure_cache.py` as
  `"sp500_prices.parquet": "pull_sp500_prices.py"`. The strategy
  calls `ensure_cache("sp500_prices.parquet")` inside `_load_panel()`
  (memoized in a module-level cache).
- `data/membership/sp500.csv` — PIT membership spells, read via
  `data.investable_universe.members_on`, which itself calls
  `ensure_cache("membership/sp500.csv")` (builder
  `data/pull_membership.py`, already registered).
- **No new cache, builder, or registration was needed for this
  promotion** — both files are the identical caches the sandbox read.
- Panel assembly (`_load_panel`): read parquet → sort index →
  index normalized to `datetime64[ns]` (tz-naive) → column "."
  → "-". No forward-filling: NaNs stay NaN and are handled by the
  signal rules (§5). `DATA_SOURCES` declares
  `parquet: ["sp500_prices.parquet"]`, all other buckets empty.

## 5. Signal pipeline (monthly, closes only)

Notation: `px` = daily close panel; signal dates `sig` (step 1);
`pct[T, i]` = contextualized SMAD percentile (step 4).

1. **Signal dates.** `sig` = the last trading day present in `px`
   for each calendar month:
   `px[px.notna().any(axis=1)].groupby(index.to_period("M")).tail(1)`,
   sorted/unique, tz-naive ns. On the current cache: 382 months,
   1995-01-31 → 2026-10-09 (the final "month" is the partial October
   2026, whose last present day is the panel end, 2026-10-09; its
   weights earn nothing in-sample). These labels are identical to
   `trading_calendar.month_end(px, "last")` labels (§8).
2. **10-day MA.** `ma10 = px.rolling(10, min_periods=10).mean()` on
   daily closes. The MA at a signal date **includes that day's
   close** — the paper's end-of-month reading.
3. **Raw SMAD.** `smad = px / ma10`, sampled at signal dates:
   `smad_m = smad.reindex(sig)`.
4. **Contextualized SMAD (A1/A2).** For each name, over the trailing
   12 month-end SMAD readings **including the current one**
   (`rolling(12, min_periods=12)`), the percentile of the current
   reading with average-rank tie handling:
   `pct = (count(w < v) + 0.5 · count(w == v)) / 12`, where `v` is
   the current reading and `w` the 12-reading window. `pct ∈ (0, 1]`;
   NaN until 12 monthly SMADs exist. Low `pct` = price far *below*
   its 10d average relative to the stock's own year (oversold);
   high `pct` = far *above* (overbought).
5. **Eligibility (pre-filter).** At T, `prow = pct[T]` with NaNs
   dropped. If `len(prow) < 100`, the month is **skipped** (step 8).
6. **PIT filter.** `cand = prow ∩ members_on("sp500", T)`. If
   `len(cand) < 100`, the month is skipped.
7. **Decile sort.** Rank `cand` by `pct` ascending (low = oversold
   first). `d = max(1, len(cand) // 10)`. Longs = first `d` names;
   shorts = last `d` names. Ties are broken by ticker (alphabetical):
   the sort is a stable sort on (`pct`, ticker) — the percentile is
   quantized to multiples of 1/24, so the decile cutoff almost always
   falls inside a tie group (mean ~35 names share each extreme across
   the 371 signal months; added 2026-11-18, fix/smad-stable-sort, see
   §9). (Measured on the current run: `d`
   ranges 13–49, median ≈ 29 per leg.) Picks are stashed in
   `algo._picks[T] = {"long": [...], "short": [...]}`.
8. **Weights.** Monthly frame `B_m` (rows = signal dates, columns =
   all panel tickers, 0.0 default): `smad_ls` sets longs
   `+0.5/d`, shorts `−0.5/d`; `smad_longonly` sets longs `+1.0/d`.
   After the loop, **all-zero rows are dropped** — so a skipped
   month (steps 5–6) does not trade to cash: when `B_m` is expanded
   to daily (step 9), the previous month's book forward-fills
   through it. (On the current cache no month after the first
   signal is skipped: 370 signals from 382 signal dates — the 12
   non-signals are 11 warmup months (Jan–Nov 1995, percentile NaN,
   step 4) plus Dec 1995 (1995-12-29), which has a valid percentile
   panel (285 names) but is skipped at step 6 (PIT filter) because
   data/membership/sp500.csv coverage begins 1996-01-01 —
   members_on("sp500", "1995-12-29") returns 0 names vs 471 on
   1996-01-02, so candidates = 0 < 100.)
9. **Daily expansion.** `start` = first surviving `B_m` row
   (1996-01-31). The daily price frame is sliced to `px[start:]`;
   `B_d = B_m.reindex(daily index).ffill().fillna(0.0)` reindexed to
   the panel columns. `B_d` is **decision-date aligned**
   (Convention A): the row stamped T is the book decided at T's
   close; there is **no inner shift** on B.

## 6. Accounting

- `X_d` = daily gross returns per name on the sliced frame:
  `px.pct_change(fill_method=None) + 1`, NaN → 1.0. A name with a
  missing price (pre-listing, post-delisting, gap) therefore
  contributes a 0 return on NaN days — including trading flat after
  its last panel price (the §3 coverage caveat lives here).
- `AlgoResult(X_d, B_d)` computes portfolio returns with the single
  internal `B.shift(1)`: weights decided at close T earn from
  T+1's return. Equity = `cumprod(r)` (`res.equity`), starting at
  the first signal date, 1996-01-31, n = 7,723 days on the current
  cache. 0 bp costs in both modes.
- Headline stats convention: `utils_plotting.compute_stats`
  (calendar-year CAGR; Sharpe from daily equity returns) — the same
  convention as the sandbox validation and the recalibration ledger.
- **Turnover (measured, root build):** mean one-way turnover per
  monthly rebalance 0.89 of the book → ≈ **10.7×/year** one-way
  (re-measured 2026-11-18 under the tie-break; was 0.90 / 10.8× on
  the quicksort legs). At 10 bp one-way that is ≈ 1.1 pp/yr of drag
  against the L/S mode's 5.06% gross CAGR — costs are first-order here. (The
  sandbox docstring's "~0.5×/year" was an annualization artifact
  of its harness — daily-mean weight change × 12 — and is corrected
  in the root file's DRAWDOWN ANATOMY.)
- Long/short note: `smad_ls` B is dollar-neutral (net ≈ 0, gross
  exactly 1.0 every day — asserted in the CI test). Runner-side FIFO
  tax stats clip negative weights to 0, so they describe the long
  leg only and are not meaningful for the book as a whole.

## 7. Panel contract / warmup

- Class declares `PIT_MANAGED_UNIVERSE = True` and
  `SELF_LOADING = True`: the runner's panel is ignored (the runner
  supplies an SPY placeholder); `Algo.prepare_panel` returns the
  runner panel untrimmed for this class under either exemption.
  `run(S=None)` ignores `S`, self-loads the panel via
  `ensure_cache`, and delegates to `run_daily_direct`.
  `PRICE_TYPE = "absolute"` (the class overrides `run`, so the
  base-class conversion path is not used).
- The strategy's own contract is **compute-then-trim on the full
  panel**: the 10-day MA, the month-end SMADs, and the 12-month
  percentile are all computed on the complete 1995→ panel; only the
  output (B, X, equity) is sliced to start at the first signal,
  1996-01-31. Trimming before computing would destroy the warmup.
- Warmup: 11 months (Jan–Nov 1995) are percentile warmup — the
  12-month percentile is NaN until 12 monthly SMAD readings exist
  (each needing 10 daily closes). Dec 1995 (1995-12-29) has a valid
  percentile panel (285 names) but is skipped at step 6 (PIT
  filter) because data/membership/sp500.csv coverage begins
  1996-01-01 — members_on("sp500", "1995-12-29") returns 0 names
  vs 471 on 1996-01-02, so candidates = 0 < 100. First signal is
  therefore 1996-01-31. No weights exist before it (no zero-filling
  through warmup — the output frame simply starts there).
- Diagnostics stashed by the run: `algo._picks` (per-signal long/
  short lists), `algo._pct` (the monthly percentile panel),
  `algo._sig_dates`, `algo._first_signal`.

## 8. Promotion plumbing vs the sandbox build (what changed, exactly)

1. **Data load:** sandbox built `REPO_ROOT` from its
   `research/sandbox/` depth and read the same
   `data/sp500_prices.parquet` via `ensure_cache`; root keeps the
   `ensure_cache` call (same file, same registration — §4) with
   root-depth `REPO_ROOT`. Plus explicit `datetime64[ns]`
   normalization at load (the parquet index already parses as ns —
   a no-op safeguard, per the Oct 17 convention).
2. **Month-end labels — audited, already compliant, NO change:**
   AGENT_PROCEDURES §2.2 requires last-trading-day month-ends. The
   commshock/iqrmom sandboxes in this promotion batch used calendar
   `resample("ME")` labels and needed the `trading_calendar.month_end`
   fix; **this sandbox did not** — it already derived signal dates
   as the last trading day present in the panel
   (`groupby(to_period("M")).tail(1)`, §5 step 1). Prototype check
   before the root file was written (current cache): 382 signal
   months, all present in the panel index, 0 on a weekend, every
   one the last trading day of its month, and the label set
   **identical** to `trading_calendar.month_end(..., "last")`
   labels — while 113 of 381 calendar month-ends differ from a
   signal date. The signal-date code is carried over verbatim; no
   conversion was applied and no number moves for this reason.
   (The `resample("ME")` in the sandbox validation helpers only
   compounds daily returns into calendar months for the spread
   test; it never sets a signal date. The full validation harness
   remains in the sandbox file.)
3. **Registry hygiene:** `from_registry` copies the mode dict
   (`.copy()`) **and** the nested `tickers` dict (the sandbox copied
   only the top level; its `__init__` re-copied tickers, so no bug
   manifested — the root makes the §2.6 pattern explicit).
   `SELF_LOADING = True` added alongside the sandbox's
   `PIT_MANAGED_UNIVERSE = True` (strategy_valueboom.py precedent
   for the pair; both are declare-then-use exemptions and the class
   does self-load). `run()`'s panel argument gained a `None`
   default. A slim `__main__` (per-mode stats via
   `compute_stats`) replaces the sandbox's full `run_validation()`
   harness, which stays in the sandbox file as the record.
4. **Documentation correction (no logic):** the annual-turnover
   figure in DRAWDOWN ANATOMY is corrected from the sandbox's
   ~0.5×/yr artifact to the properly measured ~10.7×/yr (§6)
   (re-measured 2026-11-18 under the tie-break; was 10.8×/yr on the
   quicksort legs).
5. Nothing else: formulas, windows, thresholds, deciles, leg
   weights, the PIT filter, the skip rule, and the 0 bp accounting
   are byte-for-byte the sandbox logic (verified by the identical
   §9 numbers at promotion; §9 now carries the re-baselined column).
6. **Deterministic decile sort (2026-11-18, fix/smad-stable-sort,
   post-promotion fix):** the §5 step-7 sort is now a stable sort by
   (`pct`, ticker) — ties broken alphabetically — instead of the
   default quicksort. The decile legs, and therefore the headline
   numbers, moved: see the re-baselined column in §9 and the
   re-baselined drawdown episodes in §10. No rule, threshold,
   universe, or rebalance change; the sort key is unchanged.

## 9. Validation

The paper's abstract publishes no headline numbers, so validation
is **structural**, exactly as in the sandbox build:

- **(a) Spread sign test** (sandbox `run_validation()`, monthly
  low-minus-high spread of `smad_ls`): annualized mean **+5.17%/yr**,
  **t = 4.51** over the full window → negative predictability
  CONFIRMED (the contrarian spread pays).
- **(b) Subperiod decay** matches the paper's pattern: spread CAGR
  +9.69% (1996–2007) → +3.32% (2008–2012) → +1.25% (2020) →
  +0.77% (2021–2026).
- **(c) Incrementality vs `strategy_streversal.monthly_ls`** (same
  universe, same cadence, both contrarian; 141 shared months): OLS
  of the SMAD spread on the streversal spread gives alpha
  **+2.54%/yr**, beta +0.24, R² 0.141, corr +0.38 → SMAD is a
  distinct characteristic, not a re-labeling of short-term reversal.

**Standalone numbers** (`compute_stats` convention; S&P 500 PIT,
gross, 1996-01-31 → 2026-10-09, n = 7,723 days, 370 signals):

| Mode | Sandbox (ledger) | Root build 2026-10-22 | Re-baselined 2026-11-18 |
|---|---|---|---|
| smad_ls | 5.10% / 0.70 / −14.10% | **5.10% / 0.70 / −14.10%** | **5.06% / 0.69 / −14.88%** |
| smad_longonly | 19.78% / 0.92 / −53.92% | **19.78% / 0.92 / −53.92%** | **20.26% / 0.94 / −56.04%** |

Identical at promotion, as expected — §8 items 1–5 list no change
that can move a number. The sandbox baseline was re-run immediately
before promotion on the current cache and reproduced its ledger
numbers exactly; the root `__main__` then reproduced them again.

Re-baseline 2026-11-18 (fix/smad-stable-sort, §8 item 6): the decile
sort is now a stable sort by (`pct`, ticker) instead of the default
quicksort — the quantized percentile ties (mean ~35 names share each
extreme across the 371 signal months) were ordered differently across
numpy versions (pandas-3 adjudication: smad_ls −0.87pp,
smad_longonly −1.24pp vs the pandas-2 baseline). The re-baselined
numbers (third column) are on the same cache/window. The §9 (a)–(c)
spread / decay / incrementality figures are the pre-fix sandbox
measurements, not re-run under the tie-break. Runner re-verification
of the new numbers is pending (disk-quota-blocked Nov 18).

**Runner accounting:** `smad_ls`/`smad_longonly` return a real
`AlgoResult` whose equity is by construction `cumprod` of the
runner-formula returns (`B.shift(1) · (X − 1)` summed across names);
the CI test asserts `res.equity == res.r.cumprod()` and the
gross/net weight invariants. Scoped library-runner validation is
run by the coordinator after promotion; its output lands in
`data/final_summary_report.strategy_smad.csv`.

## 10. Drawdown anatomy (observed, full-history run)

- **smad_ls worst — dot-com unwind:** peak 2000-09-25 → trough
  2001-04-03, **−14.88%** (the mode's MaxDD), recovered 2001-09-20.
  The short-overbought leg bled as extended mega-cap tech kept
  ripping while the long-oversold leg held value traps: SMAD fades
  salient moves, and at a bubble top the salient move is the start
  of a persistent repricing — the fade is early and the short leg
  carries the pain.
- **smad_ls second — 2011–13 grind:** peak 2011-11-30 → trough
  2013-06-20, −12.15%, recovered 2016-06-24. A slow multi-year
  risk-off bleed (euro-crisis aftermath into the 2013 taper tantrum):
  persistent repricing defeats the snap-back, so the fade keeps paying
  out month after month. The third-deepest ls drawdown is the
  still-open 2025–26 melt-up: peak 2025-02-21 → trough 2026-02-23,
  −11.96%, not yet recovered at 2026-10-09 — same mechanism (the
  overbought decile kept winning); consistent with the §9 subperiod
  decay.
- **smad_longonly worst — GFC:** peak 2008-05-20 → trough
  2009-03-05, **−56.04%** (the mode's MaxDD), recovered 2010-03-01.
  A real-information selloff: the percentile stayed pinned in the
  bottom decile while financials repriced permanently — the
  long-oversold leg caught falling knives with no short offset.
  The long-only mode is a crash-magnifier.

## 11. Maintenance

Modifying this strategy's logic, thresholds, universe, rebalance
cadence, or data sources MUST update, in the same change: this spec
(§§2–8), the file's 7-section docstring, the CI test if any asserted
number moves, and the paper-map rows' `results_comparison` if the
validation story changes. The contextualization choice (A1:
percentile-within-own-12m, A2: including-current) is the
load-bearing assumption — if the full paper is ever read and the
sort turns out to be on RAW SMAD, the SOURCE block, §5, and the
sort key must change together, and the incrementality verdict must
be re-run. Stale docs are worse than no docs — mark "needs review"
rather than leaving wrong numbers.
