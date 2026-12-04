# Detzel, Liu, Strauss, Zhou & Zhu — Learning and Predictability via Technical Analysis

**Source:** January 29, 2020 manuscript, SSRN 3115846; later *Financial Management* 50(1), 107–137 (2021). Primary PDF: https://apps.olin.wustl.edu/faculty/liuh/Papers/Bitcoin_Predictability.pdf. This rule sheet targets the 2020 manuscript unless later-published differences are explicitly checked.

## Paper's empirical Bitcoin specification

- Bitcoin daily close observations include weekends: n=7 observations per week. For stock/macro analyses the paper uses business-day observations n=5; do not mix these calendars.
- Let b_t=log(B_t). For horizons L in {1,2,4,10,20} weeks, ma_t(L)=(nL)^-1 sum(j=0..nL-1) b_(t-j). The predictor is pma_t(L)=b_t-ma_t(L), i.e. log price minus the equal-weighted moving average of log prices, **not** price divided by an arithmetic moving average.
- One-day predictive regressions forecast r_(t+1) using each pma_t(L). The conditional-uncertainty specification adds EWMA variance and its interaction with the predictor: r_(t+1)=a+b*pma_t(L)+c*sigma_t^2+d*pma_t(L)*sigma_t^2+error, with sigma_t^2=0.94*sigma_(t-1)^2+0.06*r_t^2. Initial variance is the sample variance over 2010-07-28–2010-12-05.
- OOS forecasts use expanding windows, with information through t to forecast t+1. Multiple in-sample/OOS split dates are reported; MEAN is the simple average of the five horizon-specific forecasts. Weekly-return forecasts use 7-day observations.
- Trading strategy for each horizon: S_(L,t)=1[pma_t(L)>0]; r^MA(L)_t=S_(L,t)*r_t+(1-S_(L,t))*r_(f,t). Thus it is long Bitcoin when log price is above its log-price moving average and otherwise holds the risk-free asset. The position is based on t information and earns t+1 return. This is long/cash, not long/short.
- Paper sample for the Bitcoin strategy summary: 2010-12-06–2018-06-30. The paper reports Bitcoin buy-and-hold Sharpe 1.8; MA strategies Sharpe 2.0–2.5, and MaxDD 64.4%–77.9% versus Bitcoin's 89.5%. MA strategies' Sharpe gains are reported as similar in both subsamples. The text reports $1 growing to $33,617 buy-and-hold versus about $148,549 for MA(2) over the sample. The authors also report alphas and Sharpe improvements of 0.2–0.6.

## Model assumptions / interpretation

The theoretical model has a risky asset with observable convenience yield whose latent growth rate follows a mean-reverting process; investors have heterogeneous priors and learn from the observed yield. Bitcoin is the motivating hard-to-value asset. The empirical moving-average rules are equal-weight approximations to model-implied weighted averages; fixed horizons are a deliberate empirical simplification.

## Data and unresolved parity requirements

- The current repository's data/crypto_spot_cache.csv contains BTC daily closes beginning 2014-09-17, not the paper's 2010-12-06 start. It can support a clearly labeled later-period diagnostic only; it cannot reproduce the paper's full-sample or first-half results.
- The paper explicitly obtains daily risk-free rates from the Kenneth French data library. For Bitcoin weekend observations it carries forward the most recently available one-day risk-free rate. A repository candidate is data/french_rf_daily.parquet; its actual date coverage/schema still needs inspection before use. Do not silently set cash to zero or forward-fill an unidentified rate.
- The paper's Bitcoin source is CoinDesk: from July 1, 2013 it reports an average price from large, high-volume, high-liquidity exchanges; before then it reports Mt. Gox. A generic Yahoo BTC-USD series is not source-equivalent.
- Exact daily close timestamp, source/vintage and treatment of missing calendar days must be checked against the paper's original Bitcoin data. No synthetic extension before 2014 is permitted.
- The paper also tests small/young/low-analyst portfolios and NASDAQ dot-com windows. Those require point-in-time CRSP/Compustat/analyst coverage data and are not interchangeable with French decile proxies.

## Repository overlap

Existing generic BTC/crypto modules are not equivalent unless they use the five log-price/MA horizons and the exact long-BTC/risk-free rule. strategy_btcregime.py is a BTC signal gating QQQ versus SHY; strategy_goldbtc_dualmom.py rotates gold/BTC; neither implements this paper's BTC-only long/cash MA family.

## Status

Source read and exact core empirical rules extracted. **Not yet implemented or empirically validated.** Before coding a full paper claim, obtain a verified 2010–2018 daily BTC close series and a documented daily risk-free series. If unavailable, a separately labeled 2014+ diagnostic may test mechanics but must not be presented as paper replication.
