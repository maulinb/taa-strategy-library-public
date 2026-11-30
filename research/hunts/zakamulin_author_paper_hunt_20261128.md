# Valeriy Zakamulin — New Strategy Research Queue
Date: 2026-11-28
Author page: https://papers.ssrn.com/sol3/cf_dev/AbsByAuth.cfm?per_id=356177

## Scope and screening rules

This is the correct Valeriy Zakamulin SSRN author page (60 scholarly papers). The user's previous author link with per_id=16976 was a different author. This hunt uses only Zakamulin-authored or coauthored papers on the linked page.

Repository conventions: follow docs/AGENT_PROCEDURES.md; build new candidates under research/sandbox/ first; paper-faithful timing/no look-ahead; direct-run main() with hard-coded defaults, no CLI prompts; do not edit algo.py or result.py; do not register or promote until reviewed. Check paper_algorithm_map.csv and existing strategy code before coding.

## Ranked candidates for new work

| Priority | Paper | SSRN / source | Initial disposition |
|---|---|---|---|
| 1 | Industry Rotation Using Market-State Similarity (2026), Zakamulin | https://ssrn.com/abstract= | **Top candidate;** sector/industry rotation based on similarity of current market state to historical states. Need exact abstract ID and paper equations from author page/PDF before coding. |
| 2 | Rethinking Trend Following: Optimal Regime-Dependent Allocation (2026), Zakamulin | https://ssrn.com/abstract=6376479 | **High priority;** derive regime-specific exposure by Sharpe-ratio maximization; paper says it nests standard trend following. Audit against sandbox optregime and existing regime/TAA strategies first. |
| 3 | Does Momentum Time Risk Rather Than Returns? (2026), Zakamulin | https://ssrn.com/abstract=6910478 | **High priority;** compares momentum-based volatility-state timing with direct volatility timing; test long-only SPY exposure and avoid assuming momentum predicts returns. Audit volmanaged, targetvol, riskmanagedmom, volscale, condvol, fko_voltime, etc. |
| 4 | Beyond Current News: A Momentum-Augmented Model of Future Volatility (2026), Zakamulin | https://ssrn.com/abstract=7116239 | **High priority research model;** add linear/quadratic 12-month momentum terms to realized-volatility forecasting; recursive out-of-sample forecasting. May be useful as a volatility forecast overlay rather than standalone allocation. |
| 5 | Optimal Trend-Following With Transaction Costs (2023), Zakamulin & Giner | https://ssrn.com/abstract=4282126 | **High priority;** derive optimal MA/crossover rule under explicit transaction costs. Audit opttrend, trendvoltarget, MA and trend strategies; implement only genuinely distinct optimal rule. |
| 6 | Optimal Trend Following Rules in Two-State Regime-Switching Models (2023 revision), Zakamulin & Giner | Search title on SSRN author page | **High priority;** two-state regime model; may overlap regime models / optregime. |
| 7 | Optimal Trend-Following in a Markov Switching Model (2022), Zakamulin & Giner | https://ssrn.com/abstract=4092437 | **Potentially overlaps #6**; compare versions and don't implement twice. |
| 8 | Market Timing with a Robust Moving Average (2015), Zakamulin | https://ssrn.com/abstract=2612307 | **Implemented in sandbox on main** as fixed convex EMA(ΔP), lambda=0.87, windows 4–18; Shiller public-data proxy, tests added, no empirical validation yet. |
| 9 | Market Timing with Moving Averages: Anatomy and Performance of Trading Rules (2015/2016), Zakamulin | Search title on SSRN author page | **Research/benchmark source**; broad family of rules; likely overlaps current MA strategies, useful for missing variants and robustness tests. |
| 10 | Time Series Momentum in the US Stock Market: Empirical Evidence and Theoretical Analysis (2020/2022), Zakamulin & Giner | Search title on SSRN author page | **Research/benchmark**; check for new TSMOM variants, regime dependence, statistical power. |
| 11 | Not All Bull and Bear Markets Are Alike: Insights From a Five-State Hidden Semi-Markov Model (2020/2023), Zakamulin | https://ssrn.com/abstract=3678004 | **Implemented as a causal research adaptation on main.** Five-state Gaussian explicit-duration HSMM, Poisson dwell times, annual expanding refits, forward filtering, long-only bull/crash exposure variants. Paper itself gives no exact portfolio weights; hard-EM estimator is a labeled reconstruction. Tests added, not run yet. |
| 12 | A Regime-Switching Model of Stock Returns with Momentum and Mean Reversion (2021/2023), Giner & Zakamulin | Search title on SSRN author page | **Potentially novel**; regime-conditioned momentum/mean-reversion allocation. |
| 13 | Dynamic Asset Allocation Strategies Based on Unexpected Volatility (2014), Zakamulin | https://doi.org/10.3905/jai.2014.16.4.037 | **Potentially implementable**; volatility surprise as allocation signal. |
| 14 | Volatility Weighting Over Time in the Presence of Transaction Costs (2019), Zakamulin | https://jwm.pm-research.com/content/21/4/33 | **Potentially implementable**; volatility targeting with explicit turnover/cost trade-off. |
| 15 | Optimal Dynamic Portfolio Risk Management (2016), Zakamulin | https://doi.org/10.3905/jpm.2016.43.1.085 | **Potentially implementable**; dynamic risk management across time/assets. |
| 16 | Mean-Variance Strikes Back: Reassessing the Superiority of 1/N Diversification (2025; revised 2026), Zakamulin | Search title on SSRN author page | **Portfolio optimizer research**; likely relevant to robust TAA but needs full equations and data. |
| 17 | The Fragility of Optimization: How Estimation Risk Undermines Active Investing with Autoregressive Forecasts (2025/2026), Zakamulin | Search title on SSRN author page | **Optimizer robustness**; may inform shrinkage/forecast-confidence allocation, not necessarily standalone strategy. |
| 18 | Entropy-Regularized Portfolio Selection via Softmax Sharpe Allocation (2025), Zakamulin | Search title on SSRN author page | **Potential new allocator**; softmax Sharpe weighting with entropy regularization. Audit existing optimizers before coding. |
| 19 | Reassessing the Predictive Power of P/E Ratios and the Bond-Stock Yield Differential for Market Crashes (2026), Zakamulin | Search title on SSRN author page | **Crash warning model**; test whether it adds incremental information to existing EWS dashboard. |
| 20 | Superiority of Optimized Portfolios to Naive Diversification: Fact or Fiction? (2016), Zakamulin | Search title on SSRN author page | **Benchmark/validation**; likely overlaps portfolio optimization tests. |

## Existing repository overlap found on main (must inspect before any implementation)

- `strategy_trendfactor.py`: Han, Zhou & Zhu trend factor; not the same as Zakamulin's MA/TSMOM work.
- `strategy_opttrend.py`, `strategy_trendvoltarget.py`, `strategy_targetvol.py`, `strategy_volmanaged.py`, `strategy_volmanaged_multifactor.py`, `strategy_volweightedmom.py`, `strategy_riskmanagedmom.py`, `strategy_condvol.py`, `strategy_fko_voltime.py`, `strategy_rangevoltiming.py`: likely overlap with volatility/trend candidates.
- `strategy_regimes.py`, `strategy_regimeswitch.py`, `strategy_regimev2.py`, `strategy_kmeansregime.py`, `strategy_corrregime.py`, `strategy_macroregime_taa.py`, `strategy_brodt_regime.py`, `strategy_opttrend.py`; plus sandbox `sandbox_strategy_optregime.py`, `sandbox_strategy_smatrendfilter.py`, `sandbox_strategy_mavol.py`, `sandbox_strategy_trendcraft.py`, `sandbox_strategy_stackedtrend.py`, `sandbox_strategy_svlgtrend.py`, `sandbox_strategy_industrytrend.py`.
- `strategy_industrytrend.py` and `strategy_industry_trends.py` exist; the Market-State Similarity paper must be compared carefully to these, but a similarity-based state-selection algorithm may be genuinely distinct.
- `strategy_maxsharpe.py` exists but is a 12m/36m tangency blend, not the same as regime-dependent trend exposure or softmax Sharpe allocation.

## Suggested first implementation sequence

1. **Industry Rotation Using Market-State Similarity** — retrieve current PDF, verify exact title/SSRN ID, feature vector, similarity metric, historical analog selection, portfolio formation, rebalance, and cost assumptions. Compare with existing industrytrend implementations. If distinct, implement in `research/sandbox/sandbox_strategy_zak_state_similarity.py`.
2. **Does Momentum Time Risk Rather Than Returns?** — paper appears to give a clear, testable long-only market exposure rule and direct volatility-timing comparator. Extract exact recursive forecast/estimation equations, horizons, thresholds, and costs. Candidate file `research/sandbox/sandbox_strategy_zak_momentum_risk_timing.py`.
3. **Optimal Regime-Dependent Allocation** — extract exact regime classification, conditional mean/volatility estimation, exposure equation, and walk-forward protocol. Compare with `sandbox_strategy_optregime.py` before writing anything.
4. **Optimal Trend-Following With Transaction Costs** — extract closed-form/numerical optimization and trading cost treatment. Compare to `strategy_opttrend.py`.

## Important access / attribution notes

The author page itself lists 60 papers and identifies Valeriy Zakamulin, University of Agder. SSRN's author page is readable in search indexing but direct page fetch can return HTTP 403. Individual paper landing/PDF records are available for several papers. A title-only candidate is not sufficient to code: obtain and inspect the full current PDF first, record its exact version/date, page/equation references, and accessible data requirements.

## Status

Research queue is maintained directly on `main` per user instruction; no research branches are to be created. SSRN 2612307 and SSRN 3678004 are the first additional distinct strategies implemented from this queue. Other entries remain candidates until the full text and repository overlap are audited.


### Additional candidate: Zakamulin (2023) lag-5 monthly predictability

The paper is “A New Predictability Pattern in the US Stock Market Returns,” *The Journal of Portfolio Management* 49(3), 169–183, DOI 10.3905/jpm.2022.1.437. The public abstract states that monthly market returns are predicted by market returns five months earlier and that the predictive effect varies by calendar month. The repository now contains an explicitly labeled paper-inspired SPY/BIL long-only adaptation with pooled and calendar-month expanding OLS forecasts, tests, and a full limitation/spec note. The exact journal article trading rule was not accessible, so do not call it a replication or promote it. Files: `research/sandbox/zakamulin_lag5_predictability.py`, `tests/test_zakamulin_lag5_predictability.py`, `research/hunts/zakamulin_lag5_predictability_spec.md`.


## New 2026 paper added after the original 45-paper inventory

46. **Calendar Anomalies: Real Patterns or Data-Mining Artifacts?** — SSRN 6125726; *North American Journal of Economics and Finance* 85 (2026), 102653; DOI `10.1016/j.najef.2026.102653`. A labeled within-family stationary-bootstrap max-|t| reconstruction has been added at `research/sandbox/zakamulin_calendar_anomaly_bootstrap.py`, with spec `research/hunts/zakamulin_6125726_calendar_anomalies_spec.md` and tests `tests/test_zakamulin_calendar_anomaly_bootstrap.py`. Exact author data are available on request and the paper's full rule grid/bootstrap settings are not confirmed from the accessible abstract, so this is not yet a paper-faithful replication or promotable trading strategy. Next: run the U.S. French daily market proxy and assess pre-/post-1990 qualitative results; international Sell-in-May remains outstanding.
