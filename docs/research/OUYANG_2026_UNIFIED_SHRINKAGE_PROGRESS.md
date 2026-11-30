# Ouyang et al. (2026) Unified Shrinkage — Progress Log

**Paper:** Ouyang, Tong, Yuan, Guofu Zhou & Jason Zhou, “Unified Shrinkage for High-Dimensional Portfolio Choice,” SSRN 6959079.  
**Primary source:** User-supplied 94-page PDF, `ssrn-6959079.pdf`.  
**Working branch:** `main` only.

## 2026-11-29 — Primary paper recovered and first implementation committed

- Located the supplied PDF in the user's files after the prior SSRN HTTP 403.
- Extracted Eq. (12), Eqs. (26)–(31), and empirical design Section 7.1.
- Confirmed this is a monthly mean-variance portfolio-construction method, not a timing signal.
- Implemented mean-only and weight-only closed-form rules (Eqs. 23/25), covariance-only, fully Unified/Unified-Raw, and Unified-Cov/Unified-Cov-Raw estimators in `research/sandbox/sandbox_strategy_ouyang_2026_unified_shrinkage.py`.
- Implemented rolling month-end decisions, next-month execution, 4% volatility scaling, residual RF sleeve, drift-aware L1 turnover, and 0/10/20 bps cost support in `research/sandbox/ouyang_2026_unified_shrinkage_algo.py`.
- Added public Ken French 100-portfolio data builder for Size/BM and Size/Investment panels and registered the caches.
- Added synthetic tests for the equations' matrix structure, projected parameters, target-vol scaling, N>T operation, and causality.
- Added a dedicated workflow that builds the two public 100-asset panels, runs tests, and smoke-tests Unified-Cov on both panels.
- Added the equation-level rule sheet with Table 4/5 replication targets, updated the Guofu Zhou paper inventory, and added `research/sandbox/run_ouyang_2026_unified_shrinkage_backtest.py` to run the U.S. 100-portfolio rolling cost grid and save a CSV artifact.
- Early focused runs failed before pytest because of Ruff formatting and a data-builder import-path issue; formatting and import-path issues have been corrected. A full 180-case empirical grid and artifact upload were added to the focused workflow.

## Exact implementation conventions

- Sample covariance uses denominator T-1 as in Eq. (6).
- Positive ridge lambda_1 is selected on a logarithmic grid followed by local scalar refinement. The compact numerical interval is `[max(0.01*average_variance, 0.001), 0.01]` for N>=T and `[max(1e-7*average_variance, 1e-6), 0.01]` for N<T (upper bound expanded only if needed). The paper requires a compact positive domain in the high-dimensional case but does not prescribe these numeric endpoints; boundary-hit diagnostics and sensitivity checks remain required.
- Unified-Cov uses the covariance-only lambda_1 from Eq. (28), then computes lambda_2/lambda_3 conditionally from the paper's 3x3 K^{-1}m system in Eq. (31).
- Projected variants apply positive-part projection to lambda_2 and lambda_3.
- Risky weights are scaled to 4% estimated volatility. The residual allocation is the risk-free sleeve.
- Returns at t are estimated using the trailing window through t; the resulting target weights are applied to t+1.
- Costs use the paper's full L1 convention and are charged to the next holding-period return after rebalancing.

## Remaining gates

1. Get dedicated Ruff + pytest workflow green.
2. Confirm both official French archive URLs and panel date/column contracts.
3. Run rolling Unified-Cov backtests for both 100-asset panels at T=60/120/180/240 and costs 0/10/20 bps.
4. Run full Unified as a comparison at selected windows, and compare covariance-only / naive / sample tangency baselines.
5. Reconcile the paper's Table 4 Sharpe ratios and Table 5 maximum-short statistics. Table 4 labels OOS July 1963–December 2025, but Section 7.1 requires a common 240-month warm-up. The public French Size/Investment panel starts July 1963, so it cannot produce a July 1963 OOS start without pre-1963 input data. The current public-data implementation follows Section 7.1 and begins OOS after the 240-month warm-up; matching Table 4's date label requires the authors' pre-1963 panel or clarification.
6. Record current CRSP/French data-vintage differences and numerical search-bound sensitivity.
7. Do not promote to production until the paper's empirical tables and implementation conventions are reconciled.

## Current validation status

- Early dedicated workflow attempts failed before tests due Ruff formatting and then a data-builder import-path error; both issues have been corrected in later commits. The latest focused workflow (run `46285389827`, commit `a78f9a63`) and subsequent Code Quality runs are queued. The GitHub Actions queue is not advancing; no passing pytest/CI result or empirical performance claim is confirmed yet.

## 2026-11-29 — Primary equations and high-dimensional domain corrections

- Added the paper's closed-form mean-shrinkage and weight-shrinkage estimators (Eqs. 23 and 25); they are available only when T>N, as in the paper.
- Corrected the empirical timing convention: the paper uses a common Tmax=240-month warm-up for every T in {60,120,180,240}. The Algo now begins all four OOS streams after the 240th observation and applies weights to the following month.
- Enforced a compact lambda_1 search interval: lower bound max(1% of average sample variance, 0.001) when N>=T, or max(1e-7 of average variance, 1e-6) when N<T; upper bound 0.01 (expanded if needed). The positive N>=T lower bound follows Theorem 5.3's compact-domain condition. These numeric endpoints are explicit conventions, not paper-specified values; sensitivity testing remains required.
- Added regression tests for the Eq. 23/25 closed-form lambdas, common OOS warm-up, N>T regularization/leverage, drift-aware L1 turnover, and next-month cost timing.

## 2026-11-29 — Backtest harness

- Added a repeatable U.S. 100-portfolio runner for Covariance, Unified, and Unified-Cov across both Size/BM and Size/Investment panels, T=60/120/180/240, and costs 0/10/20 bps. It reuses the exact rolling Algo helpers and saves a CSV plus workflow artifact.
- The runner follows the Section 7.1 common 240-month warm-up, so the public-data OOS starts after that warm-up; the Table 4 July 1963 label remains an unresolved data-source discrepancy.


## Grid-count correction — 2026-11-29

The executable runner iterates over 2 U.S. panels × 4 estimation windows × 3 methods (`covariance`, `unified`, `unified_cov`) × 3 transaction-cost levels (0/10/20 bps), for **180 combinations**. Earlier references to a 36-case grid were arithmetic/documentation errors; the runner itself already generated all 180 combinations.

## Additional turnover regression — 2026-11-29

- Added a synthetic test in `tests/test_ouyang_2026_unified_shrinkage.py` that includes a nonzero risk-free return and a residual risk-free sleeve. It verifies that when the next target risky weights equal the correctly drifted pre-trade risky weights, Eq. (35) turnover is zero. This checks the denominator against the full portfolio return, not just the risky sleeve.
- The paper's Eq. (35) sums over the N risky portfolios; the implementation's residual risk-free allocation is implicit and is not separately charged as an extra risky asset. The test exercises this interpretation.

## 2026-11-29 — Diagnostic correctness and redundant-search cleanup

- Code review found that the full Unified and Unified-Raw methods selected `lambda_1` using Eq. (29), but the exposed `covariance_objective` diagnostic still reflected a separate covariance-only optimum from Eq. (28). This was misleading because the diagnostic and reported `lambda_1` referred to different parameter values.
- Corrected the estimator so full Unified methods do not run the unnecessary covariance-only optimizer first, and the covariance-objective diagnostic is evaluated at the full-Unified selected `lambda_1`.
- Added a regression test for both Unified and Unified-Raw to verify that the diagnostic matches the objective evaluated at the returned `lambda_1`.
- Commits: `37a299c` (estimator correction), `bd9844d` (regression test).
- Validation remains pending because GitHub Actions is queued; no pytest or empirical-grid pass is claimed.

## 2026-11-29 — Equal-weight benchmark added to replication grid

- Added a rolling 1/N risky-portfolio benchmark to the U.S. replication runner. Like the paper strategies, it uses the same 240-month common warm-up, each requested trailing estimation window, 4% ex-ante volatility scaling, next-month holding convention, drift-aware L1 turnover, and 0/10/20 bp cost grid.
- The benchmark uses only the trailing sample covariance available at each decision date. It is not a buy-and-hold equal-weight portfolio and does not use future returns.
- Added a test for positive/equal-weight allocations, 4% estimated volatility, common OOS start, and prefix invariance when future observations are altered.
- Commits: `17c516b` (runner benchmark), `2e916ac` (benchmark test).
- This is a benchmark extension, not a reported empirical result; the full data build/backtest and pytest remain unverified until the queued workflow executes.


## Equal-weight benchmark grid correction — 2026-11-29

The runner added `naive_equal_weight` to the original Covariance, Unified, and Unified-Cov subset. At that stage the grid was 2 U.S. panels × 4 lookback windows × 4 strategies × 3 cost levels = **96 combinations**. This subset was subsequently expanded to the full feasible shrinkage-family grid below.


## Full feasible shrinkage-variant grid — 2026-11-29

Expanded the backtest beyond the initial four-strategy subset to include all seven estimator variants implemented from the paper: Mean and Weight (only when T>N), Covariance, Unified, Unified-Raw, Unified-Cov, and Unified-Cov-Raw, plus the rolling 1/N benchmark. The runner omits Mean/Weight for T=60 because N=100 is not less than T. This yields 6 available strategies at T=60 and 8 at each of T=120/180/240, across 2 panels and 3 cost levels: (6 + 8 + 8 + 8) × 2 × 3 = **180 backtest cases**. Sample Tangency and GMV are not yet in this runner, so this is the full feasible shrinkage-family comparison plus naive benchmark, not a complete reproduction of every Table 4 row.

## 2026-11-29 — Grid regression correction and baseline audit

- Corrected the grid-count regression test to include the separately generated `naive_equal_weight` benchmark. It now expects 90 cases per dataset and 180 overall; the benchmark test also explicitly checks that the risky weights preserve equal 1/N proportions after volatility scaling.
- Inspected the paper's Table 4 directly (PDF p. 44): it includes sample Tangency, sample GMV, and naive 1/N in addition to all shrinkage variants. Our runner currently includes naive 1/N but not Tangency/GMV.
- Table 4 reports Tangency and GMV at T=60 despite N=100, when the ordinary sample covariance is singular. The source pages inspected do not state the convention used for these baselines. We will not invent a pseudoinverse/ridge rule and claim an exact replication; the ambiguity is recorded in the source audit.
- No empirical metrics are available yet. GitHub Actions remains queued without runner assignment, so the updated test and the 180-case grid remain unvalidated.

## 2026-11-29 — Dimension-aware runner and cache integrity checks

- Removed the U.S.-specific N=100 assumption from the estimator-feasibility helper. The runner now passes each loaded panel's actual asset count, and its expected-row assertion reuses those loaded dimensions rather than reloading the same parquet files.
- Added tests for N=100 and N=128 feasibility boundaries, including the T>N requirement for Mean and Weight.
- Hardened the French-data downloader: cached panels are reused only if they have 100 columns, a nonempty sample, unique increasing dates, the expected first month, and no missing values. Freshly parsed archives are checked against the same structural requirements before being written.
- Latest Ouyang workflow triggered on commit `37fb9861` and remains queued; the repository's general CI and Code Quality jobs are also queued. No local test run or empirical result has been produced in this environment, so validation remains pending.

## 2026-11-29 — International targets extracted from the paper

- Reopened the supplied SSRN PDF and transcribed Section 7.3 Tables 6–7: two 128-portfolio panels, each combining four 32-portfolio regions (Europe, Japan, Asia Pacific ex Japan, North America), with 60/120/180/240-month windows, 4% target volatility, and 0/10/20 bp costs.
- Added Table 6 Unified-Cov Sharpe targets and Table 7 maximum-short targets to the source audit. These remain replication targets, not measured performance.
- Checked the official Ken French Data Library listings. Regional 32-portfolio Size/BM/OP and Size/Investment/OP panels are listed, but I have not yet verified their individual archive URLs and first-month metadata. No downloader is being built from guessed filenames.
- Current `main` was `0816499394dfdebe68b93cb854c7bce42beac3ce` at the start of this work. The latest Ouyang focused-tests job (run 46288998309) remains queued, with no runner assignment; no CI validation or performance CSV is available.


## 2026-11-29 — Rolling lambda-bound sensitivity experiment

- Added scale-relative search-domain multipliers to the estimator and rolling wrapper. Each trailing window derives its default lambda_1 interval from that window's own covariance scale, then applies independent lower- and upper-endpoint multipliers. This avoids using full-sample volatility to set historical tuning bounds.
- Preserved the absolute `lambda1_bounds` override and made the two override modes mutually exclusive.
- Added tests for a narrower interval (2× default lower endpoint, 0.5× default upper endpoint), a wider interval (0.1× lower, 10× upper), all three covariance/Unified-Cov estimator paths, and rolling-window propagation.
- Added `research/sandbox/run_ouyang_2026_lambda_sensitivity.py`. It runs Unified-Cov on both U.S. 100-portfolio panels at all four paper windows, with default/narrow/wide search intervals and all three transaction-cost levels: 72 sensitivity rows. It records Sharpe/CAGR/volatility/drawdown, selected lambda_1 distribution, lower/upper boundary-hit rates, short exposure, gross exposure, turnover, and costs.
- Extended the focused GitHub Actions workflow to run this experiment and upload `ouyang-2026-lambda-sensitivity` separately from the main U.S. grid artifact.
- Commits: `5e4849c`, `6daf3a3`, `24fb295`, `1103a79`, `47bf946`, `7723509`.
- This is an implementation and test-coverage extension only. The workflow must complete before claiming tests or empirical sensitivity results.

## 2026-11-29 — International source discovery and downloader

- The official Ken French Data Library now confirms all four regional 32-portfolio files for both constructions needed by the paper: Size/BM/OP and Size/OP/Investment. The page lists European, Japanese, Asia Pacific ex Japan, and North American panels under each construction. This resolves the earlier uncertainty about whether the exact regional panels are publicly listed.
- Added `data/pull_french_ouyang_2026_international.py`. It discovers archive ZIP URLs dynamically from the official library's table rows (no guessed archive filenames), requires a unique matching ZIP, parses 32 monthly value-weighted portfolios, and validates the July 1990 start, date integrity, and missing values before writing caches.
- Added a mocked HTML regression test for region/construction archive discovery and wired the eight-panel build plus 128-column assembly smoke checks into the focused Ouyang workflow.
- The international downloader and workflow have not yet executed in CI. The archive parser assumptions (one ZIP link per matching table row and the shared monthly archive layout) remain pending live validation. No international performance statistics are claimed.

## 2026-11-29 — International 128-asset execution path added

- Added a dedicated international runner for both 128-portfolio constructions. It concatenates four 32-portfolio regional panels, aligns the sample to the French monthly RF series, applies the same rolling estimator, 4% volatility target, drift-aware turnover and next-month transaction-cost treatment as the U.S. runner, and writes a 168-row CSV.
- Registered all eight regional parquet caches with `data/ensure_cache.py`.
- Added the international runner and output artifact to the focused GitHub Actions workflow, plus a regression test for the 168-case international grid.
- This is implementation only. The regional downloader's live archive discovery, parser compatibility, exact 1990-07 start and end-of-2025 coverage, and the resulting performance metrics still require CI execution. GitHub Actions has continued to queue jobs without runners in this session.

## International grid-count correction and OOS-date caveat — 2026-11-29

- Corrected the international runner/test case count: with N=128, both Mean and Weight require T>N, so they are omitted at T=60 and T=120. Each construction therefore has (6 + 6 + 8 + 8) × 3 = 84 cases, or **168 total** across the two constructions. The U.S. N=100 grid remains 180 cases.
- Important timing caveat: the regional French portfolios' stated history begins July 1990, while the paper's common 240-month warm-up means the first tradable OOS month in this implementation cannot be earlier than July 2010. The paper's July 1990–December 2025 investment-period label therefore conflicts with a 240-month warm-up unless an earlier estimation sample or different window-specific evaluation convention is used. The runner reports actual OOS dates and does not relabel July 2010 as July 1990.
- The international pipeline remains unvalidated until Actions runs the downloader and grid. No Table 6 performance replication is claimed at this stage.


## International regional-label and CI review — 2026-11-29

- Reviewed the international runner against the U.S. runner and confirmed that transaction costs are shifted exactly once in net returns: `_apply_costs` charges decision-date turnover to the next holding month. The runner's separate `costs.shift(1)` is only for the reported cumulative cost diagnostic.
- Found and fixed a blocker in regional assembly: French portfolio labels repeat across regions, so a plain column concatenation produced duplicate names and failed validation. The international loader now prefixes every column with its region (for example, `europe__` and `japan__`) before concatenating, preserving 128 distinct series.
- Added a regression test for the 128 unique namespaced columns and corrected the stale international case-count error message.
- Added both international Python files to the focused workflow's Ruff lint and format checks.
- The official Ken French page lists the exact regional Size/BM/OP and Size/OP/Investment archives for Europe, Japan, Asia Pacific ex Japan, and North America (library rows 446–464). The archive links are ZIP files; the downloader resolves them from the page rather than hard-coding filenames. <https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html>
- Commits: `e7e0acf` (runner fix), `7fd759b` (regression test), `004ef72` (lint inclusion), `28b4d68` (format inclusion).
- No live CI completion or performance result is confirmed yet.


## International RF date-alignment blocker fixed — 2026-11-29

- A deeper review of the shared French FF3 parser found that it stores monthly observations at the first calendar day (e.g. 1990-07-01), while the international portfolio parser stores month-end dates (e.g. 1990-07-31).
- The U.S. loader already normalizes both indexes to month-end. The international loader did not, which would have made the date intersection empty and prevented any international backtest.
- Fixed the international runner to normalize the RF index to month-end before slicing and joining. Added a regression test for July–September 1990 month-start to month-end conversion.
- Commits: `82df491` (date alignment), `5a73f88` (regression test).
- This is a code-review fix, not an executed result. GitHub Actions remains queued; no CAGR/Sharpe/drawdown is yet verified.


## 2026-11-29 — Focused workflow failure triage and lint repair

- Retrieved the complete job log for focused run 46288998309. It completed with failure at the Ruff step; the French-data build, estimator tests, and backtest grid were skipped. The log identified import-order violations in the Algo wrapper and test module, plus an undefined/late-bound `scale` reference in the estimator version used by that run.
- The current main-branch estimator source was re-read and now computes the covariance scale before constructing the lambda search bounds; no unsafe lint auto-fix was applied to that numerical path.
- Fixed the two remaining import-order violations directly on main: `research/sandbox/ouyang_2026_unified_shrinkage_algo.py` (commit `0d4f2157`) and `tests/test_ouyang_2026_unified_shrinkage.py` (commit `f5825b67`). These code/test-path changes should retrigger the dedicated workflow, which now includes the international downloader and runner in its lint/format scope.
- **Validation status:** the earlier run is a confirmed failure, not a queue-only status. The new commits have been pushed, but no result for their triggered run is yet verifiable. Do not claim pytest, archive builds, or U.S./international backtest metrics until a new run completes and its artifact is inspected.


## 2026-11-29 — Target-volatility unit clarified from the primary PDF

- Re-read Section 7.1 on PDF page 42. It explicitly sets \(w^\top \hat{\Sigma} w = 0.04^2\) on monthly return panels, so the 4% target is a **per-month** standard deviation, not an annualized 4% target. Annualization is used separately for reported Sharpe ratios.
- The existing monthly `target_volatility=0.04` implementation and its tests are consistent with the paper. Clarified this in the estimator and Algo docstrings (commits `30cb94f2`, `e8282bf2`) and the rule sheet (`eb76b75e`). No scaling change was required.

## 2026-11-29 — Second focused-workflow lint triage and repair

- Inspected the failed focused run [46295815296](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46295815296) and its complete job log. It failed at Ruff before either French panel build, estimator smoke test, pytest, or the 180-/168-case backtest grids ran. This was a real lint failure, not a data or algorithm test failure.
- The log identified two remaining defects not fixed by the earlier import-order commits: an unused `METHODS` import in `research/sandbox/run_ouyang_2026_unified_shrinkage_international_backtest.py`, and reversed local import order in `test_international_replication_grid_has_168_feasible_cases`.
- Removed the unused import (commit `e339722b91206c27789986c8f38bc60f2ba9c173`) and corrected the test import order (commit `0db9d3a69c1a73e56b6e2ef583e3341f528afcbd`). Both changes are limited to the exact Ruff findings; estimator mathematics and paper parameters were not changed.
- The new dedicated workflow run [46297209717](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46297209717) is queued on the corrected commit. The prior run [46295815296](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46295815296) is confirmed failed at Ruff; its data builds, tests, and backtests were skipped. No Ouyang test pass, panel build, or performance result is claimed yet.
- Next: inspect run 46297209717 after it receives a runner; require Ruff to pass, then verify both U.S. and international French panel coverage, all focused tests, the U.S. 180-case grid, the international 168-case grid, and the lambda-bound sensitivity artifact. Compare Tables 4–7 only after those outputs are available. Keep the 4% target explicitly per-month as established from Section 7.1; do not change it to an annualized target.


## 2026-11-29 — French Size/BM missing-data gate and warm-up repair

- Latest dedicated run [46298641016](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46298641016) on commit `962dea58533c` passed Ruff and formatting, then failed while building the French Size/BM panel because the shared parser converts French missing-value sentinels to NaN and the Ouyang downloader rejected any NaN. The international build, estimator smoke test, pytest, and all result grids were skipped.
- The failed run did not report where the missing cells occur. The downloader now trims only a leading incomplete prefix from the Size/BM panel, and only if the first complete month is no later than July 1943. That preserves the 240 consecutive monthly observations needed before the paper's July 1963 U.S. OOS start. Any incomplete month after the first complete month is rejected with the date and affected columns; no imputation or forward fill is used.
- The downloader also rejects missing calendar months, validates the 2025-12 endpoint, and applies the same contract when deciding whether an existing cache can be reused. Size/Investment still requires its exact July 1963 start and a complete panel; its 240-month common warm-up still makes the first available OOS month July 1983, a documented source/data discrepancy rather than a date to relabel.
- Added focused regressions for leading-prefix trimming, internal missing-month rejection, insufficient warm-up rejection, calendar continuity, and the stricter Size/Investment contract. Updated the workflow's panel assertions to match the documented sample contract.
- This is a data-ingestion correctness repair only. No pytest pass, empirical CAGR/Sharpe/drawdown, or Table 4–7 replication is claimed yet.
- Next: inspect the new focused run. Require the U.S. panel build, international panel build, Algo smoke test, all focused tests, the 180-case U.S. grid, 168-case international grid, and 72-case lambda-bound sensitivity artifact to complete before comparing against Tables 4–7. If the French Size/BM archive contains an internal missing month, investigate its provenance instead of dropping or filling it.


## 2026-11-29 — U.S. OOS-history and turnover alignment fixes

- Corrected the U.S. sample loader so pre-July-1963 Size/BM observations remain available for the 240-month rolling estimation window. Size/BM public panel begins July 1943, so its 240-month warm-up ends June 1963 and OOS starts July 1963. Size/Investment public panel begins July 1963, so its OOS start remains July 1983 after the same warm-up.
- Restricted reported turnover, gross exposure, short exposure, and decision weights to decisions that govern OOS returns; excluded the terminal December 2025 signal because it would govern January 2026. Aligned turnover metrics to the following holding-month return in both U.S. and international runners.
- Added tests for pre-OOS history retention, OOS start, and decision-to-holding turnover alignment. Updated rule sheet and inventory.
- The first workflow after these changes, [46307694849](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46307694849), failed only at `ruff format --check`: one test file had an extra blank line at line 522; Ruff lint itself passed. Fixed the formatting in commit `e2e60f95`. The new dedicated workflow run [46313358592](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46313358592) was queued; no data build, pytest, empirical grid, or table replication is yet confirmed after the fix.
- Next: verify run 46313358592, then build/reuse all 10 U.S. French panels and both international 128-portfolio panels; execute the 180-case U.S. and 168-case international grids plus 72-case lambda-bound sensitivity experiment; compare Tables 4–7 and inspect lambda boundary hits.

## 2026-11-29 — Ouyang workflow data-quality blocker exposed

- The formatting-only failure was fixed in commit `e2e60f95`; the rerun [46313358592](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46313358592) passed Ruff lint and formatting.
- The workflow then reached the French Size/BM builder and stopped on a genuine source-data gap: the current Ken French 100 Size/BM monthly archive has an incomplete 100-portfolio row at July 1953, with missing portfolio `ME9 BM8` (after the first complete row July 1945). The builder correctly fails closed instead of filling or dropping an internal month.
- No French panel artifact, Ouyang pytest run, U.S./international backtest, or lambda-bound sensitivity result was produced by this run. The public data detail page confirms the 100 Size/BM archive's current monthly history, but does not explain the individual missing portfolio return.
- Do not impute this value, substitute a neighboring portfolio, or drop the month and pretend the 240-month window is consecutive. Next: inspect the source archive row and historical archive/vintage options; determine whether the missing value is a source sentinel or parser/header issue. If it is genuinely unavailable in every permissible source vintage, record the Size/BM 100-asset replication as data-blocked and proceed with Size/Investment where possible, while preserving the paper's common-warm-up caveat.


## 2026-11-29 — Continue empirical work on the independently complete U.S. panel

- The Ken French data-library page explicitly states that missing portfolio data are marked `-99.99` or `-999`. The July 1953 `ME9 BM8` hole is therefore a source-data sentinel, not a parser column-shift or formatting defect. We will not impute it, replace the portfolio, or silently drop a month from the paper's 240-consecutive-month window.
- Added dataset-scoped options to `data/pull_french_ouyang_2026.py`, the U.S. rolling backtest runner, and the lambda-bound sensitivity runner. This allows a transparent Size/Investment-only replication while the 100 Size/BM panel is source-data blocked.
- Updated the dedicated workflow to build and validate the complete Size/Investment 100-portfolio panel, run its U.S. grid (90 strategy/window/cost cases), run the international grid (168 cases), and run Size/Investment-only lambda-bound sensitivity (36 rows). The Size/Investment common 240-month warm-up yields first OOS return July 1983; this is not Table 4's July 1963 label.
- Corrected lambda sensitivity diagnostics to align turnover and all exposure/boundary-hit statistics with OOS decisions that actually govern holding-month returns.
- Commits: `0eb31dd2` (builder dataset filter), `bc0e656f` (U.S. runner dataset filter), `9438787c` (lambda sensitivity OOS alignment and dataset filter), `25fb630e` (workflow Size/Investment fallback), `ba7bf156` (smoke-test turnover display).
- The workflow triggered by these changes is not yet validated. Next: inspect its run; confirm Size/Investment and international builds, all 90 + 168 backtest cases, 36 sensitivity rows, and focused tests. Keep Size/BM marked blocked until a valid complete source panel is identified.

## 2026-11-29 — Size/Investment-only validation workflow queued

- Dataset-scoped builder, U.S. grid, and lambda sensitivity changes are committed. The workflow now bypasses the known Size/BM -99.99 cell without altering or imputing that panel, and uses the complete Size/Investment 100-portfolio panel as a separate empirical test.
- Current focused workflow runs [46313732289](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46313732289) and [46313723382](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46313723382) are queued on commits containing the Size/Investment fallback. They have not yet produced tests or backtest results.
- Later commits also fixed lambda sensitivity's decision-to-holding turnover alignment and made all exposure/boundary-hit diagnostics OOS-only. Do not treat any Ouyang run as validated until the latest workflow run completes on these commits.



## 2026-11-29 — Size/Investment U.S. panel is also source-data blocked

- Inspected the complete log for focused workflow run [46313732289](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46313732289). Ruff and formatting passed. The Size/Investment archive contains a genuine missing-value sentinel in portfolio `BIG LoINV` for July 1976. The builder correctly failed closed; international build, tests, and empirical grids were skipped.
- This disproves the earlier assumption that Size/Investment was independently complete. Current Ken French public 100-portfolio archives have internal missing rows in both candidate U.S. constructions (Size/BM: ME9 BM8, July 1953; Size/Investment: BIG LoINV, July 1976). Neither should be imputed or silently dropped.
- Changed the dedicated workflow to record the U.S. panel as an optional source-data gate, while continuing with Fama–French factors, the international 128-portfolio panels, estimator tests, and international backtest grid. U.S. smoke tests, U.S. performance grid, and lambda-bound sensitivity run only if the 100-asset panel passes strict completeness checks.
- International portfolios start July 1990; the required common 240-month warm-up means actual OOS begins July 2010. This is a separate empirical replication with its own sample caveat, not a Table 4 U.S. replication.
- No empirical result or test pass is claimed from the failed U.S. run. Next: run the revised workflow and inspect whether all eight regional archives are complete, then validate the 168-case international grid and compare against Tables 6–7 with the sample-date caveat explicit.
