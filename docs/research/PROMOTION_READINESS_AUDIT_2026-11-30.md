# Promotion Readiness Audit — 2026-11-30

Repository: `maulinb/taa-strategy-library-public`
Audited source of truth: `main`
Audit date: 2026-11-30

This is a status and qualification audit, not a promotion approval. Per `docs/AGENT_PROCEDURES.md §4.2`, no sandbox candidate is promoted without Maulin's explicit approval of that specific candidate. No strategy files, registries, runner logic, or production modes were changed for this audit.

## Executive decision

**No newly researched candidate is cleared for immediate production promotion from the evidence reviewed.** Several are mature research implementations, but their current blockers are substantive: paper/data mismatch, no independent holdout, missing runner validation, or a non-green repository CI gate.

The closest candidates to finish qualifying are:

1. **Entropy Pooling** — strongest completed mathematical implementation and test suite; qualifies as a defensive portfolio research candidate, not yet a demonstrated alpha strategy.
2. **42 Macro KISS public-rule proxy** — working sandbox implementation and reproducible historical result; not a proprietary-model replication and not yet independently validated with point-in-time macro vintages.
3. **Zakamulin industry rotation / optimal regime allocation** — high-value paper work, but the existing root reconstructions have documented timing and specification defects. Correct the existing implementation rather than promoting a duplicate.
4. **Wasserstein DRO** — substantial optimizer and backtest research; retain in sandbox until genuinely independent validation resolves the mixed-universe results.

## Status definitions

- **Promoted**: production strategy exists at repository root and is recorded as promoted.
- **Main / sandbox**: research code, tests, data builders, or reports are committed to `main`, but the code remains outside the production runner.
- **Research branch / draft PR**: work is not yet part of `main`; branch contents must not be treated as public-main implementation.
- **Not ready**: a material paper-replication, data, timing, CI, or validation gate remains open.

## Promotion queue

| Priority | Candidate | Where it stands on main | Evidence | Decision / remaining gate |
|---:|---|---|---|---|
| 1 | Meucci Entropy Pooling | `research/sandbox/sandbox_strategy_entropy_pooling.py`; focused tests and backtest workflow on main | PR #18 merged. 25 focused tests reported passing. Common active window 2012-08 to 2026-10: prior/max-Sharpe 5.46% CAGR, 1.32 Sharpe, -6.92% MaxDD versus equal weight 8.24%, 0.99, -15.39%. Zero transaction costs by default. Robustness runner and workflow are also present on main. | **Near qualification as a defensive allocator, not alpha.** Obtain and review completed four-fold walk-forward and numerical-stress artifacts; compare broader universes and existing HAA/BAA/GEM baselines; clear global CI. Momentum view did not improve CAGR or Sharpe and should remain illustrative. |
| 2 | 42 Macro KISS public-rule proxy | KISS, VAMS, risk-matrix, dispersion, crowding, positioning research modules and KISS runner exist under `research/sandbox/`; research plan is on main | PR #14 was closed unmerged, but the relevant sandbox files are present on main. PR report: 2018-06-26 to 2026-11-27, gross 11.73% CAGR, 1.316 Sharpe, -9.15% MaxDD; 10-bp sensitivity 11.21%, 1.262, -9.61%. Dedicated KISS workflow run #46364387235 succeeded. | **Promising public-rule proxy; not an exact 42 Macro reproduction.** Validate with ALFRED point-in-time macro vintages, independently held-out period/universe, and matched comparisons to KISS-like existing strategies. Keep GRID/VAMS proprietary components clearly labeled as independent proxies. |
| 3 | Zakamulin industry rotation (SSRN 6792618) | Full-text research helper and tests added by merged PR #11; existing root module `strategy_zakamulin_indrot.py` predates this research | 45 unique PDFs consolidated; full-text audit recovers a three-variable market state, 120-month standardization, ±3 winsorization, Euclidean matching, 480-month history with 36-month exclusion, and signed 1/N industry positions. | **Do not promote a duplicate. Fix/audit the existing root implementation first.** The current production-path reconstruction uses a one-variable state, incorrect weighting/forecast conventions, and an extra month of lag relative to `AlgoResult`. The full-text helper is a research implementation, not yet a qualified production strategy. |
| 4 | Zakamulin optimal regime-dependent allocation (SSRN 6376479) | Existing root module `strategy_zakamulin_opt.py`; research specs/audits on main | Existing audit identifies private-equity versus `AlgoResult` accounting mismatch, extra execution lag, unsafe `run_daily_direct` path, and reconstruction choices not verified from the paper. | **Do not promote or duplicate.** Verify the paper's full-text regime process and exposure formula, then correct the existing implementation and reconcile framework results. |
| 5 | Wasserstein BCZ DRO | PR #17 remains an open draft on `research/bcz-wass-dro-v2`; no BCZ implementation/report found on main | First universe: full-universe RWPI 5.34% CAGR / -18.87% MaxDD; top-four momentum + RWPI 10.97% / 0.954 Sharpe / -19.71%; trend-gated 10.21% / 1.069 / -14.46%. Independent nine-sector universe: full-universe BCZ 11.78% / 0.823 / -31.87%; top-four hybrid 12.77% / 0.758 / -36.73%, worse drawdown than equal weight. Workflow runs #46522406023 and #46527722375 succeeded. | **Research-only.** Optimizer and calibration are worth retaining; top-four hybrid is not robustly dominant. PR branch is substantially diverged from current main (79 commits ahead / 329 behind in the compare snapshot); selectively rebuild/cherry-pick onto current main, not a wholesale merge. Run untouched time/universe validation. |
| 6 | Neely technical timing / Zakamulin S&P TSMOM / P-E-yield-gap crash signal | Open draft PR #12; sandbox-only | 24 focused tests passed and standalone reports were produced. TSMOM uses Shiller/French data and does not cover the paper's full 1857 start; Neely lacks original macro predictor panel; crash signal uses proxy market and monthly yield/earnings inputs. | **Not ready.** Preserve as approximate reconstructions; improve source-data parity and compare against existing timing strategies. No production runner validation. |
| 7 | Feng expanding volatility-managed momentum | Open draft PR #8; sandbox-only | MTUM is a US ETF transfer test, whereas the paper's main tests use French developed/emerging WML factor returns. PR explicitly says repository pytest and full backtest had not been run. | **Not ready.** Run focused tests and backtest, verify expanding normalization against replication materials, and reproduce factor-level results before ETF transfer testing. |
| 8 | Han-Zhou-Zhu stop-loss momentum | Open draft PR #13; sandbox-only | 14 focused tests passed for stop state machine. French decile proxy fails numerical match; stop-loss performance is not estimated because constituent daily OHLC is unavailable. | **Not ready / data blocked.** Obtain licensed CRSP constituent OHLC and reproduce the paper's universe/screen before claiming stop-loss performance. |
| 9 | Zhou / Guofu Zhou paper implementations | Main sandbox; see `docs/research/ZHOU_AUTHOR_PAPER_INVENTORY.md` | Includes SSRN 5511318, 7681385, 1656460, 968216, 2012 GMA, 2019 volatility-managed portfolio, 2022 estimation-risk allocation, 2026 unified shrinkage, and GP Sharpe work. | **No single promotion candidate yet.** The inventory explicitly records paper-data blockers, proxy-only results, incomplete table replication, and no-go decisions. Prioritize the 5511318 corrected Table 2 rerun, 2013 CRSP volatility-decile data, and Ouyang French-panel sentinel blocker. |
| 10 | Yeh HMM | Merged main via PR #6 | Author's committed CSV snapshot, focused tests and a dedicated workflow added. | **Integrated research, not automatically production-cleared.** The PR explicitly notes EM engine and daily fee-accounting differences from the author's monthly reference. Verify current workflow and runner/spec status before any production decision. |

## Other completed research that must not be mistaken for promotion

- **Zakamulin PR #11** merged a literature/research consolidation: 45 unique PDFs, paper review tracker, specs, extraction workflow, a full-text industry-rotation helper and tests. It did not promote a new production strategy.
- **Zhou SSRN 5511318 and 7681385**: the old PR #9 was closed as superseded; its description says the newer implementation, tests, paper text, reports and workflows were integrated into main by commit `0e58a9274277babb67b487015d2883ad07f97be6`. The 5511318 inventory still calls for Table 2 reconciliation and better source-data matching.
- **Entropy robustness PRs #19/#20** were closed without merging as PRs, but the robustness runner and workflow are present on main. The runner evaluates four chronological folds and stresses 60–5,000 scenarios. Do not claim a successful robustness report until the workflow artifact is retrieved and reviewed.
- **42 Macro**: the public-rule and independent-proxy implementations are research assets. They are not a replication of undisclosed proprietary GRID/VAMS calculations.
- **HAA family**: the main HAA index explicitly marks HAA × BAA and HAA + RSST as promoted. Other HAA, BestFolio-inspired and leveraged variants have separate statuses; module presence alone is not promotion approval. Use `docs/specs/haa_family_index.md`.


## Follow-up implementation on main — 2026-11-30

The audit's first qualification tasks have been implemented, but their CI outcomes have not yet been independently confirmed in this session:

- The Sadek offline-cache failure was traced to the unit-test dependency install omitting `pyarrow`, which the cache validator needs to read the checked-in Parquet file. CI now installs `pyarrow==26.0.0` and keeps the test offline; the earlier network-rebuild workaround was removed.
- The unused `json` import in the Entropy robustness runner was removed. Its workflow now runs on `main`, adds chronological walk-forward and numerical-stress checks, and uploads the reports. The equal-weight comparator is labeled daily-rebalanced. Results are pending artifact review.
- CI now includes focused tests for the rescued BCZ, G2, HZZ, Feng, Entropy, Zakamulin full-text, Zakamulin execution/accounting, and ALFRED vintage modules. Data cache creation in the HZZ/G2 research adapters is deferred until an actual data-load operation, so pure unit tests do not need network caches.
- The two existing root Zakamulin strategies now reject daily panels through `run_daily_direct`, use `AlgoResult` for canonical return/fee accounting, and default to zero transaction costs with optional `cost_bps` overrides. Synthetic regression tests check B/X accounting and fee effects. The full-text three-state-variable industry-rotation reconstruction remains research-only; it has not been promoted into the production registry.
- An optional ALFRED real-time-period cache builder and KISS backtest mode (`--macro-source alfred`) are implemented and tested with synthetic release/revision fixtures. It uses quarterly real GDP (GDPC1) and monthly CPIAUCSL with vintage intervals. A live vintage download requires a configured `FRED_API_KEY`; the default remains the current-vintage INDPRO/CPI proxy, explicitly non-PIT. This is not an exact 42 Macro GRID/VAMS reproduction.
- The BCZ validation workflow now triggers from `main` when its research inputs change.

No strategy was automatically promoted. The latest push-workflow results were not available through the GitHub status view used for this audit, so these changes are not represented as CI-green.

## Current open PRs and branch hygiene

Open draft PRs at audit time:

- #17 Wasserstein BCZ DRO
- #13 Han-Zhou-Zhu stop-loss proxy
- #12 Neely / Zakamulin TSMOM / crash signals
- #8 Feng volatility-managed momentum

Closed-but-not-merged or superseded PRs include #14 (KISS), #16 (earlier Wasserstein), #15 (earlier Entropy), #9 (superseded Zhou implementation snapshot), #10 (superseded Zakamulin consolidation), and #19/#20 (Entropy robustness PRs).

There are 19 branches visible, including `main`. Several research branches are materially behind/diverged from main. Examples: Wasserstein v2 is 79 commits ahead / 329 behind; KISS is 100 ahead / 585 behind; Feng is 2 ahead / 2,301 behind; G2 is 6 ahead / 1,852 behind. Do not merge these branches wholesale. The intended work should be selectively reconciled against current main, with the user's preference to keep implementation work on main and avoid accumulating branches.

## Repository-wide promotion blockers

1. **Global CI is not clean.** The Entropy robustness-era CI run #46535541543 failed in the repository-wide unit-test job because `tests/test_sadekdivmom.py` could not read `data/french_ff5_monthly.parquet` in offline test-data mode. This is not an Entropy Pooling assertion failure, but it prevents treating that CI run as a green promotion gate.
2. **Strict Ruff failure.** Code-quality run #46535541469 flags unused `json` import (F401) in `research/sandbox/run_entropy_pooling_robustness.py`.
3. **Data-cache registry / builder consistency needs a current-main recheck.** An older research-branch CI run reported 30 missing cache-builder references. Do not assume that older report describes current main; rerun the tier-2 registry gate on current main and fix the authoritative source.
4. **Paper map is not a complete promotion ledger.** `docs/PAPER_ALGORITHM_MAP.md` currently states that the repository-wide mapping remains an open documentation task. Keep the generated map/source-of-truth convention in `docs/AGENT_PROCEDURES.md`; this audit is a status snapshot, not a replacement for the machine-readable paper map.
5. **Promotion procedure is explicit.** Every candidate still needs its strategy spec, 7-section docstring, Convention A timing, registered data sources, per-mode construction tests, focused end-to-end test, throwaway-branch runner integration test, paper-map row, literature source, sandbox log update, and owner approval.

## Recommended execution order

1. **Review actual CI results and artifacts** for the new main-branch test gates, Entropy walk-forward/numerical-stress workflow, and BCZ full-universe/sector validation workflow. The workflows are configured; do not assume green until their run logs and CSVs are inspected.
2. **Run ALFRED KISS validation** using the manual `.github/workflows/42macro-alfred-validation.yml` workflow after configuring the repository Actions secret `FRED_API_KEY`. Compare the release-aware GDP/CPI result with the existing current-vintage INDPRO proxy and matched benchmarks.
3. **Reconcile Zakamulin full-text findings** against the existing root production-path reconstructions. The recovered three-state-variable industry-rotation implementation remains in research/sandbox; do not replace the root modes or promote it without paper-table replication and explicit candidate approval.
4. **Complete Wasserstein independent validation** on the current main workflow. Retain the optimizer as a research engine; the hybrid is not established as robust alpha.
5. **Close paper-data gaps for Zhou candidates**, especially the CRSP-dependent studies, before promotion discussions.
6. Only after the relevant gates are green and paper/data fidelity is documented, ask for a specific promotion decision. No automatic promotion.

## Source links

- [Repository](https://github.com/maulinb/taa-strategy-library-public)
- [PR #18 Entropy Pooling](https://github.com/maulinb/taa-strategy-library-public/pull/18)
- [PR #17 Wasserstein DRO](https://github.com/maulinb/taa-strategy-library-public/pull/17)
- [PR #14 42 Macro KISS](https://github.com/maulinb/taa-strategy-library-public/pull/14)
- [PR #12 G2 trend research](https://github.com/maulinb/taa-strategy-library-public/pull/12)
- [PR #13 Han-Zhou-Zhu](https://github.com/maulinb/taa-strategy-library-public/pull/13)
- [PR #8 Feng volatility-managed momentum](https://github.com/maulinb/taa-strategy-library-public/pull/8)
- [HAA family index](https://github.com/maulinb/taa-strategy-library-public/blob/main/docs/specs/haa_family_index.md)
- [Zhou author-paper inventory](https://github.com/maulinb/taa-strategy-library-public/blob/main/docs/research/ZHOU_AUTHOR_PAPER_INVENTORY.md)
- [Entropy backtest report](https://github.com/maulinb/taa-strategy-library-public/blob/main/research/sandbox/results/entropy_pooling_backtest.md)
- [Zakamulin 45-paper review tracker](https://github.com/maulinb/taa-strategy-library-public/blob/main/research/hunts/zakamulin_45_paper_review_tracker_20261128.md)
