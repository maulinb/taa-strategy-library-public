# Tu & Zhou (2010) — objective-based Bayesian portfolio prior audit

## Paper identity and scope

Jun Tu and Guofu Zhou, “Incorporating Economic Objectives into Bayesian Priors: Portfolio Choice under Parameter Uncertainty,” *Journal of Financial and Quantitative Analysis* 45(4), 959–986 (2010), DOI 10.1017/S0022109010000335. The repository contains the earlier SSRN working-paper PDF at `docs/literature/ssrn-968223.pdf`; the publicly indexed 2006 working-paper text was used to map the core equations below. The published paper is the target for any eventual replication, so version-specific differences must be checked before numerical validation.

This is a portfolio-selection method, not a standalone market-timing signal. It can become an allocation `Algo` only when supplied a point-in-time panel of risky-asset returns and a risk-free return series.

## Economic rule

For excess returns (R_tsim N(mu,V)), mean-variance utility is

`U(w)=w'\mu-(\tau/2)w'Vw`

and the known-parameter optimum is

`w^*=(1/\tau)V^{-1}\mu`.

The paper's key contribution is to construct a prior on expected returns by linking its mean to a prior portfolio (w_0) through the first-order condition:

`\mu\mid V\sim N(V\tau w_0,\sigma_\mu^2 V/s^2)`

where (s^2) is the average diagonal element of (V). The prior therefore places expected returns in directions consistent with the investor's chosen portfolio objective, rather than centering the prior at zero or at a generic sample estimate. The paper also considers an identity-covariance version, a standard data-based prior, a conjugate alternative, and Pastor–Stambaugh asset-pricing priors.

The paper's baseline no-data prior portfolio examples include equal weights summing to 0.5 (a 50% risky allocation) and an alternative summing to 1. The risk-aversion parameter is explicit and must not be inferred from a desired backtest result.

## Predictable-return extension

For predictable returns, the paper writes excess returns as a linear function of lagged predictors and models the predictor process as a VAR:

- (R_t=\mu+\mu_1 Z_{t-1}+v_t)
- (Z_t=\psi+\psi_1 Z_{t-1}+u_t)

The objective-based prior on the conditional mean uses the risky-return residual covariance:

`\mu\sim N(\Sigma_{rr}\tau w_0,\sigma_\mu^2\Sigma_{rr}/s^2)`.

This is not a generic momentum or trend rule. Predictors, predictor dynamics, portfolio constraints, utility, prior scale, and Bayesian posterior updating are part of the strategy specification.

## Empirical design reported in the working-paper version

- Monthly Fama–French 25 size/book-to-market portfolios and the three Fama–French factors.
- January 1965 through December 2004.
- Comparisons include diffuse priors, data-based priors, objective-based priors, and asset-pricing-model priors.
- The paper reports annual certainty-equivalent utility differences and out-of-sample loss measures; these are not directly comparable to CAGR or Sharpe from a modern ETF backtest.
- The working-paper text includes draft editorial comments and a 2006 date. Use the journal version's tables, parameter values, and exact out-of-sample protocol as the replication target.

## Implementation decision

**Do not code a purported paper replication yet.** The repository tree currently has no identified Fama–French 25 monthly portfolio cache or dedicated Tu–Zhou data builder. The existing factor/industry caches are not substitutes for the 25 size/book-to-market portfolios. A synthetic test panel can validate numerical routines, but cannot validate the paper's reported economic gains.

Before implementation, obtain or build the exact monthly FF25 value-weighted portfolio returns, factor returns, and risk-free series with verified units and date coverage. Then extract the journal-version details for:
1. the precise expanding/rolling estimation and portfolio rebalancing schedule;
2. the prior portfolio (w_0), \, `\tau`, `\sigma_\mu`, and `s^2` grids;
3. posterior distribution and predictive moments used for the Bayesian expected-utility optimization;
4. short-sale, leverage, and risk-free borrowing constraints;
5. the exact OOS loss function and benchmark portfolios.

## Proposed sandbox acceptance tests

- Closed-form known-parameter mean-variance solution matches `(1/tau) solve(V, mu)`.
- Objective prior mean equals `V @ tau @ w0` and is invariant to consistent covariance scaling.
- Posterior updates use only observations available before each rebalance date.
- Predictable-return extension uses lagged predictors and never same-month predictor values.
- Positive-definite covariance handling is explicit; no silent pseudo-inverse fallback.
- Portfolio weights obey the paper's stated constraints, with risky and risk-free weights summing to one.
- Synthetic Gaussian data recover known posterior/utility calculations within tolerance.
- Full FF25 replication compares the paper's reported CE and OOS-loss tables before any production registration.

## Sources

- Tu & Zhou (2010), DOI: https://doi.org/10.1017/S0022109010000335
- SSRN working-paper record: https://ssrn.com/abstract=968223
- Public working-paper PDF used for equation mapping: https://cicfconf.org/past/cicf2006/cicf2006paper/20060201092900.pdf
