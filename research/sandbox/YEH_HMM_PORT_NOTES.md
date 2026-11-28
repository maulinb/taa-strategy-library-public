# Yeh (2026) HMM Tactical Allocation — Port Notes

## Status

**Sandbox implementation created; standalone entry point added, but not yet locally executed or validated.**  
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
3. Training regime moments use the HMM fit's posterior `gamma` (forward-backward smoothed probabilities); live decisions use only `regime_models.forward_filter`.
4. Shared `regime_models.py` is reused. Its EM implementation can converge to different local optima from the authors' hmmlearn fit; results must therefore be treated as a port, not presumed bit-for-bit replication.
5. The optimizer now raises on failure or infeasible weights rather than silently using a failed solution.
6. Cash is represented as synthetic `_CASH`, avoiding an external ticker role. Its daily gross return uses the previous close's annualized ^IRX yield converted to a daily effective rate.
7. The AlgoResult fee is set to 10 bps, so the library's drift-aware turnover accounting applies transaction costs. This still needs reconciliation against the authors' first-entry and drift-adjustment conventions in a local run.

## Important reproduction caveats

- The authors' data are a Yahoo snapshot, not point-in-time macro vintages.
- ^TNX and ^IRX are Yahoo index series, not direct FRED observations; the source's precise vintage/revision behavior is not established.
- The shared HMM implementation uses a different EM implementation and initialization strategy from hmmlearn. State labels are sorted by the SPY-return feature, but local optima may differ.
- The source reports 223 OOS months (Dec 2007–Jun 2026). The library's exact first/last signal and execution dates must be checked after running.
- The authors' README reports the regime strategy's lower drawdown, but no statistically significant Sharpe improvement. The port must be compared on the exact common OOS dates against the supplied baseline definitions.
- The sandbox implementation has not yet been run in the user's local Spyder/Anaconda environment. No performance claim is made for this port.

## Next validation steps

1. Run import/compile and synthetic unit tests.
2. Load the authors' two CSV snapshots locally and compare monthly features against the source `build_monthly`.
3. Compare shared-HMM outputs with the original hmmlearn implementation, documenting local-optimum differences.
4. Reproduce the paper's OOS window and benchmark results with identical 10 bp costs.
5. Compare the port against existing `strategy_verma_hmm.py`, `strategy_breadth_hmm.py`, and `strategy_shu_jump.py` only on identical dates, assets, and execution assumptions.


## Direct execution

From the repository root, install the strategy's dependencies (including `yfinance`) and run:

```bash
python research/sandbox/sandbox_strategy_yeh_hmm.py --start 2004-11-18
```

Optional arguments:

- `--end YYYY-MM-DD`: exclusive Yahoo Finance end date.
- `--output results/yeh_hmm_standalone.csv`: save daily equity, returns, and target weights.

The standalone entry point downloads adjusted Yahoo prices for SPY, TLT, GLD, ^VIX, ^TNX, and ^IRX, calls the same `YehHMMTactical.run()` used by the library, and prints CAGR, annualized volatility, Sharpe, maximum drawdown, final wealth, and weight-change frequency. It does not apply a second signal shift; `AlgoResult` handles the one-day execution lag. The standalone output is a convenience harness, not a substitute for validating against the authors' committed CSV snapshots and exact benchmark conventions.
