# Ouyang et al. (2026) — Unified Shrinkage rule sheet

**Paper:** Jialin Ouyang, Han Tong, Ming Yuan, Guofu Zhou & Jason Zhou, “Unified Shrinkage for High-Dimensional Portfolio Choice,” SSRN 6959079, 94 pages, June 2026. Primary PDF supplied by the user: `ssrn-6959079.pdf`.

**Classification:** Monthly mean-variance portfolio-construction estimator. This is not a trend, momentum, or regime-timing signal.

## Primary-paper rules

### Unified portfolio family — Section 2.3, Eq. (12), PDF pp. 8–9

For a T-observation, N-risky-asset sample of excess returns, let μ-hat be the sample mean and Σ-hat the sample covariance. The risky-asset weight vector is

`w_hat(λ1,λ2,λ3) = (1/γ) [(Σ-hat+λ1 I)^(-1)(μ-hat+λ2 1) + λ3 1/N]`.

- λ1 > 0: ridge covariance regularization.
- λ2: common-return mean shrinkage.
- λ3: direct weight shrinkage toward equal weights.
- Restrictions recover the sample tangency, mean-only, covariance-only, weight-only, and two-channel variants (Table 1).

Because Sharpe ratio is invariant to positive rescaling, the implementation's 4% volatility normalization sets the portfolio scale separately from the shrinkage shape.

### One-channel feasible estimators — Section 5.1, Eqs. (23) and (25), PDF pp. 23–25

- Mean shrinkage (Eq. 23): for `eta=N/T<1`, compute `mu_g = (1' Sigma_hat^-1 mu_hat)/(1' Sigma_hat^-1 1)` and `psi_hat^2=(1-eta)(mu_hat-mu_g 1)' Sigma_hat^-1 (mu_hat-mu_g 1)-eta`. Then `lambda_2=eta*mu_g/psi_hat^2`, with `lambda_1=lambda_3=0`.
- Weight shrinkage (Eq. 25): estimate `theta_hat_*^2=(1-eta)mu_hat' Sigma_hat^-1 mu_hat-eta`, then `lambda_3=N*eta*[theta_hat_*^2*(1' mu_hat)+1' mu_hat]/[(1-eta)*theta_hat_*^2*(1' Sigma_hat 1)-(1' mu_hat)^2]`, with `lambda_1=lambda_2=0`.
- Both require `N<T` and an invertible sample covariance; the paper's Table 4 leaves these methods blank at `T=60` for `N=100`.

### Feasible tuning — Section 5, Eqs. (26)–(31), PDF pp. 26–31

Define `A(λ1)=Σ-hat+λ1 I` and `zeta(λ1)=tr[Σ-hat A(λ1)^(-1)]/T`.

The paper constructs a sample analogue of the deterministic-equivalent Sharpe ratio from:
- Bias-corrected numerator `mu_inf_hat` in Eq. (26).
- Variance expression `sigma_inf_hat^2` in Eq. (27).
- Covariance-only λ1 selected by maximizing `mu_inf_hat/sigma_inf_hat` over positive λ1 (Eq. 28).

For the full unified rule, Eq. (29) reduces the tuning search to one dimension. At each λ1, construct the three-vector `m_hat(λ1)` and symmetric 3x3 matrix `K_hat(λ1)`; set `u_hat=K_hat^(-1)m_hat`. The implied parameters are λ2 = u2/u1 and λ3 = u3/u1 (Eq. 30). Unified chooses λ1 by maximizing `m_hat' K_hat^(-1) m_hat`.

**Unified-Cov (Eq. 31):** use the covariance-only λ1 from Eq. (28), then compute the conditional λ2 and λ3 from the same 3x3 system. This is the paper's parsimonious alternative intended to reduce finite-sample tuning error.

The empirical tables distinguish unrestricted Raw variants from projected variants. Projected Unified and Unified-Cov replace λ2 and λ3 by their positive parts while leaving λ1 unchanged (Section 5.2.3 / 5.3, PDF pp. 29–32).

## Closed-form one-channel rules — Section 5.1, Eqs. (23) and (25), PDF pp. 23–25

The paper also gives feasible closed-form implementations for the two rules that require an invertible sample covariance matrix (therefore T>N):

- **Mean shrinkage:** let `mu_g = (1' Sigma_hat^(-1) mu_hat)/(1' Sigma_hat^(-1) 1)` and `psi_hat^2 = (1-N/T)(mu_hat-mu_g 1)' Sigma_hat^(-1)(mu_hat-mu_g 1)-N/T`. Then `lambda_2 = (N/T) mu_g / psi_hat^2`, with `lambda_1=lambda_3=0`.
- **Weight shrinkage:** let `theta_hat_star^2 = (1-N/T) mu_hat' Sigma_hat^(-1) mu_hat-N/T`. Then `lambda_3 = N(N/T)[theta_hat_star^2(1'mu_hat)+1'mu_hat] / [(1-N/T)theta_hat_star^2(1'Sigma_hat 1)-(1'mu_hat)^2]`, with `lambda_1=lambda_2=0`.

These one-channel rules are implemented separately and are rejected when T<=N; they are not used for the N>T 60-month window with 100 assets.

## Empirical design — Section 7.1, PDF p. 42

- Rolling estimation windows T = 60, 120, 180, 240 months.
- The common warm-up is Tmax=240 months for every window. At each month-end t starting at the 240th observation, estimate using t-T+1 through t, then apply weights to t+1. This makes all four window lengths share the same out-of-sample period. The paper defines Tmax=240 and uses this as the common initial warm-up for all window lengths.
- Scale portfolios to 4% target volatility using the estimated covariance.
- Proportional transaction cost: c times the L1 distance between target and pre-trade weights; c = 0, 10, 20 bps.
- Report maximum short position as an implementability diagnostic.
- U.S. panels: 100 portfolios sorted on size/book-to-market and size/investment.
- International panels: 128 portfolios across Europe, Japan, Asia-Pacific ex Japan, and North America.
- Long-short anomaly panels: Chen & Zimmermann (2022).

## Empirical findings transcribed from the paper

- Table 4 (U.S. 100 portfolios): covariance shrinkage is a strong baseline; Unified-Cov is often the strongest feasible compromise across windows and costs. Tangency and GMV Sharpe ratios deteriorate sharply with transaction costs.
- Table 5: unified methods reduce maximum short exposure materially versus tangency. For size/BM, maximum shorts for Unified are 0.027, 0.116, 0.284, 0.389 at T=60,120,180,240; Unified-Cov: 0.162,0.449,0.451,0.455.
- Tables 6–7 (international 128 portfolios): same broad pattern; Unified-Cov is generally competitive and reduces shorting relative to raw optimized portfolios.
- Authors' central conclusion: unified shrinkage is the oracle benchmark, but Unified-Cov can perform better in finite samples because it estimates the most important covariance parameter using a stable one-dimensional criterion.

### Published U.S. comparison targets — Table 4, PDF p. 44

Annualized Sharpe ratios for Unified-Cov, ordered by T = 60/120/180/240:

| Panel | Cost | T=60 | T=120 | T=180 | T=240 |
|---|---:|---:|---:|---:|---:|
| Size/BM | 0 bp | 0.928 | 1.181 | 1.393 | 1.333 |
| Size/BM | 10 bp | 0.851 | 0.956 | 1.257 | 1.242 |
| Size/BM | 20 bp | 0.774 | 0.707 | 1.118 | 1.151 |
| Size/Investment | 0 bp | 0.897 | 0.589 | 0.909 | 1.012 |
| Size/Investment | 10 bp | 0.799 | 0.306 | 0.828 | 0.948 |
| Size/Investment | 20 bp | 0.700 | 0.025 | 0.746 | 0.884 |

Table 5 (PDF p. 45) reports Size/BM maximum short magnitudes for Unified-Cov of 0.162/0.449/0.451/0.455 and for Unified of 0.027/0.116/0.284/0.389 at T = 60/120/180/240. These are direct replication targets, not expected outcomes from the current-vintage public data until sample dates and return vintages are reconciled.

## U.S. empirical replication targets — Tables 4 and 5, PDF pp. 43–44

Annualized Sharpe ratios in Table 4, ordered by T = 60/120/180/240:

| Panel / rule | 0 bps | 10 bps | 20 bps |
|---|---|---|---|
| Size/BM — Unified | 0.723 / 0.929 / 1.082 / 1.248 | 0.696 / 0.812 / 0.926 / 1.120 | 0.668 / 0.685 / 0.766 / 0.987 |
| Size/BM — Unified-Cov | 0.928 / 1.181 / 1.393 / 1.333 | 0.851 / 0.956 / 1.257 / 1.242 | 0.774 / 0.707 / 1.118 / 1.151 |
| Size/BM — Covariance | 1.081 / 1.116 / 1.336 / 1.332 | 0.995 / 0.846 / 1.180 / 1.230 | 0.909 / 0.548 / 1.020 / 1.126 |
| Size/BM — Naive | 0.538 / 0.568 / 0.589 / 0.580 | 0.536 / 0.566 / 0.588 / 0.579 | 0.534 / 0.564 / 0.586 / 0.577 |
| Size/Investment — Unified | 0.746 / 0.666 / 0.730 / 1.005 | 0.724 / 0.598 / 0.678 / 0.899 | 0.701 / 0.519 / 0.624 / 0.792 |
| Size/Investment — Unified-Cov | 0.897 / 0.589 / 0.909 / 1.012 | 0.799 / 0.306 / 0.828 / 0.948 | 0.700 / 0.025 / 0.746 / 0.884 |
| Size/Investment — Covariance | 0.833 / 0.335 / 0.805 / 0.924 | 0.719 / -0.110 / 0.708 / 0.845 | 0.603 / -0.347 / 0.609 / 0.765 |
| Size/Investment — Naive | 0.577 / 0.605 / 0.625 / 0.615 | 0.575 / 0.603 / 0.624 / 0.614 | 0.573 / 0.601 / 0.622 / 0.612 |

Table 5 maximum short positions (absolute negative weight):

| Panel / rule | T=60 | T=120 | T=180 | T=240 |
|---|---:|---:|---:|---:|
| Size/BM — Unified | 0.027 | 0.116 | 0.284 | 0.389 |
| Size/BM — Unified-Cov | 0.162 | 0.449 | 0.451 | 0.455 |
| Size/Investment — Unified | 0.015 | 0.090 | 0.092 | 0.212 |
| Size/Investment — Unified-Cov | 0.282 | 0.422 | 0.274 | 0.290 |

These are primary-paper targets, not results from our implementation. The sample-start discrepancy between Section 7.1's Tmax=240 rule and Table 4's July 1963 OOS label must be resolved before comparing the levels directly.

## Implementation notes and deliberate conventions

- Primary estimator uses sample covariance with denominator T-1, matching the paper's definition.
- We use a logarithmic positive-λ1 search and refine around the best grid point. For N>=T, the lower bound is max(0.01 times average sample variance, 0.001); for N<T it is max(1e-7 times average sample variance, 1e-6). The upper bound is 0.01 (or 10 times the lower bound if needed). Figure 1 plots covariance λ over 1e-6 to 1e-2, but the paper does not state these as empirical search endpoints. The positive lower bound for N>=T is required by Theorem 5.3; the numerical endpoints are explicit conventions requiring sensitivity tests.
- For `N >= T`, covariance and unified covariance-regularized modes remain usable because λ1 > 0; mean-only and weight-only modes correctly raise because they require an invertible sample covariance.
- Weights are applied one month after their decision date.
- Risky asset weights may be negative and net risky exposure need not equal one; the residual is the risk-free sleeve.
- Transaction costs use drifted pre-trade risky weights, total asset returns, and the paper's L1 convention. Initial deployment is treated as a cash-to-target rebalance.
- The paper's Table 4 labels the U.S. OOS period July 1963–December 2025, while Section 7.1 requires a common Tmax=240-month warm-up. The public French Size/BM 100-portfolio panel becomes complete in July 1943, providing exactly 240 months through June 1963; the implementation now preserves that pre-OOS history and can start Size/BM OOS in July 1963. The public Size/Investment 100-portfolio panel begins in July 1963, so its 240-month warm-up forces OOS to begin in July 1983. Matching Table 4's July 1963 label for Size/Investment requires pre-1963 source data or clarification. The data vintage is the current Ken French Data Library CRSP vintage, not necessarily the vintage available to the authors.

## Repository implementation

- Estimator: `research/sandbox/sandbox_strategy_ouyang_2026_unified_shrinkage.py`
- Rolling Algo wrapper: `research/sandbox/ouyang_2026_unified_shrinkage_algo.py`
- French 100-portfolio builder: `data/pull_french_ouyang_2026.py`
- Tests: `tests/test_ouyang_2026_unified_shrinkage.py`
- Focused workflow: `.github/workflows/test-ouyang-2026-unified-shrinkage.yml`

No production registry entry is added.


## Target-volatility unit clarification — PDF page 42

Section 7.1 uses monthly return panels and explicitly sets \(w^\top \hat{\Sigma} w = 0.04^2\). The 4% target is therefore a **per-month portfolio standard deviation**, not an annualized 4% target. The implementation's `target_volatility=0.04` is on the same monthly scale as the sample covariance; annualization is applied separately when reporting Sharpe ratios. Existing equation-level tests assert the resulting monthly estimated volatility equals 0.04.


## U.S. OOS alignment correction — 2026-11-29

The earlier U.S. runner truncated both panels to July 1963 **before** computing the common 240-month warm-up. This incorrectly discarded the 1943-07–1963-06 Size/BM training history and delayed its first OOS return to July 1983. The loader now preserves the full available panel history through December 2025; the runner applies the paper's July 1963 OOS reporting floor only after rolling weights are computed. Thus:
- Size/BM: complete panel starts July 1943; 240-month warm-up ends June 1963; first OOS return July 1963.
- Size/Investment: public panel starts July 1963; 240-month warm-up ends June 1983; first OOS return July 1983.

Turnover, gross exposure, maximum short weight, and transaction-cost summaries are now restricted to decisions that actually govern OOS holding months. The final December 2025 decision is excluded because it would govern January 2026, outside the reported sample. Focused regression tests cover preservation of pre-OOS Size/BM data, the OOS cutoff, and decision-to-holding-month turnover alignment.
