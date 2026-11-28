# ROSAA — optimalportfolios PyPI page (source record)

- **Page:** https://pypi.org/project/optimalportfolios/
- **Captured:** 2026-10-19 (version 7.22.1 at capture)
- **Paper:** Sepp, A., Ossa, I. & Kastenholz, M. (2026),
  "Robust Optimization of Strategic and Tactical Asset Allocation for
  Multi-Asset Portfolios", *The Journal of Portfolio Management*,
  52(4), 86-120. Paper link: eprints.pm-research.com (paywalled).
- **Reference implementation (MIT):** github.com/ArturSepp/OptimalPortfolios,
  module `papers/robust_optimisation_jpm_2026`; ROSAA case study at
  optimalportfolios.readthedocs.io.

## What the page claims (used as the build spec)

- **SAA = constrained risk budgeting:** "Risk allocation | Constrained
  risk budgeting, point-in-time group risk budgets" — the strategic
  benchmark equalizes risk contributions subject to group allocation
  limits.
- **TAA = alpha over tracking error:** "SAA and TAA optimisation |
  ... alpha over tracking error and alpha at target portfolio return"
  — the tactical leg maximizes alpha subject to a tracking-error cap
  vs the SAA benchmark.
- **Covariance = HCGL:** "HCGL factor covariance. Sparse, structured
  covariance for heterogeneous universes, fitted by `factorlasso` and
  assembled point in time by `FactorCovarEstimator` across return
  frequencies."
- **Production pipeline:** "estimate covariance -> compute alpha
  signals -> optimise with constraints -> rebalance on schedule ->
  backtest with transaction costs — all in a single roll-forward
  pipeline that handles incomplete data, mixed-frequency assets, and
  illiquid positions." Missing prices get zero weight; assets enter
  when history suffices; rebalancing indicators freeze illiquid
  positions.
- **Cadence (ROSAA case study):** "equities rebalancing monthly and
  alternatives quarterly."
- **SSRN caution:** SSRN abstract 6785958 is cited on older page
  versions for ROSAA but now resolves to a different Sepp paper
  ("Capital Market Assumptions...", under revision at JPM). Do not
  cite 6785958 as the ROSAA source.

## Our replication

- Sandbox: research/sandbox/sandbox_strategy_rosaa.py
- Modes: rosaa_saa (constrained ERC, quarterly), rosaa_taa_te2 /
  rosaa_taa_te4 (alpha-over-TE, 2%/4% caps, monthly).
- Labeled deviations: D1 HCGL -> Ledoit-Wolf shrinkage; D2 alpha ->
  12-1 momentum z-scores; D3 no incomplete-history machinery (all 9
  ETFs liquid/complete); D4 cadence simplified to SAA quarterly +
  TAA monthly; D5 group limits are our labeled choice; D6 equal risk
  budgets; D7 T+1, 0.1%/trade.
- Validation: MECHANICS-BASED ONLY — the paper's performance numbers
  are not publicly available (paywalled PDF). No replication claim.
- Attempted `pip install optimalportfolios` for reference inspection:
  blocked (externally-managed environment; throwaway venv failed with
  no space left on device). Build follows the page-documented
  architecture instead.
