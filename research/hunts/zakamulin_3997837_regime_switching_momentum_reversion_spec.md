# SSRN 3997837 — A Regime-Switching Model of Stock Returns with Momentum and Mean Reversion

## Full-text audit

Javier Giner and Valeriy Zakamulin, February 4, 2023 preprint, SSRN 3997837. Full extracted PDF: `docs/literature/zakamulin/zakamulin_2023_regime_switching_momentum_mean_reversion_ssrn3997837.pdf`.

This is a **theoretical return-process model and empirical autocorrelation calibration**, not a standalone investable strategy. Do not invent a portfolio rule or report a strategy CAGR for it.

## Paper's model

The return process switches between bull and bear macro-states. The conventional two-state Markov model (MSM) has geometric state durations and only positive, decaying return autocorrelation. The paper replaces each macro-state with q sequential Markov substates. This expanded-state Markov model (ESMSM) produces negative-binomial NB(q) durations with positive duration dependence and can generate a damped oscillating return ACF.

For equal q in the bull and bear states, the 2q-by-2q transition matrix has:
- bull substate self-transition probability (1-q\alpha), advancement probability (q\alpha), with the last bull substate advancing to the first bear substate;
- bear substate self-transition probability (1-q\beta), advancement probability (q\beta), with the last bear substate advancing to the first bull substate;
- (alpha=1/E[d_A]), (eta=1/E[d_B]), so mean macro-state durations remain (1/\alpha) and (1/\beta) for every q;
- stationary bull/bear probabilities (pi_A=\beta/(\alpha+\beta)), (pi_B=\alpha/(\alpha+\beta)).

The model-implied return ACF uses the paper's Eq. (1), based on multi-period macro-state transition probabilities. The first-order autocorrelation of overlapping k-month returns uses Proposition 1, Eq. (3): the sum of all entries of the cross-covariance block U divided by the sum of all entries of the within-period covariance block R.

The paper fits NB(q) durations for integer q=1,...,6 and selects q=4 for almost all market/state combinations. It calibrates to S&P Composite and DJIA monthly capital-gain histories from January 1897 through December 2020. The market-state chronology uses Pagan–Sossounov turning points. The reported Table 1 calibration is:

| Parameter | S&P Composite | DJIA |
|---|---:|---:|
| Bull mean duration (months) | 29.03 | 27.11 |
| Bear mean duration (months) | 14.52 | 13.00 |
| Bull annual mean return | 23.00% | 23.92% |
| Bear annual mean return | −27.33% | −28.87% |
| Bull annual volatility | 15.51% | 15.95% |
| Bear annual volatility | 18.47% | 19.08% |

## Implementation and overlap decision

The ESMSM transition matrix, macro-state transition aggregation, model-implied return ACF, state-specific return moments, NB duration fitting, and Pagan–Sossounov chronology machinery already exist in the shared module `research/sandbox/zakamulin_two_state_optimal_trend.py`, initially built for SSRN 4217513. We deliberately reuse that tested engine rather than duplicate it.

New paper-specific work:
- Added `first_order_aggregated_return_autocorrelation` implementing 3997837 Proposition 1 / Eq. (3).
- Added `research/sandbox/zakamulin_3997837_model_acf.py`, applying the S&P Composite and DJIA Table 1 parameters to NB(q), q=1,...,4.
- Added focused tests for AC1(k), NB(1) monotone decay, and NB(4) short-term momentum followed by medium-term reversal.
- Added workflow `.github/workflows/zakamulin-3997837.yml` to generate model-implied ACF and AC1 tables. This workflow uses no market data and makes no empirical replication claim.

## Results interpretation and remaining scope

With the published Table 1 calibrations and q=4, the model-implied return ACF is positive at short lags and turns negative around month 10–11; the first-order autocorrelation of overlapping returns turns negative around month 11–12. Under q=1, both remain positive and decay monotonically. This reproduces the paper's central theoretical mechanism: positive duration dependence creates more regular state changes, which produce medium-term mean reversion.

The paper's empirical section uses historical S&P Composite and DJIA source series. This repository currently does not contain the full DJIA 1897–2020 history or the exact S&P Composite splice used in that paper. Therefore the new runner is a **published-parameter theoretical replication**, not a full reproduction of the empirical FAST-MCD autocorrelation curves, the 1,000-permutation null bands, or the historical Table 1/2 state-duration estimates. The source data must be acquired/validated before claiming that empirical replication.

## Validation

Workflow [46556583704](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46556583704) completed successfully: compilation, all 6 paper-specific mathematical tests, model-table generation, and artifact upload passed.

The generated model summary reports:
- S&P Composite NB(4): return ACF first turns negative at lag **11**; AC1(k) first turns negative at horizon **12**.
- DJIA NB(4): return ACF first turns negative at lag **10**; AC1(k) first turns negative at horizon **11**.
- NB(1) remains positive and monotonically decays for both markets. NB(2) and NB(3) show intermediate degrees of duration dependence and reversal.

These are model-implied curves from the paper's Table 1 parameter values and the paper's stated mean-duration calibration; they are not empirical ACF estimates from the historical S&P/DJIA observations. The full historical empirical calibration remains open because the exact DJIA and S&P Composite source panels, FAST-MCD estimates, and 1,000-permutation confidence bands have not been reproduced.

No production registry entry is appropriate because the paper does not specify an investable strategy.
