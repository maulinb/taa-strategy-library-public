# Liu, Tang & Zhou (2019) — volatility timing under real-time estimation

**Paper:** Fang Liu, Xiaoxiao Tang & Guofu Zhou (2019), “Volatility-Managed Portfolio: Does It Really Work?”, *Journal of Portfolio Management* 46(1), 38–51. DOI 10.3905/jpm.2019.1.107.

**Status:** Research sandbox implementation of the paper's central real-time comparisons. Not a CRSP replication and not production registered.

## Why this is a distinct next implementation

The repository's `strategy_volmanaged.py` implements the Moreira–Muir (2017) inverse-variance rule, including a full-sample scale calibration and an uncapped paper mode. Liu et al. specifically show why that calibration is not available ex ante and compare real-time alternatives. This module implements the OOS leverage calibration and two alternative allocations reviewed in the paper; it does not alter the existing production strategy.

## Implemented rules

1. **Moreira–Muir with real-time L estimation.** Monthly excess return (f_t), prior-month annualized realized variance (hat\sigma^2_{t-1}), and (w_t=L_t/\hat\sigma^2_{t-1}). Estimate (L_t=sd(f)/sd(f/\hat\sigma^2_{lag})) from only the completed training window. Rolling 5-, 10-, or 20-year windows are represented by `window_months=60/120/240`; fixed-window estimation can be reproduced by holding the first estimate constant in a separate wrapper. The paper's limited leverage case caps weight at 2.
2. **Barroso–Santa-Clara volatility targeting.** (w_t=\sigma_{target}/\hat\sigma_{t-1}), with target annual volatility 12%, 16%, or 20%, and optional 2x cap.
3. **Kan–Zhou allocation under estimation risk.** (c_t=\hat\theta_t^2/(\hat\theta_t^2+1/T)), (\hat\theta_t^2=\hat\mu_t^2/\hat\sigma_t^2), (w_t=c_t\hat\mu_t/(A\hat\sigma_t^2)), using a 120-month rolling mean and variance and risk aversion A=3 or 5.

All signals at month t use information through month t-1 for the next holding-month return. Inputs are monthly market excess returns and annualized realized variance built from the preceding month's daily excess returns. Monthly variance is converted to monthly units in the Kan–Zhou formula.

## Important exclusions / open items

- The paper's fourth Ferson–Siegel conditional-information allocation is not implemented: the paper requires a particular conditional mean/variance estimation procedure and unconditional target calibration. Do not guess the forecast model.
- The paper's data are CRSP market excess returns, August 1926–December 2017, with daily returns used for realized variance. The repo has French daily market/RF data, not a verified CRSP vintage; French data are a proxy only.
- The implementation uses a transparent monthly realized variance estimator (sample variance of daily excess returns × 252). Confirm exact source-paper daily variance convention against the author code before claiming exact replication.
- No transaction costs, financing costs, margin liquidation, or intramonth margin calls are modeled. The paper reports extreme losses and leverage >2 in some unlimited cases; limited leverage caps the risky weight at 2.
- A monthly return below -100% makes simple wealth accounting bankrupt; do not compound through it as if a solvent portfolio survived.

## Focused tests

Tests cover the leverage calibration identity, rolling OOS window timing, prior-month variance timing, future-data invariance, volatility-target weights, Kan–Zhou estimation-risk weights, and return application. They validate the functions, not paper-level empirical results.
