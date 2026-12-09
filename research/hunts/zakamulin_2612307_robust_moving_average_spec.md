# Zakamulin (2015) — Market Timing with a Robust Moving Average

**Paper:** Valeriy Zakamulin, “Market Timing with a Robust Moving Average,” SSRN 2612307 (May 2015; revised June 2015). The detailed derivation also appears in “Anatomy of Market Timing with Moving Averages,” SSRN 2585056.

## Paper rule

The paper rewrites common moving-average indicators as weighted averages of monthly price changes. It searches three weight shapes: convex EMA, concave EMA, and hump-shaped double-crossover. For each shape it tests 100 decay values, lambda 0.00–0.99, and windows k=4,...,18.

Robustness selection is performed by:
- 30 overlapping 10-year historical blocks, with 5-year overlap;
- 15 window lengths, k=4,...,18;
- Sharpe-ratio ranks for all 300 candidate weighting schemes within each block/window pair;
- median rank across 450 observations.

The winning rule is the convex EMA of price changes with lambda=0.87. The paper reports that it has the highest median and mean Sharpe across windows (median 0.53, mean 0.53), and its performance is robust to alternative block segmentation, Sortino ranking, and one-way transaction costs from 0% to 0.5%. The paper's sample is January 1860–December 2014, with 1857–2014 source data.

## Implemented trading rule

Module: `research/sandbox/zakamulin_robust_moving_average.py`

For k=4,...,18, compute the convex EMA indicator at each month-end:

`I_t(k) = sum(j=0..k-1, lambda^j * (P_(t-j)-P_(t-j-1))) / sum(j=0..k-1, lambda^j)`

with lambda=0.87. Invest in the market for the next month when I_t(k)>0; otherwise hold cash/risk-free. This is the paper's ΔEMA(k) rule. The strategy uses the current month-end price change and does not shift the indicator before forming the decision; the framework applies exactly one execution lag through AlgoResult.

Comparators:
- 12-month equal-weight price-change momentum;
- 12-month price-minus-SMA rule (linear price-change weights);
- buy-and-hold.

## Data and replication caveats

- Signal uses Shiller monthly S&P Composite price index P, not total-return prices, consistent with the paper's use of unadjusted prices in signal construction.
- Portfolio returns use a Shiller-derived total-return proxy: (P_t + D_t/12)/P_(t-1)-1, with D treated as annualized dividends. This differs from the paper's stitched Schwert/Goyal total-return series.
- Cash uses `historical_us_rf_monthly.parquet`, built by `data/pull_historical_us_rf.py`: pre-1920 New York commercial-paper rates converted with the paper-specific regression (-0.00039 + 0.9156 × CP yield, with yields in decimal units), 1920–1933 NBER short-term Treasury rates, and 1934 onward FRED TB3MS. This follows the short-term Treasury-bill source structure specified in the paper. Shiller's `Rate` field is a long-term rate and is no longer used as cash.
- Shiller data are monthly and begin later than the paper's January 1857 data. The historical short-term bill builder now begins in January 1857, but the equity input remains the Shiller proxy rather than the paper's Schwert 1857–1925 / Goyal 1926–2014 splice. Thus the bill-history gate is corrected, while the full 1857–2014 equity replication and first three 10-year blocks remain unavailable.
- The paper's robustness selection used the full 1860–2014 sample. This implementation uses the published winning lambda=0.87 as a fixed literature parameter; it does not reselect lambda on the local sample.
- The runner now computes 0%, 0.10%, 0.25%, and 0.50% one-way turnover-cost sensitivities, aligned to the following month's execution. This is a transparent cost grid within the paper's 0–0.5% range; empirical outputs await the dedicated workflow.
- This is a paper-based implementation with public-data proxies, not a completed empirical replication. Do not promote or infer live profitability until results, data parity, and cost sensitivity are reviewed.

## Tests

Focused tests cover:
- exact convex EMA weights and rolling window;
- equal/linear comparator construction;
- future-perturbation causality;
- decision-date weights and the framework's single next-month execution lag.

Tests have been added but not executed locally in this environment. CI is currently not relied upon due suspected billing/queue constraints.


## Source-parity correction — 2026-11-29

The accessible 21-page source PDF explicitly states that the cash return is a **Treasury-bill rate**: January 1920–December 2014 from Goyal, and January 1857–December 1919 estimated from New York commercial-paper rates using Welch and Goyal (2008). It does not specify the Shiller long-term interest-rate field as the cash return. The source also specifies strategy return as the prior-month signal applied to the current month's market total return or risk-free return.

The implementation previously used Shiller `Rate / 1200`, which is a long-term rate, not the paper's short-term bill return. Corrected on main:
- Load the existing `historical_us_rf_monthly.parquet` cache through `ensure_cache`.
- Align the `risk_free_return` column to Shiller month ends; fail closed if any month in the evaluated sample is missing.
- Restrict the sample to January 1875–December 2014, the overlap of the current Shiller equity proxy and the historical short-term bill cache.
- Add one-way cost sensitivities at 0%, 0.10%, 0.25%, and 0.50%, charging a signal flip in the following return month.
- Add a dedicated focused-test and backtest workflow. No performance claim until its artifact is reviewed.

Primary-source evidence: Section 3 identifies the Treasury-bill series and the pre-1920 commercial-paper reconstruction; Section 4 defines the return using the signal generated at the end of t−1 and the risk-free return for month t. See the [paper PDF](https://www.smallake.kr/wp-content/uploads/2016/04/SSRN-id2612307.pdf).


## Full paper selection procedure — implemented 2026-11-29

The original paper does not simply assume lambda=0.87: it selects among 300 weighting shapes (three families × 100 decay values) by ranking Sharpe ratios separately within each of 30 ten-year blocks and each of 15 windows, then taking the median of the 450 ranks for each shape. The primary-source description gives the blocks as Jan 1860–Dec 1869, Jan 1865–Dec 1874, ..., Jan 2005–Dec 2014, with five-year overlap.

Ranks follow the paper's Table 3 convention: **rank 1 is best and rank 300 is worst**, so the best median numeric rank is the lowest. The prose occasionally calls this the “highest” median performance rank, but the explicit rank definition and Table 3 values make the numeric ordering unambiguous (the robust CV-EMA .87 has median 110 versus MOM 117.5, P-SMA 111.5, and DCM 144 in Table 3). The repository sorts ascending by median numeric rank. Within a block/window, exact Sharpe ties are assigned stable ordinal ranks using candidate enumeration order (CV-EMA, CC-EMA, hump-EMA; lambda ascending), so every block/window has all integer ranks 1 through 300 exactly once. The paper does not specify a tie-break convention. Exact Sharpe ties use stable candidate order; a zero-excess/zero-volatility degenerate all-cash candidate is retained and assigned the worst Sharpe rank rather than omitted, preserving the required 300 candidates in every block/window.

The repository now implements the three indicator families in `paper_weighting_scheme`:
- CV-EMA / ΔEMA: lag weights proportional to lambda^(i−1), corresponding to Eq. (38).
- CC-EMA / P-REMA: lag weights proportional to the cumulative reverse-EMA price weights, corresponding to Eq. (23) and the concave exponential family.
- Hump-EMA / DCM: the price-change representation of EMA(s)−EMA(k), corresponding to Eq. (42), with s=floor(k/4), the integer interpretation of the paper's s=k/4 convention.

The runner `research/sandbox/run_zakamulin_2612307_robust_selection.py` produces detailed block ranks and median-rank summary CSVs. Because the current Shiller public price proxy begins after the paper's 1860 first block, the local run is restricted to the 27 complete ten-year blocks beginning 1875, 1880, ..., 2005. It loads pre-1875 price observations from the cached Shiller file for indicator warm-up before the first 1875 return month. This is a transparent public-proxy selection audit, not a full 30-block paper replication. The current historical bill proxy also begins in 1875, while the original paper's stitched Schwert/Goyal market return and Treasury-bill series begin in 1857.

The 300-shape runner is part of `.github/workflows/zakamulin-2612307.yml` and uploads both rank files. The 2026-11-29 full-selection run completed successfully; its results are recorded below. The run demonstrates a complete **27-block public-proxy audit**, not the paper's full 30-block data replication.


## 2026-11-29 full 300-candidate selection audit — completed, paper parity not achieved

- Focused workflow [46313818398](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46313818398) completed successfully. Its job ran **12 focused tests (12 passed in 11.57s)**, the historical Shiller/RF data path, the cost-aware backtest, and the 300-shape selection runner; it uploaded artifacts `zakamulin-2612307-300-shape-selection` and `zakamulin-2612307-robust-ma-results`.
- The selection runner evaluated **300 candidates**, **15 windows** (k=4,…,18), and **27 complete 10-year blocks** (1875–2014, five-year overlap), giving **405 block/window rank observations per candidate**. The paper's design uses 30 blocks, including 1860, 1865 and 1870, and therefore 450 observations per candidate.
- Local top candidates are convex EMA lambda 0.12 (median numeric rank 51; mean rank 91.106), 0.13 (52), 0.14 (53), 0.15 (54) and 0.16 (56). The paper-selected CV-EMA lambda 0.87 has local median rank **123**; 0.88 ranks 130, 0.89 ranks 131 and 0.90 ranks 148. Thus the run does **not** recover the paper's selected shapes.
- The historical cash panel is now built from pre-1920 New York commercial-paper rates converted with the Welch–Goyal relation, 1920–1933 NBER short-term Treasury rates, and post-1934 FRED TB3MS. The runner computes the 0%, 0.10%, 0.25% and 0.50% one-way cost grid aligned to next-month execution. No cost-grid metrics are quoted here because the artifact tables were not independently parsed in this run.
- The public equity-return proxy remains Shiller-derived and starts in January 1875, versus the paper's January 1860 market sample / 1857 source data and stitched Schwert/Goyal return series. The bill proxy also begins in January 1875. This explains the missing first three paper blocks and remains a material source mismatch.
- **Status:** historical short-rate construction, next-month cost grid and the full 300-candidate proxy selection audit are implemented and workflow-tested. The paper's selected lambda is not recovered; this is not a full source replication and must remain research-only.
- **Exact next action:** audit the original paper's Schwert/Goyal market-return and Treasury-bill source construction and the three candidate-weight formulas against the source equations; obtain a verified 1857–2014 source panel, restore the 1860/1865/1870 blocks, and rerun the complete 450-observation-per-candidate ranking. Do not tune candidate definitions to force lambda 0.87 to win.


## 2026-12-09 — Treasury-bill source correction

- Re-read the primary SSRN 2612307 data section (pp. 7–8): the study's market sample is January 1857–December 2014; the bill series is Treasury bills from Goyal for January 1920–December 2014 and a New York commercial-paper regression for January 1857–December 1919.
- The related full-text derivation of the same historical-data construction reports the 1920–1971 regression coefficients: alpha = -0.00039, beta = 0.9156, R-squared = 0.957. The existing shared builder incorrectly used a different generic Welch–Goyal equation (-0.004 + 0.886 × CP) and hard-coded its output start at January 1875.
- Corrected data/pull_historical_us_rf.py to use the reported coefficients, include 1857-01 through 1919-12, and preserve the NBER 1920–1933 / FRED TB3MS 1934+ segments. Added a synthetic regression test for the coefficient conversion, month coverage, segment transitions and completeness. No external data were imputed and no performance result is claimed until the focused workflow rebuilds the cache.
- Primary sources: SSRN 2612307, Section 3, https://www.smallake.kr/wp-content/uploads/2016/04/SSRN-id2612307.pdf; Schwert historical monthly return archive, https://www.billschwert.com/mstock.htm; related detailed historical data equation, https://smallake.kr/wp-content/uploads/2016/04/SSRN-id2585056.pdf.
- Remaining paper parity gate: obtain/validate the licensed Schwert monthly return input (January 1857–December 1925) and splice it to the Goyal/Shiller 1926–2014 segment using the paper's exact capital-gain and total-return definitions. Schwert's site explicitly says STKDATM.ZIP should not be passed to others or used commercially without permission; do not commit or publish the raw archive or derived restricted panel. Keep the public proxy and its 27-block results separate from any licensed-data replication.


## 2026-12-09 — corrected bill history, cost grid and refreshed 300-shape audit

- Dedicated workflow [48374557828](https://github.com/maulinb/taa-strategy-library-public/actions/runs/48374557828), run against code commit dd92810dc311d9031f2525586411631ee300aebe, completed successfully. The focused suite passed **13/13 tests in 8.73 seconds**, including the new paper-regression / 1857-coverage test. The workflow rebuilt the cache from live FRED sources: 1,968 monthly rows, January 1857–December 2020; source counts are 756 pre-1920 CP-regression months, 168 NBER Treasury months (1920–1933), and 1,044 FRED TB3MS months (1934–2020).
- The strategy backtest and all four one-way cost points (0%, 0.10%, 0.25%, 0.50%) completed for each of the 15 windows k=4,…,18 on the public Shiller equity proxy, January 1875–December 2014. Across the 15 windows, CAGR ranged from 10.28% to 11.22% at zero cost and 9.60% to 10.52% at 0.50% one-way cost. Annualized excess Sharpe ranged from 0.690 to 0.797 at zero cost and 0.604 to 0.722 at 0.50%. Maximum drawdowns ranged from -36.72% to -50.55% at zero cost and -37.59% to -52.03% at 0.50%. These are proxy backtest metrics, not paper-table matches.
- The refreshed 300-candidate audit completed: 300 shapes × 15 windows × 27 complete ten-year blocks = 121,500 block/window/candidate rank cells; each candidate has 405 rank observations. The top median numeric rank is CV-EMA lambda 0.12 (median 53, mean 90.980); the paper-selected CV-EMA lambda 0.87 has median rank 123 and mean rank 123.277. Thus the corrected bill series changes the local winner ranking slightly (previously recorded median 51 for lambda 0.12) but still does not recover the paper-selected lambda 0.87. The paper's 30 blocks / 450 ranks per candidate remain unreproduced because the Shiller proxy starts in 1871 and cannot supply complete 1860, 1865 or 1870 blocks.
- Artifacts from run 48374557828: 300-shape rank detail + median summary (artifact ID 16317839221); 15-window cost/performance metrics (artifact ID 16321035031). The summary CSV was independently downloaded and checked: 300 candidates; CV-EMA 0.87 exactly median rank 123, mean rank 123.276543, 405 observations.
- Workflow 48374390808 initially failed 1 of 13 tests because the newly added test expected the corrected source label before the label edit had reached that workflow's commit. Corrected the label in commit dd92810; run 48374557828 passed all 13 tests. Strict changed-file Ruff initially found one formatting-only issue in the pre-existing final print statement; fixed in commit 4c8f50c13177ff4c94ccc9527d07fc4e44704fec. Latest strict Ruff run [48374712441](https://github.com/maulinb/taa-strategy-library-public/actions/runs/48374712441) passed lint and format checks. The full Ruff report and repository-wide scanner were cancelled by workflow supersession; no result is claimed for those.
- Current mainline documentation is updated after the code commits. The RF source correction is now workflow-tested; the remaining blocker is the market input, not the Treasury-bill builder. The full Schwert/Goyal splice is still absent. Obtain an authorized local Schwert STKDATM.ZIP and Goyal 1926–2014 data source; do not commit, upload, or redistribute Schwert's restricted raw data or derived panel. Only then can the first three 10-year blocks and the full 450-rank audit be restored.


## 2026-12-09 late update — Schwert parser extended; cross-workflow validation pending

- Extended data/pull_schwert_monthly.py from the prior 1875-01–1925-12 slice (612 rows) to the paper's 1857-01–1925-12 slice (828 rows). The source archive itself covers 1802-01–1925-12; the builder keeps the paper's sample window and stores only the local git-ignored cache. No raw or derived Schwert data were downloaded, committed or uploaded in this run.
- Updated tests/test_schwert_historical_data.py: synthetic archive now covers 1857–1925; the shared RF fixture now covers 1857–2020 and asserts the paper regression coefficients and source label. Commits: parser 405e57c32ce5b2a431d1afa15ec9bdf9e1a214b8; test fixture ddaccc6129da79c4d2a75a51ff9c398b804834a1; parser sample constants a2be5e2b7df75bdc3ef4fbf23835847e324bc59a; RF coverage constants 5d0f9f4391e2e818a5e39bee0277a96798b82ac6.
- The 4217513 workflow [48376569685](https://github.com/maulinb/taa-strategy-library-public/actions/runs/48376569685) failed because its run used the old test fixture (1875 start / old Welch–Goyal coefficients): 2 failed, 25 passed. The code had already been corrected; the fixture was then updated on main. This run does not validate the post-fix tests.
- Updated .github/workflows/zakamulin-2612307.yml to compile the Schwert parser and run both 2612307 and Schwert historical-data tests; updated .github/workflows/zakamulin-4217513.yml to run the 2612307 RF regression tests as well. Workflow commits: cf6a30f7e24d672cebf7147cb961f83c501ccf7c and 5e828fb32a13f2d2748583f60161c9fd4e4f28fa.
- No fresh Actions run IDs were returned for the latest parser/test/workflow commits at the time of this update. Therefore the 1857 Schwert parser extension and revised shared fixture remain **validation pending**. The earlier 2612307 workflow 48374557828 validated the RF builder, 13/13 tests, cost grid and 300-candidate proxy audit, but preceded this parser extension.
- Next precise action: run the 2612307 and 4217513 workflow_dispatch jobs on the latest main SHA; confirm the 828-row parser fixture and 1,968-row RF fixture pass. Then, only with authorized local Schwert data and verified Goyal 1926–2014 inputs, add the source splice to the strategy loader and rerun the 30-block selection. Keep all Schwert source and derived data local-only.
