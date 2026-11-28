# 2026-11-28 Paper Candidate Implementation Audit

Branch: research/new-paper-algorithms-2026-11-28

This is a source-fidelity gate for the eight candidates. It is deliberately not a performance claim. Existing VIX, HMM, factor, and meta-learning strategies were checked for overlap before implementation.

## Candidate disposition

| Candidate | Source | Existing overlap | Status for implementation |
|---|---|---|---|
| Sharpe Ratio Timing with Stop Loss and Reentry | Han, Liu, Xu & Zhou, SSRN 5511318 — https://ssrn.com/abstract=5511318 | Existing volatility timing and VIX overlays, but not Bayesian Sharpe-ratio timing | PDF/rule verification required. The accessible abstract establishes Bayesian Sharpe timing and a stop-loss extension, but not enough equations, priors, posterior updates, or stop/reentry parameters for a faithful implementation. |
| Causal Regime-Risk-Stability Framework | Bailer, SSRN 6107187 — https://ssrn.com/abstract=6107187 | Existing HMM/jump/regime and risk overlays | Labeled reconstruction only until full paper rules are available. Abstract identifies the three-node DAG (regime, market-implied risk sentiment, asset structural stability) and continuous Risk Index, but not operational definitions and cutoffs. |
| VIX Term-Structure Markov-Switching GJR-GARCH | Liu, SSRN 7249698 — https://ssrn.com/abstract=7249698 | strategy_vixterm.py, strategy_vixadaptive.py, strategy_vixshield.py, strategy_vixbackreentry.py | Distinct model, but full parameter/rule verification required. Abstract provides two-state MS-GJR-GARCH, lagged log(VIX), term-structure inversion, soft-threshold sizing, and five-session minimum holding period. Need likelihood/transition equations, estimation window, probability thresholds and exposure mapping. |
| Return-Optimal Regime Labels + Progressive Industry Overlays | Li & Mulvey, SSRN 7434978 — https://ssrn.com/abstract=7434978 | Existing industry rotation, HMM and jump-model regime strategies | Partial architecture available. Abstract establishes DP hindsight labels, drawdown/rebound penalty, 46 French industries, three-layer hierarchy and pooled XGBoost. Need exact DP recurrence, features, training schedule, pair construction, and overlay thresholds. |
| Factor Timing: Risk and Mispricing | Botshekan & Rezayati, SSRN 5568940 — https://ssrn.com/abstract=5568940 | strategy_factormom.py | Distinct from simple factor momentum; full equations/data definitions required. Abstract identifies credit spread and investor sentiment, market and common-mispricing factors, factor sensitivities, parametric and scenario-based weights. Need exact factors, regressions, predictor vintages, and portfolio mapping. |
| Market Regimes and Model Uncertainty: Select or Diversify? | Bajo Traver, SSRN 7533559 — https://ssrn.com/abstract=7533559 | Existing minimum-variance, max-Sharpe, risk-parity and hierarchical portfolios | Good candidate for a compact reconstruction. Abstract establishes realized-volatility state conditioning and compares minimum variance, maximum Sharpe, risk parity and hierarchical portfolios. Need exact volatility state, estimator windows, conditional selector and cost model. |
| Dynamic Factor Allocation through Risk-Conditioned Strategy Selection | Kim et al., SSRN 7314729 — https://ssrn.com/abstract=7314729 | strategy_finrl.py, strategy_metalearner.py, strategy_factormom.py | Architecture-level only from abstract. Two-stage factor-policy generation plus RL selector; exact state, action, reward, constraints, training split and policy hyperparameters must come from paper. Avoid duplicating existing FinRL/meta-learning strategies without these details. |
| Explainable Regime-Aware Investing (Wasserstein HMM) | Boukardagha, arXiv:2603.04441 — https://arxiv.org/abs/2603.04441 | Existing HMM and jump-model strategies | Best-documented implementation candidate. Full paper text provides causal rolling Gaussian HMM, predictive model-order selection, 2-Wasserstein template tracking, exponentially smoothed templates, mixture moments, Ledoit-Wolf covariance, and cost-aware long-only MVO. Some hyperparameters are examples/choices rather than fixed constants; they must be registered and labeled. |

## Important repository constraints

- New code stays in research/sandbox/; do not promote to root or change shared algo.py / result.py.
- Every strategy must subclass Algo, expose a discoverable registry and from_registry, return AlgoResult(X, B, initial_wealth), and include the seven mandatory documentation sections.
- B is decision-date aligned. The runner applies the one-session execution lag; strategy code must not shift returned weights.
- Use last-trading-day month ends, no lookahead, and no zero-filled warmup.
- Do not add data builders or mutate shared cache registries without a separately reviewed dependency plan.
- Full-library runs and promotion remain gated; no full-library run is authorized by this task.

## Next implementation gate

For the seven SSRN candidates, use the full PDFs or author appendices to extract equations, hyperparameters, and exact execution conventions before coding a purported replication. If a full paper cannot be obtained, any implementation must be named and documented as a reconstruction, with all assumptions visible in the registry and module docstring.

The arXiv Wasserstein-HMM paper is sufficiently detailed to proceed first as a labeled implementation, subject to checking the repository's existing HMM helper API and available numerical dependencies.
