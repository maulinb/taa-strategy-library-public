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
