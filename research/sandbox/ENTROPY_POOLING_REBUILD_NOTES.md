# Meucci Entropy Pooling — implementation notes

## Source and scope

Primary source: Attilio Meucci, “Fully Flexible Views: Theory and Practice,” *Risk*, October 2008, pp. 97–102; expanded full-paper version: [arXiv:1012.2848](https://arxiv.org/abs/1012.2848), especially Appendix A.2 (view construction), A.3 (dual entropy minimization), and A.4 (confidence specification).

The method changes probabilities on a fixed joint-scenario panel. It does not generate scenarios and does not prescribe a momentum signal or portfolio objective.

In the discrete case, the full-confidence posterior solves:

\[
\min_{q\in\Delta_J}\sum_{j=1}^{J}q_j\log(q_j/p_j),
\qquad
\underline a\leq A q\leq\overline a.
\]

The scenarios remain fixed; only their probabilities change. Each column of the view panel can be any scenario-level feature, not just asset returns.

## Implementation architecture

- `entropy_pooling_views`: generic J-by-K scenario-view panel, arbitrary lower/upper expectation bounds, prior probabilities, and confidence.
- Solver: low-dimensional dual L-BFGS-B with nonnegative multipliers for active lower/upper constraints. It optimizes at most 2K multipliers rather than J scenario probabilities; posterior probabilities are recovered by exponential tilting.
- `entropy_pooling`: compatibility wrapper for linear views on asset-return scenarios.
- `pool_confidence`: single-confidence opinion mixture `(1-c)p + c*q_full`.
- `entropy_pooling_multiuser`: multiple-user pooling when each user has one overall confidence for their complete view set.
- `entropy_pooling_view_confidence`: Meucci A.4.2 power-set construction for different confidence levels on individual views.
- `entropy_pooling_multiuser_view_confidence`: Meucci A.4.4/A.4.5 combination of user-level and individual-view confidence; effective confidence is their product.
- `normal_linear_mean_posterior` and `normal_linear_covariance_posterior`: closed-form Gaussian-prior results for independent analytical benchmarking.
- `posterior_moments`: posterior expected returns and covariance.
- `diagnostics_history`: monthly KL divergence, effective scenario count, maximum scenario probability, prior/full-posterior view values, and view bounds.
- Portfolio allocation is downstream and separate from EP. Available choices are capped long-only max-Sharpe and a Rockafellar-Uryasev mean-CVaR LP. Mean-CVaR is inspired by the paper's options case study, adapted to long-only ETF weights.

## View construction

The generic engine accepts any feature evaluated scenario-by-scenario. Implemented helpers include:

- `quantile_threshold_view`: posterior probability-mass constraints for median/quantile threshold views.
- `ranking_view`: expected ordering constraints.
- `volatility_moment_view`: the paper's second-moment representation of a volatility bound relative to the prior mean.
- `correlation_moment_view`: cross-moment representation of a correlation stress view.
- `tail_dependence_view`: empirical-copula joint tail-mass constraints on rank pseudo-observations.

Full parametric copula fitting and marginal/joint-distribution fitting are not implemented. Covariance and correlation constraints whose means also move may require an outer or iterative construction; the supplied correlation helper implements the paper's stated cross-moment encoding.

## Strategy wrapper versus paper method

`ep_prior` is the no-view control. `ep_mom` is an illustrative researcher-specified cross-sectional 12-minus-1 momentum view; Meucci does not prescribe momentum. The paper does not prescribe max-Sharpe ETF allocation. These are separable research choices.

The strategy inherits repository `Algo.run()`. Its `weights()` override writes the close-t decision into B[t], so the repository `AlgoResult.B.shift(1)` return path applies the target on the next trading session. Between scheduled month-end decisions, B[t] stores actual post-close holdings after close-to-close price drift rather than repeating a static target and inadvertently rebalancing daily. At a rebalance, the new target uses history through that close and takes effect on the next session. Dedicated tests cover next-session execution, portfolio drift, and turnover excluding passive drift.

## Validation

- 25 focused tests cover no-view identity, lower/equality/two-sided and infeasible views, nonlinear feature panels, single/multi-user confidence pooling, individual-view confidence subsets, quantile/ranking/volatility/correlation/tail helpers, Gaussian analytical formulas, an independent primal-vs-dual KL comparison, posterior moments, both allocators, month-end decisions, and next-session execution.
- Historical comparison runner uses the repository's checked-in adjusted-close panel for SPY, QQQ, IEF, GLD, DBC, BIL and calls inherited `Algo.run()` / `AlgoResult`.
- It reports full-history metrics (including EP warmup), common active-period metrics, subperiods (pre-2020, 2020–21, 2022, 2023–26), dedicated COVID selloff and 2022 rates-shock windows, and monthly posterior diagnostics (view activation, actual/full-confidence KL, effective scenarios, maximum probability, and view satisfaction), with zero-cost metrics by default. The optional `--include-cost-sensitivity` flag adds a separate 10-bp stress case; no transaction cost is assumed in the base results.
- Initial results are in `research/sandbox/results/entropy_pooling_backtest.md`. EP prior/max-Sharpe lowered active-period MaxDD to about 6.9% versus 15.4% for daily equal weight and improved Sharpe, but CAGR fell. The momentum view barely changed the no-view control.
- The runner tests momentum-view strength (0.05, 0.10, 0.20) crossed with view confidence (0.25, 0.50, 1.00), and mean-CVaR risk aversion (0.25, 0.50, 1.00, 2.00). None beat the no-view control on CAGR or Sharpe; results are tabulated in `research/sandbox/results/entropy_pooling_backtest.md`. These are sensitivity checks, not parameter selection.

## Remaining work

- The core six-ETF historical comparison has been rerun with drift-aware monthly holdings, realized-trade turnover, and zero-cost base assumptions. Corrected metrics and caveats are in `research/sandbox/results/entropy_pooling_backtest.md`.
- Gaussian-prior convergence is covered for both mean and covariance views, including deterministic 10,000- and 50,000-scenario covariance-view tests.
- Numerical stress checks cover 60, 250, 1,000, and 5,000 scenarios with near-collinear views, posterior normalization, view violations, runtime, and explicit infeasibility rejection.
- The multi-universe walk-forward runner evaluates 6-, 13-, and 17-ETF samples over four chronological folds against daily and monthly equal-weight controls. The drift-aware run and focused tests passed; summarized results are in `research/sandbox/results/entropy_pooling_robustness.md`, and machine-readable CSVs are retained as workflow artifacts.
- Keep the strategy in research/sandbox. Do not promote the illustrative momentum view or claim general crash protection unless improvements persist out of sample across universes and separately reported transaction-cost assumptions.

All base-case evaluations use zero transaction costs unless explicitly requested otherwise. The optional 10-bp stress is separate from the base results.
