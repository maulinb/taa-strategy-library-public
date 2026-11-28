# strategy_momentum2 — Momentum 2.0 (Murtazin / AlgoEdge, 2026)

Builder-grade implementation spec. Source of truth for the code:
`strategy_momentum2.py` (root). Sandbox original (record):
`research/sandbox/sandbox_strategy_momentum2.py`.

## 1. Source

- **Source:** Ayrat Murtazin, AlgoEdge Insights, "Momentum 2.0:
  Two Fixes for the Oldest Strategy in Quant", published
  Oct 19, 2026, updated Nov 12, 2026.
  https://algoedgeinsights.beehiiv.com/p/momentum-2-0-two-fixes-for-the-oldest-strategy-in-quant
  Page copy + full-page PDF: `docs/literature/web/algoedge-momentum2/`
  (`source.md`, `paper-page.md`, `paper-page.pdf`).
- **Replication status:** VALIDATED. The rule as implemented
  reproduces the article's published table to within 0.2pp on
  every metric, including the 2009 crash replay, subperiod
  Sharpes, and the current (Aug 2026) holdings, 10/10 on both
  legs (§9).
- **The two fixes:** Fix 1 (residual momentum) follows Blitz,
  Huij & Martens (2011); Fix 2 (volatility scaling) follows
  Barroso & Santa-Clara (2015). The article combines both on
  industry portfolios.
- **Not a duplicate:** root `strategy_indmomrm.py` is Grobys
  et al. (2018) risk-managed industry momentum on the French
  **48** panel — plain 12-1 total-return signal + vol scaling,
  NO residual score, quintile legs. Different rule, different
  universe, untouched. Root `strategy_idiomom.py` is residual
  momentum on individual stocks (quarantined, issue #42) —
  different universe, untouched.
- **Promotion:** 2026-11-18, at Maulin's direction (issue
  #173). Promotion changes are plumbing only (§8) — no rule,
  threshold, or universe changes.

## 2. Modes

| Mode | Signal | Vol scaling | Meaning |
|---|---|---|---|
| `mom2_classic` | classic (total-return 12-1) | no | The article's baseline industry momentum. The **control**: every validation claim is fixes-vs-this. |
| `mom2_resid` | residual | no | Fix 1 only (Blitz-Huij-Martens residual score). |
| `mom2_volscale` | classic | yes | Fix 2 only (Barroso-Santa-Clara 12% target). |
| `mom2` | residual | yes | **Headline mode.** Momentum 2.0: both fixes. |

Registry: `MOMENTUM2_MODE_REGISTRY` in `strategy_momentum2.py`,
aliased as `MODE_REGISTRY`. Modes are never collapsed — each
mode is its own row everywhere.

### Per-mode parameters — `mom2_classic`

| Parameter | Value |
|---|---|
| signal | `classic` (formation sum of total excess returns) |
| volscale | False (exposure ≡ 1.0) |
| tickers.universe | `french49` (French 49 VW panel, §3) |
| selection | top 10 long / bottom 10 short by score (§5 step 4) |
| leg weights | longs +1.0 total, shorts −1.0 total, equal-weight within leg (gross 2.0) |
| costs | 0.1% × turnover on held weights (§6) |
| cash | none (dollar-neutral book; net weight 0) |
| first holding month (current caches) | 1963-08 |

### Per-mode parameters — `mom2_resid`

Identical to `mom2_classic` except:

| Parameter | Value |
|---|---|
| signal | `residual` (formation sum of residuals ÷ trailing residual std, §5 step 3) |
| first holding month (current caches) | 1963-08 |

### Per-mode parameters — `mom2_volscale`

Identical to `mom2_classic` except:

| Parameter | Value |
|---|---|
| volscale | True — exposure = min(2.0, 0.12 / trailing-12m realized vol of the unscaled book), §5 step 6 |
| first holding month (current caches) | 1964-08 (the vol window consumes the first 12 holding months) |

### Per-mode parameters — `mom2`

Identical to `mom2_classic` except:

| Parameter | Value |
|---|---|
| signal | `residual` |
| volscale | True (same scaler as `mom2_volscale`, applied to the residual book's own unscaled returns) |
| first holding month (current caches) | 1964-08 |

Shared rule parameters (all modes): N_LONG = N_SHORT = 10;
GROSS = 2.0; BETA_WINDOW = 36 (min_periods 24);
FORM_LOOKBACK = 11; VOL_TARGET = 0.12; VOL_WINDOW = 12;
VOL_CAP = 2.0; COST = 0.001 per unit of turnover.

## 3. Universe and ticker roles

- Universe = the **49 Kenneth French value-weighted industry
  portfolios** (columns of the monthly panel, §4): Agric,
  Food, Soda, Beer, Smoke, Toys, Fun, Books, Hshld, Clths,
  Hlth, MedEq, Drugs, Chems, Rubbr, Txtls, BldMt, Cnstr,
  Steel, FabPr, Mach, ElcEq, Autos, Aero, Ships, Guns, Gold,
  Mines, Coal, Oil, Util, Telcm, PerSv, BusSv, **Hardw**,
  **Softw**, Chips, LabEq, Paper, Boxes, Trans, Whlsl, Rtail,
  Meals, Banks, Insur, RlEst, Fin, Other (column names as in
  the cache file). 49 = the 48-industry list with Comps split
  into Hardw (hardware) and Softw (software).
- Per-mode `tickers = {"universe": "french49"}` records the
  role (per-algorithm ticker-role convention): the universe
  is a data panel, not a ticker list. There is no cash
  ticker — the book is dollar-neutral (net 0, gross 2.0 ×
  vol-scale exposure).
- Eligibility is data-driven: an industry is ranked in a
  decision month once its score is defined (formation window
  fully observed; for the residual score, ≥24 months of beta
  history). Industries with NaN scores are excluded from
  that month's ranking (the short leg counts from the bottom
  of the *valid* ranking).

## 4. Data

- `data/french_49_industry_vw_monthly.parquet` — monthly VW
  returns of the 49 industries, **decimals**, French
  sentinels (−99.99/−999) stored as NaN, month-start index
  (name `yyyymm`). Current cache: 1926-07 → 2026-09,
  1,203 rows × 49 cols, 202609 CRSP vintage.
  Builder: `data/pull_french_49_monthly.py`, registered in
  `data/ensure_cache.py` as
  `"french_49_industry_vw_monthly.parquet": "pull_french_49_monthly.py"`.
  The strategy calls `ensure_cache(...)` inside
  `_load_panel()`. The builder reproduces the
  sandbox-validated file bit-for-bit (verified at promotion:
  max abs diff 0.0 on all 56,079 shared cells).
  **Never substitute the 48-industry panel** — different
  universe (Comps unsplit) and different format contract
  (percent, raw sentinels); every validated number moves.
- `data/french_ff5_monthly.parquet` — Fama/French 5 factors
  monthly (percent), 1963-07 → 2026-08. Only `Mkt-RF` and
  `RF` are used. Builder: `data/pull_french_panels.py`,
  already registered in `data/ensure_cache.py`. FF5's start
  (1963-07) bounds the strategy's history; its end
  (2026-08) bounds the last holding month.
- Load (`_load_panel`): industry panel read as-is; a guard
  converts percent → decimal only if max|value| > 5 (never
  fires on the builder's decimals file; protects against a
  future percent-format refresh, converting once, never
  twice). FF5 ÷ 100. Industry excess returns
  `X = ind − RF` (row-wise); market excess `m = Mkt-RF`;
  both aligned on the index intersection.

## 5. Signal pipeline (monthly, month-start labels)

Notation: `X` = industry excess returns (49 cols), `m` =
market excess return; decision month `d`; holding month
`h = d + 1` (the next index row).

1. **Load.** As §4. The panel runs 1963-07 → 2026-08 after
   the FF5 intersection.
2. **Beta (residual modes).** For each industry:
   `beta_i = cov(X_i, m) / var(m)` over the trailing 36
   months (min_periods 24), then `.shift(1)` — beta for
   decision month `d` uses data through `d`. Residuals:
   `Z_i = X_i − beta_i · m` (beta aligned by month; the
   shifted beta makes Z's row `t` use beta known at `t`).
3. **Scores (indexed by decision month `d`).**
   - classic: `score = X.rolling(11).sum().shift(1)`.
   - residual: `score = Z.rolling(11).sum().shift(1) /
     Z.rolling(36, min_periods=24).std().shift(1)`.
   Formation convention (docstring D1): relative to the
   **holding** month `h`, the formation is months
   `h−12..h−2` (11 months, skip the most recent). In
   decision-month indexing that is exactly
   `rolling(11).sum().shift(1)`. The article's printed
   `shift(2)` is a 12-2 formation in decision indexing and
   does NOT reproduce its numbers (classic 7.98%/0.53/
   −47.16%, mom2 8.93%/0.66/−24.54%); `shift(1)` reproduces
   every published figure (§9). Do not "fix" this.
4. **Sort and legs.** At decision month `d`: rank the valid
   scores descending. Longs = rank ≤ 10; shorts = rank >
   (n_valid − 10). Decision weights `w_dec[d]`: longs
   +0.1 each (+1.0 total), shorts −0.1 each (−1.0 total),
   all other industries 0.
5. **Unscaled holding return.** `r_hold[h] = Σ_i w_dec[d,i]
   · X[h,i]`, computed as `(w_dec * X.shift(-1)).sum(axis=1)
   .shift(1)`. Rows where the book is empty contribute 0
   via the skipna sum but are NaN-masked downstream by the
   warmup (the returns series is used from its first valid
   month; see §7).
6. **Vol scale (volscale modes).** On the mode's own
   unscaled series: `past_vol[h] = rolling(12).std(r_hold)
   .shift(1) × √12`; `scale[h] = min(2.0, 0.12 / past_vol[h])`
   (no lower clip). `scale[h]` uses unscaled returns through
   `h−1` = decision month `d` — known at the decision, no
   lookahead. Gross holding return `r_gross[h] = r_hold[h]
   × scale[h]`; held weights `w_held[h] = w_dec[d] ×
   scale[h]`. Non-volscale modes: `r_gross = r_hold`,
   `w_held = w_dec.shift(1)`.
7. **Costs and net return.** `turnover[h] = Σ_i |w_held[h,i]
   − w_held[h−1,i]|` (the first held month is charged the
   full build: `turnover = Σ|w_held|`). Net return:
   `r_net[h] = r_gross[h] − 0.001 × turnover[h]`.
8. **Outputs.** `returns` = `r_net` from its first valid
   month; `equity = cumprod(1 + returns)`. Decision weights
   `weights = w_dec` (all panel months; zero rows during
   warmup), held weights `weights_held = w_held`.

## 6. Accounting

- Monthly convention throughout: the strategy's `_stats`
  reports ann = mean × 12, vol = std × √12 (sample std),
  Sharpe = ann / vol, CAGR from the equity span
  (`equity_end ** (12/n) − 1`), MaxDD on the monthly equity
  curve.
- **Runner accounting (synthetic encoding):** the library
  runner recomputes returns from B/X with no per-month cost
  term, so `run()` returns a synthetic single-column B/X —
  B = 1.0 on `"MOMENTUM2"`, X = 1 + `r_net`, indexed by
  holding month, **plus a leading flat row** at the month
  before the first holding month (X = 1.0) so the runner's
  `B.shift(1)` reproduces the standalone net equity exactly
  (trinitypub / etfrot / prometheustrend precedent). The CI
  test asserts max abs diff < 1e-9 between the B/X-rebuilt
  returns and `res.returns` (the leading row rebuilds to
  0.0). The real per-industry weights are `res.weights`
  (decision) and `res.weights_held` (held, vol-scaled).
- Long/short note: the book is dollar-neutral (net ≈ 0,
  gross = 2.0 × scale ∈ [0, 4.0]). Runner-side FIFO tax
  stats are computed on the synthetic B and are not
  meaningful for this strategy — disclosed here, as for the
  other synthetically-encoded library books.

## 7. Panel contract / warmup

- Class declares `SELF_LOADING = True`: the runner's panel
  is ignored; data self-loads via `ensure_cache` (§4).
- The strategy's own contract is **compute-then-trim on the
  full history**: betas, formation sums and the vol window
  are computed on the complete 1963→ monthly frame, and
  only the outputs are sliced — `returns` starts at the
  first month the held book and its cost are defined
  (1963-08 for the unscaled modes, 1964-08 for the volscale
  modes, whose scaler needs 12 prior unscaled months). No
  weights are emitted as positions before the first valid
  score (warmup decision rows are all-zero; no zero-filled
  returns — the returns series simply starts later).

## 8. Promotion plumbing vs the sandbox build (what changed, exactly)

1. **Data location + ensure_cache.** The sandbox read the
   49 panel from `research/sandbox/data/` and FF5 from the
   repo data dir, both by raw path. Root loads both via
   `ensure_cache` from `data/` (§4); new builder
   `data/pull_french_49_monthly.py` registered, cache file
   gitignored like the other French monthly panels.
2. **Runner interface.** The sandbox `run()` returned an
   `AlgoResult` whose `equity` was the GROSS B/X accounting
   (the runner would have printed gross, unscaled numbers).
   Root returns `Momentum2Results` with the synthetic
   single-column B/X of §6 (net returns reproduced exactly),
   plus `returns`, `equity`, `weights`, `weights_held`,
   `stats`. `run()` accepts and ignores the runner's panel
   argument (the sandbox raised if one was passed).
3. **Registry hygiene.** Registry renamed
   `MOMENTUM2_MODE_REGISTRY` (bare `MODE_REGISTRY` kept as
   an alias); `from_registry` copies the mode dict
   (`.copy()`) and the nested `tickers` dict, and the
   instance keeps the copy as `self.config`; `DATA_SOURCES`
   declared (`parquet: ["french_49_industry_vw_monthly.parquet",
   "french_ff5_monthly.parquet"]`, all else empty);
   `SELF_LOADING = True` on the class.
4. **Docstring.** WHERE TO FIND RESULTS updated from the
   sandbox's "no row / no spec / no PDF" placeholders to the
   promoted locations; D2 updated for the registered
   builder; RUNNER ENCODING paragraph added to SOURCE. All
   rule documentation (D1, D3–D5, validation tables,
   drawdown anatomy) carried over verbatim.
5. Nothing else: formations, ranking, leg weights, beta and
   vol windows, the 12% target, the 2.0 cap, the scale
   timing, and the 0.1% turnover cost are the sandbox logic
   verbatim — the root standalone prints the sandbox's
   validation table exactly (§9).

## 9. Validation

Article window (Aug 1968–Aug 2026, after 0.1% costs,
`python3 strategy_momentum2.py` — identical output from the
sandbox and root builds):

| Mode | ann | vol | Sharpe | MaxDD | Published |
|---|---|---|---|---|---|
| mom2_classic | 7.05% | 15.87% | 0.44 | −56.15% | 7.1% / 15.9% / 0.44 / −56% |
| mom2_resid | 7.97% | 13.23% | 0.60 | −37.68% | 8.0% / 13.2% / 0.60 / −38% |
| mom2_volscale | 8.23% | 13.97% | 0.59 | −37.67% | 8.4% / 14.0% / 0.60 / −38% |
| mom2 | 9.91% | 13.58% | 0.73 | −23.97% | 10.1% / 13.6% / 0.74 / −24% |

- **2009 replay:** Mar–Dec 2009 ours classic −44.62% /
  resid −24.16% / volscale −19.97% / mom2 −12.10% vs
  published −45% / −24% / −20% / −12%. April 2009 classic
  −35.83% (article: −36% in a single month).
- **Subperiod Sharpes (mom2 vs classic):** 2000–26 ours
  0.52 vs 0.19 (pub 0.53 vs 0.19); 2010–26 ours 0.56 vs
  0.38 (pub 0.57 vs 0.38); 2016–26 ours 0.41 vs 0.18
  (pub 0.42 vs 0.18).
- **Holdings:** decided end-Jul 2026, held Aug 2026 —
  longs Soda/Drugs/Steel/Mach/ElcEq/Gold/Mines/Hardw/Chips/
  LabEq, shorts Food/Fun/Clths/MedEq/Telcm/PerSv/BusSv/
  Softw/Rtail/Fin — match the article's Aug-2026 list
  10/10 on both legs.
- **Full-history runner rows** (scoped `--strategy
  strategy_momentum2` trial on the promotion branch, all 4
  modes OK, 0 omitted; net of costs): classic 1963-07→
  2026-08, CAGR 5.89% / Sharpe 0.38 / MaxDD −56.15% /
  Vol 15.61%; resid CAGR 7.10% / 0.56 / −37.68% / 12.80%;
  volscale 1964-07→2026-08, CAGR 7.59% / 0.54 / −37.67% /
  14.01%; mom2 CAGR 9.39% / 0.70 / −23.97% / 13.39%.
  CAGR and MaxDD match the standalone engine to ≤0.01pp
  (the runner span includes the leading flat month, hence
  5.89 vs the standalone 5.90). The runner's Sharpe is the
  library-wide CAGR/Vol convention (`taa_common.metrics`,
  proposal #34) — NOT the arithmetic mean/std Sharpe the
  article and the standalone `_stats` report (full-history
  standalone: classic ann 6.99% / Sharpe 0.45, resid 7.71% /
  0.60, volscale 8.32% / 0.59, mom2 9.90% / 0.74). The
  article-window validation above uses the paper
  convention, as it must.
- **Runner accounting:** §6 — asserted in
  `tests/test_momentum2.py` (B/X rebuild max diff
  1.1e-16). Trial note: a FILE_FILTER selection was tried
  first and cannot run in a sparse worktree — the runner's
  up-front cache prebuild (skipped only in `--strategy`
  mode) dies on the first unrelated missing cache
  (bamlh0a0hym2_full.csv, offline mode); the §4.2 step-3b
  `--strategy` scoped mode is the equivalent runner path
  and is what was run.

## 10. Drawdown anatomy (observed, mom2, article window)

- **Worst:** peak 1982-07 → trough 1985-01, −23.97%,
  recovered 1986-06. A grinding early-80s drawdown (worst
  month Jan 1985 −11.58%), not a single crash — residual
  momentum kept picking the wrong industries through the
  Volcker disinflation while the vol scaler stayed near
  full size in a low-vol grind. Lesson: vol scaling
  protects against crashes, not against slow signal decay.
- **Second:** peak 2008-06 → trough 2011-01, −23.80%,
  recovered 2012-07. The GFC momentum crash and its long
  tail — Apr 2009 −11.05% is the fourth-worst month; the
  residual fix cut Mar–Dec 2009 to −12.10% (vs classic
  −44.62%) but the strategy still spent 2009–2010 digging
  out. Lesson: the fixes blunt the crash; they do not
  erase it.
- **Third:** peak 2016-01 → trough 2017-12, −19.10%,
  recovered 2018-08. A two-year sideways grind with no
  clean industry trends; momentum bled slowly. Lesson: in
  trendless regimes the strategy pays turnover costs for
  no edge.
- Common thread: the worst episodes are grinding,
  multi-year affairs — the vol scaler caps single-month
  damage (worst month −12.77% vs classic's −35.83% in
  Apr 2009) but cannot manufacture trends.

## 11. Maintenance

Modifying this strategy's logic, thresholds, universe,
rebalance cadence, vol scaling or data sources MUST update,
in the same change: this spec (§§2–8), the file's 7-section
docstring, the CI test if any asserted number moves, and
the paper-map rows' `results_comparison` if the validation
story changes. Stale docs are worse than no docs — mark
"needs review" rather than leaving wrong numbers.
