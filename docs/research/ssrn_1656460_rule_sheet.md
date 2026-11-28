# Han, Yang & Zhou (2013) — SSRN 1656460 Rule Sheet

**Paper:** Yufeng Han, Ke Yang, and Guofu Zhou, “A New Anomaly: The Cross-Sectional Profitability of Technical Analysis,” *Journal of Financial and Quantitative Analysis* 48(5), 1433–1461 (2013).

- SSRN: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=1656460
- DOI: https://doi.org/10.1017/S0022109013000586
- Full text: https://www.nowandfutures.com/large/TA_profitability_ssrn-id1656460.pdf
- CFA Institute digest: https://rpc.cfainstitute.org/research/cfa-digest/2014/08/a-new-anomaly-the-cross-sectional-profitability-of-technical-analysis-digest-summary

## Original construction and rule

1. Form ten NYSE/Amex volatility portfolios using annual standard deviations estimated from daily returns during the preceding year; rebalance membership at prior year-end.
2. Decile 1 is lowest volatility and decile 10 highest. Constituents are equal-weighted; compute daily portfolio index levels and returns.
3. For L = 10, 20, 50, 100, or 200 trading days, compare the latest close with the arithmetic mean of the latest L closes.
4. At close t, hold the decile if P[t] exceeds its L-day MA; otherwise hold the 30-day T-bill asset. This close-t decision applies to the next daily return under the repository's B[t-1] execution convention.
5. MAP return equals timing-portfolio return minus the same decile's buy-and-hold return. It is a zero-cost return difference, not an investable long-only NAV.

## Sample and findings

The paper studies NYSE/Amex volatility deciles from July 1963 to December 2009 and Nasdaq deciles from January 1973 to December 2009. The 10-day MA is the main specification. MAP returns and risk-adjusted alphas are positive and generally stronger for higher-volatility portfolios; the highest decile is not always above decile 9. Longer MA horizons retain positive results, generally with smaller magnitudes. The paper also investigates size portfolios and alternative information-uncertainty sorts, not included in this first implementation.

## Required inputs for faithful replication

- Daily CRSP security returns/identifiers with delisting-return treatment consistent with the paper.
- Point-in-time NYSE/Amex membership and prior-year daily volatility to form annual deciles.
- Equal-weighted daily decile returns and reconstructed price indices.
- Daily 30-day T-bill total-return index aligned to the CRSP trading calendar.
- Fama-French factors and conditioning variables for the paper's regressions.

The sandbox module consumes a prepared daily price-index panel with DECILE_1 through DECILE_10 and RF. It does not fabricate CRSP data. Status is **rule implementation / data-dependent reconstruction, not numerical replication**. Module: research/sandbox/sandbox_strategy_zhou_ssrn1656460.py. Tests: tests/test_zhou_ssrn1656460_sandbox.py.

The module reports investable timing CAGR, Sharpe, and maximum drawdown, plus MAP arithmetic annualized mean, volatility, and Sharpe. MAP is a zero-cost difference series, so its statistics are not the investable portfolio's CAGR or drawdown.

## Execution convention

The MA includes the close at t, consistent with the paper's displayed latest-L-close equation. Weights are unshifted close-t decisions. AlgoResult holds B[t-1] over return t; do not shift the weights again inside the module.
