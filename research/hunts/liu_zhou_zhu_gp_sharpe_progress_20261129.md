# Liu, Zhou & Zhu (SSRN 3726609) — implementation progress log

Last updated: 2026-11-30

## Current paper

Yang Liu, Guofu Zhou, Yingzi Zhu, *Maximizing the Sharpe Ratio: A Genetic Programming Approach*, SSRN 3726609. SSRN lists a latest revision dated 2026-07-12. Primary landing page: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3726609

The current 84-page SSRN delivery PDF was indexed but returned HTTP 403 when opened in this run. The authors' working-paper page lists a February 2025 version and an online appendix; its linked appendix PDF currently returns 404. I audited the accessible earlier full text and online appendix hosted by the 2020 China Finance Review International Conference: https://www.acem.sjtu.edu.cn/sffs/2020/pdf/paper3.pdf. Treat this as the original spread-GP specification, not proof that the July 2026 revision is identical.

## Paper method recovered

- Score stock i at month t with a function of lagged characteristics: G(X(i,t-1)).
- Sort the cross-section monthly and form a value-weighted top-decile minus bottom-decile spread.
- Maximize the annualized Sharpe ratio of monthly spread returns directly.
- Main feature set: size; one-month reversal R(-1); momentum R(-12,-2); long-term reversal R(-60,-13); and 11 price/MA signals at 3, 5, 10, 20, 50, 100, 200, 400, 600, 800, and 1000 trading days. Standardize each characteristic cross-sectionally each month.
- Function primitives: ADD, MINUS, NEGATIVE, MULTIPLY, DIVIDE, SIN, COS, ABS, and boolean-type CMP. Maximum function-tree depth 30.
- Five independent runs; average the top M=5 models by training Sharpe.
- Validation grid: Pop={100,200,400}, Gen={10,20,40}; the accessible 2020 paper reports <200,40> as the best main-sample validation pair.
- Original split: train 1945:01–1980:12; validation 1981:01–1990:12; OOS 1991:01–2019:12.
- The current 2026 SSRN abstract also describes a separate all-underlying-stocks/SDF optimization application. That objective is not part of the spread-GP class and remains unimplemented.

## Repository work completed this run

All changes were committed directly to main; no new branch was created.

1. `c1db07f` — improved `research/sandbox/sandbox_strategy_liu_zhou_zhu_gp_sharpe.py`:
   - Default GP config now reflects the paper's main <Pop,Gen> choice of <200,40>, with five runs and top-five ensemble.
   - Added the nine-combination paper hyperparameter grid.
   - Added CMP as the explicit boolean convention 1[a>b].
   - Crossover now exchanges subtrees in both directions and returns two offspring.
   - Survivor selection compares parents and offspring together before truncating to Pop.
   - Split feature-only preparation from training/evaluation preparation, so `predict` no longer requires future realized returns or market caps.
   - Enforced chronological separation between training and validation panels.
2. `a028876` — expanded `tests/test_liu_zhou_zhu_gp_sharpe.py` to 13 focused tests covering primitives, tree depth, crossover, decile spreads, reproducibility, prediction without realized returns, the paper grid, chronological validation, duplicate asset-months, and invalid configurations.
3. `a1f98b3` — corrected tree-depth accounting so terminal nodes have depth zero and the 30-level cap counts function levels.
4. `8246c9f` — expanded `docs/research/liu_zhou_zhu_gp_sharpe_rule_sheet.md` with source provenance, rules, deviations, and data gates.

The focused workflow is configured at `.github/workflows/test-zhou-gp-sharpe.yml`. The corrected core run for commit `b3c5ecc` completed successfully: **13 passed in 11.31s**. The follow-up timestamp-gate run for commit `0d67d26` completed successfully: **16 passed in 17.81s**. The newly added CRSP panel builder and its tests are in a new workflow run (46440067716), queued at the time of this log update.

## Explicit reconstruction choices (not verified as author-code settings)

The accessible paper says parent selection is probabilistically biased toward fitter individuals, and describes crossover, mutation, and survivor selection, but does not provide a complete exact probability law in the accessible text/appendix. The code currently uses tournament parent selection, mutation probability 0.25, initial depth capped at 4, constants uniform on [-2,2], protected division, CMP=1[a>b], and top-Pop truncation among parents plus offspring. These are clearly labeled reconstruction conventions, not verified paper parameters. The current online appendix link is unavailable, so do not silently present these choices as exact replication.

## Empirical status and data blockers

The current code is a research model that consumes an already prepared panel. It does not yet build the paper's 15 characteristics or construct the point-in-time CRSP universe.

Required source panel:
- CRSP domestic common stocks on NYSE, AMEX, and Nasdaq (share codes 10/11), with the paper's non-common-security exclusions and $5 price filter.
- Monthly total returns and market equity plus daily price history for the 11 MA signals.
- Reliable historical security identifiers, delisting treatment, and formation/holding-period alignment.
- Lagged characteristic values at formation month t-1 aligned only to subsequent month t returns.

No qualifying CRSP panel was available in the public repository during this run. No CAGR, Sharpe, or MaxDD is claimed from local code. The accessible 2020 paper reports 1.71% average monthly spread return, 4.47% monthly volatility, and 1.32 annualized Sharpe for 1991–2019; these are published paper figures, not reproduced results. The 2026 abstract reports a 75% Sharpe improvement for its all-stock SDF application; that is also not reproduced.

## Exact next steps

1. Retrieve the full July 2026 SSRN manuscript and a working copy of its current online appendix. Resolve CMP semantics, terminal/constant rules, initialization, parent-selection probabilities, crossover/mutation rates, survivor selection, and the all-stock SDF equations.
2. Build a point-in-time CRSP daily/monthly panel for 1945–2019. Implement and test all 15 features, security filters, price filter, and lagged feature/next-month return alignment. Do not substitute the S&P 500 or French size portfolios for the paper's stock universe.
3. Confirm the 13 focused tests pass in GitHub Actions. Then run the nine Pop/Gen combinations on the original train/validation split, freeze the best pair, and evaluate OOS 1991–2019 plus the post-2003 subperiod.
4. Compare the resulting spread-return series and Table 1 statistics to the accessible paper. Record discrepancies rather than tuning away data or specification differences.
5. Implement the 2026 all-stock SDF objective as a separate module only after its equations and data requirements are verified.
6. Do not mark this paper complete or move its status to production until the CRSP replication gates are satisfied.

## Zakamulin workstream handoff

The separate tracker remains `research/hunts/zakamulin_45_paper_review_tracker_20261128.md`. Its latest logged item is SSRN 1951931 monthly forecasting replication: the focused workflow passed, but the monthly data-vintage audit, remaining forecast horizons, and bootstrap inference are still open. No Zakamulin code or status was changed in this Zhou-focused run; continue from those exact gates after the current Zhou paper reaches a defensible stop point.


## Follow-up hardening — 2026-11-29 evening

- `666d3d9` — added `validate_point_in_time_panel`, an explicit ingestion gate requiring formation date, feature snapshot as-of date, return-period end, and asset. It rejects future-dated features, labels that do not end strictly after formation, malformed timestamps, empty panels, and duplicate security/formation rows.
- `0d67d26` — added tests for valid lagged features and rejection of two look-ahead cases. The focused workflow for this and the source commit was launched; latest run IDs observed: 46364395998 and 46364374593 (both in progress at the time of this update).
- `33eea74` — documented the timestamp gate and remaining vendor-vintage caveat in the rule sheet.
- This gate validates declared timestamps; it cannot prove that the vendor's timestamp reflects the actual public availability of a field. The upstream CRSP feature builder still needs to document publication timing, security filters, delisting returns, and market-equity conventions.
- No CRSP stock panel is available in the repository, so no empirical CAGR/Sharpe/MaxDD is claimed. The next blocking step remains obtaining licensed CRSP daily/monthly data or an explicitly approved equivalent; do not substitute ETF/French portfolios and call it a replication.


## CRSP feature-panel builder — 2026-11-30

- `750af36` — added `research/sandbox/prepare_liu_zhou_zhu_gp_crsp_panel.py`. It consumes licensed CRSP daily rows; filters NYSE/AMEX/Nasdaq and share codes 10/11; applies the $5 month-end price filter; compounds RET with DLRET; computes market equity, SREV, MOM, LREV, and the 11 daily price/MA features; aligns each feature snapshot at formation month-end to next-month total return; and records feature-as-of / return-period timestamps.
- `20d76d5` — added synthetic-data tests for common-share/price filters, month alignment, delisting-return compounding, duplicate input rows, and insufficient lookback history.
- `076694e` — strengthened the delisting-return assertion to verify the actual compounded next-month label.
- `df7a62e` — expanded the dedicated GitHub Actions workflow to test both the GP model and CRSP panel builder.
- `4f92a2c` — documented feature formulas, data requirements, and explicit reconstruction conventions.
- MA feature normalization is supported by Han, Zhou & Zhu (2016): trailing average daily price divided by month-end price. Liu et al.'s accessible text names market capitalization but does not specify its transform; builder uses log market equity, explicitly marked as a convention.
- The builder does not bundle or download CRSP. A licensed daily extract must include at least 1000 daily sessions and 60 months of return history before the first formation date. Complete monthly return observations are required by default; missing daily returns invalidate a security-month rather than being imputed as zero.
- No local empirical performance statistics are claimed. The licensed CRSP data dependency remains unresolved.


## Existing repository stock panel inspection — 2026-11-30

- Found `data/stock_pit_panels.pkl` (77,104,715 bytes) in the tracked repository. This is not CRSP by filename or provenance; its schema and coverage are unknown.
- Added `research/sandbox/inspect_stock_pit_panels.py` and workflow `.github/workflows/inspect-stock-pit-data.yml` to report only the pickle's object type, columns, shape, dtypes, and date/index range (no row values). Workflow run 46440371872 was in progress at the time of this update.
- The first nested entry is a dictionary of TTM and point-in-time fundamental DataFrames (e.g., TTM revenue/operating income/EBITDA/net income/OCF, debt/cash/equity/assets/shares); one sample panel is 142 month-ends x 1,810 tickers, 2015-01-31 through 2026-10-31. This is not the required daily price/return history and cannot build the paper's SREV/MOM/LREV/11 MA signals. It may support unrelated fundamental robustness work, not the primary GP feature panel.


## S&P 500 proxy implementation — 2026-11-30

- Added a separate proxy panel builder using FMP split-adjusted daily closes, Yahoo total-return closes, FMP PIT diluted shares lagged one month, and historical S&P 500 membership.
- Added a reduced feasibility runner with 2020–2022 training, 2023–2024 validation, and 2025–2026 OOS; Pop=100, Gen=10, two independent runs.
- Added synthetic tests and a sparse-checkout workflow. The first test run found an import mismatch; the MA-window constant is now defined locally in the proxy builder. Corrected CI and proxy runs are pending.
- The proxy is not a CRSP replication: the raw OHLCV panel starts in 2015, the universe is S&P 500 members only, shares are FMP weighted-average diluted shares, and Yahoo/FMP return/corporate-action/delisting treatment differs from CRSP.
- No proxy performance metrics are claimed until the corrected tests and workflow complete.

- `c9f59df` — corrected proxy train/validation/OOS slicing to use realized return-period end dates rather than formation dates. Training labels now end by Dec 2022, validation labels cover Jan 2023-Dec 2024, and OOS labels cover Jan 2025-Oct 2026; split guards reject label overlap into the next formation window.
- `f2e7d2b` — added repository-root path setup for the sparse-checkout proxy runner after its first execution could not import the `research` namespace.

- `46442494356` — corrected full focused CI suite passed **23 tests in 18.15s** (core GP, CRSP panel builder, and S&P 500 proxy panel builder). The next sparse-checkout run is queued to confirm the updated workflow itself.

## First S&P 500 proxy result — 2026-11-30

Workflow 46442632951 completed successfully. The builder produced 37,741 monthly security rows across 81 formation months, with 439–489 eligible S&P 500 names per month. Usable formations run 2020-01-31 to 2026-09-30. Split sizes: 15,848 training rows (labels through 2022-12-30), 11,275 validation rows (labels through 2024-12-31), and 10,618 OOS rows (labels through 2026-10-09). The split guards passed.

Reduced GP feasibility configuration: Pop=100, Gen=10, two runs, top-five ensemble, seed 42. Validation: 0.1484% mean monthly spread, 0.1301 annualized Sharpe, 0.8763% compounded spread-wealth CAGR, -16.61% max drawdown (24 months). OOS: 0.3098% mean monthly spread, 0.3738 annualized Sharpe, 3.3038% compounded spread-wealth CAGR, -9.76% max drawdown (22 months), ending spread-wealth multiple 1.0614.

These are gross, short-sample S&P 500 proxy figures—not CRSP replication results, not an investable fully funded portfolio CAGR, and not evidence of a robust edge. The OOS window is only 22 months, the universe is an S&P 500 subset, market equity uses lagged FMP diluted shares, and Yahoo/FMP corporate-action/delisting handling differs from CRSP. The result is modest and does not justify production promotion. A diagnostic run adding single-characteristic baselines is underway; do not tune against this OOS window.

- `46442826766` — sparse-checkout focused workflow also passed **23/23 tests**. This confirms the workflow can run from the minimal source/test subset, not just a full repository checkout.
- Baseline diagnostic runner update `1b6bfb0` adds simple size, reversal, momentum, and MA decile-spread comparisons; workflow 46443350089 is queued.


## 2023 AEA version and all-stock GP extension — 2026-11-30

- Retrieved the 58-page 2023 AEA conference PDF, which includes the Internet Appendix. This resolves the earlier missing-appendix blocker for the all-stock objective: https://www.aeaweb.org/conference/2024/program/paper/A7Fhha3r. The current July 2026 SSRN full PDF remains inaccessible; do not assume later revision details beyond the accessible 2023 source.
- Updated the main spread-GP sample endpoint from 2019-12 to 2021-12, matching the 2023 AEA version. Its OOS reference is mean 1.53%/month, volatility 4.38%, Sharpe 1.21, MDD 22.56% for 1991-2021. The 2020 conference version had the earlier 1991-2019 endpoint and different results.
- Implemented `research/sandbox/sandbox_strategy_liu_zhou_zhu_gp_allstock.py`: GP maps the same 15 features to signed stock weights, normalizes by sum(abs(raw weights)) to unit gross exposure, and maximizes Sharpe of monthly portfolio excess returns. Default Appendix A config Pop=200, Gen=10, five runs, top-five ensemble; weights/returns can be reported at 50% gross exposure. Added validation generation grid {10,20,40}.
- Added tests for gross-weight normalization, excess-return objective, no market-cap requirement, Appendix A grid, and chronology. The focused workflow is rerunning with the expanded suite.
- Added optional monthly RF input to the CRSP panel builder, producing next-month excess-return labels for all-stock GP. CRSP daily extract now requires SICCD and excludes SICCD 6798 REITs and missing SIC classifications, in addition to exchange/share-code and $5 filters.
- Added French FF3 monthly RF to the S&P 500 proxy panel and created an all-stock proxy runner/workflow. It uses the same short train/validation/OOS windows and reduced Pop=100/Gen=10/two-run config; results are pending.
- Appendix A also derives an implied expected-return score ER = Sigma_hat * w using trailing daily covariance over 3/6/12 months. That covariance-based score is not yet implemented; it remains a separate follow-up after the all-stock GP portfolio is tested.

## Spread-GP baseline comparison — 2026-11-30

The expanded proxy workflow 46443350089 completed successfully and added simple one-characteristic decile-spread diagnostics on the same validation/OOS windows. OOS size baseline: 10.18% compounded spread-wealth CAGR, 0.606 Sharpe, -12.59% drawdown. OOS momentum (12-2): 3.94% CAGR, 0.280 Sharpe, -31.44% drawdown. OOS GP ensemble: 3.30% CAGR, 0.374 Sharpe, -9.76% drawdown. Long-term reversal: 1.04% CAGR, 0.160 Sharpe, -26.34% drawdown. The GP had the smallest drawdown among these six simple comparisons but lagged the size baseline on both CAGR and Sharpe; it is not a compelling standalone proxy result. Do not retune against this 22-month OOS sample.

- `46444121942` — expanded focused suite passed **29 tests in 15.12s**, including the new all-stock GP objective, gross-weight normalization, excess-return requirements, and proxy RF alignment. A further CRSP SICCD/REIT and CRSP RF-label test was added afterward; its latest run is queued.

- The first all-stock proxy run completed model training but failed while serializing diagnostics: weights were indexed in sorted/reset order and were grouped against the OOS panel's non-contiguous original index, producing NaN net-exposure summaries. `4ad2e03` maps weights back to the caller's original row index/order; `4bf3069` adds a shuffled/non-contiguous-index regression test. Corrected all-stock proxy workflow is queued.

- `46444603919` — expanded focused suite passed **30 tests in 11.91s**, including CRSP SICCD/REIT filtering and optional French RF excess-return labels. The new shuffled-index weight-alignment test is added afterward and awaits its next focused run.

- Implemented Appendix A.2.2 covariance-implied expected return helper `ER = Sigma_hat @ w` in the all-stock module. It supports the paper's 3/6/12-month windows as 63/126/252 trading days, uses daily excess returns through each formation date, and has explicit pairwise-overlap/undefined-covariance conventions. Added tests for exact Sigma-times-weight output, future-data invariance, insufficient history, and lookback definitions. These tests are now in the next focused CI run.

- Added a daily excess-return loader for the proxy using current/removed Yahoo adjusted closes and French daily RF. The all-stock proxy runner now computes the Appendix A.2.2 ER=Sigma*w decile spreads for 63/126/252 trading-day covariance windows plus the identity-matrix baseline. The runner's new covariance integration workflow is pending.


## Zhou, Zhu & Qiang (2012) continuation — Table 2 verification gate, 2026-11-30

- Rechecked the primary paper PDF in the Library and the repository's existing Table 2 diagnostic. Table 2 uses dividend-inclusive **simple market returns**, while the MA signal is computed from ex-dividend prices; the signal at close t is paired with return t+1. Annualized arithmetic mean and sample volatility are reported in percentage points; skewness and ordinary (not excess) kurtosis are daily.
- Confirmed the existing `research/sandbox/diagnose_zhou2012_table2.py` implements those conventions and the paper's published targets for L=20/200/250. It is already wired into the current `.github/workflows/test-zhou-2012-gma.yml` proxy-backtest job and its CSV artifact; no duplicate diagnostic was created.
- Added a regression test that verifies buy/sell partitions cover exactly the same lagged-signal sample as the unconditional row, and that unconditional annualized mean/volatility are computed from that paired sample.
- Commit: `4238718ffc60326b9514a36971468c2389bef447`.
- Focused workflow run `46450268165` was created for the test commit. At the time of this log update, both focused tests and proxy-data rebuild were queued; no new pass or Table 2 proxy values are claimed yet.
- Next: inspect the workflow's actual Table 2 output against the 12 published moments. Use the buy/sell conditional moments to diagnose signal alignment and data-series splice/dividend effects. Do not relax the [0,1] allocation constraint: the primary paper confirms 0–100% stock allocation. If Table 2 differences remain material, isolate input vintage and daily RF/dividend alignment before changing the GMA optimizer.

### Zhou, Zhu & Qiang (2012) — Table 2 results and GARCH replacement recorded, 2026-11-30

- Workflow [46450268165](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46450268165) completed the proxy-data rebuild, paper-rule backtest, Table 2 diagnostic, and rolling-GARCH window sensitivity audit. The focused-test job on that historical commit had 29 passing tests and 2 failing Table 2 assertions; both failures were stale test expectations for the prior-close signal convention, not a strategy-code timing failure.
- Corrected the Table 2 regression expectations to align return at t with the signal from t-1, and strengthened the test to assert the sell-state mean as well as buy-state mean. Current test changes are committed on `main` at `d77208f2386f9b8874e75bb04ccfadb459c59454`. The rerun's green status has not yet been observed.
- Actual Table 2 proxy comparison is now recorded in [the GMA rule sheet](../../docs/research/zhou_zhu_qiang_2012_gma_rule_sheet.md). The 200-day buy/sell standard deviations closely match the paper (14.29% vs 14.27%; 24.12% vs 24.09%), but conditional means remain high (14.18% vs 12.27%; 2.48% vs 0.72%). The 20-day means are materially different; the 250-day skew/kurtosis also diverge. This points to historical series construction / dividend / risk-free alignment as the remaining replication issue.
- **Replacement noted:** the paper-style full-sample Table 1 path uses rolling GARCH(1,1) conditional variance in the general GMA moment equations, replacing the interim constant-variance shortcut. Constant volatility is retained only as a diagnostic/control. The separate causal/tradable path uses `volatility_method="garch11"` to forecast with strictly prior observations. The 1,260-session window and 21-session refit remain explicit implementation assumptions, not paper-specified values.
- The exact [0,1] state-allocation constraint remains source-supported; no optimizer relaxation or production promotion. Table 1 is still **not replicated** because the constrained GMA remains identical to pure MA at gamma=4 across the tested GARCH windows.
- Next remaining work: trace the proxy's early Dow/S&P splice, reconstructed daily dividends, daily RF alignment, and exact sample start against the paper; then rerun the focused workflow on the corrected tests.

### Zhou, Zhu & Qiang (2012) — historical data-source investigation, 2026-11-30

- Completed the source audit in [`docs/research/zhou_zhu_qiang_2012_data_source_audit_2026-11-30.md`](../../docs/research/zhou_zhu_qiang_2012_data_source_audit_2026-11-30.md).
- Confirmed the public Schwert series is a Dow-to-S&P-Composite splice (1928-01-04) and the Shiller dividend series is monthly/interpolated; neither provides the paper's exact S&P 500 daily total-return series.
- Extended the market-return panel to January 1926 while leaving daily RF unavailable until the French factor series begins 1926-07-01. The Table 2 unconditional row now uses the full market-return sample; MA signals restart cleanly at the Dow/S&P source boundary.
- Added a separately labelled broad-CRSP French market total-return comparison. It is diagnostic only, not a substitute for S&P 500.
- Rebuilt panel: 22,590 rows, 1926-01-02 to 2011-03-31; 601 Dow-segment observations, 21,989 S&P-segment observations, no missing price/market total-return observations, 149 RF observations missing before 1926-07-01.
- Table 2: 200-day conditional standard deviations closely match the paper, but conditional means and especially the 20-day moments remain materially different. The gross log-return unconditional mean/volatility are 8.756%/18.221% versus paper 8.33%/18.19%; higher moments remain different.
- Table 1: 200-day gamma=4 GMA still clips to pure MA across GARCH windows 756/1,260/1,890 (unconstrained xi_fix about -0.15 and xi_mv about 1.24). Reconstructed 200-day pure-MA mean/volatility/Sharpe/MaxDD are 10.44%/11.47%/0.626/-42.02%, close but not exact versus 10.16%/11.58%/0.70/-40.85% in the paper. The 20-day result remains a much larger mismatch.
- Corrected focused tests passed on workflow [46566066516](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46566066516); data rebuild also passed. The repeated proxy-backtest/GARCH job on that run was still in progress at this log update. A previous full proxy-backtest and GARCH sensitivity run succeeded on [46565746211](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46565746211).
- Next blocker is the exact daily CRSP S&P 500 universe total-return and ex-dividend price series, plus a documented Jan–Jun 1926 daily T-bill RF series. Keep the reconstruction in research/sandbox until those inputs are reconciled; no production promotion.


### Zhou, Zhu & Qiang (2012) — research closeout, 2026-11-30

- **Disposition: research implementation complete; proxy replication only; not production-promoted.** No further data acquisition is planned for this pass because licensed CRSP S&P 500 daily price/total-return data and a documented January–June 1926 daily RF series are not available to the project.
- The corrected implementation, historical proxy builder, source audit, rule sheet, and regression tests are committed on `main`. No separate branch or PR is required for this research-only closeout.
- Final workflow run [46566066516](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46566066516) completed successfully: focused tests, proxy-data rebuild, and proxy backtest all **passed**.
- The source audit records the remaining replication gap: the public historical series is a Dow/S&P Composite splice with reconstructed dividends, not the paper's exact daily S&P 500 series. The 20-day conditional Table 2 moments and constrained GMA Table 1 results remain materially different.
- Do not describe the result as an exact paper replication, do not promote it to the production strategy library, and do not tune against the proxy discrepancies. Reopen only if an authoritative historical input or new primary-source clarification becomes available.
