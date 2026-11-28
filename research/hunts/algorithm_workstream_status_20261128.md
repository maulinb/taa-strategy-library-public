# Algorithm Workstream Status — 2026-11-28

Repository: \`maulinb/taa-strategy-library-public\`, branch \`main\`.

This is an execution ledger, not a claim that every candidate is production-ready. A paper is only promoted after full-text rules, timing, tests, and reproducible backtest outputs are reconciled.

## Active implementation inventory

| Paper / algorithm | Code location | Focused tests | Full backtest / evidence | Status |
|---|---|---|---|---|
| SSRN 6792618 — Industry Rotation Using Market-State Similarity | \`research/sandbox/zakamulin_indrot_fulltext.py\` | \`tests/test_zakamulin_indrot_fulltext.py\` | French-data run completed; baseline closely matches paper, MDD difference remains under audit | Implemented; replication audit open |
| SSRN 6376479 — Optimal Regime-Dependent Allocation | \`research/sandbox/zakamulin_regime_optimal_fulltext.py\` | \`tests/test_zakamulin_regime_optimal_fulltext.py\` | Fixed-training research extension completed; reconcile exact paper reporting and benchmark | Implemented; replication audit open |
| SSRN 6910478 — Does Momentum Time Risk Rather Than Returns? | \`research/sandbox/zakamulin_momentum_risk_timing.py\` | \`tests/test_zakamulin_momentum_risk_timing.py\` | French-data backtest job queued/running | Implemented; new focused tests added |
| SSRN 7318318 — Common Signals / Long-Only TSMOM | \`research/sandbox/zakamulin_common_signal_tsmom.py\`; ten-dataset version: \`research/sandbox/zakamulin_ten_dataset_tsmom.py\` | \`tests/test_zakamulin_common_signal_tsmom.py\`; \`tests/test_zakamulin_ten_dataset_tsmom.py\` | 30-industry extension and ten-dataset paper run in French-data workflow | Implemented; full ten-dataset validation pending |
| SSRN 7116239 — Momentum-Augmented Future Volatility | \`research/sandbox/zakamulin_momentum_augmented_volatility.py\` | \`tests/test_zakamulin_7116239.py\` | Dedicated 21-series forecast build and OOS scoring workflow queued/running | Implemented; numerical replication audit open |
| Zhou, Zhu & Qiang (2012) — GMA | \`research/sandbox/sandbox_strategy_zhou_zhu_qiang_2012.py\` | \`tests/test_zhou_zhu_qiang_2012_gma.py\` | Proxy-data benchmark job queued/running; reconstructed proxy is not CRSP-identical | Implemented; data-proxy limitation explicit |

## Immediate parallel workstreams

1. **Replication validation:** reconcile each paper's tables, sample dates, benchmarks, and reported performance against generated outputs. Do not tune rules to match results.
2. **6910478:** verify annual expanding-window log-GARCH-X timing, exposure calibration, and the OOS forecast/exposure results.
3. **7318318:** finish the ten-dataset run; keep the 30-industry test explicitly labeled as an extension, not the paper's full universe.
4. **7116239:** finish daily-source cache generation, recursive OOS forecast scoring, HAC coefficient exports, and paper-table comparison.
5. **Zhou GMA:** compare GMA with MA200, buy-and-hold, and risk-free baselines; preserve the distinction between paper inputs and reconstructed proxy inputs.
6. **Next-paper extraction:** after the active runs, start SSRN 4282126 (transaction-cost-optimal trend following) and SSRN 4217513 (two-state regime-switching optimal trend following), only from verified full text.

## Guardrails

- Keep all new algorithms in \`research/sandbox/\` until validation is complete.
- Do not edit the shared \`Algo.run()\`, result accounting, or production registries to make a candidate pass.
- Use one decision/execution lag, explicit point-in-time training cutoffs, and no future observations in features, parameter estimation, or normalization.
- Preserve original paper variants separately from extensions, approximations, and robustness checks.
- A passing unit test is not a completed replication. Require full backtest output and a written paper-vs-code reconciliation.
- Use GitHub Actions focused strategy workflows for algorithm-specific tests; do not block unrelated algorithm work on full repository CI.
