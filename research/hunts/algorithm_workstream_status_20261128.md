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


## Validation update (2026-11-28 22:20 UTC)

- The Zakamulin focused strategy workflow passed after adding tests for SSRN 6910478 and 7318318 (run 46195592984).
- The earlier French-data full backtest workflow passed all five steps: 6792618, 6376479, 6910478, 7318318 30-industry extension, and the 7318318 ten-dataset run (run 46194318824).
- 6910478 daily market OOS 1995–2025: buy-and-hold CAGR 11.21%, excess Sharpe 0.611, MDD -50.14%; long-only momentum CAGR 11.22%, excess Sharpe 0.735, MDD -20.06%; log-GARCH-X volatility timing CAGR 9.54%, excess Sharpe 0.759, MDD -17.33%.
- 7318318 ten-dataset arithmetic average, 1990–2025: market-momentum long-only CAGR 11.05%, excess Sharpe 0.669, MDD -31.40%; own-momentum long-only with EWMA volatility timing CAGR 7.21%, excess Sharpe 0.626, MDD -14.53%. These are historical research results, not a guarantee or production recommendation.
- 6792618 full-text 30-industry baseline currently reports CAGR 12.46%, excess Sharpe 0.82, MDD -23.75%; the paper reports a slightly different MDD (-20.92%), so the drawdown reconciliation remains open.
- 6376479 outputs currently represent 48-industry research extensions across multiple fixed training cutoffs; retain the extension label and do not present these numbers as a direct replication of the paper's original universe/protocol.
- 7116239 dedicated focused tests and full data/forecast build passed on run 46195648447. Its 21-series OOS score artifacts are available for the next paper-table comparison.
- Added full-text specifications for SSRN 4282126 and 4217513. Started the 4282126 Lo 20 daily SMA-crossover implementation and focused tests; workflow validation is queued. The 4217513 empirical pipeline is intentionally blocked until the pre-1926 U.S. series is sourced.
- Zhou GMA proxy rebuild and focused tests are running separately. The proxy is not CRSP-identical and must remain labeled accordingly.


## New implementation round

- SSRN 4282126: daily Lo 20 crossover/cost code and focused tests are in place. The paper-style full-sample search is kept separate from a 1952-1986 selection / 1987-2021 holdout robustness check.
- SSRN 4217513: the ESMSM theory and 100-lag constrained weight optimizer are implemented. The empirical U.S. path uses Schwert 1875-1925, instrumented pre-1920 RF, observed 1920-1933 Treasury yields, and French CRSP-based monthly market/RF data from July 1926. January-June 1926 remain a disclosed gap.
- Schwert source data are restricted from redistribution. The builder writes a git-ignored local cache; no source data are included in workflow artifacts.
- Latest focused CI, 7116239+4282126 full validation, and 4217513 empirical jobs are queued/pending as of this ledger update. Do not mark the new round validated until their runs complete.


## Main-branch continuation — 2026-11-29

- All work in this continuation was committed directly to `main`; no branches were created.
- SSRN 5511318 (Han, Liu, Xu & Zhou): separated the paper's same-day monthly gate convention used for in-sample parameter scoring from the causal close-of-day convention used for next-session execution. Added a month-boundary regression test proving that the next month's gate does not retroactively alter the final return of the prior month. Commits: `31cabb7` (state-machine convention), `804ed88` (test formatting). The focused research-paper workflow was corrected to run from `main`; run 46227499151 was still in progress at the time of this update.
- SSRN 5539560 (Zakamulin, entropy-regularized softmax Sharpe): tightened the monthly data contract. The allocator now rejects duplicate calendar months and duplicate asset columns instead of silently accepting ambiguous observations; added regression tests. Commits: `642cac8` (validation), `075d199` (tests).
- Triggered the dedicated softmax unit-test workflow (run 46227523385) and 12-French-panel build/backtest workflow (run 46227523426). Both were still running at the time of this update; do not mark either as passed until their final conclusions and artifacts are inspected.
- Next: inspect the French 12-panel builder output, then run the complete SSRN 5539560 backtest and reconcile each dataset, theta calibration, and global superiority tests against the paper. Separately inspect the 5511318 test run before accepting the month-gate fix.


## Validation status update — 2026-11-29 05:05 UTC

- SSRN 5539560 focused unit/parser/backtest tests passed on main (run 46227523426, job `focused-parser-tests`; and focused allocator run 46227523385). This includes the new duplicate-calendar-month and duplicate-asset-column rejection tests.
- The 12-panel monthly French data builder is now running as the next job in run 46227523426. Its final cache coverage and the downstream full backtest are not yet available.
- SSRN 5511318 / 7681385 research-paper tests remain in progress in runs 46227491712 and 46227499151. The latter was triggered after the workflow path cleanup.


## Focused-test completion — 2026-11-29 05:06 UTC

- SSRN 5511318 / SSRN 7681385 focused tests passed on main: 19 passed in 3.86s (run 46227499151; duplicate earlier run 46227491712 also passed). The added paper-exact month-boundary regression is included.
- SSRN 5539560 softmax allocator focused tests passed: 13 passed in 0.59s (run 46227523385). The data workflow's parser/backtest unit-test stage also passed (run 46227523426, job `focused-parser-tests`).
- The 12-dataset French panel builder and downstream 12-universe backtest remain in progress. No empirical replication result is claimed until the workflow artifacts are inspected.


## French archive parser issue found and corrected — 2026-11-29 05:07 UTC

- The first SSRN 5539560 data-build attempt exposed a real source-format mismatch: the current Ken French size archive labels deciles `2-Dec` through `9-Dec`, while the parser only recognized `Dec 2` through `Dec 9`. The parser failed closed rather than silently selecting the wrong columns.
- Corrected the parser to recognize both published label conventions and to select the ten decile columns from the full 19-column size table. Added regression tests for the actual 19-column header and the alternate `Dec N` naming. Commits: `00f4647`, `a4d42b5`, `de27ec9`, `a65d2cd`.
- The failed first build is recorded as a data-parser blocker, not a strategy-test failure. The latest parser/backtest workflow is run 46227727691; its parser test and panel build are pending. The full backtest remains gated on a successful 12-panel build.
