# Zakamulin (2016), SSRN 2773134 — VIX peak event-study rule sheet

## Source

Valeriy Zakamulin, “Abnormal Stock Market Returns Around Peaks in VIX: The Evidence of Investor Overreaction?” second draft dated May 1, 2016, SSRN 2773134, 44 pages.

- SSRN: https://ssrn.com/abstract=2773134
- Full text copy: https://www.scribd.com/document/846216818/ssrn-2773134
- Independent summary: https://www.cxoadvisory.com/sentiment-indicators/stock-market-performance-around-vix-peaks/

## Data

- Daily VIX closes from Yahoo Finance.
- Daily value-weighted dividend-adjusted returns for all NYSE, AMEX and NASDAQ firms from the Ken French Data Library (not SPY returns).
- Full sample: 1990-01-01 through 2015-12-31, 6,552 daily observations.
- Main robustness splits: 1990–2002 and 2003–2015.
- Cross-sectional tests use French size and book-to-market portfolios.
- Simple returns are converted to log returns for the event study.
- Descriptive phase mean/volatility inference uses 10,000 stationary block-bootstrap resamples, with block length selected by Politis–White; Shapiro–Wilk and first-order autocorrelation tests are also reported.

## Exact VIX turning-point methods

The paper uses two distinct retrospective dating procedures.

### Lunde–Timmermann filter

Let lambda_1 trigger falling-VIX to rising-VIX transitions and lambda_2 trigger rising-VIX to falling-VIX transitions.

- After a trough, track the maximum VIX since that trough. A peak is dated at that historical maximum once the current VIX has fallen by more than lambda_2 from the maximum.
- After a peak, track the minimum VIX since that peak. A trough is dated at that historical minimum once current VIX has risen by more than lambda_1 from the minimum.
- Paper parameters: lambda_1=30%, lambda_2=20%.

This rule only identifies the peak after the subsequent decline exceeds 20%; the signal date is later than the event date.

### Bry–Boschan dating algorithm

- Initial local extrema are identified using a window of 4 observations on either side.
- Enforce alternation by retaining the highest of consecutive peaks and lowest of consecutive troughs.
- Censor extrema within the first/last 20 observations.
- Remove cycles shorter than 22 days.
- Remove phases shorter than 10 days unless the one-day relative VIX move exceeds 30%.
- Repeat censoring until constraints hold.

Parameters: tau_window=4, tau_censor=20, tau_cycle=22, tau_phase=10, theta=30%.

This method is also retrospective: a local extremum requires observations on both sides, and censoring/alternation can revise earlier turning-point labels.

## Event-study design

- Event day 0 is the retrospectively dated VIX peak.
- Event window: [-10,+10] trading days.
- Constant-mean regression with one dummy for each event day:
  r_t = mu + sum_{tau=-10}^{10} gamma_tau D_{t,tau} + epsilon_t.
- gamma_tau is the mean abnormal return on event day tau.
- Use Newey–West standard errors because of serial dependence and heteroskedasticity.
- CAR_tau is the cumulative sum of event-day abnormal-return coefficients from -10 through tau.
- If a VIX phase is shorter than a given event-day offset, its dummy is omitted for that phase.
- The paper's primary reported event study uses Bry–Boschan peaks; Lunde–Timmermann results are described as qualitatively and quantitatively similar.

## Reported benchmarks

- Average rising-VIX phase duration: 18.5 days; falling-VIX: 26 days (ratio 1.4).
- Mean daily market return during rising VIX: -0.26%; during falling VIX: +0.25%.
- Average cumulative market return over a rising phase: -4.5%; over a falling phase: +6%.
- Event-day mean abnormal return on day 0: -1.51%.
- Mean abnormal return on day +1: +0.83%; positive abnormal returns decay toward zero thereafter.
- CAR on day 0: -4.71%; CAR remains significantly negative at day +10.
- Mean daily AR is statistically significant for seven days preceding and including the peak and five days following it.
- For below-median peak amplitudes, CAR on day 0 is -2.88%, and CAR at day +10 is -1.53%.
- For above-median amplitudes, CAR on day 0 is -6.59%, and CAR at day +10 is -2.43%.

## Overreaction and cross-sectional tests

The paper tests whether negative pre-peak CAR is followed by positive post-peak CAR and whether larger pre-peak losses imply stronger subsequent adjustment. It estimates the correlation of pre/post CAR across peak-amplitude deciles and tests the slope of post-peak CAR on pre-peak CAR.

For size and value/growth portfolio differences, the paper estimates daily abnormal-return regressions including Fama–French market, SMB, HML and Carhart momentum factors. The results show small and growth stocks experience larger corrections than large and value stocks; these differences are not fully explained by the included standard factors.

## Tradability audit — critical limitation

This paper is an event study, not an executable strategy specification. The abnormal-return event is anchored to a peak date known only retrospectively. The Lunde–Timmermann peak is not confirmed until VIX has fallen more than 20% from the intervening maximum. Bry–Boschan requires right-side observations and repeated censoring; the event date therefore precedes the date on which the final turning-point label is knowable. The post-peak AR is strongest immediately (+0.83% on day +1) and persists for only about five trading days; the independent CXO summary explicitly warns that identification delay confounds exploitation and that reported returns are gross, with likely wider bid–ask spreads during VIX spikes.

No paper-defined rule says to buy at the retrospective peak, at the confirmation date, or at a specified delayed execution time. A buy-on-confirmation rule would be a new adaptation and must be labeled as such, tested with the actual historical confirmation timestamp, next-session execution, realistic crisis-period costs, and the paper's exact daily market universe. It must not be presented as a replication of the event study.

## Existing-code comparison and decision

Existing project VIX/regime/market-timing modules may overlap with general volatility timing, but none is automatically equivalent to the paper's two peak-dating algorithms and event-study regressions. The paper does not prescribe an investable allocation or signal rule. No strategy code was added and no local performance is claimed.

**Status: FULL SOURCE REVIEWED / EVENT-STUDY METHOD EXTRACTED / NOT A PAPER-PRESCRIBED TRADING STRATEGY.** The correct implementation target, if pursued, is a reproducible event-study research module with explicit confirmation timestamps, not an invented Algo strategy.

## Exact next step

Review SSRN 5602050, “Expected Utility Loss in Mean-Variance Portfolios with Transaction Costs,” from the downloaded paper set. Extract its exact utility-loss objective, trading-cost model, rebalancing rule, and whether it yields a discrete-time executable portfolio update; compare with existing max-Sharpe and transaction-cost optimizer code before implementing anything.
