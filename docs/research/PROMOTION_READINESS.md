# Promotion Readiness — Research Strategies

Last reviewed: 2026-11-29  
Target: production strategy registry and `data/paper_algorithm_map.csv`  
Scope: candidate implementations surfaced by the Zhou and Zakamulin research work. This is a promotion gate, not a claim that a paper replication is exact.

## Decision policy

A strategy is **not production-ready merely because code exists, unit tests pass, or a paper-level Sharpe ratio is close**. Before registry promotion, require:

1. Primary-paper rule and timing independently checked against the source text.
2. Causal signal formation and execution timing tests (including perturbing future data).
3. Full-sample and genuinely out-of-sample results with the stated universe and data vintage.
4. Turnover, realistic transaction costs, cash return, dividends/total returns, and borrow/shorting costs where relevant.
5. Robustness across start dates, assets/universes, parameter neighborhoods, and market regimes.
6. Reproducible CI, saved metrics/artifacts, and a clear comparison with existing production strategies.
7. A documented operational contract: rebalance frequency, required data, missing-data policy, constraints, and failure behavior.

Status meanings:
- **READY** — all gates above passed; none of the current candidates qualify.
- **NEEDS_COST_VALIDATION** — promising replication/results, but costs, turnover, or execution realism remain.
- **NEEDS_REPLICATION** — important paper/data/specification discrepancy remains.
- **DATA_BLOCKED** — required primary or licensed data are unavailable/incomplete.
- **RESEARCH_ONLY** — useful research implementation, but not a sufficiently validated standalone production strategy.
- **NO_GO** — evidence currently argues against promotion.

## Promotion queue

### Tier 1 — nearest to a promotion decision

| Rank | Candidate | Status | Evidence currently available | Required work before promotion |
|---:|---|---|---|---|
| 1 | Zakamulin, SSRN 6376479 — *Rethinking Trend Following: Optimal Regime-Dependent Allocation* | **NEEDS_REPLICATION** | 18-dataset OOS replication and an eight-cutoff U.S. market cost grid completed; 336 monthly OOS observations (1998-01 to 2025-12) with frozen 1963-01 to 1997-12 training. Average dataset-level Sharpe: TSM 2-state 0.1631 vs paper 0.2080; OPT 2-state 0.5441 vs 0.5060; DSM 4-state 0.5110 vs 0.4960; OPT 4-state 0.6567 vs 0.6280. Optimized variants are close/slightly above reported averages in the 18-dataset experiment; the U.S. market Table 2/5 reproduction remains below paper Sharpe values. The cost grid tests 0–50 bp one-way with drift-aware turnover; 2-state OPT median net Sharpe is 0.584 at 25 bp, while 4-state OPT is 0.540. | Resolve the remaining U.S. TSM/OPT/DSM Sharpe gaps and data-vintage/return-convention differences; validate modeled costs against realistic spread, impact, financing/borrow and execution; verify total-return/cash accounting; test regime and training-window sensitivity. Do not describe as exact replication until discrepancies are resolved. |
| 2 | Zakamulin, SSRN 7318318 — *Rethinking Time-Series Momentum in Equity Portfolios* | **NEEDS_COST_VALIDATION** | Ten French datasets and focused math/causality tests completed. Market-momentum long-only: 11.05% average CAGR, 0.669 Sharpe, -31.40% MaxDD versus buy-hold 11.33%, 0.578, -53.10%. Own-momentum long-only: 9.44%, 0.630, -21.98%. Volatility-timed variants reduce risk further but also reduce CAGR. | Add realistic turnover/spread/impact costs and total-return checks; validate daily EWMA volatility forecast and delta convention; inspect portfolio construction and execution lag; stress test across datasets and subperiods. Metrics are averages of dataset-level metrics, not pooled portfolio results. |
| 3 | Zakamulin, SSRN 5539560 — *Entropy-Regularized Portfolio Selection via Softmax Sharpe Allocation* | **NEEDS_REPLICATION** | Twelve-universe OOS workflow completed; 618 monthly observations per complete series (1973-07 to 2024-12). Median annualized Sharpe at theta=25 is 0.6148 vs paper 0.61; several benchmark medians are also close. | Resolve the material turnover discrepancy: 7.72% average monthly one-way turnover vs paper 3.65%. Audit exponent/temperature scaling and turnover definition without tuning to fit. Reconcile one-month French RF with paper's 90-day T-bill, rerun net of realistic costs, and verify covariance/constraint conventions. |

### Tier 2 — promising, but replication or data gaps remain

| Candidate | Status | Evidence / blocker | Next gate |
|---|---|---|---|
| Zakamulin, SSRN 6792618 — *Industry Rotation Using Market-State Similarity* | **NEEDS_REPLICATION** | Full-text implementation and 30-/48-industry empirical workflows exist. The paper requires a 3-dimensional standardized/winsorized state, 3D Euclidean analogue distance, subsequent excess industry returns, and signed 1/N weights across industries. Prior one-dimensional / 100%-long-short reconstruction is not the paper rule. | Verify all paper details and exact data vintage; reconcile the 89-vs-96 neighbour and execution/accounting discrepancies documented in the audit; rerun exact baseline and robustness; add costs and compare with existing industry strategies. |
| Zakamulin, SSRN 2612307 — *Robust Moving Average Selection* | **NEEDS_REPLICATION** | 300 shapes, 15 windows, 27 complete ten-year blocks were evaluated. Local rankings do not reproduce the paper's selected convex EMA parameters; Shiller proxy differs from the paper's stitched source data and early blocks are unavailable. Cost-grid runs exist but do not repair the replication mismatch. | Audit source data, exact weighting-shape formula, aggregation/ranking procedure, and missing early blocks. Do not promote a locally selected parameter set as the paper's selected strategy. |
| Zakamulin, SSRN 4282126 — *Optimal Trend-Following With Transaction Costs* | **NEEDS_REPLICATION** | Attractive holdout results at low modeled costs, but the French Lo20 value-weighted proxy distribution materially differs from paper Table 1 (notably mean, volatility, skew and kurtosis). | Obtain matching small-stock data vintage and reproduce Table 1 before relying on holdout performance; stress costs, turnover and calibration. |
| Zakamulin, SSRN 1951931 — monthly forecasting | **RESEARCH_ONLY** | OOS forecasting workflow completed (768 forecasts, 1947–2010); MSFE-R 1.02197 vs paper 1.038 and HM-S 1.13663 vs 1.159; OOS R² 2.15% vs paper approx. 3.66%. | Reconcile OOS R² and bootstrap inference. A forecast paper is not itself a tradable strategy: define and separately validate a causal portfolio rule before promotion. |
| Zakamulin, SSRN 4217513 — two-state regime-switching trend rules | **NEEDS_REPLICATION** | Theoretical reconstruction and frozen-weight US OOS run completed. NB(4) reduces drawdown versus buy-hold but does not beat buy-hold Sharpe; 10-month SMA slightly leads Sharpe. Independent historical bull/bear durations differ from paper. | Reconcile regime-duration and sample conventions; test exact paper rule and realistic costs. Current results are diagnostic, not promotion evidence. |
| Zhou, Zhu & Qiang (2012) — *Asset Allocation: Can Technical Analysis Add Value?* | **RESEARCH_ONLY** | Causal GMA/GARCH implementation and 26 focused tests passed. Live SPY GARCH GMA: 2.59% CAGR / 0.148 Sharpe / -11.56% MaxDD gross; at 25 bps: 2.16% / 0.039 / -12.69%. Live 200-day MA and buy-hold have higher CAGR/Sharpe. Historical proxy is not CRSP-identical; GARCH window/refit are implementation conventions. | Complete pending cost-accounting CI, reconcile original paper tables and GARCH choices, and decide whether the lower drawdown has a justified portfolio role. Not a standalone promotion candidate on current evidence. |
| Han, Liu, Xu & Zhou (2026), SSRN 5511318 — *Sharpe Ratio Timing with Stop Loss and Reentry* | **NEEDS_REPLICATION** | Partial reconstruction and focused tests; daily total-return MaxDD convention corrected. Full-sample rerun after correction is pending; Yahoo S&P 500/French RF panel is a proxy. | Review corrected Table 2 outputs, reconcile monthly moments and stop/re-entry attribution, and validate on paper-matched data. |
| Kan, Wang & Zhou (2022) — *Optimal Portfolio Choice with Estimation Risk: No Risk-Free Asset Case* | **NEEDS_REPLICATION** | Sandbox implementation and focused validation passed; only the French 10-momentum panel has been run. | Run the other seven paper datasets and reproduce main tables/appendix; then add costs and compare with optimizer baselines. |
| Zhou, Ouyang et al. (2026), SSRN 6959079 — *Unified Shrinkage for High-Dimensional Portfolio Choice* | **DATA_BLOCKED** | Implementation and replication harness committed, with seven shrinkage variants and 1/N. Current French source panels contain -99.99 sentinels / missing observations; latest grid fails closed at data construction. No full empirical grid results exist. | Obtain verified complete source vintage or adopt a paper-supported complete-case policy. Never impute sentinel values or force a 240-month window. Rebuild ten panels, run US/international grids, resolve singular-covariance convention, and compare Tables 4–7. |
| Liu, Tang & Zhou (2019) — *Volatility-Managed Portfolio: Does It Really Work?* | **NEEDS_REPLICATION** | Several alternative real-time volatility-management rules are represented and tested. Ferson–Siegel conditional-information allocation is missing; realized-variance convention and CRSP vintage unresolved. | Implement/verify the missing method and reproduce the paper's datasets/tables before comparing net performance. |

### Tier 3 — retain in research sandbox; do not promote

| Candidate | Status | Reason |
|---|---|---|
| SLMOM 15% gap-aware stop-market adaptation | **RESEARCH_ONLY** | Preliminary US point-in-time long-only result uses only 128 monthly observations (2016-02 to 2026-09), price returns omit dividends, costs are a simple slippage proxy, and spread/impact/delisting/borrow/partial fills are not fully modeled. Not the paper's original Asian-market WML replication. |
| Liu–Zhou–Zhu genetic-programming adaptation, SSRN 3726609 | **DATA_BLOCKED** | GP engine and chronological train/validation design exist, but CRSP point-in-time 15-characteristic data are missing and empirical validation has not been established. |
| Zhou & Zhu (2009), SSRN 968216 — moving-average asset allocation | **NO_GO** | Live SPY reconstruction collapses unconstrained (-23.23% CAGR / -99.98% MaxDD); long-only overlay underperforms the geometric 200-day MA on both CAGR and Sharpe. Keep as a negative research result. |
| Han, Yang & Zhou (2013), SSRN 1656460 | **DATA_BLOCKED** | Proxy workflows pass, but French value-weighted size-decile results are not the paper's primary equal-weighted NYSE/Amex volatility-decile design. Licensed CRSP daily data and exact historical predictor vintages are required. |
| Zakamulin, SSRN 3678004 — five-state HSMM | **RESEARCH_ONLY** | HSMM engine exists, but allocation hypotheses are adaptations rather than verified paper rules; cash return and test/performance validation are incomplete. |
| Zakamulin, SSRN 2357881 — unexpected-volatility allocation | **RESEARCH_ONLY** | Original article/formulas are not fully available; current rules are secondary-source adaptations and tests/backtests are incomplete. |
| Zakamulin lag-5 predictability | **RESEARCH_ONLY** | Abstract-level information does not establish exact regression/trading rules; current expanding-OLS approach is explicitly an adaptation. |
| Zhou 2013/2014 moving-average trading theory (SSRN 2326650) | **NOT A STANDALONE STRATEGY** | Theory paper does not provide a complete portfolio rule. Do not invent position sizing or register it as a paper strategy. |
| Zhou 2012 GMA, Zhou 968216, and other partial reconstructions | **NO PROMOTION** | Their current replication gaps and/or weak live performance are documented above; retain as research benchmarks, not production strategies. |

## Recommended execution order

1. **6376479:** complete cost-aware validation and resolve the TSM baseline gap.
2. **7318318:** cost-aware horse race of market-level long-only momentum against buy-hold and own-momentum.
3. **5539560:** reconcile turnover before any cost-adjusted performance claim.
4. **6792618:** exact-paper replication and execution/accounting reconciliation.
5. **2612307:** resolve data and ranking discrepancy; do not optimize around it.
6. **5511318 / Kan–Wang–Zhou 2022:** finish pending full-sample or multi-dataset replication.
7. **6959079 Unified Shrinkage:** unblock clean French data and finish the full empirical grid.

## Promotion rule

No candidate in this review is currently labeled **READY**. The first three are closest to a decision, not approved for production. Promotion should occur only after the remaining gates are met, results are independently reproducible in CI, and the production registry/map are updated in a separate reviewed change. Preserve the paper-specific implementation and benchmark as distinct entries; do not silently merge variants or rename adaptations as exact replications.

## Source-of-truth research records

- [Zhou author-paper inventory](ZHOU_AUTHOR_PAPER_INVENTORY.md)
- [Zakamulin 45-paper review tracker](../../research/hunts/zakamulin_45_paper_review_tracker_20261128.md)
- [Zakamulin four-paper full-text audit](../../research/hunts/zakamulin_four_papers_fulltext_audit_20261128.md)
- [Zakamulin existing-implementation audit](../../research/hunts/zakamulin_existing_implementation_audit_20261128.md)


## Cost-aware validation work started — 2026-11-29

For SSRN 6376479, added a separate U.S. market cost-validation module:
- `research/sandbox/zakamulin_6376479_cost_validation.py`
- `tests/test_zakamulin_6376479_cost_validation.py`
- Extended `.github/workflows/zakamulin-6376479-market.yml` to run the cost grid and upload `zakamulin_6376479_cost_validation.csv`.

The validation uses the existing paper-faithful FF3 market excess-return/RF panel, the same two-/four-state definitions, and each paper fixed training cutoff. It compares OPT with TSM (two-state) or DSM (four-state) at 0, 5, 10, 25 and 50 bps one-way costs. Turnover is computed from the drifted risky weight before each rebalance; the OOS portfolio begins in cash, and the prior-month decision signal is applied to the next month's return. Net CAGR, net excess Sharpe, max drawdown and turnover are reported separately from gross/paper Sharpe.

**Validation is pending GitHub Actions.** Runs triggered by the latest commits:
- [Cost-validation workflow, latest source commit](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46355595191)
- [Default CI](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46355595205)

Do not promote 6376479 until the new artifact is inspected, the cost grid is reconciled, and the previously documented 2-state TSM baseline gap (replicated Sharpe 0.300 vs paper 0.413 at the 1968 cutoff) is explained. The cost overlay is an explicit implementation assumption; it does not alter the paper's published gross replication.


### Cost-aware U.S. market results — completed 2026-11-29

The dedicated workflow [46355595191](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46355595191) completed successfully: compile, focused tests, original U.S. Tables 2/5 run, cost grid, and artifact upload all passed. Artifact: [zakamulin-6376479-us-market-results](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46355595191).

The cost grid covers all eight fixed U.S. training cutoffs (1968 through 2003), two-/four-state OPT, and the matching TSM/DSM benchmark at 0/5/10/25/50 bps one-way. These are medians of cutoff-level results, not pooled returns and not directly comparable across different OOS start dates.

| Model | One-way cost | Median net CAGR | Median net excess Sharpe | Median MaxDD | Median annual one-way turnover |
|---|---:|---:|---:|---:|---:|
| 2-state OPT | 0 bp | 10.23% | 0.599 | -23.10% | 0.75x |
| 2-state OPT | 5 bp | 10.19% | 0.596 | -23.18% | 0.75x |
| 2-state OPT | 25 bp | 10.02% | 0.584 | -23.53% | 0.75x |
| 2-state OPT | 50 bp | 9.81% | 0.570 | -23.97% | 0.75x |
| 4-state OPT | 0 bp | 8.99% | 0.641 | -17.93% | 3.24x |
| 4-state OPT | 5 bp | 8.80% | 0.622 | -18.17% | 3.24x |
| 4-state OPT | 25 bp | 8.06% | 0.540 | -19.17% | 3.24x |
| 4-state OPT | 50 bp | 7.13% | 0.456 | -20.58% | 3.24x |
| 2-state TSM | 0 bp | 7.99% | 0.365 | -46.46% | 1.90x |
| 2-state TSM | 25 bp | 7.47% | 0.335 | -47.86% | 1.90x |
| 4-state DSM | 0 bp | 9.29% | 0.481 | -36.39% | 3.41x |
| 4-state DSM | 25 bp | 8.24% | 0.407 | -38.09% | 3.41x |

At the paper's 1968 training cutoff (1969-01 through 2025-12), 2-state OPT is 10.11% CAGR / 0.502 net excess Sharpe / -24.56% MaxDD at zero cost, and 9.90% / 0.486 / -24.73% at 25 bp. Four-state OPT is 9.92% / 0.572 / -18.20% at zero cost, and 9.30% / 0.514 / -19.52% at 25 bp. The same cutoff's paper-faithful gross Sharpe replication remains: 2-state OPT 0.502 vs paper 0.559; TSM 0.300 vs 0.413; 4-state OPT 0.572 vs 0.625; DSM 0.449 vs 0.504.

**Interpretation:** the optimized exposure rules retain positive risk-adjusted performance under the modeled 5–25 bp cost range. The 4-state OPT incurs materially higher turnover (about 3.24x annually) than 2-state OPT (0.75x), so it is more sensitive to costs. The benchmark gap is not fixed by the cost overlay: all four paper-table Sharpe values remain below the published values at the 1968 cutoff.

**Remaining blockers:** explain the persistent gross benchmark/OPT Sharpe shortfall and data-vintage / return-convention differences; inspect all cutoff-level outputs and regime weights; validate the cost assumption against actual market implementation (spread, impact, financing/borrow and rebalance timing); add alternate market-data vintages and subperiod robustness. Status remains **NEEDS_REPLICATION / NEEDS_COST_VALIDATION**, not READY.

## Regime-convention discrepancy audit started — 2026-11-29

The 1968-cutoff results artifact was inspected directly. The current 2-state OPT fit produces Bull/Bear weights 1.0000 / 0.1005, versus the paper's reported 1.00 / 0.05. The 4-state fit produces 1.0000 / 0.6332 / -0.0120 / 0.1753, versus 1.00 / 0.61 / 0.01 / 0.09. This makes the 12-month regime-return convention a priority to audit before attributing the remaining Sharpe gap to data vintage or execution.

Added diagnostic-only comparison of compounded simple returns (current convention), arithmetic-sum trailing excess returns, and log-compounded returns:
- `research/sandbox/zakamulin_6376479_regime_convention_audit.py`
- `tests/test_zakamulin_6376479_regime_convention_audit.py`
- CI workflow now runs the diagnostic and focused tests and uploads the convention/cutoff results CSV.

These alternatives are diagnostics, not approved substitutes for the paper's exact definition. No strategy weights or reported results were changed. Awaiting the new CI artifact before selecting the correct convention. Status remains **NEEDS_REPLICATION**.

## Follow-on audit and next-paper cost gate — 2026-11-30

### SSRN 6376479 — source-aligned U.S. market replication (2026-12-01)

- The full-text U.S. slow regime is the arithmetic sum of the current and preceding 11 monthly excess returns. The compound-simple and compound-log alternatives remain diagnostics; arithmetic summation is now canonical because it reproduces the paper's Tables 2 and 5.
- The four-state DSM paper constrains the *mixing coefficients* alpha_Correction and alpha_Rebound to [0,1]. The corresponding direct exposures are 1−2 alpha_Correction and −1+2 alpha_Rebound, each in [−1,1]. A previous intermediate revision incorrectly constrained direct exposures to [0,1]; the implementation now explicitly maps the paper's alpha parameters to signed exposures and tests the transform.
- The OPT exposure remains based on conditional mean divided by conditional second moment, normalized by the largest positive score and lower-clipped at −1. Training-window exposures remain frozen OOS.
- Dedicated run [46548830030](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46548830030) passed compilation, focused tests, U.S. Tables 2/5 replication, drift-aware cost grid, convention audit, and artifact upload. The artifact was downloaded and inspected.
- At the paper's 1968 training cutoff, replication vs paper: 2-state TSM Sharpe 0.4128 vs 0.413; 2-state OPT 0.5583 vs 0.559 (Bear weight 0.0523 vs 0.05); 4-state DSM 0.5035 vs 0.504; 4-state OPT 0.6242 vs 0.625 (weights Bull 1.000, Correction 0.6084, Bear 0.0072, Rebound 0.0893 vs 1.00/0.61/0.01/0.09). Across all eight training cutoffs through 2003, maximum absolute Sharpe error is 0.0025.
- Cost sensitivity (medians across eight cutoffs) at 10 bp one-way: 2-state OPT CAGR/Sharpe/MaxDD 11.10%/0.6495/−22.41%; TSM 9.92%/0.4734/−39.60%; 4-state OPT 9.26%/0.6584/−17.39%; DSM 9.47%/0.5083/−34.28%. These are modeled bps sensitivities, not calibrated market-impact or financing costs.
- The U.S. market experiment is source-aligned and validated in the sandbox. The separate 18-dataset Table 8 experiment still has an OPT-level Sharpe gap of roughly +0.025 to +0.034; keep the overall paper implementation sandbox-only pending that separate audit. The production reconstruction remains untouched.

### SSRN 7318318 — cost-aware ten-dataset validation added

- Added `research/sandbox/zakamulin_7318318_cost_validation.py`, with 0/5/10/25/50 bp one-way costs for all ten French datasets and all ten paper variants.
- Turnover is drift-aware: prior target weights are marked through the intervening month's total returns, normalized to current portfolio wealth, and compared with the next decision-date target. The one-way measure is half the L1 change including the cash sleeve. Cost is charged before the following month's return, preserving the one-month signal lag.
- The net Sharpe uses annualized mean excess return divided by annualized **total-return** volatility, consistent with the paper. Dataset-level outputs are preserved; the summary uses medians across datasets rather than pooling portfolios.
- Added focused turnover tests and extended `.github/workflows/zakamulin-7318318-ten-dataset.yml` to compile, test, run the cost grid, and upload both gross backtest and cost CSVs.
- This is a modeled bps sensitivity, not a completed empirical result yet. The workflow artifact must be inspected before reporting costs or promotion readiness. The ten-dataset base replication remains in the sandbox.

- Follow-up hardening: added an explicit test that the 7318318 cost-grid Sharpe denominator is total-return volatility, as specified in the paper. Also repaired the 6376479 workflow path list so its convention-audit test is a separate path entry, and expanded its compile/pytest steps to include both new diagnostic modules. These changes are committed; CI results remain unverified through the currently available GitHub connection.


### SSRN 7318318 — fail-closed turnover data handling (2026-11-30)

A code audit found that a missing return on a held asset could be silently skipped by pandas row summation while computing drifted weights. The cost validator now raises an explicit error when any nonzero prior holding lacks a finite return; missing returns for zero-weight assets are neutralized and do not contaminate the calculation. Added tests for both cases. This is a correctness guard, not a performance or paper-replication change. The workflow has not yet been verified after this commit.


### SSRN 7318318 — subperiod and fail-closed portfolio accounting (2026-11-30)

- Extended the cost grid to report the full OOS sample and decade slices (1990s, 2000s, 2010s, 2020s), preserving dataset-level results and median summaries by period, variant, and cost.
- Added a dedicated lagged portfolio-return calculation. Missing returns for nonzero holdings now fail closed, while missing returns for zero-weight assets do not invalidate a month.
- Turnover now fails closed if drifted portfolio wealth is non-positive/non-finite. The cost grid also rejects internal missing-turnover observations rather than silently treating them as zero; only the first observation in a requested sample may have zero modeled pre-sample rebalance cost.
- Added focused regression tests for missing held returns, zero-weight missing returns, subperiod definitions, and non-positive portfolio wealth.
- These changes improve accounting and add robustness slices; no new backtest results are claimed. The latest workflow still needs to run and its CSV artifact must be inspected before reporting cost-adjusted or subperiod performance.


### SSRN 7318318 — cost/subperiod artifact inspected (2026-11-30)

The latest dedicated workflow [46449957327](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46449957327) completed successfully on commit `682bf72d7714b2c9de1eee6019f867ec4f43996a`. All steps passed: compilation, focused math/causality tests, ten-dataset French backtest, drift-aware cost grid, and artifact upload. The artifact `zakamulin-7318318-ten-dataset-results` was downloaded and inspected. It contains 200 base rows and 2,500 cost-validation rows (10 datasets × 10 variants × 5 cost levels × 5 periods).

The cost grid has full OOS (1990-01 to 2025-12; 432 months) and decade slices: 1990s, 2000s, 2010s (120 months each), and 2020-2025 (72 months). At 10 bp one-way costs, median across the ten datasets for full OOS:

| Variant | Median net CAGR | Median net Sharpe | Median MaxDD |
|---|---:|---:|---:|
| Buy-and-hold | 11.41% | 0.580 | -53.10% |
| Market momentum long-only | 11.03% | 0.674 | -30.62% |
| Market momentum long-only + volatility timing | 7.89% | 0.669 | -19.10% |
| Own momentum long-only | 9.38% | 0.644 | -22.61% |
| Own momentum long-only + volatility timing | 7.04% | 0.638 | -14.79% |

At the same 10 bp cost, median market-momentum long-only CAGR / Sharpe / MaxDD by decade: 1990s 16.7% / 0.913 / -19.5%; 2000s 7.1% / 0.458 / -12.8%; 2010s 9.3% / 0.676 / -21.7%; 2020-2025 11.4% / 0.580 / -27.8%. The volatility-timed market variant had lower median drawdown in each of those slices, but also materially lower CAGR; 2020-2025 Sharpe fell to 0.314, so the risk overlay is not uniformly beneficial.

These are medians of separate dataset-level results, not pooled portfolio returns. The cost model is a one-way bps sensitivity on drift-aware turnover; it does not include empirically calibrated spreads/market impact, borrow charges, or a complete implementation-cost model. The result supports continued research but does not close the promotion gates. Status remains **NEEDS_COST_VALIDATION**.
