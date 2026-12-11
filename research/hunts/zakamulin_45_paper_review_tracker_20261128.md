# Zakamulin 45-PDF Review Tracker

Review started: 2026-11-28  
Source author page: https://papers.ssrn.com/sol3/cf_dev/AbsByAuth.cfm?per_id=356177  
PDF folder: [docs/literature/zakamulin](../../docs/literature/zakamulin)

## Review protocol

For each uploaded SSRN ID, record: verified title, author list, date/version, research question, exact investable rule, data/universe, rebalance/execution timing, costs, reported benchmarks, out-of-sample design, reproducibility, and overlap with the existing library.

A paper is **not** considered implementation-ready from its abstract alone. The SSRN PDF landing pages for some papers return HTTP 403 in this environment; where full text cannot be extracted from the committed PDF, the row remains explicitly marked *full text not yet audited*. Do not infer formulas or claim a replication from an abstract or secondary summary.

Candidate code stays in `research/sandbox/`. Do not modify the production registry or `data/paper_algorithm_map.csv` until a paper has passed full-text review and the implementation has tests.

## Latest implementation and validation status (2026-11-30)\n\nThe current evidence for SSRN 6792618, 6376479, 6910478, 7318318, 4282126, and 5618712 is recorded in [Zakamulin remaining-paper validation status](zakamulin_remaining_papers_validation_20261130.md). SSRN 5527080 now has a reproducible 18-dataset U.S. OOS implementation; its T=120 median MV/1N Sharpe ratios reproduce 0.733/0.322 and MV wins 17/18, with remaining row-level/bootstrap and short-window gaps tracked in [its replication spec](zakamulin_5527080_mv_vs_1n_spec.md). SSRN 3997837 is full-text audited and its paper-specific ESMSM/ACF/AC1 theoretical replication passed workflow [46556583704](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46556583704); the historical FAST-MCD empirical calibration remains open. It is not a standalone investable strategy.\n\n## First-pass shortlist

| Priority | SSRN | Verified title | Initial assessment | Existing overlap / next action |
|---:|---:|---|---|---|
| 1 | [6792618](https://ssrn.com/abstract=6792618) | Industry Rotation Using Market-State Similarity | High novelty potential; non-parametric historical analogue selection using a 3-variable price-based market state. | Compare with `strategy_industrytrend.py`, `strategy_industry_trends.py`, and `research/sandbox/sandbox_strategy_industrytrend.py`. Not the same as per-industry trend following. Full-text rule extraction is a blocker before coding. |
| 2 | [6376479](https://ssrn.com/abstract=6376479) | Rethinking Trend Following: Optimal Regime-Dependent Allocation | High priority; regime-conditional exposures derived from Sharpe maximization rather than imposed fixed exposures. | Compare with `strategy_regimeswitch.py`, `strategy_optregime.py`, and existing trend/volatility allocation strategies. Need exact regime definition, estimation windows, constraints, and OOS protocol. |
| 3 | [7318318](https://ssrn.com/abstract=7318318) | Rethinking Time-Series Momentum in Equity Portfolios: Common Signals, Long-Only Positioning, and No Need for Volatility Timing | High priority; common market-level momentum vs portfolio-specific signals and long-only vs long-short positioning. | Compare with `strategy_volweightedmom.py`, `strategy_fko_voltime.py`, `strategy_volmanaged.py`, and momentum strategies. Likely suitable for a controlled signal/positioning horse race. |
| 4 | [6910478](https://ssrn.com/abstract=6910478) | Does Momentum Time Risk Rather Than Returns? | High priority; tests whether momentum's primary role is forecasting volatility rather than excess returns. | Compare with volatility-managed and trend/volatility strategies. Can potentially be tested as a clean SPY/market exposure-sizing experiment after exact formulas are extracted. |
| 5 | [7116239](https://ssrn.com/abstract=7116239) | Beyond Current News: A Momentum-Augmented Model of Future Volatility | Full text reviewed; forecast engine implements BRV/D-BRV/MARV/D-MARV, 21 French return series, recursive 240-observation OOS estimation, and HAC(12) in-sample inference. Focused no-lookahead tests pass; full French-data replication is pending. | Keep as a forecast module, not a paper-prescribed portfolio rule. Compare later as a separate volatility-sizing input to `strategy_volmanaged.py`, `strategy_targetvol.py`, and `strategy_fko_voltime.py`. See [full specification](zakamulin_7116239_momentum_augmented_volatility_spec.md). |
| 6 | [4282126](https://ssrn.com/abstract=4282126) | Optimal Trend-Following With Transaction Costs | High practical relevance; explicit transaction-cost-aware trend rule. | Compare with existing SMA/EMA/TSMOM and cost-aware strategies. Need exact optimization and calibration details. |
| 7 | [4217513](https://ssrn.com/abstract=4217513) | Optimal Trend Following Rules in Two-State Regime-Switching Models | High theoretical relevance; optimal EMA / MACD-like rules under Markov and semi-Markov regimes. | Compare with existing moving-average, MACD, and regime models. Check whether this is distinct from the 2022 shorter paper/version. |
| 8 | [3997837](https://ssrn.com/abstract=3997837) | A Regime-Switching Model of Stock Returns with Momentum and Mean Reversion | Medium-high; regime/duration-dependent momentum and mean reversion. | Compare with `strategy_regimeswitch.py`, `strategy_regimes.py`, `strategy_regimev2.py`, and existing mean-reversion strategies. |
| 9 | [5602050](https://ssrn.com/abstract=5602050) | Expected Utility Loss in Mean-Variance Portfolios with Transaction Costs | Medium; may inform turnover-aware portfolio optimization rather than standalone timing. | Compare with `strategy_maxsharpe.py` and other optimizer/transaction-cost work. |
| 10 | [531362](https://ssrn.com/abstract=531362) | A Unified Approach to Portfolio Optimization with Linear Transaction Costs | Methodology / optimizer candidate; continuous-time utility maximization with piecewise-linear trading costs. | Likely not a plug-in TAA signal. Consider only if a concrete tractable discrete-time allocation rule can be extracted. |
| 11 | ID not yet matched | Mean-Variance Strikes Back: Reassessing the Superiority of 1/N Diversification | Medium; portfolio construction and estimation-risk comparison. | Compare with equal-weight and max-Sharpe baselines; likely research/evaluation method, not a standalone timing strategy. |
| 12 | ID not yet matched | The Fragility of Optimization: How Estimation Risk Undermines Active Investing with Autoregressive Forecasts | Medium; important robustness test for forecast-driven allocation. | Compare with existing optimizer/regime strategies; determine whether a reproducible allocation rule is disclosed. |
| 13 | ID not yet matched | Entropy-Regularized Portfolio Selection via Softmax Sharpe Allocation | Medium-high; potentially implementable robust allocation rule. | Compare with `strategy_maxsharpe.py` and other portfolio optimizers; extract exact objective, temperature/regularization, constraints, and estimation windows. |

## Initial overlap inventory

The repository already contains:
- Industry trend systems: `strategy_industrytrend.py`, `strategy_industry_trends.py`, `research/sandbox/sandbox_strategy_industrytrend.py`.
- Volatility-managed / volatility-targeting systems: `strategy_volmanaged.py`, `strategy_volmanaged_multifactor.py`, `strategy_volweightedmom.py`, `strategy_targetvol.py`, `strategy_trendvoltarget.py`, `strategy_fko_voltime.py`, `strategy_rangevoltiming.py`, and related variants.
- Regime systems: `strategy_regimes.py`, `strategy_regimeswitch.py`, `strategy_regimev2.py`, `strategy_kmeansregime.py`, `strategy_corrregime.py`, `strategy_macroregime_taa.py`, `strategy_brodt_regime.py`, plus sandbox regime candidates.

This inventory is a first-pass filename/code-doc scan, not a full equivalence audit. Each candidate must be compared at the level of signal, estimation, allocation, and execution rules.

## Complete uploaded SSRN-ID inventory

**Important correction:** the titles of the 2025–2026 portfolio-construction papers are visible on the author page, but their SSRN IDs have not yet been matched reliably to the remaining uploaded filenames. They are therefore listed as candidates above without attaching guessed IDs. Likewise, an SSRN ID is not marked title-verified until its own record is matched.

All 45 unique PDF files are present in `docs/literature/zakamulin/`. The following IDs are tracked; title/author verification is still required unless noted above.

| SSRN ID | Title / metadata status | Review status |
|---:|---|---|
| 3997837 | A Regime-Switching Model of Stock Returns with Momentum and Mean Reversion | Abstract/title verified; full text pending |
| 4217513 | Optimal Trend Following Rules in Two-State Regime-Switching Models | Abstract/title verified; full text pending |
| 4282126 | Optimal Trend-Following With Transaction Costs | Abstract/title verified; full text pending |
| 6376479 | Rethinking Trend Following: Optimal Regime-Dependent Allocation | Abstract/title verified; full text pending |
| 6792618 | Industry Rotation Using Market-State Similarity | Abstract/title verified; full text pending |
| 6910478 | Does Momentum Time Risk Rather Than Returns? | Abstract/title verified; full text pending |
| 7116239 | Beyond Current News: A Momentum-Augmented Model of Future Volatility | Abstract/title verified; full text pending |
| 7318318 | Rethinking Time-Series Momentum in Equity Portfolios: Common Signals, Long-Only Positioning, and No Need for Volatility Timing | Abstract/title verified; full text pending |
| 531362 | A Unified Approach to Portfolio Optimization with Linear Transaction Costs | Abstract/title verified; full text pending |
| 5602050 | Expected Utility Loss in Mean-Variance Portfolios with Transaction Costs | Abstract/title verified; full text pending |
| 471701 | Metadata not yet verified | Pending |
| 473681 | Metadata not yet verified | Pending |
| 839106 | Metadata not yet verified | Pending |
| 860205 | Metadata not yet verified | Pending |
| 889563 | Metadata not yet verified | Pending |
| 938933 | Metadata not yet verified | Pending |
| 1114771 | Metadata not yet verified | Pending |
| 1138632 | Metadata not yet verified | Pending |
| 1403246 | Metadata not yet verified | Pending |
| 1479495 | Metadata not yet verified | Pending |
| 1531094 | Metadata not yet verified | Pending |
| 1806447 | Metadata not yet verified | Pending |
| 1951931 | Metadata not yet verified | Pending |
| 2080404 | Metadata not yet verified | Pending |
| 2209048 | Metadata not yet verified | Pending |
| 2773134 | Metadata not yet verified | Pending |
| 2786291 | Metadata not yet verified | Pending |
| 2847059 | Metadata not yet verified | Pending |
| 2854180 | Metadata not yet verified | Pending |
| 3126321 | Metadata not yet verified | Pending |
| 3237746 | Metadata not yet verified | Pending |
| 3350362 | Metadata not yet verified | Pending |
| 3370828 | Metadata not yet verified | Pending |
| 3585714 | Metadata not yet verified | Pending |
| 3601611 | Metadata not yet verified | Pending |
| 3678004 | Metadata not yet verified | Pending |
| 4092437 | Metadata not yet verified | Pending |
| 4418018 | Metadata not yet verified | Pending |
| 4471421 | Metadata not yet verified | Pending |
| 5519958 | Metadata not yet verified | Pending |
| 5527080 | Metadata not yet verified | Pending |
| 5539560 | Metadata not yet verified | Pending |
| 5618712 | Metadata not yet verified | Pending |
| 6125726 | Metadata not yet verified | Pending |
| 6513421 | Metadata not yet verified | Pending |

## First-pass decision

A sandbox prototype now exists, but it must not be treated as a paper replication or promoted to the production registry. The current SSRN abstract explicitly describes a three-variable market-state vector (current excess return, 12-month momentum, and change in momentum), while the June 2026 CXO technical summary and an independent strategy summary describe a one-variable standardized market-excess-return implementation. The current 34-page PDF must resolve this discrepancy and specify the distance metric, standardization, neighbour selection, forward-return horizon, portfolio weights, and costs.

After full-text extraction and validation of the current prototype, the next implementation candidate should be selected from:
1. Industry Rotation Using Market-State Similarity;
2. Rethinking Trend Following: Optimal Regime-Dependent Allocation;
3. Rethinking Time-Series Momentum in Equity Portfolios;
4. Does Momentum Time Risk Rather Than Returns?

These are separate hypotheses and should not be collapsed into one blended strategy.

A detailed second-candidate specification is now recorded in `research/hunts/zakamulin_regime_optimal_allocation_spec.md`. Accessible sources establish the Sharpe-optimal regime exposure concept, 2-state / 4-state variants, and expanding-window training cutoffs, but the exact exposure equation and regime detector still require the paper PDF. No code has been started for this candidate.


## Implementation progress (2026-11-28)

- Started `research/sandbox/sandbox_strategy_zak_state_similarity.py` for SSRN 6792618.
- Added pure functions for monthly compounding, three-variable state construction, trailing 120-month standardization, analogue selection over the trailing 480-month window with the latest 36 months excluded, next-month industry-return forecasts, and an explicitly provisional equal-weight long/short portfolio.
- Added `tests/test_zak_state_similarity.py` for future-data perturbation, rolling-window causality, portfolio exposure, and registry construction.
- **Data-input correction (2026-11-28):** the equal-weighted-industry market proxy has been removed. The French daily factor builder now also writes `french_mkt_rf_daily.parquet` containing the actual Ken French `Mkt-RF` factor; `ensure_cache.py` registers it and the prototype compounds it directly to monthly frequency. The existing RF cache remains unchanged.
- **Still not paper-faithful:** three-variable state scaling, Euclidean distance, neighbour selection details, 1-month forward industry-return aggregation, and 50/50 gross long/short sizing remain provisional until verified against the current full text. No transaction costs are included. Warm-up dates without usable forecasts now remain NaN rather than zero-filled.
- Added tests for actual last-trading-day monthly labels, unavailable warm-up rows, and use of the inherited `Algo.run()` delegation through `run_daily_direct`. The strategy does not override the base `run()` method. Tests have **not** been executed in this session.
- No tests have been executed in a local Python environment in this session. The code, cache-builder update, and tests are committed to the research branch only; no production strategy registry or paper map changes were made.


## Cross-branch audit update (2026-11-28)

A separate audit records that SSRN 6792618 and 6376479 already have production-path reconstructions in the repository. It identifies the one-variable vs three-variable 6792618 discrepancy, execution-lag/accounting mismatches in both existing strategies, and the next distinct candidate (SSRN 7318318). See [Zakamulin existing-implementation audit](zakamulin_existing_implementation_audit_20261128.md). These existing implementations remain labeled reconstructions; no claim of paper-faithful replication is made.


## Cross-branch audit and next candidate (2026-11-28)

- Existing main-path implementations for SSRN 6792618 and SSRN 6376479 were found and compared with their specs/tests. Both are labeled reconstructions, not verified replications. Their specs already flag monthly execution-lag/accounting mismatches; 6792618 additionally has a one-variable-vs-three-variable specification discrepancy and an 89-vs-96 neighbour-count discrepancy. Details: [existing-implementation audit](zakamulin_existing_implementation_audit_20261128.md).
- The 6792618 sandbox three-variable prototype is retained only as a research comparator. Do not duplicate or promote it until the full paper resolves the market-state definition.
- SSRN 7318318 is now the next distinct candidate. A detailed extraction/implementation specification is recorded in [the common-signal TSMOM spec](zakamulin_7318318_common_signal_tsmom_spec.md). It is specification-only; no formulas have been invented and no code has been started.
- Current research branch HEAD after these documentation commits: `12c95f0eb69615df4462625e2696ebdc9d328928`.

- SSRN 6910478 now also has a focused extraction specification: [Momentum as volatility / risk timing](zakamulin_6910478_momentum_risk_timing_spec.md). It remains specification-only pending full-text formula extraction.


## Full-text retrieval breakthrough and implementation progress (2026-11-28)

- All 45 repository PDFs were extracted successfully using GitHub Actions + PyMuPDF. Artifact workflow: `Extract Zakamulin research PDFs`, run 46179981599; artifact `zakamulin-pdf-text`. The workflow was corrected to emit normal line breaks and is now configured to run targeted unit tests on future sandbox commits.
- Four full papers have been reviewed: SSRN 6792618, 6376479, 6910478, and 7318318. The verified formulas and implementation corrections are recorded in [the four-paper full-text audit](zakamulin_four_papers_fulltext_audit_20261128.md).
- Critical corrections confirmed from the PDFs:
  - 6792618 is unequivocally three-dimensional; it standardizes/winsorizes all three state variables, uses 3D Euclidean distance, forecasts subsequent **excess** industry returns, and assigns signed 1/N weights across all industries. The existing one-dimensional 100%-long/100%-short reconstruction is not the paper's rule.
  - 6376479's exact regime score is conditional mean divided by conditional second moment, not mean divided by standard deviation. The paper's reported OOS protocol estimates weights in fixed training windows and holds them fixed.
  - 6910478 specifies a realized log-GARCH-X volatility forecast; simple inverse-vol scaling is not a paper-faithful substitute.
  - 7318318 specifies common market momentum across all constituent portfolios and a daily EWMA volatility forecast with delta=60/61 and 10% target volatility.
- Added `research/sandbox/zakamulin_indrot_fulltext.py`, a full-text implementation of SSRN 6792618 with the exact 30-industry monthly baseline and a 48-industry robustness universe. The long-only variant is explicitly labeled an extension.
- Added long-history French FF3 monthly and 30-industry monthly cache builders, extended the daily industry builder to 30/48 industries, and registered the caches in `data/ensure_cache.py`.
- Moved the literature, full-text audits/specs, sandbox code, tests, and cache support onto `main` in merged PR #11. The production Zakamulin strategy files were preserved.
- Focused Zakamulin tests passed (26 passed). The French-data backtest workflow completed successfully for SSRN 6792618 and the separate 6376479 fixed-training research extension.
- 6792618 30-industry 1990-2025 baseline: CAGR 12.82%, annualized mean excess 9.99%, volatility 12.16%, excess Sharpe 0.82, max drawdown -23.75%; paper reports mean excess 9.85%, volatility 12.17%, Sharpe 0.81, max drawdown -20.92%. Passive benchmark closely matches the paper (8.87% mean excess, 15.88% volatility, 0.56 Sharpe, -52.96% MDD).
- The 48-industry robustness and long-only extension are separately reported; neither should be confused with the paper's 30-industry signed long-short baseline. The 6792618 MDD difference remains under audit.


## Additional full-text screening — 2026-11-28

### SSRN 3997837 — A Regime-Switching Model of Stock Returns with Momentum and Mean Reversion

- Full 45-page paper text extracted and reviewed.
- Classification: **theoretical/econometric model, not a standalone trading strategy**.
- Contribution: expanded-state Markov representation of a semi-Markov two-regime bull/bear process. Each macro-state comprises q Markov sub-states, producing negative-binomial state durations and positive duration dependence. The two-substate-per-regime case yields a closed-form return autocorrelation function with short-horizon momentum and subsequent medium-horizon reversal.
- Empirical work calibrates the model to monthly S&P Composite and DJIA returns; the S&P Composite history combines historical index series and CRSP from January 1926 through December 2020.
- No prescribed investable signal, position-sizing rule, portfolio, rebalance schedule, or transaction-cost model is supplied. A trading implementation would require inventing an additional forecasting/allocation layer.
- Decision: do not create a strategy module. Retain as model research that may later inform a separately specified duration-dependent regime forecast. This is not counted as an implemented algorithm.

### SSRN 5539560 — Entropy-Regularized Portfolio Selection via Softmax Sharpe Allocation

- Full 27-page paper text extracted and reviewed.
- Classification: **directly implementable cross-sectional portfolio allocator**.
- Exact closed form: w_i = w0_i * exp(theta * SR_i) / sum_j(w0_j * exp(theta * SR_j)), derived from maximizing weighted individual Sharpe ratios minus (1/theta) * KL(w || w0).
- Paper empirical design: equal-weight prior; annualized individual Sharpe ratios estimated on a rolling 120-month window; monthly rebalance; theta=25 selected using a separate January 1931-June 1963 calibration sample on datasets 1-6; common OOS July 1973-December 2024.
- Twelve separate Kenneth French value-weighted datasets, each containing 10 or 25 portfolios. The study reports results by dataset and cross-dataset summaries; these universes must not be pooled.
- Added sandbox allocator research/sandbox/zakamulin_softmax_sharpe.py, focused tests tests/test_zakamulin_softmax_sharpe.py, and exact-method specification research/hunts/zakamulin_5539560_softmax_sharpe_spec.md.
- Focused tests are authored but have not yet been executed. Full 12-dataset data preparation and paper-table reproduction remain pending. No production registry changes.
- Implementation note: module accepts monthly decimal excess-return panels and outputs decision-date weights. Each t weight applies to t+1; the execution lag must be applied exactly once. Sample standard deviation (ddof=1) is explicit in code and remains a source-parity item to confirm.


### SSRN 5539560 data acquisition/reuse work — 2026-11-28

- Added `data/pull_french_softmax_monthly.py` with exact monthly archive mapping for all 12 paper universes. It reuses any existing valid matching monthly output and downloads only missing/invalid panels.
- Added `tests/test_french_softmax_monthly.py` for monthly VW parsing, 10-decile column selection, 25-portfolio parsing, sentinels, and expected-start validation.
- Added focused data workflow `.github/workflows/zakamulin-5539560-data.yml` and coverage manifest `research/hunts/zakamulin_5539560_data_coverage_manifest.md`.
- Existing daily panels for five overlapping universes are **not** treated as monthly equivalents; daily portfolios are formed/reconstituted on a different schedule. Existing 6-portfolio size/BM is not the 25-portfolio paper universe. Existing FF3/FF5 monthly caches are candidates for RF reuse after unit/date/vintage parity checks.
- Exact binary cache presence cannot be proven from the tracked GitHub tree because these Parquet caches are ignored/local. The workflow will report actual `REUSE` vs `FETCH/WRITE` outcomes and upload the 12 resulting panels as a workflow artifact.
- Data workflow run currently queued: `46198340387`. Focused parser tests run before downloads. No broad CI required.


### SSRN 4092437 — Optimal Trend-Following in a Markov Switching Model (2022)

- Full 12-page PDF extracted from the 45-paper artifact and reviewed.
- This is a distinct analytical EMA rule, not the negative-binomial expanded-state regime allocation paper (SSRN 4217513).
- The paper proves the optimal one-step return-direction predictor under a two-state Markov-switching return model is an EMA of past returns. Closed form: `phi=1-alpha-beta`, `c=pi_A*pi_B*(mu_A-mu_B)^2 / Var(r)`, `d=[1+phi^2*(1-2c)]/[2*phi*(1-c)]`, `lambda=d-sqrt(d^2-1)`, and equivalent EMA span `n=(1+lambda)/(1-lambda)`.
- The paper's S&P 500 Table 1 inputs (alpha=.035, beta=.0742, annualized bull/bear means +23.79%/-28.69%, volatilities 16.19%/19.70%) reproduce lambda=.79703 and n=8.85374 using monthly-unit conversions, matching the paper's reported .797 and rounded 9-month EMA.
- Added `research/sandbox/zakamulin_optimal_ema_markov.py`, focused tests, a full specification, and dedicated focused-test workflow. State-label estimation requires caller-supplied bull/bear dates; it does not invent a substitute for the paper's Pagan-Sossounov dating procedure. The EMA's theoretical infinite history is approximated by a documented recursive implementation with explicit warm-up.
- Formula-level reproduction is established; independent S&P 500 performance replication is not yet done. No production registry change.
- **2026-11-30 Shiller proxy empirical audit completed:** focused workflow [46494515189](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46494515189) passed 11 tests and the full 1926–2020 public Shiller price-index run. Estimated lambda=0.80209 / equivalent span 9.11 months versus paper 0.797 / 8.85. However, the 22 bull/22 bear phases and conditional means/volatilities differ from Table 1's 26/25 phases and reported moments; this is a proxy/data-vintage limitation, not an exact CRSP replication. Auxiliary zero-RF, frictionless sign-strategy diagnostic: optimal EMA 7.05% CAGR / 0.524 Sharpe / -64.86% MaxDD; buy-and-hold 6.16% / 0.464 / -84.76%. This is not a paper-reported strategy result and is not production-ready.
- Focused test workflow run currently queued: `46198850030` (later commits also triggered reruns).

## Full 45-paper title verification and implementation triage (2026-11-28)

All 45 unique extracted PDFs have now been matched to their visible titles. The following is a scope decision, not a claim that every paper has been fully reproduced. "No standalone strategy" means the paper contributes a model, test, or evaluation method but does not prescribe an investable signal/allocation/execution rule.

| SSRN | Verified title | Classification | Decision / next action |
|---:|---|---|---|
| 3997837 | A Regime-Switching Model of Stock Returns with Momentum and Mean Reversion | Theoretical semi-Markov return model | No standalone strategy; retain as model background. |
| 4217513 | Optimal Trend Following Rules in Two-State Regime-Switching Models | Direct trend-following rule | NB(4) table-calibrated U.S. OOS Sharpe 0.6096 matches paper 0.61; SMA/MOM/buy-hold also close. Independent Pagan–Sossounov/NB(4) parameter estimation and U.S. Jobson–Korkie test artifact remain. |
| 4282126 | Optimal Trend-Following With Transaction Costs | Direct transaction-cost-aware rule | Daily strategy/backtest implemented; Table 1 audit now compares monthly-compounded VW and EW moments to the paper. Latest focused workflow is running; do not infer source parity from daily-frequency moments. |
| 6376479 | Rethinking Trend Following: Optimal Regime-Dependent Allocation | Direct regime-conditioned allocation | Full-text U.S. market and 48-industry extension implemented; Table 2/5 OOS Sharpe discrepancy remains. |
| 6792618 | Industry Rotation Using Market-State Similarity | Direct cross-sectional rotation rule | Full-text implementation and 30-industry baseline exist; MDD and state/neighbor parity remain under audit. |
| 6910478 | Does Momentum Time Risk Rather Than Returns? | Volatility/risk-timing model | Full-text log-GARCH-X implementation and French-data OOS validation completed; paper Sharpe results closely reproduced. Keep the 1.0 average-exposure calibration assumption explicit. |
| 7116239 | Beyond Current News: A Momentum-Augmented Model of Future Volatility | Volatility forecasting model | Full 21-series recursive validation passed; forecast model only, not a paper-prescribed allocation rule. |
| 7318318 | Rethinking Time-Series Momentum in Equity Portfolios: Common Signals, Long-Only Positioning, and No Need for Volatility Timing | Direct TSMOM portfolio rule | Ten-dataset implementation and French daily data builder exist; full ten-dataset empirical backtest remains a validation gate. Retain common-signal, long-only, and long-short variants separately. |
| 531362 | A Unified Approach to Portfolio Optimization with Linear Transaction Costs | Continuous-time portfolio-control framework | No discrete TAA rule; retain as optimizer theory. |
| 5602050 | Expected Utility Loss in Mean-Variance Portfolios with Transaction Costs | Portfolio estimation-risk / cost analysis | No new timing signal; useful for optimizer sample-length and cost stress tests. |
| 471701 | European Option Pricing and Hedging with Both Fixed and Proportional Transaction Costs | Option pricing and hedging | Out of TAA scope. |
| 473681 | American Option Pricing and Exercising with Transaction Costs | American-option control/hedging | Out of TAA scope. |
| 839106 | Yet Another Note on the Leland's Option Hedging Strategy with Transaction Costs | Option hedging | Out of TAA scope. |
| 860205 | The Best Hedging Strategy in the Presence of Transaction Costs | Empirical option-hedging comparison | Out of TAA scope. |
| 889563 | Efficient Analytic Approximation of the Optimal Hedging Strategy for a European Call Option with Transaction Costs | Option hedging approximation | Out of TAA scope. |
| 938933 | Option Pricing and Hedging in the Presence of Transaction Costs and Nonlinear Partial Differential Equations | Option-pricing / PDE methods | Out of TAA scope. |
| 1114771 | A Generalization of the Mean-Variance Analysis | Portfolio-selection theory | No standalone timing rule. |
| 1138632 | The CARMA Interest Rate Model | Interest-rate model | Fixed-income modeling, not a TAA rule. |
| 1403246 | The Choice of Performance Measure Does Influence the Evaluation of Hedge Funds | Performance measurement | Evaluation methodology, not a strategy. |
| 1479495 | Sharpe (Ratio) Thinking about the Investment Opportunity Set and CAPM Relationship | Portfolio theory | No standalone timing rule. |
| 1531094 | Portfolio Performance Evaluation with Loss Aversion | Behavioral performance measurement | No standalone timing rule. |
| 1806447 | Block Bootstrap Methods and the Choice of Stocks for the Long Run | Bootstrap / long-horizon portfolio inference | No standalone timing rule; useful for robustness methodology. |
| 1951931 | Forecasting the Size Premium Over Different Time Horizons | Direct factor-timing strategy plus recursive SMB forecast | Recursive AIC selector and five S_i/S10 switches implemented with synthetic timing tests. Exact monthly MKT top-quintile/YLD inputs and 1947–2010 empirical replication remain; resolve Table 1's eight-predictor vs prose N=9 discrepancy. |
| 2080404 | Predictable Dynamics in the Small Stock Premium | In-sample SMB predictive regression | The final model (9) combines January, asymmetric prior-month market return, and prior-calendar-year market sign. No explicit OOS portfolio rule is prescribed; retain as a predictive-signal research module, not a missing standalone TAA strategy. |
| 2209048 | Secular Mean Reversion and Long-Run Predictability of the Stock Market | 15–17-year return predictability | Long-horizon forecast, not a tactical strategy; do not convert to monthly timing. |
| 2773134 | Abnormal Stock Market Returns Around Peaks in VIX | VIX-peak event study | Potential event-timing candidate; requires exact peak confirmation delay and post-event holding rule before implementation. |
| 2786291 | Superiority of Optimized Portfolios to Naive Diversification: Fact or Fiction? | Portfolio-optimization evaluation | No standalone timing rule; useful benchmark/factor-exposure audit. |
| 2847059 | Forecasting Stock Volatility: The Gains From Using Intraday Data | Intraday volatility forecast comparison | Forecasting research, not a prescribed allocation rule. |
| 2854180 | Moving Averages for Market Timing | Moving-average survey/review | No distinct new rule established yet; compare surveyed variants with existing MA library before adding anything. |
| 3126321 | Stock Earnings and Bond Yields in the US 1871–2017: The Story of a Changing Relationship | Valuation / bond-yield relationship | Long-horizon valuation research; no direct tactical allocation rule established. |
| 3237746 | The Limits to Volatility Predictability: Quantifying Forecast Accuracy Across Horizons | Volatility forecast horizon study | Forecasting research, not a prescribed allocation rule. |
| 3350362 | The Term Structure of Volatility Predictability | Volatility forecast horizon study | Forecasting research; overlaps 3237746, no standalone allocation rule. |
| 3370828 | Stock Volatility Predictability in Bull and Bear Markets | State-dependent volatility forecast study | Forecasting research; possible later risk-sizing input, not a paper-prescribed strategy. |
| 3585714 | Time Series Momentum in the US Stock Market: Empirical Evidence and Theoretical Analysis | TSMOM empirical/theoretical model | Directly relevant, but overlaps 4217513 and 7318318; compare exact horizons and AR assumptions before adding a duplicate. |
| 3601611 | Revisiting the Duration Dependence in the US Stock Market Cycles | Bull/bear duration-hazard model | Regime-duration model, no explicit portfolio rule; possible input to a separately specified timing overlay. |
| 3678004 | Not All Bull and Bear Markets Are Alike: Insights From a Five-State Hidden Semi-Markov Model | Five-state market regime classifier | Implementable state model, but no standalone exposure rule; candidate regime input only after model replication. |
| 4092437 | Optimal Trend-Following in a Markov Switching Model | Analytical EMA rule | Formula-level implementation and focused tests pass; independent S&P performance replication remains open. |
| 4418018 | Stock Price Overreaction: Evidence From Bull and Bear Markets | Bull/bear event-study / contrarian evidence | Potential contrarian research candidate; extract a causal signal and holding rule before coding. |
| 4471421 | Can Loss Aversion Explain the Stylized Facts of Implied Volatility? | Behavioral option-pricing model | Out of TAA scope. |
| 5519958 | A Global Test for Systematic Superiority | Multi-dataset statistical test | Evaluation methodology; use to test strategy families, not a strategy itself. |
| 5527080 | Mean-Variance Strikes Back: Reassessing the Superiority of 1/N Diversification | Portfolio construction comparison | No timing signal; useful optimizer-versus-1/N benchmark. |
| 5539560 | Entropy-Regularized Portfolio Selection via Softmax Sharpe Allocation | Direct portfolio allocator | Full 8-strategy rolling allocator/backtest runner and synthetic no-lookahead/turnover tests added. Twelve French universes and OOS 1973-07–2024-12 workflow are queued. Unspecified benchmark scalars are explicit adaptations: mean-variance λ=1, VT/RRT η=2. |
| 5618712 | The Fragility of Optimization: How Estimation Risk Undermines Active Investing with Autoregressive Forecasts | Forecast-driven allocation / estimation-risk model | Important robustness candidate; compare its exact AR forecast and optimal sizing rules with 4217513 before coding. |
| 6125726 | Calendar Anomalies: Real Patterns or Data-Mining Artifacts? | Calendar-effect inference | Paper finds pre-1990 anomalies but substantial post-1990 decay; no robust standalone modern timing rule. |
| 6513421 | Reassessing the Predictive Power of P/E Ratios and the Bond-Stock Yield Differential for Market Crashes | Crash-prediction / data-snooping study | Paper concludes valuation signals have no economic usefulness for timing; do not implement as a crash-exit strategy. |

### Remaining implementation priorities

1. Finish paper-parity checks for 6376479, 4217513, and 4282126; passing tests alone is insufficient.
2. Complete the 5539560 twelve-universe empirical validation.
3. Finish the 6910478 log-GARCH-X implementation/validation.
4. Implement 1951931 as the direct recursive size-premium factor-timing strategy; keep 2080404 as a predictive-regression research module unless an explicit OOS portfolio rule is justified.
5. Consider 2773134, 3678004, and 4418018 only as separately specified event/regime research modules; do not invent an allocation rule from event-study results.
6. Do not create duplicate implementations for 3585714 or 2854180 until their exact rules have been compared with the existing TSMOM/MA library.

The option-pricing papers, portfolio-measurement papers, and pure statistical-method papers are retained in the literature inventory but are not counted as missing TAA algorithms.



## Latest 7318318 continuation — 2026-11-28

- Recovered the ten-dataset work from the prior session; the paper-faithful implementation is `research/sandbox/zakamulin_ten_dataset_tsmom.py` with ten variants across four 10-portfolio and six 25-portfolio French datasets.
- Confirmed the reported 19-column French univariate archive issue is addressed on `main` by commit `a6df576b2b965c133c603fabf745d59a60005a57`: exact decile columns are selected by their header labels. Regression coverage is in `tests/test_zakamulin_ten_dataset_tsmom.py`.
- Added a dedicated end-to-end main-branch workflow in commit `e0066e9b742f6b4531c83a9515f25288ad2d5f8d`. It compiles the builder and implementation, runs the ten-dataset and common-signal focused tests, downloads all French panels and factor data via registered builders, runs the 10-dataset × 10-variant main/full-sample replication, and uploads the result CSV.
- The spec and this tracker now explicitly distinguish code-complete from empirically validated. No historical performance result or passing workflow is claimed until the GitHub Actions artifact is inspected. Next action: inspect the dedicated workflow run, fix any data/parser/runtime issue, and compare the ten-dataset arithmetic averages with the paper's tables.


## SSRN 5539560 workflow failure diagnosis and correction — 2026-11-28

- Inspected queued data workflow run `46198340387`. The focused monthly parser tests passed; the data-build job failed on the live 19-column size archive before downloading the remaining 11 panels.
- Root cause: the run checked out commit `f9e38ff5e8d59851daab6df0cb903095a69ac7b6`, whose parser still required canonical header spellings. The later alias fix was committed after that run (`de27ec9ed489aa78838a17cafe4c24b4095d6ebd`), so this was a stale workflow execution, not evidence that the updated parser fails. The exact 19-column header in the log contains `2-Dec` through `9-Dec`.
- Added case/whitespace-normalized alias matching in `data/pull_french_softmax_monthly.py` (commit `9a0c50414423aa29ad04b9775243082306dfe2f5`). This also creates a fresh push-triggered run against the current main revision. Await that run and inspect its logs/artifacts before marking the 12-panel data acquisition successful.


## User priority correction — build tradable algorithms, not only replication tooling (2026-11-28)

The user explicitly clarified that the deliverable must be algorithms that can actually be traded. Data parsers, replication runners and paper comparisons are support work, not strategy deliverables. Prioritize complete strategy implementations with causal entry/exit signals, portfolio sizing, point-in-time universe, execution timing, realistic costs/fills, and equity-curve metrics. Do not present a paper-replication harness as a trading algorithm.

### SLMOM tradable execution work
- Existing Sadaqat et al. 2026 sandbox already had a long-only S&P 500 PIT winner portfolio, but its `slmom_longonly_15` mode assumed guaranteed fills at the stop threshold, including on gap-through bars. That is a research-mechanics sensitivity, not an executable stop order.
- Added a separate `slmom_longonly_15_stopmarket` mode using daily OHLC: trigger long exits on Low <= stop; fill at the stop unless the Open has gapped below it, in which case fill at the Open. Added symmetric helper behavior for short cover tests. Preserved the ideal threshold-fill mode separately.
- Updated `_load()` to retain Open/High/Low/Close panels and use daily OHLC for the new execution mode. Added focused tests for normal fills, down-gap sells, normal short-cover fills, up-gap covers, and invalid stops.
- Added `.github/workflows/test-slmom-stop-market.yml` for compile + focused tests. Code/test/workflow commits: `faf8f6be`, `f219bb78`, `ece7d2c1`, `336a8cfe`, `5b2d3985` (plus docs `6a197757`, loader note `7d353ee6`).
- This is a tradable strategy *simulation mode*, not a broker integration. It still needs a full backtest rerun with the gap-aware fills, execution cost/slippage sensitivity, and review of survivorship/data coverage before promotion. No test pass or performance claim is made yet.


### SLMOM follow-up correction (2026-11-28, latest)
- Audit found the earlier mode-registry insertion had not landed even though the OHLC loader, fill helper, and stop-market branch had. The docs therefore described a mode that was not yet selectable. Corrected by adding `slmom_longonly_15_stopmarket` to `MODE_REGISTRY` in commit `db81234b06df4ed7368da02da7a0804225f60f7f`.
- The focused workflow `.github/workflows/test-slmom-stop-market.yml` was observed queued as run `46232745675` on that exact commit. No pass/fail result yet. Next check job `141251961993`, then run the full strategy backtest in a supported environment and capture net/gross metrics before making any performance claim.


## Autonomous continuation — 2026-11-29

- Resumed from the recorded main-branch state without waiting for a new task.
- Inspected SLMOM focused workflow run `46232745675` on commit `db81234b`. Strategy compilation passed; test collection failed before executing tests because importing the strategy loads the shared `algo.py` / `utils.py` stack, which requires SciPy. The workflow omitted SciPy from its install step. This is a test-environment dependency failure, not a failing stop-fill assertion.
- Fixed the workflow dependency list to install `scipy` in commit `0da7a02a290799028e3b272a1fd42ff91672490f` on `main`. The push should trigger a clean rerun. Await and inspect the rerun before marking focused tests passed.
- Next autonomous priorities: (1) finish SLMOM focused tests and run its full daily-OHLC strategy backtest; (2) inspect and complete the 7318318 ten-dataset workflow and 5539560 twelve-universe workflow; (3) select the next distinct fully specified tradable rule from the reviewed PDFs, rather than spending the cycle on another parser-only task.


## Autonomous status refresh — 2026-11-29 (follow-up)

- Rechecked recent GitHub Actions runs on `main`. Zhou SSRN 968216 has a completed live SPY backtest artifact (7,019 observations, 1999-01-04 through 2026-11-27); the unconstrained implementation collapsed (CAGR -23.23%, MDD -99.98%), while the long-only overlay returned 3.65% CAGR / -34.73% MDD versus 200-day geometric MA 5.68% / -20.00%. Treat this as a negative/diagnostic result, not a strategy success.
- Zhou SSRN 1656460 latest focused test job passed 37 tests. Its separate public-predictor build still fails because the current Baker–Wurgler workbook DATA sheet does not expose the expected `SENT_ORT` field. Do not silently substitute a different sentiment series; inspect the workbook schema/source and confirm the intended orthogonalized series.
- Zhou 2013 conditional-predictor data workflow passed after switching to official NBER recession chronology; the dedicated test for official NBER month construction passed.
- SLMOM's rerun after adding SciPy still failed during import because the shared project stack also imports CVXOPT. Added `cvxopt` to the focused workflow dependency list in commit `c9812bb58c757f475de586b04611838e02bd2277`. The next run must be inspected; no SLMOM focused-test pass is claimed.
- Code-quality workflow had a separate failure on a concurrent Zhou commit while CI passed; inspect the exact code-quality log before treating it as a blocker for strategy correctness.


## Autonomous continuation — 2026-11-29 (SLMOM test isolation and sentiment-source audit)

- SLMOM rerun `46255121257` reached the test step after SciPy/CVXOPT installation, but collection failed because `pandas_datareader` was still absent from the actual workflow revision checked out by that run. Added it in `1dc80c99ce642ed4b69b97d3ceacc90faf046fad`; that run then exposed another unrelated import dependency (`statsmodels`).
- Avoided dependency whack-a-mole by extracting the pure gap-aware stop fill into `research/sandbox/stop_execution.py` and changing the focused test to import that lightweight module instead of the full SLMOM strategy stack. The strategy imports and uses the shared helper. Commits: `d35c0176` (strategy import/refactor), `bca490f0` (helper module), `27731dcb` (test import isolation). These are all direct commits on `main`. The final focused workflow run `46265889941` is in progress; do not mark tests passed until it completes.
- Source audit for Baker–Wurgler: the NYU data link currently points to `SENTIMENT.xlsx` (displayed as 1965-07 to 2025-12), but the workbook download is not inspectable through the web reader. The official March 2026-maintained companion repository documents `SENT⊥` / `SENT_ORTH` as an updated orthogonalized index and explicitly warns that its current series are low-frequency level indicators and should not be differenced to measure sentiment changes. Its 2026 model also changes the macro detrending and drops NYSE turnover from the five-proxy index. This is not automatically interchangeable with the older six-proxy Baker–Wurgler series used in the paper. Do NOT simply rename `SENT_ORTH` to `SENT_ORT` or compute first differences from the new series; first resolve which vintage and transformation SSRN 1656460 actually requires. Official reference: `https://github.com/BWInvestorSentimentIndex/BakerandWurglerInvestorSentimentIndex`.


### SLMOM focused execution tests — confirmed pass (2026-11-29)

- The final isolated-helper workflow `46265889941` on commit `27731dcb91fbdd77f16ea52c8cb725b1f9088e31` completed successfully: strategy compile passed and all five stop-market helper tests passed. The helper is now in `research/sandbox/stop_execution.py`, independent of the broad `algo.py` import graph. Earlier failures on missing `pandas_datareader` and `statsmodels` were avoided by isolating the unit under test rather than adding more unrelated packages.
- Remaining validation: execute the full `slmom_longonly_15_stopmarket` backtest against the daily OHLC dataset, inspect gross/net results and stop-trigger counts, and compare against the existing ideal-threshold long-only mode. Until then, the execution primitive is unit-tested but the strategy mode is not performance-validated.


### SLMOM full backtest automation added (2026-11-29)

- The focused execution helper passed all five unit tests in run `46265889941`; CI and code quality passed on the subsequent documentation/tracker commits.
- Added a full-run stage to `.github/workflows/test-slmom-stop-market.yml` in commit `27513e1eff38775ab5519d0486a836da3061f69d`: after the focused tests it installs the additional runtime dependencies, runs `research/sandbox/sandbox_strategy_slmom.py` across every registered mode using the daily OHLC/PIT membership cache, captures the complete report, and uploads it as a 90-day artifact. The run is triggered by this workflow change; wait for the artifact and inspect actual results before reporting strategy validation.
- Execution model audit: the long-only stop-market mode is using daily Low trigger / Open gap-through fill / stop-price fill otherwise; symmetric High/Open buy-to-cover logic is also present and the primitive is unit-tested. It remains an OHLC approximation, not broker fills. Full mode comparison and cost-adjusted performance remain unvalidated pending the new run.


### SLMOM first full-backtest attempt exposed a runtime bug (2026-11-29)

- The newly added full-run workflow `46266773748` installed dependencies, compiled the strategy, and passed the five focused helper tests. It then failed inside `compute_mode_returns`: the loser-leg `_leg_realised(...)` call omitted the current formation-month index `f`, shifting every positional argument and causing an `IndexError` at `me.index[f]`. The job incorrectly appeared successful because `tee` masked the Python exit code; its uploaded 543-byte artifact was only a traceback, not a performance report.
- Fixed the omitted `f` argument in commit `d9a3d1f69d100f7619ca3d054661b54a4b25d6e9` and enabled shell `pipefail` in the workflow in commit `2170fa2a24df640d4cad3d85b14f4964380a5173`. The corrected full backtest reruns automatically. Do not count the prior workflow as a successful backtest or quote its artifact as results.


### SLMOM full backtest completed — preliminary result (2026-11-29)

- Corrected full run `46266995710` (commit `2170fa2a24df640d4cad3d85b14f4964380a5173`) completed all six modes over 128 monthly observations, 2016-02-29 to 2026-09-30, using daily OHLC and point-in-time S&P 500 membership. Full report artifact: `slmom-stopmarket-full-backtest` (90-day retention).
- Long-only 15% gap-aware stop-market: gross CAGR 9.10%, net CAGR 8.47%, gross/net Sharpe 0.616/0.580, gross MaxDD -21.51%, worst month -14.58%, net mean +0.79%/month, winner stop trigger 8.79%. Ideal-threshold long-only comparison: net CAGR 11.70%, net Sharpe 0.779, gross MaxDD -19.60%. Thus executable gap-aware fills cost about 3.23pp of annualized net CAGR relative to ideal fills.
- 15% stop long-short: net CAGR 3.18%, net Sharpe 0.275, gross MaxDD -28.82%; plain control net CAGR -0.87%, net Sharpe 0.036, gross MaxDD -34.96%. The 20% and 30% LS modes were weaker (net CAGR 1.35% and -0.76%).
- Preliminary conclusion: a promising US PIT long-only adaptation, but not evidence of the paper's Asian-market WML result and not production-ready. Sample only 128 months; price returns omit dividends; 0.1% one-way turnover slippage is only a proxy; no spread/impact, borrow, delisting or partial-fill modeling. Retain in sandbox and perform broader robustness / total-return tests before promotion. Full metrics and caveats added to `docs/specs/slmom.md`.


### Zakamulin replication workflows restarted (2026-11-29)

- Triggered the full SSRN 7318318 ten-dataset workflow by adding a focused rolling-window test: it verifies that the current month is included in the 12-month arithmetic-average signal, and that the negative month ages out after 12 observations. In run `46267212715`, compilation and all focused mathematical/causality tests passed; the 10-dataset French download/backtest stage is running.
- The broad French-data research workflow `46267212750` has successfully rebuilt monthly French industry/FF5, 30-industry baseline, daily industry/RF/market excess, and 1926-start FF3 caches. Its full-text validations for 6792618, 6376479, 6910478, and common-signal 7318318 completed; its paper-faithful 7318318 ten-dataset validation is now running.
- Added a mathematical test for the non-uniform KL prior term in the SSRN 5539560 softmax allocator. Both the focused allocator workflow `46267366446` and the 12-universe French-data replication workflow `46267366526` have started.
- The repository-wide Zakamulin strategy-only CI run `46267212756` failed on two unrelated existing tests: the 4217513 test calls `expanded_state_transition_matrix(parameters=...)` although that function does not accept `parameters`, and a 7116239 parser fixture lacks the expected value-weighted daily section. The new 7318318 focused tests themselves passed in the dedicated replication job. Strict Ruff also flagged import ordering in the added 7318318 test; corrected in commit `f7022088e705c407a8d33d713dd2dccc4f72aacc` and awaiting the fresh quality run.


### Latest empirical checks — 2026-11-29

- SSRN 5539560: the focused allocator workflow `46267366446` passed, including the new non-uniform KL-prior identity test (16 tests total). The 12-universe French-data replication workflow `46267366526` passed its focused parser/backtest tests and has queued its monthly panel-build job; no 12-universe performance result yet.
- SSRN 7318318 30-industry common-signal extension was executed as part of workflow `46267212750` before its separate ten-dataset step was cancelled by a newer commit. OOS Jan-1990–Dec-2025: own long-only CAGR 9.05%, excess Sharpe 0.652, MaxDD -19.85%; market long-only CAGR 10.41%, Sharpe 0.647, MaxDD -32.32%; passive equal-weight 30-industry CAGR 10.79%, Sharpe 0.558, MaxDD -52.70%. Vol-scaled own long-only reduced MaxDD to -10.11% but CAGR was 6.25%. These are 30-industry extension results, NOT the paper's required ten characteristic datasets. The paper-faithful ten-dataset run was restarted in workflow `46267392628` on commit `f7022088`; compilation/tests and French download/backtest are pending/running.
- The broader French-data run `46267212750` also successfully completed the 6792618 and 6376479 validations and the 6910478 momentum-risk timing validation; its report artifact was uploaded. Its paper-faithful 7318318 ten-dataset step was cancelled and must not be treated as completed. Key 6792618 result: paper long-short 30-industry CAGR 12.46%, excess Sharpe 0.82, MaxDD -23.75%; 48-industry extension CAGR 12.60%, excess Sharpe 0.84, MaxDD -18.97%. These are sample- and data-vintage-specific results, not standalone promotion decisions.


### SSRN 7318318 — paper-faithful ten-dataset run completed (2026-11-29)

- Dedicated main-branch workflow `46267584631` completed successfully: compilation, focused mathematical/causality tests, all ten French daily datasets, all ten strategy variants, and artifact upload. Artifact `zakamulin-7318318-ten-dataset-results` contains the per-dataset CSV.
- Main OOS 1990–2025 arithmetic averages across the ten datasets: Buy-and-hold 11.33% CAGR / 0.578 Sharpe / -53.10% MaxDD; Market Momentum long-only 11.05% / 0.669 / -31.40%; Own Momentum long-only 9.44% / 0.630 / -21.98%; Own Momentum long-only + vol timing 7.21% / 0.626 / -14.53%; Market Momentum long-only + vol timing 7.99% / 0.657 / -19.95%; Own long-short 6.50% / 0.345 / -39.89%; Market long-short 9.66% / 0.484 / -48.74%. The remaining variants are in the spec.
- Full sample July 1963–December 2025: buy-and-hold 11.84% / 0.498 / -53.10%; Market long-only 11.29% / 0.558 / -31.82%; Own long-only 10.52% / 0.542 / -27.60%; Own long-only + vol timing 8.61% / 0.489 / -21.01%.
- Interpretation: own-signal long-only does not beat buy-and-hold CAGR but has materially lower drawdown and a modestly higher Sharpe. Market Momentum long-only comes closest to buy-and-hold CAGR with better Sharpe and lower drawdown. Vol scaling reduces drawdown at a CAGR cost; long-short variants are weaker. These are arithmetic averages of dataset-level metrics, not pooled returns, and exclude transaction costs/market impact/borrow costs. Kept in sandbox pending cost-aware tests; do not promote based on this run alone.
- Updated `research/hunts/zakamulin_7318318_common_signal_tsmom_spec.md` with metrics and caveats.


### Additional Zakamulin empirical workflows completed — 2026-11-29

- SSRN 4217513: latest workflow [46494243277](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46494243277) passed the focused mathematical/causality tests, compilation, P&S calibration, and frozen-weight U.S. OOS run; artifact `zakamulin-4217513-us-oos-results`. Fixed Table 2/3 NB(4) U.S. OOS 1975–2020: 552 observations, CAGR 10.40%, annual vol 11.34%, excess Sharpe 0.552, MaxDD -24.33%. Buy-and-hold: 12.67%, 15.55%, 0.571, -50.31%; 10-month SMA: 11.11%, 12.04%, 0.581, -24.33%. Thus NB(4) cuts risk/drawdown but does not beat buy-and-hold Sharpe; the SMA slightly leads Sharpe. Refreshed independent P&S dating on the composite 1835–1997 price history for 1875–1974 now gives 29 bull / 28 bear phases and mean durations 24.38 / 15.71 months versus paper 29 / 30 and 23.56 / 16.07; conditional means remain +27.75% / -17.79% versus +25.11% / -24.00%. This improves chronology agreement but does not close the return-moment gap. Restricted Schwert data stayed local and was not uploaded.
- SSRN 7116239: workflow `46267537903` passed focused tests, built 21 French daily series, generated 942 recursive OOS forecast origins per series, and uploaded artifact `zakamulin-7116239-volatility-forecast-results`. Across 21 series D-MARV had lowest mean MSFE 0.493913 and MAFE 0.535174; it won 16/21 MSFE and 17/21 MAFE, compared with MARV 5/21 and 4/21. This is a forecast model, not itself a tradable strategy.
- SSRN 4282126 combined empirical workflow also ran. The chronological 1952–1986 train / 1987–2021 holdout selected SMA fast window 1 day at costs through 0.4%, 2 days at 0.5–0.8%, and 3 days at 0.9–1.0%. Holdout CAGR/Sharpe/MaxDD: zero cost 18.56%/1.233/-36.62%; 0.1% cost 16.22%/1.068/-40.44%; 0.25% 12.79%/0.819/-46.08%; 0.5% 9.11%/0.541/-52.40%; 1.0% 2.46%/0.034/-82.70%. However, French Lo20 VW proxy moments (12.86% mean, 15.97% vol, skew -0.764, excess kurtosis 13.84) materially differ from paper Table 1 (15.46%, 27.12%, +0.79, 1.54). The result is not a paper replication; need exact small-stock data vintage before interpreting performance.
- Updated the three paper specs with these outcomes and explicit caveats.


### SSRN 6376479 — full 18-dataset OOS replication completed (2026-11-29)

- Successful workflow `46267779822` (commit `20e40b65555208ce0e9b91c632efea9aeea2cc44`) compiled, passed focused mathematical/causality tests, built all 18 French portfolio datasets, ran the July-1963–Dec-2025 sample with frozen 1963–1997 training and Jan-1998–Dec-2025 OOS (336 monthly observations), and uploaded artifact `zakamulin-6376479-18-dataset-replication`.
- Average OOS Sharpe vs paper Table 8: TSM 2-state 0.1631 vs 0.2080; OPT 2-state 0.5441 vs 0.5060; OPT−TSM improvement 0.3809 vs 0.2990; DSM 4-state 0.5110 vs 0.4960; OPT 4-state 0.6567 vs 0.6280; OPT−DSM improvement 0.1456 vs 0.1320. These are arithmetic averages of per-dataset Sharpe ratios, not pooled returns. Both optimized modes slightly exceed the paper's average; the 2-state TSM baseline is below it. This is close but not exact replication, and no transaction costs are included.
- The French NI 35-column parser correctly selects the five NI quintiles for each size group. A follow-up run failed only because the new synthetic test expected percent rather than decimal units; corrected the fixture and updated workflow path triggers. Latest 637 rerun and 553 workflow rerun are queued; do not treat the regression test as passed until those finish.
- Created `research/hunts/zakamulin_6376479_regime_optimal_18_dataset_spec.md` with detailed results and caveats.


### Zhou SSRN 1656460 sentiment-vintage finding (2026-11-29)

- Read the published 2013 paper's Table 11 directly: Panel A explicitly uses monthly changes in Baker–Wurgler sentiment, with a July 1965–December 2007 sample (paper PDF lines 712–725). The current NYU/2025–2026 workbook is not an appropriate substitute: the official maintained repository says NYSE turnover was dropped (five proxies instead of the original six), the orthogonalized series methodology was revised in 2026, and the publisher explicitly warns not to use these current low-frequency series to measure changes in sentiment. Thus the current `SENTIMENT.xlsx` `SENT⊥` column must not simply be renamed `SENT_ORT` and differenced.
- The 2025 official repository's Stata export code documents the older `SENT_ORTH` column and the six-proxy-era data structure, but its README already warns against differencing that later vintage. The paper's required 1965–2007 changes need a vintage that preserves the original six-proxy monthly series. A 2017-era NYU file (`Investor_Sentiment_Data_v23_POST.xlsx`) and Harvard's April-2019 workbook are being inspected before any data-source switch.
- Added `inspect-historical-sentiment-vintages` to `.github/workflows/test-zhou-1656460-conditional-data.yml` (run `46268299196`) to print workbook sheet names, columns, date ranges, and download status for the historical NYU file, Harvard April-2019 workbook, and current NYU file. No data-builder source has been changed yet; maintain the fail-closed behavior until the correct historical series is confirmed.


### French panel builder follow-up — 2026-11-29

- SSRN 5539560 monthly panel run `46267814217` passed focused parser tests and built the prior panels, then failed because the official dividend-yield 10-portfolio monthly archive begins in July 1927 (`192707`), not July 1926 (`192607`). Corrected the expected start in commit `aca1328af9c0d9a1214a965efd0dbaffcb40334b` after checking the French Data Library detail page. The latest 553 builder rerun `46268142831` includes this correction and is queued.
- The 6376479 parser regression test initially failed because its synthetic fixture expected percentage points, while the French parser correctly returns decimal returns. Corrected the expected values by dividing by 100 and added the test to both 553 and 637 workflow triggers. The latest 637 rerun `46268142779` is queued. The earlier full 637 run `46267779822` remains a successful empirical run; the subsequent test-only failure did not invalidate its already-uploaded results.


### New distinct trading strategy added — SSRN 2612307 (2026-11-29)

- Added `research/sandbox/zakamulin_robust_moving_average.py` for Zakamulin (2015), “Market Timing with a Robust Moving Average.” This is a distinct tradable market-timing rule, not a duplicate of the 4092437 Markov-optimal EMA or 6910478 momentum-risk model.
- Paper's selected signal is the convex EMA of monthly price changes with fixed decay lambda=0.87. The paper selected this rule using median Sharpe ranks across 300 weighting shapes, 15 windows (4–18 months), and 30 overlapping 10-year historical blocks. The code runs the winning lambda across every published window and includes momentum, P-SMA, and buy-and-hold comparators.
- Added focused tests in `tests/test_zakamulin_robust_moving_average.py` for indicator weights, comparators, future-perturbation causality, and next-month execution.
- Added full implementation specification `research/hunts/zakamulin_2612307_robust_moving_average_spec.md`.
- Equity input remains a Shiller monthly S&P price/dividend total-return proxy rather than the paper's stitched Schwert/Goyal series. Cash has been corrected to the existing historical short-term Treasury-bill panel (`historical_us_rf_monthly.parquet`), built from pre-1920 commercial-paper, 1920–1933 NBER Treasury, and post-1934 TB3MS sources; Shiller's long-term `Rate` is no longer used. The overlapping sample is Jan 1875–Dec 2014 versus the paper's Jan 1860–Dec 2014. The runner now calculates 0%, 0.10%, 0.25%, and 0.50% one-way costs aligned to the next holding month.
- Files committed directly to `main`. Workflow 46306973463 passed all 8 focused tests but the end-to-end runner initially failed because direct script execution did not add the repository root to `sys.path`; the module now adds the root and the workflow sets `PYTHONPATH`. Run 46307129544 then reached the data stage but failed because the Yale Shiller host refused the connection. Added a fallback to the public Shiller-derived DataHub CSV mirror (`raw.githubusercontent.com/datasets/s-and-p-500`), with explicit truncation at June 2023 because later rows are price-only, and a parser regression test. Latest workflow 46307659403 is queued with the fallback. The historical RF builder may still expose another external-source blocker and must be checked. The full paper's 300-shape × 15-window × 30-block median-rank selection procedure is still not reproduced: current code runs the published winning CV-EMA lambda 0.87 across windows and comparators. Next: verify the fallback and bill-data build, run the cost grid, then implement the full candidate-ranking selection and compare the available overlapping 10-year blocks.


### New Zakamulin five-state HSMM strategy adaptation — SSRN 3678004 (2026-11-29)

- Inspected the full 2020 SSRN paper and 2023 published version. Paper models monthly S&P 500 log price returns using a Gaussian HSMM with zero self-transitions and Poisson duration distributions. It estimates 2–7 states and selects five using the percentage of correctly decoded state segments (93.22% for five states vs 83.33% for three). Paper state benchmarks (annualized mean / volatility / average duration): low-vol bull 16.05% / 6.62% / 16.53 months; regular bear -3.19% / 12.88% / 16.39; bubble 26.05% / 12.38% / 9.82; crash/correction -25.18% / 25.29% / 3.37; high-vol bull 18.45% / 13.34% / 17.24.
- Added `research/sandbox/zakamulin_five_state_hsmm.py`: explicit-duration segmental HSMM with zero-truncated Poisson dwell times, Gaussian mixture initialization, deterministic segmental hard-EM, zero-diagonal transition matrix, annual expanding-window refits, and an age-expanded forward filter. The trading signal uses only filtered `P(state_t | returns through t)`; the Viterbi path is confined to training parameter estimation. No full-sample smoothed labels enter the strategy.
- Added three long-only/cash allocation adaptations: (1) bull states + half bubble exposure + full crash/correction exposure (“buy the dip”); (2) bull/bubble-only exposure; (3) remain invested except in regular bear states. Buy-and-hold comparator included. These are our explicit trading hypotheses: the paper discusses implications for volatility/trend rules and the post-correction rebound, but does not publish portfolio weights or a standalone strategy.
- Input uses existing Yahoo `^GSPC` daily close cache converted to month-end price returns; paper sample begins Jan 1957. First walk-forward fit ends Dec 1984; OOS begins Jan 1985. No costs, cash return is zero, and data extends beyond paper's May 2020 endpoint.
- Deviations: paper's R `hsmm` maximum-likelihood estimator is not ported; this Python implementation uses Gaussian-mixture initialization + segmental hard-EM and is labeled a reconstruction. Five states are fixed rather than reselecting 2–7 each refit. State-role mapping is based on fitted mean/volatility ordering. It must be evaluated for label stability and benchmark parity before promotion.
- Added focused tests for duration probabilities, segment encoding, state mapping, normalized causal filtered probabilities, future-perturbation causality, and long-only fully invested weights. Test fixture transition matrix is normalized because published probabilities are rounded. Tests are committed but not run; Actions/CI is not relied upon due suspected billing blockage.
- Spec: `research/hunts/zakamulin_3678004_five_state_hsmm_spec.md`. No performance results claimed yet.


#### SSRN 3678004 implementation corrections (2026-11-29)

- The 2023 published article abstract confirms an OOS five-state asset-allocation strategy compared with a two-state strategy and buy-and-hold. The accessible 2020 preprint/publisher preview does not expose the exact portfolio-weight rule. The code's allocation formulas are therefore labeled research adaptations pending access to the full 2023 text; do not attribute those formulas to Zakamulin.
- Corrected portfolio accounting to use the Shiller monthly price/dividend/rate cache: price log returns for HSMM observations, `(P + D/12)/P.shift(1) - 1` for the market total-return proxy, and annualized Shiller Rate / 1200 for cash. This is still a transparent proxy, not the paper's Yahoo ^GSPC / exact total-return source.
- Added a two-state Poisson HSMM bull-probability comparator alongside the five-state variants and buy-and-hold. The spec and literature catalog were updated. No metrics are claimed until the code and tests can be executed.


- **Cash proxy correction:** Shiller's `Rate` field is a long-term interest-rate series, not a 3-month T-bill return. The strategy no longer uses it as cash. Cash is currently a zero-return placeholder, explicitly documented; a matched monthly T-bill series is required before risk-free-relative conclusions.


## New candidate: SSRN 2357881 — unexpected-volatility allocation (2026-11-29)

- Verified title and DOI: Valeriy Zakamulin, “Dynamic Asset Allocation Strategies Based on Unexpected Volatility,” *Journal of Alternative Investments* 16(4), 37–50 (2014), DOI 10.3905/jai.2014.16.4.037.
- Full-text hunt: SSRN marks the article unavailable for download. The University of Agder author page links a research-archive record, but its handle redirects to a current NVA record inaccessible to this retrieval environment. A 2015 UiA master's thesis supervised by Zakamulin documents a related GARCH(1,1)/normal-CDF reconstruction; this is secondary evidence, not the original article.
- CFA Institute digest gives two investable rules: (i) continuous equity weight 50% at mean unexpected volatility, 16% at +1 SD, 84% at -1 SD; (ii) 100% equity when unexpected volatility is below its historical average, otherwise cash. The linear mapping is clip(0.50 - 0.34*z, 0, 1).
- Overlap audit: distinct from strategy_targetvol.py, strategy_fko_voltime.py, and strategy_volmanaged.py. Those scale exposure using total/conditional volatility; this paper conditions on the unexpected component (realized minus expected volatility).
- Added research/sandbox/zakamulin_unexpected_volatility.py with linear and switching digest policies plus a separately labeled thesis-related normal-CDF variant. Expected volatility is currently a 60-month trailing realized-volatility proxy, not the unverified original forecast estimator. Signals are month-end and applied next month; 5bp one-way turnover cost.
- Added tests/test_zakamulin_unexpected_volatility.py for signal arithmetic, monthly realized volatility, bounded weights, causality, current-month exclusion, and next-month execution. Tests have not been run; no performance claim is made.
- Full spec: research/hunts/zakamulin_2357881_unexpected_volatility_spec.md. Candidate remains sandbox-only pending original article access and validation.


## New candidate implementation — Zakamulin (2023) lag-5 predictability

- Source: “A New Predictability Pattern in the US Stock Market Returns,” *The Journal of Portfolio Management* 49(3), 169–183 (2023), DOI 10.3905/jpm.2022.1.437. The public abstract reports monthly market return predictability from the return five months earlier, with effects varying by calendar month and strongest in large/growth portfolios.
- Full-text limitation: the journal full text and exact regression/trading-portfolio equations were not available in this pass. This implementation is explicitly a paper-inspired adaptation, not a paper replication.
- Added `research/sandbox/zakamulin_lag5_predictability.py`: expanding OLS on SPY monthly returns using lag-5 return; pooled and calendar-month-specific estimation; positive forecast = 100% SPY, otherwise BIL; 5bp one-way turnover cost; SPY buy-and-hold comparator. Each forecast for month t uses only data known at t-1.
- Added `tests/test_zakamulin_lag5_predictability.py` for lag indexing, future-perturbation causality, calendar-month isolation, bounded exposure, and metric sanity.
- Spec: `research/hunts/zakamulin_lag5_predictability_spec.md`. No backtest results claimed yet; not eligible for production registry or paper-algorithm map until full-text reconciliation and local validation.
- Primary record: https://nva.sikt.no/registration/0198cc8f77a8-90fb4f88-3d56-4742-a63a-adb1dec3e2b6

### SSRN 5539560 — twelve-universe empirical run completed (2026-11-29)

- Main-branch workflow `46298572420` completed successfully: focused parser/allocator/backtest tests passed; all 12 exact monthly French value-weighted panels were built/reused; the full 12-universe OOS run (July 1973–December 2024, 618 monthly observations per complete series) and artifact upload completed.
- The paper's selected `theta=25` gives cross-dataset median annualized Sharpe **0.6148**, close to the paper's **0.61**. The paper's median Sharpe benchmarks are also closely tracked: GMV 0.5684 vs 0.57; MaxDiv 0.5261 vs 0.52; MeanVar 0.5944 vs 0.60; Naive 0.5435 vs 0.54; RP 0.5546 vs 0.55; RRT 0.5534 vs 0.56; VT 0.5752 vs 0.58.
- Material unresolved discrepancy: Softmax average monthly one-way turnover is **7.72%** versus the paper's **3.65%**. Benchmark turnover is much closer (GMV 3.14% vs 3.24%; MaxDiv 2.70% vs 2.70%; Naive 0.81% vs 0.81%; RP 0.82% vs 0.82%). MeanVar is 10.52% vs 8.85%, RRT 0.86% vs 1.01%, VT 1.01% vs 1.46%. Do not call turnover parity achieved.
- Separate January 1931–June 1963 calibration on datasets 1–6 selected `theta=25` as a Sharpe/turnover compromise; theta 10 had the highest average calibration Sharpe (0.7426 vs 0.7206 at theta 25), consistent with the paper's statement that theta=25 is not the pure Sharpe maximum.
- Synchronous stationary-bootstrap p-values (5,000 replicates; implementation choices explicitly documented) for Softmax superiority were: Naive 0.0608, GMV 0.1360, VT 0.1520, RRT 0.0940, RP 0.0860, MeanVar 0.0960, MaxDiv 0.0122. Compare against the paper's reported values with care; bootstrap block length/replicate count are reproducibility assumptions, not source-specified.
- Next: audit the turnover definition and the Sharpe scaling used inside the softmax exponent against the 27-page source. The current implementation calculates annualized rolling Sharpe and drift-aware one-way turnover (half the L1 trade), and benchmark turnover mostly matches. Do not alter the formula merely to force the 3.65% figure. Also retain the documented one-month French RF vs paper's stated 90-day T-bill maturity discrepancy. No transaction costs are deducted from baseline results.
- Artifact: workflow `46298572420`, artifact `zakamulin-5539560-12-universe-backtest`; no production registration.

### SSRN 2612307 — cash-source and sample correction (2026-11-29)

- Full-text review of Section 3 confirms the paper's cash return is a short-term Treasury-bill series: Goyal's T-bill rate for 1920–2014 and a Welch–Goyal conversion of New York commercial-paper rates for 1857–1919. Section 4 applies the month-end signal from t−1 to the market total return or bill return in month t.
- Found and fixed a real data defect in the sandbox: it had been using Shiller's long-term `Rate` field divided by 1200 as if it were a short-term bill return. The strategy now loads the existing `historical_us_rf_monthly.parquet` built by `data/pull_historical_us_rf.py`, which uses the historical CP/NBER/TB3MS source sequence. It fails closed on missing bill observations.
- The equity return remains a Shiller price/dividend proxy rather than the paper's Schwert/Goyal composite. The overlapping sample is now explicitly restricted to Jan 1875–Dec 2014 (the available historical bill series begins Jan 1875), not extended beyond the paper's Dec 2014 endpoint.
- Added cost-aware runner outputs for 0%, 0.10%, 0.25%, and 0.50% one-way turnover costs, with signal flips charged in the next return month; added tests for the cash source, 2014 endpoint, one-month lag, and cost accounting.
- Main commits: strategy correction `ad45bae9` and loader alignment `cb5f6c8f`; focused tests `1da6e38a`; workflow `33e166ef`; specification correction `e7d8bd9f`. Dedicated workflow run should be inspected before claiming tests or backtest success.


### SSRN 2612307 — historical bill/cost workflow passed; 300-shape audit added (2026-11-29)

- Dedicated workflow [46307659403](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46307659403) passed compilation, all focused tests, all 15 window variants, the 0/0.10/0.25/0.50% one-way cost grid, and uploaded `zakamulin-2612307-robust-ma-results`.
- On the public Shiller-price / historical-T-bill proxy sample (Jan 1875–Dec 2014), fixed CV-EMA lambda=0.87 at k=12 produced CAGR 10.41%, annualized excess Sharpe 0.699, MaxDD -46.99%, and mean monthly one-way turnover 10.02% before costs. At 0.10%, 0.25%, and 0.50% one-way costs, CAGR was 10.28%, 10.08%, and 9.75%; Sharpe 0.686, 0.668, and 0.636. These are proxy results, not the paper's original Schwert/Goyal 1860–2014 result.
- Implemented the previously missing paper selection method: 300 shapes (three EMA families × lambda 0.00–0.99), k=4–18, 10-year blocks with 5-year overlap, Sharpe ranks within each block/window, and median rank across the available block/window observations. Source equations: CV-EMA Eq. (38), CC-EMA via P-REMA Eq. (23), and DCM(s,k) Eq. (42); s=floor(k/4). The 30 paper blocks begin Jan 1860, but the public Shiller cache does not cover that first period. The local audit therefore uses the 27 complete blocks Jan 1875–Dec 2014 and explicitly preserves pre-Jan-1875 Shiller price history for signal warm-up.
- New code: `paper_weighting_scheme` and `robust_selection_rankings` in `research/sandbox/zakamulin_robust_moving_average.py`; runner `research/sandbox/run_zakamulin_2612307_robust_selection.py`; tests in `tests/test_zakamulin_robust_moving_average.py`; workflow now runs and uploads both rank CSVs. Commits: `6306c361` (selection functions), `c2f0b3d0` (runner), `7f9c8d74` / `5b001f5e` (tests), `d57d9690` (pre-sample signal warm-up), `be436064` (workflow integration).
- Validation of the newly added full selection grid is **pending**; workflow runs 46313480068 / 46313492624 and subsequent commits were queued at the time of this log update. Do not claim the new ranking result or recovery of CV-EMA 0.87 until the artifact is inspected.
- Next: verify the 300-shape workflow and rank table; compare the local top 10 against paper Table 1 (CV-EMA .87, .88, .89, .90; CC-EMA .99, .73, .79; CV-EMA .86, .91, .85). Then inspect Ouyang workflow and continue the next unimplemented Zakamulin paper.

- Selection implementation audit follow-up: corrected the rank convention to numeric rank 1 = best / 300 = worst (lowest median numeric rank wins), matching the explicit Table 3 definition and reported median values. Exact Sharpe ties now receive deterministic ordinal ranks in candidate order; the degenerate all-cash hump-EMA lambda=0 candidate is retained as the worst Sharpe alternative so every block/window still ranks exactly 300 candidates. New regression checks require unique ranks 1–300. Commits: `6bfacf7f`, `c7c8b99c`, `2831e4ab`, `05f17893`. Latest focused workflow run [46313818398](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46313818398) is queued; do not claim a pass or ranking result yet.

### SSRN 2612307 — 300-shape ranking result audited (2026-11-29)

- The focused full-selection workflow [46313818398](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46313818398) completed successfully and uploaded both the block-rank and median-rank CSVs. It evaluated 300 candidate shapes over 15 windows and 27 available 10-year blocks (405 rank observations per candidate).
- The local ranking does **not** reproduce the paper's selected top shapes. The best local median numeric rank is 51 for convex EMA lambda 0.12 (mean rank 91.11). Convex EMA lambda 0.87, one of the paper's reported selected rules, has median rank 123; lambda 0.88 ranks 130, 0.89 ranks 131, and 0.90 ranks 148. The local top ten are dominated by convex EMA lambdas around 0.06–0.16, not the paper's CV-EMA .87/.88/.89/.90 and CC-EMA .99/.73/.79.
- Therefore the workflow pass proves code/test execution, **not** paper-table parity. The current sample omits the first three 10-year blocks (1860/1865/1870) because the public Shiller input starts in 1875, and uses a Shiller price/dividend proxy instead of the paper's stitched Schwert/Goyal series. The median-rank aggregation and exact weighting-shape definitions also require a fresh source-paper audit before changing formulas. Keep the implementation sandbox-only; do not call the selected lambda recovered.

### SSRN 1951931 — monthly forecasting replication advanced (2026-11-29)

- The dedicated workflow [46335646822](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46335646822) completed successfully after correcting the initial forecast boundary and adding the paper's Henriksson–Merton statistic plus monthly Table 5/6 regression outputs.
- The paper's initial estimation period is 240 calendar months (Jan-1927–Dec-1946) and first OOS forecast is Jan-1947. French MOM begins Jan-1927, so only the lagged MOM value for the first calendar month (Dec-1926) is unavailable. The runner now retains the full calendar window, explicitly records the one missing MOM boundary cell, and uses 239 complete observations for the first AIC fit rather than imputing a value or shifting the OOS start. The next fit has 240 complete observations. OOS now contains 768 forecasts, Jan-1947–Dec-2010.
- Forecast diagnostics: MSFE-R 1.02197 vs paper Table 4 1.038; HM-S 1.13663 vs 1.159; OOS R-squared vs historical mean 2.15% vs approximately 3.66%; correlation 0.1746, RMSE 2.8204 percentage points, directional accuracy 56.64%. Paper bootstrap p-values are not yet reproduced.
- Buy-and-hold monthly Sharpe ratios are close to Table 5: S1 0.135 vs 0.13, S2 0.128 vs 0.13, S3 0.142 vs 0.14, S4 0.141 vs 0.14, S5 0.147 vs 0.15, S10 0.131 vs 0.13. Active S1-S10 through S5-S10 monthly Sharpe ratios are 0.196/0.171/0.177/0.173/0.176 vs paper Table 6 0.21/0.19/0.19/0.18/0.19. S1-S10 CAPM/FF/FFC monthly alphas are 0.439%/0.331%/0.365% vs paper about 0.50%/0.39%/0.46%. The active results are close but somewhat lower.
- Gross S1-S10 active proxy result: CAGR 16.61%, annualized Sharpe 0.680, MaxDD -56.04%; after the 0.5% round-trip switch cost: CAGR 13.78%, Sharpe 0.548, MaxDD -57.97%. These are proxy results, not claims of paper-table parity.
- Remaining blockers/deviations: TBL is French one-month RF instead of Ibbotson T-bill returns; TRM is Shiller long-term Rate minus French RF instead of the paper's exact 30-year yield spread; Table 4 bootstrap inference, quarterly/semiannual/annual horizons, and later transaction-cost tables are not yet implemented. The quadratic TM gamma was rescaled to decimal-return units in a follow-up commit; verify the next artifact before quoting its final coefficient values.
- Next: complete the monthly data-vintage audit and implement the remaining forecast horizons / bootstrap only after the exact predictor sources are resolved. Do not mark the full 1951931 paper complete yet.


## SSRN 6376479 — cost-aware U.S. market validation (2026-11-29)

- Added `research/sandbox/zakamulin_6376479_cost_validation.py` and `tests/test_zakamulin_6376479_cost_validation.py`.
- Extended `.github/workflows/zakamulin-6376479-market.yml` to compile, run focused tests, execute the paper U.S. market replication and a cost grid, and upload the CSV output.
- Cost grid: 8 paper training cutoffs (1968, 1973, 1978, 1983, 1988, 1993, 1998, 2003); 2-/4-state OPT and matching TSM/DSM; 0, 5, 10, 25, 50 bps one-way costs.
- Cost accounting: one-way risky-weight turnover versus prior holdings after market/RF drift; OOS portfolio starts in cash; the prior-month regime signal is applied to the next month's return; costs are deducted at rebalance. Gross paper Sharpe and net investor metrics are reported separately.
- Dedicated GitHub Actions run [46355595191](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46355595191) completed successfully. Compile, focused tests, market replication, cost grid, and artifact upload all passed. Artifact: `zakamulin-6376479-us-market-results`.
- Median across the eight cutoff-level results (not pooled): 2-state OPT net CAGR / net excess Sharpe at 0, 5, 25, 50 bp = 10.23% / 0.599; 10.19% / 0.596; 10.02% / 0.584; 9.81% / 0.570. 4-state OPT = 8.99% / 0.641; 8.80% / 0.622; 8.06% / 0.540; 7.13% / 0.456. Median annual one-way turnover is 0.75x for 2-state OPT and 3.24x for 4-state OPT.
- 1968 cutoff: 2-state OPT 10.11% CAGR / 0.502 Sharpe / -24.56% MaxDD gross-cost-free; at 25 bp, 9.90% / 0.486 / -24.73%. 4-state OPT: 9.92% / 0.572 / -18.20%; at 25 bp, 9.30% / 0.514 / -19.52%.
- **Still not promotion-ready:** at the 1968 cutoff, paper vs replicated gross Sharpe remains 2-state OPT 0.559 vs 0.502, TSM 0.413 vs 0.300, 4-state OPT 0.625 vs 0.572, DSM 0.504 vs 0.449. Resolve data vintage/return convention and benchmark alignment; cost model still excludes market-specific spread, impact, borrow/financing and execution microstructure. Do not tune to published Sharpe.

### SSRN 6376479 — regime-convention audit and benchmark gate (2026-11-30)

- Added diagnostic comparison of trailing 12-month compounded simple returns (canonical), arithmetic sums (sensitivity only), and log-compounded returns (same sign classification as simple compounding for valid simple returns). The arithmetic-sum unit-test fixture was corrected because the first chosen alternating sequence did not change the regime label.
- No production strategy rule was altered. The paper's word "cumulative" supports compounded simple returns; do not select the arithmetic-sum variant merely because its results happen to approach the paper.
- The new diagnostic workflow is configured, but this session's GitHub connector did not expose a workflow-dispatch/run-list action, so no diagnostic run or result is claimed. The remaining 1968-cutoff Sharpe differences still require a source-level benchmark, data-vintage, and return-alignment audit.

### SSRN 7318318 — ten-dataset transaction-cost validation (2026-11-30)

- Added `research/sandbox/zakamulin_7318318_cost_validation.py` for all ten paper datasets and all ten variants at 0, 5, 10, 25, and 50 bps one-way.
- Drift-aware turnover compares each decision-date target with prior holdings after marking them to the intervening month's total returns. The cost is applied before the following month's return; this preserves the paper's t-to-t+1 execution lag.
- Net Sharpe uses annualized mean excess return divided by annualized total-return volatility, consistent with the 7318318 paper. Per-dataset results are retained; summary medians are not pooled portfolio results.
- Added focused turnover tests and integrated the cost grid into `.github/workflows/zakamulin-7318318-ten-dataset.yml`. The next gate is to inspect the workflow artifact, verify cost monotonicity and turnover behavior across every dataset, and then perform subperiod / data-vintage robustness. No cost-adjusted performance result is claimed until that run completes.


### SSRN 7318318 — fail-closed turnover data handling (2026-11-30)

The drift-aware cost validator previously could silently skip a missing return for a nonzero prior holding during portfolio drift. It now fails closed for missing/non-finite held-asset returns while safely ignoring missing returns on zero-weight assets; focused regression tests cover both behaviors. This hardens data integrity only and does not change strategy signals or performance claims. Await the next workflow artifact for execution verification.


### SSRN 6376479 — regime-convention artifact inspected (2026-11-30)

- The corrected U.S. market workflow [46459931556](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46459931556) completed successfully on commit `62c244a`; its artifact `zakamulin-6376479-us-market-results` was downloaded and inspected. It contains 32 paper-table OOS rows, 96 regime-convention audit rows, 96 fitted-weight rows, and 160 cost-grid rows.
- At the 1968 training cutoff, the arithmetic-sum trailing-12-month regime convention reproduces the paper's published results closely: 2-state OPT Sharpe 0.5583 vs 0.559, 2-state TSM 0.4128 vs 0.413, 4-state OPT 0.6242 vs 0.625, and 4-state DSM 0.5035 vs 0.504. The fitted OPT regime weights also align: 2-state bear 0.0523 vs 0.05; 4-state correction 0.6084 vs 0.61, bear 0.0072 vs 0.01, rebound 0.0893 vs 0.09.
- By contrast, compounded-simple/log regimes produce 0.5018 / 0.3000 / 0.5723 / 0.4488 Sharpe for those four rows and materially different weights. The arithmetic-sum result is not being adopted solely because it matches: the remaining source-level gate is to confirm that the paper's exact regime equation defines cumulative excess return as the arithmetic sum of monthly excess returns. Until that equation is checked, the production convention remains unchanged and the audit is diagnostic only.
- The 4-state DSM convex-mixing bounds correction and its regression test are included in this successful workflow. The artifact still shows the benchmark weight outputs, but it does not itself close the broader data-vintage / transaction-cost gates. Do not mark SSRN 6376479 READY.


## SSRN 6376479 — arithmetic-sum regime convention and focused U.S. replication verified (2026-12-02)

- The source PDF defines SLOW as the asset's trailing 12-month cumulative excess return and FAST as the most recent month's excess return. It does not print an explicit simple-compounding formula for the SLOW aggregation. The paper's Table 2 and Table 5 calibration provides a strong convention check: the arithmetic sum of the twelve monthly excess returns reproduces the reported Sharpe ratios and regime-optimal weights to rounding, while compounded-simple/log returns do not. The operational implementation therefore uses the arithmetic sum, with this wording/aggregation ambiguity retained explicitly rather than presented as an unambiguous printed equation.
- The four-state DSM benchmark now optimizes its two convex mixing coefficients on [0,1]; the transformation maps them to signed Correction/Rebound exposures in [-1,1], while Bull and Bear stay +1 and -1. Boundary and transformation tests are included.
- Dedicated workflow [46789542433](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46789542433) passed on commit `9b709c75beb6ecaf3bfdea392a09a73067e88710`: 23 focused tests passed; paper U.S. market tables, cost grid, and convention audit all completed; artifact `zakamulin-6376479-us-market-results` was downloaded and inspected.
- 1968 cutoff parity: Table 2 TSM **0.4128 vs 0.413**; OPT **0.5583 vs 0.559**, with Bear weight **0.0523 vs 0.05**. Table 5 DSM **0.5035 vs 0.504**; OPT **0.6242 vs 0.625**, with weights **(1.000, 0.6084, 0.0072, 0.0893)** vs paper **(1.00, 0.61, 0.01, 0.09)**. All eight paper training cutoffs were rerun.
- Cost grid: 8 fixed training cutoffs × 2/4-state OPT and TSM/DSM × 5 one-way costs (0/5/10/25/50 bp), with drift-aware one-way turnover. At 10 bp, median across cutoffs: 2-state OPT CAGR/Sharpe/MaxDD **11.10% / 0.6495 / -22.41%**; 2-state TSM **9.92% / 0.4734 / -39.60%**; 4-state OPT **9.26% / 0.6584 / -17.39%**; 4-state DSM **9.47% / 0.5083 / -34.28%**. These are cutoff-level medians, not pooled returns.
- **Status:** paper-specific U.S. calibration is now verified; 18-dataset aggregation differences and realistic implementation costs (spreads, market impact, financing/borrow, execution) remain open. Research-only; no production promotion.

## SSRN 2209048 — source audit; next new implementation (2026-12-02)

**Paper:** Valeriy Zakamulin, *Secular Mean Reversion and Long-Run Predictability of the Stock Market*, revision December 18, 2015. Primary PDF: `docs/literature/zakamulin/zakamulin_ssrn_2209048.pdf`.

- Full text reviewed. This is a distinct long-horizon forecasting/allocation model, not a monthly tactical signal. The main return input is annual log real, dividend-adjusted S&P Composite total returns from Shiller, 1871–2011. Shiller's monthly data are sampled at January observations; the final 15-year OOS forecast runs 1997–2011. The paper reports 141 annual returns.
- Mean-reversion model: for each k in 10–20 years, regress the next overlapping k-year log return on the preceding k-year log return, `r[t,t+k] = a(k) + b(k) r[t-k,t] + error`. The paper uses 10,000 random permutations of annual returns to estimate overlap-induced AC1 bias and one-sided significance. For each OOS origin, expand the in-sample period by one year, recompute bias-adjusted AC1(k), select the k with the lowest adjusted AC1, refit the regression at that k, and forecast the next k-year log return. Initial training sample is 1871–1920 (50 years); OOS forecast origins are 1921–1997, with k adapting from 10–20 years (the realized sequence is mostly 10–15 years).
- Forecast comparison includes historical mean, Shiller PE10, price/dividend ratio, and long-term bond yield. Table 5 HM/MR MSPE ratios are **1.35 (p=.01)** over 1921–1997, **0.86 (.38)** over 1921–1959, and **2.14 (.01)** over 1959–1997. The PE10 and PD models also beat HM overall; the long-yield model does not.
- Economic allocation (Section 4.4): annual or 15-year rebalancing; risk aversion γ=5; real risk-free rate assumed zero; volatility forecast uses the historical-mean model. The paper scales the k-year forecast to q years as `forecast_k * q/k`, then sets risky weight `y = (forecast_q - real_rf)/(gamma * forecast_variance_q)`. Table 6 reports annual-rebalance Sharpe **0.42** for MR vs **0.35** HM and an annual fee willingness-to-pay of **46 bp**; with 15-year rebalance, MR Sharpe **0.40** vs **0.35** and fee **47 bp**. These are the paper's long-horizon portfolio evaluations, not monthly timing results.
- Repository overlap audit: `strategy_capevalue.py` is Faber's country CAPE/10-year-reversal proxy; `strategy_olps_meanreversion.py` is daily PAMR/CWMR/OLMAR online portfolio selection; `strategy_kumarmargin.py` is margin-credit/debt timing. None implements this annual long-horizon overlapping-return forecast and recursive k selection. Do not convert it into a monthly CAPE/mean-reversion overlay.
- **Data gate before coding:** the current `data/pull_shiller_sp500_price_monthly.py` only emits P, D, CPI and Rate; the paper requires the real dividend-adjusted total-return series. The repository also contains `data/shiller_ie_monthly.parquet`, but its schema/coverage has not yet been inspected. Verify whether it contains Shiller's `Real Total Return Price` series; otherwise extend the existing Shiller parser to preserve the official column (and validate any P/D reconstruction against it). Do not substitute price-only SPY returns or fabricate missing dividend history.
- **Exact next step:** inspect `data/shiller_ie_monthly.parquet` schema/coverage and the Shiller workbook's real total-return field; reconstruct January 1871–January 2012 levels and confirm the paper's Table 1 annual-return moments (mean **6.28%**, SD **17.14%**, skew **-0.57**, kurtosis **3.41**) before implementing the recursive forecast and annual allocation engine. If these moments cannot be matched from a verified source series, record the data blocker and move to the next unimplemented paper rather than tuning the model.


## SSRN 2209048 full-text review and source-data work — 2026-12-02

- Read the committed 40-page PDF `docs/literature/zakamulin/zakamulin_ssrn_2209048.pdf` from the extracted-text artifact (run [46179806811](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46179806811)). The exact data, overlapping AC1/variance-ratio tests, 10–20-year recursive horizon-selection rule, five forecast models, conservative 10,000-bootstrap MSPE-R inference, and q=1/q=15 allocation experiment are now specified in [the paper-specific implementation spec](zakamulin_2209048_secular_mean_reversion_spec.md).
- Repository search found no exact SSRN 2209048 implementation. Generic CAPE and mean-reversion modules are not substitutes for its recursive bias-adjusted horizon-selection method.
- The first source audit confirmed the cached `data/shiller_ie_monthly.parquet` has P/D/E/CPI only. The official workbook is now served from [shillerdata.com](https://shillerdata.com/) rather than the stale Yale URL. The downloader discovers its rotating workbook URL and reads the named `Data` worksheet.
- The workbook's second-level headers cause pandas to label the official real total-return-price field `Price.1`. The official worksheet layout has been mapped and guarded by its identifying column schema: column J / `Price.1` is Shiller's real dividend-reinvested total-return price. A focused regression test now covers this mapping, missing CAPE cells, and GS10.
- Latest source-data audit run [46792655813](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46792655813) is running against the updated parser. **No source-moment parity or strategy implementation is claimed yet.**
- Next exact step: inspect the run's JSON/annual-return artifact. Require Table 1 counts and moments (1871–2011; 1871–1956; 1926–2011) to match before proceeding. If January-to-January returns do not match, audit the annual `chapt26.xls` convention; do not tune dates to fit. Once source parity passes, implement the recursive MR/HM/PE10/PD/LTY forecast engine and its causality/overlap/bootstrap tests in `research/sandbox/`.


## SSRN 2209048 — source parity and recursive forecast run completed (2026-12-02)

This entry supersedes the earlier note saying the monthly Shiller source audit was still running. The successful paper-specific workflow is [46797819512](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46797819512), artifact `zakamulin-2209048-recursive-forecast-results`.

- Official annual Shiller Chapter 26 `Data` worksheet, `Return` field (column 15), 1871–2011, was used as simple real total returns and converted with `log1p`. The 141 annual observations reproduce Table 1 moments to rounding: 1871–2011 6.2759% mean / 17.1416% SD / -0.5718 skew / 3.4115 Pearson kurtosis; 1871–1956 6.9099% / 17.7624% / -0.4757 / 3.3235; 1926–2011 6.2373% / 18.7738% / -0.5866 / 3.2376. The earlier PPI-based reconstruction hypothesis in the spec was withdrawn; it conflated the old HTML appendix with the actual annual workbook's published Return field.
- The run passed compilation, all 31 focused tests, official annual-panel construction, the 10,000-permutation recursive forecast, and artifact upload. It produced 77 OOS origins (1921–1997), 847 horizon-selection rows, and 480 stratified AC1/VR diagnostics. Selected k counts: 10:13, 12:29, 13:8, 14:12, 15:15.
- The 15–17-year AC1 one-tailed permutation p-values across 1–5 variance bins were 0.0135–0.0321 for 1871–2011, 0.4497–0.7556 for 1871–1956, and 0.0099–0.0387 for 1926–2011. This is directionally consistent with the paper's full-sample and post-1926 long-horizon evidence.
- Table 5 MSPE-R ratios (paper → current): MR 1.35→1.3526, 0.86→0.8793, 2.14→2.1649; PE10 1.44→1.5039, 1.14→1.0378, 1.78→2.2248; PD 1.33→1.1250, 1.38→1.1574, 1.28→1.1003; LTY 0.44→0.4678, 0.37→0.4316, 0.50→0.4983. MR/LTY are close; PE10/PD remain materially discrepant. Do not tune the model to force the table.
- **Status:** recursive forecasting and randomization diagnostics are implemented and validated, but the paper is not complete. Table 5's 10,000-bootstrap p-values/four horizon-sequence methods are not implemented; predictor source/timing differences for PE10 and PD need audit; Table 6's historical-mean volatility estimator is unresolved and only a scalar weight helper exists. Research-only; no production promotion.
- **Exact next paper at the time of this entry:** Zhou et al. (2020), SSRN 2624650. The source has now been extracted and audited, and the first rule engine/tests are committed; see the dated Han-Huang-Zhou progress section below for current validation, data blockers and the next exact action.


## Han, Huang & Zhou (SSRN 2624650) — source audit and first implementation pass (2026-12-02)

- This is the exact next paper named after the successful Zakamulin 2209048 source/forecast run [46797819512](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46797819512). The source PDF was already extracted by [46800287678](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46800287678). The PDF is the March 2019 SSRN draft (first draft January 2015); do not assume it is identical to the later 2021 publication.
- Source audit: stated sample July 1963–December 2016; June formation each year; ten equal-weighted deciles; $5 formation-price floor; eight characteristics BM, GP, OP, AG, IK, NS, AC and NOA. The source text does not specify NYSE breakpoints, the precise share-code/exchange universe, CCM link rules, exact source-data vintage, filing-date field or money-market series. These remain explicit data questions, not assumptions.
- Dynamic rules read from Section 2 / Appendix A: (1) previous-month daily spread variance scaled as 21/D times the sum of squared daily returns, target 12% annual volatility; (2) rolling 60-month CAPM alpha, MA(2) minus MA(12); (3) daily closing-price MA(50) minus MA(200), sampled month-end. A negative signal exits a long stock to the money market; a positive signal covers a short stock. Month-m signals affect month m+1 only.
- Appendix A formulas are recorded in `docs/research/han_huang_zhou_2020_anomalies_enhanced_rule_sheet.md`. The engine already implemented all eight characteristics and the three dynamic methods. Review found BM and OP did not exclude negative book equity, despite Appendix A explicitly requiring missing/negative book-value deletion. Fixed this by masking BM/OP when book equity is nonpositive and added a regression test.
- Files added/changed:
  - Engine `research/sandbox/han_huang_zhou_2020_anomalies_enhanced.py`: `bb12860ebc1c349e8c8ff8fdbac33460a1f0da86` (engine), `6ea48be62762c5dec7f09fa8ad38e31f0d64a8d3` (formation snapshots/spread), `85071da89af603a00df2e6c69af6bc20cfa85c3f` (input/denominator hardening), `f299720203519849e5b87ec5f6bba8954a14a0e2` (Ruff import correction), `111a45c3279bf2a29756497b7f838a3327afd2c3` (nonpositive book-equity exclusion).
  - Focused tests `tests/test_han_huang_zhou_2020_anomalies_enhanced.py`: `9572e4c29cabffa725b7847bbed2bd0683ecdf74` (initial tests), `5a4b07933845b5c6dd813d4a37a50660ceb62440` (nonpositive book-equity regression), `c2a1bd2de6b21781773ac6b78e84d962859a6b33` (formatting), `d93815fc786b43a6198d9db8e42b86b70b12ac22` (missing-book-equity case), and `94993dacc4628ea115ccc5319041b5f96ca93472` (fixture correction). The 11 test functions now assert that positive book equity produces BM/OP values while negative and missing book equity are excluded.
  - Rule sheet commit: `d548c8eaabf3fec812f5ca8bac95757defb355f9`; implementation spec commit: `35f78c14ab4b64d2f763ed8e65f23c76c131b61a`; focused workflow commit: `14621b78ea6509dc899a4a2b107c7beea7b36aba`; inventory row commit: `3780cd17c8785fe76751320151d4419ee3f4b192`.
- Validation limits:
  - The dedicated workflow `.github/workflows/test-han-huang-zhou-2020.yml` now runs Ruff lint, Ruff format check and the 11 focused tests on manual dispatch or relevant main-branch pushes. It has not run in this turn.
  - The repository's existing `.github/workflows/ci.yml` does not include this test file; its generic unit step runs only `tests/test_indicators.py`.
  - Pre-fix code-quality run [46946791122](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46946791122) failed on Ruff I001 in the new module. The import block was simplified in `f299720`, but there is no Actions run for that correction or subsequent commits.
  - CI run [46946791125](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46946791125) failed in unrelated `tests/test_bestfolio_weird_portfolio.py::test_annual_rebalance_drifts_then_resets_on_day_252`: the test called `step()` directly without the normal `init_step()` lifecycle, leaving `last_rebalance` unset. Fixed the test fixture by calling `algo.init_step(None)` before direct `step()` calls in commit `3f9baab2d719ca9fbf6c6390a610ffc8ac52fa57`; no rerun is associated with that commit yet. The Han-Huang-Zhou tests were not part of that workflow's configured test list. Do not attribute that failure to this paper.
  - GitHub API branch state was inspected; the engine/workflow code head at the validation point was `14621b78ea6509dc899a4a2b107c7beea7b36aba`, followed by inventory and progress-log documentation commits `3780cd17c8785fe76751320151d4419ee3f4b192` and `55ca0b6d5695e414e2e2368e16aef844c1a55d6e`. No local clone/worktree is mounted in this run, so uncommitted local changes cannot be inspected. Subsequent follow-up commits: Ouyang data audit `a1912a479dd767a7b6ea8627fdabf99e59b88dd2`; Zakamulin 2612307 result update `8223fa4c8ee793c90ab5757054d9f4057895d787`; inventory correction `655fac254ea74c3d31d698ffa5300ae22dfd409f`; unrelated CI test-fixture correction `3f9baab2d719ca9fbf6c6390a610ffc8ac52fa57`. Subsequent focused-test commits `c2a1bd2de6b21781773ac6b78e84d962859a6b33`, `d93815fc786b43a6198d9db8e42b86b70b12ac22` and `94993dacc4628ea115ccc5319041b5f96ca93472` refine the book-equity regression fixture; none has an associated Actions run yet.
- Data status: the public `data/` directory contains French factor/industry data and market price caches but no CRSP/Compustat/CCM stock-level panel; no `data_cache/` directory is present. A French industry/factor proxy is not the paper's eight stock-level anomaly universe. The current engine requires pre-linked PERMNO inputs and an explicit `accepted_date`/`available_date` guard (a conservative convention, not a source-specified paper parameter). Missing held-stock returns fail closed; explicit delisting-to-cash logic is not yet implemented.
- Paper-reported reference averages are 0.65% monthly original, 1.11% volatility-managed, 1.14% alpha-managed and 1.24% trend-managed, with a 0.59 percentage-point trend improvement. These are comparison targets only; no local performance metrics or table match are claimed.
- Priority cross-check: Ouyang 6959079 remains data-blocked after [46335775739](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46335775739) failed on French -99.99/missing sentinel observations. Zakamulin 2612307's full 300-candidate workflow [46313818398](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46313818398) passed execution but did **not** recover the paper's selected shapes (local best median rank 51 at CV-EMA 0.12; paper's CV-EMA 0.87 ranks 123); the sample still lacks 1860/1865/1870 blocks and uses a Shiller proxy instead of the paper's stitched Schwert/Goyal series. Zakamulin 2209048's recursive forecast run [46797819512](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46797819512) passed source parity and 31 focused tests but remains partial because PE10/PD Table 5, bootstrap inference and Table 6 allocation are not fully matched. The progress logs therefore correctly moved to 2624650; Ouyang and 2612307 remain unresolved but are not the next paper in this sequence.
- **Exact next action:** do not run a French proxy. Build a fail-closed adapter for a verified author/WRDS export: CRSP daily/monthly prices and returns including delisting metadata, annual Compustat items, CCM link history and source provenance. Add link-date, delisting-to-cash and sample-boundary tests. If licensed/author data cannot be obtained, keep the paper at the pure-logic partial-reconstruction stage; then implement turnover/cost Table 7 and factor/robustness tables only after data parity is established.


## Han, Huang & Zhou 2624650 — focused-test fixture follow-up (2026-12-03)

- Inspected failed dedicated run [47006776831](https://github.com/maulinb/taa-strategy-library-public/actions/runs/47006776831). Ruff lint and format both passed; 17 of 18 tests passed. The remaining failure was the late-publication branch in `test_annual_characteristics_use_only_statements_available_by_june`: the fixture deliberately moved every current-year filing to July 1 after the June 30 formation date, so the engine correctly found no eligible current-year annual records and raised its explicit `no annual characteristics could be built` error. The test incorrectly expected an empty DataFrame despite the function's fail-closed contract.
- Corrected only the test expectation in commit `8d24183238048c439e80acaec0a26ac8c43d5341`: the late-filing case now asserts the explicit ValueError. No strategy/data code changed. The workflow configured to run on this test-file push did not appear in the GitHub commit-run lookup at the time of inspection; therefore the correction is **not yet validated by hosted pytest**.
- The prior workflow [47177229643](https://github.com/maulinb/taa-strategy-library-public/actions/runs/47177229643) is the run associated with the preceding fixture correction, but it must not be conflated with commit `8d24183`.
- Status remains **PARTIAL / DATA_BLOCKED**: pure logic is implemented, but no licensed/author CRSP/Compustat/CCM bundle is present, no empirical backtest or reported-table match is claimed, and the CCM adapter has only synthetic contract fixtures.
- Exact next action: obtain a dedicated focused-workflow result for `8d24183` (or a later commit containing the same test change); if all tests pass, record the pure-logic/schema contract as validated while retaining DATA_BLOCKED. Then proceed to the next unimplemented readable Zhou/Zakamulin primary PDF, after comparing its methods against the repository inventory and strategy tree. Do not fabricate stock-level data or substitute French proxies.


## Next distinct Zhou paper triage — Gao, Han, Li & Zhou (2018), Market Intraday Momentum (SSRN 2440866) — 2026-12-03

- The preceding Han-Huang-Zhou 2624650 test failure has been diagnosed and corrected in test-only commit `8d24183238048c439e80acaec0a26ac8c43d5341`; hosted validation for that exact commit was not yet visible. Its licensed CRSP/Compustat/CCM data blocker is documented above, so research moved to a separate source rather than inventing stock data.
- Located the downloaded primary PDF `docs/literature/ssrn-2440866.pdf` and cross-checked the 2017 current SSRN manuscript/2018 JFE publication. Primary source: [SSRN 2440866](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2440866); accessible manuscript copy: https://www.smallake.kr/wp-content/uploads/2015/01/SSRN-id2440866.pdf. This is a distinct intraday signal, not the library's daily/monthly TSMOM modules.
- Paper method: use 13 consecutive 30-minute SPY returns from 9:30 a.m. to 4:00 p.m. ET; the first interval's starting price is the previous trading day's 4:00 p.m. close, so (r_{1,t}) includes overnight information. The last interval is (r_{13,t}), and the penultimate interval is (r_{12,t}). The central predictive regression is (r_{13,t}=\alpha+\beta_1r_{1,t}+\epsilon_t), with a combined (r_1,r_{12}) specification. First-interval realized volatility is calculated from 30 one-minute returns and annualized. Trading test takes +1 exposure to the final half-hour when the chosen signal is positive and -1 otherwise, closes at the 4:00 p.m. close; (r_1\)-only payoff is (r_{13}) if (r_1>0), else (-r_{13}). The paper also reports a mean-variance investor utility comparison.
- Reported reference points in the reviewed 2014/2017 manuscript: full-sample predictive (R^2) 1.6% for (r_1) alone and 2.6% for (r_1+r_{12}); OOS (R^2) 1.7% and 2.53%; certainty-equivalent annual returns 6.35% and 6.44% for risk aversion 5. The abstract's main sample is SPY 1993–2013; the manuscript's data section describes TAQ high-frequency trades and excludes days below 500 trades. Exact publication-version table values should be checked against the June 2017 SSRN manuscript before implementation sign-off.
- Repository overlap audit: no dedicated `2440866` strategy/test module was found; existing daily/monthly TSMOM algorithms do not encode prior-close-to-10:00 and final-half-hour timing. However, the required input is not ordinary 30-minute OHLC alone for the volatility/500-trade screens: the source uses trade-level TAQ data and 1-minute prices/returns. No matching TAQ/one-minute/30-minute SPY data bundle was found in the public repository tree. Current daily SPY cache is not a valid substitute.
- **Status: SOURCE REVIEWED / DATA BLOCKED / NOT IMPLEMENTED.** Do not build a strategy from daily bars or approximate the intraday returns. Next exact step is to locate a verified licensed/author TAQ export or a provider's complete SPY 1-minute history with volume/trade-count fields, confirm timestamps, regular-session calendar, split/dividend adjustment and coverage from 1993–2013, then implement the 13-interval constructor, 30 one-minute realized-volatility calculation, recursive OOS forecasts and long/short final-half-hour rule with timing tests. If unavailable, continue to the next downloaded full-text paper rather than synthesize the missing data.


## Next downloaded paper — Detzel, Liu, Strauss, Zhou & Zhu (2021), Bitcoin price/MA timing (SSRN 3115846) — 2026-12-03

- After documenting the TAQ data gate for Gao et al. (2018), selected this downloaded paper because the repository already contains a Bitcoin daily spot cache and the paper specifies a genuine long/cash strategy distinct from existing BTC regime/rotation systems.
- Read the January 29, 2020 primary manuscript from the authors' WUSTL-hosted PDF: https://apps.olin.wustl.edu/faculty/liuh/Papers/Bitcoin_Predictability.pdf (also available as the repository's `docs/literature/ssrn-3115846.pdf`). Added source-faithful rule sheet `docs/research/detzel_liu_strauss_zhou_zhu_2021_bitcoin_ta_rule_sheet.md` in commit `994380f`.
- Exact empirical core: log price minus equal-weighted trailing moving average of log prices, horizons 1/2/4/10/20 weeks; for Bitcoin use seven calendar observations per week. Long BTC only when this predictor is strictly positive; otherwise hold the risk-free asset. Signal at t earns t+1. OOS forecasting uses expanding windows; the MEAN forecast is the equal-weight average across the five MA horizons. Conditional-variance regression uses EWMA variance σ²_t=0.94σ²_(t-1)+0.06r²_t with initial variance from 2010-07-28–2010-12-05.
- Reported paper Bitcoin sample 2010-12-06–2018-06-30; buy-and-hold Sharpe 1.8, MA strategy Sharpe 2.0–2.5, MA MaxDD 64.4%–77.9% vs buy-and-hold 89.5%; MA Sharpe gains 0.2–0.6. Paper reports $1 grows to $33,617 buy-and-hold and about $148,549 for MA(2). These are paper targets, not repository results.
- Overlap audit: `strategy_btcregime.py` uses BTC to gate QQQ/SHY; `strategy_goldbtc_dualmom.py` rotates gold/BTC. Neither is this five-horizon log-price/MA long-BTC/risk-free family. Existing generic daily trend rules are not a faithful substitute.
- Data blocker: `data/crypto_spot_cache.csv` starts 2014-09-17, so it cannot reproduce the full 2010–2018 paper sample or first-half results. The exact daily risk-free series and timestamp/vintage alignment also remain unverified. Do not assume zero cash return, fill missing pre-2014 BTC, or present a post-2014 diagnostic as paper replication.
- **Status: SOURCE REVIEWED / RULE SHEET COMMITTED / STRATEGY NOT YET IMPLEMENTED / FULL PAPER PARITY DATA-BLOCKED.** Exact next step: inspect available RF caches and provenance; determine whether a verified daily cash series and a second source can recover 2010–2014 BTC closes. If no defensible pre-2014 BTC source is available, implement only an explicitly labeled 2014+ diagnostic strategy after the RF convention is resolved, with causal lag and five-horizon tests; do not claim original-sample parity. Then continue to the next unimplemented downloaded paper.


### 2026-12-03 — Detzel et al. Bitcoin data-source correction

A second pass through the primary manuscript's data section corrected the initial data note: the paper explicitly uses daily risk-free rates from the Kenneth French data library and carries the most recently available one-day RF observation over Bitcoin weekends. It uses CoinDesk BTC prices: a Mt. Gox price before 2013-07-01 and an average of large/high-volume/high-liquidity exchanges thereafter. The repository has `data/french_rf_daily.parquet` as a candidate RF source, but its exact schema/coverage and alignment have not yet been verified. The current BTC cache still begins 2014-09-17, so the 2010–2014 source-history gap remains the main obstacle. Rule sheet corrected in commit `30eb286`. Next exact action: inspect the French daily RF parquet coverage/schema and locate a verified CoinDesk historical BTC series; only then implement the long/cash MA family with weekend carry-forward and paper-sample parity tests.


### 2026-12-04 — Detzel et al. Bitcoin source/RF audit continuation

- Re-read the primary January 29, 2020 WUSTL manuscript (repository source: `docs/literature/ssrn-3115846.pdf`; online source: https://apps.olin.wustl.edu/faculty/liuh/Papers/Bitcoin_Predictability.pdf) and the committed rule sheet. The manuscript's data section explicitly says CoinDesk daily BTC prices span **2010-07-18 through 2018-06-30**; before 2013-07-01 the CoinDesk series is Mt. Gox, and from 2013-07-01 it is an average of large/high-volume/high-liquidity exchanges. It explicitly identifies Kenneth French daily RF as the risk-free source. The strategy table's 2010-12-06 start is consistent with a later usable/initialization date, not the beginning of the underlying BTC source history. Do not overwrite that distinction.
- Confirmed on `main` that `data/french_rf_daily.parquet` exists (Git blob SHA `41547e92c177f1620ed91808973a7c5c5c8562bb`; Parquet magic bytes confirmed). The GitHub file connector returned binary/base64 rather than decoded Parquet metadata, and this run has no mounted repository checkout, so schema, date coverage, RF units, and weekend alignment are **not yet verified**. No claims of RF suitability are made.
- Confirmed the existing `data/crypto_spot_cache.csv` begins 2014-09-17. It therefore cannot cover the 2010–2014 CoinDesk/Mt. Gox segment and cannot support original-sample replication. A newly discovered Maketo public daily series starts July 2010 but is not documented as the paper's CoinDesk series; it is not an acceptable silent replacement. CoinDesk's current legacy daily-history documentation describes pagination through historical daily data, but current pricing distinguishes short-history personal access from 10+ year enterprise historical access. Treat a complete licensed CoinDesk vintage (or author-provided file) as the defensible route; do not scrape or relabel another vendor's prices as CoinDesk.
- The two Actions runs associated with the latest main push `ca6a602ed8b54f8c69babb55776589f598ef797d` were cancelled: CI run [47241202876](https://github.com/maulinb/taa-strategy-library-public/actions/runs/47241202876) and Code quality run [47241202841](https://github.com/maulinb/taa-strategy-library-public/actions/runs/47241202841). The Code quality job list shows cancellation before steps ran; this is not a test failure and provides no validation evidence. No code changes were made in this continuation.
- **Exact next action:** in a repository checkout, inspect `data/french_rf_daily.parquet` with PyArrow/Pandas (columns, min/max date, nulls, units, duplicate dates) and trace its builder/source provenance; verify daily RF is carried forward over weekend BTC dates as specified. In parallel, obtain the paper's actual CoinDesk 2010-07-18–2018-06-30 daily close export from the authors or a licensed CoinDesk account and record vintage, timezone/day boundary, and licensing. Only then add a fail-closed data validator and implement the 5-horizon long-BTC/RF strategy with signal-at-t/return-at-t+1 tests. Until then remain SOURCE REVIEWED / DATA BLOCKED; no proxy backtest and no strategy registration.


## 2026-12-04 continuation — Han-Huang-Zhou fixture diagnosis and correction

- Verified general CI run [47400555186](https://github.com/maulinb/taa-strategy-library-public/actions/runs/47400555186) on commit `a8d9b955d669d9b216c9dcfd811f2f9282ffa59e`: all jobs passed, including compile, pure-logic unit tests, import gate, strategy smoke tests, and the existing Zakamulin/Han sandbox suites. This run predates the newest Han-Huang-Zhou test-fixture correction and is not evidence for that correction.
- Reopened the dedicated Han-Huang-Zhou focused failure [47241445878](https://github.com/maulinb/taa-strategy-library-public/actions/runs/47241445878), job log. Ruff lint and formatting passed; pytest reported 17 passed / 1 failed. The failing assertion expected book equity 101 for formation year 2002, but the fixture had mistakenly set `current = (year == 2000)`. The method correctly selects fiscal-year 2001 statements for a June 2002 formation, and therefore correctly returned 91 from the misconfigured fixture. The prior note that the failure was a late-filing expectation mismatch was incorrect; the late-filing assertion itself was not the first failing assertion.
- Corrected only the fixture selector to `current = (year == 2001)` in commit `eb3ab079dc811616d95de1e38c44cbc852e6fc11`. This makes the 2001 fiscal-year row carry the intended current-year values, while 2000 supplies lagged values; the subsequent July 1 filing mutation continues to test exclusion after June 30. No production algorithm code was changed.
- Dedicated focused workflow [47461385816](https://github.com/maulinb/taa-strategy-library-public/actions/runs/47461385816), general CI [47461385774](https://github.com/maulinb/taa-strategy-library-public/actions/runs/47461385774), and Code quality [47461385695](https://github.com/maulinb/taa-strategy-library-public/actions/runs/47461385695) were started for this exact commit. Their final results must be checked before claiming the fix validated.
- Paper status remains **PARTIAL / DATA_BLOCKED**: no licensed/author CRSP/Compustat/CCM bundle, no full empirical result, and no production promotion. The next paper candidate remains Gao et al. (2018) or Detzel et al. (2021) only if their source-specific intraday/Bitcoin data blockers can be resolved; do not create a daily-bar approximation. Detzel's exact CoinDesk 2010-07-18–2018-06-30 history and verified French daily RF remain absent.


## 2026-12-05 — Han-Huang-Zhou validation closeout; Detzel data gate unchanged

- Rechecked current `main`: HEAD is `cba7dc216de09077dbdf2e260fe47b6ee1f54d61` (tracker-only commit following the test fixture correction `eb3ab079dc811616d95de1e38c44cbc852e6fc11`). No uncommitted working tree can be inspected through the GitHub file API; no repository writes were made outside this tracker update.
- The dedicated Han-Huang-Zhou workflow [47461385816](https://github.com/maulinb/taa-strategy-library-public/actions/runs/47461385816) completed successfully. Its job log confirms Ruff lint passed, Ruff format check passed, and **18 focused tests passed in 1.00s**, including the corrected June-formation fiscal-year/publication-date regression and seven data-contract/delisting tests. This closes the previously open fixture-validation step; it does not validate an empirical CRSP/Compustat/CCM replication.
- General CI [47461409726](https://github.com/maulinb/taa-strategy-library-public/actions/runs/47461409726) completed successfully: syntax, dependency audit, secret scan, pure-logic tests, strategy smoke tests (including Zhou sandbox and Zakamulin methodology/timing/cost regressions), import gate, and tier-2 builder validation all passed.
- Code quality [47461409656](https://github.com/maulinb/taa-strategy-library-public/actions/runs/47461409656): full Ruff report and strict changed-file Ruff both passed. The separate non-blocking `prices_daily scan` step failed. Its log reports 915 `prices_daily`-parameter methods, 117 flagged (1 ignored and 116 overridden), then exits 1; the excerpt does not identify a new regression attributable to this research change. Treat as an existing scanner debt item, not as a Han-Huang-Zhou test failure; do not broaden this paper change to modify unrelated strategies.
- Han-Huang-Zhou remains **PARTIAL / EMPIRICAL DATA BLOCKED**. No stock-level result, paper-table comparison, transaction-cost result, or production promotion is claimed.
- Detzel et al. (SSRN 3115846) remains the next source-specific data audit recorded above. The French RF Parquet cannot be inspected with the current GitHub text-file interface, and no repository checkout/runtime is attached to this run; the complete licensed CoinDesk 2010-07-18–2018-06-30 daily source is also absent. Do not code a paper-sample backtest until both data provenance/coverage gates are met.
- **Next precise action:** in a local/attached repository runtime, inspect `data/french_rf_daily.parquet` (schema, min/max date, duplicate dates, nulls, scale/units) and trace the builder; separately obtain the authors' or licensed CoinDesk BTC daily close export with source vintage and UTC/day-boundary metadata. If either gate remains unavailable, preserve the blocked status and move to the next downloaded paper only after recording the reason. Revisit Ouyang 6959079 and Zakamulin 2612307 by their own tracker entries; do not treat this unrelated fixture closeout as progress on either empirical replication.


## 2026-12-07 scheduled continuation — SSRN 6910478 closeout and next-paper selection

- Re-inspected current main tree, the downloaded 48-page primary PDF `docs/literature/zakamulin/zakamulin_2026_does_momentum_time_risk_rather_than_returns_ssrn6910478.pdf`, its paper-specific rule sheet, implementation, tests, and prior full-text audit. The paper is already implemented in `research/sandbox/zakamulin_momentum_risk_timing.py`; no duplicate strategy or code changes are warranted.
- Confirmed the method from the existing full-text extraction/spec: monthly market excess return compounded from daily French Mkt-RF; 12-month momentum is the sum of current and prior 11 monthly excess returns; monthly RV is square root of within-month summed daily squared excess returns; log-GARCH-X forecasts next-month log RV² using lagged log RV², log standardized innovation², momentum and current return; annual expanding re-estimation; initial estimation Jan 1927-Dec 1994 and OOS Jan 1995-Dec 2025. Long-short is sign(M), long-only is 1{M>0}; volatility-timing weight is inverse forecast variance, calibrated to target average exposure and clipped [0,1.5].
- Reconfirmed paper Table 5 OOS annualized mean excess / volatility / Sharpe against recorded local results:

| Variant | Paper mean / vol / Sharpe | Local mean / vol / Sharpe |
|---|---:|---:|
| Buy-and-hold | 9.49% / 15.55% / 0.610 | 9.50% / 15.55% / 0.611 |
| Long-short momentum | 8.60% / 15.59% / 0.551 | 8.60% / 15.59% / 0.552 |
| Long-only momentum | 9.04% / 12.31% / 0.735 | 9.05% / 12.31% / 0.735 |
| Log-GARCH-X volatility timing | 7.18% / 9.48% / 0.757 | 7.20% / 9.48% / 0.759 |

- Verified hosted runs: French-data OOS backtest [46185314200](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46185314200) completed successfully on commit  `c3b2359`; focused strategy tests [46185316271](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46185316271) completed successfully on `3b28b06`. No new test failure or code regression found. Additional CAGR/MaxDD values in the paper spec are repository diagnostics, not Table 5 paper metrics.
- Replication caveats remain explicit: numeric target average exposure is not clearly specified in the paper text reviewed and the implementation uses 1.0; the implementation uses a named z² floor of 1e-8 where the paper does not state a numeric floor. Preserve these as disclosed implementation assumptions, not source facts. Strategy remains in research/sandbox; no production promotion.
- Next paper selected: Zakamulin (2026), “Beyond Current News: A Momentum-Augmented Model of Future Volatility,” SSRN 7116239. Existing `research/sandbox/zakamulin_momentum_augmented_volatility.py` is a forecasting-model replication (BRV, D-BRV, MARV, D-MARV), explicitly not a portfolio strategy. Next exact step: read its downloaded 51-page primary PDF `docs/literature/zakamulin/zakamulin_2026_beyond_current_news_momentum_augmented_volatility_ssrn7116239.pdf` against current model code and focused tests; extract the paper's stated trading/portfolio application (if any) and exact OOS tables. Do not invent an investable strategy if the paper is solely a volatility-forecasting study. Check available daily French size/value/industry caches and missing data requirements, then correct model parity before considering a separate strategy wrapper.


## 2026-12-08 — SSRN 7116239 re-audit and queue reconciliation

- Re-verified remote `main` at HEAD `9288c95fbc6d2934aef68cfe86385a3cf3d78293`. The preceding tracker entry's next action (read the 51-page PDF against the existing forecast code/tests and establish whether the paper specifies a portfolio rule) is now closed by the already-committed full-text audit and validation record in `research/hunts/zakamulin_7116239_momentum_augmented_volatility_spec.md`. The rule sheet explicitly concludes that the paper is a volatility-forecasting study, not a prescribed allocation strategy.
- Rechecked the implementation `research/sandbox/zakamulin_momentum_augmented_volatility.py`: BRV, D-BRV, MARV and D-MARV predictors and recursive one-month-ahead forecast path correspond to the equations and information set recorded in the spec. The 12-month momentum feature is the arithmetic mean of returns from t-11 through t, including month t; downside asymmetry is the negative-innovation indicator times squared innovation; the target is log monthly realized variance at t+1. No source-prescribed position mapping was found. Do not create a portfolio wrapper as part of the paper replication.
- The committed spec records the completed full 21-series validation: 942 OOS origins per series; MSFE model-selection wins D-MARV 16 / MARV 5, matching the paper; MAFE wins 17 / 4, with the Value Hi20 discrepancy retained; market D-MARV adjusted R2 0.5511, RMSE 0.6936, OOS MSFE 0.4756 and MAFE 0.5223. These are previously recorded local run results, not newly recomputed in this audit. The numeric epsilon-squared floor and French FIZ/CIZ vintage transition remain disclosed replication conventions/caveats.
- Latest general CI on this main head passed all seven jobs: [47961173566](https://github.com/maulinb/taa-strategy-library-public/actions/runs/47961173566). The Strategy smoke-tests job explicitly passed its Zhou sandbox tests and Zakamulin methodology, execution-contract, and transaction-cost regression steps. This general CI run is not a new full 21-series forecast run.
- Latest Code quality [47961173431](https://github.com/maulinb/taa-strategy-library-public/actions/runs/47961173431): full Ruff report and strict changed-file Ruff passed. The non-blocking `prices_daily scan` failed on repository-wide scanner debt: 915 methods with a `prices_daily` parameter, 117 flagged (1 ignored, 116 overridden), across 110 files. The log lists pre-existing overrides throughout unrelated strategies (including `strategy_zweig.py`); no 7116239 module is implicated. Do not change unrelated strategy overrides in this paper closeout.
- The previous entry's “next action” is therefore complete. Move to the next unimplemented high-priority Zakamulin shortlist item, SSRN 4282126, *Optimal Trend-Following With Transaction Costs*: first locate and read its committed primary PDF/rule materials, extract the exact objective, signal, estimation/calibration, trading-cost and OOS definitions, and audit overlap with existing cost-aware MA/EMA/TSMOM modules. Do not code from the abstract alone. If the full text or required data is absent, record the precise gate and continue without a proxy.
- Cross-queue status check: Ouyang 6959079 remains implementation/harness committed but full U.S./international French-panel grids are blocked by sentinel/missing observations; Zakamulin 2612307 remains incomplete because the local 300-candidate audit does not recover the paper's selected shapes and the 1860–1874 historical input gap remains. Neither was re-run or overwritten in this continuation.
- Environment limitation: the GitHub connector exposes remote branch/file/workflow state but not a local checkout or local working tree. Consequently no claim is made about uncommitted local changes, and no Parquet cache rebuild or local pytest execution was performed in this run.


## 2026-12-08 scheduled continuation — 7116239 discrepancy audited; 4282126 next

- Downloaded and independently parsed archived artifact from workflow [46267537903](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46267537903), artifact ID 15312034056. It contains 21 French series × 4 forecast models × 942 common OOS origins (1947-06 through 2025-11). This is an artifact re-analysis, not a new full forecast run.
- The 7116239 MAFE win-count discrepancy is only the Value Hi20 near-tie: D-MARV 0.5339018794 vs MARV 0.5339521847, absolute difference 0.0000503053. Both models use the same 942 forecast origins. D-MARV also has lower MSFE on that series. The other three MARV MAFE wins are Size Lo20, Size Qnt2 and Industry Telcm. No model, parameter, date, or score was altered to force 16/5. The difference is too small to imply meaningful economic divergence; retain local 17/4 versus paper 16/5 as a fragile rank-count discrepancy. Exact French vintage and Value Hi20 construction remain the only plausible source-level checks before attempting to resolve it. Full numerical audit is in research/hunts/zakamulin_7116239_momentum_augmented_volatility_spec.md.
- The 7116239 paper is a volatility forecast model, not a source-prescribed portfolio strategy. Its forecasting implementation remains sandbox-only; do not invent an exposure overlay.
- Next paper remains Zakamulin & Giner (2023), SSRN 4282126, Optimal Trend-Following With Transaction Costs. Reopened the existing implementation research/sandbox/zakamulin_transaction_cost_trend.py, focused test coverage and full-text spec research/hunts/zakamulin_4282126_transaction_cost_optimal_trend_spec.md. The module already implements the paper's AR(25) theoretical model, constrained weight optimization, SMA crossover comparator, signal-at-close / next-day execution, and cost-aware historical simulation. It is not a missing-strategy candidate; the unresolved gate is empirical input parity.
- The current data audit explicitly compares value-weighted and equal-weighted French Lo20 daily returns against paper Table 1 (15.46% annual mean, 27.12% annual volatility, 0.79 skew, 1.54 excess kurtosis), but prior runs show neither candidate has yet established parity. Do not select a return series merely because one metric moves closer. The paper's Table 1 small-stock universe, French vintage, daily sample dates, and daily RF source/units must be traced to the exact paper source before interpreting the 1952–2021 backtest.
- Source reference: SSRN full text, 41-page posted/revised paper (20 Nov 2022 / 18 Mar 2023), https://ssrn.com/abstract=4282126; published version, International Review of Financial Analysis 90 (2023), 102928, DOI 10.1016/j.irfa.2023.102928. The article's Table 1 reports the target small-stock/RF moments; see also https://www.scribd.com/document/1015482819/1-s2-0-S1057521923004441-main. No fresh empirical replication or focused test is claimed in this run.
- Exact next step: inspect the pinned December-2024 FIZ size and RF archives' actual date ranges and moments for VW Lo20, EW Lo20, and any broader small-stock portfolios; compare sample dates, missing/sentinel treatment, and RF annualization with the paper's Table 1 notes. If none matches, document the precise universe/vintage gap and proceed to the next distinct paper rather than alter the strategy or substitute a proxy silently.


## 2026-12-09 — SSRN 2612307 historical Treasury-bill correction

- Rechecked the current mainline implementation and the exact next step in the 2612307 specification. The 300-candidate selection code and four-point cost grid already exist; the missing history was not just an equity-data issue. The shared historical_us_rf_monthly.parquet builder was itself inconsistent with the paper's historical cash construction.
- Primary SSRN 2612307 Section 3 states that the sample begins January 1857, Treasury-bill data for 1920–2014 are from Goyal, and 1857–1919 Treasury-bill rates are estimated from New York commercial-paper rates. The related detailed source-data specification reports the regression fitted over January 1920–December 1971: alpha = -0.00039, beta = 0.9156, R-squared = 0.957. FRED's NBER Macrohistory CP series is available from 1857-01.
- Found and corrected a concrete builder defect: data/pull_historical_us_rf.py had hard-coded January 1875 as the first output month and used -0.004 + 0.886 × CP instead of the paper-specific -0.00039 + 0.9156 × CP, with rates converted from percent to decimal. The 1920–1933 NBER Treasury and 1934+ FRED TB3MS segments remain unchanged. The builder now emits January 1857–December 2020 and monthly return = annual yield / 12.
- Added a focused synthetic regression test covering 1857 start, the exact coefficient/units conversion, 1920 and 1934 segment transitions, 1,968 complete monthly observations and no missing cells. The dedicated workflow .github/workflows/zakamulin-2612307.yml is triggered by both changed files; wait for its result before calling this correction validated. No empirical cost-grid or 300-candidate rerun is claimed yet.
- Source citations: primary paper Section 3, https://www.smallake.kr/wp-content/uploads/2016/04/SSRN-id2612307.pdf; detailed data equation in the related full-text source, https://smallake.kr/wp-content/uploads/2016/04/SSRN-id2585056.pdf; FRED/NBER CP source and 1857 date range, https://fred.stlouisfed.org/data/M13002US35620M156NNBR.
- The RF history is now source-corrected, but the market series remains the Shiller proxy rather than the paper's Schwert 1857–1925 / Goyal 1926–2014 splice. Schwert's official data page offers STKDATM.ZIP (January 1802–December 1925) and explicitly prohibits passing the data to others or commercial use without permission. Do not commit or upload the raw archive or restricted derived panel. The paper's 1860, 1865 and 1870 blocks therefore remain unavailable until the licensed source can be handled appropriately; keep the existing 27-block proxy audit and published 30-block paper target separate.
- Ouyang 6959079 remains unchanged: U.S./international French panels still fail closed on missing/sentinel observations. No source data were imputed and no empirical Ouyang results are claimed.


## 2026-12-09 — SSRN 4282126 pinned-FIZ archive and Table 1 audit

- Re-read the archived job log for FIZ workflow 46556421845 (job 142332541313). The December-2024 French FIZ size and daily-factor archives each parsed to 25,901 rows from 1926-07-01 through 2024-12-31. The paper-window intersection 1952-01-02 through 2021-12-31 contains 17,641 daily observations for each tested series; the parser converts French percentage returns to decimals and replaces documented sentinels with NaN before the moments are computed.
- Archived Table 1 audit (annual mean / annual volatility / skew / excess kurtosis):
  - FIZ VW Lo 20: 12.75% / 15.95% / -0.7634 / 13.8513.
  - FIZ EW Lo 20: 22.86% / 13.64% / -0.7527 / 14.7419.
  - FIZ daily RF: 3.98% / 0.19% / 0.8757 / 0.9868.
  - Paper Table 1 targets: small stocks 15.46% / 27.12% / +0.79 / 1.54; RF 4.14% / 3.11% / +0.83 / 0.74.
- The current CIZ-based size/RF panels are similarly nonmatching (VW Lo 20 12.86% / 15.97% / -0.7638 / 13.8400; EW Lo 20 23.27% / 13.65% / -0.7492 / 14.6979; RF 3.95% / 0.20% / +0.8300 / 0.9139). Therefore the FIZ-to-CIZ vintage transition does not explain the source-moment discrepancy. These figures are from the archived workflow log, not a new data build in this run.
- The official French size portfolio description says the portfolios include NYSE, AMEX and NASDAQ stocks but uses NYSE market-equity breakpoints. The paper describes the bottom quintile of the aggregate U.S. stock market but does not make the breakpoint convention sufficiently explicit to reconcile the very different distribution moments. The public data-library page also lists bottom-30/middle-40/top-30, quintile and decile groupings, while the existing builder only extracts the five-quintile block; the raw pinned ZIP's other daily sections have not yet been inspected.
- FIZ workflow 46556421845 completed successfully: 16 focused tests, pinned FIZ build, two-vintage backtest and artifact upload. This validates the parser/backtest workflow, not paper input parity. No source series was selected by closeness and no headline return was promoted as a paper match.
- Sources: official French size construction notes, https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library/det_port_form_sz.html; archived FIZ workflow log and artifact 15443372162; paper Table 1 / data description, https://ssrn.com/abstract=4282126.
- Decision: keep SSRN 4282126's strategy and theoretical model unchanged and research-only. The data gate is now narrowed to exact breakpoint/universe construction and the paper's daily RF definition/source; do not replace VW with EW or tune strategy parameters. The queue proceeds with the independent SSRN 2612307 Treasury-bill source correction recorded above.


## 2026-12-09 — 2612307 post-correction empirical run

- Focused workflow [48374557828](https://github.com/maulinb/taa-strategy-library-public/actions/runs/48374557828) completed successfully after the Treasury-bill correction: 13/13 focused tests passed (8.73s); the source builder rebuilt 1,968 monthly observations from January 1857 to December 2020 (756 CP-regression, 168 NBER Treasury, 1,044 TB3MS).
- All 15 robust-EMA windows and four one-way cost points ran on the public Shiller proxy (January 1875–December 2014). CAGR range: 10.28–11.22% at zero costs; 9.60–10.52% at 0.50% one-way costs. Annualized excess Sharpe range: 0.690–0.797 at zero costs; 0.604–0.722 at 0.50%. These figures are public-proxy results only.
- Full local selection rerun: 300 shapes, 15 windows, 27 complete blocks, 405 rank observations per candidate. Local winner CV-EMA lambda 0.12 has median rank 53 / mean rank 90.980; paper-selected CV-EMA 0.87 has median rank 123 / mean rank 123.277. The prior median rank 51 for lambda 0.12 was from the pre-correction RF build; use the refreshed 53 result. The paper's 30-block, 450-observation audit is still blocked by missing Schwert equity history, not by the bill panel.
- Artifacts: run 48374557828, rank artifact 16317839221, cost metrics artifact 16321035031. The 300-row median-rank CSV was downloaded and independently checked; 0.87 has exactly 405 observations and median rank 123.
- A transient focused-workflow failure (48374390808) was a test expectation/source-label ordering issue, corrected in dd92810. A strict Ruff format failure on the changed builder was fixed in 4c8f50c; strict changed-file Ruff passed in 48374712441. The full Ruff report and prices_daily scan were cancelled, not failed, after supersession. The tracker/spec documentation update is commit 6795aac9df28e8e3eb53ab02da0ca04b0e4fc3a9 and the detailed paper spec now contains the metrics and artifacts.
- Next exact action: obtain authorized local access to Schwert STKDATM.ZIP (1857–1925) and the Goyal monthly S&P price/dividend series (1926–2014); implement a local-only parser/splice without committing or uploading restricted Schwert data; verify capital-gain signal and total-return series against the paper's source definitions; then rerun the 30-block selection and cost grid. Do not tune the 300 candidate definitions to force lambda 0.87.
- Ouyang 6959079 remains unchanged and blocked on missing/sentinel observations in the French U.S. Size/Investment and Asia-Pacific ex-Japan Size/BM/OP panels; no portfolio grids or results were produced.


## 2026-12-09 late update — Schwert 1857 parser and shared test fixture

- Extended the local-only Schwert parser to the paper's January 1857–December 1925 window (828 monthly rows), rather than the prior January 1875–December 1925 slice (612 rows). The source ZIP itself spans 1802–1925. The output remains the git-ignored local cache; no restricted Schwert data were downloaded or uploaded.
- Updated the Schwert synthetic archive fixture and the historical RF fixture to use 1857–1925 and 1857–2020 respectively, with the paper-specific pre-1920 regression. Code/test commits: 405e57c32ce5b2a431d1afa15ec9bdf9e1a214b8, ddaccc6129da79c4d2a75a51ff9c398b804834a1, a2be5e2b7df75bdc3ef4fbf23835847e324bc59a, 5d0f9f4391e2e818a5e39bee0277a96798b82ac6.
- Workflow 48376569685 failed on the old test fixture (expected 1875 start and old -0.004 + 0.886 × CP formula); 2 failed, 25 passed. This run used the pre-fixture-update version. The test fixture has since been updated; do not interpret that failure as a failed parser implementation.
- Added cross-tests to both dedicated workflows: 2612307 workflow now compiles the Schwert parser and runs tests/test_schwert_historical_data.py; 4217513 workflow now runs tests/test_zakamulin_robust_moving_average.py. Workflow commits: cf6a30f7e24d672cebf7147cb961f83c501ccf7c and 5e828fb32a13f2d2748583f60161c9fd4e4f28fa.
- No new Actions run IDs were returned after these changes. The 1857 Schwert parser extension and revised fixtures remain validation pending. Earlier 2612307 run 48374557828 still confirms the RF builder's 13/13 focused tests, cost grid and 300-shape proxy audit, but does not validate the subsequent parser extension.
- Next exact action: trigger workflow_dispatch for 2612307 and 4217513 against latest main; confirm the 828-row Schwert fixture and 1,968-row RF fixture. Then splice authorized local Schwert 1857–1925 data with the public Goyal monthly S&P price/dividend source from 1926–2014. Never commit or upload Schwert data. Ouyang 6959079 remains data-blocked on the French missing/sentinel observations; no imputations or replication results have been added.


## 2026-12-09 — 2612307 validation and 4217513 workflow dependency repair

- Zakamulin 2612307 dedicated workflow [48376998363](https://github.com/maulinb/taa-strategy-library-public/actions/runs/48376998363) completed successfully on commit `cf6a30f7e24d672cebf7147cb961f83c501ccf7c`. The focused suite, including the revised 1857–1925 Schwert parser fixture and historical RF tests, passed; the robust-moving-average selection/cost workflow also completed. This validates the parser/test contracts and public Shiller-proxy run, not the paper's full 1857–2014 market replication. The local-only Schwert source remains prohibited from upload/commit.
- Zakamulin 4217513 workflow [48377006013](https://github.com/maulinb/taa-strategy-library-public/actions/runs/48377006013) failed during pytest collection, before any empirical run. Root cause is workflow dependency omission: the newly added cross-test `tests/test_zakamulin_robust_moving_average.py` imports `algo.py`, which imports `tqdm`; the dedicated workflow installed numpy/pandas/scipy/pyarrow/requests/statsmodels/pytest/xlrd but not tqdm. The 4217513 implementation/test itself was not reached by pytest and no empirical results were generated by this run.
- Fixed only the workflow environment by adding `tqdm` to its pip install line. Commit: `78eaf30ee79fe64e52613fa455d26891a12a66ae`. This change triggers the dedicated workflow again; await that run and inspect its job log/artifact before treating 4217513 as validated. The prior successful 4217513 run [48376736315](https://github.com/maulinb/taa-strategy-library-public/actions/runs/48376736315) predates the Schwert fixture expansion and therefore does not validate the latest fixture.
- Exact next action: verify the newly triggered 4217513 run. If focused tests pass, inspect its empirical output against Tables 4–6 and retain the documented distinction between fixed published NB(4) parameters and independently estimated Pagan–Sossounov calibration. Then return to 4282126's unresolved small-stock universe/breakpoint definition; inspect the full pinned FIZ ZIP's daily portfolio sections and paper Table 1 source notes before changing any return-series selection. Do not infer paper parity from a closer single moment.


## 2026-12-09 late continuation — workflow repair and 4282126 universe lead

- Commit `78eaf30ee79fe64e52613fa455d26891a12a66ae` adds missing `tqdm` to the 4217513 dedicated workflow's install list. The prior run failed during test collection solely because the cross-included robust-MA test imports the shared `Algo` module, which imports tqdm. No algorithm assertion had run. The replacement run [48444060370](https://github.com/maulinb/taa-strategy-library-public/actions/runs/48444060370) is in progress; do not yet claim focused validation or an empirical rerun.
- 2612307 workflow [48376998363](https://github.com/maulinb/taa-strategy-library-public/actions/runs/48376998363) passed after the 1857 Schwert fixture/RF corrections. This validates focused tests and the public Shiller proxy audit only; the authorized 1857–1925 Schwert + 1926–2014 Goyal splice and full 30-block selection remain the exact outstanding 2612307 work. Restricted Schwert data remain local-only.
- Downloaded and inspected the existing 4282126 artifact (workflow 46556421845, artifact 15443372162). It contains the already reported backtest and input-moment CSVs, not raw French archives; therefore it cannot establish the precise source series. The Table 1 gap remains: FIZ VW Lo20 12.75% annual mean / 15.95% vol / -0.763 skew / 13.85 excess kurtosis versus paper 15.46% / 27.12% / +0.79 / 1.54.
- New source-definition lead: paper wording says bottom quintile of all firms in the aggregate U.S. market; standard French size portfolios use NYSE market-equity breakpoints. This makes all-market versus NYSE-only breakpoint construction a plausible explanation for the moment gap, but it is not confirmed. Added this hypothesis and falsifiable next step to `research/hunts/zakamulin_4282126_transaction_cost_optimal_trend_spec.md` (commit `00df2791558f80643e9323cdbda98918e75223b4`). Do not replace VW with EW, and do not claim parity until an authorized all-stock CRSP quintile reproduces all four moments.
- Exact next actions: (1) inspect the current 4217513 workflow [48444060370](https://github.com/maulinb/taa-strategy-library-public/actions/runs/48444060370), fix any actual focused-test failures, then inspect the output artifact against Tables 4–6; (2) inspect FIZ archive documentation for breakpoint alternatives; if none exist, record that a licensed CRSP all-stock construction is required and move to the next unblocked paper; (3) keep 4282126 and 2612307 research-only until their source-data gates are closed.


## 2026-12-10 — 4217513 workflow dependency diagnosis

Run 48444060370 failed during pytest collection because the shared robust-MA test imports the root Algo stack. The first traceback identified missing `cvxopt`; commit `1e3dd6043e1922488ae74534479fed2672c452b3` added it. The replacement run 48616262044 then exposed the next missing shared import, `pandas_datareader.data.DataReader`, from `utils.py`; no strategy assertions ran and the empirical step was skipped. Commit `fc6865ba921ff4862fe528dde108a59aeb56941f` adds `pandas-datareader` to the 4217513 workflow install line. The 2612307 workflow 48376998363 remains passed for its parser fixtures and public-proxy audit. Next: inspect the push-triggered run for fc6865ba; only after focused tests pass should the 4217513 empirical output be compared with Tables 4–6. The full Schwert/Goyal 1857–2014 source splice and 2612307 30-block audit remain blocked on authorized Schwert source data. Ouyang 6959079 remains blocked on missing/sentinel French cells; no imputations or portfolio results are claimed.


## 2026-12-10 — 4217513 focused validation and U.S. OOS artifact audit

- Latest push-triggered workflow [48616501511](https://github.com/maulinb/taa-strategy-library-public/actions/runs/48616501511) on commit `fc6865ba921ff4862fe528dde108a59aeb56941f` completed successfully. The dedicated empirical-us job passed dependency installation, compilation, the focused mathematical/causality test step, theoretical/frozen-weight U.S. OOS execution, and results-only artifact upload. This closes the earlier pytest-collection blocker caused by missing `cvxopt` and `pandas-datareader`; broad CI and Code Quality were cancelled, not failed.
- Downloaded and inspected artifact 16439097738 (`zakamulin-4217513-us-oos-results`). Four frozen OOS strategies, 552 monthly observations (Jan-1975–Dec-2020): buy/hold CAGR 12.67%, vol 15.55%, excess Sharpe 0.571, MaxDD -50.31%; 10-month SMA 11.11%, 12.04%, 0.581, -24.33%; 12-month momentum 11.33%, 13.04%, 0.561, -29.85%; paper NB(4) 10.40%, 11.34%, 0.552, -24.33%.
- The six pairwise Jobson-Korkie/Memmel tests are all non-significant in this local OOS run (one-sided p-values 0.394–0.696). NB(4) versus buy/hold z=-0.173, p=0.569; NB(4) versus SMA z=-0.512, p=0.696; NB(4) versus MOM z=-0.102, p=0.541. Do not describe local NB(4) as statistically superior.
- The P&S state-duration calibration summary is close on counts/durations (bull 29 states, mean 24.97 months vs paper 29 / 23.56; bear 30, mean 15.73 vs 30 / 16.07). State return moments remain imperfect: bull mean 26.94% / vol 15.76% vs 25.11% / 16.27%; bear mean -18.51% / vol 18.38% vs -24.00% / 17.86%. Calibration summary includes price-only and excess-return alternatives; exact series/return convention must be kept explicit.
- **Status: FOCUSED TESTS + LOCAL FROZEN-WEIGHT U.S. RUN PASSED; PARTIAL PAPER REPLICATION.** The local point estimates are directionally consistent with reduced volatility/drawdown for NB(4), but Sharpe ordering differs from the paper's Table 4 (paper: B&H 0.44, NB(4) 0.52, MOM 0.50, SMA 0.51; local: 0.571, 0.552, 0.561, 0.581). The differences are too broad to dismiss as rounding. Do not tune weights or change parameters to force parity.
- Files changed in this run: none. Artifact and workflow evidence only; no commit was created.
- Exact next step: compare the generated 552 monthly market/RF rows with the paper's Table 4 source definition and archived French/Schwert vintage; inspect the six-month Jan–Jun 1926 gap's impact on training ACF/AR and frozen weights; verify whether paper Table 4 uses excess Sharpe computed with identical annualization and risk-free conventions. Reproduce paper's reported four Sharpe ratios and six p-values from the exact original sample before marking 4217513 fully replicated. Keep the strategy research-only. After recording the source discrepancy, continue to the next unimplemented paper with accessible data rather than pausing the entire Zhou/Zakamulin queue.


## 2026-12-10 — SSRN 3678004 full-text review; next candidate 2773134

- Read the complete 26-page author-uploaded SSRN preprint for Valeriy Zakamulin, “Not All Bull and Bear Markets Are Alike: Insights From a Five-State Hidden Semi-Markov Model” (revision 2020-08-20; published *Risk Management* 25(1), 2023, DOI 10.1057/s41283-022-00112-y). Extracted the model, state-duration distribution, custom model-selection criterion, Table 2–4 values, and interpretation.
- Exact method: monthly S&P 500 price-index log returns Jan-1957–May-2020 (Yahoo Finance); Gaussian state-conditional returns; no self-transition in the HSMM; state durations Poisson(lambda_j), with mean duration lambda_j; MLE using R `hsmm`. Candidate J=2..7. Novel selection statistic counts decoded spells whose realized cumulative log-return sign agrees with the estimated state-conditional mean sign. Five states selected at 93.22% correctly decoded spells despite AIC selecting three states.
- Paper Table 3 five-state moments: state means +16.05%, -3.19%, +26.05%, -25.18%, +18.45%; annualized volatilities 6.62%, 12.88%, 12.38%, 25.29%, 13.34%; average durations 16.53, 16.39, 9.82, 3.37, 17.24 months. Table 4 transition matrix and all Table 2 model-selection results are in `docs/research/zakamulin_3678004_five_state_hsmm_rule_sheet.md`.
- Overlap check: existing Markov/regime modules are not the same Poisson-duration HSMM; repository code search for `hsmm`, `semi_markov`, `Poisson duration`, and `five state regime` returned no matching implementation.
- Crucial classification: this is a retrospective classifier/market-state study, not a complete investable allocation algorithm. It discusses the limitations of volatility management and 50/200-day trend following around high-volatility bull markets and short crash/correction states, but it does not prescribe a state-to-exposure mapping. The full-sample decoded states are not point-in-time tradable signals. Do not invent a mapping or call it a paper-faithful Algo strategy.
- Added `docs/research/zakamulin_3678004_five_state_hsmm_rule_sheet.md` (commit `7110cfb8a8398a616d5be3c278a324b0fa6c693b`). No strategy code or tests were added because no paper-specified allocation rule exists; no local empirical result is claimed.
- Exact next paper: SSRN 2773134, “Abnormal Stock Market Returns Around Peaks in VIX: The Evidence of Investor Overreaction?” Read the full paper and determine whether any ex-ante VIX peak confirmation/entry rule exists. The event study's retrospectively dated peak and ±10-day event window cannot by themselves define a causal strategy.


## 2026-12-10 — SSRN 2773134 full-text event-study review

- Read the 44-page May 1, 2016 author manuscript of Valeriy Zakamulin, “Abnormal Stock Market Returns Around Peaks in VIX: The Evidence of Investor Overreaction?” (SSRN 2773134). Added `docs/research/zakamulin_2773134_vix_peak_event_study_rule_sheet.md`.
- Data/method: Yahoo daily VIX plus Ken French value-weighted dividend-adjusted daily returns for all NYSE/AMEX/NASDAQ firms; 1990-01-01–2015-12-31 (6,552 observations). Main event window [-10,+10], constant-mean event-dummy regression, Newey–West standard errors, cumulative abnormal returns, and separate Fama–French/Carhart factor regressions for size and growth/value portfolios.
- Exact peak detectors: Lunde–Timmermann filter uses 30% trough-to-rise and 20% peak-to-decline thresholds; a peak is only confirmed after the subsequent VIX decline crosses 20%. Bry–Boschan uses a 4-day local-extrema window, 20-day endpoint censor, 22-day minimum cycle, 10-day minimum phase except daily moves above 30%, with repeated censoring and alternation. These are retrospective peak dates, not contemporaneous signals.
- Paper benchmarks: rising/falling VIX phase mean durations 18.5/26 days; mean daily market returns -0.26%/+0.25%; phase cumulative returns -4.5%/+6%. Around peaks, day-0 AR -1.51%, day +1 AR +0.83%, day-0 CAR -4.71%; AR significance lasts approximately seven pre-peak and five post-peak days, while CAR remains significantly negative through day +10.
- Tradability audit: the paper is an event study, not a specified trading strategy. Lunde–Timmermann identifies a peak only after a 20% fall from its maximum; Bry–Boschan requires future observations and censoring. The post-peak abnormal-return opportunity is brief and is largely elapsed by confirmation. Independent CXO analysis also flags identification delay and crisis-period trading costs. A buy-on-confirmation strategy would be a new adaptation, not paper-faithful reproduction.
- No strategy code or local results were added. Full method and benchmarks are recorded in the rule sheet. This paper is classified SOURCE REVIEWED / EVENT STUDY ONLY / NO PAPER-PRESCRIBED INVESTABLE RULE.
- Exact next paper: SSRN 5602050, “Expected Utility Loss in Mean-Variance Portfolios with Transaction Costs.” Extract its discrete-time utility-loss and cost-aware rebalancing rules and audit overlap with existing max-Sharpe/transaction-cost optimizers before coding.
