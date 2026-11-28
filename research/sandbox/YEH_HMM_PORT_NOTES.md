# Yeh (2026) HMM Tactical Allocation — Port Notes

## Status

**Reproducibility corrections staged on `research/yeh-hmm-reproducibility`; not yet executed.** The standalone entry point now defaults to the author's pinned CSV snapshot and reports monthly-frequency metrics alongside the published reference figures.  
Code: [sandbox_strategy_yeh_hmm.py](./sandbox_strategy_yeh_hmm.py)

The implementation is committed on `main` under `research/sandbox/`. It is not registered with the production runner. It now has a `main()` and can be launched directly from the repository root.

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
- The sandbox implementation and new tests have not yet been executed in a Python runtime. No performance claim is made for this port.
- The standalone default loads the upstream data files from the exact source commit `eef9180c96705df65bfc1bf2dcef255eeb577317`, not current Yahoo data. It compounds our daily framework returns to monthly frequency and uses the author's monthly IRX/1200 risk-free convention. This normalizes frequency and sample, but it does not make the custom HMM fit or framework fee accounting identical to the upstream `hmmlearn` monthly backtest.

## Next validation steps

1. Run import/compile and synthetic unit tests.
2. Load the authors' two CSV snapshots locally and compare monthly features against the source `build_monthly`.
3. Compare shared-HMM outputs with the original hmmlearn implementation, documenting local-optimum differences.
4. Reproduce the paper's OOS window and benchmark results with identical 10 bp costs.
5. Compare the port against existing `strategy_verma_hmm.py`, `strategy_breadth_hmm.py`, and `strategy_shu_jump.py` only on identical dates, assets, and execution assumptions.


## Direct execution and comparison

Run directly from Spyder (Run button) or from the repository root:

```bash
python research/sandbox/sandbox_strategy_yeh_hmm.py
```

There are no command-line arguments or interactive prompts. Edit the constants at the top of `main()`:

- `DATA_SOURCE = "author_snapshot"` (default): loads the authors' exact committed `prices.csv` and `macro.csv` from pinned commit `eef9180c96705df65bfc1bf2dcef255eeb577317`.
- `DATA_SOURCE = "yahoo"`: downloads refreshed adjusted Yahoo data from `START_DATE` through the latest available date (or `END_DATE`).
- `OUTPUT_CSV`: optionally saves daily equity, returns, and target weights.

The script prints daily statistics and monthly-frequency statistics on the same sample/risk-free convention as the paper, followed by the author's published OOS reference table. A GitHub Actions workflow runs the six sandbox tests and the full snapshot backtest on every branch push/PR update. This is a diagnostic comparison, not a claim of exact replication: our HMM EM engine and daily framework fee accounting differ from the author's original `hmmlearn` monthly implementation. The first run must confirm the actual monthly observation count and dates before comparing headline metrics.
