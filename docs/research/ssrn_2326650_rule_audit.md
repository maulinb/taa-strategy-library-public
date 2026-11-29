# SSRN 2326650 — source and implementation audit

**Paper:** Guofu Zhou and Yingzi Zhu, *A Theory of Technical Trading Using Moving Averages* (SSRN 2326650; posted 17 Sep 2013, revised 23 Mar 2014).  
**Related full-text working-paper copy inspected:** *An Equilibrium Model of Moving-average Predictability and Time-series Momentum*, current version 23 Sep 2013. The title/version differs, but the author pair, model, and abstract match the SSRN paper.  
**Sources:** [SSRN abstract and revision metadata](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2326650); [full-text PDF copy](https://www.ckgsb.com/uploads/201409/12.03%20Yingzi%20Zhu.pdf).

## Disposition

**Do not add a standalone production or sandbox `Strat` as a paper-faithful replication.** This is primarily an equilibrium-theory paper. It explains why technical investors' moving-average demand can affect equilibrium prices and generate return predictability. It does not provide a complete implementable portfolio rule with target weights, risk sizing, cash allocation, rebalancing protocol, transaction costs, or execution convention.

The paper is nevertheless useful as a theoretical basis and as a source of testable predictor definitions. Those should be kept distinct from a claimed replication of a trading strategy.

## Extracted testable relationships

1. Technical investors use an exponentially weighted moving average of past prices in the continuous-time model:
   `A_t = integral_{-infinity}^{t} exp[-alpha(t-s)] P_s ds`,
   with state evolution `dA_t = (P_t - alpha A_t)dt` (model equations 4–5).
2. The equilibrium model motivates the predictive regression
   `r_{t+1} = a + b (A_t/P_t) + error_{t+1}`
   (equation 47). The paper says the continuous-time average can be approximated empirically by a simple moving average over the selected lag window (equation 48).
3. The empirical S&P 500 exercise uses daily moving-average prices with windows from 10 to 200 trading days to forecast monthly returns over Jan 1963–Dec 2012. The reported slopes are positive; the 10-day and 100-day cases are statistically significant at 1% and 5%, respectively. This is an empirical predictor test, not a portfolio specification.
4. The model uses a 12-month MA learning horizon to explain short-run positive and longer-run negative return autocorrelation. The paper discusses the past 12-month return predicting the next month, consistent with time-series momentum. It does not prescribe an investable cross-asset portfolio construction.
5. Section 5.2 suggests a possible further TSMOM improvement: regress returns on the moving average of past returns, constraining the coefficients to be equal over lags up to (L). The paper presents this as a possible avenue, not a fully specified trading system.

## What is missing for a faithful strategy

- A specified asset universe and investable proxy construction.
- A chosen lookback (L) or a point-in-time parameter-selection procedure for the empirical predictor.
- A rolling/expanding estimation schedule and a rule for handling unstable or insignificant coefficients.
- A mapping from the forecast to target exposure, including leverage, shorting, cash, and risk limits.
- Rebalance timing, execution lag, turnover, and transaction-cost assumptions.

Any strategy that fills these gaps would be a labeled reconstruction or a new research hypothesis, not the paper's own trading rule.

## Existing repository overlap

- `strategy_trendfactor.py` already implements the related Han–Zhou–Zhu trend-factor construction (working-paper lineage SSRN 2182667 / published 2016 RFS paper), including the MA-price/current-price functional form across multiple horizons and monthly cross-sectional portfolio formation.
- `strategy_zhou_ssrn968216.py` / its sandbox counterpart already covers Zhu & Zhou (2009), the distinct asset-allocation application of moving averages.
- The current paper's single-market MA predictive regression and its theoretical 12-month TSMOM explanation are not equivalent to either implementation, but they do not specify enough portfolio mechanics to justify another registered strategy.

## Recommended next work

Keep this paper as a theoretical/source reference. If desired later, test the (A_t/P_t) monthly-return predictor and equal-coefficient past-return regression as explicitly labeled **forecasting experiments** with expanding/rolling estimation, strictly lagged signals, and out-of-sample forecast evaluation. Do not promote them as paper-faithful strategies absent a specified portfolio map.

**Status:** Full-text rule extraction completed; no new Strat warranted; no production code changed.
