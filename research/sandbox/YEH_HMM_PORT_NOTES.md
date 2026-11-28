# Yeh (2026) HMM Tactical Allocation — Port Notes

## Status

**Reproducibility run completed on `research/yeh-hmm-reproducibility` (GitHub Actions run 46163545500).** Seven sandbox tests passed; the original upstream pipeline and our full snapshot backtest both ran successfully. The port does **not** reproduce the paper's strategy metrics, so this remains research-only and is not registered with the production runner.  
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
3. Training regime moments use forward-backward smoothed probabilities recomputed from the final fitted HMM parameters; the EM helper's returned `gamma` is from the E-step immediately before its final M-step and is therefore not reused. Live decisions use only `regime_models.forward_filter`.
4. Shared `regime_models.py` is reused. Its EM implementation can converge to different local optima from the authors' hmmlearn fit; results must therefore be treated as a port, not presumed bit-for-bit replication.
5. The optimizer now raises on failure or infeasible weights rather than silently using a failed solution.
6. Cash is represented as synthetic `_CASH`, avoiding an external ticker role. Its daily gross return uses the previous close's annualized ^IRX yield converted to a daily effective rate. Missing daily ^IRX values are forward-filled only after the observation date, preserving causality.
7. Daily B is built as a buy-and-hold drift path between monthly targets. The framework's generic scalar fee would otherwise charge turnover on every daily weight reset, so it is disabled and 10bp costs are applied explicitly only on initial deployment and monthly target changes. Fees are deducted on the first return interval after each trade, matching the author's monthly backtest convention.

## Important reproduction caveats

- The authors' data are a Yahoo snapshot, not point-in-time macro vintages.
- ^TNX and ^IRX are Yahoo index series, not direct FRED observations; the source's precise vintage/revision behavior is not established. The committed macro CSV contains six missing yield observations; the port now preserves asset-price rows and handles macro data separately rather than dropping all six dates.
- The shared HMM implementation uses a different EM implementation and initialization strategy from hmmlearn. State labels are sorted by the SPY-return feature, but local optima may differ.
- The source reports 223 OOS months (Dec 2007–Jun 2026). The monthly diagnostic excludes AlgoResult's synthetic flat first signal-date row so the comparison starts on the first actual holding month.
- The authors' README reports the regime strategy's lower drawdown, but no statistically significant Sharpe improvement. The port must be compared on the exact common OOS dates against the supplied baseline definitions.
- GitHub Actions executed the sandbox tests and the full author-snapshot backtest successfully. Seven tests passed; the reproducibility workflow also ran the original upstream pipeline.
- The standalone default loads the upstream data files from exact source commit `eef9180c96705df65bfc1bf2dcef255eeb577317`. The original upstream `hmmlearn` pipeline reproduced its reported results closely: 223 OOS months; 8.14% annual return, 9.92% vol, 0.704 Sharpe, 1.190 Sortino, -18.62% max drawdown, 0.437 Calmar. The port's same-sample monthly diagnostic returned 5.23% annual return, 10.46% vol, 0.4125 Sharpe, 0.5152 Sortino, -30.71% max drawdown, 0.1702 Calmar. The large gap means the port is **not validated as a faithful implementation**. Differences likely remain in HMM fitting/local optimum, features, optimizer inputs, or execution/fee semantics; these need to be isolated before production promotion.

## Next validation steps

1. Run import/compile and synthetic unit tests.
2. Load the authors' two CSV snapshots locally and compare monthly features against the source `build_monthly`.
3. Compare shared-HMM outputs with the original hmmlearn implementation, documenting local-optimum differences.
4. Reproduce the paper's OOS window and benchmark results with identical 10 bp costs.
5. Diagnose the material gap between the upstream reference and this port before any production promotion. Compare fitted HMM states/posteriors, monthly features, conditional moments, target weights, and turnover/costs step-by-step.
6. Only after the port matches the upstream monthly targets and OOS performance should it be considered for production registration. Until then, retain it in `research/sandbox/`.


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
