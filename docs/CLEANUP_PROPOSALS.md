> **Ticket-system retirement (2026-10-16):** `docs/proposed_tickets.csv`,
> `docs/QUALITY_FIX_TICKETS.csv`, and `docs/problem_reports.db` are **retired** —
> kept for history only, do not add to them. GitHub Issues is the system of
> record. References to these files below are historical.

# Cleanup Proposals (beyond planned work)

**Date:** 2026-10-16 PT
**Branch:** `fix-exit1` (analysis worktree; docs only)
**Scope:** Ideas **not** already owned by: `taa_common` stage-1 dedupe, shared loader/stats/month-end helpers, declared-modes / scripts+tests move / PIT-universe tickets, or the *framework* for `DATA_SOURCES` (gap close for leftovers is still listed below).
**Method:** Static counts on 517 `strategy_*.py` + shared modules. Batch 1 at `9f46bce`; overnight batch 2 re-scanned at `951de51` (post FX-RF4 / ISTEC-02 / ATOM-28); overnight batch 3 re-scanned at `c68c289` (post FX-REGPROBE-01 / PATH-02b). No strategy code changed.

Related: `docs/SPEEDUP_PROPOSALS.md`, `docs/SIGNALS_LIBRARY_PROPOSALS.md`, `docs/FULL_QUALITY.md`, `docs/CODE_QUALITY.md`.

---

## Ranked by value / effort (highest first)

| Rank | Idea | Effort | Result risk | Value/effort |
|------|------|--------|-------------|--------------|
| 1 | Expand `tests/test_regression.py` + gate on CSV baselines | M | None (test-only) | High |
| 2 | Pre-commit / CI wrap of AGENT_PROCEDURES §7.6 | S | None | High |
| 3 | Delete or quarantine dead top-level orphans | S | Low | High |
| 4 | Deduplicate `plot_standard_dashboard` / `compute_stats` / kill `compute_stats2` | S | Low–Med | High |
| 5 | `pyproject.toml` + pin `pytest` (drop from runtime reqs) | S | None | High |
| 6 | Cache naming convention + builder index | M | Low | Med–High |
| 7 | Collapse near-duplicate `data/pull_*` builders | M | Med | Med |
| 8 | Shared `ANN=252` / trading-day constants | S | Med | Med |
| 9 | Type hints + docstrings on shared modules | M | None | Med |
| 10 | Structured logging instead of `print` | L | Low | Med |
| 11 | Silent `except` / fail-loud contract (remaining sites) | M | Med | Med |
| 12 | Runner split (discovery / load / execute / report) | L | Med | Med |
| 13 | Env/CLI catalog (`TAA_*` registry) | S | None | Med |
| 14 | Resolve `pragmatic_aa` vs `pragmaticaa` (and similar pairs) | S | Med | Med |
| 15 | Hardcoded path sweep (research/dashboard leftover) | S | Low | Low–Med |
| **16** | **Finish post-RF4 month-end migration (local defs + resample)** | M | Med | **High** |
| **17** | **Close `DATA_SOURCES` gap on 55 non-Yahoo leftovers** | M | Low–Med | **High** |
| **18** | **Register or delete orphan caches / builders vs `ensure_cache`** | S–M | Low | **High** |
| **19** | **Pandas deprecated `M` freq → `ME`/`MS` (615 hits)** | M | Med | Med–High |
| **20** | **Stop strategy `__main__` yfinance bypass (232 files)** | M | Low | Med–High |
| **21** | **Rename hash-named `taa_common.metrics` helpers** | S | None | Med |
| **22** | **Standardize `strategy.run` / stats result-dict schema** | M | Med | Med |
| **23** | **README / CONTRIBUTING drift vs AGENT + new modules** | S | None | Med |
| **24** | **Family smoke tests beyond the 68-name mention set** | M | None | Med |
| **25** | **`generate_dashboard.py` path modernization + console script** | S | Low | Low–Med |
| **26** | **Split mega-strategy modules (>1000 lines)** | L | Med | Low–Med |
| **27** | **Actionable silent-swallow shortlist (48 sites)** | S–M | Med | Med |
| **28** | **Quarantine top-level `test_scoreboard_*` / `test_group*`** | S | Low | Low–Med |
| **29** | **Unify runner `_NON_TICKERS` with `collect_tickers.NON_TICKERS`** | S | Low | **High** |
| **30** | **Unit tests for `taa_common` + `trading_calendar` (RF0–RF4 gap)** | M | None | **High** |
| **31** | **Cache column-schema validation (High_SPY / partial-panel class)** | M | Low | **High** |
| **32** | **`docs/baselines` freshness automation on fix-exit1** | M | None | **High** |
| **33** | **`required_tickers` on ensure_cache / self-loader strategies** | M | Low–Med | Med–High |
| **34** | **Inventory: 31 calendar-`ME` strategies outside MONTHEND deferred** | S | None (docs) | Med |
| **35** | **Expand near-duplicate pairs (olps_*/merton/stockmom/volume)** | S | Med | Med |
| **36** | **`data/pull_*.py` silent-Exception shortlist (7 sites)** | S | Med | Med |
| **37** | **DATA_SOURCES.yahoo ⊇ MODE_REGISTRY tickers drift (7 files)** | S | Low | Low–Med |

---

## 1. Baseline regression as automated pytest (expand + gate)

**Evidence:** `tests/test_regression.py` (285 lines) + `tests/fixtures/regression_20261015.json` cover a **small fixed window** of strategies. `.github/workflows/code-quality.yml` runs it with `continue-on-error: true` and **only on non-main pushes**. The richer baseline set lives on `regression-baselines` (`docs/baselines/…`) and is compared by hand / overnight scripts, not CI.

**Benefit:** Catches start-date and CAGR drift before merge; replaces the false “48/48 match” class of mistakes (snapshot report overwrite).

**Effort:** M — grow fixture to ~40–60 modes (cross-section already used for the 90% gate); add a pytest that loads `docs/baselines/*.csv` when present; make the job blocking on `fix-exit1` / PRs once green.

**Result risk:** None if tolerances stay absolute (CAGR/Sharpe/MaxDD ≤ 1e-4 on frozen window; looser ±0.5pp optional for live-data job).

**Steps:** (1) Freeze a snapshot panel in `tests/fixtures/`. (2) Generate expected rows for the cross-section. (3) Parametrize pytest. (4) Flip `continue-on-error` off after one green week.

---

## 2. Pre-commit wrapping §7.6

**Evidence:** `.pre-commit-config.yaml` has ruff, gitleaks, `check-merge-conflict`, large-files. AGENT_PROCEDURES §7.6 also requires: `git diff --check`, conflict-marker `rg`, `compileall` on changed `.py`, import smoke, `tools/check_tickers.py`. Those five are **manual** today (`pre-commit may not be installed on every box`).

**Benefit:** Same bar for humans and agents; fewer bad pushes.

**Effort:** S — local hooks + a thin `tools/prepush.sh` that mirrors §7.6; optional CI job calling the same script.

**Result risk:** None.

**Steps:** Add `trailing-whitespace` / `end-of-file-fixer` (or keep `git diff --check` in script), a `local` hook for `compileall` + `check_tickers.py` on staged strategy files, document `pre-commit install` in `CODE_QUALITY.md`.

---

## 3. Dead / unused top-level files

**Evidence:** Import/reference scan (excluding self):

| File | External refs | Lines |
|------|---------------|------:|
| `SPYtop.py` | 0 | 165 |
| `loaderTicker.py` | 0 | 195 |
| `holdings_combiner.py` | 0 | 158 |
| `attribution_analyzer.py` | 0 | 264 |
| `compare_spy200.py` | 1 | 478 |
| `RSI2.py` | 4 | 132 |

Also 9 top-level `test_*.py` outside `tests/` (already slated for “scripts/tests move” ticket — listed here only as orphans to prefer moving over leaving).

**Benefit:** Less discovery noise; clearer “what runs”.

**Effort:** S — move to `archive/` or delete after one `rg` confirmation in CI.

**Result risk:** Low if archive first; zero if unused.

**Steps:** `git mv` to `archive/orphans/YYYY-MM-DD/`, add one-line README, delete after 30 days unused.

---

## 4. Plotting duplication

**Evidence:**
- `utils_plotting.plot_standard_dashboard` + `compute_stats` + dead **`compute_stats2`** (only defined, **0 call sites**).
- `run_all_strategies.py` re-wraps both (`plot_standard_dashboard` ~L183, `compute_stats` ~L225) for fingerprint / `SKIP_PLOTS`.
- **58** strategy files import from `utils_plotting`; **68** strategies call plotting helpers; **0** of those honor `SKIP_PLOTS` themselves (only the runner wrapper does — so `__main__` paths still plot).

**Benefit:** One stats definition; `__main__` respects `SKIP_PLOTS`; smaller diffs when metrics change.

**Effort:** S after shared-stats refactor lands (or fold into it).

**Result risk:** Low if wrappers keep fingerprint keys; Med if CAGR day-count convention differs between `compute_stats` and `compute_stats2` (delete only after AST/compare).

**Steps:** Delete `compute_stats2`; strategies import only `utils_plotting`; runner keeps thin wrappers; add `SKIP_PLOTS` guard to strategy `__main__` templates.

---

## 5. `pyproject.toml` + pin pytest

**Evidence:** No `pyproject.toml`. `requirements.txt` pins scientific stack but ends with bare `pytest` (unpinned) and pulls test deps into **runtime** installs. `requirements-dev.txt` has `pytest` / `pytest-cov` also unpinned. Ruff config lives in `ruff.toml` only.

**Benefit:** Reproducible CI; clearer runtime vs dev; room for `[project.scripts]` later.

**Effort:** S.

**Result risk:** None.

**Steps:** Add `pyproject.toml` with project metadata, move ruff config under `[tool.ruff]`, pin `pytest==…` in dev only, remove `pytest` from `requirements.txt`.

---

## 6. Cache file naming consistency

**Evidence:** `data/ensure_cache.py` registers **104** cache names. On-disk mix: `*_cache.csv` (`vix_cache.csv`, `vix3m_cache.csv`), bare names (`epu.csv`, `fred_cache.csv`), parquet panels (`sector_etf_prices_11.parquet`, `spy_ohlc_daily.parquet`), and finrl sweep artifacts co-mingled. 76 `pull_*.py` + 15 `build_*.py`.

**Benefit:** Agents stop guessing paths; freshness tooling becomes mechanical.

**Effort:** M (aliases during transition).

**Result risk:** Low with read-side aliases; Med if renames break hardcoded strategy paths.

**Steps:** Publish `docs/CACHE_NAMING.md` (`{domain}_{content}_{freq}.{ext}`); add alias map in `ensure_cache`; rename in batches with tickets.

---

## 7. Duplicate data builders

**Evidence:** Near-parallel scripts: `pull_vix_cache.py` / `pull_vix3m_cache.py` / `pull_vixterm_cache.py`; `pull_fred_cache.py` / `pull_fred_daily.py` / `pull_fredmd.py` / `pull_fredmd_full.py` / `pull_fred_cli_panel.py`; `pull_sp500_prices.py` / `pull_sp500_pit_prices.py` / `pull_spy_daily.py`; `pull_sector_etf_6.py` / `pull_sector_etf_11.py`. Overnight FX-ATOM commits already add atomic writes — good base for a shared pull helper.

**Benefit:** One retry/backoff/atomic-write path; fewer partial caches.

**Effort:** M.

**Result risk:** Med (builder output shape must stay byte-compatible for ensure_cache consumers).

**Steps:** Extract `data/pull_lib.py` (download, validate non-empty, atomic replace); migrate VIX trio first; snapshot-diff outputs.

---

## 8. Magic trading-day numbers

**Evidence:** ~**1546** hits of `\b(21|63|126|252)\b` in strategy/utils code; **233** sites with `ANN = 252` / `sqrt(252)` / `* 252`. Only **7** files define a module-level `ANN = 252` / `TRADING_DAYS = 252`; most inline. SMA windows: 200 (18 sites), 12/20/50 common; vol windows: 63 (11), 252 (6).

**Benefit:** One place to document “21 ≈ 1 month”; fewer off-by-convention bugs.

**Effort:** S for constants module; L to migrate call sites (do with signals library).

**Result risk:** Med — changing 252→365.25 style CAGR would move every baseline; constants must match current formulas exactly.

**Steps:** `taa_common/constants.py` with `TRADING_DAYS_YEAR = 252`, `MONTH ≈ 21`, etc.; migrate only when touching a file; never change CAGR day-count without rebaseline ticket.

---

## 9. Type hints / docstrings on shared code

**Evidence (ast):**

| Module | Funcs | Any hints | Docstrings |
|--------|------:|----------:|-----------:|
| `data_loader.py` | 12 | 0% | 83% |
| `run_all_strategies.py` | 21 | 0% | 33% |
| `utils_plotting.py` | 4 | 0% | 75% |
| `utils.py` | 46 | 9% | 59% |
| `trading_calendar.py` | 3 | 67% | 100% |

**Benefit:** Safer refactors; clearer runner contracts.

**Effort:** M (shared modules only; do not hint 517 strategies).

**Result risk:** None.

**Steps:** Annotate public functions in loader/runner/plotting; add `py.typed` when ready; optional mypy in non-blocking CI.

---

## 10. Logging vs print

**Evidence:** **2881** `print(` in strategy/loader/runner/utils; **~54** `import logging` hits repo-wide; **39** strategy/loader files import logging. DEV_TEAM_BRIEF already calls this out (~1476 prints in an earlier sweep).

**Benefit:** Level filtering in suite runs; less log noise with `SKIP_PLOTS` / batch mode.

**Effort:** L (mechanical but wide).

**Result risk:** Low if message text preserved at INFO.

**Steps:** Runner + `data_loader` first; strategy template next; leave research/ alone.

---

## 11. Remaining silent failures

**Evidence:** **~85** multiline `except …: pass/continue` sites; **~499** `except Exception` in `.py` files. Many HIGH items in `FULL_QUALITY.md` already fixed (ffdda09, 9830468); leftovers include strategy `__main__` download paths, `generate_dashboard.py`, and intentional KeyError continues.

**Benefit:** Failures show up in study rows instead of silent empty panels.

**Effort:** M.

**Result risk:** Med — tightening can turn “pass with warning” into fail (desired for crowddiv-style tickets).

**Steps:** Inventory remaining blind swallows; prefer `log.warning` + study columns; strict mode already exists (`TAA_STRICT_TICKERS`).

---

## 12. Runner complexity

**Evidence:** `run_all_strategies.py` **1303** lines: cache build, FRED load, ticker discovery (legacy + new), download, per-strategy panel slice, tax stats, plotting, CSV/parquet writers, laa2/gtt special cases, argparse (`--refresh-data`, freshness, snapshot).

**Benefit:** Testable units; less merge pain with parallel workers.

**Effort:** L — coordinate with refactor worker.

**Result risk:** Med.

**Steps:** After shared loader/stats land, extract `runner/{discover,load,execute,report}.py`; keep `run_all_strategies.py` as CLI façade.

---

## 13. Inconsistent CLI / env

**Evidence:** `TAA_*` usage counts (top): `TAA_PRICES` 152, `TAA_MODE_REGISTRY` 16, `TAA_DATA_DIR` 15, `TAA_OFFLINE` 9, plus `TAA_STALE_DAYS`, `TAA_FMP_FALLBACK`, `TAA_SKIP_FRESHNESS`, `TAA_BLAS_THREADS`, … Hardcoded default `--snapshot /workspace/testdata_snapshot` in runner and `tools/data_freshness.py`. Only a handful of strategies have their own `ArgumentParser` (`qlib_tra*`, `ramp`, `shu_jump`, `verma_hmm`, `breadth_hmm`) with **different** flag names (`--years` vs `--modes` vs `--phase1`).

**Benefit:** Discoverable knobs; portable defaults.

**Effort:** S for catalog doc; M to normalize strategy CLIs.

**Result risk:** None for docs; Low for default path changes if env-overridable.

**Steps:** `docs/ENV_VARS.md` generated from `rg`; change snapshot default to `TAA_DATA_DIR`/testdata; optional shared `tools/strategy_cli.py`.

---

## 14. Near-duplicate strategy modules

**Evidence:** `strategy_pragmatic_aa.py` vs `strategy_pragmaticaa.py` (both Quantpedia Pragmatic AA, different mode sets); also `volume`/`volume2`, `stockmom`/`stockmom2`/`stockmom3`, `merton_rule`/`merton_rule2` (some intentional variants).

**Benefit:** Avoid double maintenance / double suite time.

**Effort:** S per pair once product intent is clear.

**Result risk:** Med — must keep modes that baselines reference.

**Steps:** Ticket each pair; merge registries or mark one `deprecated` in docstring + skip list.

---

## 15. Hardcoded paths (remainder)

**Evidence:** **81** hits of `/Users/`, `/home/`, `/workspace/` outside docs (many in `research/`, `dashboard-src/`, docstrings). Runtime high-risk ones partly fixed (e48695b). Still: `tools/data_freshness.py` default snapshot `/workspace/testdata_snapshot`; dashboard-src `~/workspace/regime-dashboard`.

**Benefit:** Runs on any machine.

**Effort:** S for tools defaults; research can stay.

**Result risk:** Low.

**Steps:** Default snapshot to `os.environ.get("TAA_DATA_DIR", repo/"testdata_snapshot")`; leave research paths.

---

## 16. Finish post-RF4 month-end migration

**Evidence (tip `951de51`, after FX-RF4):** RF4 moved **11** hand-written last-trading-day helpers to `trading_calendar.last_trading_days` / `month_end_rows` / `month_end_by_period` (bodies delegate). Leftovers on a fresh scan:

| Signal | Count |
|--------|------:|
| Local `def _month_end` / `month_ends` / `last_trading…` still in `strategy_*.py` | **27 files / 28 defs** |
| Strategies with `resample('M'|'ME')` / `to_period('M')` / `MonthEnd` | **325** files |
| Of those, **without** any `trading_calendar` / RF4 helper import | **268** |
| Strategies that already import `trading_calendar` | **128** |

Example local defs still present: `strategy_adaptive_canary.py`, `strategy_faber_nearhigh.py` (two copies), `strategy_baa4.py` peers via resample, `strategy_vixterm.py`, `strategy_spectralarb.py`, `strategy_qlib_tra_daily.py` (`month_end_members_cache`), …

**Benefit:** One calendar convention; fewer off-by-one month-end bugs; unlocks signals-library month-end sampling.

**Effort:** M — classify each leftover as (a) thin wrapper → delete body / import RF4, (b) intentional calendar-month vs last-trading-day variant → parameterize, (c) leave with comment.

**Result risk:** Med — calendar-month `resample('M')` ≠ last trading day; must snapshot before/after per file.

**Steps:** (1) Inventory the 28 defs + sample of 268 into a CSV. (2) Migrate wrappers first (should be result-neutral). (3) Ticket true semantic variants. (4) Ban new local month-end helpers in pre-commit / review checklist.

---

## 17. Close `DATA_SOURCES` gap (55 non-Yahoo leftovers)

**Evidence:** **451 / 517** strategies declare `DATA_SOURCES`. **55** still omit it but reference FRED / FMP / parquet / `ensure_cache` / `read_csv` (static needle scan). Full list (batch-2):

`aahide`, `accruals`, `acquirers_multiple`, `assetgrowth`, `bearfade`, `buffetteffect`, `canslim`, `comcarry`, `conservative`, `darvas`, `defcyc`, `divstreak`, `dogsofthedow`, `earnings_breadth`, `earnrev`, `elder`, `ensemble_goc`, `fcfaristocrats`, `gscore`, `insider`, `jpmduration`, `lean_examples`, `macroholdings`, `magicquality`, `mlrank`, `naaim`, `netnet`, `nrtz`, `oshaughnessy`, `payout`, `piotroski`, `profitability`, `qlib_tra`, `qmj`, `qvm`, `ramp`, `rtrc`, `sacevs`, `secmom`, `sectordef`, `sentinel`, `shortinterest`, `spfrecession`, `stockmom`, `stockmom2`, `stockmom3`, `stockpick`, `stockpick_pit`, `stress_ensemble`, `taamacro25`, `tco`, `tqxdiversifier`, `trending_value`, `waffr`, `weinstein`.

**Benefit:** Runner stops sending FRED series / labels to Yahoo; matches the President’s phased DATA_SOURCES rollout for the files that actually need it.

**Effort:** M — mostly mechanical dict adds; a few need source audits (FMP vs parquet).

**Result risk:** Low–Med if dict only (no behavior change until runner routes on it); Med if routing is flipped without a dry-run.

**Steps:** (1) Per-file annotate `{yahoo, fred, fmp, parquet, csv}` from imports/paths. (2) Add `DATA_SOURCES` without flipping routing. (3) Enable routing behind a flag / per-family. (4) Extend `tools/check_tickers.py` to fail when non-Yahoo needles exist without `DATA_SOURCES`.

*Note:* Framework/phased rollout stays a planned ticket; this proposal is the **concrete leftover inventory**.

---

## 18. Orphan caches / builders vs `ensure_cache.BUILDERS`

**Evidence:** `data/ensure_cache.py` registers **103** `BUILDERS` entries (~100 distinct cache filenames). On-disk under `data/`: **141** `.csv`/`.parquet`/`.pkl` files; **55** filenames never appear in `ensure_cache.py`. Scripts never mentioned in `ensure_cache.py`:

- `pull_`: `pull_divhist.py`, `pull_missing_tickers.py`, `pull_rnd_field.py` (3/76)
- `build_`: `build_all.py`, `build_index_membership.py`, `build_keller_ensemble_curves.py`, `build_strategy_descriptions.py`, `build_strategy_detail.py` (5/15)

Orphan on-disk examples: `divhist_cache.csv`, `canary_gates_daily.parquet`, `cusip_ticker_map.csv`, many `finrl_phase2v2_*.parquet`, one-off `equity_curves.strategy_*.parquet` / `final_summary_report.strategy_*.csv`, `bulla_ms_phigh_*.parquet`.

**Benefit:** Agents stop hand-building caches; stale one-off artifacts get deleted; BUILDERS stays the single index (pairs with proposal 6 naming).

**Effort:** S–M — classify each orphan as register / gitignore / delete.

**Result risk:** Low if delete only unreferenced artifacts; Med if a quiet strategy reads an unregistered path.

**Steps:** (1) `rg` each orphan basename from `strategy_*.py` + tools. (2) Register true deps in `BUILDERS`. (3) Gitignore suite outputs (`equity_curves.strategy_*`, `final_summary_report.strategy_*`). (4) Delete or `archive/` the rest. Do **not** edit `ensure_cache.py` from spare-time docs work — ticket only.

---

## 19. Pandas deprecated monthly freq `M` → `ME` / `MS`

**Evidence:** **298** strategy files / **615** hits of `resample('M')` / `freq='M'` / `to_period('M')`. Only **69** files / **131** hits already use `ME`. Pandas 2.2+ warns; Pandas 3 removes `M` as month-end.

**Benefit:** Future-proof; removes warning noise in suite logs; natural companion to proposal 16.

**Effort:** M — bulk replace is tempting but `M` meant month-**end** historically; some call sites want month-**start**.

**Result risk:** Med — wrong `MS` vs `ME` shifts every rebalance by ~a month.

**Steps:** (1) Codemod `resample('M')` → `resample('ME')` only where comments/tests imply month-end. (2) Snapshot 10 representative strategies. (3) Leave `to_period('M')` for a second pass (period anchors differ). (4) Add a ruff/grep CI check forbidding new `'M'` freqs in strategies.

---

## 20. Strategy `__main__` yfinance bypass

**Evidence:** **514 / 517** strategies have `if __name__`. **232** reference `yfinance` / `yf.download` / `download(` / `Ticker(`. Runner + `data_loader` already own panel load, freshness, offline, and fingerprinting; `__main__` paths often ignore `TAA_OFFLINE` / `TAA_DATA_DIR` / `SKIP_PLOTS` (see proposal 4).

**Benefit:** Dev runs match suite data; less Yahoo rate-limit flakiness; DATA_SOURCES honored interactively.

**Effort:** M — shared `taa_common` / template `__main__` that calls `data_loader` or accepts a prices path.

**Result risk:** Low if `__main__` only; suite path unchanged.

**Steps:** (1) Publish a canonical `__main__` snippet in `CONTRIBUTING.md`. (2) Migrate Keller-family first as the template. (3) Optional lint: flag `import yfinance` inside strategies once loader covers their tickers.

---

## 21. Rename hash-named `taa_common.metrics` helpers

**Evidence:** Stage-1 dedupe left AST-hash aliases that are unreadable at call sites:

`stats_9abae25`, `stats_from_weights_6414771`, `stats_from_weights_c4de839`, `stats_550c74a`, `stats_95661df`, `stats_d0205d6`, `stats_2e707b8`, `metrics_d961f46`, plus near-dupes `monthly_stats` / `monthly_stats_v2` / `monthly_stats_v3`.

**Benefit:** Humans and agents can pick the right helper; pairs with `docs/STATS_VARIANTS.md` consolidation without waiting for full stats merge.

**Effort:** S — rename + update imports; keep old names as aliases one release.

**Result risk:** None if aliases preserved through one soak.

**Steps:** (1) Map each hash → descriptive name in STATS_VARIANTS. (2) Add aliases. (3) Codemod imports. (4) Remove aliases after suite green.

---

## 22. Standardize `strategy.run` result-dict schema

**Evidence:** Heuristic scan of `return {…}` blocks containing CAGR found **13** distinct key-tuples. Common cores: `CAGR/MaxDD/Sharpe/Vol` ± `Start/End` ± `equity` / `final_weights` / `Turnover` / drawdown episode keys. Runner already normalizes some fields; mismatches become empty CSV columns or KeyErrors in edge paths.

**Benefit:** Stable study CSV; simpler tax/plot wrappers; fewer special cases in `run_all_strategies.py` (proposal 12).

**Effort:** M — define a TypedDict / dataclass; adapters for stragglers.

**Result risk:** Med if required keys change for baselines that key on extras.

**Steps:** (1) Document required vs optional keys in `docs/CODE_QUALITY.md`. (2) Adapter in runner. (3) Migrate strategies when touched. (4) Pytest on the cross-section fixture.

---

## 23. README / CONTRIBUTING drift

**Evidence:** `README.md` (109 lines) points at `AGENT_PROCEDURES.md` but never mentions `taa_common`, `DATA_SOURCES`, regression baselines, `docs/CLEANUP_PROPOSALS.md`, or `fix-exit1` agent branches. `CONTRIBUTING.md` (45 lines) is mostly the AI maintenance note. `docs/CODE_QUALITY.md` (55 lines) is accurate for CI but does not link the new proposal docs. `AGENT_PROCEDURES.md` is **1527** lines and is the real source of truth — easy for humans/Spark to miss.

**Benefit:** Onboarding; Spark sees the proposal queue without reading AGENT.

**Effort:** S.

**Result risk:** None.

**Steps:** Add a short “Architecture now” blurb (`taa_common`, `DATA_SOURCES`, `trading_calendar`, `ensure_cache`) and a “Quality docs” table linking CLEANUP / SPEEDUP / SIGNALS / STATS_VARIANTS / ADOPTION_GUIDE.

---

## 24. Family smoke tests beyond regression mention-set

**Evidence:** `tests/` has **7** pytest modules. Strategies mentioned anywhere under `tests/` + top-level `test_*.py` + fixtures: **68 / 517**. Proposal 1 covers **baseline CAGR gates**; this is the orthogonal gap: import/run smoke per family (Keller, OLPS, FMP-fundamental, PIT, FinRL, sector_*) so refactors fail fast without a full suite.

**Benefit:** Catches `ImportError` / missing cache / MODE_REGISTRY typos before overnight.

**Effort:** M — parametrize one smoke per family (~8–12 jobs), snapshot-optional.

**Result risk:** None if smoke only asserts “returns dict with CAGR” on frozen panel.

**Steps:** (1) Curate family→representative mode map (~40 names, may overlap regression). (2) `tests/test_family_smoke.py` with `TAA_OFFLINE`. (3) CI non-blocking one week, then gate.

---

## 25. `generate_dashboard.py` path modernization

**Evidence:** **70 889** bytes, **0** importers (CLI-only). Docstring hardcodes `~/workspace/taa-repo/data/...`. Related `dashboard-src/*` uses `~/workspace/regime-dashboard` and even `/home/hatch/workspace/skills/fmp/...` (`pull_fmp.py`). Overlaps proposal 15 but this file is the highest-traffic leftover entrypoint.

**Benefit:** Dashboard builds on any machine; discoverable via `python -m` or pyproject script (proposal 5).

**Effort:** S.

**Result risk:** Low.

**Steps:** Default inputs to `TAA_DATA_DIR` / repo-relative `data/`; add `[project.scripts]` entry once pyproject exists; leave `research/` paths alone.

---

## 26. Split mega-strategy modules

**Evidence:** Largest `strategy_*.py` by line count:

| File | Lines |
|------|------:|
| `strategy_merton_rule2.py` | 1540 |
| `strategy_merton_rule.py` | 1399 |
| `strategy_paa2.py` | 1398 |
| `strategy_tlh_stock.py` | 1327 |
| `strategy_vaa8.py` | 1125 |
| `strategy_mlrank.py` | 1035 |
| `strategy_baa4.py` | 996 |

**Benefit:** Reviewable diffs; easier RF/signals extraction; less merge pain with parallel agents.

**Effort:** L — must keep MODE_REGISTRY and results identical.

**Result risk:** Med.

**Steps:** Extract private `_lib` modules per family only after signals/stats shared APIs exist; one family per PR; snapshot before/after.

---

## 27. Actionable silent-swallow shortlist

**Evidence (refresh of proposal 11):** Broader multiline scan finds **48** `except …: pass|continue|return None` sites (strategies + shared). Breakdown: `continue` 25 / `pass` 20 / `return None` 3. `except Exception` still appears **317** times across strategies (**204** files); shared: `run_all_strategies.py` 6 silent, `generate_dashboard.py` 7, `utils_plotting.py` 3.

Highest-density strategy files: `gemvolcap` (3), `qlib_tra` (2), `olps_classic` (2), then one-offs including `zweig`, `vixbottom`, `turbulence`, `trendfactor`, `tlh_stock`, `minervini`, `kmeansregime`, …

**Benefit:** Turns proposal 11 into a punch-list Spark can ticket one-by-one (crowddiv-style).

**Effort:** S–M.

**Result risk:** Med — same as #11.

**Steps:** File a QUAL ticket per hot file; prefer `log.warning` + study column; keep intentional `KeyError: continue` only with a one-line why.

---

## 28. Quarantine top-level scoreboard / group tests

**Evidence:** Top-level (not under `tests/`): `test_bestfolio_october.py`, `test_faa2_paper2.py`, `test_groupE.py`, `test_scoreboard_groupA.py` … `F`, `test_timing_convention.py` (**9** files). Proposal 3 already flags them as orphans for the scripts/tests-move ticket; this calls out that pytest discovery at repo root may double-collect or miss them depending on `testpaths`.

**Benefit:** One discovery root; CI time predictable.

**Effort:** S.

**Result risk:** Low if `git mv` + update any docs that cite old paths.

**Steps:** Move to `tests/legacy_scoreboard/`; add README; exclude from default CI or mark `legacy`.

---

## Overnight batch 3 (2026-10-16 ~2:12 AM PT)

Re-scan tip `c68c289` (post FX-REGPROBE-01 / PATH-02b). Write-ups only — no strategy/code edits. Do **not** treat President-deferred decisions (MONTHEND hand conversions, tqqquptrend MATE, olps_meta/pattern, dmsblends, regimes, maxddopt, …) as “fix now”; inventory notes only.

### Ranked batch-3 ideas (P1 = highest value within this batch)

| Batch rank | Global # | Idea |
|------------|----------|------|
| P1 | 29 | Unify `_NON_TICKERS` |
| P2 | 30 | Unit tests for `taa_common` / `trading_calendar` |
| P3 | 31 | Cache column-schema validation (High_SPY class) |
| P4 | 32 | `docs/baselines` freshness automation |
| P5 | 33 | `required_tickers` on self-loaders / ensure_cache users |
| P6 | 34 | Calendar-`ME` inventory outside MONTHEND deferred |
| P7 | 35 | Near-duplicate strategy pairs (expanded) |
| P8 | 36 | `pull_*.py` silent-Exception shortlist |
| P9 | 37 | DATA_SOURCES vs MODE_REGISTRY ticker drift |


---

## 29. Unify runner `_NON_TICKERS` with `tools/collect_tickers.NON_TICKERS`

**Evidence (tip `c68c289`):** Two denormalized blocklists still exist after the GEM/CAGR discovery fix (`63a70cd`) and FX-REGPROBE-01:

| Source | Approx. tokens |
|--------|---------------:|
| `run_all_strategies._NON_TICKERS` | **143** |
| `tools/collect_tickers.NON_TICKERS` | **187** |
| Only in runner | **61** (incl. `GEM`, `FAIL`, `EAA`, `FAA`, `HAA`, FRED-ish `DGS3MO`/`CPILFESL`, …) |
| Only in collect_tickers | **105** (incl. `FRED`, `ETF`, `EMA`, `ATR`, single letters, …) |

Runner unions collect’s set in one junk-filter path (`junk | _collect_tickers_mod().NON_TICKERS`) but still filters the discovery union with **local** `_NON_TICKERS` alone (`union = {t for t in union if t not in _NON_TICKERS …}`). `label="GEM"` / `label="FAA"` / `label="GTAA"` helpers remain in `strategy_gem4.py`, `strategy_faa2.py`, `strategy_gtaa4.py`, `strategy_paa2.py`. Quoted `"CAGR"` still appears **~796** times across strategies (metric key — real Yahoo series if it ever leaks past the filter).

**Benefit:** One source of truth; prevents the next GEM/CAGR-class start-date truncation when someone adds a label string or metric key.

**Effort:** S — delete or thin the runner copy; import `NON_TICKERS` (and keep a tiny runner-only overlay only if proven necessary); add a unit test that the two sets are equal or that runner ⊆ collect.

**Result risk:** Low — filter only; snapshot a handful of gem4/gtaa5/zweig starts.

**Steps:** (1) Diff the two sets into `docs/` or a test fixture. (2) Make runner import collect’s set. (3) Pytest: `assert not (runner_extra - allowed_overlay)`. (4) Optional lint: flag new `label="ALLCAPS"` defaults in strategies.

---

## 30. Unit tests for `taa_common` + `trading_calendar` (post RF0–RF4 gap)

**Evidence:** After FX-RF0…RF4, `taa_common/` exposes **30** helpers across `loaders.py` / `metrics.py` / `signals.py` / `ohlc.py` (including hash-aliased metrics from proposal 21). `trading_calendar.py` is **55** lines (`month_end`, etc.). **Zero** test modules import `taa_common`. The only month-end-ish coverage is `tests/test_indicators.py::test_month_end_signal_uses_final_tradable_day` (signals path, not a contract test for `trading_calendar.month_end` / `last_trading_days`). Proposal 24 covers family smoke for strategies; this gap is the **shared library** the refactor keeps growing.

**Benefit:** Refactors and alias renames (proposal 21) stop being “rerun 40 strategies in snapshot” for every one-line metrics change.

**Effort:** M — parametrize loaders on fixture CSVs; golden vectors for `month_end(..., "last"|"prod")`; smoke-import every public `taa_common` symbol.

**Result risk:** None (test-only).

**Steps:** (1) `tests/test_taa_common_loaders.py` with tiny price/FRED fixtures. (2) `tests/test_trading_calendar.py` weekend/month-boundary cases. (3) `tests/test_taa_common_metrics_smoke.py` importing each non-underscore alias. (4) Gate in `code-quality.yml` (can start `continue-on-error`).

---

## 31. Cache column-schema validation (High_SPY / partial-panel class)

**Evidence:** `atrtiming` / `donchian_ma` failed with `KeyError 'High_SPY'` when `pull_substack_ohlc` wrote a partial panel (`STUDY_FAILURES.md`; builders later refuse empty/partial — `pull_substack_ohlc.py` / `pull_turtle_etf_ohlc.py` comments cite High_SPY). `data/ensure_cache._validate_cache_file` checks **readable / non-corrupt** parquet/CSV (ticket #20 class) but **not** required column sets. Fresh scan: **15 / 76** `data/pull_*.py` still lack empty/partial-ish guards (sample: `pull_epu.py`, `pull_naaim.py`, `pull_pcr.py`, `pull_divhist.py`, `pull_cape_monthly.py`, `pull_aaii.py`, …). Snapshot rebuilds can freeze a “valid” file that is missing a leg strategies assume.

**Benefit:** Fail at build/ensure time with a clear cache name + missing columns, instead of mid-strategy KeyError hours into a suite.

**Effort:** M — small schema registry (cache name → required columns / min rows / min date); wire into `ensure_cache` after download; backfill guards on the 15 unguarded pulls.

**Result risk:** Low if schemas match current good snapshots; Med only if a schema is over-strict and blocks a legitimately sparse cache (start permissive).

**Steps:** (1) Document schemas for substack_ohlc, turtle_etf_ohlc, vixterm, soxlsoxs, epu (the known failure class). (2) Validate in `ensure_cache` + `tools/build_testdata.py`. (3) Add empty/partial refuse to the 15 unguarded pulls. (4) Optional CI job: open snapshot caches and assert schemas.

---

## 32. `docs/baselines` freshness automation on `fix-exit1`

**Evidence:** On tip `c68c289`, **`docs/baselines/` does not exist**. On `origin/regression-baselines` there are exactly **2** paths: `docs/baselines/README.md` + `docs/baselines/strategy_baselines_2026-10-15.csv`. AGENT_PROCEDURES still says “compare to `docs/baselines` on the regression-baselines branch”. Proposal 1 covers expanding pytest fixtures; this is the orthogonal gap: **no scheduled refresh / drift report** when Spark lands result-changing commits (e.g. Keller Easy Trading moving daa3), and agents on `fix-exit1` cannot even open the CSV without fetching another branch.

**Benefit:** Overnight / CI can fail a “baseline stale” check; Spark sees a diff table without manual branch checkout.

**Effort:** M — script to run the cross-section under `TAA_DATA_DIR`, emit `docs/baselines/strategy_baselines_YYYY-MM-DD.csv`, and a compare job; optionally vendor a copy onto `fix-exit1` (or git submodule / sparse checkout docs).

**Result risk:** None for tooling; Med only if someone overwrites baselines without a ticket (process, not code).

**Steps:** (1) `tools/refresh_baselines.py` (snapshot mode, copy reports immediately — AGENT §8.7). (2) Weekly workflow or overnight hook. (3) Publish latest CSV on `fix-exit1` **or** document a one-liner fetch. (4) Diff vs previous with ±0.5pp / start-date columns.

---

## 33. `required_tickers` on ensure_cache / self-loader strategies

**Evidence:** **129** strategies call `ensure_cache` but contain **no** `required_tickers` string; a broader self-load needle scan finds **137** without `required_tickers` vs **39** that declare it. Separately: **451 / 517** have `DATA_SOURCES`, but only **~70** have any `required_tickers`-ish declaration (**393** have DATA_SOURCES and no required_tickers). Historical failures (`canslim`, `relp`, PIT SPY injection blocked by scanned `"CAGR"`) were fixed ad hoc by adding `required_tickers()->["SPY"]`. Self-loaders that return an empty runner panel still burn discovery / download time and confuse omission reports.

**Benefit:** Runner always has a benchmark / cash stub; junk discovery cannot zero out the panel; clearer `Sources` column in data reports.

**Effort:** M — mechanical `required_tickers` defaults (`["SPY"]` or strategy cash) for ensure_cache users; audit true self-loaders that need `[]` + `SELF_LOADING` flag.

**Result risk:** Low–Med — widening the stub panel is usually harmless; a few strategies whirl on “all tickers present” checks.

**Steps:** (1) CSV inventory: ensure_cache user × has_required_tickers × DATA_SOURCES. (2) Add SPY/BIL stubs where runner panel is only for stats/benchmark. (3) Mark true self-loaders explicitly. (4) Extend `tools/check_tickers.py` to warn on ensure_cache without required_tickers.

---

## 34. Inventory: calendar-`resample('ME')` outside MONTHEND deferred list

**Evidence:** **69** strategies still call `resample('ME')` (or `freq='ME'`). The President-deferred MONTHEND hand-conversion list (`proposed_tickets.csv` / ADOPTION_GUIDE §2) covers **~24** stems. **44** ME users are **not** on that list; of those, **31** still have **no** `trading_calendar` / `month_end(` import:

`emus_spread`, `gem4`, `gtaa4`, `jump01`, `kissmomentum`, `lmms`, `movement`, `netnet`, `networkmom`, `neville`, `paaa`, `piotroski`, `pragmatic_aa`, `qmj`, `quantmom_fip`, `raa4`, `riskpremia`, `rpgoldscv`, `rpmomentum`, `sacevs`, `sector_compass`, `sector_graph`, `sector_hec`, `shareholder_yield`, `spycomp`, `thinkselect`, `thinkv2`, `treasurymedian`, `trendycmacro`, `tutor_student`, `tutor_student_keller`.

*(13 others already import trading_calendar while still showing an ME resample — likely mixed / leftover.)*

**Benefit:** When Decision 2 closes, Spark has a ready queue that is **not** the known >1pp failure set; avoids rediscovering the same 31 files.

**Effort:** S — docs/CSV inventory only for now (**out of scope to convert** while MONTHEND is deferred).

**Result risk:** None for inventory; conversion remains Med (same as proposal 16 / Decision 2).

**Steps:** (1) Check in `docs/MONTHEND_REMAINING.csv` (stem, has_trading_calendar, joins_macro?). (2) Do not mechanical-convert. (3) After Decision 2, fold into proposal 16 workflow file-by-file.

---

## 35. Expand near-duplicate strategy pairs (beyond pragmatic_aa)

**Evidence (extends proposal 14):** Filename/size pairs still live side-by-side:

| Pair | Lines |
|------|------:|
| `merton_rule` / `merton_rule2` | 1399 / 1540 |
| `olps_modern` / `olps_modern2` | 703 / 489 |
| `olps_recent` / `olps_recent2` | 462 / 455 |
| `pragmatic_aa` / `pragmaticaa` | 416 / 661 |
| `stockmom` / `stockmom2` / `stockmom3` | 438 / 332 / 359 |
| `volume` / `volume2` | 530 / 272 |

Proposal 14 called out pragmatic_aa and mentioned volume/stockmom/merton; this batch treats the **olps_\*2** and full stockmom triad as first-class dedupe/deprecate candidates (suite time + double maintenance). Note: `olps_meta` / `olps_pattern` remain **President-deferred** runtime tickets — do not conflate with these name-twin modules.

**Benefit:** Fewer suite minutes; one paper implementation to patch.

**Effort:** S per pair once product intent is clear (keep modes baselines reference).

**Result risk:** Med — must preserve baseline mode names.

**Steps:** (1) Ticket each pair with “same paper? mode delta?”. (2) Merge registries or mark deprecated + skip list. (3) Snapshot before deleting a twin.

---

## 36. `data/pull_*.py` silent-Exception shortlist

**Evidence (extends proposals 11 / 27 into the data layer):** In `data/pull_*.py`: **63** `except Exception`, **~16** silent (`pass` / `continue` / `return None`). Clearest punch-list sites:

`pull_13f.py:193`, `pull_13f.py:245`, `pull_divhist.py:37`, `pull_divyields.py:89`, `pull_payout.py:140`, `pull_constituents.py:79`, `pull_cboe_optidx.py:59`.

Highest `except Exception` density: `pull_13f.py` (7), `pull_payout.py` (4), `pull_epu.py` (3). No bare `except:` remains in strategies or pulls on this tip.

**Benefit:** Partial/empty caches surface at pull time (pairs with proposal 31) instead of silent `None` propagating into ensure_cache “success”.

**Effort:** S — log.exception + re-raise or return explicit failure to ensure_cache.

**Result risk:** Med — pulls that relied on soft-fail may start failing the suite until caches/network are healthy (desired for crowddiv-style strictness; use warnings first).

**Steps:** (1) QUAL ticket per hot pull. (2) Replace `return None` with raised error or ensure_cache-compatible failure. (3) Keep intentional parse `continue` only with a why-comment.

---

## 37. DATA_SOURCES.yahoo ⊇ MODE_REGISTRY tickers drift

**Evidence:** AST compare of module `DATA_SOURCES['yahoo']` vs all `MODE_REGISTRY` `"tickers": [...]` lists found **7** files where yahoo is a **strict superset** (extra names never in any mode’s tickers):

| Strategy | Extra in DATA_SOURCES.yahoo (sample) |
|----------|--------------------------------------|
| `overnight` | 11 sector ETFs (`XLB`…`XLK`, …) |
| `adts`, `aggregate` | `META`, `SH` |
| `thinkselect`, `thinkv2`, `metatrader_nn` | `META` |
| `eaa` | `BIL` |

No reverse-drift pairs (registry ticker missing from DATA_SOURCES.yahoo) showed up in this literal scan — good — but supersets still widen the runner panel and can move starts when `dropna(how="any")` applies without `PANEL_UNIVERSE`.

**Benefit:** Tighter panels; fewer GEM-style surprises from unused declared names.

**Effort:** S — trim or document “panel ballast” per file.

**Result risk:** Low if extras are unused; verify overnight/adts still resolve.

**Steps:** (1) Per-file: delete unused yahoo names **or** move them to a commented universe constant. (2) Prefer `PANEL_UNIVERSE` when a mode needs a subset. (3) Optional check in `gen_data_sources.py` / `check_tickers.py`.

---

## Out of scope here (already planned)

- `taa_common` identical-helper extract (stage 1 landed: `metrics` / `signals` / `ohlc`; RF4 month-end helpers landed — leftovers are proposal 16; **unit-test gap is proposal 30**).
- Shared price loader, shared stats (see also STATS_VARIANTS + proposals 4 / 21 / 22).
- Declared modes, move scripts/tests, PIT universe (possible-PR tickets).
- `DATA_SOURCES` **framework** / phased runner routing (gap inventory is proposal 17; yahoo⊇registry drift is proposal 37).
- Signals API expansion → see `docs/SIGNALS_LIBRARY_PROPOSALS.md`.
- Runtime speed → see `docs/SPEEDUP_PROPOSALS.md`.
- **President-deferred (do not “fix now”):** MONTHEND hand conversions (Decision 2 — inventory only in proposal 34), tqqquptrend MATE, olps_meta survivorship, olps_pattern runtime, maxddopt QF-12, dmsblends short history, regimes pre-2006.
