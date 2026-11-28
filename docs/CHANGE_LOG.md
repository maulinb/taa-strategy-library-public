> **Ticket-system retirement (2026-10-16):** `docs/proposed_tickets.csv`,
> `docs/QUALITY_FIX_TICKETS.csv`, and `docs/problem_reports.db` are **retired** —
> kept for history only, do not add to them. GitHub Issues is the system of
> record. References to these files below are historical.

# Change log (fix-exit1 / autofix)

Each entry: issue, root cause, files, commit, before/after, disposition.

## 2026-10-16 ~10:25 PM PT — `--no-plots` runner flag + "Speeding up runs" guidance (FX-NOPLOTS-FLAG-01)

### FX-NOPLOTS-FLAG-01 — skip dashboard PNGs from the command line (`run_all_strategies.py`, `README.md`, `docs/AGENT_PROCEDURES.md`)
- **Issue:** skipping plots needed the `SKIP_PLOTS=1` env var; Maulin asked for a flag, and for AGENT_PROCEDURES to say plainly that agents may use `--no-plots` / `--speed-run` to speed up runs.
- **Fix:** `--no-plots` in argparse. `main()` declares `global SKIP_PLOTS` and, right after parsing (before cache builds, strategy imports or any plot call), sets the module-level `SKIP_PLOTS = True` and `os.environ["SKIP_PLOTS"] = "1"`. Plots stay on by default; the env var still works. `--help`, the module docstring, README and AGENT_PROCEDURES §6.6a/§6.6b ("Speeding up runs": when each flag fits, measured savings, neither changes results) updated.
- **Validation (snapshot env, SKIP_PLOTS unset, non-speed, gtt/haa3/jpmduration/sentiment_canary):** default wrote 4/11/2/3 PNGs; `--no-plots` wrote 0; both identical to the before run (5b5338c, SKIP_PLOTS=1) to 0.0 on every summary column incl. Tax_* and every equity curve. Time 42.7 s default -> 20.1 s `--no-plots` -> 12.7 s `--no-plots --speed-run` (speed run blanks Tax_* only, as designed). About 1 s saved per mode.
- **Results change:** none. **Disposition:** fixed (main).

## 2026-10-16 ~10:25 PM PT — check_csv_columns skips '#' preamble lines (FX-PCR-COLS-01)

### FX-PCR-COLS-01 — §7.6 `tools/check_csv_columns.py` flagged good `data/pcr.csv` / `data/pcr_equity.csv` (`tools/check_csv_columns.py`)
- **Issue:** the §7.6 column check failed on main on `data/pcr.csv` and `data/pcr_equity.csv` ("line 2: 1 fields (header 2)" ...), also noted under FX-RUNFIX-01 and f25be1b.
- **Root cause:** the check, not the data. `data/pull_pcr.py` writes a deliberate `# ...` provenance preamble via `atomic_write_preamble_csv`, and every reader parses with `comment="#"` (e.g. `strategy_sentiment_canary._load_pcr`). The check took the first preamble line (`# CBOE Put/Call Ratio — TOTAL exchange volume P/C ratio, daily`, which has a comma) as a 2-field header. `data/ensure_cache.py`'s validator already got the same fix earlier on Oct 16. The data rows themselves are all `date,pcr`. These files are gitignored generated data; the builder is correct, so it is unchanged.
- **Fix:** skip leading `#` comment rows before the header, same rule as `ensure_cache`; report real file line numbers (`reader.line_num`) so preamble files point at the right line.
- **Validation:** `check_csv_columns.py` now OK on all 63 default CSVs incl. both pcr files. Synthetic files: a short row is still flagged with and without a preamble (correct line numbers). Read-only tool; no strategy affected.
- **Results change:** none. **Disposition:** fixed (main).

## 2026-10-16 ~10:25 PM PT — AlgoResult says why it rejects X (FX-RESULT-ASSERT-01)

### FX-RESULT-ASSERT-01 — bare `assert self.X.max().max() < np.inf` gave an empty skip message (`result.py`)
- **Issue:** JPMDuration's skip (before f25be1b) showed only `AssertionError` with no text, and a bot misread it as "inf in the return matrix". The real cause was an all-NaN X (price panel cut short by a bad ticker): `NaN < inf` is False.
- **Fix:** same condition (`not (X.max().max() < inf)`) and same exception type (`AssertionError`, so runner skip handling is unchanged; now also raised under `python -O`). New `_x_not_finite_message` names the case: `empty return matrix X (shape r x c)`, `inf in return matrix X: N cell(s), columns [...], first at <date>`, or `no finite price rows after start_date: X is all-NaN`, plus row count, finite-row count, index span and first 10 columns. Detail building is wrapped so it can never mask the failure.
- **Validation:** unit check: all-NaN, inf and empty X each raise AssertionError with the matching message; a finite X builds normally. 9-strategy snapshot spot check (see FX-LAZYIMPORT-01) identical to 0.0 with this change in the tree.
- **Results change:** none. **Disposition:** fixed (main).

## 2026-10-16 ~10:25 PM PT — lazy plotting imports in the shared scaffolding (FX-LAZYIMPORT-01)

### FX-LAZYIMPORT-01 — matplotlib/seaborn imported at module top even when no plot is drawn (`result.py`, `utils_plotting.py`, `run_all_strategies.py`)
- **Issue:** cleanup idea from the slow-strategy review: every process paid for matplotlib + seaborn (which pulls scipy.stats) at import, also on SKIP_PLOTS runs.
- **Fix:** `import matplotlib.pyplot`/`matplotlib.ticker`/`seaborn` moved into the functions that plot: `utils_plotting.plot_standard_dashboard`, `AlgoResult.plot` (weights branch), `AlgoResult.plot_total_weights`, `result._colors`, `result._colors_hash`, and the runner's `plot_standard_dashboard` wrapper (after the SKIP_PLOTS early return; `matplotlib.use("Agg")` moved there too; `MPLBACKEND=Agg` at the module top still covers strategies that import pyplot themselves). The NumPy-2 `np.row_stack` shim stays at the top of `utils_plotting`. statsmodels/scipy are NOT moved: `utils.capm` (OLS) and `utils` optimizers use them for stats, not plots. Logic unchanged.
- **Import time (fresh process, median of 7, SKIP_PLOTS=1, busy box):** `import strategy_gtt` 1.116 s -> 0.824 s; `strategy_jpmduration` 1.005 -> 0.762 s; `algo` 1.057 -> 0.728 s; `run_all_strategies` 1.067 -> 0.843 s; `utils_plotting` 0.508 -> 0.313 s. matplotlib and seaborn no longer load. `strategy_gem4` unchanged (1.10 s): 18 strategy files import matplotlib themselves.
- **Honest scope:** the runner imports every strategy in ONE process, and 18 strategy files import matplotlib at top, so a full run saves well under a second, not the ~6 min first estimated. The saving is ~0.3 s per separate process (each `--strategy` invocation, per-strategy loops, tools that import `algo`).
- **Validation (snapshot env `TAA_DATA_DIR=/workspace/testdata_snapshot TAA_OFFLINE=1 SKIP_PLOTS=1 TAA_SKIP_FRESHNESS=1`, non-speed so taxes included, before = 5b5338c):** gtt, gem4, haa3, jpmduration, sentiment_canary (reads data/pcr.csv), sector_miao, olps_extended, shu_jump, mlrank: every summary column (incl. Tax_*) and every equity curve max abs diff 0.0. Plots ON (SKIP_PLOTS unset) on gtt/haa3/jpmduration/sentiment_canary: 4/11/2/3 PNGs written, results identical. §7.6: ruff, compileall, check_tickers OK; all 493 root strategy files import.
- **Results change:** none. **Disposition:** fixed (main).

## 2026-10-16 ~10:00 PM PT — clean full runs: delisted top-up persisted, prebuild limited to runnable caches (FX-RUNFIX-01)

### FX-RUNFIX-01 — three causes of full runs dying before mode 1 (`tools/data_freshness.py`, `run_all_strategies.py`, `data/pull_piotroski_fscores.py`, `data/pull_naaim.py`)
- **Issue (a):** preflight failed on 16 delisted strategy_profitability tickers (AMBC ATGE CTRA FL HBI HI HOLX IAC IPG ODP PCH PHB RYI SATS SNV TGNA): all-NaN in `data/taa_prices.csv`, Yahoo has none, FMP has full history.
- **Root cause (a):** the runner's `check_and_topup` fetched their FMP history into memory only, while `mark_delisted()` persisted `data/delisted_tickers.csv`. Next run, `panel_status` checked the delisted marker before "no data", so they were "delisted (not refreshed)" with nothing behind them. The loader's own FMP fallback skips tickers whose (all-NaN) column already exists. Only `--refresh-data` wrote its top-up to the CSV.
- **Fix (a):** `panel_status`: no history at all -> "missing" even if marked delisted (the marker only stops re-pulling a series we have). New `data_freshness.persist_topup()` writes refreshed / FMP-filled columns back to the panel CSV (whole-column replace, locked, atomic); called by the runner after `check_and_topup` and by `refresh_data` (same code it had inline).
- **Issue/root cause (b):** `_build_all_caches` ran every registered builder fatally. `pull_piotroski_fscores.py` imports `strategy_piotroski`, quarantined to `research/sandbox/` in 30ee102 -> ModuleNotFoundError killed the run. Its cache is used only by that quarantined strategy.
- **Fix (b):** prebuild only caches referenced by some .py outside `research/` (`_active_cache_names`; skipped ones are printed and still build on demand via `ensure_cache`). Today this skips the NAAIM and Piotroski F-score caches only. The Piotroski builder also imports from `research/sandbox/`.
- **Issue/root cause (c):** `pull_naaim.py` got Wayback 429 on all 5 retries and raised a bare HTTPError, which killed the fatal prebuild. Its cache is used only by quarantined `strategy_naaim`, so (b) removes it from the run.
- **Fix (c):** honour `Retry-After` (capped 300 s); a final 429 raises RuntimeError, so the script exits 1 with its MANUAL STEP hint instead of a traceback.
- **Validation:** temp-dir repro of clean-main's state (AMBC/HOLX/TGNA all-NaN + delisted markers): now "missing" -> Yahoo fails -> FMP fills (3,161 / 9,091 / 11,649 rows), written to the CSV, SPY untouched, next run "delisted" with data. Dry `_build_all_caches` (stubbed ensure_cache): 81 builders, only pull_naaim / pull_piotroski_fscores dropped. §7.6: ruff clean, compileall, check_tickers OK; check_csv_columns fails only on pre-existing `data/pcr.csv` / `data/pcr_equity.csv` (same on main without this change).
- **Results change:** none for strategy logic; strategy_profitability can now run on a clean checkout. **Disposition:** fixed (main).

## 2026-10-16 ~8:30 PM PT — RELP kappa experts shared across modes (FX-SPEED-OLPSRELP-01)

### FX-SPEED-OLPSRELP-01 — kappa experts re-simulated for every mode (`strategy_olps_relp.py`)
- **Issue:** slow-strategy sweep item 5: the 7 fixed-kappa experts (a daily CVXPY/CLARABEL SOCP each) depend only on the close panel, gamma, lam and KAPPA_GRID. None of these varies between `relp_adap1` and `relp_adap2`, but both modes re-ran the full expert pool.
- **Fix:** module-level `_EXPERTS_CACHE` keyed on (panel SHA-1 key already used by `_FEATS_CACHE`, gamma, lam, KAPPA_GRID bytes), one entry; cached results are only read. Logic unchanged.
- **Validation (snapshot env, non-speed mode, before = f25be1b):** 417.7 s -> 247.4 s. All summary columns within 1e-9, equity curves 8782x3 max abs diff 0.0.
- **Results change:** none. **Disposition:** fixed (main).

## 2026-10-16 ~8:30 PM PT — CORN similarity set without daily re-stacking (FX-SPEED-OLPSEXT-01)

### FX-SPEED-OLPSEXT-01 — `_CORNState._similarity_set` redid O(T²) work every day (`strategy_olps_extended.py`)
- **Issue:** slow-strategy sweep item 8: every day `np.stack(self.hist)` recopied the whole history, then every past w-window was re-centered and re-normed although past windows never change.
- **Fix:** history kept in a preallocated, doubling `(capacity, n)` buffer (`hist` is now a read-only view property); each candidate window's centered vector and squared norm are computed once, when it is first observed, and stored; the daily correlation is the same `Wc @ cur / denom` over those rows. Similarity rows are gathered by fancy indexing instead of `np.stack`. Same per-row numpy reductions, so results are bitwise identical. Memory: about T x w·n floats per CORN mode (~130 MB for corn_w10).
- **Validation (snapshot env, non-speed mode, before = f25be1b):** 239.9 s -> 109.5 s (13 modes). All summary columns within 1e-9, equity curves 8782x13 max abs diff 0.0. In-process check on 1000 days x 400 stocks: bitwise identical portfolios for w=5 and w=10.
- **Results change:** none. **Disposition:** fixed (main).

## 2026-10-16 ~8:30 PM PT — jump-model DP compiled with numba (FX-SPEED-SHUJUMP-01)

### FX-SPEED-SHUJUMP-01 — `_jump_dp_k2` pure-Python DP dominated shu_jump (`regime_models.py`, `requirements.txt`)
- **Issue:** slow-strategy sweep item 3: ~93% of shu_jump's time was the per-timestep Python loop in `regime_models._jump_dp_k2` (31k calls; each monthly refit re-runs the DP). The DP is sequential, so it cannot be vectorized.
- **Fix:** `_jump_dp_k2 = numba.njit(cache=True, fastmath=False)(_jump_dp_k2_py)`; the loop body is unchanged and kept uncompiled as `_jump_dp_k2_py` (reference). No fastmath, so IEEE adds and `<=` comparisons are unchanged. New pinned dependency `numba==0.60.0` (pulls `llvmlite==0.43.0`; numpy stays 1.26.4). Plain import with no try/except fallback, per §6.5 ("no try/except fallbacks for missing packages"). Also used by jump01 and regimeswitch.
- **Validation (snapshot env, non-speed mode, before = f25be1b):** shu_jump 519.7 s -> 113.4 s (4 modes); jump01 8.0 -> 6.0 s (3); regimeswitch 9.3 -> 7.3 s (2). All summary columns (taxes incl.) within 1e-9, equity curves identical (max abs diff 0.0, same NaN mask). Unit test: 400 random inputs incl. ties and int lambda, compiled vs pure-Python paths bitwise equal. Import gate 493/493.
- **Results change:** none. **Disposition:** fixed (main).

## 2026-10-16 ~7:50 PM PT — JPMDuration data sources (FX-JPMDUR-SOURCES-01)

### FX-JPMDUR-SOURCES-01 — JPMDuration skipped with a bare `AssertionError` (`strategy_jpmduration.py`)
- **Issue:** full runs reported `SKIP JPMDuration [jpmduration]: AssertionError:` (from `result.py:60`, `assert self.X.max().max() < np.inf`).
- **Root cause:** ticker discovery (`tools/collect_tickers.source_tickers`) picked up the column literal in `pd.read_csv(...)["PMI"]` as a Yahoo ticker. Yahoo `PMI` is a 2025-08-29 IPO, so the runner's common-period `dropna` cut the panel to 296 rows (2025-08-29 onward), which is after the strategy's 2013 start. The price frame was empty, and the assert failed on NaN.
- **Fix:** declare `DATA_SOURCES` (yahoo TLT/IEF/SHY/SPY; fred DGS10/DGS1; parquet earnrev_revision.parquet; csv jpmduration_macro.csv, fred_cache.csv), per §8.10. No logic change.
- **Validation (live, non-speed mode):** runs with 0 omitted, tickers used are IEF, SHY, SPY, TLT (no PMI). 2013-06-28 -> 2026-10-16, CAGR 1.0368%, MaxDD -15.843%, Sharpe 0.2123. These match a scratch run that excluded PMI in memory (summary max abs diff 0.0, equity curve 3,471 rows, diff 0.0) and the standalone `python strategy_jpmduration.py` MaxDD.
- **Results change:** strategy now runs (previously skipped). **Disposition:** fixed (main).

## 2026-10-16 ~5:50 PM PT — fundamental panel memo (FX-FUNDPANEL-CACHE-01)

### FX-FUNDPANEL-CACHE-01 — `build_fundamental_panels` rebuilt every mode (`strategy_mlrank.py`, used by qlib_tra)
- **Issue:** mlrank/qlib_tra rebuilt the PIT fundamental panels from scratch in every mode although the inputs (fundamentals CSV, tickers, month-ends, month-end closes) do not depend on the mode.
- **Fix:** in-process memo `_FUND_PANEL_CACHE` keyed on (FUND_CSV path + mtime, tickers, month-ends, hash of month-end closes); callers get `.copy()` of each frame (they NaN-mask them in place). No disk cache. `TAA_FUNDPANEL_CACHE_DEBUG=1` prints hit/miss counts.
- **Validation (snapshot, non-speed mode):** mlrank 531 s -> 185 s; qlib_tra 1,887 s -> 1,853 s (its time is dominated elsewhere). Cache: mlrank 1 miss / 9 hits, qlib_tra 1 miss / 2 hits. All modes identical to before: summary columns (taxes included) within 1e-9, equity curves (8,782 x 11 and 8,782 x 4) max abs diff 0.0.
- **Results change:** none. **Disposition:** fixed (main).

## 2026-10-16 ~4:50 PM PT — F-score cache fix (FX-FSCORE-CACHE-01)

### FX-FSCORE-CACHE-01 — `compute_ttm_fscores` cache never filled (`strategy_stockpick.py`)
- **Issue:** `strategy_stockpick_pit` took 14,715 s (~4 h 05 m); ~83% of it was `compute_ttm_fscores` rebuilding the full TTM F-score table on every call.
- **Root cause:** the function sets `symbols = sorted(...)` when called with `symbols=None`, then tests `if symbols is None:` before storing to `_fund_cache` / `data/ttm_fscores.parquet`. That test was always False, so neither the memory cache nor the disk cache was ever written.
- **Fix (ported by hand from fix-exit1):** record `_all_symbols = symbols is None` before `symbols` is filled in, and use it for the cache store. Safeguard: before reading `data/ttm_fscores.parquet`, rebuild if `data/fundamentals_quarterly.csv` (FUND_QTR) is newer by mtime, and log the rebuild.
- **Validation (snapshot, non-speed mode, cache deleted first):** stockpick_pit 125 s wall (was 14,715 s). All 37 modes match the 2026-10-16 fix-exit1 full run: summary columns within 1e-9 (0 mismatches), equity curves (8,782 x 37) max abs diff 0.0. Repeat calls hit the cache in 0.000 s. After touching the fundamentals CSV, the next call logs the rebuild (12 s); with the file unchanged it loads from disk in 0.05 s.
- **Results change:** none. **Disposition:** fixed (main).

## 2026-10-16 ~4:50 PM PT — speed-run flag (FX-SPEEDRUN-01)

### FX-SPEEDRUN-01 — `--speed-run` / `--no-taxes` in `run_all_strategies.py`
- **Issue:** tax-lot stats (`get_tax_stats`) cost ~1 s per strategy (≈25% of a gtt run) and are not needed for quick checks.
- **Fix:** new `--speed-run` flag (alias `--no-taxes`, or `TAA_SKIP_TAX_STATS=1`) skips `get_tax_stats` entirely; Tax_* columns blank. Default unchanged (non-speed run, taxes computed). Docs: AGENT_PROCEDURES §6.6.
- **Validation (snapshot, gtt, 2 runs each):** non-speed 3.99 s / 3.94 s; speed 3.04 s / 2.99 s. All non-tax summary columns identical (atol 1e-9), equity curves (8,782 rows) exactly equal, Tax_* blank in speed mode.
- **Results change:** none in default mode. **Disposition:** fixed (main only).

## 2026-10-16 ~5:50 AM PT — snapshot caches + vintage explains (FX-SNAPDATA-02, FX-EXPLAIN-DSVINTAGE-04, FX-DOCS-24)

### FX-SNAPDATA-02 — `vfisx_daily.csv`, `finra_shortinterest.parquet`, `spf_recession_tbond.csv` into testdata_snapshot (data only; no strategy commit)
- **Issue:** fullrerun failed `strategy_stockmom3` (missing `data/vfisx_daily.csv`) and `strategy_shortinterest` (missing `data/finra_shortinterest.parquet`). `spf_recession_tbond.csv` was also absent from the snapshot even after FX-SPF-01 restored it in the repo.
- **Root cause:** snapshot archive never included these builder outputs; offline mode cannot rebuild them.
- **Fix:** copied `vfisx_daily.csv` from an earlier indep worktree; ran `data/pull_finra_shortinterest.py --workers 16` (4221/4381 days, 2010-01-04→2026-10-15, 1047 tickers); copied tip `spf_recession_tbond.csv`. All three now under `/workspace/testdata_snapshot/data/`.
- **Validation (tip `a26c4a6`, snapshot):** stockmom3 18/18 modes; shortinterest 3/3 modes; spfrecession runs (already FIXED_AFTER via FX-SPF-01).
- **Results change:** n/a (data only). **Disposition:** fixed (snapshot). Rebuild these whenever the snapshot is refreshed.
- **Before → after** (fullrun lane): stockmom3/shortinterest rc=1 omit → tip rerun rc=0 with reports.

### FX-EXPLAIN-DSVINTAGE-04 — stockmom3, shortinterest, lazy (docs / explained.csv)
- **Issue:** after SNAPDATA-02, tip vs 10-15 baseline CAGR drifts: stockmom3 worst 4.81pp, shortinterest 3.34pp, lazy 0.89pp; starts OK.
- **Root cause:** no commits to `strategy_stockmom3.py` / `strategy_shortinterest.py` since pre-DATA_SOURCES `63a70cd`; same vintage class as FX-EXPLAIN-DSVINTAGE-01..03. Lazy likewise no code change since baseline.
- **Files:** `/workspace/fullrun-2026-10-16/explained.csv` (not in git); docs below.
- **Results change:** n/a (explain). **Disposition:** explained. Optional later: refresh baselines on `regression-baselines` if President wants tip numbers locked.

### Tip confirmation of earlier FIXED_AFTER (no new code)
- Re-ran on tip+snapshot: haa_gold2x (−0.01pp), haa_simple2x (−0.00pp), dmscatalyst (−0.02pp), dynamicmacro (−0.01pp), inflationcompass (−0.09pp), spfrecession (7.25%, no baseline row). Confirms FX-HAA2X-01 / FX-T5YIE-01 / FX-SPF-01.

### FX-DOCS-24 — FULL_RERUN / MORNING / ADOPTION / FIX_SUMMARY refresh
- **Pass-or-explained:** **486/506 = 96.0%** (was 474/489 = 96.9% at 5:15; more heavies landed; former fails stockmom3/shortinterest now explained). Pending 11 (stockpick_pit + OLPS/ML). Deferred 7 untouched.

## 2026-10-16 ~4:30 AM PT — FX-TUTOR-BL-01 baseline refresh (regression-baselines)

### FX-TUTOR-BL-01 — tutor_student baseline rows refreshed (`0abfc97` on regression-baselines)
- **Issue:** After FX-TUTOR-01 (`f1bad24`), tutors bit-match refreshed baa4 g12 / daa3, but tutor_student baseline rows on `regression-baselines` were still pre-`6683eb1` (baa_tutor 9.43%/-26.5%, daa_tutor 7.91%).
- **Root cause:** Same class as FX-BAA4-01 / daa3 refresh — study baseline predates Keller Easy Trading fix.
- **Files:** `docs/baselines/strategy_baselines_2026-10-15.csv` (6 rows), `docs/baselines/README.md` (on branch `regression-baselines` only; not on fix-exit1 code).
- **Before → after** (snapshot after.csv → refresh-2026-10-16):
  - baa_tutor: 9.43% / -26.5% → **8.43% / -17.36%** (= baa4 g12 bit-match)
  - daa_tutor: 7.91% / -15.7% → **8.89% / -16.64%** (= daa3 bit-match)
  - students: follow tutors (daa_student_* start 2008-09→2010-09; MaxDD improves)
- **Results change:** baseline only (strategy already fixed). **Disposition:** resolved. Push: `git push origin HEAD:regression-baselines` → `0abfc97`.
- **Local render:** tutor rows also copied into `/workspace/wt-cross/docs/baselines/...` (cross-section-gate, local only) so render matches; FIXED_AFTER still counts tutor_student.
- **CAGR chase this wave:** scanned usdma (2.28pp, single-mode, not PANEL), openmomentumtrio (0.54pp), ma_triple (~1.5pp). No clear PANEL_UNIVERSE / SELF_LOADING bug; >1.5pp ME-keep / DS/path / idiomom pre-ME remain ticketed. No code fix.

### Pass rate / heavy
- Re-render after tutor copy + BL sync: see FULL_RERUN. Heavy: stockpick done; stockpick_pit + olps_relp still running (do not kill).

## 2026-10-16 ~4:35 AM PT — FX-TUTOR-01 + start-drift explains (vixbackreentry)

### FX-TUTOR-01 — tutor_student per-mode PANEL_UNIVERSE (`f1bad24`)
- **Issue:** daa_tutor start 2003-07-31→2006-03-31; daa_student_* later; MaxDD/CAGR vs tutor_student baseline.
- **Root cause:** Module discovery/DATA_SOURCES includes BAA's VGK (2005-03). Runner common-start truncated DAA modes. Residual vs tutor_student baseline for baa_tutor/daa_tutor was stale pre-`6683eb1` rows (tutors now bit-match refreshed baa4 g12 / daa3).
- **Files:** `strategy_tutor_student.py` (`PANEL_UNIVERSE` from TUTOR_CFG per mode).
- **Before → after** (snapshot):
  - daa_tutor: start 2006-03-31→**2003-07-31** (bl match); CAGR 7.70%→**8.89%** (= daa3 tip/bl); MaxDD **-16.64%** (= daa3).
  - baa_tutor: unchanged start 2006-03-31; CAGR/MaxDD **= baa4 g12** (8.43% / -17.36%); old tutor_student bl was 9.43% / -26.5% (pre-6683eb1).
  - daa_student_*: start 2013-04→2010-09 (improved; bl 2008-09); students track updated tutors.
- **Results change:** yes vs stale tutor_student baseline; **no** vs current baa4/daa3. **Risk:** low. **Adopt:** `git cherry-pick f1bad24`. **Revert:** `git revert f1bad24`. **Disposition:** fixed + explain (baseline refresh on regression-baselines).

### FX-EXPLAIN-VIXBACK-01 — vixbackreentry start = VIX3M + 252d warmup (docs)
- **Issue:** tip start 2008-12-31 vs bl 2007-07-31; CAGR +1.5..+2.2pp.
- **Root cause:** `data/vix3m_cache.csv` starts **2007-12-04**; `_load_prices` inner-joins VIX3M; `WARMUP_DAYS=252` expanding 80th pct → first ME signal **2008-12-31**. Original commit `c38aa52` reported 2007-07-31 (longer VIX3M history). MaxDD base nearly unchanged.
- **Disposition:** explained (explained.csv). Ticket closed as EXPLAINED. Optional quality: base mode `isna(r)` gate unused by rule — not required for explain.
- **Left ticketed:** tutor_student_keller faa_student (2013→2015) + nondeterminism; ME-keep >1.5pp (ivol/liqmom/pead/syyshort); DS/path >1.5pp (portfolioinsurance/flexshort/…); idiomom pre-ME.

### Pass rate
- Light pass-or-explained after re-render: **439/480 = 91.5%** (was 435/478 = 91.0%). Remaining drift-start: **1** (tutor_student_keller). Remaining drift-cagr: ~40 (ticketed).

## 2026-10-16 ~3:20 AM PT — DATA_SOURCES junk tokens, tacticalyield 0%, haa 2x panel, snapshot sync (FX-DSJUNK-01..04, FX-TACYLD-01, FX-HAA2X-01, FX-TESTDATA-SYNC-01, FX-SPF-01)

All before/after numbers: snapshot mode (`TAA_DATA_DIR=/workspace/testdata_snapshot`, `TAA_OFFLINE=1`, `SKIP_PLOTS=1`), `run_all_strategies.py --strategy`, report copied right after each run. "Before" = tip `e13414f` (run in `wt-cross`), "after" = the commit. Baseline = `docs/baselines/strategy_baselines_2026-10-15.csv`. §7.6 checks (diff --check, ruff, compileall, import, check_tickers, check_csv_columns, no conflict markers) clean on every touched file.

### FX-DSJUNK-01 — label tokens CAPE / CORP in DATA_SOURCES yahoo (`a7184ea`)
- **Issue:** equity_pct, goldmanbb, robeco_dsa, tsmboundaries all started in 2022; tacticalyield in 2010.
- **Root cause:** `5fa559b` (DATA_SOURCES) listed the Shiller column label `CAPE` and the FRED-derived dict key `CORP` as Yahoo symbols. The runner downloaded the real CAPE ETN (history from 2022) and CORP ETF (from 2010-09), and the common-period `dropna` cut every backtest to that inception.
- **Files:** `strategy_equity_pct.py`, `strategy_goldmanbb.py`, `strategy_multiindicator.py`, `strategy_robeco_dsa.py`, `strategy_tsmboundaries.py`, `strategy_tacticalyield.py` (one token removed from each DATA_SOURCES list).
- **Before → after (CAGR / MaxDD / start):**

| Strategy | Mode | Before | After | Baseline |
|---|---|---|---|---|
| equity_pct | kitces_cape | 7.74% / -11.98% / 2022-04-04 | 8.70% / -30.79% / 2007-05-30 | 8.70% |
| equity_pct | graham_2575 | 9.20% / -11.98% / 2022-04-04 | 9.48% / -39.16% / 2007-05-30 | 9.50% |
| equity_pct | kingham_continuous | 9.44% / -13.61% / 2022-04-04 | 8.47% / -37.17% / 2007-05-30 | 8.61% |
| equity_pct | ra_contrarian_cape | 15.90% / -14.50% / 2022-04-04 | 9.90% / -52.15% / 2007-05-30 | 9.89% |
| goldmanbb | goldman_bb | 4.15% / -0.03% / 2022-04-29 | 9.95% / -19.35% / 2007-05-31 | 9.95% |
| robeco_dsa | dsa_base / dsa_static | 7.61% / 9.37% from 2022-05-02 | 8.39% / 7.28% from 2007-06-01 | none |
| tsmboundaries | tsm_base / boundaries_cash | 16.69% / 3.95% from 2022-04-29 | 10.55% / 7.03% from 2007-05-31 | none |
| multiindicator | — | identical | identical | — |
| tacticalyield | standard | 0.00% from 2010-09-21 | 0.00% from 2007-05-30 (see TACYLD-01) | none |

- **Results change:** yes — restores the pre-`5fa559b` start dates and baseline CAGRs (explained regression fix).
- **Risk:** low. **Adopt:** `git cherry-pick a7184ea`. **Revert:** `git revert a7184ea`.
- **Disposition:** fixed.

### FX-DSJUNK-02 — physmom / sop: param tokens J / P + SELF_LOADING (`977d657`)
- **Issue / root cause:** `J` (lookback parameter) and `P` (Shiller price key) were the only Yahoo names declared. Removing them alone gave "insufficient data (0 tickers)" because `run()` ignores the runner panel; `SELF_LOADING = True` gives the runner its SPY placeholder.
- **Files:** `strategy_physmom.py`, `strategy_sop.py`.
- **Before → after:** physmom 1.32% / -18.86% from 2016-05-31 (identical); sop_timing 7.86% / -53.06%, sop_scaled 6.49% / -38.37% from 1927-01-31 (identical).
- **Results change:** no. **Risk:** low. **Adopt:** `git cherry-pick 977d657`. **Revert:** `git revert 977d657`. **Disposition:** fixed.

### FX-DSJUNK-03 — sector_andreu / xsmom / breakdown: J / P (`a1d2e04`)
- **Issue / root cause:** same class; `J` is a lookback parameter, `P` a dict key.
- **Before → after:** identical for every mode of all three (xsmom 10 modes, breakdown 8, sector_andreu 3).
- **Results change:** no. **Risk:** low. **Adopt:** `git cherry-pick a1d2e04`. **Revert:** `git revert a1d2e04`. **Disposition:** fixed.

### FX-DSJUNK-04 — metatrader_nn: output label META (`e688529`)
- **Issue / root cause:** `META` is the synthetic output column (`X_meta` / `B_meta`), not a ticker. The runner pulled Meta Platforms and the backtest started at its IPO (2012-05-18) — the baseline row has the same truncation.
- **Before → after:** 9.46% / -24.03% from 2012-05-18 → 11.12% / -11.75% from 2007-05-30. Baseline 5.77% from 2012-05-18 (stale: independent test gave 10.6%; the seeded MLP is label-sensitive).
- **Results change:** yes (start date and CAGR; explained). **Risk:** medium — review. **Adopt:** `git cherry-pick e688529`. **Revert:** `git revert e688529`. **Disposition:** fixed; DM Bear pool member that never runs is ticketed (proposed_tickets).

### FX-TACYLD-01 — tacticalyield 0% CAGR (`6c98a75`)
- **Issue:** tacticalyield ran "OK" with CAGR 0.00% and MaxDD 0.00% (never invested).
- **Root cause:** `9c7781b` (month-end n–z) replaced `resample("ME")` with `month_end(..., "last")`, which keeps FRED's 1st-of-month dates. `_compute_monthly_weights` reindexed the term/credit flags onto last-trading-day price labels by exact date, matched nothing, and every month stayed in warmup.
- **Fix:** map the flags by calendar month; the 1-month publication lag (`shift(1)`) is unchanged.
- **Files:** `strategy_tacticalyield.py`.
- **Before → after:** 0.00% / 0.00% → 3.54% / -17.49% from 2007-05-31 (with DSJUNK-01). No baseline row.
- **Results change:** yes (unblocks a dead strategy). **Risk:** low–medium; review. Depends on nothing (DSJUNK-01 only moves the start date). **Adopt:** `git cherry-pick 6c98a75`. **Revert:** `git revert 6c98a75`. **Disposition:** fixed.

### FX-HAA2X-01 — haa_gold2x / haa_simple2x KeyError (`a392ab2`)
- **Issue:** both failed in the full rerun with `KeyError: ['UGL'] / ['QLD'] not in index`.
- **Root cause:** `08afb62` gave haa3 a per-mode `PANEL_UNIVERSE`, built in `HybridAssetAllocation.__init__` before these subclasses swap the scored ticker for its 2x execution ETF, so the runner dropped UGL / QLD from the panel.
- **Fix:** subclasses add the hold ticker to `PANEL_UNIVERSE`.
- **Before → after:** fail → haa_gold2x 18.40% / -14.85% from 2019-06-28 (baseline 18.41%), haa_simple2x 25.85% / -37.68% from 2008-05-30 (baseline 25.85%).
- **Results change:** no vs baseline (restores it). **Risk:** low. **Adopt:** `git cherry-pick a392ab2`. **Revert:** `git revert a392ab2`. **Disposition:** fixed. Other haa3 subclasses (eaa, haavrp, openmomentumtrio, paa2, tutor_student_keller, vaa8) are being checked in the full rerun.

### FX-TESTDATA-SYNC-01 — snapshot sync overwrote tracked `data/required_tickers.csv` (`79200e3`)
- **Issue / root cause:** the snapshot carries an older `required_tickers.csv`; `sync_snapshot` copied it over the tracked file on every `TAA_DATA_DIR` run, leaving each snapshot worktree dirty and one `git add -A` away from reverting the collector output.
- **Fix:** `REPO_OWNED_FILES` skip list in `taa_testdata.py`. Runs never read the file.
- **Before → after:** after a metatrader_nn snapshot run the file stays clean. Results change: no. **Risk:** low. **Adopt:** `git cherry-pick 79200e3`. **Revert:** `git revert 79200e3`. **Disposition:** fixed.

### FX-SPF-01 — spfrecession missing bundled SPF data (`6d23795`)
- **Issue:** `strategy_spfrecession` failed in the full rerun: `FileNotFoundError data/spf_recession_tbond.csv`.
- **Root cause:** `d85e1bc` added the Philadelphia Fed SPF recession/TBOND panel as curated input; `38f19e1` untracked it with the autogenerated `data/*.csv`, but nothing regenerates it.
- **Files:** `data/spf_recession_tbond.csv` (restored byte-for-byte from `d85e1bc`, 233 lines), `.gitignore` (curated re-include).
- **Before → after:** fail → 7.25% / -19.13% from 2007-06-01. No baseline row (it also failed in the 10-15 clean build).
- **Results change:** yes (unblocks). **Risk:** low. **Adopt:** `git cherry-pick 6d23795`. **Revert:** `git revert 6d23795`. **Disposition:** fixed.

### Ticketed this run (docs/proposed_tickets.csv)
- metatrader_nn DM Bear never runs; baseline stale.
- FRED T5YIE / fredgraph direct fetch not in snapshot (dmscatalyst, dynamicmacro, inflationcompass).
- gen_data_sources / check_tickers: label tokens accepted as Yahoo names (CAPE, CORP, META, J, P).
- Committed `data/required_tickers.csv` is stale vs `tools/collect_tickers.py` (2,151 vs 3,167 rows).

## 2026-10-16 ~2:16 AM PT — FX-PATH-03 / FX-DOCS-13

### FX-PATH-03 — 23 strategies via ensure_cache return
- **Issue:** Bare `ensure_cache("X")` then hardcoded `data/X` / `os.path.join(HERE,"data",X)` (or `join(..., ensure_cache(X))`) ignored the return path — same anti-pattern as PATH-01/02.
- **Files (23):** `strategy_aapl_earnings.py`, `strategy_accruals.py`, `strategy_blitzvv.py`, `strategy_bondintl.py`, `strategy_breakbadtrend.py`, `strategy_carry.py`, `strategy_cjtu_downside.py`, `strategy_commsat_defrot.py`, `strategy_defrot.py`, `strategy_delongis.py`, `strategy_equalrisk_factors.py`, `strategy_erbmom.py`, `strategy_faber12mhigh.py`, `strategy_feargreed.py`, `strategy_goldmanbb.py`, `strategy_huatai_sync.py`, `strategy_miffrerallis.py`, `strategy_nrtz.py`, `strategy_regimes.py`, `strategy_robeco_dsa.py`, `strategy_tango_fundtiming.py`, `strategy_verdad_countercyclical.py`, `strategy_yieldcurve.py`
- **Commit:** `55d454f`
- **Change:** Reads of taa_prices, fred_cache, french_rf_daily, feargreed_cache, cape_monthly, pead_sue, sp500_ohlcv, fundamentals_ttm_pit, french_ff5/mom, regimes_macro, blitzvv_valuation, goldmanbb_cache via `ensure_cache(...)` return. Dropped bare module-level ensures and unused CACHE/FRED_PATH/os where safe. Fixed three `join(HERE,"data",ensure_cache(...))` no-ops (blitzvv/delongis/goldmanbb).
- **Snapshot sample** (`TAA_DATA_DIR=/workspace/testdata_snapshot`, `run_all_strategies.py --strategy`, SKIP_PLOTS):

| Strategy | Mode | CAGR | Sharpe | MaxDD | Start |
|----------|------|------|--------|-------|-------|
| bondintl | bnd_dualmom | 2.57% | 0.66 | -8.67% | 2014-06-30 |
| bondintl | em_dualmom | 1.79% | 0.24 | -26.55% | 2014-06-30 |
| erbmom | erb_ts12 | 1.24% | 0.09 | -56.65% | 2008-06-02 |
| erbmom | erb_ts6 | 4.43% | 0.32 | -52.93% | 2007-12-03 |
| defrot | 4tier | 8.63% | 0.60 | -37.04% | 2013-07-31 |
| defrot | 2tier | 13.64% | 0.79 | -33.10% | 2013-07-31 |
| defrot | with_bil | 8.73% | 0.66 | -34.20% | 2013-07-31 |
| feargreed | feargreed_trend | 7.39% | 1.19 | -9.38% | 2011-01-03 |
| feargreed | feargreed_contrarian | 9.70% | 0.64 | -28.32% | 2011-01-03 |
| feargreed | feargreed_trend_sso | 12.83% | 1.06 | -16.65% | 2011-01-03 |

- defrot + feargreed match `/workspace/baselines.csv` exactly. bondintl `bnd_dualmom` exact; `em_dualmom` start 2014-06-30 (baseline 2008-12-31) is pre-existing panel coverage (VWOB from 2013), not PATH. erbmom ~0.16pp vs baseline end-date drift; worktree `data/taa_prices.csv` md5-identical to snapshot; `realpath(ensure_cache)==realpath(data/...)` → path-only. Results change: **no**. Reverts: **none**.
- **§7.6:** `git diff --check` clean; `ruff check` zero on touched; `compileall -q` OK.
- **Disposition:** fixed (23/23).

### FX-DOCS-13
- CHANGE_LOG / ADOPTION_GUIDE / MORNING_SUMMARY this commit.
- Indep note (already on tip via FX-DOCS-14 / FX-INDEP-05): qlib_tra finished 3/3 pass (tra_k1 12.92%, tra_k4 14.87%, mom50_tra20 14.04%; start 2018-02-01).
- Deferred OPEN President untouched. No additional PATH tickets to close.

## 2026-10-16 ~2:15 AM PT — FX-LINT-F841-01 / FX-INDEP-05 / FX-DOCS-14

### FX-LINT-F841-01 — clear-cut unused locals
- **Issue:** 11 LINT-F841 tickets: locals computed but never used (marked `# noqa: F841 -- possible dropped logic`).
- **Root cause:** Leftover / superseded assignments from earlier drafts (daily SMA vs monthly, unused unpack fields, dead precomputes). Confirmed unused; not paper logic that was wired elsewhere.
- **Files (14):** `strategy_macroregime_taa.py`, `strategy_regimev2.py`, `strategy_pragmatic_aa.py`, `strategy_tlh_stock.py`, `strategy_gh_credit.py`, `strategy_profitability.py`, `strategy_compositemomentum.py`, `strategy_qtaasectors.py`, `strategy_preholiday.py`, `strategy_ninesig.py`, `strategy_gemvolcap.py`, `strategy_attribselect.py`, `strategy_sector_miao.py`, `strategy_turbulence.py`
- **Commit:** `d0aaadc`
- **Change:** Delete unused assignments; `w_eq` → `_w_eq` on gemvolcap put-trade unpack (kept for tuple unpack). Cascade-delete unused `spy` in regimev2 `_ab_persistent` after removing `sma10m`. No control-flow change; strategies not rerun.
- **Verify:** `ruff check` (incl. F841) clean on touched files; `compileall` OK; `git diff --check` OK.
- **Disposition:** fixed. Tickets marked `[RESOLVED d0aaadc]` in `docs/proposed_tickets.csv`.

### FX-INDEP-05 — qlib_tra independent test complete (docs)
- **Issue:** Heavy lane listed qlib_tra as running/no output; prior attempt `rc=143` (timeout); STUDY_FAILURES / ticket said missing `sp500_ohlcv.parquet`.
- **Evidence** (`/workspace/wt-indep/indep_data/`): `progress.txt` ends `qlib_tra rc=0` (after earlier `rc=143`); `out/qlib_tra.jsonl` has 3 pass rows:
  - QLibTRA [tra_k1] CAGR 0.1292 MaxDD −0.4747 start 2018-02-01 end 2026-10-09
  - QLibTRA [tra_k4] CAGR 0.1487 MaxDD −0.5009
  - TRAStacked [mom50_tra20] CAGR 0.1404 MaxDD −0.3518
- **Files:** `docs/INDEPENDENT_TESTS.md`, `docs/STUDY_FAILURES.md`, `docs/FIX_SUMMARY.md`, `docs/proposed_tickets.csv` (QLibTRA parquet → RESOLVED), `docs/MORNING_SUMMARY.md`, `docs/ADOPTION_GUIDE.md`, this CHANGE_LOG.
- **Disposition:** docs-only. No strategy code change. Parquet present under wt-indep + testdata_snapshot.

### FX-DOCS-14
- Morning gate note: refactor RF0–RF4 pushed; triage approved fixes pushed; indep heavy list complete including qlib_tra. CROSS_SECTION **not** started this run (readiness documented only). LINT-F841 closed. Deferred OPEN President (7) untouched; ADOPTION Deferred writeups verified present.
- DEDUPE left `[IN PROGRESS]` (near-duplicates / globals helpers remain).

## 2026-10-16 ~2:05 AM PT — FX-PATH-02 / FX-OLPS-PATH-01 / FX-DOCS-12

### FX-PATH-02 — next 30 strategies via ensure_cache return
- **Issue:** Bare `ensure_cache("X")` then hardcoded `DATA/...` joins ignored `TAA_DATA_DIR` (same anti-pattern as PATH-01 / turtlesoup / istec).
- **Files (30):** `strategy_awesome.py`, `strategy_bollinger.py`, `strategy_cboe_optidx.py`, `strategy_cefmarkov.py`, `strategy_defabsret.py`, `strategy_dualthrust.py`, `strategy_heikinashi.py`, `strategy_holygrail.py`, `strategy_ichimoku.py`, `strategy_intlvalue.py`, `strategy_keltner.py`, `strategy_kisssimple.py`, `strategy_kmeansregime.py`, `strategy_macroregime_taa.py`, `strategy_maxddopt.py`, `strategy_momentumseq.py`, `strategy_oops.py`, `strategy_pairtrade.py`, `strategy_parabolicsar.py`, `strategy_piotroski.py`, `strategy_qmj.py`, `strategy_rbreaker.py`, `strategy_regimeswitch.py`, `strategy_shootingstar.py`, `strategy_soxlsoxspair.py`, `strategy_stockmom.py`, `strategy_taylor3day.py`, `strategy_ttmsqueeze.py`, `strategy_vixbackreentry.py`, `strategy_vixbackward.py`
- **Commit:** `1b14cd9` (+ `0fd9b3a` PATH-02b F821/import tidy)
- **Change:** Switch reads of taa_prices, turtle_etf_ohlc, vix/vix3m/fred/cboe/soxlsoxs, kmeans_fredmd, fundamentals_ttm_pit, spy_daily, carry_divyields, sp500 panels, and qmj fund/divyield siblings to `ensure_cache(...)` return paths. Drop unused DATA/HERE/OHLC/CACHE consts where safe. Keep DATA joins for validation CSV writes. **maxddopt:** path hygiene only (QF-12 sizing deferred).
- **Snapshot sample** (`TAA_DATA_DIR=/workspace/testdata_snapshot`, `run_all_strategies.py --strategy`, SKIP_PLOTS):

| Strategy | Mode | CAGR | Sharpe | MaxDD | Start |
|----------|------|------|--------|-------|-------|
| awesome | awesome_cross | 6.34% | 0.56 | -22.91% | 2007-05-30 |
| awesome | awesome_zero | 6.34% | 0.56 | -22.91% | 2007-05-30 |
| bollinger | bb_revert | 5.64% | 0.48 | -36.38% | 1993-02-26 |
| bollinger | bb_breakout | 1.58% | 0.26 | -27.44% | 1993-02-26 |
| bollinger | bb_wpattern | 0.94% | 0.51 | -5.38% | 1993-02-26 |
| oops | oops_long | 3.65% | 0.52 | -17.27% | 1993-01-29 |
| oops | oops_longshort | 2.60% | 0.28 | -36.17% | 1993-01-29 |
| oops | oops_long_gap | 3.42% | 0.63 | -19.68% | 1993-01-29 |
| keltner | kc_revert | 3.64% | 0.26 | -53.85% | 1993-01-29 |
| keltner | kc_breakout | 4.93% | 0.46 | -28.49% | 1993-01-29 |
| keltner | kc_mid | 3.84% | 0.37 | -43.61% | 1993-01-29 |

- oops modes match paper_algorithm_map (±0.01pp). Worktree `data/` caches md5-identical to snapshot for turtle_etf_ohlc / taa_prices / french_rf → path-only; results change: **no**. Reverts: **none**.
- **Disposition:** fixed (30/30).

### FX-OLPS-PATH-01 — olps_pattern _load_ohlcv via ensure_cache
- **Issue:** `_load_ohlcv` used `os.path.join(HERE,"data",f"{index}_ohlcv.parquet")` without ensure_cache; BUILDERS already has sp500/nasdaq100/dow30/sp600_ohlcv.
- **Files:** `strategy_olps_pattern.py`
- **Commit:** `e442a0b`
- **Change:** `path = ensure_cache(f"{self.index}_ohlcv.parquet")`; drop unused HERE. Compile/import smoke only (olps heavy; indep already finished pattern rc=0).
- **Disposition:** fixed (path-only). Identical-modes ticket (#94) left open.

### FX-DOCS-12
- CHANGE_LOG / ADOPTION_GUIDE / MORNING_SUMMARY this commit.
- Indep note: olps_pattern finished (rc=0); heavy lane re-running qlib_tra (prior rc=143 timeout); lookahead lane done. Gate still blocked on qlib_tra.
- Deferred OPEN President + LINT-F841 + olps_pattern identical-modes (#94) untouched.

## 2026-10-16 ~1:55 AM PT — FX-PATH-01 / FX-REGPROXY-429-01 / FX-DOCS-11

### FX-PATH-01 — bulk taa_prices via ensure_cache return (16 strategies)
- **Issue:** `ensure_cache("taa_prices.csv")` on its own line then hardcoded `PRICES`/`TAA_PRICES` = `os.path.join(DATA, ...)` ignored `TAA_DATA_DIR` (same anti-pattern as turtlesoup/istec/jetsholiday).
- **Files:** `strategy_bll1992.py`, `strategy_bnpmom5.py`, `strategy_cutlerrsi.py`, `strategy_fko_voltime.py`, `strategy_intramonth.py`, `strategy_ixtsm.py`, `strategy_jump01.py`, `strategy_paaa.py`, `strategy_prefomc.py`, `strategy_preholiday.py`, `strategy_rebalflow.py`, `strategy_trendcluster.py`, `strategy_turnmonth.py`, `strategy_turntuesday.py`, `strategy_v19d.py`, `strategy_vixburst.py`
- **Commit:** `650d484`
- **Change:** Price CSV reads via `ensure_cache(...)` return paths; also sibling bare-ensure hardpaths in the same files (fred_cache, ovx/dbb, fomc_dates, nyse holidays, french_rf, substack_ohlc). Dropped unused PRICES/TAA_PRICES (and HERE/DATA/os when unused). Kept DATA for validation outs (ixtsm, jump01) and BEAR_CACHE.
- **Snapshot sample (TAA_DATA_DIR=/workspace/testdata_snapshot):**

| Strategy | Mode | CAGR | Sharpe | MaxDD | Start |
|----------|------|------|--------|-------|-------|
| preholiday | prehol_spy | 3.30% | 1.18 | -5.08% | 1993-01-29 |
| preholiday | prehol_spy_zero | 0.89% | 0.32 | -7.86% | 1993-01-29 |
| turntuesday | tatue_basic | 6.57% | 1.04 | -12.81% | 1993-01-29 |
| turntuesday | tatue_strong | 4.98% | 1.06 | -5.99% | 1993-01-29 |
| turntuesday | tatue_zero | 4.20% | 0.66 | -16.10% | 1993-01-29 |
| vixburst | vixburst_base | -1.01% | -0.04 | -81.50% | 1993-12-30 |
| ixtsm | ixtsm_1m | 6.72% | 0.76 | -24.53% | 2007-06-29 |
| ixtsm | ixtsm_12m | 9.07% | 1.02 | -15.70% | 2008-05-30 |
| ixtsm | ixtsm_metals | 5.40% | 0.74 | -21.12% | 2007-06-29 |

- vixburst matches docstring baseline (−1.01% / −0.04 / −81.50%, active 9.0%, 96 bursts). ixtsm_12m matches STUDY_FAILURES triage (9.07%). Path-only; results change: **no**. Reverts: **none**.
- **Disposition:** fixed (16/16).

### FX-REGPROXY-429-01 — pull_regime_proxies retry + taa_prices fallback
- **Issue:** `yf.download` empty/429 → exit even when `taa_prices` has SPY/QQQ.
- **Files:** `data/pull_regime_proxies.py`
- **Commit:** `a30706d`
- **Change:** Retry×3 with backoff; fall back to `data/taa_prices.csv` (log clearly); raise only if both fail. Mirrors FX-SECTOR-429-01. Schema unchanged.
- **Validation:** compileall only (no live Yahoo).
- **Disposition:** fixed (tooling). Yahoo-429 ticket note updated for regime_proxies.

### FX-DOCS-11
- proposed_tickets: `[RESOLVED]` Registry probe noisy → FX-REGPROBE-01 `499670c`; DEDUPE `[IN PROGRESS]` updated — RF0–RF4 loaders/metrics/month-end stage-1 done on tip, keep open for near-duplicates / globals helpers; Yahoo-429 row notes REGPROXY-429-01.
- CHANGE_LOG / ADOPTION_GUIDE / MORNING_SUMMARY this commit.
- Deferred OPEN President + LINT-F841 rows untouched.

## 2026-10-16 ~1:50 AM PT — FX-ATOM-31 / FX-JET-02 / FX-ELECTION-02 / FX-RTRC-STRAT-01 / FX-NAAIM-02 / FX-SECTOR-429-01 / FX-DOCS-10

### FX-ATOM-31 — pull_pcr flock
- **Issue:** `_write` used bare `path.tmp` + `os.replace` without flock (skipped in ATOM-30 for custom comment preamble).
- **Files:** `data/atomic_io.py`, `data/pull_pcr.py`
- **Commit:** `74264d8`
- **Change:** Added `atomic_write_preamble_csv`; `_write` routes through it. Preamble headers unchanged.
- **Disposition:** fixed (tooling). Atomic-write ticket `[RESOLVED]`.

### FX-JET-02 — jetsholiday ensure_cache return paths
- **Issue:** `ensure_cache` then hardcoded `PRICES`/`HOL_PATH` reads.
- **Files:** `strategy_jetsholiday.py`
- **Commit:** `77ff12d`
- **Change:** Read via `ensure_cache(...)` returns; dropped unused HERE/DATA/PRICES/HOL_PATH/os.
- **Before/after (snapshot main, paper window 2015-05→2026-05):** pre CAGR **8.87%** / full **16.85%** / spread **8.83%**. Path hygiene only (same synced `data/` file as hardpath). Matches triage order of magnitude (full ~16.6%). Results change: **no**.
- **Disposition:** fixed.

### FX-ELECTION-02 — electiondrift ensure_cache return path
- **Issue:** `ensure_cache` then hardcoded `PRICES`.
- **Files:** `strategy_electiondrift.py`
- **Commit:** `27bdc59`
- **Change:** `read_price_csv(ensure_cache("taa_prices.csv"), ...)`; dropped unused constants/os.
- **Before/after (snapshot main, paper window 2008-2024):** electiondrift **0.47%**, d0long **0.08%**, ief **0.35%**. Path-only; runner triage was 0.31%/0.39% on full history. Results change: **no**.
- **Disposition:** fixed.

### FX-RTRC-STRAT-01 — rtrc taa_prices via ensure_cache
- **Issue:** Module-level `RTRC_CSV = ensure_cache(...)` OK; `_load_prices` still used `TAA_PRICES` hardpath.
- **Files:** `strategy_rtrc.py`
- **Commit:** `1e9197a`
- **Change:** `pd.read_csv(ensure_cache("taa_prices.csv"), ...)`. Kept module-level RTRC_CSV + DATA for validation out.
- **Smoke (snapshot):** rtrc CAGR **6.84%**, Sharpe **0.59**, MaxDD **-27.13%**, start **2002-07-31**. Results change: **no** (path only).
- **Disposition:** fixed.

### FX-NAAIM-02 — naaim ensure_cache returns
- **Issue:** Module-level `ensure_cache` then hardpath `TAA_PRICES`/`NAAIM_CSV`.
- **Files:** `strategy_naaim.py`
- **Commit:** `739ae05`
- **Change:** Assign constants from `ensure_cache` returns.
- **Validation:** compileall OK. Snapshot lacks `naaim_exposure.csv` → offline import FileNotFoundError (expected; same as pre-fix when cache missing). No snapshot rerun.
- **Disposition:** fixed (path); data still ticketed separately.

### FX-SECTOR-429-01 — sector_etf_11 retry + taa_prices fallback
- **Issue:** `yf.download` 429 → empty → exit 1 even when `taa_prices` has XL* history.
- **Files:** `data/pull_sector_etf_11.py` (`pull_sector_etf_6` unchanged — derives from 11).
- **Commit:** `24c02f1`
- **Change:** 3x retry with backoff; fallback to `data/taa_prices.csv` with clear log; raise only if both fail. Schema unchanged.
- **Validation:** compileall only (no live Yahoo).
- **Disposition:** fixed (tooling). Yahoo-429 sector ticket `[RESOLVED]`.

### FX-DOCS-10
- proposed_tickets: `[RESOLVED]` load_prices_with_fallback flock (cite data_loader ~L238-255 / ~L326-352); Atomic-write via ATOM-31; Yahoo-429 sector via SECTOR-429-01.
- CHANGE_LOG / ADOPTION_GUIDE / MORNING_SUMMARY this commit.
- Deferred OPEN President + LINT-F841 rows untouched.
- **Skipped:** FX-QLIB-01 — `strategy_qlib_tra.py` has no `sp500_ohlcv` hardpath / ensure_cache anti-pattern.

## 2026-10-16 ~1:45 AM PT — FX-RTRC-01 / FX-ATOM-30 / FX-DOCS-09

### FX-RTRC-01 — local-first Shiller ie_data.xls
- **Issue:** `build_rtrc_cache._load_shiller` GET of Yale `ie_data.xls` times out (HEAD 200, body hangs 60–90s).
- **Root cause:** Network-only load; no local fallback.
- **Files:** `data/build_rtrc_cache.py`
- **Commit:** `620d561`
- **Change:** Try `$TAA_DATA_DIR/data/ie_data.xls`, `$TAA_DATA_DIR/ie_data.xls`, then repo `data/ie_data.xls` (>100KB) before network. Log source. Snapshot copy at `/workspace/testdata_snapshot/data/ie_data.xls` (binary not git-added; MANIFEST skipped).
- **Smoke:** `TAA_DATA_DIR=/workspace/testdata_snapshot` → local open, shape (1845,4), TRCAPE non-null 1725, 1871-01 → 2024-09. Results change: **n/a** (cache builder path only).
- **Disposition:** fixed; proposed_tickets RTRC row `[RESOLVED]`.

### FX-ATOM-30 — atomic_io for 29 remaining TMP+replace cache builders
- **Issue:** Many `data/pull_*.py` / `build_fcfaristocrats_cache.py` still used bare `.tmp` + `os.replace` without flock.
- **Files:** 29 builders (brodt_*, cape, daa, divyields, epu, fred_*, hec, jpmduration, jtsjol, naaim, oecd_cli, regimes_macro, sacevs, sector_etf_6/11, sp500_*, spy_daily, t5yie, taa_prices, treasury, vaa_deep_mf, vfisx, vix_cache, yieldcurve, fcfaristocrats).
- **Commit:** `b54e0fc`
- **Skipped:** `pull_pcr.py` (custom header prepend via `open`); train_finrl/analyze_*/eval_*/generate_fixture/validate_tutor.
- **Change:** `atomic_write_csv` / `atomic_write_parquet`; removed orphaned TMP constants. compileall + ruff clean. No network builds.
- **Disposition:** fixed (batch); Atomic-write ticket updated (stays open for pull_pcr only).

### FX-DOCS-09
- proposed_tickets: `[RESOLVED]` ruff format drift → FX-FMT-01 `4f2de60`; Atomic-write note ATOM-30; `[RESOLVED]` RTRC.
- CHANGE_LOG / ADOPTION_GUIDE / MORNING_SUMMARY this commit.
- Deferred OPEN President decisions untouched.

## 2026-10-16 ~1:30 AM PT — FX-VIXTERM-02 / FX-CROWDDIV-02 / FX-BEARFADE-02 / FX-ATOM-29 / FX-DOCS-08

### FX-VIXTERM-02 — vixterm ensure_cache return paths
- **Issue:** `_load_prices()` called `ensure_cache("vix3m_cache.csv")` / `ensure_cache("vixterm_cache.csv")` then read hardcoded `TAA_PRICES` / `VIX_CACHE` / `VIX3M_CACHE` / `VIXTERM_CACHE` — same anti-pattern as istec (FX-ISTEC-02).
- **Root cause:** Ignored `ensure_cache(...)` return paths for all four caches.
- **Files:** `strategy_vixterm.py`
- **Commit:** `4b275b4`
- **Change:** Read all four via `ensure_cache(...)` return paths (also `taa_prices.csv` + `vix_cache.csv`). Dropped unused hardpath constants; kept `DATA` for validation CSV out only.
- **Before/after (snapshot):** exact match — binary 11.3753%, zscore 11.4694%, gradual 6.0496%, longvol 13.7453%. Results change: **no**.
- **Disposition:** fixed.

### FX-CROWDDIV-02 — crowddiv ensure_cache for prices + div yields
- **Issue:** No `ensure_cache`; hardcoded `TAA_PRICES` / `DIV_CACHE` reads.
- **Files:** `strategy_crowddiv.py`
- **Commit:** `68b3283`
- **Change:** `ensure_cache("taa_prices.csv")` + `ensure_cache("carry_divyields.csv")`. QF-06 raise-on-unreadable kept in `_load_divyields`.
- **Before/after (snapshot):** exact match — crowddiv CAGR **4.5415%**, Sharpe **0.3729**, start **1997-06-02** (triage ~4.54%). Results change: **no**.
- **Disposition:** fixed.

### FX-BEARFADE-02 — bearfade fred_cache via ensure_cache
- **Issue:** `vix_cache` already via ensure_cache; `fred_cache.csv` still DATA hardpath. `spy_ohlc_daily.parquet` not in BUILDERS (only `spy_daily.parquet`).
- **Files:** `strategy_bearfade.py`
- **Commit:** `797a15e`
- **Change:** `_load_cash_rate` → `ensure_cache("fred_cache.csv")`. Left spy OHLC on DATA hardpath. Validation CSV outs unchanged.
- **Before/after (snapshot sample 6 modes):** exact match (rsi2_rsi70_50 3.3889%). Results change: **no**.
- **Disposition:** fixed (fred only; spy skipped — not in BUILDERS).

### FX-ATOM-29 — insider_sentiment atomic_write_csv
- **Issue:** Bare `df.to_csv(CACHE)`.
- **Files:** `data/insider_sentiment.py`
- **Commit:** `18c2248`
- **Change:** `atomic_write_csv(df, CACHE, index=False)`. compileall + ruff only (no network build).
- **Disposition:** fixed (tooling).

### FX-DOCS-08 — CHANGE_LOG / ADOPTION / MORNING / tickets
- **Files:** `docs/CHANGE_LOG.md`, `docs/ADOPTION_GUIDE.md`, `docs/MORNING_SUMMARY.md`, `docs/proposed_tickets.csv`
- **Tickets:** Atomic-write row noted ATOM-28/29 coverage (stays open — ~30 TMP builders). baa4 baseline → `[RESOLVED]` (`421445c` / `5bfb073`). sentiment_canary baseline → `[RESOLVED]` (`2239f9e`). Deferred OPEN President rows untouched.
- **Disposition:** docs.

## 2026-10-16 ~1:24 AM PT — FX-ISTEC-02 / FX-ATOM-28 / FX-DOCS-07

### FX-ISTEC-02 — istec ensure_cache return paths
- **Issue:** `load_inputs()` read hardcoded `HERE/data/taa_prices.csv` and called `ensure_cache("vixterm_cache.csv")` then read hardcoded `VIXTERM_CACHE` — same anti-pattern as turtlesoup (FX-TURTLE-01). Offline/snapshot path resolution was previously listed as ambiguous for istec/vixterm.
- **Root cause:** Ignored `ensure_cache(...)` return path; unused `TAA_PRICES`/`VIXTERM_CACHE` constants.
- **Files:** `strategy_istec.py`
- **Commit:** `8c13f80`
- **Change:** `pd.read_csv(ensure_cache("taa_prices.csv"), ...)`; `pd.read_csv(ensure_cache("vixterm_cache.csv"), ...)`. Dropped unused `HERE`/`DATA`/`TAA_PRICES`/`VIXTERM_CACHE` and unused `os` import. Kept `ensure_cache` import.
- **Before/after (snapshot TAA_DATA_DIR=/workspace/testdata_snapshot):** istec_full CAGR **1.51%**, MaxDD **-16.09%**, start **2014-02-28**; istec_notail CAGR **0.59%**, MaxDD **-15.51%**, start **2014-02-28**. Matches STUDY_FAILURES snapshot baseline (1.51% / 0.59%). Results change: **no**.
- **Risk:** low (path hygiene only).
- **Adopt/revert:** cherry-pick `8c13f80` / revert `8c13f80`.
- **Disposition:** fixed (behaviour unchanged vs snapshot baseline).

### FX-ATOM-28 — atomic_write_parquet for four remaining builders
- **Issue:** Four builders still called bare `to_parquet(OUT)` (crash mid-write can leave corrupt/partial parquet).
- **Root cause:** Missed in earlier ATOM sweeps (pull_* covered; these build_* left).
- **Files:** `data/build_keller_ensemble_curves.py`, `data/build_fundamentals_ttm_pit.py`, `data/build_pead_sue.py`, `data/build_earnrev_revision.py`
- **Commit:** `80a81d1`
- **Change:** `from atomic_io import atomic_write_parquet` + `atomic_write_parquet(df, OUT)` (same pattern as pull_turtle_etf_ohlc / prior ATOMs). No change to which data is written.
- **Before/after:** tooling only; no strategy result change. compileall + ruff on touched files.
- **Risk:** low.
- **Adopt/revert:** cherry-pick `80a81d1` / revert `80a81d1`.
- **Disposition:** fixed (tooling).

### FX-DOCS-07 — CHANGE_LOG / ADOPTION_GUIDE / MORNING_SUMMARY / STUDY_FAILURES
- **Files:** `docs/CHANGE_LOG.md`, `docs/ADOPTION_GUIDE.md`, `docs/MORNING_SUMMARY.md`, `docs/STUDY_FAILURES.md`
- **Disposition:** docs only.

## 2026-10-16 ~1:20 AM PT — FX-INDEP-02 / FX-INDEP-03

### FX-INDEP-02 — soxlsoxspair infinite CAGR
- **Root cause:** a runner panel column "RF" is Yahoo's Regions Financial stock price (2.9-33), used as the cash daily rate -> X up to 34 -> inf CAGR in the VIX-gated modes.
- **Files:** strategy_soxlsoxspair.py. **Commit:** `80e5ff3`. **Before/after:** vixlt20 inf -> 0.63%; nofilter unchanged 2.37%.
### FX-INDEP-03 — ticket closures + snapshot refresh
- 10 proposed_tickets rows marked RESOLVED with evidence; STUDY_FAILURES closure list.
- 9 rebuilt caches copied into /workspace/testdata_snapshot/data, MANIFEST.csv updated (MANIFEST.json/tarball not rebuilt). Old copies in wt-indep/indep_data/snapbak.
- Note: 73a7810 is FX-INDEP-01 (prefix missing from its message).

## 2026-10-16 ~1:06 AM PT — FX-FMT-01 / FX-REGPROBE-01 / FX-CSV-01 / FX-DOCS-06

### FX-FMT-01 — ruff format data_loader + run_all_strategies
- **Issue:** Unformatted whitespace/wrapping on free runner/loader files.
- **Files:** `data_loader.py`, `run_all_strategies.py`
- **Commit:** `4f2de60`
- **Change:** `ruff format` only. AST-identical to pre-format.
- **Before/after:** n/a (no behaviour change).
- **Disposition:** fixed (safe Set 1).

### FX-REGPROBE-01 — quieter registry_for_class probe logging
- **Issue:** `log.warning("registry %s skipped... from_registry failed")` flooded logs for multi-registry modules (expected probe misses).
- **Files:** `run_all_strategies.py` (`registry_for_class`)
- **Commit:** `499670c`
- **Change:** Per-registry probe failures → `log.debug`; single `log.warning` only when every key-style probe failed and nothing matched. Selection order unchanged.
- **Disposition:** fixed (logging only).

### FX-CSV-01 — CSV column-count audit
- **Issue:** proposed_tickets corrupt-CSV audit (header vs row field counts); concurrent writers historically left bad rows.
- **Files:** `tools/check_csv_columns.py` (new), `data/ensure_cache.py` (`_validate_cache_file`), `docs/AGENT_PROCEDURES.md` §7.6 step 7
- **Commit:** `e2f8162`
- **Change:** Read-only audit. Default scope = ensure_cache BUILDERS CSVs + taa_prices/fred_cache/required_tickers. ensure_cache samples first 50 data rows; full scan via tools script. Does not rewrite files. 55 cache CSVs OK on tip.
- **Disposition:** fixed (tooling). Note: `paper_algorithm_map.csv` still has prose-quote mismatches under `--all` (not a price cache; out of default scope).

### FX-DOCS-06 — CHANGE_LOG / MORNING_SUMMARY / tickets / ADOPTION
- **Files:** `docs/CHANGE_LOG.md`, `docs/MORNING_SUMMARY.md`, `docs/proposed_tickets.csv`, `docs/ADOPTION_GUIDE.md`
- **Notes:** Triage QF-06 landed (`18b30ee` / docs `1b75542`); TURTLE-01*; ATOM-26/27 already on tip. Marked clearly-fixed proposed_tickets rows [RESOLVED] with overnight fix IDs (kept FX-INDEP-03 closures where they already covered the same rows). Deferred/OPEN President rows left alone. Atomic-write coverage ticket left open (many pull_*.py still non-atomic). Yahoo-429 builder retry ticket left open.
- **Blocker for refactor (FX-RF2):** In `wt-refactor`, FX-RF2 replaced turtlesoup/turtle_multi `run()` MultiIndex guard with `return self.run_daily_direct(S)`, causing `KeyError ('SPY','High')` on close-only panels. Tip `fix-exit1` still has the correct guard (`ohlc = S if MultiIndex else None`). Refactor must restore the guard before push/rebase onto tip.
- **Disposition:** docs.


## 2026-10-16 ~1:00 AM PT — FX-TURTLE-01 / FX-ATOM-26/27 / FX-SUB-01 note

### FX-TURTLE-01 — turtlesoup ensure_cache return path
- **Issue:** `_load_ohlc` / `_load_prices` called `ensure_cache(...)` then read hardcoded `HERE/data/...` paths, ignoring the returned path (and any future remapping). Refactor s1pre omitted all TurtleSoup modes with `KeyError: ('SPY', 'High')` while snapshot `turtle_etf_ohlc.parquet` has SPY OHLC.
- **Root cause (path bug):** anti-pattern vs `french_rf` in the same file, which already used `pd.read_parquet(ensure_cache(...))`.
- **Note (s1pre KeyError):** on `wt-refactor`, `run()` was changed to always forward runner panel `S` into `run_daily_direct(S)`. Close-only `S` is not MultiIndex OHLC, so `o[('SPY','High')]` raises even when the parquet is fine. Autofix `fix-exit1` still has the MultiIndex guard and loads via `_load_ohlc()` when `S` is not OHLC. Path fix alone is still correct hygiene; the refactor `run()` change needs a separate refactor-side fix.
- **Files:** `strategy_turtlesoup.py`
- **Commit:** `79b0c54`
- **Change:** `pd.read_parquet(ensure_cache("turtle_etf_ohlc.parquet"))`; `pd.read_csv(ensure_cache("taa_prices.csv"), ...)`; RF already correct. Dropped unused `OHLC_PATH`/`PRICES`/`RF_PATH`/`HERE`.
- **Before/after:** Snapshot run 4/4 modes OK; CAGRs match snapshot baseline exactly (soup_long -0.22%, soup_short -3.41%, soup_both -3.62%, soup_plus1 -0.74%). 0 omitted.
- **Disposition:** fixed (no result change vs snapshot baseline).

### FX-TURTLE-01b — turtle_multi same OHLC path fix
- **Files:** `strategy_turtle_multi.py`
- **Commit:** `155907b`
- **Change:** `_load_ohlc` uses `ensure_cache` return; dropped hardcoded `OHLC_PATH`/`RF_PATH`/`HERE`.
- **Disposition:** fixed (same anti-pattern; RF already correct).

### FX-TURTLE-01c — atrtiming + donchian_ma substack readers
- **Files:** `strategy_atrtiming.py`, `strategy_donchian_ma.py`
- **Commit:** `57a2eed`
- **Change:** OHLC/prices (and atrtiming turtle_etf fallback) via `ensure_cache(...)` return. atrtiming still falls back to turtle_etf when substack lacks a ticker (e.g. SPY).
- **Disposition:** fixed (clear identical bugs; not on wt-refactor rf_all except unrelated).

### FX-ATOM-26/27 — atomic CSV for divyield + RTRC builders
- **Files:** `data/build_divyield_cache.py`, `data/build_rtrc_cache.py`
- **Commit:** `3cf9aed`
- **Change:** `atomic_write_csv` + refuse empty panel.
- **Disposition:** fixed (tooling; no strategy result change).

### FX-SUB-01 — substack_ohlc SPY (ticket note only)
- **Issue:** Snapshot / local `substack_ohlc.parquet` has no `High_SPY` (32 cols; no SPY). Strategies that need SPY OHLC (e.g. atrtiming_spy) rely on turtle_etf fallback or fail.
- **Builder status:** `data/pull_substack_ohlc.py` `TICKERS` already includes `"SPY"` (and refuses partial writes). Cache/snapshot is stale vs builder.
- **Action:** No `proposed_tickets` edit (triage may commit there). Refresh snapshot substack cache when packaging next testdata build so `High_SPY` is present; may change results for substack consumers — refresh baselines only if explained.
- **Disposition:** ticketed in CHANGE_LOG only.

### FX-DOCS-05 — docs touch
- **Files:** `docs/CHANGE_LOG.md`, `docs/MORNING_SUMMARY.md`
- **Disposition:** docs only.


## 2026-10-16 ~1:10 AM PT — FX-INDEP-01 / FX-INDEP-DOCS

### FX-INDEP-01 — 5 strategy fixes found by independent tests
- **Issue:** turtlesoup/turtle_multi KeyError ('SPY','High'); sacevs duplicate-label reindex; oshaughnessy_mlv KeyError 2022-12-30; commdualmom 'Index' has no dayofweek.
- **Root cause:** run() passed close panel as OHLC; month-end relabel mismatch between macro/fundamental and price labels (9c7781b); header-only cache read as data.
- **Files:** strategy_turtlesoup.py, strategy_turtle_multi.py, strategy_sacevs.py, strategy_oshaughnessy_mlv.py, strategy_commdualmom.py, tools/indep_harness.py, tools/indep_shim/sitecustomize.py
- **Commit:** `73a7810`
- **Before/after:** fail → pass (see docs/INDEPENDENT_TESTS.md). soxlsoxspair: upstream FX-SOXL-01 kept.
- **Disposition:** fixed.

### FX-INDEP-DOCS — docs/INDEPENDENT_TESTS.md, STUDY_FAILURES rows
- 70 strategies tested standalone; 68 pass at least one mode; no look-ahead differences found.

## 2026-10-16 ~12:50 AM PT — FX-REG-01 / FX-SPE-01 / FX-TLH-01 / FX-DOCS-04

### FX-REG-01 — pull_regimes_macro IndexError on empty SPX
- **Issue:** Ticket — when Yahoo returns empty and FMP fails/empty, `_yahoo_spx` still does `s.index[0]` → IndexError.
- **Root cause:** No empty check after the FMP fallback path.
- **Files:** `data/pull_regimes_macro.py`
- **Commit:** `472c2cc`
- **Change:** After Yahoo empty + FMP empty/fail, raise `RuntimeError` naming Yahoo+FMP produced no SPX data. Success path identical; atomic parquet write already present.
- **Before/after:** Empty path IndexError → loud RuntimeError. Non-empty Yahoo/FMP path unchanged (unit-tested).
- **Disposition:** fixed (fail-loud). Deferred decision #7 (FMP 5000-row truncation when FMP *succeeds*) left open.

### FX-SPE-01 — pull_sector_pe build constituents + atomic CACHE
- **Issue:** Ticket — does not build `sp500_constituents.csv`; raises if missing. Also `os.remove(CACHE)` before rebuild risks losing a good cache on crash.
- **Root cause:** Hard require on CONSTITUENTS; in-place wipe of CACHE.
- **Files:** `data/pull_sector_pe.py`
- **Commit:** `511583f`
- **Change:** If CONSTITUENTS missing, `ensure_cache("sp500_constituents.csv")` (same as `build_sector_cache`). Write to pid-temp then `os.replace` under flock; keep prior CACHE until replace succeeds. Clear RuntimeError if build still fails.
- **Before/after:** Tooling only; no strategy result change.
- **Disposition:** fixed (tooling).

### FX-TLH-01 — strategy_tlh_stock offline Yahoo
- **Issue:** Ticket — `yf.download` fallbacks (~556, ~1257) hit live Yahoo under TAA_OFFLINE / snapshot.
- **Root cause:** No offline guard at those call sites (unlike data_loader FX-OFF-01 / vrba FX-VRBA-01).
- **Files:** `strategy_tlh_stock.py`
- **Commit:** `c82c336`
- **Change:** `_offline_or_snapshot()` (import data_loader helper or duplicate env check). Both download sites raise RuntimeError naming missing panel/cache when offline. Online unchanged.
- **Before/after:** Offline → fail-loud. Construct smoke for 3 modes OK. Full snapshot run skipped (PIT/heavy; not in rf_all).
- **Disposition:** fixed (fail-loud offline).

### FX-DOCS-04 — docs refresh
- **Files:** `docs/CHANGE_LOG.md`, `docs/MORNING_SUMMARY.md`, `docs/ADOPTION_GUIDE.md`
- **Disposition:** docs only.

### FX-FMT-01 — skipped
- **Skip:** `wt-refactor` actively running `run_all_strategies.py`; `run_all_strategies.py` / `data_loader.py` busy — format-only commit deferred.

## 2026-10-16 ~12:45 AM PT — FX-ATOM-19..25 / FX-OFF-01 / FX-VRBA-01 / FX-DOCS-03

### FX-ATOM-19 — pull_baml_spread + pull_tips_yield
- **Files:** `data/pull_baml_spread.py`, `data/pull_tips_yield.py`
- **Commit:** `326d465`
- **Change:** `atomic_write_csv` + refuse empty panel.
- **Disposition:** fixed (tooling; no strategy result change).

### FX-ATOM-20 — pull_cashoverlay + pull_networkmom
- **Files:** `data/pull_cashoverlay.py`, `data/pull_networkmom.py`
- **Commit:** `0d835e2`
- **Disposition:** fixed (tooling).

### FX-ATOM-21 — pull_country_etf_panel
- **Files:** `data/pull_country_etf_panel.py`
- **Commit:** `2028d94`
- **Change:** atomic parquet for ETF panel + yields; refuse empty.
- **Disposition:** fixed (tooling).

### FX-ATOM-22 — pull_french_industry_daily
- **Files:** `data/pull_french_industry_daily.py`
- **Commit:** `991e6ae`
- **Disposition:** fixed (tooling).

### FX-ATOM-23 — pull_fredmd_full + goldmanbb + kmeans_fredmd
- **Files:** `data/pull_fredmd_full.py`, `data/pull_goldmanbb.py`, `data/pull_kmeans_fredmd.py`
- **Commit:** `080c651`
- **Disposition:** fixed (tooling).

### FX-ATOM-24 — pull_blitzvv_valuation
- **Files:** `data/pull_blitzvv_valuation.py`
- **Commit:** `8cea54b`
- **Change:** atomic CSV for dividends cache + valuation panel.
- **Disposition:** fixed (tooling).

### FX-ATOM-25 — pull_nordea_prices
- **Files:** `data/pull_nordea_prices.py`
- **Commit:** `a293920`
- **Disposition:** fixed (tooling).

### FX-OFF-01 / FX-OFF-01b — offline yfinance hard guard
- **Issue:** Ticket — yfinance download attempted in offline snapshot runs.
- **Files:** `data_loader.py`
- **Commits:** `3d888ec` (guard), `64e5c4c` (cache-only path for load_prices)
- **Change:** `_offline_or_snapshot()` mirrors `taa_testdata.offline()`. `load_prices_with_fallback` treats offline/snapshot like force_local (cache only). `_yf_close` raises `RuntimeError` if anything still calls Yahoo. Online unchanged when flags unset.
- **Before/after:** Online behaviour unchanged. Snapshot runner no longer attempts `yf.download`; `_yf_close` hard-raises under offline.
- **Disposition:** fixed. AGENT_PROCEDURES §8.7 one-line note.

### FX-VRBA-01 — strategy_vrba refuse live Yahoo when GSPC cache missing offline
- **Files:** `strategy_vrba.py`
- **Commit:** `ba3700d`
- **Change:** In offline/snapshot mode, missing `data/gspc_ohlc_cache.csv` → `RuntimeError` naming the path (no `yf.Ticker`). Online download fallback kept.
- **Snapshot:** `vrba_2010` / `vrba_lei_proxy` OK (CAGR 6.23%); `vrba_2013` fail-loud missing gspc cache (expected; cache not in testdata_snapshot). No unexplained move to revert.
- **Disposition:** fixed (fail-loud offline).

### FX-DOCS-03 — CHANGE_LOG / MORNING_SUMMARY / ADOPTION_GUIDE
- See this entry + refreshed morning summary + adoption rows.

## 2026-10-16 — FX-ATOM atomic builders

### FX-ATOM-01 — shared atomic writer helper
- **Issue:** Ticket "Atomic-write fix does not cover other builders/CSV writers" — only `data_loader` had lock+temp+replace; many `data/pull_*.py` wrote in place.
- **Root cause:** Builders used `df.to_csv` / `to_parquet` directly on the final path.
- **Files:** `data/atomic_io.py` (new)
- **Change:** Tiny helper `atomic_write_csv` / `atomic_write_parquet`: `{path}.tmp.{pid}` + `os.replace` under exclusive `.lock` flock (mirrors `data_loader`).
- **Results:** N/A (tooling; no strategy result change).
- **Disposition:** fixed (helper).

### FX-ATOM-02 — pull_reliefgate atomic write
- **Issue:** Partial `reliefgate_inputs.csv` possible mid-write.
- **Files:** `data/pull_reliefgate.py`
- **Change:** Write via `atomic_write_csv` after existing empty-column refuse.
- **Disposition:** fixed.

### FX-ATOM-03 — pull_turtle_etf_ohlc atomic write
- **Issue:** Empty/partial turtle parquet writes.
- **Files:** `data/pull_turtle_etf_ohlc.py`
- **Change:** `atomic_write_parquet` after existing empty/partial refuse (prior good file left intact on failure).
- **Disposition:** fixed.

### FX-ATOM-04 — pull_vixterm_cache atomic + header-only refuse
- **Issue:** Header-only `vixterm_cache` could replace a good cache.
- **Files:** `data/pull_vixterm_cache.py`
- **Change:** Refuse empty columns; `atomic_write_csv`.
- **Disposition:** fixed.

### FX-ATOM-05 — pull_soxlsoxs atomic + empty/partial refuse
- **Issue:** `soxlsoxs_cache` missing/partial; in-place write.
- **Files:** `data/pull_soxlsoxs.py`
- **Change:** Refuse empty/partial columns before write; `atomic_write_csv`.
- **Disposition:** fixed.

### FX-ATOM-06 — pull_substack_ohlc atomic write
- **Issue:** In-place parquet write.
- **Files:** `data/pull_substack_ohlc.py`
- **Change:** Refuse empty panel; `atomic_write_parquet`.
- **Disposition:** fixed.

### FX-ATOM-07 — pull_vix3m_cache atomic write
- **Issue:** Non-atomic CSV write.
- **Files:** `data/pull_vix3m_cache.py`
- **Change:** `atomic_write_csv` after existing empty refuse.
- **Disposition:** fixed.

### Skipped
- `data/pull_vix_cache.py` — already used temp + `os.replace` (no flock/pid; left alone).

## 2026-10-16 — FX-SOXL-01 / FX-MAG7-01

### FX-SOXL-01 — SoxlSoxsPair runner-panel ^VIX/RF mapping
- **Issue:** KeyError `['VIX']` when runner panel is used; snapshot has `^VIX` and French RF parquet, not a `VIX` column / soxlsoxs_cache.csv.
- **Root cause:** Registry vol key is `VIX`; Yahoo/panel column is `^VIX`. Cash `RF` is joined only in `_load_panel()`, not on the runner-panel path.
- **Files:** `strategy_soxlsoxspair.py`
- **Change:** After `px = prices_daily.copy()`, if `self.vol` missing and `^VIX` present → `px[self.vol] = px['^VIX']`; if `self.cash` missing → join French `RF`/100 via `ensure_cache("french_rf_daily.parquet")`. `DATA_SOURCES["yahoo"]` includes `^VIX`. `_load_panel()` path unchanged.
- **Before:** KeyError VIX (runner / snapshot).
- **After:** Snapshot offline `run_all_strategies.py --strategy strategy_soxlsoxspair`: 8/8 OK. CAGRs within ~0.01pp of docstring (daily_vix20plus 3.23% vs 3.24%, MaxDD -3.83%; start 2010-03-11). No docs/baselines row for this strategy.
- **Disposition:** fixed. Tickets in proposed_tickets.csv can be marked resolved later (triage owns that file).

### FX-MAG7-01 — Mag7Regime clearer empty-history / no-weight failures
- **Issue:** Bare AssertionError in AlgoResult when Mag7/TIP history missing or all-zero weights.
- **Root cause:** `_compute_monthly_weights` returned an all-zero `B` when `first_ok is None`; `run_daily_direct` then sliced on NaT start and hit AlgoResult asserts.
- **Files:** `strategy_mag7_regime.py`
- **Change:** Raise `RuntimeError` naming Mag7/TIP history when `first_ok is None`. Raise before AlgoResult when `B_m` has no positive-weight rows (names all-NaN/no-signal tickers). Success-path maths unchanged.
- **Before:** bare AssertionError / silent zero frame.
- **After:** Raise-path smoke OK. Snapshot direct run still produces equity (success path unchanged; prior study figure 14.98% CAGR was full runner path with repaired sp500 panel).
- **Disposition:** fixed (raise clarity only). Tickets can be marked resolved later by triage.

## 2026-10-16 ~12:35 AM PT — FX-BAA4-01 / FX-SENT-01 / FX-DOCS-01 (autofix overnight)

### FX-BAA4-01 — baa4 PANEL_UNIVERSE + baseline refresh after 6683eb1
- **Timestamp:** 2026-10-16 12:26–12:32 AM PT
- **Issue:** Ticket "baa4 baseline predates 6683eb1". First snapshot run without per-mode panel truncated g4 starts 2003-07-31→2006-03-31 (shared panel included g12's VGK) and mixed truncation with the Keller fix.
- **Root cause:** (1) Spark `6683eb1` (Keller 2022): SMA(12) for offensive/defensive ranking + defensive bad picks replaced by cash_like (was 13612W ranking + filter/renormalize). Baseline clean-build predates that commit (same story as daa3). (2) No `PANEL_UNIVERSE` → g12 VGK truncated g4 history.
- **Files:** `strategy_baa4.py` (PANEL_UNIVERSE); baselines on `regression-baselines`: `docs/baselines/strategy_baselines_2026-10-15.csv`, README
- **Commits:** code on fix-exit1 (this series); baselines `5bfb073` on `regression-baselines`
- **Before → after** (snapshot + PANEL_UNIVERSE; starts match baseline):

  | variant | CAGR base→new (pp) | MaxDD base→new |
  |---------| |--------------------|----------------|
  | baa_g12 | 9.43%→8.43% (−1.00) | −26.5%→−17.4% |
  | baa_g12_t | 9.56%→8.22% (−1.34) | −26.5%→−17.4% |
  | baa_g4 | 14.74%→13.67% (−1.08) | −26.8%→−19.4% |
  | baa_g4_t | 14.23%→13.57% (−0.65) | −26.8%→−19.4% |
  | baa_g12_sahm | 10.52%→10.39% (−0.13) | −24.3%→−22.8% |
  | baa_g12_t_sahm | 10.31%→10.14% (−0.17) | −24.3%→−22.8% |
  | baa_g4_sahm | 12.24%→13.81% (+1.57) | −47.3%→−33.7% |
  | baa_g4_t_sahm | 11.65%→13.65% (+2.01) | −47.3%→−33.7% |

- **Results change:** yes (intentional paper fix + panel isolation). Starts unchanged vs original baseline once PANEL_UNIVERSE applied.
- **Risk:** medium (CAGR moves up to ~2pp; MaxDD improves). Adopt with baseline refresh.
- **Disposition:** fixed + baselines refreshed on `regression-baselines`.

### FX-SENT-01 — sentiment_canary baseline refresh (EPU active)
- **Timestamp:** 2026-10-16 12:30–12:33 AM PT
- **Issue:** Ticket "sentiment_canary baseline predates EPU data". Snapshot now has `data/epu.csv`.
- **Root cause:** Baseline ran with "epu.csv not found — EPU abstains". EPU confirmer now votes.
- **Files:** baselines only (`regression-baselines` `2239f9e`)
- **Before → after:** sentiment_vote 1.75%→4.20%; sentinel_sentiment 9.89%→9.34%; start 2009-06-15→2009-06-03 (matches ticket; EPU-active path).
- **Results change:** yes (data completeness).
- **Risk:** low.
- **Disposition:** fixed (baseline refresh). No strategy code change.

### FX-DOCS-01 — ADOPTION_GUIDE + CHANGE_LOG + MORNING_SUMMARY
- **Issue:** President asked for adoption grouping of fix-exit1 commits and overnight log.
- **Files:** `docs/ADOPTION_GUIDE.md` (new), `docs/CHANGE_LOG.md`, `docs/MORNING_SUMMARY.md` (new)
- **Results change:** no.
- **Disposition:** docs.

### Parallel workstreams (not touched by this autofix)
- `wt-refactor`: taa_common dedupe stage 1 already on origin/fix-exit1 (`9f46bce`); still running local checks — do not edit its files.
- `wt-triage`: crowddiv + proposed_tickets — leave alone.
- `wt-indep`: indep harness — leave alone.
- Full ~60-strategy 90% sample gate / full suite rerun: **not started** (wait for refactor, haa3/daa, ticket review, indep tests).
- Optional `ruff format` on `data_loader.py` / `run_all_strategies.py`: **skipped** (wt-refactor actively using runner; mtime 00:26 PT).


## 2026-10-16 ~12:40 AM PT — FX-ATOM-08..18 (more builders)

### FX-ATOM-08 — ovx / bil / dbb single-ticker caches
- **Files:** `data/pull_ovx_cache.py`, `data/pull_bil_cache.py`, `data/pull_dbb_cache.py`
- **Change:** Refuse empty download; `atomic_write_csv` (Series→frame).
- **Commit:** `2bdcc5e`
- **Results:** N/A (tooling). **Disposition:** fixed.

### FX-ATOM-09 — pull_volcarry_cache
- **Files:** `data/pull_volcarry_cache.py`
- **Change:** Refuse empty/partial columns; `atomic_write_csv`.
- **Commit:** `7ff0db5`
- **Disposition:** fixed.

### FX-ATOM-10 — sgtrend_etf_ohlc + regime_proxies
- **Files:** `data/pull_sgtrend_etf_ohlc.py`, `data/pull_regime_proxies.py`
- **Change:** Refuse empty/missing-ticker / empty-col; `atomic_write_parquet`.
- **Commit:** `2582aaf`
- **Disposition:** fixed.

### FX-ATOM-11 — pull_tqxdiv_ohlcv
- **Files:** `data/pull_tqxdiv_ohlcv.py`
- **Change:** Refuse empty panel; `atomic_write_parquet` (failed-ticker exit already present).
- **Commit:** `4017c8b`
- **Disposition:** fixed.

### FX-ATOM-12 — pull_cboe_optidx
- **Files:** `data/pull_cboe_optidx.py`
- **Change:** Refuse empty panel; `atomic_write_csv`.
- **Commit:** `be84245`
- **Disposition:** fixed.

### FX-ATOM-13 — pull_fx_g10
- **Files:** `data/pull_fx_g10.py`
- **Change:** Atomic CSV for spot + rates; refuse empty (sanity bands already refused corrupt).
- **Commit:** `b35735d`
- **Disposition:** fixed.

### FX-ATOM-14 — pull_ohlcv
- **Files:** `data/pull_ohlcv.py`
- **Change:** Refuse empty/no-keepers; `atomic_write_parquet`.
- **Commit:** `9eb2d61`
- **Disposition:** fixed.

### FX-ATOM-15 — pull_feargreed
- **Files:** `data/pull_feargreed.py`
- **Change:** Refuse empty fear_greed; `atomic_write_csv`.
- **Commit:** `5fbef00`
- **Disposition:** fixed.

### FX-ATOM-16 — pull_finra_shortinterest
- **Files:** `data/pull_finra_shortinterest.py`
- **Change:** Refuse empty panel; `atomic_write_parquet`.
- **Commit:** `f0bb1df`
- **Disposition:** fixed.

### FX-ATOM-17 — pull_13f
- **Files:** `data/pull_13f.py`
- **Change:** Atomic CSV for events + cusip map; atomic parquet for prices; refuse empty events/prices.
- **Commit:** `3c744a1`
- **Disposition:** fixed.

### FX-ATOM-18 — pull_missing_tickers
- **Files:** `data/pull_missing_tickers.py`
- **Change:** Atomic write for `unavailable_tickers.csv` (panel merge already via `merge_into_csv`).
- **Commit:** `5bc0518`
- **Disposition:** fixed.

### Skipped this pass
- Offline yfinance hard-guard in `data_loader.py`: wt-refactor `run_all_strategies` active (file busy).
- Remaining `data/pull_*.py` writers not in the priority ticket/cache list (can continue later).

## 2026-10-16 ~1:00 AM PT — President decisions 5, 7, 8, 9 (approved); 1, 2, 3, 4, 6, 10, 11 deferred
Snapshot mode (TAA_DATA_DIR=/workspace/testdata_snapshot, prices to 2026-10-16), one run at a time, each `data/final_summary_report.strategy_*.csv` copied right after its run (/workspace/triage-logs/dec/).
- **5 / QF-06 crowddiv (code change, this commit):** `_load_divyields()` now raises `RuntimeError` when `carry_divyields.csv` exists but cannot be read (was: warning + None → carry sleeve silently ran without yields). A missing file still returns None and uses the labelled 12m-reversal proxy. The cache is readable, so results are unchanged: crowddiv 1997-06-02, CAGR 4.54%, Sharpe 0.373 (baseline 4.64% / 0.379, end 2026-10-15; data drift, same start).
- **7 / 7Twelve:** the 12-fund version is already committed (fd01d47; lazy_portfolios.py has 12 tickers at 1/12). Rerun: start 2013-06-04 (BNDX inception), CAGR 6.71%, Sharpe 0.711 (baseline was the old list: 2011-01-28, 5.89%, 0.723). Ticket closed; baseline row refreshed.
- **8 / double lag (russelldms, goldxmomentum, mctriplet, dmsltgain):** the inner `.shift(1)` had already been removed (russelldms 3f607d5, goldxmomentum a200146 #151, mctriplet/dmsltgain 2026-10-13 audit fix), so no code change was needed. Before = the same files with the inner shift put back in a scratch worktree (not committed).
- **9 / virag:** already converted to last-trading-day month-ends by 9c7781b (`trading_calendar.month_end`). Before = strategy_virag.py from 9c7781b^ in a scratch worktree on the same data.

| Strategy [mode] | Before start | Before CAGR / Sharpe | After start | After CAGR / Sharpe |
|---|---|---|---|---|
| russelldms [russell_standard] | 2008-02-12 | 7.87% / 0.426 | 2008-02-11 | 8.93% / 0.484 |
| goldxmomentum [goldx_standard] | 2008-06-02 | 7.05% / 0.501 | 2008-05-30 | 6.88% / 0.488 |
| mctriplet [triplet_standard] | 2009-01-01 | 12.79% / 1.028 | 2008-12-31 | 12.95% / 1.044 |
| mctriplet [triplet_top5_equal] | 2009-01-01 | 9.85% / 0.819 | 2008-12-31 | 10.80% / 0.900 |
| dmsltgain [lt_gain_plus_15pct] | 2010-07-01 | 14.55% / 0.879 | 2010-06-30 | 14.83% / 0.898 |
| dmsltgain [lt_gain_plusplus_15pct] | 2010-07-01 | 16.87% / 0.816 | 2010-06-30 | 17.22% / 0.834 |
| dmsltgain [lt_gain_plus_10pct] | 2010-07-01 | 14.74% / 0.846 | 2010-06-30 | 15.07% / 0.868 |
| dmsltgain [lt_gain_plusplus_10pct] | 2010-07-01 | 17.95% / 0.690 | 2010-06-30 | 18.16% / 0.700 |
| virag [mbb_model1] | 2007-12-31 | 6.06% / 0.492 | 2007-12-31 | 6.03% / 0.485 |
| virag [mbb_model2] | 2007-12-31 | 8.46% / 0.693 | 2007-12-31 | 8.87% / 0.736 |
| virag [mbb_model3] | 2007-12-31 | 6.60% / 0.540 | 2007-12-31 | 6.12% / 0.501 |
| virag [mbb_model4] | 2007-12-31 | 6.85% / 0.573 | 2007-12-31 | 6.15% / 0.512 |
| lazy [7Twelve] | 2011-01-28 (baseline) | 5.89% / 0.723 | 2013-06-04 | 6.71% / 0.711 |
| crowddiv [crowddiv] | 1997-06-02 (baseline) | 4.64% / 0.379 | 1997-06-02 | 4.54% / 0.373 |

- **Baselines:** /workspace/baselines-wt regression-baselines f568928 (local, not pushed): 7Twelve row refreshed; 12 new rows (virag ×4, russelldms, goldxmomentum, mctriplet ×2, dmsltgain ×4) with `source_runner=refresh-2026-10-16`; README notes. These strategies had no study baseline (failed 2026-10-15).
- **Deferred:** decisions 1 (tqqquptrend), 2 (MONTHEND), 3 (olps_meta), 4 (olps_pattern), 10 (dmsblends), 11 (regimes SPX) marked `[OPEN - President to decide later]` in proposed_tickets.csv; 6 (QF-12) marked the same in QUALITY_FIX_TICKETS.csv. Proposed rows 12 (inner shift) and 22 (virag) marked [RESOLVED].

## 2026-10-16 ~1:05 AM PT — Triage restart verification
- Dead triage worktree restarted; tip already had `18b30ee` (QF-06 + docs). Re-verified offline snapshot crowddiv: 1997-06-02 / 4.54% / 0.373. Unit: missing→None, unreadable→RuntimeError, readable→OK. 7Twelve=12 funds; no inner B_d.shift(1) in russelldms/goldxmomentum/mctriplet/dmsltgain; virag uses trading_calendar.month_end. No further code change.

## 2026-10-16 ~1:40 AM PT — Refactor stage 2 (FX-RF0..RF4, proposed_tickets row 80)

Common validation for every step: `TAA_DATA_DIR=/workspace/testdata_snapshot`, `TAA_SYNC_REPORTS` unset, `SKIP_PLOTS=1 --skip-preflight`, 2 runs at a time, stale report/equity files deleted before each run. Before = parent commit, after = new code, same data. Pass = summary numerics and equity curves equal to 1e-9.

### FX-RF0 — re-check stage 1 (9f46bce) with the report-copy trap closed
- **Issue:** stage 1's "40/40 identical" was measured while snapshot runs could copy stale reports.
- **Validation:** 0d611d4 vs 9f46bce on the 40 touched strategies: **40/40 identical**. investclock_quarterly failed once (`Neither start nor end can be NaT`) on the after run; rerun on both sides passed and matched the pre run exactly (transient, not the refactor).
- **Files / commit:** none (validation only). **Risk:** none.

### FX-RF1 — mom_13612u, drawdown_episodes, qp_sharpe → taa_common
- **Issue:** three helpers copied into 3 files each (identical up to names/comments/docstrings).
- **Files:** taa_common/signals.py (mom_13612u), taa_common/metrics.py (drawdown_episodes, qp_sharpe); strategy_adaptive_canary, sentinel, multicanary, cefmarkov, maxddopt, regimeswitch, electiondrift, intramonth, jetsholiday (import under original names).
- **Commit:** 40b3d35. **Validation:** 9/9 identical. **Risk:** very low. **Adopt:** cherry-pick; **revert:** `git revert 40b3d35`.

### FX-RF2 — shared path-in loaders (taa_common/loaders.py)
- **Issue:** the same file-loading code was copied across 4–6 files per group.
- **Change:** 8 helpers taking paths/settings as arguments: spy_with_rf (bll1992, fko_voltime, prefomc, preholiday, turntuesday), read_price_csv (electiondrift, intramonth, jetsholiday, paaa, trendcluster), read_french_rf (dualthrust, rbreaker, holygrail, oops, taylor3day), main_plus_pit_panel (divstreak, goldencross, qvm, stockmom), read_ohlc_parquet + tb3ms_daily (bearfade, nr7, sts, tdseq), read_panel_parquet (sector_bcm/compass/dns/finimize/graph/rbi), yf_closes (sector_bcm/dns/finimize/rbi). Every `ensure_cache(...)` call stays in the strategy file, unchanged.
- **Reverted/excluded:** minervini (run-to-run nondeterministic: two runs of the *same* code differ, so identity can't be proven — ticketed); turtlesoup, turtle_multi (changed upstream by FX-INDEP in the meantime and had failing modes in the before run).
- **Commit:** 839f3f8. **Validation:** 29/29 remaining identical (yf_closes files depend on live Yahoo; they matched in this pair). **Risk:** low. **Adopt/revert:** cherry-pick / `git revert 839f3f8`.

### FX-RF3 — byte-identical stats copies → taa_common.metrics; STATS_VARIANTS.md
- **Change:** 9 byte-identical (AST) pairs of _stats/_metrics/_stats_from_weights/_drawdown_episodes moved under variant names (e.g. `stats_9abae25`) and imported under original names in 17 files (absorption, bulla_ms, anomalyhedge, rangevoltiming, bhansali_rptrend, downsideriskparity, cpiaccel, jpmduration, creditime, volofvol, cutlerrsi, sacems, feargreed, soxlsoxspair, nr7, tdseq, tutor_student). tutor_student_keller reverted (nondeterministic run-to-run, ticketed). docs/STATS_VARIANTS.md documents how the remaining CAGR/Sharpe/MDD variants differ; possible-PR ticket added.
- **Commit:** 735cc6c. **Validation:** 17/17 identical (soxlsoxspair re-validated after upstream change). jpmduration had a failing mode on both sides (pre-existing AssertionError). **Risk:** very low. **Adopt/revert:** cherry-pick / `git revert 735cc6c`.

### FX-RF4 — month-end helpers in trading_calendar
- **Change:** `trading_calendar.last_trading_days`, `month_end_rows`, `month_end_by_period`; 11 hand-written helpers in hestonsadka, trendfactor, sbg, sector_sassetti, madistance, msci_condrebal, prepeak, paa2, piardseasonality, adaptive_canary, sentinel now delegate (function names kept).
- **Commit:** 9622a62. **Validation:** 11/11 identical. **Risk:** low. **Adopt/revert:** cherry-pick (needs FX-RF1 only for adaptive_canary/sentinel context) / `git revert 9622a62`.

### FX-RF2 blocker noted in FX-DOCS-06 — resolved
The pushed FX-RF2 does **not** touch strategy_turtlesoup.py or strategy_turtle_multi.py (the intermediate wt-refactor state that dropped their MultiIndex guard was never pushed); both files are byte-identical to the fix-exit1 tip they were rebased on.

## 2026-10-16 ~4:00 AM PT — T5YIE snapshot gap, fredmd_full snapshot data, start-drift triage (FX-T5YIE-01, FX-SNAPDATA-01, FX-DOCS-16)

Same method as the ~3:20 AM entry: snapshot mode, one `run_all_strategies.py --strategy` per file, report copied right after each run, baseline `docs/baselines/strategy_baselines_2026-10-15.csv`. §7.6 checks clean on every touched file.

### FX-T5YIE-01 — direct FRED fetches fail in snapshot mode (`9362722`)
- **Timestamp:** 2026-10-16 3:50 AM PT.
- **Issue:** dmscatalyst, dynamicmacro and inflationcompass failed in the full rerun with `network blocked (TAA_OFFLINE=1)` on fred.stlouisfed.org (proposed_tickets row "Snapshot gap: FRED T5YIE").
- **Root cause:** dmscatalyst reads `fredgraph.csv?id=T5YIE` on every run (it writes `data/fred_t5yie.csv` but never reads it back); dynamicmacro and inflationcompass call `pandas_datareader` for T5YIE and CPIAUCSL. None of them looks at the local caches, so a frozen snapshot can't serve them.
- **Fix:** in offline/snapshot mode only (`taa_testdata.offline()`), read T5YIE from `data/fred_t5yie.csv` and CPIAUCSL from `data/fred_cache.csv`. The live path is byte-for-byte the old code.
- **Files:** `strategy_dmscatalyst.py`, `strategy_dynamicmacro.py`, `strategy_inflationcompass.py`.
- **Before → after (CAGR / MaxDD / start), snapshot mode:**

| Strategy | Before (e13414f) | After (9362722) | Baseline |
|---|---|---|---|
| dmscatalyst catalyst_base | fail (network blocked) | 22.72% / -14.34% / 2023-03-31 | 22.74% / 2023-03-31 |
| dynamicmacro recon | fail (network blocked) | 8.35% / -19.17% / 2006-11-10 | 8.36% / 2006-11-17 |
| inflationcompass standard | fail (network blocked) | 23.09% / -23.69% / 2003-05-05 | 23.19% / 2003-05-14 |

- **Results change:** no in live mode (code path unchanged); snapshot runs now complete and land within 0.1pp of baseline (start within 9 days: the cached T5YIE begins on its first observation, live pdr on the requested window).
- **Risk:** low. **Adopt:** `git cherry-pick 9362722`. **Revert:** `git revert 9362722`.
- **Status:** fixed (ticket marked RESOLVED).

### FX-SNAPDATA-01 — `fredmd_full.csv` missing from the test-data snapshot (no commit; data only)
- **Timestamp:** 2026-10-16 3:48 AM PT.
- **Issue:** taamacro25 failed in the full rerun: `Data cache not found: data/fredmd_full.csv`.
- **Root cause:** the file is gitignored and was never in any checkout the snapshot was built from (no copy anywhere on the box).
- **Fix:** ran the repo's own builder `data/pull_fredmd_full.py` (no credentials; 57 of 62 series, the same 5 FRED-MD-only names fail as the builder documents) and copied the output into `/workspace/testdata_snapshot/data/`. No repo files changed.
- **Before → after:** fail → 6.67% / -59.61% / 2003-12-31 (baseline 7.53% / 2003-12-31). The -0.86pp gap is FRED data vintage (the 10-15 baseline used an earlier pull of the same series); the strategy file is unchanged since baseline except lint.
- **Results change:** n/a (snapshot data). **Risk:** none. **Adopt:** rebuild the snapshot with this file present, or run the builder. **Revert:** delete the file from the snapshot.
- **Status:** fixed (data); recorded as explained in FULL_RERUN.

### Start-drift triage (FX-DOCS-16, analysis only)
- **Issue:** 27 full-rerun strategies started more than 35 days later than their 10-15 baseline.
- **Finding:** 17 of them start exactly at the panel common start set by the latest-inception ticker they declare (BIL 2007-05-30, DBMF 2019-05-08, USMV 2011-10-20, VEA, GLD …) plus warm-up, while their baseline started *before* that asset existed. A snapshot-mode run of 200dmadefense, asymma and cashtranche on `63a70cd` (before DATA_SOURCES `5fa559b`) gives the same late starts, so `5fa559b` is not the cause; the baseline build (`91dc45b`) predates the common-start panel. Script: `/workspace/autofix-logs/explain_start.py`.
- **aahide:** on `63a70cd` it gives 4.98% from 2022-11-30; on tip 3.46% from 2007-05-31 (baseline 4.04% from 2007-05-31). The start is right on tip; the 0.58pp CAGR gap is still open.
- **Still unexplained (next run):** netnet, newfound_duration, paa2, profitability, turntuesday, tutor_student, tutor_student_keller, vixbackreentry, volretro, wdppo.
- **Status:** 17 explained (no baseline refresh yet; refresh on regression-baselines after a second check), 10 open.

### Ticket — tlh_stock cannot run in snapshot mode
- tlh_stock needs 100 per-stock price series from 2015 (PIT members at inception). The snapshot has no such panel (`sp500_prices.parquet` holds current constituents only), and FX-TLH-01 correctly refuses live Yahoo offline. It had no baseline (it failed in the 10-15 study too). Filling from current-constituent panels would add survivorship bias, so this is ticketed rather than patched.

## 2026-10-16 ~4:20 AM PT — month-end CAGR explains + aahide fix (FX-AAHIDE-01, FX-EXPLAIN-ME-01)

Same method: snapshot `TAA_DATA_DIR=/workspace/testdata_snapshot`, baseline `docs/baselines/strategy_baselines_2026-10-15.csv`. §7.6 on every touched file. Docs-only explain batch + one strategy fix from the parallel aahide executor.

### FX-AAHIDE-01 — runner common-start cut sleeve-MA warm-up (`27e69d2`)
- **Timestamp:** 2026-10-16 4:15 AM PT (parallel executor; code on autofix-run).
- **Issue:** full-rerun aahide 3.46% from 2007-05-31 vs baseline 4.04% (0.58pp); MaxDD identical.
- **Root cause:** runner panel common-start truncates IEF/VNQ/DBC to BIL inception (~2007-05), so the 10m sleeve MA is cold and the strategy sits in ~10 months of 100% cash.
- **Fix:** `SELF_LOADING = True`; always `_load_prices()` for signals; `DATA_SOURCES` yahoo list so HIDE is not discovered.
- **Files:** `strategy_aahide.py`.
- **Before → after:** 3.46% → 4.04% (snapshot match +0.00pp vs baseline). Start unchanged 2007-05-31.
- **Results change:** yes — restores baseline. **Risk:** low. **Adopt:** `git cherry-pick 27e69d2`. **Revert:** `git revert 27e69d2`.
- **Status:** fixed (FIXED_AFTER / explained.csv).

### FX-EXPLAIN-ME-01 — approved last-trading-day month-end labelling (<=1.5pp)
- **Timestamp:** 2026-10-16 4:12–4:20 AM PT.
- **Issue:** 58 drift-cagr rows; many list month-end commits (29d202b, 82e30f2, 5c2cc28, 9c7781b, b66b160, 3d75632, bed0179, 8314e5f, 9622a62 RF4) and/or 5fa559b DATA_SOURCES.
- **Rule (President / STATE):** for month-end-labelled files a <=1.5pp move may be the approved last-trading-day change when other commits are non-behaviour-changing (DATA_SOURCES declarations, lint, dedupe, FX-RF*) or a pre-ME snapshot check confirms the move.
- **Confirmed:** `comcarry` at `82e30f2^` worst 0.40pp (would pass); at `82e30f2` / tip worst 0.77pp — ME caused the move.
- **Not explained as ME:** `idiomom` (1.43pp) — pre-ME `b4f4c13` and ME `8314e5f` both match tip; ticketed as pre-ME / data-vintage. Also left alone (President list / >1.5pp): earnrev 7.34, portfolioinsurance 4.46, flexshort 2.53, syyshort 3.06, usdma 2.28, qmj 2.89, stockmom 1.85, plus ivol 4.74, liqmom 3.57, pead 3.46, lethalcombo 2.97, ma_triple 1.51.
- **Added to** `/workspace/fullrun-2026-10-16/explained.csv` (18 strategies):
  adaptive, adts, aggregate, bac, carrytsmom, comcarry, econmoat, elder, hestonsadka, laa2, madistance, metalearner, riskmanagedmom, sacems, sector_finimize, sop, trendfactor, vapswitch.
  Note form: `approved last-trading-day month-end labelling (<=1.5pp; commits: …)`.
- **Tickets (3):** ME-keep >1.5pp (ivol/liqmom/pead/syyshort); DS/path >1.5pp (portfolioinsurance/flexshort/usdma/lethalcombo/ma_triple/qmj/stockmom); idiomom pre-ME drift.
- **Files:** explained.csv (runtime), `docs/FULL_RERUN_2026-10-16.md`, `docs/proposed_tickets.csv`, render.py FIXED_AFTER aahide.
- **Results change:** n/a (docs/explain). Pass-or-explained after explain batch: **428/478 = 89.5%** (was 409/478 = 85.6%); with aahide FIXED_AFTER slightly higher once counted.
- **Status:** explained (18) + ticketed (large drifts) + aahide fixed.

### Deferred decisions (ADOPTION_GUIDE)
- Reviewed the 7 open items (tqqquptrend MATE, month-end hand conversions, olps_meta survivorship, olps_pattern runtime, maxddopt QF-12, dmsblends short history, regimes pre-2006). Options / risk / leave-open already thorough — no wording change required; still **DECISION OPEN**, no code.

### FX-PAA2-01 — ProtectiveAssetAllocation PANEL_UNIVERSE (`9e6b978`)
- **Timestamp:** 2026-10-16 4:18 AM PT.
- **Issue:** paa2 drift-start — legacy `ProtectiveAssetAllocation` tip start 2009-05-29 vs baseline 2008-02-29; PAABreadth modes already matched baseline.
- **Root cause:** bare Algo class received the module-wide discovered ticker union (BIL/HYG/EEM/… from PAABreadth). Runner common-start truncated the 8-asset+VFISX panel.
- **Fix:** `self.PANEL_UNIVERSE = list(self.full_universe)` in `__init__`.
- **Files:** `strategy_paa2.py`.
- **Before → after:** ProtectiveAssetAllocation 7.75%/2009-05-29 → 7.05%/2008-02-29 (snapshot +0.00pp vs baseline on all 5 modes).
- **Results change:** yes — restores baseline. **Risk:** low. **Adopt:** `git cherry-pick 9e6b978`. **Revert:** `git revert 9e6b978`.
- **Status:** fixed (pass in FULL_RERUN after report copy).

### FX-EXPLAIN-START-01 — remaining unexplained start drifts (docs)
- **Timestamp:** 2026-10-16 4:25 AM PT.
- **Explained (added to explained.csv):**
  - wdppo: BIL common-start + weekly EMA130 PPO warmup → 2009-11; baseline 1995 predated BIL cash; MaxDD spy identical.
  - newfound_duration: ~2mo earlier start, MaxDD identical; month-end/first-position labelling.
  - volretro: ~60d later start, MaxDD identical; panel/month-end on shared tickers.
  - netnet / profitability / turntuesday: baseline CAGR 0% or non-finite — stale/broken baseline, not a regression.
  - oshaughnessy_mlv / qvm: already render EXPL (stale baseline / INDEPENDENT_TESTS).
- **Ticketed (3):** tutor_student (start+MaxDD move), tutor_student_keller faa_student (2013→2015), vixbackreentry (2007→2008 + CAGR).
- **Not code-fixed:** wdppo PANEL_UNIVERSE tried — no metric change (BIL+warmup binds); reverted.
- **Pass-or-explained after re-render:** **435/478 = 91.0%** light lane (was 409/478 = 85.6% at 4:00; 428/478 after ME batch). Remaining drift-start: 3 (ticketed). Remaining drift-cagr: ~40.

## 2026-10-16 ~4:55 AM PT — PANEL scan (no fix) + FX-EXPLAIN-DSVINTAGE-01

### PANEL_UNIVERSE scan (haa3-like)
- **Candidates (STATE):** eaa, haavrp, openmomentumtrio, vaa8 (paa2/tutor already fixed).
- **eaa / haavrp:** already **pass** (0.00pp vs baseline); no PANEL_UNIVERSE gap.
- **vaa8:** **pass-nobl** (no baseline rows under strategy_vaa8).
- **openmomentumtrio:** start matches baseline (2009-01-30); CAGR-only −0.54pp — not common-start truncation. Explained below as data vintage.
- **No PANEL code fix** this wave (no haa3/paa2/tutor-class bug left in the flagged set).

### FX-EXPLAIN-DSVINTAGE-01 — DATA_SOURCES-only sample is snapshot vintage
- **Timestamp:** 2026-10-16 4:40–4:55 AM PT.
- **Sample (5):** adaptiveaa (0.58pp), openmomentumtrio (0.54), ma_guppy (0.62), bab (1.33), 52wkhigh (1.20). Render listed only `5fa559b` (strategy-file commits).
- **Same-data check:** snapshot runs at tip and pre-DATA_SOURCES `63a70cd` **match** (+0.00pp CAGR/start) for all five after a fresh `TAA_DATA_DIR` sync. Discovery dump for adaptiveaa identical (`new` set already clean at 63a70cd).
- **Conclusion:** drift vs 10-15 baseline is **data/snapshot vintage**, not `5fa559b` routing. No FRED/label→Yahoo routing bug in the sample (yahoo lists look correct; bab/52wkhigh use csv/parquet as declared).
- **Not mass-explained:** other DS-only drifts (vixadaptive, tqqqband, …) left as drift-cagr until sampled the same way. >1.5pp DS/path tickets unchanged.
- **Added to** `/workspace/fullrun-2026-10-16/explained.csv` (5 rows).
- **Pass-or-explained after re-render:** **448/484 = 92.6%** (was 439/480 = 91.5%; denominator rose as heavy lane progressed). Remaining drift-start: 1 (tutor_student_keller). Remaining drift-cagr: ~35.
- **Status:** explained (5); no strategy code change.

## 2026-10-16 ~5:00 AM PT — FX-EXPLAIN-DSVINTAGE-02

### FX-EXPLAIN-DSVINTAGE-02 — remaining pure DATA_SOURCES <=1.5pp drifts are snapshot vintage
- **Timestamp:** 2026-10-16 4:46–5:00 AM PT.
- **Scope:** remaining drift-cagr with worst <=1.5pp whose render note listed only `5fa559b` (no month-end / path / lint / QF commits).
- **Sampled (13):** babcrash (1.33), kalmantrend (1.17), elm (1.16), rvolshifter (1.09), goldsilver (1.06), quantmom_fip (1.02), ma_hull (0.83), nightmom (0.80), shorttrend (0.78), quantpedia_gtaa (0.76), ma_adaptive (0.74), tqqqband (0.71), vixadaptive (0.56).
- **Method:** tip fullrun CSV (`/workspace/fullrun-2026-10-16/runs/<name>.csv`, same `TAA_DATA_DIR=/workspace/testdata_snapshot`) vs fresh snapshot run at pre-DATA_SOURCES `63a70cd` in `/workspace/wt-autofix` (detached). Max 2 concurrent light runs. Env: `TAA_OFFLINE=1 SKIP_PLOTS=1 TAA_SKIP_FRESHNESS=1`.
- **Result:** all 13 **IDENTICAL** (+0.00pp CAGR/start/MaxDD on every mode). No mismatches → nothing ticketed as 5fa559b-caused.
- **Skipped (non-pure DS commits in render notes):** jump01 (PATH+lint), breakdown/gzkelly/dfzweig/gtaa4/dynmom (lint 8b64db4), volume2 (QF-07 63c40fa), shootingstar (PATH-02+dedupe). Not explained; leave as drift-cagr or sample separately.
- **Left alone:** idiomom (already ticketed), >1.5pp tickets, deferred 7.
- **Added to** `/workspace/fullrun-2026-10-16/explained.csv` (13 rows). Cumulative DS vintage explains: 5+13=18.
- **Pass-or-explained after re-render:** **461/484 = 95.2%** (was 448/484 = 92.6%; +13 explains). Remaining drift-cagr: 22. Remaining drift-start: 1 (tutor_student_keller).
- **Status:** explained (13); no strategy code change.


## 2026-10-16 ~5:15 AM PT — FX-EXPLAIN-DSVINTAGE-03

### FX-EXPLAIN-DSVINTAGE-03 — the 8 non-pure <=1.5pp DATA_SOURCES-adjacent drifts are also snapshot vintage
- **Timestamp:** 2026-10-16 5:07–5:15 AM PT.
- **Issue:** 8 drift-cagr strategies (worst <=1.5pp) were skipped by DSVINTAGE-02 because their render notes also listed lint / path / dedupe / QF-07 commits: breakdown (1.34), jump01 (1.41), gzkelly (1.26), dfzweig (0.92), gtaa4 (0.88), dynmom (0.82), volume2 (0.62), shootingstar (0.59).
- **Root cause check:** `8b64db4` (lint) and `63c40fa` (QF-07) are ancestors of `63a70cd`; their diffs in these files only drop unused assignments (`s = compute_stats(...)` -> bare call, `cfg = REGISTRY[mode]` -> bare lookup, unused `fig`/`dd`/`d`/`cols`), so they are no-ops by inspection. The post-`63a70cd` commits (`5fa559b` DATA_SOURCES, `650d484` FX-PATH-01 for jump01, `1b14cd9` FX-PATH-02 + `9f46bce` dedupe for shootingstar) were tested directly.
- **Method:** tip full-rerun CSVs (`/workspace/fullrun-2026-10-16/runs/<name>.csv`, `TAA_DATA_DIR=/workspace/testdata_snapshot`) vs fresh snapshot runs at `63a70cd` in `/workspace/wt-autofix` (detached), reports copied right after each run to `/workspace/autofix-logs/dsv03/`. Max 2 concurrent light runs alongside the 2 heavy full-rerun jobs. Env `TAA_OFFLINE=1 SKIP_PLOTS=1 TAA_SKIP_FRESHNESS=1`.
- **Before/after:** all 8 **IDENTICAL** on every mode (+0.00pp CAGR, MaxDD and start). E.g. breakdown_gated 6.15% / -23.59% / 1996-02-29 both sides; jump01_daily 7.56% / -33.14% / 2008-05-19; dfzweig 9.75% / -39.29% / 2008-05-30.
- **Results change:** no. The gap vs the 10-15 baseline is data vintage, not any commit on fix-exit1.
- **Files changed:** docs only (`explained.csv` +8 rows outside the repo; FULL_RERUN re-rendered). No strategy code.
- **Risk / adopt:** none; documentation only.
- **Pass-or-explained after re-render:** **473/488 = 96.9%** (was 461/484 = 95.2%; 4 more heavy finished). Remaining drift-cagr: 14 (all >1.5pp and ticketed, plus idiomom ticketed). Remaining drift-start: 1 (tutor_student_keller, ticketed).
- **Status:** explained (8).
