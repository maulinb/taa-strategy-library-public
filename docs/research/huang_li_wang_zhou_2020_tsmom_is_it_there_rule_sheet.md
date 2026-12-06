# Huang, Li, Wang & Zhou (2020) — Time-Series Momentum: Is It There?

- Source: SSRN 3165284; *Journal of Financial Economics* 135 (2020), 774–794.
- Repository source PDF: `docs/literature/ssrn-3165284.pdf`.
- Full-text version reviewed: 61-page author manuscript, submitted 13 April 2019; public full-text copy: https://assets.super.so/e46b77e7-ee08-445e-b43f-4ffd88ae0a0e/files/0f0ce3d1-afa7-4f53-bbab-ef381ce971b7.pdf
- Review date: 2026-12-05.

## Research question and disposition

This is an empirical/econometric reassessment of the Moskowitz–Ooi–Pedersen time-series-momentum (TSM) result, not a new standalone asset-allocation algorithm. Its principal contribution is a set of falsification tests and a TSM-versus-time-series-history (TSH) comparison. Existing repository TSMOM strategies are not this paper's empirical study. Do not label an ordinary 12-month sign strategy as an implementation of this paper.

The only distinct portfolio rule introduced as a diagnostic comparator is TSH: take the sign of the asset's cumulative return from the beginning of the available sample through month t, then apply that sign to month t+1. The paper explicitly says this does not require time-series return predictability. This can be implemented as a research comparator when the original asset panel is available; it should not be promoted as a new predictive strategy.

## Data and sample

- 55 futures/forward instruments, January 1985–December 2015: 24 commodities, 9 developed equity-index futures, 13 developed government-bond futures, and 9 currency forwards.
- Same instruments and source families as Moskowitz, Ooi & Pedersen (2012); daily excess returns from nearest or next-nearest-to-delivery contracts are compounded into monthly cumulative return indices.
- All returns mean excess returns unless explicitly stated otherwise.
- Investment strategy comparisons cover 1986–2015; monthly regression OOS period is January 2000–December 2015 after the first 15 years (1985–1999) are used for initial estimation.
- The current repository inventory contains broad TSMOM strategy implementations and French equity/industry/size data, but no verified complete 55-contract daily futures/forward panel with the MOP contract-roll and excess-return conventions. Equity-only proxies cannot reproduce the cross-asset paper.

## Exact methods transcribed

### Asset-by-asset predictability (Eqs. 1–2)

For asset i:
`r(i,t+1) = alpha(i) + beta(i) * r(i,t-12:t) + error(i,t+1)`.
Report slope, Newey–West t-statistic, R-squared. OOS forecast coefficients are recursively estimated using information through t; compare against the historical sample-mean forecast using Campbell–Thompson OOS R-squared. Initial estimation window: 15 years. Clark–West test assesses positive OOS R-squared.

Paper targets: only 8/55 slopes significant at 10% (3 at 5%); mean in-sample R-squared 0.39%. 45/55 OOS R-squared values negative; mean OOS R-squared -0.67%; only 3 significant at 10%.

### Pooled predictability (Eqs. 3–14)

MOP-style pooled dependent and predictor returns are scaled by ex-ante annualized volatility. Daily EWMA variance uses lagged daily returns, annualization factor 261, and a decay parameter chosen for a 60-trading-day effective weight sum. Pooled slope t-statistics cluster by month. Horizons span 1–60 months; a sign-predictor variant is also tested.

Two 1,000-replication bootstrap procedures are specified:
1. Wild bootstrap: fitted pooled regression, residuals multiplied by independent Rademacher (+1/-1, equal probability) draws; re-estimate pooled regression in each replication.
2. Pairs bootstrap: resample the observed predictor/dependent-variable pairs jointly with replacement; re-estimate in each replication.

The 97.5th percentile is used as the one-sided 5% critical threshold. The paper reports, for h=12, real-data pooled t=4.34 versus wild-bootstrap critical statistic 12.53 and pairs-bootstrap 4.83. With fixed-effect demeaning, pooled t=3.37; bootstrap inference still does not support TSM. Without volatility scaling, the pooled t-statistics are materially smaller.

### TSM versus TSH (Eqs. 16–20)

Asset-level, unscaled rules:
- TSM return at t+1: sign of trailing 12-month cumulative excess return through t times next-month excess return.
- TSH return at t+1: sign of cumulative excess return from sample start through t times next-month excess return.

At portfolio level both use the same equal-weight rule across the investable set N_t. The paper also studies volatility weighting, past-12-month-return weighting, and zero-investment equal weighting. Long and short legs are reported separately.

Reported 1986–2015 result: equal-weight TSM minus TSH average return difference 0.14%, p=0.19. FF4 alpha difference 0.10%, p=0.29; AMP3 alpha difference -0.02%, p=0.84. The TSM and TSH strategies are statistically indistinguishable; performance mainly comes from long legs, while short-leg returns/alphas are insignificant. TSM's 12-month pooled predictive slope in the real sample is about 0.08; simulations use beta=0.1, 0.2, 0.4 and 1,000 paths of 372 months.

## Assumptions and implementation cautions

- The futures/forward return series are excess returns; do not substitute total-return ETF prices without labeling the result as a proxy.
- Contract roll selection and daily-to-monthly compounding matter.
- The pooled EWMA volatility is lagged (no same-day information); its effective-weight-sum convention must be implemented exactly and tested.
- OOS coefficients use data only through the forecast origin; initial training is 180 months.
- Bootstrap sample construction differs materially between wild and pairs methods. Preserve the cross-sectional/time indexing required by each method; naive iid resampling of individual monthly observations is not a substitute.
- TSH cumulative return sign is formed from the beginning of the sample; it is not a rolling 12-month mean and not an ex-post full-sample asset mean.
- The paper is not an argument to promote TSH as a return-predictive strategy.

## Existing-code overlap audit

The repository contains multiple TSMOM strategies and the separate Zakamulin 7318318 common-signal/own-signal TSMOM research implementation. These are related benchmarks, not this paper's pooled-regression inference, wild/pairs bootstrap, or TSH comparator. No exact SSRN 3165284 replication module was found in the source tree. Do not duplicate a generic TSMOM Algo merely to claim implementation.

## Status and next step

**SOURCE REVIEWED / METHOD TRANSCRIBED / NO PAPER-FAITHFUL EMPIRICAL IMPLEMENTATION YET / DATA BLOCKED.**

Next exact step: identify and verify whether the repository or licensed user data contain all 55 MOP instruments' daily nearest/next-nearest contract excess returns for 1985–2015, plus the original contract mapping/roll construction. If absent, do not synthesize with ETFs or French equity portfolios. The appropriate deliverable would then be a research-only replication harness (asset regressions, pooled regressions, both bootstrap procedures, TSM/TSH portfolio comparison) once that panel is available—not a new production strategy. Continue the downloaded-paper queue meanwhile.
