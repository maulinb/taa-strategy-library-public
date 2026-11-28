# Yeh (2026) HMM Tactical Allocation — Port Notes

## Status

**Reproducibility run completed on `research/yeh-hmm-reproducibility` (GitHub Actions run 46164693843; documentation/import cleanup rerun 46164780451).** Seven sandbox tests passed; the original upstream pipeline and our full snapshot backtest both ran successfully. After matching both the authors' hmmlearn fit and their exact Gaussian forward/backward inference, the port's monthly weights and returns match the reference to tight numerical tolerances. It remains research-only pending final CI and review; it is not registered with the production runner.  
Code: [sandbox_strategy_yeh_hmm.py](./sandbox_strategy_yeh_hmm.py)

The implementation remains under `research/sandbox/` and is not registered with the production runner. It has a `main()` and can be launched directly from the repository root.

## Author dataset inspected

The authors' `data/` directory contains:

| File | Contents |
|---|---|
| `prices.csv` | Adjusted daily SPY, TLT, GLD prices |
| `macro.csv` | Daily ^VIX, ^TNX, ^IRX |
| `meta.json` | Source and sample metadata |

Metadata: 5,434 daily rows, 2004-11-18 through 2026-06-26; Yahoo Finance/yfinance snapshot fetched 2026-06-28 UTC. The six required Yahoo series are declared in the sandbox strategy's `DATA_SOURCES`.

## Paper and reference implementation inspected

- `regime_allocation/features.py`: feature engineering and monthly alignment.
- `regime_allocation/hmm_regime.py`: full-covariance Gaussian HMM, state ordering, forward filtering, smoothing.
- `regime_allocation/allocation.py`: weighted regime moments, Gaussian-mixture blending, long-only MV/min-variance optimizers.
- `regime_allocation/backtest.py`: expanding-window OOS loop, volatility target, smoothing, turnover-cost accounting.
- `demo/run_pipeline.py`: headline configuration and baseline comparisons.
- `paper/paper.tex`: methodology and empirical claims.

## Ported headline configuration

| Parameter | Value |
|---|---:|
| States | 3 |
| Initial training window | 36 months |
| Refit cadence | 12 months |
| Optimizer | Long-only mean-variance |
| Risk aversion | 6 |
| Per-asset cap | 70% |
| Annual volatility target | 10% |
| Weight smoothing | EW span 3 |
| Transaction costs | 10 bps |
| Risky assets | SPY, TLT, GLD |
| Cash proxy | prior-close ^IRX |

## Timing and implementation choices

1. Monthly observations are labeled with the **actual last trading day**, not the calendar month-end timestamp emitted by bare `resample("ME")`. A signal computed at the prior month-end is written to B on that decision date; the framework's single `B.shift(1)` then executes it on the next trading day.
2. HMM parameters and regime-conditional asset moments are refit on the expanding window every 12 months. Between refits, the current posterior is recomputed causally using the existing parameters and all observations through the decision month.
3. HMM fitting matches the upstream hmmlearn.GaussianHMM configuration: full covariance, n_iter=300, tol=1e-4, random_state=0, one fit per scheduled refit. The port uses exact copies of the authors' scipy-based Gaussian emission, forward-filter, and forward-backward routines. Training moments use smoothed probabilities; live decisions use only causal filtered probabilities.
4. The shared library's EM fitter is deliberately not used here: its initialization/restart and update details produced materially different regimes. The shared library's generic smoother also differs numerically from the source when HMM covariance matrices are near-singular: it adds diagonal regularization before Cholesky, while the reference uses scipy's multivariate_normal.logpdf(..., allow_singular=True). That changed smoothed training probabilities by as much as 0.999 and materially changed regime-conditional moments. The exact source inference routines are kept local to this sandbox strategy; production HMM implementations remain untouched.
5. The optimizer now raises on failure or infeasible weights rather than silently using a failed solution.
6. Cash is represented as synthetic `_CASH`, avoiding an external ticker role. Its daily gross return uses the previous close's annualized ^IRX yield converted to a daily effective rate. Missing daily ^IRX values are forward-filled only after the observation date, preserving causality.
7. Daily B is built as a buy-and-hold drift path between monthly targets. The framework's generic scalar fee would otherwise charge turnover on every daily weight reset, so it is disabled and 10bp costs are applied explicitly only on initial deployment and monthly target changes. Fees are deducted on the first return interval after each trade, matching the author's monthly backtest convention.

## Important reproduction caveats

- The authors' data are a Yahoo snapshot, not point-in-time macro vintages.
- ^TNX and ^IRX are Yahoo index series, not direct FRED observations; the source's precise vintage/revision behavior is not established. The committed macro CSV contains six missing yield observations; the port now preserves asset-price rows and handles macro data separately rather than dropping all six dates.
- HMM fitting and inference now follow the upstream implementation. Both the shared EM fitter and shared regularized smoother were rejected for this paper port because they changed fitted regimes/posterior moments.
- The source reports 223 OOS months (Dec 2007–Jun 2026). The monthly diagnostic excludes AlgoResult's synthetic flat first signal-date row so the comparison starts on the first actual holding month.
- The authors' README reports the regime strategy's lower drawdown, but no statistically significant Sharpe improvement. The port must be compared on the exact common OOS dates against the supplied baseline definitions.
- GitHub Actions ran seven sandbox tests, the author's original pipeline, the exact parity diagnostic, and our full author-snapshot backtest successfully.
- The original upstream pipeline on pinned commit `eef9180c96705df65bfc1bf2dcef255eeb577317` produced 223 OOS months and 8.14% annual return, 9.92% volatility, 0.704 Sharpe, 1.190 Sortino, -18.62% max drawdown, and 0.437 Calmar.
- **The large first gap (5.23% return / -30.71% MDD) was caused by using our shared EM fitter instead of the author's hmmlearn estimator.** Matching hmmlearn alone improved results substantially but still left target weights materially different.
- **The second gap was the smoother.** HMM parameters and filtered probabilities matched the source, but the shared library's smoothed posterior differed by up to 0.999 because its regularized Cholesky Gaussian density is not equivalent to the source's `multivariate_normal.logpdf(..., allow_singular=True)` for near-singular state covariances. Using the exact source inference routines closed the gap.
- On the final parity run, all 259 monthly asset returns and all 259 monthly feature rows matched exactly (maximum absolute difference 0). HMM parameters and causal filtered probabilities matched exactly at each of the 19 scheduled refits. The exact smoothed probabilities matched exactly. The resulting 223 monthly target rows matched with maximum absolute weight difference **2.04e-5** and mean absolute difference **1.80e-7**.
- The 223 monthly net returns matched with maximum absolute monthly difference **0.0001994** (about 2 basis points), mean absolute difference **0.0000120** (about 0.12 basis points), and correlation **0.99999953**. The small remaining difference is from representing the author's monthly cash/fee accounting through a daily engine; the port retains causal prior-close daily cash accrual rather than using the same month's end-of-month bill yield for the entire month.
- Final port monthly statistics: **8.13% annual return, 9.92% vol, 0.7037 Sharpe, 1.1889 Sortino, -18.61% MDD, 0.4368 Calmar**. Original reference: 8.14%, 9.92%, 0.704, 1.190, -18.62%, 0.437. These are effectively matched at headline precision.
- The port's daily-path MDD is -20.55%, deeper than the monthly -18.61% because daily data captures intra-month troughs. Daily stats should not be compared directly with the paper's monthly-frequency table.

## Next validation steps

1. Make the parity diagnostic enforce thresholds (not just print them) and add focused tests for the exact source inference routines.
2. Finish repository-wide lint, format, and CI checks.
3. Review the remaining sub-2bp monthly return differences; preserve causal daily cash accrual rather than introducing end-of-month yield look-ahead merely to force exact cash-return equality.
4. Merge the reviewed sandbox files to `main` only after all required checks pass. Keep the strategy out of the production registry until separately approved.


## Direct execution and comparison

Run directly from Spyder (Run button) or from the repository root:

```bash
python research/sandbox/sandbox_strategy_yeh_hmm.py
```

There are no command-line arguments or interactive prompts. Edit the constants at the top of `main()`:

- `DATA_SOURCE = "author_snapshot"` (default): loads the authors' exact committed `prices.csv` and `macro.csv` from pinned commit `eef9180c96705df65bfc1bf2dcef255eeb577317`.
- `DATA_SOURCE = "yahoo"`: downloads refreshed adjusted Yahoo data from `START_DATE` through the latest available date (or `END_DATE`).
- `OUTPUT_CSV`: optionally saves daily equity, returns, and target weights.

The script prints daily statistics and monthly-frequency statistics on the same OOS sample/risk-free convention as the paper, followed by the author's published reference table. GitHub Actions runs the sandbox tests, the original upstream reference pipeline, the source-vs-port parity diagnostic, and the full snapshot backtest. Current verified outcome: the port reproduces the source monthly target weights to within 2.1e-5 and monthly net returns to within 2 basis points.
