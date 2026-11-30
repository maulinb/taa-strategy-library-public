# Zakamulin & Giner (2024), SSRN 4217513 — Optimal Trend Following Rules in Two-State Regime-Switching Models

Status: **theory engine implemented in sandbox; empirical reproduction not yet run**.

Primary source: Valeriy Zakamulin and Javier Giner, “Optimal Trend Following Rules in Two-State Regime-Switching Models,” SSRN 4217513 (revision November 4, 2023), published in *Journal of Asset Management* 25 (2024), 327–348. DOI: 10.1057/s41260-024-00357-0.

## Distinct algorithms

1. **Conventional two-state Markov switching model (NB(1))**: derive the return autocorrelation sequence from bull/bear transition probabilities, convert it to AR coefficients with Yule–Walker, and obtain an optimal EMA return-weight function. The closed-form ARMA(1,1) solution uses \(\phi=1-\alpha-\beta\), \(c=\pi_A\pi_B(\mu_A-\mu_B)^2/\sigma^2\), \(d=[1+\phi^2(1-2c)]/[2\phi(1-c)]\), and \(\theta=d-\sqrt{d^2-1}\); the EMA equivalent window is \((1+\theta)/(1-\theta)\).
2. **Expanded-state semi-Markov model (ESMSM), NB(q)/NB(s)**: represent bull and bear states with q and s sequential Markov substates. Compute multi-period transition matrices, aggregate them to macro-state transition probabilities, derive return autocorrelations, solve Yule–Walker for AR coefficients, and use normalized AR coefficients as the practical optimal return weights.
3. **Paper's empirical choice**: fit negative-binomial duration distributions for bull and bear spells separately over the U.S. 1875–1974 training sample, selecting integer q in 1..6 by maximum likelihood. The paper finds NB(4) for both states. Its Table 3 estimates success probabilities p=0.143 (bull) and p=0.192 (bear), with q=4; mean durations implied by these fitted distributions differ from the raw sample means.
4. **Trading rule**: compute the indicator from current and prior returns; use its sign as the decision signal; apply that signal to the *next* month's risky or risk-free return. Paper equation (38) is long-only: hold the risky market when prior indicator > 0, otherwise hold cash.
5. **Benchmarks**: buy-and-hold, 12-month momentum, and 10-month SMA. The paper reports annualized Sharpe ratios and Jobson–Korkie / Memmel tests against buy-and-hold.

## Implementation

- Code: `research/sandbox/zakamulin_optimal_trend_following.py`
- Tests: `tests/test_zakamulin_optimal_trend_following.py`
- Functions cover NB duration MLE, ESMSM transition matrix, macro transition probabilities, regime-implied return autocorrelation, Yule–Walker AR coefficients, normalized return weights, closed-form Markov EMA parameters, return indicator, and one-period-lagged long/cash strategy returns.
- The theoretical engine is data-independent. It does not fabricate turning points or claim a backtest.
- NB(q) parameterization is the paper's “trial of qth success” convention. For fixed q, MLE p=q/mean(duration). ESMSM transition probabilities are q*alpha and s*beta, with alpha=1/mean bull duration and beta=1/mean bear duration when those are supplied as moments. When fitting duration distributions directly, use fitted p as the per-substate success probability and alpha=p/q, beta=p/s.

## Empirical validation still required

1. Reproduce the Pagan–Sossounov (2003) bull/bear turning-point dating exactly on the U.S. monthly price index from January 1875 through December 1974.
2. Recover full US monthly returns and risk-free series, including Schwert pre-1926 returns and CRSP/French post-1926, plus the paper's pre-1920 commercial-paper proxy. Do not replace these silently with Shiller returns.
3. Fit NB(q) separately for bull and bear durations for q=1..6; verify the paper's Table 3: q=4, p=0.143 and p=0.192.
4. Use the fitted ESMSM parameters to compute 100 AR coefficients and truncate the trading indicator at 30 lags, matching the paper.
5. Evaluate NB(4), MOM(12), SMA(10), and buy-and-hold on the 16 country datasets, with one-month signal lag and local-currency returns. The paper uses the US-fitted weights for every market; for the US, OOS is 1975–2020; for other markets, their full sample.
6. Reproduce Table 4 Sharpe ratios and one-sided Jobson–Korkie test with Memmel correction. Include costs only as a separate extension; the paper's empirical study is explicitly without transaction costs.
7. Add an independent 2021/2022 US-only run to current date as a modern robustness extension, clearly separated from the 1875–2020 paper replication.

## Paper parameter landmarks

- U.S. state durations in Table 2: bull mean 23.56 months; bear mean 16.07 months.
- Table 2 annualized conditional means: bull 25.11%; bear -24.00%.
- Table 2 annualized conditional standard deviations: bull 16.27%; bear 17.86%.
- Table 3 NB(q) fit: q=4 for both states; p=0.143 bull and p=0.192 bear.
- Empirical training: January 1875–December 1974; U.S. OOS: January 1975–December 2020.
- Theoretical model illustration: annualized bull/bear means +25%/-25%, annualized std 18%/18%, mean durations 28/14 months; ESMSM q=1..4.

## Important replication caveat — duration likelihood support

The current NB MLE correctly enforces the standard NB(q) support n >= q, so candidate shapes larger than the shortest observed spell are excluded. The paper's Table 2 reports minimum durations of 4 bull months and 5 bear months, yet Table 3 reports finite likelihoods for q=5 and q=6. That is not reconciled by the accessible text transcription. The implementation must not silently relax the NB support or fabricate likelihood values to force Table 3. The selected q=4 result is testable from the reported sample minima; exact Table 3 reproduction for q=5/6 needs clarification from the source PDF / author's duration convention.


## Historical regime-dating source correction (2026-11-30)

The empirical Pagan–Sossounov chronology must be dated on a monthly **price-only** index, not on dividend-reinvested total-return wealth. The source-aligned reconstruction now uses Schwert unadjusted capital returns to build the 1835–1870 price segment, NBER Macrohistory M1125AUSM343NNBR for 1871–1956, and Shiller P for 1957–1997. The four documented NYSE closure months in Aug–Nov 1914 are linearly interpolated only in the price index. The full 1835–1997 series supplies symmetric-window and endpoint-censor context; only fully completed phases within Jan-1875–Dec-1974 enter the calibration. Schwert-derived source cache is local-only/git-ignored and must not be uploaded or redistributed.

The P&S short-phase exception is applied to the total price change between adjacent turning points (`abs(P_right/P_left - 1) >= 20%`), not to any individual monthly return within the phase. A regression test covers an interim price spike that reverses before the right turning point.

Implementation details and validation trail: `research/hunts/zakamulin_four_papers_fulltext_audit_20261128.md`. The first composite-source CI attempt exposed two test/parser issues; both were fixed, and the current full validation run is pending. Do not promote or publish the updated Table 2/NB4 figures until the composite-source workflow passes and its artifacts have been reviewed.


## Source-aligned chronology result and return-moment audit (2026-11-30)

The Schwert/NBER/Shiller composite chronology run passed (workflow `46497466272`, artifact `15415506849`, 26 focused tests). It identifies 29 bull and 30 bear phases, matching the paper's counts; mean durations are 24.97/15.73 months vs 23.56/16.07, and minimum durations 4/5 match exactly. Conditional moments using dividend-inclusive market total returns are bull +26.94% / 15.76% volatility and bear -18.51% / 18.38%, versus paper +25.11% / 16.27% and -24.00% / 17.86%. NB duration MLE selects q=3 for both states, not the paper's q=4. A new diagnostic will also compute conditional moments from price-only index returns to test whether the paper's Table 2 state moments use capital gains rather than total returns; strategy OOS backtests continue to use total returns.


## Price-only versus total-return conditional moments (2026-11-30)

The source-aligned chronology identifies the paper's exact 29 bull / 30 bear phases. A separate diagnostic compares conditional moments calculated from (a) Schwert/French dividend-inclusive market total returns and (b) price-only index returns from the P&S chronology:

| State | Return source | Annualized mean | Annualized volatility | Paper mean | Paper volatility |
|---|---|---:|---:|---:|---:|
| Bull | Total return | +26.94% | 15.76% | +25.11% | 16.27% |
| Bull | Price-only | +21.63% | 12.71% | +25.11% | 16.27% |
| Bear | Total return | -18.51% | 18.38% | -24.00% | 17.86% |
| Bear | Price-only | -23.91% | 14.02% | -24.00% | 17.86% |

Price-only returns nearly match the paper's bear mean but understate volatility and the bull mean; total returns match volatility more closely but materially understate the bear loss. Neither series reproduces all four moments. The exact phase counts and close durations are validated; conditional moment and NB(q) fit parity remain open. The fixed-paper NB(4) OOS backtest is separate from this duration MLE diagnostic.


## Frozen-weight U.S. OOS results and significance (2026-11-30)

Final validation run `46498177006` passed compilation, focused tests, historical source construction, backtest, and artifact upload. Frozen paper NB(4) weights, OOS Jan-1975–Dec-2020 (552 months): CAGR 10.40%, annualized volatility 11.34%, excess Sharpe 0.5521, MaxDD -24.33%. Comparators: buy-and-hold 12.67% / 15.55% / 0.5714 / -50.31%; 10-month SMA 11.11% / 12.04% / 0.5805 / -24.33%; 12-month momentum 11.33% / 13.04% / 0.5611 / -29.85%. Paired one-sided Sharpe tests show no significant difference for NB4 vs SMA (p=0.696), buy-and-hold (p=0.569), or momentum (p=0.541). The NB4 overlay materially reduces drawdown versus buy-and-hold, but does not beat 10-month SMA or momentum on Sharpe in this reconstruction. Do not promote until the conditional-moment and NB duration MLE discrepancies are resolved.


## Market excess-return conditional-moment diagnostic (2026-11-30)

Added a third Table 2 moment convention: market total returns minus the aligned risk-free return, in addition to total-return and price-only moments. The price-only bear mean nearly matches the paper (-23.91% vs -24.00%), while total-return volatility is closer; the excess-return diagnostic will test whether the paper reports excess rather than total market returns. Strategy OOS remains total-return based. Validation run pending.


## Table 3 NB estimation-window correction (2026-11-30)

A further source-methodology audit identified that the previous implementation fit the negative-binomial duration distribution on the same Jan-1875–Dec-1974 phases used for Table 2. The paper's Table 3 estimates the duration model from the **full 1835–1997 P&S chronology**, while Table 2 reports state moments/counts for the narrower 1875–1974 calibration period. This distinction is consistent with the Table 3 p values: q/p implies approximate full-sample duration means near 28 months (bull) and 20.8 months (bear), unlike the Table 2 subperiod means 23.56/16.07. Updated the calibration function to fit NB on all complete phases in the full price history and retain Table 2 return moments only for phases fully inside the requested window. Added a synthetic test proving that the NB sample extends outside the Table 2 window. Full historical rerun pending.


## NB(q,p) duration parameterization correction (2026-11-30)

A mathematical reconciliation of Table 3 resolved the apparent q=5/6 support contradiction. The paper's duration variable is the **count of self-transition months (failures) before q state advances**, with NB PMF `C(n+q-1,n) p^q (1-p)^n`, support n≥0. Thus q may exceed the minimum observed phase duration; the MLE is `p=q/(q+mean_observed_duration)`. The observed phase-duration mean is `q*(1-p)/p`, while the expanded Markov chain's total sojourn including q state advances is `q/p`. This explains why Table 3 p values imply q/p ≈27.97/20.83 months while the corresponding failure-count means are ≈23.97/16.83, close to Table 2's 23.56/16.07. The earlier shifted NB likelihood `C(n-1,q-1)p^q(1-p)^(n-q)` and q≤minimum-duration restriction were the wrong parameterization for this paper. Updated both the theoretical module and empirical Table 3 fitter, and added tests for q>minimum-duration support, MLE p, observed mean, and Markov mean. Full source-aligned validation pending.


## Corrected NB(q,p) full-history fit results (2026-11-30)

The corrected count-of-failures NB likelihood passed the full source-aligned run `46502313561` (all focused tests, historical builder, OOS backtest, artifact `15418682563`). Full 1835–1997 P&S duration sample: 46 bull and 46 bear phases; mean observed durations 25.26 and 15.26 months; minimum 4 months in both states. The NB count-of-failures MLE selects **q=3 for bull** (p=0.1062) and **q=4 for bear** (p=0.2077). The paper reports q=4/q=4 and p=0.143/0.192. The q=4 candidate probabilities from our data are bull 0.1367 and bear 0.2077; they are reasonably close but do not exactly reproduce the paper. This correct parameterization now permits all q=1..6, including q>minimum duration. The residual q selection / probability difference remains a data/chronology audit item; do not force q=4 by tuning.

For Table 2, the 1875–1974 P&S chronology still matches 29 bull / 30 bear phases and 4/5-month minimum durations. Conditional **excess-return** moments are bull +24.11% / 15.80% volatility and bear -21.95% / 18.39%, closer to paper (+25.11% / 16.27%, -24.00% / 17.86%) than either total-return or price-only moments. Table 2 mean durations remain 24.97 / 15.73 months versus 23.56 / 16.07. The exact phase counts, close durations, and improved excess-return moments validate the source-aligned workflow; NB q/p and remaining moment differences are still open.


## NB estimation-window scope comparison (2026-11-30)

The earlier conclusion that Table 3 must use the full 1835–1997 chronology is not yet proven. Table 3 q=4 probabilities also imply observed failure-count means close to the Table 2 1875–1974 sample means. The empirical audit now fits the corrected count-of-failures NB likelihood on **both** scopes and records each scope separately: (1) phases wholly inside 1875–1974 (Table 2 sample), and (2) all completed phases in the full 1835–1997 price history. The previous full-history q3 bull/q4 bear result remains valid for scope 2, but should not be presented as the paper's Table 3 estimate until the Table 2-scope comparison and original paper wording are checked. Revalidation pending.


## Dual-scope NB fit comparison completed (2026-11-30)

Run `46503723799` passed the full 4217513 workflow and focused tests; artifact `15417874759` (SHA-256 `9b8b3aa30e9afe651341882ba3affa6e9e5929f99a070cfed7d941ca1284ee97`). The corrected NB count-failures likelihood was fitted on both possible samples:

| State / scope | States | Mean observed duration | Best q | Best p | q=4 p | q=4 log-likelihood |
|---|---:|---:|---:|---:|---:|---:|
| Bull, Table 2 window 1875–1974 | 29 | 24.97 | 3 | 0.1073 | 0.1381 | -115.938 |
| Bear, Table 2 window 1875–1974 | 30 | 15.73 | 4 | 0.2027 | 0.2027 | -104.707 |
| Bull, full 1835–1997 history | 46 | 25.26 | 3 | 0.1062 | 0.1367 | -186.192 |
| Bear, full 1835–1997 history | 46 | 15.26 | 4 | 0.2077 | 0.2077 | -159.750 |

The Table 2 window's q=4 candidate probabilities (0.1381/0.2027) are closer to the paper's (0.143/0.192) than the full-history candidates (0.1367/0.2077). The most plausible paper estimation window is therefore the 1875–1974 calibration sample, but the empirical MLE still selects q=3 for bull and q=4 for bear. The paper's fixed q=4/q=4 parameters remain the correct frozen OOS replication inputs; do not force the independently estimated bull q to 4. The likelihood difference between q=3 and q=4 bull is small (-115.751 vs -115.938), so report both rather than overstating a mismatch.
