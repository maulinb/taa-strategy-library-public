# strategy_iqrmom — Dynamic Momentum: IQR Return-Dispersion Timing (Liu et al., 2025)

Builder-grade implementation spec. Source of truth for the code:
`strategy_iqrmom.py` (root). Sandbox original (record):
`research/sandbox/sandbox_strategy_iqrmom.py`.

## 1. Source

- **Paper:** Liu, Zhang, Zhang & Zhao (2025), "Dynamic Momentum
  Strategies: Return Dispersion and Predictability", SSRN 5287301,
  posted 13 Jun 2025, 71 pages.
  https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5287301
  Paper PDF on file: `docs/literature/Liu_Paper_MomentumStrategies.pdf`.
- **Replication status:** LABELED RECONSTRUCTION. The build was made
  from the paper's abstract / dossier summary, not the full text:
  the paper's exact timing rule (thresholds vs continuous scaling)
  is not in the abstract, so the scaler in §5 step 9 is **our labeled
  step rule**, not a verified paper rule. The paper reports no
  headline CAGR/Sharpe in the abstract — validation is structural
  (§9), not a numbers match.
- **Paper claims (from the abstract):** elevated cross-sectional
  return dispersion (IQR) signals recession-to-recovery transitions
  and predicts momentum crashes/reversals; the dynamic strategy is
  OOS-validated across 52 international markets, "substantially
  outperforming established predictors".
- **Promotion:** 2026-10-22 at Maulin's direction (the
  promote-genuinely-work set), after the recalibration ledger marked
  the sandbox build VALIDATED (structural), no fix needed. Promotion
  changes were plumbing only — data via `ensure_cache`, `SELF_LOADING`
  / `DATA_SOURCES`, per-mode `tickers` dicts, `from_registry` copy,
  datetime64[ns] normalization, and the last-trading-day month-end
  label correction (§8) — no rule, threshold, or universe changes.

## 2. Modes

| Mode | Timed | Meaning |
|---|---|---|
| `iqrmom_ls` | No | 12-1 momentum long/short deciles, dollar-neutral, no overlay. The **control**: every validation claim is timed-vs-this. |
| `iqrmom_ls_timed` | Yes | The identical base book, with each month's weights multiplied by the IQR step scaler (§5 step 9). Headline mode. |

Registry: `IQRMOM_MODE_REGISTRY` in `strategy_iqrmom.py`, aliased as
`MODE_REGISTRY`. Both modes share every parameter except `timed`.

### Per-mode parameters — `iqrmom_ls`

| Parameter | Value |
|---|---|
| timed | False (scaler never applied; gross exposure = 1.0 every day) |
| tickers.universe_panel | `sp500_ohlcv.parquet` (universe = the panel's columns, §3) |
| momentum formula | `me[t-1] / me[t-12] − 1` on month-end closes (§5 step 2) |
| deciles | long: mom ≥ Q90; short: mom ≤ Q10 (of the filtered sort) |
| leg weights | longs sum +0.5, shorts sum −0.5, equal-weighted within leg |
| bad-print filter | exclude if any \|daily return\| > 0.50 in trailing 252 trading days |
| min names to form a book | 50 (else the month is flat, §5 step 7) |
| IQR window / history | 21 days / 60 months — computed but **not used** in this mode |
| first rebalance | month period ≥ 2016-01 (first: 2016-01-29) |
| costs | 0 bp |
| cash | none (uninvested = 0 weight; no cash ticker) |

### Per-mode parameters — `iqrmom_ls_timed`

Identical to `iqrmom_ls` except:

| Parameter | Value |
|---|---|
| timed | True |
| scaler (on IQR percentile p, §5 step 9) | p ≤ 0.80 → ×1.0; 0.80 < p ≤ 0.90 → ×0.5; p > 0.90 → ×0.0 |
| scaler warmup | p is NaN before the 2020-01-31 rebalance → no scaling (book = control) until then |

## 3. Universe and ticker roles

- The universe is **the columns of the price panel**
  (`data/sp500_ohlcv.parquet`, `Close` field): 786 tickers on the
  current cache. There is no fixed ticker list and no membership
  file — per-mode `tickers = {"universe_panel": "sp500_ohlcv.parquet"}`
  records where the universe comes from.
- Eligibility at a rebalance date T is data-driven (§5 step 7): a
  name needs month-end closes at T−1 and T−12 months (else its
  momentum is NaN and it drops out of the sort) and must pass the
  bad-print filter. Names enter/leave as their panel history starts
  and ends. On the current panel the sort holds ~700 names
  (median 70 names per decile leg; max 76).
- **Survivorship caveat (labeled, not fixed):** the panel is the
  repo's union panel of S&P 500 names, not a point-in-time membership
  reconstruction. This is the paper-vs-build universe gap recorded
  in the sandbox build; the strategy is a labeled reconstruction of
  the timing overlay on a canonical momentum test bed, not a
  PIT-exact replication of the paper's 52-market test.

## 4. Data

- One file: `data/sp500_ohlcv.parquet` — MultiIndex columns
  `(field, ticker)`; only the `Close` field is read. Current cache:
  2015-01-02 → 2026-10-09, 2,961 trading days, 786 tickers.
- Builder: `data/pull_ohlcv.py`, already registered in
  `data/ensure_cache.py` as `"sp500_ohlcv.parquet": "pull_ohlcv.py"`
  (no new registration was needed for this promotion). The strategy
  calls `ensure_cache("sp500_ohlcv.parquet")` at load (inside
  `_load_panel()`, called by `run()`).
- Panel assembly (`_load_panel`): `Close` slice → float, sorted,
  duplicate index rows dropped (first kept), index normalized to
  `datetime64[ns]`. No forward-filling: NaNs stay NaN and are handled
  by the signal rules (§5).

## 5. Signal pipeline (monthly, month-end closes only)

Notation: `closes` = daily Close panel; `me` = month-end frame from
`trading_calendar.month_end(closes, "last")` — the
`resample("ME").last()` **values** labeled by the **last trading day**
present in each month (§8). All steps below are per rebalance month T
in `me`.

1. **Month-end frame.** `me` has one row per calendar month, labeled
   by its last trading day (e.g. Jan 2016 → 2016-01-29).
2. **Momentum.** `mom[T] = me[T−1] / me[T−12] − 1` (element-wise over
   tickers; T−k = k rows back in `me`). This is the formation return
   the code computes and the build calls "12-1": the return from the
   month-end 12 months before T to the month-end 1 month before T
   (11 monthly intervals, skipping the most recent month). Do not
   "fix" this to a 12-interval formula without re-validation — the
   validated numbers in §9 are for this formula.
3. **Bad-print filter (labeled, ours).** Daily returns
   `rets = closes.pct_change()`; `bad[t] = max over the trailing
   252 trading days (min_periods=252) of 1[|rets| > 0.50]`,
   month-end sampled like `me`. At T, a name is excluded if
   `bad_m[T] ≥ 0.5` (i.e. any such day in its trailing 252d). Where
   `bad_m[T]` is NaN (insufficient daily history) the code fills 0 —
   the name is **kept**.
4. **Dispersion.** Daily 21-day returns `r21 = closes / closes.shift(21) − 1`,
   month-end sampled (`r21_m`). `IQR[T] = Q75(r21_m[T, :]) − Q25(r21_m[T, :])`
   across tickers (pandas `quantile(axis=1)`, NaNs skipped). The IQR
   series starts 2015-02-27 (first month with a 21-day return).
5. **IQR percentile.** `iqr_pct[T]` = fraction of the trailing 60
   monthly IQR values **including T** that are ≤ IQR[T]
   (`rolling(60, min_periods=60).apply(lambda x: (x <= x.iloc[-1]).mean())`).
   First valid value: **2020-01-31** (the 60th monthly IQR).
6. **Rebalance set.** All month-ends whose month **period** is
   ≥ 2016-01. First rebalance: 2016-01-29. (The final row on the
   current cache is the partial month 2026-10-09; its weights are
   stamped that day and earn nothing inside the sample.)
7. **Sort.** `m = mom[T]` with NaNs dropped, then the bad-print
   filter applied. If fewer than 50 names remain, the month is
   skipped: the month's row in the monthly weights frame stays all
   0.0, which (via step 10) makes the book **flat** from that
   month-end — it does not carry the previous book. (Never triggered
   on the current panel: ~700 names pass every month.)
8. **Decile book.** `lo = Q10(m)`, `hi = Q90(m)` (pandas quantile of
   the filtered sort). Longs: `m ≥ hi`; shorts: `m ≤ lo` (inclusive
   thresholds, so ties can push a leg slightly past 10%). Longs get
   `+0.5 / n_long` each; shorts `−0.5 / n_short` each. Net weight 0,
   gross 1.0 before scaling.
9. **IQR scaler (timed mode only; LABELED — our rule, not verified
   as the paper's).** If `iqr_pct[T]` is NaN, no scaling (the book
   stands). Otherwise multiply the month's whole weight row by
   1.0 (p ≤ 0.80), 0.5 (0.80 < p ≤ 0.90), or 0.0 (p > 0.90).
   Observed on the current run, of the 82 rebalance months with a
   valid percentile (2020-01-31 onward): 55 months at 1.0×, 15 at
   0.5×, 12 at 0.0×. The 0.0× rebalances: 2020-01-31, 2020-03-31,
   2020-04-30, 2020-05-29, 2020-11-30, 2021-02-26, 2022-01-31,
   2022-10-31, 2023-01-31, 2025-02-28, 2026-02-27, 2026-06-30.
10. **Daily weights B.** The monthly weights frame is reindexed to
    the daily panel index with forward-fill, remaining NaNs filled
    0.0, then sliced to start at the first rebalance date
    (2016-01-29). B is **decision-date aligned** (Convention A): the
    row stamped T is the book decided at T's close; there is **no
    inner shift** on B. The runner (and §6) applies the single
    `shift(1)`.

## 6. Accounting

- `X` = daily gross returns per name (`pct_change + 1`, NaN → 1.0 so
  a name's first panel day contributes a 0 return), on B's index.
- Portfolio daily return: `Σ_i B[i, t−1] · (X[i, t] − 1)`; equity =
  `cumprod(1 + port)` with day-1 port = 0 (equity starts at 1.0 on
  2016-01-29). 0 bp costs in both modes.
- Sharpe = mean/std of daily equity returns × √252 (sample std, as
  in the `__main__` block). CAGR uses 252 days/year over the equity
  length.
- Long/short note: B is dollar-neutral (net ≈ 0, gross = scaler ∈
  {0, 0.5, 1.0}). Runner-side FIFO tax stats clip negative weights
  to 0, so they describe the long leg only and are not meaningful
  for the book as a whole — disclosed here, as in the file docstring
  deviations.

## 7. Panel contract / warmup

- Class declares `SELF_LOADING = True`: the runner's panel is
  ignored (the runner supplies an SPY placeholder); prices self-load
  via `ensure_cache` (§4). `Algo.prepare_panel` therefore returns
  the runner panel untrimmed for this class, by the base-class
  SELF_LOADING exemption.
- The strategy's own contract is **compute-then-trim on the full
  panel**: all indicators (12-month momentum, 252-day bad-print
  window, 60-month IQR percentile) are computed on the complete
  2015→ panel, and only the **output** (B, X, equity) is sliced to
  start at the first rebalance date, 2016-01-29. Trimming the panel
  before computing would destroy exactly the warmup those windows
  consume.
- No weights are emitted before 2016-01-29 (no zero-filling through
  warmup). Zero-weight stretches **after** the start are real
  decisions: the timed mode at scaler 0.0 (251 days at gross 0 on the
  current run), or a skipped <50-name month (§5 step 7; never
  triggered on current data).
- `run()` also stashes `self._iqr` / `self._iqr_pct` (the monthly
  IQR and its percentile) for diagnostics; the CI test asserts the
  percentile's first valid date.

## 8. Promotion plumbing vs the sandbox build (what changed, exactly)

1. **Data load:** sandbox read
   `os.path.join(REPO, "data", "sp500_ohlcv.parquet")` directly;
   root reads `ensure_cache("sp500_ohlcv.parquet")` (same file, same
   builder registration — §4). Plus duplicate-index dropping and
   datetime64[ns] normalization at load.
2. **Month-end labels (the only change that moves numbers):**
   sandbox used `resample("ME")` — month-end **values** labeled with
   **calendar** month-ends. With those labels, a signal computed
   from a Friday close was stamped Sunday and only entered the
   daily ffilled B on Monday, taking effect (after the accounting
   shift) on Tuesday — one trading day late for the ~30% of months
   ending on a weekend, violating the §2.2 last-trading-day rule.
   Root uses `trading_calendar.month_end(..., "last")`: identical
   values, labels moved to the last trading day present. The
   rebalance month set is unchanged — the start filter is on the
   month period (≥ 2016-01), which keeps Jan-2016 (2016-01-29)
   that a naïve `>= 2016-01-31` label filter would have dropped.
   Measured effect (§9): +0.12pp CAGR (control), +0.13pp (timed).
3. **Registry hygiene:** `from_registry` copies the mode dict
   (`.copy()`); per-mode `tickers` dicts added; `DATA_SOURCES`
   declared (`parquet: ["sp500_ohlcv.parquet"]`, all else empty);
   `SELF_LOADING = True` on the class; the instance keeps a copied
   `self.config`.
4. Nothing else: formulas, thresholds, windows, deciles, leg
   weights, the scaler, the <50 rule, and the 0 bp accounting are
   byte-for-byte the sandbox logic.

## 9. Validation

The paper's abstract publishes no headline return numbers, so
validation is **structural**, exactly as in the sandbox build:

- **Check (1) — predictability:** the control book's monthly return
  in high-IQR months (top quintile) is 0.30% vs 0.41% in normal
  months (sandbox measurement): high dispersion predicts worse
  momentum, as the paper claims. Direction PASSES.
- **Check (2) — the overlay helps:** timed beats control on CAGR,
  Sharpe, **and** MaxDD in both builds (tables below). PASSES.
- **Check (3) — mechanism, timed book in high-IQR months:** 0.74%/mo
  vs 0.50%/mo normal (sandbox measurement): the scaler sidesteps
  the bad months rather than predicting positive ones.

**Sandbox build** (calendar month-end labels; 2016-02-01 → 2026-10-09
effective, n = 2690d):

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| iqrmom_ls | 3.39% | 0.31 | −24.47% |
| iqrmom_ls_timed | 5.67% | 0.58 | −21.59% |

**Root build** (last-trading-day labels; 2016-01-29 → 2026-10-09,
n = 2691d; standalone `__main__`, 2026-10-22, current cache):

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| iqrmom_ls | 3.51% | 0.32 | −24.14% |
| iqrmom_ls_timed | 5.80% | 0.59 | −21.32% |

The delta between the two tables is the §8 item-2 label correction
alone (reproduced by prototype before the root file was written:
identical signal values, labels only). The sandbox baseline was
re-run immediately before promotion and reproduced its ledger
numbers exactly (3.39/0.31/−24.47 and 5.67/0.58/−21.59).

**Runner accounting:** the CI test (`tests/test_iqrmom.py`) asserts
the runner formula `(B.shift(1) · (X − 1)).sum(axis=1)` reproduces
each mode's standalone equity to <1e-9 relative — B/X are the
runner's inputs with no synthetic encoding needed (both modes are
0 bp, so there is no cost term to encode). Scoped library-runner
validation is run by the coordinator after promotion; its output
lands in `data/final_summary_report.strategy_iqrmom.csv`.

## 10. Drawdown anatomy (observed, root build)

- **Timed worst — 2016-02-01 peak → 2017-01-17 trough, −21.32%,**
  recovered 2019-08-08. Inherited from the control: the scaler had
  no 60-month percentile history yet, so the timed book **was** the
  control through this whole grinding post-2015 momentum bleed.
- **Control worst — 2020-03-30 peak → 2021-03-08 trough, −24.14%,**
  recovered 2022-11-02. The COVID crash plus the Nov-2020
  vaccine-rotation momentum crash (control Nov 2020: −8.7%, its
  worst month of the episode). The timed book sat at 0× at the
  Jan/Mar/Apr/May-2020 rebalances and finished calendar-2020 at
  +20.0% vs the control's +2.1% — the paper's designed regime.
- **Jan-2023 reversal:** both modes −8.1% that month (timed 2023:
  −9.1% vs control −7.2% for the year). The scaler's 0× was set at
  the 2023-01-31 rebalance — **after** the reversal month it was
  reacting to. A reversal completed inside one month is not dodged
  by a month-end signal; that is the overlay's known cost.

## 11. Maintenance

Modifying this strategy's logic, thresholds, universe, rebalance
cadence, scaler, or data sources MUST update, in the same change:
this spec (§§2–8), the file's 7-section docstring, the CI test if
any asserted number moves, and the paper-map rows'
`results_comparison` if the validation story changes. Stale docs are
worse than no docs — mark "needs review" rather than leaving wrong
numbers.
