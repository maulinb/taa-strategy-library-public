# Zakamulin (2026), SSRN 5618712 — The Fragility of Optimization

Source: `docs/literature/zakamulin/zakamulin_ssrn_5618712.pdf`  
Author/date: Valeriy Zakamulin, February 19, 2026  
Review status: full 51-page PDF text reviewed on 2026-11-30.  
Implementation status: initial paper-faithful AR(12) research implementation and 12-universe backtest completed; paper Sharpe parity remains unresolved, especially for OCA.

## Duplicate check

No SSRN 5618712 implementation or spec existed in the repository before this work. The following are related but not duplicates:

- `research/sandbox/zakamulin_optimal_trend_following.py` implements SSRN 4217513's semi-Markov / negative-binomial duration model and theoretical return weights, not AR(12) OLS forecasting.
- `research/sandbox/zakamulin_regime_optimal_market.py` implements SSRN 6376479's regime-dependent conditional mean/second-moment allocation, not AR forecasts.
- `research/sandbox/zakamulin_size_premium_forecast.py` uses recursive AIC model selection for SMB forecasts, not the paper's fixed-order AR(12) single-risky-asset strategies.

## Paper's actual method

The paper models a risky asset's monthly **total returns** as a weakly stationary AR(p) process and estimates a possibly misspecified AR(n) model by OLS:

`r_t = gamma + sum_{j=1}^n phi_j r_{t-j} + eta_t`.

The empirical experiment fixes `n=12`. At each annual refit date, OLS is estimated on the expanding sample from July 1926 through the current December. The fitted coefficients are held fixed for the next 12-month OOS block, while the one-step-ahead forecast is updated each month using the latest 12 realized monthly returns.

Two long-only / risk-free active strategies are compared with buy-and-hold:

1. **Trend following (TF):** risky weight 1 when the next-month forecast exceeds the constant risk-free rate; otherwise risky weight 0. The residual weight is held in cash. It does not short the risky asset.
2. **Optimal capital allocation (OCA):** unconstrained continuous risky weight from the paper's Eq. (2.15):
   `omega_t = [mu_delta + rho * sigma_r / sigma_hat * (forecast_t - mu_hat)] / [theta * sigma_r^2 * (1-rho^2)]`.
   The residual `1-omega_t` is in cash. Negative weights and leverage above 100% are permitted; do not clip them.

The five estimated inputs to OCA are the training-sample mean excess return `mu_delta`, risky-return standard deviation `sigma_r`, correlation `rho` between realized returns and in-sample fitted forecasts, fitted-forecast standard deviation `sigma_hat`, and fitted-forecast mean `mu_hat`. The paper's empirical paragraph does not fully spell out the finite-sample estimator for these moments; this implementation uses the standard sample moments of the OLS training fit, with fitted forecasts paired to their realized returns. The paper's risk-free rate is constant in the model; for the empirical implementation, the training-window average monthly French RF is held constant as the forecast threshold / `mu_delta` reference, while the cash sleeve earns the realized monthly French RF.

Risk aversion `theta` is not specified for the reported empirical Sharpe tables. Set `theta=1` as a normalization: any positive constant `theta` scales all OCA risky weights by a positive constant and therefore does not change the OCA Sharpe ratio when there are no weight constraints. It does change leverage, CAGR and drawdown, so those path-dependent diagnostics must be labeled as `theta=1` and must not be presented as uniquely determined by the paper.

## Data and timing

- Kenneth French monthly **12 value-weighted industry portfolios** and **10 value-weighted size deciles**, plus the monthly one-month risk-free rate.
- Sample: July 1926–December 2024.
- Initial estimation window: July 1926–December 1959 (the first OOS month is January 1960).
- Refit every December using all data from July 1926 through that December; simulate the next January–December block.
- Forecasts use total risky-asset returns; RF is used for the cash sleeve and excess-return calculations.
- The strategy decision at month-end t is stored in B[t] and applied to the next month's return by the existing AlgoResult single lag. No transaction costs are reported in the paper; default is zero.
- The paper reports the arithmetic **average of individual portfolio Sharpe ratios**, not the Sharpe of one pooled cross-sectional portfolio.

The paper's empirical section introduces a synchronous multivariate stationary-bootstrap joint test across datasets. That inference procedure is a separate follow-up item; it does not alter the portfolio rules or the Table 1/2 Sharpe calculations.

## Reported empirical targets

Annualized average Sharpe ratios (July 1926–December 2024 data; OOS January 1960–December 2024):

| Universe / paper table | Buy & hold | Trend following | Optimal capital allocation |
|---|---:|---:|---:|
| 12 industries (Table 1) | 0.413 | 0.465 | 0.407 |
| 10 size deciles (Table 2) | 0.445 | 0.543 | 0.505 |

Reported one-sided joint-test p-values: industry TF vs B&H 0.098; industry OCA vs B&H 0.514; size TF vs B&H 0.056; size OCA vs B&H 0.191.

The paper's theoretical AR(10) illustration uses annualized mean 10%, volatility 20%, RF 3%, and ten equal AR coefficients of 0.03. With parameters known, B&H / TF / OCA Sharpe are 0.35 / 0.427 / 0.518. This is a theoretical calibration, not the empirical OOS table.

## Validation plan / unresolved details

1. Build the exact French 12-industry monthly panel; reuse the existing French 10-size-decile cache and FF3 RF cache. Do not substitute the daily 12-industry file or the 30-industry monthly panel.
2. Unit-test OLS lag ordering, the forecast horizon, annual expanding refits, exact TF binary long/cash rule, Eq. (2.15) OCA formula, leverage/short allowance, and one-period AlgoResult execution.
3. Reproduce Table 1 and Table 2 average individual Sharpe ratios before interpreting CAGR / MaxDD.
4. If Sharpe discrepancies remain, test only source-grounded estimator conventions (RF constant, sample moments, in-sample fitted forecast correlation) and document each sensitivity; do not tune to the table.
5. Implement the paper's synchronous stationary-bootstrap joint test only after strategy returns and table parity are established.

No production promotion until the source-to-code review, exact data vintage, no-look-ahead tests, and table comparisons are complete.


## First 12-universe validation — 2026-11-30

Main-branch workflow [46555918344](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46555918344) completed: compilation, focused AR/causality tests, monthly French panel build/reuse, 22-portfolio OOS simulation, and result artifact upload.

| Universe | Strategy | Mean Sharpe (ours) | Paper mean Sharpe | Difference |
|---|---|---:|---:|---:|
| 12 industries | B&H | 0.4063 | 0.413 | −0.0067 |
| 12 industries | TF | 0.4260 | 0.465 | −0.0390 |
| 12 industries | OCA | 0.2485 | 0.407 | −0.1585 |
| 10 size portfolios | B&H | 0.4396 | 0.445 | −0.0054 |
| 10 size portfolios | TF | 0.4841 | 0.543 | −0.0589 |
| 10 size portfolios | OCA | 0.3254 | 0.505 | −0.1796 |

Buy-and-hold parity is close, which is evidence that the monthly French data, OOS window, and broad Sharpe calculation are aligned. TF is below the paper's mean by 0.04–0.06. OCA is materially below the paper's mean and has extreme unconstrained weights: average risky weight about 1.93 across industries and 1.66 across size portfolios, with individual weights extending below −17 and above +20. At theta=1, no industry OCA stream and only 3/10 size OCA streams remain solvent under compounding. These results are not acceptable as final paper parity.

The AlgoResult engine clips portfolio returns at zero after a period return falls below −100%, so it cannot represent the raw unconstrained OCA wealth path exactly. The implementation therefore separately calculates raw OCA strategy returns from the unmodified decision weights and price relatives for Sharpe diagnostics. The base engine remains the required execution/alignment path, but its clipped wealth statistics must not be mistaken for the paper's unconstrained OCA path.

### First estimator sensitivity results

The labeled sensitivity workflow [46557472703](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46557472703) passed after adding two non-default variants:

- Using the current known month-end RF as the TF signal threshold raises mean Sharpe from **0.4260 to 0.4464** for industries and **0.4841 to 0.5142** for size portfolios. This moves closer to, but does not reach, paper means **0.465** and **0.543**. It is a sensitivity, not a replacement for the paper's constant-RF model assumption.
- Estimating sigma_r from excess rather than total returns leaves OCA mean Sharpe essentially unchanged: **0.2485 → 0.2484** for industries and **0.3254 → 0.3252** for size portfolios. This is not the source of the OCA gap.

The workflow now writes a separate estimator-sensitivity CSV; the paper-baseline result table is unchanged. The remaining OCA discrepancy likely requires an explicit audit of how the paper estimates forecast/return correlation and forecast moments, not another simple volatility convention.

### Required next audit

The paper does not fully specify how the five OCA moments are estimated in the expanding training window, and its empirical text does not state whether the TF threshold is the current monthly RF or a training-window constant. Do not tune parameters to the reported table. Test and label only defensible alternatives:
1. in-sample fitted AR forecasts versus strictly one-step-ahead cross-fitted training forecasts for estimating rho, mean forecast, and forecast standard deviation;
2. current known month-end RF versus the expanding-window mean RF for the TF decision threshold;
3. standard deviation of total returns versus excess returns for sigma_r, noting that they coincide only under constant RF;
4. an explicit raw-return path audit for OCA that distinguishes mathematical returns from the wealth clipping in AlgoResult.

Keep the exact paper rule as the default candidate until source evidence justifies a change. Add the paper's synchronous stationary-bootstrap joint test only after individual-asset Sharpe parity is substantially closer. No production promotion.


### Second estimator audit — expanding-OOS forecast moments

A non-default expanding_oos_annual estimator has now been added as a labeled sensitivity. It estimates the forecast-return correlation and forecast mean/standard deviation from historical pseudo-out-of-sample forecasts: the first 60 months form the initial estimation window, coefficients are refit annually on an expanding history, and each 12-month forecast block uses only the coefficients available at its start. Realized returns inside a block enter only as lagged observations for subsequent forecasts. The full-sample mean excess return and risky-return volatility remain unchanged, so this isolates the three forecast-moment inputs rather than changing the OCA rule.

The paper-baseline remains in_sample; this sensitivity is not substituted into the headline replication absent source support. It is included in the separate estimator-sensitivity CSV and is subject to explicit causality/unit tests. Once CI completes, record the 22-portfolio results here and decide whether the discrepancy is estimator-driven or remains unresolved. Do not optimize the estimator to force paper Sharpe parity.


### Sharpe denominator audit — 2026-12-01

A review of the metric implementation found that the earlier reported Sharpe used mean excess return divided by the standard deviation of total portfolio returns. The conventional Sharpe denominator is the standard deviation of excess returns. This distinction is especially relevant to OCA because its leveraged risky/cash weights make the risk-free contribution time-varying. The metric has been corrected; the previous tables remain historical diagnostics and must not be compared as final paper parity. The new report will expose both conventional excess-volatility Sharpe and the former total-volatility-denominator diagnostic.

The expanding-OOS moment sensitivity from run 46560630629 improved mean OCA Sharpe from 0.2485 to 0.3598 for industries and 0.3254 to 0.4075 for size deciles under the old denominator. These are diagnostic only pending the corrected Sharpe rerun. All 22 expanding-OOS OCA paths were solvent at theta=1 in that run.


### Corrected Sharpe rerun and disposition — 2026-12-01

The conventional excess-return Sharpe denominator correction was validated by the dedicated main-branch workflow [46561083084](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46561083084), which completed successfully. It compiled the implementation, passed the focused AR math/causality tests, rebuilt both French panels, ran all 22 portfolios, and uploaded the three result CSVs.

Corrected paper-baseline summary from artifact `zakamulin-5618712-ar-active-results`:

| Universe | Strategy | Mean Sharpe | Paper | Difference | Solvent paths at theta=1 |
|---|---|---:|---:|---:|---:|
| 12 industries | B&H | 0.4056 | 0.413 | −0.0074 | 12/12 |
| 12 industries | TF | 0.4259 | 0.465 | −0.0391 | 12/12 |
| 12 industries | OCA | 0.2486 | 0.407 | −0.1584 | 0/12 |
| 10 size deciles | B&H | 0.4384 | 0.445 | −0.0066 | 10/10 |
| 10 size deciles | TF | 0.4830 | 0.543 | −0.0600 | 10/10 |
| 10 size deciles | OCA | 0.3254 | 0.505 | −0.1796 | 3/10 |

The corrected Sharpe denominator changes the baseline averages only slightly and does not explain the OCA discrepancy. Buy-and-hold remains close to the published averages; TF remains modestly below them. Baseline OCA is not acceptable as a replication: it has a large Sharpe shortfall and fails to maintain positive wealth in most portfolios under the documented theta=1 path diagnostic.

The separate expanding-OOS forecast-moment sensitivity (not the paper baseline) is:

| Universe | Mean Sharpe | Solvent paths | Mean max drawdown |
|---|---:|---:|---:|
| 12 industries | 0.3592 | 12/12 | −85.6% |
| 10 size deciles | 0.4067 | 10/10 | −79.9% |

All 22 expanding-OOS sensitivity streams match the raw strategy-return reconstruction and remain solvent at theta=1. This is a useful stability diagnostic, but the deep drawdowns and remaining Sharpe gaps mean it is not a paper-parity result and must not replace the baseline without textual/source evidence.

#### Final research disposition

- **Implementation:** present in `research/sandbox/zakamulin_autoregressive_active.py`; paper rule, annual expanding AR(12) refits, no-look-ahead timing, standard `Algo.run()` execution, zero default transaction costs, and labeled estimator sensitivities are implemented.
- **Focused validation:** passed in workflow 46561083084, including the dedicated AR causality/math tests and 22-portfolio execution.
- **Replication:** **not signed off**. B&H is close; TF and especially OCA remain below paper targets. OCA baseline solvency is poor.
- **Promotion:** do not move this to the production strategy registry or present it as a validated paper replication. Keep it in research/sandbox.
- **Remaining research question:** determine from the original paper's definitions, equations, and any supplementary materials whether OCA forecast moments are estimated from a different forecast/return pairing or training window, and whether the published Sharpe is based on the same monthly excess-return convention. Any new estimator must be separately labeled, causal, and justified by source evidence. Do not tune weights to the published Sharpe.
- **Inference:** the paper's synchronous stationary-bootstrap joint test remains unimplemented and should follow, not precede, resolution of individual-portfolio return/Sharpe conventions.

The dedicated replication workflow passed; this does not imply the repository-wide CI is green. The latest repository CI run on main (46561617125) has separate failures in the Holy Grail gold-chain test and two monthly-input-contract assertion messages for the other Zakamulin strategies. Those failures are outside this AR(12) implementation and are not represented as passing here.


### Excess-return correlation sensitivity — 2026-12-01

The next focused run, [46564825313](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46564825313), completed successfully on main. It passed compilation, all focused AR math/causality tests, French monthly panel construction, the 22-portfolio baseline replication, and artifact upload.

A separately labeled `OCA_excess_target` sensitivity estimates the forecast/realized-return correlation against realized excess returns rather than total returns. This convention is mathematically equivalent under a constant risk-free rate; the empirical French RF series varies over time, so the alternative is a defensible diagnostic but not established as the paper's intended convention.

It does not improve the replication:

| Estimator sensitivity | 12 industries: mean Sharpe | Solvent | 10 size deciles: mean Sharpe | Solvent |
|---|---:|---:|---:|---:|
| OCA using excess-return sigma | 0.2484 | 0/12 | 0.3251 | 3/10 |
| OCA expanding-OOS forecast moments | 0.3592 | 12/12 | 0.4067 | 10/10 |
| OCA excess-return correlation target | 0.2486 | 0/12 | 0.3250 | 3/10 |

The excess-target variant is numerically indistinguishable from the prior total-target baseline. The expanding-OOS moments sensitivity remains more solvent but has mean max drawdowns of approximately -85.6% for industries and -79.9% for size deciles, so it is not an acceptable production candidate or a signed-off paper replication.

The result CSVs are retained in workflow artifact `zakamulin-5618712-ar-active-results`. A regression test now independently verifies the excess-target correlation calculation in the expanding-OOS estimator as well as the in-sample estimator.

#### Next OCA investigation

Do not continue changing only the RF treatment: its impact on OCA is negligible. The next audit should trace the paper's exact definitions and empirical implementation of `mu_delta`, `sigma_r`, `rho`, `mu_hat`, and `sigma_hat`, with particular attention to whether the reported OCA forecast moments are estimated from fitted AR values, forecast errors, or a different forecast/return pairing. Also audit whether the reported OCA Sharpe uses the same excess-return convention as the paper's tables. Preserve the original Eq. (2.15) baseline, keep all alternatives explicitly labeled, and do not impose a leverage cap or tune parameters to force the published Sharpe.


### OCA formula audit checkpoint — 2026-12-01

The follow-up main-branch focused run [46565525129](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46565525129) completed successfully after adding a regression test for the excess-target correlation in the expanding-OOS moment estimator. The baseline and sensitivity performance results are unchanged from the preceding successful replication run; the added test validates the alternate estimator's causal forecast/target pairing.

A further exact-equation regression test has now been committed to assert that `optimal_capital_weight` numerically implements Eq. (2.15), including the conditional-mean adjustment, conditional-variance term, and theta scaling. Commit: `db053d68258248853a63d63b57efdd80c2152b5b`. Its focused workflow validation is pending.

The source-to-code review confirms the implementation's OCA algebra is directly coded as:
`[mu_delta + rho * sigma_r / sigma_hat * (forecast - mu_hat)] / [theta * sigma_r^2 * (1-rho^2)]`.
The large discrepancy is therefore not explained by a simple transcription error in the equation. The next investigation should focus on the empirical estimation/timing convention for the forecast moments and the exact portfolio excess-return construction used in the paper's Tables 1–2. In particular, test whether the paper's empirical OCA moments use the annual refit's in-sample fitted values or a historical sequence of forecasts generated at each annual refit, and verify how the empirical risk-free series enters both the cash sleeve and Sharpe calculation. Keep each candidate separately labeled; do not replace the baseline until the paper's text or a replicated table supports it.
