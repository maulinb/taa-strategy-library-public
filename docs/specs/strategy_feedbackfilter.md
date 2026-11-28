# strategy_feedbackfilter — Feedback-Loop Filter on Weekly Momentum (DelphiAlpha, 2026)

Builder-grade implementation spec. Source of truth for the code:
`strategy_feedbackfilter.py` (root). Sandbox original (record):
`research/sandbox/sandbox_strategy_feedbackfilter.py`.

## 1. Source

- **Site / author:** DelphiAlpha (Substack newsletter),
  "How Market Feedback Loops Affect Alpha", published 2026-10-13.
  https://delphicalpha.substack.com/p/research-how-market-feedback-loops
- **Capture:** `docs/literature/web/delphialpha-feedback-loops/source.md`
  — spec excerpts, the published results, and an explicit list of
  what the post does **not** specify. The post is a newsletter page;
  there is no PDF. A companion construction post exists but is
  paywalled (checked 2026-10-23), so every construction detail the
  main post omits is a labeled choice here (§2, deviations (b)–(d),
  (h) in the file docstring).
- **Replication status:** LABELED RECONSTRUCTION, grade
  **PARTIAL-positive**. The post fully specifies the *filter* (the
  three conditions and the liquidity-rank construction) but never
  specifies the *base book's* construction (breadth of the tails,
  per-name sizing, vol target, trend threshold, rebalance weekday).
  The paper-relative claim (the filter's Sharpe delta and its
  mechanism) replicates; the paper's absolute levels do not, for
  named reasons (§9) — do not quote the paper's 0.34 → 0.49 as this
  implementation's results.
- **Published claims (the post's own numbers):** S&P 500 stocks,
  2006–2026, **current** index members (author-disclosed
  survivorship), net of 10 bps round-trip: multi-lookback base net
  Sharpe 0.34 → filtered 0.49; MA-crossover variant 0.21 → 0.35;
  positive in 14–17 of 20 years; t-stats 1.5–2.4. Mechanism:
  positions that push under low liquidity underperform by ≈36–41
  bps the following week (stocks/ETFs) vs ≈7 bps (futures). Stated
  non-results: no effect on ETFs; negative on futures/currencies.
  **No CAGR or MaxDD is published — Sharpe only.**
- **Promotion:** 2026-10-23, at Maulin's approval, after a
  second-look audit (sandbox commit `00e312f`) re-checked the build
  line by line and found no bug (the level gap is window +
  survivorship + unspecified construction — §9). Promotion changes
  vs the sandbox build are plumbing only (§8). §4.4 review history:
  independent review FAIL on three blocking spec defects (the
  liquidity-rank gloss contradicted the pandas average-tie
  semantics; the four zero-division guards were unstated; the clip
  was wrongly claimed ranking-invariant) → all fixed, plus six
  nice-to-have corrections → independent re-review PASS (no
  blocking findings).

## 2. Modes

| Mode | Filter | Meaning |
|---|---|---|
| `feedbackfilter_base` | OFF | Control: multi-lookback weekly momentum, decile L/S. Needed to measure the overlay's delta — the paper's claim is relative. |
| `feedbackfilter_filtered` | ON | The paper's rule (headline mode): base book + feedback-loop filter + renormalization (deviation (g)). |

Registry: `FEEDBACK_MODE_REGISTRY` in `strategy_feedbackfilter.py`,
aliased as `MODE_REGISTRY`. The two modes share every parameter
except `filtered`.

### Per-mode parameters — `feedbackfilter_base`

| Parameter | Value |
|---|---|
| filtered | False |
| tickers.universe_panel | `sp500_ohlcv.parquet` (universe = panel columns, §3) |
| momentum lookbacks | 20 / 60 / 120 / 250 trading days (sum of simple returns) |
| vol window | 20d rolling std of daily returns, annualized ×√252 |
| vol target | 0.15 (a positive constant scale on raw weights) |
| single-name clip | raw weights clipped to [−0.05, +0.05] BEFORE the decile quantile is taken — load-bearing, not ranking-invariant (§5 step 4) |
| tails | deciles: longs = raw_w ≥ 90th pct, shorts = raw_w ≤ 10th pct of that Friday's scored names |
| weights | longs +0.5/n_longs each, shorts −0.5/n_shorts each (gross 1.0, net 0) |
| min scored names | 50 (else the Friday produces an all-zero week — never triggered on current data) |
| bad-print mask | name masked at t if any \|daily ret\| > 0.50 in trailing 252d |
| rebalance | weekly, every Friday present in the panel index |
| warmup gate | first rebalance = first Friday ≥ panel row 252 (0-based) |
| costs | 0 bp (10 bp sensitivity in §9) |

### Per-mode parameters — `feedbackfilter_filtered`

Identical to `feedbackfilter_base` except:

| Parameter | Value |
|---|---|
| filtered | True |
| trend strength | \|ret20 / (20d std of daily rets × √20)\| > 1.0 |
| liquidity score | mean of two trailing-252d percentile ranks (Amihud \|ret\|/(Vol×Close); range (High−Low)/Close), pandas average-tie rank semantics with a full-252-non-NaN window required (§5 step 7); low liquidity = score > 2/3 |
| push | sign(5d return) == sign(20d return) |
| filter action | zero any held name meeting all three conditions at the rebalance Friday |
| renormalization | after zeroing, rescale the long side to +0.5 gross and the short side to −0.5 gross (deviation (g), §8) |

## 3. Universe and ticker roles

- **Universe:** the columns of `data/sp500_ohlcv.parquet` — 786
  tickers on the current cache: the repo's point-in-time S&P 500
  ever-member panel (each name trades only over its own valid
  history). A name is scored at Friday T only when every input
  exists: endpoint prices at all four momentum lags, 20 consecutive
  non-NaN returns (vol20/t-stat), and a defined bad-print mask —
  the mask is row-count-based (defined from panel row 251 onward,
  regardless of NaNs inside its window, §5 step 1). This replaces
  the paper's *current*-member universe (deviation (a)) — the
  paper's levels are flattered by survivorship, ours are not.
- **Roles:** there are no tradable legs outside the panel. Per-mode
  `tickers = {"universe_panel": "sp500_ohlcv.parquet"}` records
  where the universe comes from. No cash asset: weeks are always
  fully invested long/short (gross 1.0) once rebalancing starts —
  the only all-zero week the code can emit is the §2 min-names
  fallback, which never fired on current data (B is invested on
  100% of days, max gross exactly 1.000).

## 4. Data

- `data/sp500_ohlcv.parquet` — MultiIndex columns `(field, ticker)`;
  fields read: `Close`, `High`, `Low`, `Volume`. Current cache:
  2015-01-02 → 2026-10-09, 2,961 trading days, 786 tickers. Builder
  `data/pull_ohlcv.py`, already registered in
  `data/ensure_cache.py` (`"sp500_ohlcv.parquet": "pull_ohlcv.py"`).
  The strategy loads it via `ensure_cache("sp500_ohlcv.parquet")`;
  no new registrations were needed.
- Load: each field frame is float-cast, sorted by index, and its
  index normalized via `pd.to_datetime(...).tz_localize(None)
  .as_unit("ns")` to `datetime64[ns]` (repo convention). No
  de-duplication or column surgery — the four frames share the
  parquet's index as stored.
- `DATA_SOURCES = {"yahoo": [], "fmp": [], "fred": [],
  "parquet": ["sp500_ohlcv.parquet"], "csv": []}` and the class
  declares `SELF_LOADING = True`.

## 5. Signal pipeline (weekly)

Notation: `P` = closes, `H`/`L`/`V` = highs/lows/volumes, all daily
on the full panel index `idx` (2,961 rows). `rets = P.pct_change()`.

1. **Bad-print mask (f):** the code rolls the max over the
   *boolean* frame `( |rets| > 0.50 )` (rolling 252,
   min_periods 252): `bad[t, i] = 1` if any of the last 252 daily
   returns including t exceeded 0.50 in absolute value. NaN returns
   count as False toward the 252 and never trigger the mask by
   themselves. Masked names get NaN raw weight at t.
2. **Momentum:** `mom[t, i] = Σ_{lb ∈ {20,60,120,250}} (P[t,i]/P[t−lb,i] − 1)`
   (all four terms required; any NaN term makes the sum NaN).
3. **Vol:** `vol20[t, i] = std(rets[t−19..t, i]) × √252` — pandas
   rolling std, **sample std (ddof=1)**, requiring 20 non-NaN
   returns in the window (else NaN).
4. **Raw weights:** `raw_w = clip( (mom / 20) / vol20 × 0.15, −0.05, +0.05 )`,
   NaN where `bad > 0` or inputs are NaN. **Zero guard:** `vol20`
   values of exactly 0 are replaced by NaN before the division
   (a zero-vol name drops out; it does not become ±inf → ±0.05).
   **The clip is load-bearing for the deciles — do not skip it and
   do not rank `mom / vol20` directly:** `/20 × 0.15` is a positive
   constant and the clip is monotone, so the *ordering* is the
   ordering of `mom / vol20`, but the clip collapses every name
   past the cap to exactly ±0.05, creating a tie-mass at the cap.
   The tie-mass is material: on 32 of the 544 rebalance Fridays
   the step-6 90th-percentile threshold itself equals 0.05, and
   the panel-wide maximum share of scored names sitting at the
   +0.05 cap is 31.8% (2021-04-30). On those Fridays the long tail
   is the whole tie-mass at the cap (larger than a strict top
   decile of the unclipped ranking). Steps 4 and 6 must be
   applied in order: clip first, quantile the clipped values.
5. **Rebalance dates:** every date in `idx` with `dayofweek == 4`
   (Friday) that is ≥ `idx[252]`. On the current cache: 544 Fridays,
   first 2016-01-08, last 2026-10-09. A Friday holiday simply does
   not appear in `idx`, so that week rebalances on the next Friday
   present (no substitute weekday).
6. **Book construction at Friday T:** `w = raw_w.loc[T].dropna()`.
   If `len(w) < 50`, the week is left all-zero (cash) — never
   triggered on current data. Else `hi = w.quantile(0.9)`,
   `lo = w.quantile(0.1)` (pandas quantile, default **linear**
   interpolation); longs = names with `w ≥ hi`, shorts = names
   with `w ≤ lo` (boundary ties are all included, so tail sizes
   vary around 10% — and well past it when the §5 step-4 clip
   tie-mass sits on the threshold). Weights: longs `+0.5/len(longs)`,
   shorts `−0.5/len(shorts)`. Degenerate case (never on current
   data, 655–742 scored names per Friday): if `hi ≤ lo` a name
   could qualify for both tails; the code assigns longs first and
   the short assignment overwrites, so the name ends up short only.
7. **Filter (filtered mode only), all quantities at Friday T:**
   - `amihud = |rets| / (V × P)`; `range = (H − L) / P`.
     **Zero guards:** dollar volume `V × P` of exactly 0 is
     replaced by NaN before the Amihud division, and `P` of
     exactly 0 is replaced by NaN before the range division (the
     current panel has 205,207 zero-volume cells across 157
     tickers — unguarded, those days yield Amihud = inf or 0/0
     instead of NaN and poison the ranks differently).
   - `amihud_rank[t, i]` = pandas `rolling(252).rank(pct=True)` of
     the Amihud series: the **average rank** of the current value
     within the trailing 252 values including t, divided by the
     window count — ties share the average rank (a fully tied
     252-window returns 126.5 / 252 = 0.502, NOT 1.0; this is not
     "the fraction of the window ≤ the current value" when ties
     exist, and ties are live: Amihud is exactly 0 on 1.16% of
     non-NaN cells and range on 0.60%). The call requires **252 non-NaN values** in the
     window: a single NaN inside the trailing 252 makes the rank
     NaN (on 2026-10-09, 23 of 776 names with a valid Amihud that
     day have NaN rank for exactly this reason), and a NaN rank
     makes `liq` NaN → the `liq > 2/3` test False → the name is
     never filtered that week. Same construction for `range_rank`.
     `liq = (amihud_rank + range_rank) / 2`.
   - `ret20 = P/P.shift(20) − 1`; `tstat = ret20 / (std(rets, 20) × √20)`
     — same pandas sample std (ddof=1, 20 non-NaN required) as
     step 3; **zero guard:** a denominator of exactly 0 is replaced
     by NaN (tstat NaN → the strength test is False).
   - `ret5 = P/P.shift(5) − 1`.
   - A held name is filtered out iff `|tstat| > 1.0` AND
     `liq > 2/3` AND `sign(ret5) == sign(ret20)`, with `np.sign`
     semantics: sign(0) = 0, so ret5 = ret20 = 0 counts as a push,
     while any NaN sign makes the comparison False (not a push).
     Its weight is set to 0.
   - **Renormalization (deviation (g)):** each side is rescaled
     independently — surviving longs are multiplied to sum +0.5
     and surviving shorts to sum −0.5, each only if that side has
     survivors; a side the filter emptied entirely stays 0 (gross
     < 1 that week). Never triggered on current data (gross exactly
     1.0 on all 2,705 days, both modes). The paper says only
     "everything else is unchanged" — the no-renorm variant
     measures 2.84% / 0.32 / −23.26% (vs 3.34% / 0.34 / −24.12%
     renormalized): immaterial, kept as built.
   - `filter_rate` = (positions zeroed across all Fridays) /
     (positions held across all Fridays) = 8.6% on current data.
8. **Daily frames:** weekly weights are forward-filled onto the
   daily index (`reindex(idx, method="ffill")`, NaN → 0) and sliced
   to start at the first rebalance Friday. `X` is computed on the
   **full** panel first — daily gross returns of `P`
   (`pct_change + 1`, NaN → 1.0) — then sliced with the same
   slice, and only then clipped to [0.5, 1.5] (bad-print cap,
   deviation (f); the clip is elementwise so its position after
   the slice changes nothing). Compute-then-trim (§7) is the
   load-bearing order: X's first row holds the real gross returns
   vs the 2016-01-07 close, not 1.0 (it never enters the equity —
   the first portfolio row is 0 by the accounting shift — but a
   slice-first implementation returns a different X frame).
   Output rows: 2,705 (2016-01-08 → 2026-10-09), 786 columns each.

## 6. Accounting

- Portfolio daily return: `port[t] = Σ_i B[t−1, i] · (X[t, i] − 1)`;
  equity = `cumprod(1 + port)`, starting at 1.0 on 2016-01-08 (that
  day's return is 0 — B's first row is the first decision, stamped
  at that Friday's close; it earns from the next session). B is
  decision-date aligned with **no inner shift** (Convention A); the
  one-step shift lives in the accounting formula, and the runner's
  identical formula reproduces the equity exactly (max rel diff
  0.0 — asserted in the CI test).
- Costs: 0 bp in the headline run. At the paper's 10 bps round-trip
  the audit measured base 0.48% / 0.10 and filtered 1.64% / 0.20 —
  costs widen, not explain, the level gap to the paper.
- Standalone Sharpe = mean/std of daily equity returns × √252
  (sample std), standalone CAGR = `final^(252/n) − 1`. The runner
  uses `utils_plotting.compute_stats` (CAGR by calendar years,
  Sharpe = CAGR/vol) — on this build it prints base 1.71% / 0.14
  and filtered 3.34% / 0.29 from the identical equity (§9). The two
  Sharpe conventions must not be mixed.
- Turnover is high by construction (weekly full decile refresh);
  the file reports no turnover figure because the paper's claim
  does not turn on it and the runner's tax stats over a 786-column
  weekly L/S book are not meaningful — disclosed, as in sibling
  specs.

## 7. Panel contract / warmup

- Class declares `SELF_LOADING = True`: `run()` ignores the
  runner-supplied panel entirely and self-loads via `ensure_cache`.
  The class does **not** override `prepare_panel` — the runner
  panel is returned untrimmed by the base class's SELF_LOADING
  exemption (base-class behavior, not verifiable from this file
  alone). The constructor also passes `min_history_days = 282`
  (`LIQ_WIN + 30`) to `Algo.__init__`; it has no effect on this
  strategy's own computation, whose warmup gate is the §5 step-5
  Friday rule.
- The strategy's own contract is **compute-then-trim on the full
  panel**: every indicator (250d momentum, 252d bad-print and
  liquidity-rank windows) is computed on the complete 2015→ panel;
  only the outputs (B, X, equity) are sliced, to start at the first
  rebalance Friday (2016-01-08). Trimming the panel first would
  destroy exactly the warmup those windows consume and delay the
  first signal by up to a year.
- No weights exist before 2016-01-08 — no zero-filling through the
  warmup. The binding warmups are the 252-row rank window and the
  250d momentum lookback; the Friday gate (`idx[252]`) is what the
  code actually applies.

## 8. Promotion plumbing vs the sandbox build (what changed, exactly)

1. **Data load:** sandbox read `data/sp500_ohlcv.parquet` by path
   (via a `REPO` two-levels-up computation); root loads via
   `ensure_cache` (same bytes) and normalizes each frame's index to
   `datetime64[ns]`. Root `run()` reproduces the sandbox numbers
   exactly (§9).
2. **Registry hygiene:** per-mode `tickers` dicts added;
   `from_registry` copies the mode dict (S2.6) and reads
   `filtered`/`mode` from the copy; the constructor then re-reads
   the registry for its config. Precisely: the instance's
   `self.config` is a *shallow* copy of the registry entry (its
   nested `tickers` value is still the registry's dict object),
   while `self.tickers` is a fresh dict — mutation through
   `self.tickers` cannot leak into the registry. The sandbox
   aliased the registry entry outright.
3. **Declarations:** `DATA_SOURCES` added; `SELF_LOADING = True`
   added. No `ensure_cache` registrations were needed
   (`sp500_ohlcv.parquet` was already registered).
4. **Docs:** WHERE TO FIND RESULTS rewritten for the root
   locations; DRAWDOWN ANATOMY now carries the observed 2020
   episode (§10); the second-look audit paragraph and the
   wrong-signed cost correction are carried over verbatim from the
   sandbox docstring (commit `00e312f`).
5. Nothing else: formulas, thresholds, windows, the decile rule,
   the filter conditions, the renormalization (deviation (g)), the
   Friday cadence, and the 0 bp accounting are the sandbox logic,
   byte-for-byte in the computation path.

## 9. Validation

**Full window** (standalone `__main__`, current cache
2015-01-02 → 2026-10-09; output 2016-01-08 → 2026-10-09, n = 2,705):

| Build | Mode | CAGR | Sharpe | MaxDD | Filter rate |
|---|---|---|---|---|---|
| Sandbox | feedbackfilter_base | 1.72% | 0.20 | −27.62% | — |
| Sandbox | feedbackfilter_filtered | 3.34% | 0.34 | −24.12% | 8.6% |
| **Root** | feedbackfilter_base | **1.72%** | **0.20** | **−27.62%** | — |
| **Root** | feedbackfilter_filtered | **3.34%** | **0.34** | **−24.12%** | **8.6%** |

Root and sandbox agree to every printed digit. Runner-convention
stats on the identical equity (`utils_plotting.compute_stats`):
base 1.71% / 0.14 / −27.62%; filtered 3.34% / 0.29 / −24.12%
(Sharpe = CAGR/vol — not comparable to the standalone Sharpe).

**Vs the paper** — the paper publishes Sharpe only:

| Claim | Paper | Ours | Verdict |
|---|---|---|---|
| Base Sharpe | 0.34 (net, 2006–2026, current members) | 0.20 (gross, 2016–2026, PIT) | level does NOT replicate |
| Filtered Sharpe | 0.49 | 0.34 | level does NOT replicate |
| Filter delta | +0.15 | +0.14 | replicates |
| Mechanism (next-week shortfall of filtered names) | 36–41 bps | 18.7 bps (−16.1 signed vs +2.5 kept; n = 6,611 events) | same sign, ~half strength |
| Filter selectivity | selective by construction | 8.6% of positions | consistent |

**Why the levels differ (second-look audit, 2026-10-23):** (i)
window — cross-sectional momentum's Sharpe on our panel is −0.06
in 2016–2020 vs +0.45 in 2021–2026; the paper's average spans
2006–2026 including a stronger momentum decade our data cannot
test; (ii) universe — the paper's current-member panel carries
disclosed survivorship; (iii) construction — the post never
specifies the base book; five alternative readings (raw-sum
ranking 0.22/0.29, quintile tails 0.11/0.19, per-name vol-scaled
continuous 0.21/0.30, no bad-print filter 0.14/0.28, smoothed
liquidity ranks 0.27 filtered) all land in the same band on
2016–2026. Costs at the paper's 10 bps make ours worse (base
0.48% / 0.10, filtered 1.64% / 0.20). **Grade: PARTIAL-positive** —
the overlay is a real ~+0.1–0.15 Sharpe refinement with a verified
mechanism, sitting on a base that earned ~nothing over 2016–2020.

**Runner validation:** scoped run 2026-10-23
(`run_all_strategies.py --strategy strategy_feedbackfilter`,
throwaway branch per §4.2 step 3b; `strategy_gem4` and
`strategy_lazy` also re-run scoped as interference checks — all
OK, 0 omitted, exit 0). Recorded in
`data/final_summary_report.strategy_feedbackfilter.csv`:
base 1.71% / 0.14 / −27.62%, filtered 3.34% / 0.29 / −24.12%
(2016-01-08 → 2026-10-09; runner stats convention — MaxDD
identical to standalone, CAGR within 0.01pp, Sharpe is CAGR/vol).
RUN COMPLETENESS: 0 omitted (0 unexpected). The CI test
(`tests/test_feedbackfilter.py`) asserts the runner accounting
identity, the weight invariants (gross 1.0 / net 0 on invested
rows), the filter's selectivity and direction (filtered Sharpe >
base Sharpe), and determinism.

## 10. Drawdown anatomy (observed, root build)

- **COVID momentum reversal (worst, both books):** peak 2020-03-18
  → trough 2020-06-08; base −27.62%, filtered −24.12%. Not a
  one-day crash: a three-month bleed as leadership inverted, then
  a multi-year underwater grind — the base regained its 2020 peak
  only on 2026-05-11, the filtered book on 2025-06-02. The filter
  shaved depth (~3.5pp), not duration.
- **2026 chop (second episode):** peak 2026-06-22 → trough
  2026-07-29; base −9.81%, filtered −9.99% — the filter was
  marginally worse here; it trims push-weeks, not reversals.
- The 2022 joint bear is inside the long post-2020 recovery, not a
  separate episode on this book: calendar returns were dominated
  by the still-unrecovered 2020 drawdown.

## 11. Maintenance

Modifying this strategy's logic, thresholds, universe, rebalance
cadence, filter conditions or data sources MUST update, in the same
change: this spec (§§2–8), the file's 7-section docstring, the CI
test if any asserted number moves, and the paper-map rows'
results text if the validation story changes. Stale docs are worse
than no docs — mark "needs review" rather than leaving wrong
numbers.
