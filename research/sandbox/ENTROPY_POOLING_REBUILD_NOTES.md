# Meucci Entropy Pooling — implementation notes

## Source and scope

Primary source: Attilio Meucci, “Fully Flexible Views: Theory and Practice,” *Risk*, October 2008, pp. 97–102; expanded full-paper version: [arXiv:1012.2848](https://arxiv.org/abs/1012.2848), especially Appendix A.3 (dual entropy minimization) and A.4 (confidence specification). The paper's core is a change of measure on a fixed joint-scenario panel. It is not a momentum strategy and does not prescribe a portfolio objective.

The paper defines the full-confidence posterior as the distribution closest to the prior in relative entropy, subject to constraints on features of the scenario distribution. In the discrete case:

\[
\min_{q\in\Delta_J}\sum_{j=1}^{J}q_j\log(q_j/p_j),
\qquad
\underline a\leq A q\leq\overline a.
\]

The scenarios stay fixed; only their probabilities change. The view panel can contain arbitrary functions of the joint scenarios, not just asset returns or linear factor combinations.

## Implementation architecture

- `entropy_pooling_views`: generic J-by-K scenario-view panel; lower and upper expectation bounds; prior probabilities; full- or partial-confidence posterior.
- Solver: dual L-BFGS-B problem with nonnegative multipliers for active lower/upper bounds. The optimization dimension is at most 2K, rather than J scenario probabilities. Posterior probabilities are recovered by exponential tilting.
- `entropy_pooling`: compatibility wrapper for linear views on asset-return scenarios.
- `pool_confidence`: Meucci's confidence mixture `(1-c)p + c*q_full`.
- `entropy_pooling_multiuser`: confidence-weighted mixture of independent full-confidence posteriors, with residual confidence assigned to the reference model.
- `posterior_moments`: computes moments under the resulting probability measure.
- `normal_linear_mean_posterior` and `normal_linear_covariance_posterior`: implement Meucci's closed-form Gaussian-prior linear mean/covariance results for independent benchmarking of the scenario solver.
- Portfolio allocation is downstream and deliberately separate from the EP engine. Both a capped long-only max-Sharpe allocator and a Rockafellar-Uryasev mean-CVaR linear-program allocator are available. The latter mirrors the mean-CVaR objective used in the paper's options case study, adapted to long-only ETF weights.

## View construction

Any feature that can be evaluated scenario-by-scenario can be placed in the J-by-K view panel. Examples:
- expectation: `V[:, k] = g(X)`, bounded by lower/upper expected values;
- nonlinear payoff: absolute returns, option P&L, spreads, or macro transformations;
- volatility: use scenario-level first and second moments with appropriate moment constraints (or a nonlinear statistic/iterative outer construction);
- quantile/median: encode probability mass in threshold sets, as in the paper's example;
- ranking/order: use `ranking_view(left, right)` to encode expected ordering as a linear inequality;
- quantiles/medians: use `quantile_threshold_view` to constrain posterior probability mass below/above a threshold, matching the paper's median example;
- correlation/covariance: encode raw cross-moments and means, then derive covariance/correlation constraints (nonlinear constraints require an outer/iterative construction).

The generic solver handles linear constraints on expectations of supplied scenario features. It does not automatically infer a view from prose; callers must construct the scenario feature panel and bounds explicitly.

## Strategy wrapper versus paper method

`ep_prior` is the no-view control. `ep_mom` is an illustrative strategy signal only: a cross-sectional 12-minus-1 momentum view is a researcher-selected view, not a prescription from Meucci. The paper itself does not prescribe max-Sharpe allocation. Alternative downstream objectives (mean-CVaR, risk budgeting, ranking allocation) should be evaluated separately.

## Validation still required

- Unit tests cover no-view identity, inequality and equality views, infeasible views, nonlinear view panels, two-sided bounds, confidence pooling, multi-user pooling, posterior moments, max-Sharpe and mean-CVaR allocation constraints, and month-end execution.
- The Gaussian-prior linear-mean and linear-covariance closed-form results are implemented and tested. Add a Monte Carlo convergence comparison against the discrete dual solver.
- Add a numerical-vs-analytical dual/primal benchmark and stress extreme views / large J.
- Run the strategy wrapper on the repository's historical panel with next-session execution and transaction costs. Do not publish CAGR/Sharpe/MaxDD until that run is complete.
- Correlation, covariance, additional quantile/median threshold and ranking builders have tests; basic volatility, correlation-moment, and empirical-copula tail-mass builders are now tested; full copula fitting and multi-view confidence subsets remain future work; the generic view-panel API is the foundation, not proof that every high-level view constructor is complete.


## Historical comparison runner

Run `python -m research.sandbox.run_entropy_pooling_backtest` to compare daily-rebalanced equal weight, EP prior, EP momentum view, and both posterior allocators on the checked-in six-ETF adjusted-close panel. It calls the repository's inherited `Algo.run()` and `AlgoResult` paths, with a strategy-specific `weights()` alignment so a close-t signal is stored in B[t] and the `AlgoResult` B.shift(1) return path applies it on the next session. A dedicated integration test verifies this exact execution date. The runner reports zero-cost and 10-bp fee cases, both full-history metrics (including EP cash warmup) and common active-period metrics aligned to the first EP prior allocation's next trading session. The `Entropy Pooling historical backtest` GitHub Actions workflow uploads the resulting CSV as an artifact. The annualized turnover field is explicitly a simple weight-change proxy, not exact exchange turnover.


Initial historical results are recorded in `research/sandbox/results/entropy_pooling_backtest.md`. The first run shows lower drawdowns and higher Sharpe than daily equal weight, but lower CAGR; the momentum view barely changes the no-view control. Do not promote `ep_mom` on this evidence. The runner now adds a view-strength grid (0.05, 0.10, 0.20) crossed with confidence (0.25, 0.50, 1.00), without fees, alongside the 10-bp core comparisons. Next validation is walk-forward subperiods and crisis attribution.
