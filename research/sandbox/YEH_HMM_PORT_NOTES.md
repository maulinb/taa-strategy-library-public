# Yeh (2026) HMM Tactical Allocation — Port Notes

## Status

**Reproducibility run completed on `research/yeh-hmm-reproducibility` (GitHub Actions run 46164693843; documentation/import cleanup rerun 46164780451).** Seven sandbox tests passed; the original upstream pipeline and our full snapshot backtest both ran successfully. After switching to the authors' exact hmmlearn GaussianHMM fit procedure, the port's monthly metrics are close to the reference. It remains research-only pending final CI and review; it is not registered with the production runner.  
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
3. HMM fitting matches the upstream hmmlearn.GaussianHMM configuration: full covariance, n_iter=300, tol=1e-4, random_state=0, one fit per scheduled refit. The shared library's smoothed_probs and forward_filter routines are used with the fitted parameters; training moments use smoothed probabilities and live decisions use only causal filtered probabilities.
4. The shared library's EM fitter is deliberately not used here: its initialization/restart and update details produced materially different states and poor replication metrics. hmmlearn is imported locally by the sandbox strategy, leaving production HMM implementations untouched.
5. The optimizer now raises on failure or infeasible weights rather than silently using a failed solution.
6. Cash is represented as synthetic `_CASH`, avoiding an external ticker role. Its daily gross return uses the previous close's annualized ^IRX yield converted to a daily effective rate. Missing daily ^IRX values are forward-filled only after the observation date, preserving causality.
7. Daily B is built as a buy-and-hold drift path between monthly targets. The framework's generic scalar fee would otherwise charge turnover on every daily weight reset, so it is disabled and 10bp costs are applied explicitly only on initial deployment and monthly target changes. Fees are deducted on the first return interval after each trade, matching the author's monthly backtest convention.

## Important reproduction caveats

- The authors' data are a Yahoo snapshot, not point-in-time macro vintages.
- ^TNX and ^IRX are Yahoo index series, not direct FRED observations; the source's precise vintage/revision behavior is not established. The committed macro CSV contains six missing yield observations; the port now preserves asset-price rows and handles macro data separately rather than dropping all six dates.
- HMM fitting now uses the exact upstream hmmlearn estimator and settings. The shared library is retained only for inference recursions; this distinction is important because the previous shared-EM fit materially changed the strategy results.
- The source reports 223 OOS months (Dec 2007–Jun 2026). The monthly diagnostic excludes AlgoResult's synthetic flat first signal-date row so the comparison starts on the first actual holding month.
- The authors' README reports the regime strategy's lower drawdown, but no statistically significant Sharpe improvement. The port must be compared on the exact common OOS dates against the supplied baseline definitions.
- GitHub Actions executed the sandbox tests and both the upstream reference pipeline and our full author-snapshot backtest successfully. Seven tests passed.
- The original upstream pipeline on pinned commit `eef9180c96705df65bfc1bf2dcef255eeb577317` produced 223 OOS months and 8.14% annual return, 9.92% volatility, 0.704 Sharpe, 1.190 Sortino, -18.62% max drawdown, and 0.437 Calmar. This closely matches the paper's reported headline table.
- **Before correcting the HMM estimator**, our monthly diagnostic was 5.23% return, 10.46% vol, 0.4125 Sharpe, 0.5152 Sortino, -30.71% MDD, 0.1702 Calmar.
- **After matching the author's hmmlearn fit**, our monthly diagnostic on the same 223 OOS months improved to **8.42% return, 9.84% vol, 0.7361 Sharpe, 1.2451 Sortino, -17.00% MDD, 0.4951 Calmar**. This is now close to, and on several metrics slightly better than, the original reference (8.14%, 9.92%, 0.7044, 1.1898, -18.62%, 0.4371). This is not independent economic validation: monthly holdings, cash, and fees are represented through the library's daily engine.
- The standalone daily-path statistics are 8.42% CAGR, 10.17% annual volatility, 0.847 daily Sharpe, and -18.88% daily max drawdown. Use the **monthly-frequency diagnostic** for paper comparisons; daily-frequency volatility and Sharpe are not directly comparable to the paper's monthly figures.
- The major gap was traced to using the library's custom EM fit rather than the authors' hmmlearn.GaussianHMM fit. Replacing only the estimator with the source's exact full-covariance, 300-iteration, tolerance, and seed settings closed nearly all of the gap.

## Next validation steps

1. Confirm the latest reproduction workflow and repository-wide code-quality/CI checks are green.
2. Add a direct monthly-weight/turnover equivalence diagnostic against the upstream reference to isolate the remaining small return and drawdown differences.
3. Verify that the optional hmmlearn dependency is documented for this sandbox-only strategy and that no production dependency is changed unintentionally.
4. Only after review and a final clean workflow should the sandbox implementation be considered for production registration. Until then, retain it in `research/sandbox/`.


## Direct execution and comparison

Run directly from Spyder (Run button) or from the repository root:

```bash
python research/sandbox/sandbox_strategy_yeh_hmm.py
```

There are no command-line arguments or interactive prompts. Edit the constants at the top of `main()`:

- `DATA_SOURCE = "author_snapshot"` (default): loads the authors' exact committed `prices.csv` and `macro.csv` from pinned commit `eef9180c96705df65bfc1bf2dcef255eeb577317`.
- `DATA_SOURCE = "yahoo"`: downloads refreshed adjusted Yahoo data from `START_DATE` through the latest available date (or `END_DATE`).
- `OUTPUT_CSV`: optionally saves daily equity, returns, and target weights.

The script prints daily statistics and monthly-frequency statistics on the same sample/risk-free convention as the paper, followed by the author's published OOS reference table. GitHub Actions runs the sandbox tests, the original upstream reference pipeline, and the full snapshot port backtest. Current verified outcome: the upstream pipeline matches the README table closely, while the port materially underperforms it. This script is therefore a reproducibility diagnostic, not a validated replication.
