# Zakamulin (2026), SSRN 6376479 — 18-dataset regime-optimal trend replication

## Implementation

- Runner: `research/sandbox/zakamulin_regime_optimal_18_datasets.py`
- French panel builder: `data/pull_french_6376479_monthly.py`
- Shared parser: `data/pull_french_softmax_monthly.py`
- Main OOS window: January 1998–December 2025 (336 monthly observations).
- Training window: July 1963–December 1997.
- Ten? No: **18 distinct French portfolio datasets**, with 476 constituent portfolio columns in aggregate.
- Signals are computed separately per constituent portfolio, lagged one month for estimation/returns, and the diversified portfolio return is equal-weighted across constituent portfolios.
- Monthly RF comes from the French FF3 monthly panel.
- Strategies compared: TSM(2-state), OPT(2-state), DSM(4-state), OPT(4-state). The reported DIF metrics are OPT minus TSM for 2-state and OPT minus DSM for 4-state.

## Paper-faithful data parser correction

The current French size/net-share-issues archive has 35 columns because it contains negative-issuance and zero-issuance special categories in addition to the five net-issuance quintiles. The published 5×5 size-by-NI portfolio panel uses the five quintiles (LoNI, NI2, NI3, NI4, HiNI) within each of five size groups. The parser selects those 25 columns by header suffix and preserves their source order; it does not take the first 25 columns. The official French Data Library describes this as intersections of five size portfolios and five NI portfolios: https://mba.tuck.dartmouth.edu/PAGES/FACULTY/KEN.FRENCH/Data_Library/tw_5_ports_me_NI.html.

The shared French reversal parser now uses the canonical CSV archives for the 1-month and 60–13-month prior-return sorts. The CSV short-reversal archive was successfully built in the full 18-dataset run.

## Full 18-dataset result

Successful workflow [46267779822](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46267779822), commit `20e40b65555208ce0e9b91c632efea9aeea2cc44`. Compilation, focused mathematical/causality tests, all 18 French panels, the 1998–2025 OOS backtest, and artifact upload passed. Artifact: `zakamulin-6376479-18-dataset-replication` (per-dataset results, diagnostics, and OOS returns; 90-day retention).

Arithmetic average of per-dataset OOS Sharpe ratios:

| Metric | Replication | Paper Table 8 average |
|---|---:|---:|
| TSM, 2-state Sharpe | 0.1631 | 0.2080 |
| OPT, 2-state Sharpe | 0.5441 | 0.5060 |
| OPT−TSM, 2-state Sharpe improvement | 0.3809 | 0.2990 |
| DSM, 4-state Sharpe | 0.5110 | 0.4960 |
| OPT, 4-state Sharpe | 0.6567 | 0.6280 |
| OPT−DSM, 4-state Sharpe improvement | 0.1456 | 0.1320 |

The two optimized variants exceed the paper's average Sharpe by about 0.038 (2-state) and 0.029 (4-state); their improvements over the corresponding baseline strategies also exceed the paper's average by 0.082 and 0.014. The unoptimized 2-state TSM baseline is lower than the paper by 0.045. This is a close but not exact replication, not a claim of superior future performance. Results are Sharpe comparisons over one U.S. French-data vintage; no transaction costs, market impact, capacity, or out-of-sample retraining after 2025 are modeled.

## Validation note

The successful full run above used the same parser selection code later covered by a dedicated 35-to-25 NI fixture. The first execution of that new fixture failed only because its expected values were specified in percentage points rather than the parser's decimal-return units; the expected fixture values were corrected to divide by 100. The updated test is included in the latest main-branch 637 workflow. Keep the strategy in the research sandbox pending cost-aware robustness and a second data-vintage check.


## Regime-signal convention correction (2026-11-30)

The first full 18-dataset result above used compounded 12-month excess returns for the slow regime label. A separate U.S. market table-parity audit subsequently established that the paper's signal is the **arithmetic sum** of the current and preceding 11 monthly excess returns: with this convention, the U.S. 1968-cutoff OPT/TSM/OPT/DSM Sharpe ratios and fitted regime weights reproduce the paper's Tables 2 and 5 to rounding. The 18-dataset classifier has been corrected to the same arithmetic-sum signal, and a fresh full run is queued (GitHub Actions run `46495648697`). Treat the earlier Table 8 averages in this spec as superseded diagnostics until the corrected run completes.


## Corrected arithmetic-sum 18-dataset validation (2026-11-30)

Successful workflow [46495648697](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46495648697), commit `34f103b30f7d11d821f4dc535324774c8dd90ad0`; artifact `zakamulin-6376479-18-dataset-replication` (`15415361259`). Compilation, focused tests, all 18 French data panels, July 1963–December 2025 replication, and artifact upload passed. OOS remains Jan 1998–Dec 2025 (336 months).

| Metric | Corrected replication | Paper Table 8 average | Difference |
|---|---:|---:|---:|
| TSM, 2-state Sharpe | 0.2123 | 0.2080 | +0.0043 |
| OPT, 2-state Sharpe | 0.5398 | 0.5060 | +0.0338 |
| OPT−TSM, 2-state | 0.3276 | 0.2990 | +0.0286 |
| DSM, 4-state Sharpe | 0.5211 | 0.4960 | +0.0251 |
| OPT, 4-state Sharpe | 0.6548 | 0.6280 | +0.0268 |
| OPT−DSM, 4-state | 0.1337 | 0.1320 | +0.0017 |

Mean absolute per-dataset Sharpe error: TSM2 0.0099, OPT2 0.0377, DSM4 0.0260, OPT4 0.0276. The corrected slow signal is the arithmetic sum of 12 monthly excess returns, independently validated by U.S. Table 2/5 parity. This is a successful full run but not exact Table 8 replication: TSM2 and the 4-state improvement are close, while the OPT levels remain about 0.025–0.034 above the paper average. Do not claim the residual is solved. Investigate source-level details for the cross-portfolio return aggregation, Sharpe denominator, exposure normalization/constraints, and French data vintage; do not tune weights to the published averages. Keep sandbox-only pending this audit.


## Sharpe denominator consistency audit (2026-11-30)

The Table 8 replication previously computed the Sharpe denominator as the standard deviation of the excess-return series. The U.S. Tables 2/5 implementation and standard portfolio Sharpe definition use mean excess return divided by the standard deviation of **total portfolio returns**. Updated the 18-dataset implementation to calculate total portfolio returns as risk-free return plus the portfolio excess return and use their volatility in the denominator. Added a unit test that distinguishes total-return volatility from excess-return volatility. This is a methodology consistency correction, not a fitted adjustment; the corrected 18-dataset run is pending. Commits: `27a30b0b7c56acd875c4ffadb8f32aed401f2924`, `c0e7cd031f16bc9172fef5e47a06badd8ed068cf`.


## Total-return-volatility Sharpe rerun (2026-11-30)

Successful workflow `46497072093`, commit `c0e7cd031f16bc9172fef5e47a06badd8ed068cf`, artifact `15413853767`. Compilation, focused tests, all 18 panels, and the OOS run passed. With the denominator changed to total-return volatility, the average metrics are: TSM2 0.2128, OPT2 0.5417, DIF2 0.3289, DSM4 0.5228, OPT4 0.6573, DIF4 0.1345. Versus paper averages (0.208, 0.506, 0.299, 0.496, 0.628, 0.132), the OPT level discrepancies are not reduced; mean absolute per-dataset errors are TSM2 0.0103, OPT2 0.0394, DSM4 0.0276, OPT4 0.0300. This confirms that the Sharpe denominator alone does not explain the Table 8 gap. Keep both prior excess-volatility and current total-volatility outputs as convention sensitivities; investigate the paper's cross-asset aggregation and per-asset vs diversified-portfolio Sharpe calculation before finalizing which table convention applies.


## Table 8 aggregation diagnostic (2026-11-30)

The total-return-volatility denominator rerun did not reduce the OPT-level gap. Added a separate diagnostic that computes each constituent portfolio's OOS strategy Sharpe individually, then reports the mean of those asset-level Sharpes by dataset and across the 18 datasets. This tests whether the paper's Table 8 statistic is the average of constituent-asset Sharpes rather than the Sharpe of an equal-weighted diversified portfolio. The diagnostic is deliberately separate from the canonical diversified-portfolio results and does not alter positions or weights. Added a unit test for its one-period lag and total-return-volatility denominator. Commits: `3593b8436535cc5895e5dcd10e3da3649a638c20`, `9ed916c09251a429a40073140fe517b972d5e4a7`, `3d3626c372daa0cd06dcc425c1c178b9c32ff134`. Full run pending.


## Per-asset Sharpe aggregation diagnostic (2026-11-30)

Successful run `46497852539`, commit `3d3626c372daa0cd06dcc425c1c178b9c32ff134`, artifact `15415990073`. The per-asset Sharpe diagnostic (average individual portfolio Sharpe within each dataset, then averaged across datasets) yields TSM2 0.1577, OPT2 0.4381, DSM4 0.3591, OPT4 0.4628. These are materially below Table 8 (0.208, 0.506, 0.496, 0.628), so Table 8 is not the simple average of constituent-asset Sharpes under the implemented per-asset signal/weighting. The diversified equal-weighted portfolio Sharpe remains the closer interpretation. This diagnostic does not change the primary results or weights. The full run passed compilation, focused tests, data construction, and OOS replication.


## Sharpe denominator convention resolved from full text (2026-11-30)

The full-text method defines the 18-dataset strategy return as a weighted **excess-return** stream; its Table 8 Sharpe therefore uses the standard deviation of that excess-return stream. The prior total-return-volatility run (`46497072093`) is retained as a sensitivity only, not the canonical Table 8 replication. Restored excess-return volatility as the primary denominator and retained total-return volatility in separate `*_totalvol_sharpe` diagnostic columns. The per-asset aggregation diagnostic now also uses excess-return volatility. The total-vol variant did not reduce the Table 8 OPT-level gap. Commits: `25a6ad6aebb569efefbb60e338cfc2c460ba36c5`, `4abfb63d37d2b96f4647ef71e68d2583db11165b`, `b86c318ea7ed8bee3ed9a3eb505a89b294bbbdc3`, `40c2a825efb67b27a6f7a30c1f45418c8d68a5ad`.


## Final excess-volatility Table 8 and horizon sensitivity (2026-11-30)

Successful run `46499530709`, commit `40c2a825efb67b27a6f7a30c1f45418c8d68a5ad`, artifact `15417111142`; all compile, focused tests, 18 data panels, and OOS steps passed. This is the current canonical Table 8 convention (mean excess return / standard deviation of excess return), with total-return-volatility results retained in parallel sensitivity columns.

| Metric | 1998–2025 replication | Paper Table 8 | Difference |
|---|---:|---:|---:|
| TSM 2-state | 0.2123 | 0.2080 | +0.0043 |
| OPT 2-state | 0.5398 | 0.5060 | +0.0338 |
| DSM 4-state | 0.5211 | 0.4960 | +0.0251 |
| OPT 4-state | 0.6548 | 0.6280 | +0.0268 |
| OPT−TSM 2-state | 0.3276 | 0.2990 | +0.0286 |
| OPT−DSM 4-state | 0.1337 | 0.1320 | +0.0017 |

The current **excess-volatility** average individual-asset Sharpes are TSM2 0.1576, OPT2 0.4400, DSM4 0.3585, OPT4 0.4618, materially below Table 8; the table is therefore not a simple average of individual-asset Sharpes under this implementation. The total-volatility sensitivity is TSM2 0.2128, OPT2 0.5417, DSM4 0.5228, OPT4 0.6573.

A horizon sensitivity calculated from the saved OOS return streams gives 1998–2024 averages TSM2 0.2144, OPT2 0.5372, DSM4 0.5058, OPT4 0.6425. Ending in 2024 instead of 2025 reduces the 4-state discrepancies but does not resolve OPT2/OPT4 parity. The paper's reported end date remains 2025 per the source specification; this is diagnostic only.
