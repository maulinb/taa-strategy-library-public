# Liu, Zhou & Zhu — Genetic Programming Sharpe Strategy (research sandbox)

## Primary sources and version control

- Paper: Yang Liu, Guofu Zhou, and Yingzi Zhu, *Maximizing the Sharpe Ratio: A Genetic Programming Approach*, SSRN 3726609. SSRN lists the latest revision as 12 July 2026: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3726609
- An earlier full text with its online appendix is publicly readable at the 2020 China Finance Review International Conference site: https://www.acem.sjtu.edu.cn/sffs/2020/pdf/paper3.pdf
- Guofu Zhou's working-paper page lists a February 2025 version and an online-appendix link, but that appendix URL currently returns 404: https://guofuzhou.github.io/zworkingpapers.html
- The current SSRN delivery PDF is indexed as an 84-page paper, but automated PDF retrieval returned 403 in this run. The 2020 source is useful for the original spread-GP design; it is not proof that every detail of the July 2026 revision is unchanged.

## Spread-GP rule recovered from the accessible primary text

1. At each month, map the prior-month cross-sectional characteristic vector to an expected-return score:
   `ER_G(i,t) = G(X(i,t-1))`.
2. Rank stocks by the score and form a value-weighted top-decile minus bottom-decile spread. Fitness is the annualized Sharpe ratio of the monthly spread, not MSE.
3. Main characteristic set: size; one-month reversal `R(-1)`; momentum `R(-12,-2)`; long-term reversal `R(-60,-13)`; and 11 price/MA signals with 3, 5, 10, 20, 50, 100, 200, 400, 600, 800, and 1000 trading-day horizons. The paper standardizes each characteristic cross-sectionally each month.
4. The function set named in the paper is ADD, MINUS, NEGATIVE, MULTIPLY, DIVIDE, SIN, COS, ABS, and boolean-type CMP. Maximum tree depth is 30.
5. Run GP independently five times. Across the resulting models, average the top M=5 models ranked by training-sample Sharpe.
6. Validate the nine `<Pop, Gen>` combinations from Pop={100,200,400} and Gen={10,20,40}. The accessible 2020 paper reports `<200,40>` as the best validation choice (validation Sharpe 2.66).
7. Original sample split: training 1945:01–1980:12; validation 1981:01–1990:12; OOS 1991:01–2019:12.

## Implementation status

The sandbox module `research/sandbox/sandbox_strategy_liu_zhou_zhu_gp_sharpe.py` now implements the spread objective, monthly cross-sectional normalization, value-weighted decile spread, five-run/top-five ensemble, two-child subtree crossover, parent-plus-offspring survivor selection, a 30-level function-tree limit, the paper's 3x3 Pop/Gen grid, chronological validation checks, and score-only prediction that does not require realized next-month returns or market caps.

The paper names CMP as a boolean primitive but the accessible source does not define its exact encoding. The implementation uses `1[a>b]` as a transparent reconstruction convention. Other unresolved reconstruction choices are tournament parent selection, mutation probability 0.25, initial tree depth capped at 4, uniform constants on [-2,2], protected division, and top-Pop truncation for survivors. These are not claimed to be author-code settings.

The tests cover expression evaluation, CMP convention, tree-depth accounting, two-child crossover, decile spreads, deterministic fit/predict, prediction without realized returns, the nine hyperparameter combinations, chronological validation, duplicate asset-month rejection, and invalid configurations. Focused CI is configured in `.github/workflows/test-zhou-gp-sharpe.yml`; this run has not yet retrieved a completed workflow result.

## Data and replication gates

- The main paper universe is all domestic CRSP common stocks on NYSE, AMEX, and Nasdaq (share codes 10/11), excluding non-common securities and stocks priced below $5.
- A point-in-time monthly/daily CRSP panel is still required for 1945–2019, including market equity, monthly total returns, daily prices for the 11 moving-average signals, and correct security-history/delisting treatment.
- The builder for those 15 features and the CRSP security filters is not yet implemented. The current class accepts an already prepared panel and explicitly requires lagged features with next-month returns.
- No strategy CAGR, Sharpe, or MaxDD is claimed from repository code. The accessible 2020 paper reports OOS average spread return 1.71% per month, monthly volatility 4.47%, and annualized Sharpe 1.32 for 1991–2019; these are paper results, not reproduced results.
- The July 2026 SSRN abstract additionally describes GP optimization over all underlying stocks as an SDF/portfolio-optimization problem and reports a 75% higher Sharpe ratio. That is a distinct objective and remains unimplemented pending the full current equations and appendix.

## Next steps

1. Retrieve and audit the full July 2026 manuscript and current online appendix; resolve CMP semantics, initialization, parent/survivor selection probabilities, mutation/crossover details, and the all-stock SDF objective.
2. Build a point-in-time CRSP panel with the 15 paper characteristics and exact formation/holding-month alignment; fail explicitly when required source fields or history are missing.
3. Run all nine Pop/Gen configurations on 1945–1980 training and 1981–1990 validation; freeze the validation choice, then evaluate 1991–2019 OOS and compare Table 1 and the post-2003 subperiod.
4. Keep the spread-GP and all-stock SDF objectives separate; do not report paper metrics as local results.
5. After the CRSP data gate is resolved, complete this paper before promoting the implementation or moving to the next Zhou/Zakamulin paper.


## Point-in-time ingestion gate (added 2026-11-29)

The sandbox now exposes `validate_point_in_time_panel` for raw-panel ingestion.
Require one row per formation date/security plus explicit
`feature_asof_date` and `return_period_end` timestamps. The gate rejects
feature snapshots dated after formation, return labels ending on/before
formation, invalid timestamps, and duplicate security/formation rows. This
does not manufacture point-in-time correctness: upstream vendor fields still
need to reflect their actual publication/availability dates, and the builder
must document delisting returns, share codes, exchange filters, and market
equity conventions. The existing `fit` API continues to accept only already
lagged characteristics and forward next-month labels.

