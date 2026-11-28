# Blind Review — taa-strategy-library

**Reviewed commit:** `d8cf166` (origin/main, 2026-10-15)
**Reviewer:** Grok Bot (independent blind review, run from a fresh clone)
**Date:** 2026-10-15, roughly 13:45–14:30 PT
**Environment:** fresh `git clone` into `/workspace/blind-review/repo` on a Linux box with no prior repo state. It had Python 3.13 as the system python and **no C/C++ compiler**. Python 3.11/3.12 came from `uv`. Venvs were built with `pip install -r requirements.txt`, as the docs say.
**Method:** the 44-item checklist. Random picks use `random.seed(42)` and are listed exactly. Read-only checks touched only the clone. Ticket-command experiments ran on a throwaway copy of the DB. Nothing was inserted into the real `docs/problem_reports.db`.
**Secrets:** key values are never printed in this report. Where a key is mentioned it is written `<REDACTED>`.

---

## Scorecard

| Status | Count |
|---|---|
| PASS | 12 |
| PARTIAL | 22 |
| FAIL | 4 |
| BLOCKED / IN PROGRESS | 6 |
| **Total** | **44** |

**Verdict:** the conventions, CI tests, and cache registry are solid. A new team can clone, install on 3.11, and pass all five README tests in about 2 minutes. They are **not** ready to run the library end to end from docs alone, for four reasons:
1. A live FMP API key is hardcoded in `run_all_strategies.py` and in git history.
2. About 18 of the 82 builders need an FMP key, the full run spends 30+ minutes building caches first, and there is no shared data archive.
3. `archive_caches.py` has real bugs. Archives nest inside each other, fixtures aren't excluded, and `data/archives/` isn't gitignored.
4. The §5.1 ticket examples are still partly wrong.

### Top findings by severity

| # | Sev | Finding | Evidence |
|---|---|---|---|
| F1 | **HIGH** | Live FMP API key hardcoded in source and in git history | `run_all_strategies.py:26` `os.environ.setdefault("FMP_API_KEY", "<REDACTED>")`. Added in `fc9a3a0` (2026-10-12 21:09 PT, msg "key"), removed in `5338587` (2026-10-12 21:46 PT), re-added in `686df8c` (2026-10-14 17:56 PT). `.gitleaks.toml` allowlists the whole file, so CI never flags it. Also, `setdefault` silently gives every user of the repo Maulin's key. |
| F2 | HIGH | `archive_caches.py --create` puts earlier archives inside each new archive and doesn't exclude fixtures | `data/archive_caches.py:37-50`. `Path.match("archives")`/`("test_fixtures")` only matches the final path component, so files *inside* those dirs are kept. Measured: the 1st archive was 19.5 MB and the 2nd, made right after, was **38.9 MB** (it contained `archives/data_archive_…tar.gz`). The tarball lists `test_fixtures/*`. |
| F3 | HIGH | `data/archives/` isn't gitignored, but the docs say it is | After `--create`, `git status` shows `?? data/archives/`. A routine `git add -A` would commit 20–40 MB+ tarballs. `.gitignore` has no `archives`, `*.tar.gz` or `.env` entry. |
| F4 | HIGH | Runner's ticker-discovery warning crashes with a NameError that a broad except then swallows, so tickers are silently lost | `run_all_strategies.py:546` uses `{name}`, which is undefined (pyflakes). The NameError fires inside `except Exception as e:` and is caught by the outer `except Exception: tk_obj, tk_src = set(), set()` (`:548-549`). A buggy `required_tickers()` therefore wipes that strategy's whole ticker set, with no warning. This defeats #134. |
| F5 | MED-HIGH | Concurrent builders race on the same cache file | The runner dedupes builders per script (#21), but builders call `ensure_cache` themselves. Observed: two `pull_ohlcv.py` processes running at once, one spawned by the runner and one by `build_divyield_cache.py`. Running a test (e.g. `test_regression.py`) during a full run also starts duplicate builders. There's no file lock in `ensure_cache`. |
| F6 | MED | 85 of the 392 `run_daily_direct` implementations ignore the `prices_daily` argument and read caches from disk | AST scan. Examples: `strategy_asymma.py:274-277` and `strategy_kalmantrend.py:319` read `data/taa_prices.csv` directly, with no `ensure_cache`. So the §6.2 fixture workflow ("no API calls, fast") quietly doesn't apply to those strategies, and they crash outside the runner on a fresh clone (`FileNotFoundError data/taa_prices.csv`, reproduced). |
| F7 | MED | §5.1 "Add a ticket" example fails verbatim, and the "Update" example edits a real ticket | `add --category "double_execution_lag"` → `invalid choice` (the CLI allows only import/cache/builder/strategy/data/dependency/runner/docs). `update 201 …` succeeds and overwrites real ticket #201 (an EPU parsing bug). Severity `critical` exists (5 tickets) but isn't documented. |
| F8 | MED | §12.1 says "All data builders require FMP_API_KEY". In fact 18 of 82 do. | Measured without a key: `pull_bil_cache`, `pull_fred_daily`, `pull_french_mom`, `pull_yieldcurve_spread` and `pull_epu` succeed in ≤1 s each. `pull_spy_daily` and `pull_payout` fail loudly (`RuntimeError: FMP_API_KEY … not set`). The failure message points to `~/workspace/skills/fmp/bin/fmp_get.py`, which isn't in the repo. |
| F9 | MED | Literature/citation mismatches | `strategy_adts.py` cites "Thinking (2026), Adaptive Discounted Thompson Sampling", but arXiv 2410.04217 is Fonseca, Coelho e Silva & de Castro (2024), *Improving Portfolio Optimization Results with Bandit Networks*. It also claims "verified replication / deviations: none", yet the arms are library strategies, not the paper's stocks. `strategy_networkmom.py` cites Pu et al. arXiv:2308.11294, which isn't in `docs/literature/`. The PDF tagged for it (`arxiv-2501_07135_network_momentum.pdf`) is a different paper (Li et al. 2025, *Follow the Leader*). |
| F10 | MED | Open ticket #60 is stale, and fix_identified tickets mostly lack `fix_commit` | #60 says merton_rule/merton_rule2 have no Algo subclass, but `strategy_merton_rule.py:1125 MertonRule1Algo(Algo)` and `strategy_merton_rule2.py:1168 MertonQCStyleAlgo(Algo)` now exist. Only 35/140 fix_identified tickets and 3/42 verified tickets have `fix_commit` set, although §11.3 makes it part of Done. |

Other notable items: Python 3.12 *also* fails to install, because matplotlib 3.6.3 has no cp312 wheel and needs a compiler. The ticket count in the docs is off (142 fix_identified documented vs 140 actual). The 5 most recent commits went straight to `main` as "Spark", against §7.1. Two sandbox candidates have no PROMOTED/REJECTED decision. There are 298 unused imports across 103 files.

---

## Full results table

| # | Item | Status | Evidence | Recommended fix |
|---|---|---|---|---|
| 1 | Fresh clone, document undocumented steps | PARTIAL | Clone 19 s. Steps needed but not in README: (a) obtain python3.11 (the box had only 3.13; used `uv venv -p 3.11 --seed`); (b) `pip install pytest` for `tests/test_indicators.py`; (c) `export FMP_API_KEY` for 18 builders; (d) the full run first builds ~97 caches (30+ min, network); (e) `test_regression.py` needs full caches; (f) `uv pip` fails on `requirements.txt` (`--extra-index-url` → `requests==2.32.3` not found on the torch index unless `--index-strategy unsafe-best-match`). | Add a "Fresh machine" box to README covering (a)–(f). |
| 2 | 3.11 works; 3.12/3.13 fail as documented | PARTIAL | 3.11: exit 0. 3.12: **fails**, matplotlib 3.6.3 sdist build (`./configure … returned non-zero`, no compiler). 3.13: fails at meson `Unknown compiler(s) c++` (numpy/SciPy). README:31 says only "fails on Python 3.13". §6.5 says "Do not use 3.12 or 3.13", which is correct, but README is incomplete. Note: on a box *with* a compiler, the 3.12/3.13 results may differ (unverified). | README: "3.11 only; 3.12 and 3.13 fail (no wheels for pinned matplotlib/numpy/SciPy)". Add `python_requires`/`.python-version`. |
| 3 | Measure clone/install/venv/checkout | PASS | Clone 19 s. Checkout 1.2 GB total, of which `.git` is 909 MB. `pip install -r requirements.txt` on 3.11: 59 s. venv: 2.5 GB (torch CPU). `data/` in a fresh clone: 58 MB. | Mention the ~1.2 GB repo and ~2.5 GB venv in README. Consider LFS or pruning large history. |
| 4 | Five README tests | PASS | `test_smoke` PASS (5 s, 8 skips), `test_import_gate` PASS 517/517 (3 s), `test_tier2_smoke` PASS (1 s), `test_registry` PASS (97 caches, all builders resolve, 0 s), `test_docs` PASS 517/517 (0 s). | Smoke prints "8 skipped: optional dep missing", but the 8 are *data* skips (FRED unavailable). Fix the label. |
| 5 | pytest needed, not in requirements | PASS | `python -m pytest` → `No module named pytest`. After `pip install pytest` (own venv only): `tests/test_indicators.py` 5 passed in 0.34 s. Matches §6.5. | Optionally add `requirements-dev.txt`. |
| 6 | 20 strategies: 7-section docstring complete/accurate | PARTIAL | All 20 have 7/7 sections. All 20 contain "needs review" somewhere in the docstring, and daa3/dga say "no paper figure on file". Accuracy example: daa3 cites Keller & Keuning DAA with cash `VFISX` (a fund proxy, documented). | Track "needs review" items as tickets, or drop the boilerplate once reviewed. |
| 7 | `from_registry` works for all modes | PARTIAL | 51/52 modes construct (ensure_cache stubbed). Failure: `strategy_movement` `movement_composite` → `ValueError: … FRED RRSFS unavailable` (it reads `data/fred_cache.csv` directly, without `ensure_cache`, although `fred_cache.csv` is registered at `data/ensure_cache.py:134`). | Call `ensure_cache("fred_cache.csv")` in movement/cpiaccel/dga loaders. |
| 8 | No inner `.shift(1)` on runner-facing B | PASS | Every `.shift(1)` hit in the 20 files was inspected. All are in `main()` validation equity calcs (`B.shift(1)*(X-1)`), momentum math (`cpiaccel:272`, `liqmom:245`), or a documented internal phase hold (`investclock:316`). None are applied to the returned B. | — |
| 9 | Month-ends are last trading day | PARTIAL | daa3 (`:341-348`), earnrev (`:324-328`), liqmom (`:240`) and stockpick map to the last trading day. `strategy_investclock.py:353-356` relabels B to **calendar** month-ends (`date_range(freq="ME")` − `MonthEnd(1)`) on a monthly X. That is consistent internally but breaks the §2.2 rule. dga resamples FRED inputs with `"ME"` (input series only; acceptable). | Map investclock decision labels to trading days, or document it as a monthly-X exception. |
| 10 | No `shift(-1)` / lookahead | PASS (note) | Only hit: `strategy_momentumseq.py:313` `w_aligned = w.shift(-1)`. It is documented as converting "position held on day k" to a decision-date label, and it is consistent with Convention A, not lookahead. | Add an explicit #135-style comment and a unit test so later audits don't flag it. |
| 11 | Ticker roles from registry, not hardcoded | PARTIAL | Hardcoded tickers outside the registry, as `__init__` defaults: `dga:152-176` (TIP/BIL/QQQ/SCHD/TLT/DBC), `movement:174-176`, `trendfriend:153` (BIL). `inflationcompass:196-199` hardcodes the regime→ETF map (XLE/XLK/XLU/XLP/IEF) in code, not in the registry. | Move the defaults into the registries. |
| 12 | `ensure_cache` called for required data | PARTIAL | Missing for registered caches: `strategy_earnrev.py:150-151` (`sp500_prices.parquet`, `earnrev_revision.parquet`), `strategy_liqmom.py:148-149`, `strategy_asymma.py:135/193` (`taa_prices.csv`), `strategy_kalmantrend.py:283`, `strategy_cpiaccel.py:165` & `strategy_dga.py:192` (`fred_cache.csv`), `strategy_daa3.py:406` (`daa_prices.csv`). These work in the full run only because the runner pre-builds every cache. | Add `ensure_cache(...)` at each load site. Add a lint to `test_registry.py`: any registered filename read without `ensure_cache` fails. |
| 13 | 10 strategies vs paper | PARTIAL | Picks (seed 42 from 22 strategies with a matched local PDF): adts, condvol, defensefirst, ebp, haa3, metalearner, networkmom, qlib_tra, shu_jump, verma_hmm. **Match:** defensefirst (1/3/6/12 avg, 40/30/20/10, below-T-bill→SPY: paper p.2-3); haa3 (TIP canary, 13612U, Top4 of 8, BIL/IEF defense: paper §3-5); shu_jump (3000-day train, DD hl=10, Sortino 20/60: paper lines ~377/546); condvol (prior-month vol quintiles, 10-yr min, last-day exclusion and 200% cap documented as A2/A4); verma_hmm (3-state BIC 17385 vs 18010, Table 1; Top-1 rule §5); ebp (paper has no trading rule; labeled TRANSLATION, honest). **Mismatch:** adts (F9); networkmom (F9). metalearner: primary cite is Helmbold 1998, and the local PDF (Zhu 2019) only backs `meta_thompson` (OK). qlib_tra: architecture only, read at summary level (**partly unverified**). | Fix the adts citation and status. Add Pu et al. 2308.11294 for networkmom. |
| 14 | PDFs exist for the 10 | PARTIAL | 9/10 have the cited primary paper locally. networkmom's cited paper is absent (the local file is a different paper). Only 7 of 517 strategy files reference a `docs/literature/*.pdf` path that exists. | Add a "Local PDF:" line to every docstring (see literature-backfill branch). |
| 15 | Validation numbers vs paper | PARTIAL | defensefirst says "no paper figure on file", but its PDF reports CAGR 10.87%, MaxDD −14.81% (1986-2025). haa3 says the same, but the paper reports R=15.9% (FS Dec70-Dec22). Windows differ, but the paper figures should be quoted with the reason they differ. condvol, ebp: "Validation: needs review / none". | Add paper figures plus a window note to SOURCE. |
| 16 | `paper_algorithm_map.csv` rows vs MD | PASS | CSV: 1019 data rows = 873 strategy + 146 lazy-portfolio rows. `python data/generate_paper_map_md.py` reports "Strategy rows: 873 / Portfolio rows: 146", and regenerating gives **zero diff** vs committed MD. Note: the MD table still lists `portfolios.py` and `lp_algo.py / crp.py` as files; only `strategy_lazy.py` is missing from the table. | Rename `portfolios.py` → `lazy_portfolios.py` in the CSV. |
| 17 | §5.1 ticket commands verbatim | FAIL | On a DB copy: `list --status open` OK (38). `add …--category "double_execution_lag"` → exit 2, invalid choice. `update 201 --status fix_identified --fix … --fix-commit abc1234` succeeds and **modifies real ticket #201**. `show`, `stats` OK. | Use `--category strategy` in the example. Use a placeholder id (`<id>`) instead of 201. Document `critical` severity. |
| 18 | §3.1 template verbatim | PASS (note) | No TypeError. Verbatim import fails at `ensure_cache("my_required_data.csv")` (FileNotFoundError, placeholder). With that line removed, `from_registry("my_mode")` constructs, and `run_daily_direct` fails only on the intentional placeholder `B` (NameError). The `AlgoResult(X, B, initial_wealth=…)` signature matches `result.py`. | Comment out the placeholder `ensure_cache` line in the template. |
| 19 | Every code example executes | PARTIAL | 20 python blocks: all compile. Bash examples: §6.1/§4.2 `from strategy_<name> import MODE_REGISTRY` works for only 283/517 files (others use prefixed registries). §5.1 add fails (item 17). §6.2 uses `strategy_example`, which doesn't exist. §9.1 `get_tax_implications` matches `algo.py:411` (defaults at `:405-408`). §12.2 `--restore` prompts interactively (`input()`), so it can't be scripted. | Make the examples generic using `run_all_strategies.registry_for_class`. Add `--yes` to archive restore. |
| 20 | `archive_caches.py --create` | FAIL | Works (fresh-clone data: 227 files, 57 MB → 19.5 MB tar.gz in 13 s), but has the bugs in F2/F3. Rotation (`keep=3`) **deletes** old archives without asking, against the deletion policy. Real post-full-run size: unverified (run not finished). | Exclude via `any(part in EXCLUDE for part in path.relative_to(DATA_DIR).parts)`. Gitignore `data/archives/`. Exclude tracked `*.py`. |
| 21 | Clear `data/`, `--restore` | PARTIAL | Literal procedure **fails**: clearing `data/` deletes `data/archive_caches.py` itself ("can't open file"). After `git checkout -- data/archive_caches.py`, `echo y \| … --restore <name>` restored correctly in 0.6 s. The diff vs backup shows only `*.log` files (excluded by design, but tracked: `data/run_all_strategies.log`, `finrl_v2_*.log`) and `data/data`. The restore also overwrites tracked `.py` builders with archive copies. | Move the script out of `data/` (e.g. `tools/`), or document "restore after a fresh clone". Don't archive tracked files. |
| 22 | 5 cache builders from scratch | PASS | Seed-42 picks: `build_fcfaristocrats_cache.py`, `pull_bil_cache.py`, `pull_fred_daily.py`, `pull_french_mom.py`, `pull_yieldcurve_spread.py`. 4/5 finish in ≤1 s each (BIL 4877 rows 2007-05-30→2026-10-15; FRED daily 7779 rows; French MOM 1196 rows 1927-01→2026-08; yield curve 605 months). `build_fcfaristocrats_cache.py` with FMP key: **887 s (~15 min)**. It chains into `pull_fundamentals_pit.py` (908 tickers, 50,090 quarterly rows) and wrote `fcfaristocrats_pit.parquet` shape (129, 4540), 2016-01-31→2026-09-30. | Print an ETA for long builders. Document their runtimes. |
| 23 | Which builders need `FMP_API_KEY` | PARTIAL | 18/82 builder scripts reference FMP (list in Details). No-key test: 5 non-FMP builders OK. `pull_spy_daily` and `pull_payout` exit 1 with a clear error (good, fail-loud). `pull_epu` matched the FMP grep but ran fine without a key. The docs (§12.1) say "All". | Replace §12.1 with the actual list (Details §23). |
| 24 | `ensure_cache` registry 97 entries, builders exist | PASS | 97 entries, 82 unique builder scripts, 0 missing (own check plus `test_registry.py`). Only 5 caches are present in a fresh clone. | — |
| 25 | Full `run_all_strategies.py` wall-clock | BLOCKED (in progress) | Started 13:47 PT, `SKIP_PLOTS=1`, py3.11, FMP key from env. At ~14:15 PT it was still in the up-front cache build (20 caches generated; FMP-heavy `pull_ohlcv`, `pull_analyst_grades`, `pull_fundamentals`, `build_divstreak` running 25+ min). Log: `/workspace/blind-review/fullrun.log`. | Document the expected cache-build time. Ship a data archive. |
| 26 | Count ran/skipped/failed | BLOCKED | Depends on 25. | — |
| 27 | Skips legitimate? | BLOCKED | Depends on 25. The 8 smoke-test skips are FRED-data skips (legitimate in no-network CI but mislabeled). | — |
| 28 | `final_summary_report.csv` row count | BLOCKED | Depends on 25. | — |
| 29 | `generate_dashboard.py` | BLOCKED | Depends on 25. Doc inconsistency: §10.5 says "Expect 50-100MB"; the committed `taa_library_dashboard.html` is 2.6 MB. | Reconcile. |
| 30 | `test_regression.py` with full caches | BLOCKED | Started on the fresh clone. It began building caches (FMP) in parallel with the full run, causing duplicate builders (F5), so I stopped it. It needs full caches; re-run after item 25 finishes. | Add a guard to skip/exit when caches are missing, with a clear message. |
| 31 | Perturb a param ±10% on 3 strategies | PASS | Clone only, never committed. Yahoo prices, 2010-01→2026-09, runner convention. **trendfriend** `sma_months` 9/10/11: CAGR 3.30/3.25/3.12%, Sharpe 0.61/0.58/0.56, MaxDD −8.69/−9.94/−9.94% (stable). **asymma** `buy_ma` 108/120/132: CAGR 6.36/7.07/7.42%, Sharpe 0.68/0.75/0.79, MaxDD −18.5/−15.9/−14.9% (moderately sensitive, monotonic). **daa3** `lookback_months` 11/12/13: identical 4.48%/0.64/−15.69%, because `lookback_months` only sets warmup (`strategy_daa3.py:249`), not the 13612W momentum. Picks: the seed-42 draw (gzkelly, condvol, asymma) was replaced for gzkelly/condvol, which have no numeric registry params. | Document that daa3 `lookback_months` is warmup-only, or rename it. |
| 32 | Fixture example under 1 s | PARTIAL | The §6.2 snippet uses placeholder `strategy_example`. Real attempts on `multi_asset_daily_2020_2023.csv`: `ma_triple` ran in 0.127 s. `kalmantrend` ignored the passed prices and crashed on missing `taa_prices.csv` (F6). `condvol` needs 10 y of history (`ValueError: No valid monthly signals`). `donchian` has no `run_daily_direct`. A bulk loop timed out because some imports/constructors hit Yahoo. | Name one real strategy in §6.2 and add it to CI. |
| 33 | `problem_report.py stats` vs docs | PARTIAL | Actual: 222 total; open 38, fix_identified **140**, verified 42, wontfix 2; severities include critical 5. Docs (§5.1:760): 38/**142**/42/2. Category vocabulary in the DB (23 values, e.g. `execution_lag`, `double_execution_lag`) is wider than the CLI's 8 choices. | Generate counts from the DB, or drop them from the docs. |
| 34 | 5 open tickets reproducible/clear | PARTIAL | Picks [9, 60, 105, 115, 124]. #105 reproducible (no `ssrn-4411616`/`4139328` PDFs). #115 reproducible (`result.py:920,926` import `portfolio_selection.*`). #124 reproducible (`holdings_combiner.py:120`, `strategy_profiler.py:301`). **#9** too vague to reproduce ("fixes were in progress"). **#60** stale/obsolete (F10). | Close #60. Rewrite #9 with a repro. |
| 35 | 5 fix_identified: fix in code? | PARTIAL | Picks [8, 38, 79, 96, 117]. #38 yes (dash imports gone, normalization at `lp_algo.py:57-60`). #96 yes (ci.yml installs full requirements). #117 yes (those parquets untracked + gitignored). #8: claim only, nothing to check in code. **#79**: the fix text is about `fundamentals_cache.csv`, but `annual_bookps/annual_fscores/ttm_fscores` are still not registered in `ensure_cache.py`. None of the 5 have `fix_commit`. | Re-open or split #79. Backfill `fix_commit`. |
| 36 | 5 verified: independently verify | PASS | Picks [28, 65, 83, 88, 135]. #28 `_omit(` used 9× in runner. #65 no bespoke `"EAA"` block. #83 README has no `make_plots`/`masterRun25`/`~90`. #88 superseded (CI now installs everything, so OPTIONAL_DEPS no longer matters). #135 `strategy_durham.py:231-252`: returned B is signal-date; `shift(1)` only on the internal exec copy. | — |
| 37 | grep for hardcoded secrets | FAIL | `run_all_strategies.py:26` FMP key `<REDACTED>` (32 chars) with a "DO NOT OVERWRITE" guard. `git grep` for the value: only that file. No other hardcoded key/token/secret literal found by pattern scan of tracked `.py/.md/.txt/.json/.yml`. | **Rotate the key now.** Load it from env or a gitignored `.env`. Remove `setdefault`. Drop the path allowlist in `.gitleaks.toml`. |
| 38 | `.gitignore` coverage | PARTIAL | Covers registered caches, `data/*.csv` (with curated re-includes), equity curves, plots. **Missing:** `.env`/`*.env`, `data/archives/`, `*.tar.gz`, `data/.fmp_cache/` (tracked JSON), `*.log`. `git status` after `--create` shows untracked archives. | Add those patterns. |
| 39 | API keys in git history | FAIL | Same value in 3 commits touching `run_all_strategies.py`: added `fc9a3a0` (2026-10-12 21:09 PT), removed `5338587` (2026-10-12 21:46 PT), re-added `686df8c` (2026-10-14 17:56 PT). Present on main since then. The earliest appearance anywhere in history is `fc9a3a0`. | Rotate the key first. Then optionally `git filter-repo` (needs a force-push and owner approval). |
| 40 | Duplicate strategies | PARTIAL | Same paper title in multiple files (from paper map): 11 groups. Mostly intentional variants (gtaa5/13/agg3/agg6; qlib_tra/_daily; tlh/tlh_stock). **Likely true duplicates to review:** `strategy_pragmaticaa.py` vs `strategy_pragmatic_aa.py` (both Quantpedia Pragmatic Asset Allocation); `strategy_faber12mhigh.py` vs `strategy_faber_nearhigh.py`. Equity-curve comparison pending the full run (**unverified**). | Compare curves. Merge or document the difference. |
| 41 | Dead code / unused imports | PARTIAL | pyflakes: 298 unused imports in 103 files; 6 undefined names. Real: `run_all_strategies.py:546` (F4), `crp.py:71` (`ternary` not imported, plot path), `strategy_consensus_canary.py:542` (already #226). `strategy_turtlesoup.py:270` is a false positive. vulture (≥60%): 35 unused functions. | Fix F4. Add a ruff/pyflakes CI job (unused imports as warnings). |
| 42 | All 517 files discovered by runner | PASS | `test_smoke`: "checking runner-discoverability of 517 strategy files … Runner-discoverable algos: 522", passed. To be reconfirmed against the full-run output (item 26). | — |
| 43 | `research/sandbox/` candidates | PARTIAL | 3 sandbox files. `commdualmom` promoted (PROMOTED.md, copy retained per policy). **`maxreversal` and `micromom`** have no entry in PROMOTED.md or REJECTED.md (REJECTED.md is empty). PROMOTED.md lists `sepplucic`, but no sandbox file exists for it (deleted or never staged). | Log decisions for maxreversal/micromom. |
| 44 | 5 recent commits | PARTIAL | `d8cf166`, `44d3ce1`, `1645c27`, `9f01436`, `ab5b45f`: all by "Spark", all directly on `main`, against the §7.1 branch-first rule. Messages are clear. Ticket commits reference #215-#226. `1645c27` "reconstruct tickets #215-225 (lost to concurrent writes)" shows the binary SQLite DB in git loses data under concurrent agents. | Use branches. Consider a text-based (SQL dump/JSONL) ticket store, or a single writer. |

---

## Details

### Environment (items 1–5)
```
git clone (https)                          19 s
du -sh repo / repo/.git                    1.2 G / 909 M
uv venv -p 3.11 --seed; pip install -r     59 s, exit 0, venv 2.5 G
uv venv -p 3.12; pip install -r            exit 1 — matplotlib==3.6.3 build (./configure failed)
uv venv -p 3.13; pip install -r            exit 1 — meson: Unknown compiler(s) [c++ …]
uv pip install -r requirements.txt (3.11)  fails: requests==2.32.3 not on download.pytorch.org index
```
README tests on 3.11: smoke 5 s, import_gate 3 s, tier2 1 s, registry 0 s, docs 0 s. All exit 0.

### Random picks
- **Items 6–12 (seed 42, 20 of 517):** allweather, anomalyhedge, aqrsize, asymma, condvol, cpiaccel, daa3, dga, earnrev, gzkelly, inflationcompass, insider, investclock, kalmantrend, liqmom, momentumseq, movement, stockpick, stressreversal, trendfriend.
- **Item 13 (seed 42, 10 of 22 with matched PDFs):** adts, condvol, defensefirst, ebp, haa3, metalearner, networkmom, qlib_tra, shu_jump, verma_hmm.
- **Item 22 (seed 42, 5 of 82 builders):** build_fcfaristocrats_cache, pull_bil_cache, pull_fred_daily, pull_french_mom, pull_yieldcurve_spread.
- **Items 34–36 (seed 42 within each status):** open [9, 60, 105, 115, 124]; fix_identified [8, 38, 79, 96, 117]; verified [28, 65, 83, 88, 135].

### §23 Builders that reference FMP (18)
build_divstreak_cache, build_opportunistic, build_sector_cache, insider_sentiment, pull_13f, pull_analyst_grades, pull_cashoverlay, pull_constituents, pull_epu*, pull_fundamentals, pull_fundamentals_pit, pull_insider_transactions, pull_ohlcv, pull_payout, pull_sector_pe_adapter, pull_sp500_pit_prices, pull_spy_daily, pull_tqxdiv_ohlcv. (*keyword match; ran fine without a key.) Builders that *call* these (e.g. build_fcfaristocrats → pull_fundamentals_pit, build_divyield → pull_ohlcv) need the key transitively. `data/FMP credentials.py` first tries `/opt/muse/...` and `/opt/hatch/...` `dynamic_credentials` modules (original-VM only), then `FMP_API_KEY`.

### Archive test transcript (items 20–21, separate local clone `/workspace/blind-review/archtest`, data backed up first)
```
--create #1: Found ~ files, Total 57.1 MB → data_archive_…_140002.tar.gz 19.5 MB (13 s)
--create #2: Found 227 files, Total 76.6 MB → …_140016.tar.gz 38.9 MB
tar tzf #2 | grep archives/  → archives/data_archive_…_140002.tar.gz (nested)
tar tzf #2 | grep test_fixtures → 3 files (not excluded)
git status → ?? data/archives/
rm data/* (except archives) → --restore: "can't open file data/archive_caches.py"
git checkout -- data/archive_caches.py; echo y | --restore …_140002.tar.gz → complete, 0.6 s
diff vs backup: only *.log (tracked) and data/data missing
```

### Proposed tickets (NOT inserted into the DB)
| Sev | Category | Title | found_in |
|---|---|---|---|
| high | runner | Hardcoded FMP API key in runner and git history; rotate, move to env/.env, remove gitleaks path allowlist | run_all_strategies.py:26; commits fc9a3a0, 686df8c |
| high | cache | archive_caches.py nests prior archives and doesn't exclude test_fixtures (Path.match on last component only) | data/archive_caches.py:37-50 |
| high | cache | data/archives/ (and *.tar.gz, .env) not gitignored, contrary to the script docstring | .gitignore |
| high | runner | Undefined `name` in #134 warning raises NameError, swallowed by outer except, so tickers are silently emptied | run_all_strategies.py:546-549 |
| medium | cache | No inter-process lock in ensure_cache; nested builder calls run the same builder twice concurrently | data/ensure_cache.py:255 |
| medium | strategy | 85 run_daily_direct implementations ignore prices_daily and read caches directly (fixture workflow bypassed) | e.g. strategy_asymma.py:274, strategy_kalmantrend.py:319 |
| medium | strategy | Registered caches read without ensure_cache (fresh-clone crash outside the runner) | strategy_earnrev.py:150, strategy_liqmom.py:148, strategy_asymma.py:193, strategy_movement/cpiaccel/dga (fred_cache.csv), strategy_daa3.py:406 |
| medium | docs | §5.1 add example uses an invalid category; update example targets real ticket #201; `critical` severity undocumented | docs/AGENT_PROCEDURES.md:716-723 |
| medium | docs | §12.1 says all builders need FMP; actually 18/82 | docs/AGENT_PROCEDURES.md:1248 |
| medium | docs | adts mis-cited (author/title/year); networkmom's cited paper missing, wrong PDF tagged | strategy_adts.py SOURCE; strategy_networkmom.py:10 |
| low | docs | README omits that 3.12 fails too; uv pip needs --index-strategy | README.md:31 |
| low | cache | archive restore is interactive-only and lives inside data/ (literal "clear data/ then restore" fails) | data/archive_caches.py:151 |
| low | strategy | investclock B labels are calendar month-ends | strategy_investclock.py:353-356 |
| low | docs | Ticket counts in docs (142 fix_identified) ≠ DB (140) | docs/AGENT_PROCEDURES.md:760 |
| low | docs | Ticket #60 obsolete; #79 fix text doesn't match its title; 105/140 fix_identified lack fix_commit | problem_reports.db |
| low | strategy | crp.py plot path uses `ternary` without importing it | crp.py:71 |
| low | docs | Smoke test labels FRED data skips as "optional dep missing" | tests/test_smoke.py |
| low | docs | Sandbox maxreversal/micromom have no PROMOTED/REJECTED decision | research/sandbox/ |
| low | strategy | Likely duplicate strategies: pragmaticaa vs pragmatic_aa; faber12mhigh vs faber_nearhigh | — |

### Unverified / pending
- Items 25–30: full run in progress at the time of writing. Log `/workspace/blind-review/fullrun.log` on the review box.
- Item 40: duplicate confirmation via equity curves.
- Item 2: behaviour of 3.12/3.13 on a machine *with* a C++ compiler.
- Item 13: qlib_tra checked at architecture/summary level only.

---

## Delta: origin/main moved during the review (`d8cf166` → `7b35171`)

This branch is cut from `7b35171` (2026-10-15 14:14 PT). Its 8 new commits were checked against the findings above:

| Finding | Status at `7b35171` |
|---|---|
| F1 hardcoded FMP key (`run_all_strategies.py:26`) | **Still present** |
| F3 `.gitignore` lacks `data/archives/`, `.env` | Still open |
| F4 `{name}` NameError (`run_all_strategies.py:546`) | Still open |
| F7 §5.1 `--category "double_execution_lag"` | Still open (`AGENT_PROCEDURES.md:717`) |
| F8 "All builders need FMP" | **Fixed in wording**. §12.1 now says "20 of 89". My count is 18 of the 82 builder scripts in the registry (89 presumably counts every `data/pull_*`/`build_*`), so the count should be reconciled. |
| Item 30 regression test | `a3dcb2b` makes `test_regression.py` fail loudly when caches are missing (not re-run). |
| Item 33 ticket counts | **Worse**: DB is now 227 total, 37 open, 146 fix_identified, 42 verified, 2 wontfix. Docs still say 38/142/42/2 (`AGENT_PROCEDURES.md:760`). |
| Item 12/F6 `taa_prices.csv` | Documented as a prerequisite (`AGENT_PROCEDURES.md:867`). The code still lacks `ensure_cache`. |
| Literature | `51749b7` removed the wrong `ssrn-2129475.pdf` and the root duplicate `ssrn-5199701.pdf`, and added 15 PDFs. Item 14 not re-run. |
| Item 44 | All 8 new commits are again direct to `main` (7 by "Spark", 1 by maulinb, message "files"). |
