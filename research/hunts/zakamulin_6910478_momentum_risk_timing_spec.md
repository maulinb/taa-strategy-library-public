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

**Specification only; no code started.** The accessible abstract establishes a clear and testable risk-timing hypothesis, but the exact forecast horizon, realized-volatility estimator, exposure mapping, and recursive estimation rules require full-text extraction. Keep any implementation in `research/sandbox/` until those details are verified.
