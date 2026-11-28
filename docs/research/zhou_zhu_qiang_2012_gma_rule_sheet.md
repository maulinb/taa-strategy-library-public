# Zhou, Zhu & Qiang (2012) — Rule Sheet

**Paper:** Guofu Zhou, Yingzi Zhu, and Sheng Qiang (2012), “Asset allocation: can technical analysis add value?”, *International Journal of Portfolio Analysis and Management* 1(1), 43–58.

- Publisher full text PDF: https://www.inderscience.com/filter.php?aid=46908
- DOI: https://doi.org/10.1504/IJPAM.2012.046908
- Related theoretical foundation: Zhu & Zhou (2009), “Technical analysis: An asset allocation perspective on the use of moving averages,” https://doi.org/10.1016/j.jfineco.2008.07.002

## Why this is a high-priority implementation

This paper turns the GMA concept into a discrete-time mean-variance allocation rule and tests it on the US stock market from January 1926 to March 2011. It explicitly compares GMA, pure MA, and fixed allocation, and evaluates the financial crisis and historical bear markets. This is more directly useful for a TAA implementation than the continuous-time theoretical derivation alone.

## Signal

For lookback L, compute the arithmetic moving average from the latest L daily ex-dividend prices, including the current close. Define eta[t] = 1 when S[t] > MA[t,L], otherwise 0. The paper studies multiple lookbacks; the 200-day rule performs best in its headline γ=4 comparison.

Daily MA signals are computed from prices excluding dividends; portfolio returns include dividends. T-bill rates proxy for the risk-free return.

## Generalized MA allocation

The risky-asset allocation is:

    w[t] = xi_fix + xi_mv * eta[t]

The paper defines unconditional sample moments:

- m1 = E[R[t+1]], the unconditional mean excess stock return.
- m2 = E[eta[t] * R[t+1]], the unconditional mean excess return of the pure MA rule.
- v1 = E[Var(R[t+1] | information at t)].
- v2 = E[Var(eta[t] * R[t+1] | information at t)].
- v12 = E[Cov(R[t+1], eta[t] * R[t+1] | information at t)].

Under mean-variance utility with risk aversion γ, the optimal coefficients from the paper's first-order conditions are:

    xi_fix = (m1*v2 - m2*v12) / (gamma * (v1*v2 - v12**2))
    xi_mv  = (m2*v1 - m1*v12) / (gamma * (v1*v2 - v12**2))

Under constant conditional variance σ² and binary eta with buy probability p, the moments simplify to v1=σ², v2=pσ², and v12=pσ². This gives:

    xi_fix = (m1 - m2) / (gamma * sigma² * (1-p))
    xi_mv  = (m2 - p*m1) / (gamma * sigma² * p * (1-p))

This simplified form is useful for independent implementation tests. The full paper uses GARCH(1,1) estimates for conditional volatility in its empirical application.

## Published implementation choices and results

- Sample: January 1926 through March 2011.
- Long-term mean return and volatility used in the empirical exercise: μ=9.06%, σ=15.25%.
- Conditional volatility: GARCH(1,1).
- MA signal: daily ex-dividend prices; returns include dividends.
- Risk-free asset: Treasury-bill rates.
- No leverage or short selling: equity allocation constrained to [0,1].
- Transaction costs are ignored.
- Rebalancing can be daily; the authors note monthly or quarterly rebalancing has little effect because signals persist.
- For γ=4, the 200-day MA works best among the reported windows for GMA and pure MA. The GMA's annual CE return is about 2 percentage points above fixed allocation; sample Sharpe is reported as 0.63 versus 0.46 for fixed allocation.
- During the recent financial crisis, γ=4 CE loss is reported as 36.39% for fixed allocation versus 8.51% for the strategy incorporating technical signals.

## Replication and adaptation boundaries

The paper's empirical rule estimates long-term moment parameters from the full historical sample. Using those full-sample parameters in a historical backtest would introduce look-ahead. A repository implementation must therefore distinguish:
1. A descriptive full-sample reconstruction (not tradable / not point-in-time).
2. A causal expanding or rolling estimate using only information available at each rebalance date (a live-tradable adaptation).

The causal adaptation should estimate m1, m2, v1, v2, and v12 using only completed return/signal pairs. A practical first version can use constant conditional variance; a second version can add a GARCH(1,1) forecast. Apply the paper's [0,1] equity constraint as the default empirical variant and report the unconstrained theoretical weights separately.

## Implementation status

Two causal variants are available in research/sandbox/sandbox_strategy_zhou_zhu_qiang_2012.py:

1. `volatility_method="constant"` retains the simplified constant-conditional-variance closed form as a baseline adaptation.
2. `volatility_method="garch11"` estimates a point-in-time GARCH(1,1) variance forecast and uses the paper's general conditional-moment equations. Since eta is binary and known at the decision time, the conditional variance of eta*R and conditional covariance of R with eta*R both equal eta*h; therefore v2=v12=E[eta*h].

For the GARCH path, the current defaults are a 1,260-session rolling estimation window and parameter refit every 21 sessions. These are transparent engineering choices, not parameters established by the paper; change them only as a documented sensitivity test. Parameters for a forecast dated t are fitted using observations strictly before t. The current signal at close t is then used to set the next-session allocation; the base Algo runner applies the execution lag.

This remains a **causal live-trading adaptation**, not an exact replication of the paper's full-sample empirical tables. The paper's reported full-sample moment estimates and its historical data construction need a separate descriptive reconstruction. In particular, SPY does not provide the 1926–2011 history required by the paper; an appropriate long-run ex-dividend price, total-return, and Treasury-bill dataset is still needed.

Dedicated tests cover the constant-volatility closed form, the GARCH conditional-moment coefficients, positive point-in-time variance forecasts, future-data invariance, lagged signal pairing, warm-up, bounds, and unshifted decision weights. Focused GitHub Actions tests are configured separately from full repository CI.
