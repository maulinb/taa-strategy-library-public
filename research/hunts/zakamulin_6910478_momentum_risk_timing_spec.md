# Zakamulin Paper 4 — Momentum as Volatility / Risk Timing

Source: Valeriy Zakamulin (2026), “Does Momentum Time Risk Rather Than Returns?”
- SSRN: https://ssrn.com/abstract=6910478
- DOI: https://doi.org/10.2139/ssrn.6910478
- Posted: 2 July 2026; date written 10 June 2026; 48 pages.

## Why this is a high-priority candidate

The paper challenges the usual interpretation of equity time-series momentum. In a one-asset equity-market setting, it argues that the principal role of a 12-month momentum signal may be to identify future volatility states rather than forecast future excess returns.

The abstract reports:
- little evidence that 12-month momentum predicts future excess returns;
- negative-momentum states are followed by higher realized volatility;
- positive-momentum states are followed by lower realized volatility;
- long-short momentum does not outperform buy-and-hold;
- long-only momentum improves risk-adjusted performance mainly by reducing volatility;
- direct volatility timing produces similar exposure decisions and performance;
- moving-average trend signals naturally contain volatility-predictive information.

This is a strong candidate for the library because it provides a falsifiable comparison between return timing and risk timing, and may explain why long-only trend filters can outperform full long/short exposure in equities.

## Facts established from the accessible paper record

- Market: U.S. equity market.
- Signal under study: 12-month time-series momentum.
- Main outcomes: future excess returns and future realized volatility.
- Positioning comparison: long-short versus long-only momentum.
- Risk-control comparison: momentum-based exposure reduction versus direct volatility timing.
- Mechanism: nonpositive momentum predicts higher future volatility, not necessarily negative raw expected excess returns.
- The abstract also studies the relationship between moving-average trend-following signals and volatility-predictive information.

Primary source: SSRN abstract, https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6910478

## Exact full-text extraction required before coding

1. Exact 12-month momentum definition and whether it is cumulative, average, or another transformation.
2. Exact future realized-volatility horizon and estimator (daily squared returns, realized variance, monthly variance, or other).
3. Whether expected-return and volatility regressions use overlapping horizons and how inference handles serial correlation.
4. Exact long-only exposure rule: binary 0/1, scaled exposure, volatility target, or estimated conditional-variance ratio.
5. Exact long-short rule and leverage convention.
6. Exact direct-volatility-timing model and whether it is a benchmark or a proposed strategy.
7. Moving-average signal definitions and the equivalence/overlap analysis.
8. Training / out-of-sample split, recursive estimation schedule, and initial burn-in.
9. Asset universe, data source, risk-free series, sample dates, and return frequency.
10. Transaction costs, turnover, and execution lag.
11. Author-reported tables/figures, including the reported Sharpe result (secondary index lists a 0.73 Sharpe for a 1995-01 to 2025-12 paper sample, but this must be checked against the PDF and the exact strategy/benchmark row).
12. Robustness across volatility horizons, momentum thresholds, and subperiods.

## Repository overlap and proposed experiment

Compare against:
- `strategy_volmanaged.py`
- `strategy_targetvol.py`
- `strategy_volweightedmom.py`
- `strategy_fko_voltime.py`
- `strategy_trendvoltarget.py`
- existing SPY 10/12-month momentum and moving-average timing modes.

The implementation should be an experiment matrix, not one blended strategy:
- 12-month momentum used as a return-direction signal;
- 12-month momentum used only as a volatility-state / exposure signal;
- direct realized-volatility timing;
- long-only momentum exposure;
- long-short momentum exposure;
- unscaled versus paper-specified volatility scaling.

Do not use a generic inverse-volatility target as a substitute for the paper's formula unless the full text specifies it.

## No-lookahead and test requirements

- Build momentum and realized-volatility inputs using data observable at the signal close.
- Apply weights no earlier than the next return period.
- Future-perturbation tests for signal, volatility forecast, and exposure.
- Test that the direct volatility timing variant does not inadvertently use future realized volatility.
- Test long-only / long-short exposure and leverage bounds.
- Preserve missing values and warm-up periods; do not convert unavailable forecasts into flat or zero returns without an explicit rule.
- Reconcile private accounting and framework `AlgoResult` with the single monthly execution lag.
- Report CAGR, volatility, Sharpe, max drawdown, beta, alpha, turnover, exposure, and conditional future volatility by momentum state.

## Status

The full-text sandbox implementation exists at `research/sandbox/zakamulin_momentum_risk_timing.py`, with focused tests at `tests/test_zakamulin_momentum_risk_timing.py`. It implements daily-to-monthly market excess/RV construction, 12-month momentum, the log-GARCH-X volatility forecast, annual expanding re-estimation, and the three directional benchmarks. The French-data OOS backtest completed successfully in GitHub Actions run 46185314200 (commit `c3b2359d`). The strategy-only test run on the earlier commit had two test-assertion failures (31 passed); both assertions were corrected in commit `3b28b068`. The focused rerun, GitHub Actions run 46185316271, passed all compile and unit-test steps. Keep the implementation in `research/sandbox/` until the 100% exposure-calibration assumption is signed off.

## Full-text verification (2026-11-28)

The 48-page PDF is now extracted and read. Momentum is the sum of the current and prior 11 monthly market excess returns; realized monthly volatility is the square root of summed squared daily market excess returns within the calendar month. The trading volatility model is realized log-GARCH-X: `log RV²_(t+1)=c+rho log RV²_t+alpha log z²_t+beta_M M_t+beta_r r_t`, with `z_t=(r_t-mu_hat)/RV_t`. OOS is Jan 1995-Dec 2025 after initial training Jan 1927-Dec 1994; model is re-estimated annually using an expanding window. Long-only Momentum has weight 1{M_t>0}; long-short has sign(M_t). Model-implied volatility weight is inverse forecast variance, scaled to target average exposure, clipped to [0,1.5]. Paper-reported OOS Sharpe: volatility timing 0.757; long-only Momentum 0.735; long-short Momentum 0.551; buy-and-hold 0.610. See [four-paper full-text audit](zakamulin_four_papers_fulltext_audit_20261128.md).


## First full OOS backtest (2026-11-28)

The French daily-data workflow completed OOS Jan 1995-Dec 2025. Metrics below use monthly simple excess returns for the paper-comparable mean, volatility, and Sharpe; CAGR and MaxDD are additional repository diagnostics and are not reported in the paper's Table 5.

| Variant | CAGR | Mean excess | Volatility | Sharpe | MaxDD |
|---|---:|---:|---:|---:|---:|
| Buy-and-hold | 11.21% | 9.50% | 15.55% | 0.611 | -50.14% |
| Long-short momentum | 10.23% | 8.60% | 15.59% | 0.552 | -38.79% |
| Long-only momentum | 11.22% | 9.05% | 12.31% | 0.735 | -20.06% |
| Log-GARCH-X volatility timing | 9.54% | 7.20% | 9.48% | 0.759 | -17.33% |

Paper Table 5 reports respectively: buy-and-hold 9.49% / 15.55% / 0.610; long-short momentum 8.60% / 15.59% / 0.551; long-only momentum 9.04% / 12.31% / 0.735; volatility timing 7.18% / 9.48% / 0.757. The measured replication is very close on all three paper-reported statistics. The strategy's lower CAGR but substantially smaller drawdown is a useful extra finding, not a paper-reported drawdown claim.

Replication assumptions still to disclose: the extracted paper specifies scaling to a target average exposure but the text available here does not state its numeric value; implementation uses 1.0. The paper also does not state a numeric floor for z²; implementation uses 1e-8. The OOS output is from run 46185314200, artifact 15279123363.