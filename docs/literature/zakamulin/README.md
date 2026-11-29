# Valeriy Zakamulin — collected research papers

This folder consolidates the complete batch uploaded for the Valeriy Zakamulin author-page research.

- **62 uploaded PDF paths**
- **45 unique SSRN paper IDs**
- **17 duplicate upload paths** (same SSRN IDs with an additional `(1)` suffix) were deduplicated.
- Original SSRN IDs are preserved in filenames. Seven papers with known titles have descriptive filenames; the remaining papers retain their SSRN identifiers pending title/author metadata verification.

## Source catalog

[Valeriy Zakamulin — SSRN author page](https://papers.ssrn.com/sol3/cf_dev/AbsByAuth.cfm?per_id=356177)

## Papers with identified titles

| Paper | SSRN |
|---|---:|
| Regime-Switching Model of Stock Returns with Momentum and Mean Reversion | [3997837](https://ssrn.com/abstract=3997837) |
| Optimal Trend Following Rules in Two-State Regime-Switching Models | [4217513](https://ssrn.com/abstract=4217513) |
| Optimal Trend-Following With Transaction Costs | [4282126](https://ssrn.com/abstract=4282126) |
| Rethinking Trend Following: Optimal Regime-Dependent Allocation | [6376479](https://ssrn.com/abstract=6376479) |
| Industry Rotation Using Market-State Similarity | [6792618](https://ssrn.com/abstract=6792618) |
| Market Timing with a Robust Moving Average | [2612307](https://ssrn.com/abstract=2612307) |
| Not All Bull and Bear Markets Are Alike: Five-State HSMM | [3678004](https://ssrn.com/abstract=3678004) |
| Does Momentum Time Risk Rather Than Returns? | [6910478](https://ssrn.com/abstract=6910478) |
| Beyond Current News: A Momentum-Augmented Model of Future Volatility | [7116239](https://ssrn.com/abstract=7116239) |

## Remaining collected SSRN IDs

- [SSRN 471701](https://ssrn.com/abstract=471701)
- [SSRN 473681](https://ssrn.com/abstract=473681)
- [SSRN 531362](https://ssrn.com/abstract=531362)
- [SSRN 839106](https://ssrn.com/abstract=839106)
- [SSRN 860205](https://ssrn.com/abstract=860205)
- [SSRN 889563](https://ssrn.com/abstract=889563)
- [SSRN 938933](https://ssrn.com/abstract=938933)
- [SSRN 1114771](https://ssrn.com/abstract=1114771)
- [SSRN 1138632](https://ssrn.com/abstract=1138632)
- [SSRN 1403246](https://ssrn.com/abstract=1403246)
- [SSRN 1479495](https://ssrn.com/abstract=1479495)
- [SSRN 1531094](https://ssrn.com/abstract=1531094)
- [SSRN 1806447](https://ssrn.com/abstract=1806447)
- [SSRN 1951931](https://ssrn.com/abstract=1951931)
- [SSRN 2080404](https://ssrn.com/abstract=2080404)
- [SSRN 2209048](https://ssrn.com/abstract=2209048)
- [SSRN 2773134](https://ssrn.com/abstract=2773134)
- [SSRN 2786291](https://ssrn.com/abstract=2786291)
- [SSRN 2847059](https://ssrn.com/abstract=2847059)
- [SSRN 2854180](https://ssrn.com/abstract=2854180)
- [SSRN 3126321](https://ssrn.com/abstract=3126321)
- [SSRN 3237746](https://ssrn.com/abstract=3237746)
- [SSRN 3350362](https://ssrn.com/abstract=3350362)
- [SSRN 3370828](https://ssrn.com/abstract=3370828)
- [SSRN 3585714](https://ssrn.com/abstract=3585714)
- [SSRN 3601611](https://ssrn.com/abstract=3601611)
- [SSRN 3678004](https://ssrn.com/abstract=3678004)
- [SSRN 4092437](https://ssrn.com/abstract=4092437)
- [SSRN 4418018](https://ssrn.com/abstract=4418018)
- [SSRN 4471421](https://ssrn.com/abstract=4471421)
- [SSRN 5519958](https://ssrn.com/abstract=5519958)
- [SSRN 5527080](https://ssrn.com/abstract=5527080)
- [SSRN 5539560](https://ssrn.com/abstract=5539560)
- [SSRN 5602050](https://ssrn.com/abstract=5602050)
- [SSRN 5618712](https://ssrn.com/abstract=5618712)
- [SSRN 6125726](https://ssrn.com/abstract=6125726)
- [SSRN 6513421](https://ssrn.com/abstract=6513421)
- [SSRN 7318318](https://ssrn.com/abstract=7318318)

The files are source material only. Paper-specific title/author metadata, strategy extraction, overlap screening, and implementation status should be recorded separately as the papers are reviewed.


## Implementation and validation

SSRN 2612307 is now implemented as a distinct research-sandbox market-timing rule. See [the robust moving-average specification](../../../research/hunts/zakamulin_2612307_robust_moving_average_spec.md) and [the strategy module](../../../research/sandbox/zakamulin_robust_moving_average.py). Its focused tests have been added but are not yet executed; the public Shiller input is a documented proxy, not the paper's exact historical dataset.

SSRN 3678004 has a causal five-state explicit-duration HSMM trading adaptation in the research sandbox. See [the five-state HSMM specification](../../../research/hunts/zakamulin_3678004_five_state_hsmm_spec.md) and [the strategy module](../../../research/sandbox/zakamulin_five_state_hsmm.py). It uses annual expanding refits, forward-filtered state probabilities, a two-state HSMM comparator, and Shiller total-return proxy and zero-return cash placeholder. Its allocation rules remain labeled adaptations pending access to the 2023 published paper's exact allocation details. Focused tests are added but not yet executed.


The 45-paper collection has been consolidated on `main`. Full-text reviews and implementation status are tracked in:

- [45-paper review tracker](../../../research/hunts/zakamulin_45_paper_review_tracker_20261128.md)
- [Four-paper full-text audit](../../../research/hunts/zakamulin_four_papers_fulltext_audit_20261128.md)
- [Industry-rotation specification and validation](../../../research/hunts/zakamulin_industry_state_similarity_spec.md)

SSRN 6792618 is implemented in the research sandbox with the 30-industry paper baseline and a 48-industry robustness run. The focused tests passed (26 tests). The 30-industry 1990-2025 backtest produced 9.99% annualized mean excess return, 12.16% volatility, 0.82 excess Sharpe, and -23.75% max drawdown; paper-reported values are 9.85%, 12.17%, 0.81, and -20.92%. The passive equal-weight benchmark closely reproduces the paper's reported results.

The French-data workflow also uploads the regenerated monthly/daily Parquet caches and backtest reports as a 90-day Actions artifact. Generated caches remain rebuildable and are not committed as source files.


### New full-text work on main (2026-11-28)

- **SSRN 7116239 — Beyond Current News: A Momentum-Augmented Model of Future Volatility.** Full-text equation/data audit: [specification](../../../research/hunts/zakamulin_7116239_momentum_augmented_volatility_spec.md). A separate forecast engine now implements BRV, D-BRV, MARV, and D-MARV, including recursive 240-observation OOS estimation, HAC(12) in-sample fits, and 21 French return series. Focused unit/no-lookahead tests pass. The full data-backed replication is running; do not treat it as validated until the Actions report and source-to-paper metrics have been reviewed.
- **SSRN 7318318 — Common-signal TSMOM.** Ten-dataset daily French replication completed in Actions run [46193066358](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46193066358). The report records mean OOS results and the volatility-timing versus CAGR/drawdown trade-off in the full-text audit.
- **Zhou, Zhu & Qiang (2012) GMA.** The reconstructed 1926–2011 proxy data builder and focused tests pass. A new benchmark report job compares the paper-rule GMA with a 200-day MA, buy-and-hold, and risk-free cash. The input remains a documented historical proxy, not a CRSP-exact reproduction.


#### Zhou 2012 GMA proxy backtest (completed 2026-11-28)

Run [46195484630](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46195484630) rebuilt the 22,441-row 1926-07–2011-03 proxy panel, passed the focused tests, and ran both constant-volatility and point-in-time GARCH(1,1) GMA variants. **These numbers are provisional:** subsequent paper-parity review corrected the return convention to log excess returns, the unconditional-moment warm-up treatment, and the historical Schwert/Welch-Goyal cache construction. A corrected rerun is in progress; do not treat the table below as the final Zhou replication:

| Variant | CAGR | Sharpe | Max drawdown | Annualized vol |
|---|---:|---:|---:|---:|
| GMA constant-vol | 7.61% | 0.561 | -28.85% | 7.80% |
| GMA GARCH(1,1), 5-year window / 21-session refit | 8.45% | 0.589 | -29.32% | 8.91% |
| 200-day MA | 9.99% | 0.607 | -42.02% | 11.37% |
| Buy and hold | 9.20% | 0.395 | -84.10% | 18.22% |
| Risk-free | 3.31% | 0.000 | 0.00% | 0.20% |

Both GMA variants materially reduce drawdown against buy-and-hold on this proxy, but neither beats the 200-day MA on CAGR or Sharpe. GARCH improves the constant-vol GMA's CAGR/Sharpe modestly with a similar drawdown. The GARCH estimation window/refit cadence are explicit implementation choices, not parameters fully fixed by the paper. Do not call these results a CRSP-exact replication.
