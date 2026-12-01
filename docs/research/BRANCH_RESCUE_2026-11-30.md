# Research branch rescue — 2026-11-30

This note records selective source-file integration from stale research branches onto `main`.
No stale branch was merged wholesale. No research strategy was promoted to the production registry by this work.

## Integrated on main

- **Wasserstein BCZ DRO**: pure optimizer/calibration core, strategy adapter, full-universe and sector-universe validation runners, focused unit tests, results note, price-panel builders, and backtest workflow. Source branch: `research/bcz-wass-dro-v2`.
- **Trend/crash research prototypes**: shared helper, S&P time-series momentum, Neely technical predictor, and crash-signal prototypes; their three focused tests; triage inventory and paper-specific rule sheets. Source branch: `research/papers-g2-trend-2026-11-28`.
- **Han–Zhou–Zhu stop-loss momentum**: strategy prototype, focused tests, and monthly fixture. The strategy cache filename was corrected to use the existing builder output `french_10_mom_monthly.parquet`; no duplicate cache registry entry was added. Source branch: `research/papers-g3-factor-timing-2026-11-28`.
- **Feng volatility-managed momentum**: prototype and focused tests. Source branch: `research/feng-momentum-volatility-overlay-2026-11-28`.
- **42 Macro KISS**: relevant loader, proxy validation runner, and tests were already present on current `main`; no duplicate copies were made.
- **SSRN 5511318 / 7681385**: strategy modules and tests were already present on current `main`; the missing 5511318 results note was brought forward.

## Follow-up qualification work on main

- The central CI workflow now includes the imported BCZ, G2 trend/crash, HZZ, Feng, Entropy Pooling, Zakamulin full-text, Zakamulin accounting, and ALFRED-vintage tests. The Sadek unit-test job now installs the repository-pinned PyArrow engine while remaining offline; the earlier broad network-rebuild workaround was removed.
- Entropy Pooling's historical workflow now runs on `main` and also executes chronological walk-forward and numerical-stress checks, uploading their reports. The daily-rebalanced equal-weight control is labeled accurately. The runner retains zero transaction costs by default.
- The full-text three-variable Zakamulin 6792618 industry-rotation implementation remains in `research/sandbox`; its methodology tests are now part of CI. The older root-level public-summary reconstruction is not silently relabeled as the full-text paper implementation.
- Both existing root-level Zakamulin strategies now reject daily panels through their `run_daily_direct` entry point, use `AlgoResult` as the canonical source of portfolio returns and fee accounting, and default to zero costs. Optional `cost_bps` overrides are supported and have synthetic accounting regression tests.
- An optional ALFRED real-time-period loader and KISS validation mode have been added. It reconstructs macro values using the vintage intervals available at each decision date and is tested with synthetic release/revision fixtures. A live download/backtest requires a user-configured `FRED_API_KEY`; no key is committed or embedded. The existing current-vintage proxy remains the default and is still labeled non-PIT.
- The BCZ backtest workflow now runs from `main` when its research files change, rather than only from the stale research branch.

These changes add validation gates and repair execution/data-handling contracts; they do not promote any sandbox strategy into the production registry. Latest push-workflow results were not exposed by the available GitHub status view during this session, so CI is configured but not claimed green.

## Intentionally not copied

- Binary parquet/cache artifacts from stale branches. Data should be reproducibly built by the registered loaders rather than copied as opaque snapshots.
- Extracted full paper text files where current main already contains the corresponding paper inventory / source material or where licensing/source provenance needs separate review.
- Stale branch histories and unrelated changes. Several branches were hundreds or thousands of commits behind current main.

## Validation and status

The file integration itself was committed directly to `main`. This is a research-source rescue, not a production promotion. CI status must be checked after the latest push; the GitHub connector did not return check runs for the latest commits during this audit. Run focused tests for BCZ, G2, HZZ, and Feng, then the full CI suite before relying on the imported code.

Known research caveats remain:
- BCZ momentum selection and trend overlays are extensions beyond the paper theorem; independent-sector validation was mixed and does not establish a robust alpha edge.
- Neely and S&P TSMOM implementations are reconstructions with input/history limitations.
- HZZ remains a proxy implementation; the French momentum decile cache uses the existing current-vintage builder, not a frozen CRSP vintage.
- Feng's paper's core French developed/emerging factor inputs are not fully reproduced by its US ETF transfer test.
- 42 Macro modules remain public-rule proxies, not an exact reproduction of proprietary GRID/VAMS inputs.

Transaction costs remain zero by default, with optional sensitivity analysis where implemented.
