# Zakamulin Paper 2 — Rethinking Trend Following: Optimal Regime-Dependent Allocation

Source: Valeriy Zakamulin (2026), “Rethinking Trend Following: Optimal Regime-Dependent Allocation”
- SSRN: https://ssrn.com/abstract=6376479
- SSRN PDF landing/download: https://papers.ssrn.com/sol3/Delivery.cfm/6376479.pdf?abstractid=6376479&mirid=1
- Author page: https://papers.ssrn.com/sol3/cf_dev/AbsByAuth.cfm?per_id=356177
- Posted: 31 March 2026; 33 pages; date written 9 March 2026.

## Why this is a strong second candidate

This paper addresses a different question from conventional time-series momentum: after a trend regime is detected, how much capital should be allocated in that regime? Its central contribution is regime-specific exposure derived from a Sharpe-ratio maximization problem, rather than imposing a fixed +100% / -100% exposure.

The abstract claims the rule is tractable for an arbitrary number of regimes, nests standard trend-following strategies as special cases, and improves out-of-sample risk-adjusted performance versus Moskowitz, Ooi & Pedersen (2012) time-series momentum and Goulding, Harvey & Mazzoleni (2023) dynamic-speed momentum.

## What is currently supported by accessible sources

The April 22, 2026 CXO technical summary reports:
- Regime detection variants: 2 regimes (Bull/Bear) or 4 regimes (Bull/Correction/Bear/Rebound).
- For each regime, estimate historical gross Sharpe and choose exposure from those regime-specific estimates.
- The regime with the highest estimated Sharpe receives 100% long exposure.
- Other regimes' exposures are scaled down according to relative signal-to-noise ratios.
- Sufficiently negative estimates can imply up to 100% short exposure; weak/noisy estimates imply exposure near zero.
- U.S. value-weighted equity portfolios begin July 1926; 14 developed-market country indices begin January 1975 (Canada 1977); 18 U.S. factor/characteristic portfolios begin July 1963.
- Expanding-window Sharpe estimation: initial U.S. training sample ends December 1968; international training sample ends December 2003; factor/characteristic portfolio training sample ends December 1997.
- Data are evaluated through December 2025.

Sources:
- CXO Advisory, “Regime-Optimal Trend Following” (22 April 2026): https://www.cxoadvisory.com/technical-trading/regime-optimal-trend-following/
- SSRN abstract: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6376479

## Important implementation warning

Do not copy an independent website's proxy implementation and call it the paper. A public strategy guide offers a two-state price-vs-10-month-SMA approximation, a clipped Sharpe/exposure mapping, and a zero floor in bear states, but explicitly labels these choices as its own assumptions because the paper's exact regime detector and exposure equation are not specified in that guide. The paper itself supports two- and four-state variants and expanding-window training; the proxy's 10M-SMA rule is not verified as the author's rule.

A public independent backtest reports its own 2003–2026 results, but those results are not the author's backtest and should not be used as a paper replication or benchmark.

## Novelty / repository overlap to audit

This paper's novelty is the **exposure optimizer conditional on a detected trend regime**. It should not be conflated with:
- existing moving-average / trend-timing strategies that only switch long/cash or long/short;
- the 2022 Zakamulin & Giner paper on optimal trend-following rule/detection in two-state regime-switching models (SSRN 4217513);
- existing HAA/BAA or generic regime-allocation strategies that use unrelated signals or fixed exposures.

Before coding, inspect the existing root strategy files for TSMOM, trend, and regime exposure, and compare the actual formula rather than names alone.

## Exact full-text items required before implementation

1. Formal definition of the regime process and how 2-state vs 4-state labels are detected.
2. Exact regime-specific Sharpe estimator and whether it uses gross arithmetic returns, excess returns, or another convention.
3. Derivation of the optimal exposure formula and all constraints (long-only, shorting, leverage, normalization).
4. Expanding-window training schedule, initial sample dates, and any re-estimation frequency.
5. Whether the regime used for month t is known at the close of t or requires a lag; precise execution timing.
6. Portfolio universes and the exact return series for each experiment.
7. Author-reported table/figure values for Sharpe, volatility, drawdown, turnover, and robustness.
8. Transaction-cost assumptions and whether the results are net or gross.
9. Treatment of estimation error, small regime sample counts, and any regularization / shrinkage.

## Proposed implementation plan

- Keep any code in `research/sandbox/` until paper equations and data parity are verified.
- Implement 2-state and 4-state variants as separate modes only if the paper defines both fully.
- Start with the U.S. market series because it has the longest history and the clearest training/evaluation split.
- Re-estimate only at the paper's fixed training cutoffs (five-year increments for the U.S. market experiment); hold each fitted regime-weight vector fixed for its OOS period. Do not update weights monthly inside an OOS window.
- Compare against buy-and-hold, conventional TSMOM, the relevant existing library trend strategies, and fixed long/cash or long/short baselines.
- Report CAGR, volatility, Sharpe, max drawdown, turnover, exposure by regime, and walk-forward results.
- Add future-perturbation tests for regime labels, Sharpe estimates, and exposure weights.
- Provide a direct `main()` with hard-coded defaults for Spyder; no CLI prompts.
- Use the inherited `Algo.run()` path and implement `run_daily_direct()`; do not override the base runner.

## Status

High-priority second candidate. Full-text formulas and timing are verified. A sandbox implementation now exists at `research/sandbox/zakamulin_regime_optimal_fulltext.py`, with focused tests at `tests/test_zakamulin_regime_optimal_fulltext.py`. It uses the French daily 48-industry VW panel, daily Mkt-RF, and RF; compounds to actual last-trading-day monthly labels; estimates the paper's m/q score from lagged regime/return pairs; and supports the paper's U.S. five-year training cutoffs from 1968 through 2003. At each cutoff, industries without a complete estimate across all regimes are excluded using training data only. The 48-industry equal-weighted composite is explicitly an investable extension, not the paper's total-market or 18-characteristic-portfolio experiment. A French-data backtest completed for all eight U.S. training cutoffs (1968, 1973, 1978, 1983, 1988, 1993, 1998, 2003), OOS through 2025-12. The 4-state 48-industry extension achieved OOS excess Sharpe 0.58-0.69 and max drawdown -20.83% to -28.57%; the matched passive equal-weight industry benchmark had excess Sharpe 0.43-0.59 and max drawdown -52.70%. Best 4-state example was train-through-1978: CAGR 10.31%, excess Sharpe 0.68, max drawdown -24.50%, versus matched passive CAGR 12.64%, excess Sharpe 0.56, max drawdown -52.70%. The 2-state extension was less consistent (excess Sharpe 0.45-0.60). These are exploratory 48-industry composite results, not the paper's total-market or 18-characteristic-portfolio replication; transaction costs are not included. The matched-universe French-data backtest is recorded in the GitHub Actions artifact from the Zakamulin French-data research workflow.

## Full-text correction (2026-11-28)

The actual 33-page PDF has now been extracted and read. The paper's exact Sharpe-optimal regime score is `m_s/q_s`, where `m_s=E[r|s]` and `q_s=E[r^2|s]` is the conditional second moment (not standard deviation or variance). Normalize scores by the largest positive score and lower-clip the normalized result at -1: `w_s=max((mhat_s/qhat_s)/max_j(mhat_j/qhat_j), -1)`. The 2-state detector is the sign of the arithmetic sum of the current and preceding 11 monthly excess returns (not compounded returns); this convention is validated by near-exact U.S. Table 2/5 parity. The 4-state detector combines that trailing 12-month arithmetic-sum sign (slow) and the current 1-month excess-return sign (fast). The 4-state detector combines trailing 12-month sign (slow) and trailing 1-month sign (fast). Reported experiments estimate weights in fixed training windows and hold them fixed OOS; e.g. U.S. market training 1926-07 through 1968-12, OOS from 1969-01. The existing library's `abs(mean)/std` score and monthly expanding update are not the paper's reported estimator/protocol. See [four-paper full-text audit](zakamulin_four_papers_fulltext_audit_20261128.md).


## Paper-faithful U.S. market replication — 2026-11-28

A separate single-market replication now targets the paper's principal U.S. market experiments (Tables 2 and 5), rather than relying only on the 48-industry extension above.

- Implementation: `research/sandbox/zakamulin_regime_optimal_market.py`; tests: `tests/test_zakamulin_regime_optimal_market.py`; workflow: `.github/workflows/zakamulin-6376479-market.yml`.
- Data: Kenneth French **FF3** monthly market excess return and RF, July 1926–December 2025. FF5 was initially used, but its history begins too late for the paper's training window; both 6376479 and 4217513 were switched to FF3.
- Method: the paper's 12-month cumulative excess-return two-state detector; four-state detector combining 12-month and 1-month signs; regime exposures from conditional mean / conditional second moment; training cutoffs every five years from 1968 through 2003; weights held fixed out of sample.
- Sharpe convention: the paper defines the strategy return as a weighted **excess return**, so its Sharpe denominator is the standard deviation of that excess return. The DSM fit and reported Sharpe were corrected to use this convention.
- Focused tests and empirical backtest passed in workflow run `46207035421` (commit `f60be9160205344bffdb4586c4e2e510926a9f44`); artifact `zakamulin-6376479-us-market-results`.

**1968 training-cutoff comparison (paper vs current replication):**

| Metric | Paper 2-state | Current 2-state | Paper 4-state | Current 4-state |
|---|---:|---:|---:|---:|
| OPT Bull weight | 1.00 | 1.00 | 1.00 | 1.00 |
| OPT Correction weight | — | — | 0.61 | 0.633 |
| OPT Bear weight | 0.05 | 0.100 | 0.01 | -0.012 |
| OPT Rebound weight | — | — | 0.09 | 0.175 |
| OPT OOS Sharpe | 0.559 | 0.502 | 0.625 | 0.572 |
| Benchmark | TSM 0.413 | TSM 0.300 | DSM 0.504 | DSM 0.449 |

The four-state exposure estimates are directionally close to the paper's reported weights, but the OOS Sharpe ratios are materially lower; the two-state Bear exposure also differs. This is **not yet an exact empirical replication**. Next checks are the precise market-data vintage/series, trailing-return convention and date alignment, and the paper's exact benchmark/Sharpe calculation. Do not tune weights to force the published table.

## Exact 18-French-portfolio experiment (Section 9 / Table 8) — 2026-11-29

A separate implementation now covers the paper's 18 diversified portfolio datasets; the earlier 48-industry market-regime extension is not a substitute for this experiment.

- Data builder: `data/pull_french_6376479_monthly.py`; runner: `research/sandbox/zakamulin_regime_optimal_18_datasets.py`; focused tests: `tests/test_zakamulin_regime_optimal_18_datasets.py`; workflow: `.github/workflows/zakamulin-6376479-18-datasets.yml`.
- The 18 value-weighted datasets follow Table 1 order: Size/BM; Size/Accruals; Size/Beta; Size/Investment; Size/Net Share Issues; Size/OP; Size/Short Reversal; Size/Momentum; Size/Long Reversal; Size/Residual Variance; Size/Variance; OP/Investment; BM/OP; BM/Investment; 30 Industries; Size/BM/Investment; Size/BM/OP; Size/OP/Investment.
- All are aligned to July 1963-December 2025. The fixed training sample is July 1963-December 1997; OOS is January 1998-December 2025.
- **Per-asset regime detection:** the 12-month compounded excess return and 1-month excess return of each constituent portfolio determine that asset's 2-state/4-state regime. Signals at month t are applied to month t+1.
- **Strategies:** 2-state TSM (slow signal); 2-state OPT (asset/state (m_s/q_s) exposure normalized by each asset's largest positive score and clipped at -1); 4-state DSM (slow/fast signal mix); 4-state OPT (four per-asset/state (m_s/q_s) exposures). Diversified strategy returns are the simple equal-weighted average across constituent portfolios; no extra volatility scaling is introduced.
- The DSM mixing coefficients are asset-specific and constrained to [0,1]. The paper specifies in-sample optimization but does not fully spell out a numerical optimizer in the text; the implementation jointly optimizes the correction/rebound coefficients for each asset's unconditional in-sample Sharpe, with bull/bear coefficients immaterial because slow and fast signals agree there. This is an explicit implementation convention to verify against Table 8, not a hidden tuning step.
- The published Table 8 average Sharpe ratios are TSM(2-state) 0.208, OPT(2-state) 0.506, DIF 0.299; DSM(4-state) 0.496, OPT(4-state) 0.628, DIF 0.132. All 18 row-level Table 8 values are encoded for direct comparison.

The French library currently uses CIZ-based monthly returns from January 2025 onward, while legacy FIZ monthly returns apply through December 2024. This is the contemporary French data vintage corresponding to the paper's Dec-2025 endpoint. The French FF3 RF field is the standard one-month bill return. The full data/backtest workflow is queued; do not claim Table 8 reproduced until the artifact is inspected.


## Source-aligned U.S. Table 2 / Table 5 replication — 2026-12-01

The earlier 1968-cutoff comparison above is superseded. It used the compound-return regime diagnostic and, for one intermediate revision, incorrectly constrained the direct DSM transitional exposures to [0,1]. The full paper's signal and equation (20) resolve both points:

- The slow signal is the arithmetic sum of the current and preceding 11 monthly excess returns. The paper's 1968-cutoff Table 2 and Table 5 values independently identify this convention: it reproduces both benchmark and OPT Sharpe ratios to within 0.001.
- In DSM, the mixing parameters alpha_Correction and alpha_Rebound are each constrained to [0,1]. The resulting direct portfolio exposures are w_Correction = 1 - 2*alpha_Correction and w_Rebound = -1 + 2*alpha_Rebound, so each exposure lies in [-1,1]. The implementation now optimizes alpha on [0,1] and explicitly maps alpha to signed exposure. It does not constrain direct exposures to [0,1].
- The paper's OPT score remains m_s / q_s, where q_s is the conditional second moment; weights are normalized by the largest positive score and lower-clipped at -1. Fixed training windows are held unchanged OOS.

Dedicated workflow [46548830030](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46548830030) passed compilation, focused tests, Tables 2/5 backtest, cost validation, regime-convention audit, and artifact upload on commit 19db0089ede6b296498e2e366a35c68cbe8fb000. Artifact zakamulin-6376479-us-market-results (15440501072) was downloaded and inspected.

**U.S. market OOS replication, training July 1926–December 1968, OOS January 1969–December 2025:**

| Metric | Paper | Replication | Absolute difference |
|---|---:|---:|---:|
| TSM 2-state Sharpe | 0.413 | 0.412799 | 0.000201 |
| OPT 2-state Sharpe | 0.559 | 0.558265 | 0.000735 |
| OPT Bear weight, 2-state | 0.05 | 0.052274 | 0.002274 |
| DSM 4-state Sharpe | 0.504 | 0.503456 | 0.000544 |
| OPT 4-state Sharpe | 0.625 | 0.624240 | 0.000760 |
| OPT Correction weight | 0.61 | 0.608370 | 0.001630 |
| OPT Bear weight | 0.01 | 0.007192 | 0.002808 |
| OPT Rebound weight | 0.09 | 0.089289 | 0.000711 |

Across all eight expanding training cutoffs (1968 through 2003), maximum absolute Sharpe error is 0.00250 for 2-state OPT, 0.00208 for 2-state TSM, 0.00209 for 4-state OPT, and 0.00190 for DSM. This is a close source-aligned reproduction of the paper's U.S. Tables 2 and 5; small residuals are consistent with published three-decimal rounding / data-vintage differences.

**Cost sensitivity (medians across the eight fixed training cutoffs; one-way bps on drift-aware turnover):**

| Strategy | Cost | Median net CAGR | Median net Sharpe | Median MaxDD |
|---|---:|---:|---:|---:|
| OPT 2-state | 0 bp | 11.18% | 0.6554 | -22.33% |
| OPT 2-state | 10 bp | 11.10% | 0.6495 | -22.41% |
| TSM 2-state | 10 bp | 9.92% | 0.4734 | -39.60% |
| OPT 4-state | 0 bp | 9.63% | 0.7009 | -16.87% |
| OPT 4-state | 10 bp | 9.26% | 0.6584 | -17.39% |
| DSM 4-state | 10 bp | 9.47% | 0.5083 | -34.28% |

These are median dataset/cutoff-level diagnostics, not a single pooled portfolio result. The cost model is a transparent one-way bps sensitivity and does not include calibrated spreads, market impact, financing, or short-borrow costs. Transaction costs remain zero by default in the strategy implementation.

The U.S. market experiment is now **source-aligned and validated in the sandbox**. The separate 18-dataset Table 8 implementation still has a residual OPT-level Sharpe gap (+0.025 to +0.034 on the canonical excess-return Sharpe convention), so the overall paper implementation remains sandbox-only and is not promoted to the production registry. Existing strategy_zakamulin_opt.py remains untouched and retains its reconstruction label.
