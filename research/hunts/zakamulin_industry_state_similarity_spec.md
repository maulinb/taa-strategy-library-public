# Zakamulin Paper 1 — Industry Rotation Using Market-State Similarity

Source: Valeriy Zakamulin (2026), “Industry Rotation Using Market-State Similarity”
- SSRN: https://ssrn.com/abstract=6792618
- Current SSRN revision: 26 Aug 2026, 34 pages
- Author page: https://papers.ssrn.com/sol3/cf_dev/AbsByAuth.cfm?per_id=356177

## Why this is the first candidate

It is not a conventional sector momentum or fixed-regime strategy. It uses historical analogues of the current market state to estimate which industries tend to do well or poorly after similar states. The paper abstract says the market state contains current market excess return, 12-month market momentum, and change in momentum. The secondary technical review describes the strategy's state matching as standardized market excess return; that apparent distinction must be reconciled against the full paper before coding.

The paper reports out-of-sample improvements in risk-adjusted returns versus passive industry investment and conventional timing/volatility-managed/momentum benchmarks, with lower volatility and smaller drawdowns. Treat these as author-reported claims, not reproduced results.

## Recovered implementation details (provisional; secondary review, not a substitute for the paper)

CXO Advisory's June 29, 2026 review reports:
- Data: monthly Kenneth French U.S. market/industry portfolio returns and risk-free rate.
- Sample: July 1926–December 2025.
- 30-industry base classification; robustness classifications with 10, 12, 17, 38, and 48 industries.
- Standardize market excess return with a rolling 120-month window.
- Find the 20% most similar historical market states within a 480-month rolling history, excluding the latest 36 months.
- Estimate each industry's subsequent return after those similar market states.
- Each month, long industries with positive estimated expected returns and short industries with negative estimated expected returns.
- Robustness to alternative industry classifications and similarity parameters is reported.

Secondary source: https://www.cxoadvisory.com/equity-premium/picking-industries-according-to-market-state/

A separate abstract-level description from SSRN says the market-state vector includes:
1. Current market excess return.
2. 12-month market momentum.
3. Change in momentum.

**Do not assume the 1D summary above is the complete 3D model.** Read the current 34-page PDF and determine whether the three-variable vector applies to the main strategy, a separate analysis, or an alternative specification. Also establish exact standardization, distance metric, neighbor selection, forward return horizon, industry weighting, and execution lag.

## Existing repository overlap

Main branch already has:
- `strategy_industrytrend.py`
- `strategy_industry_trends.py`

Sandbox also has:
- `research/sandbox/sandbox_strategy_industrytrend.py`

These must be read and compared. The candidate is only novel if it uses the paper's historical market-state analogue method, rather than merely reusing existing industry momentum/trend ranks.

## Data feasibility

The paper uses Kenneth French monthly industry portfolios and market/risk-free series, not ETF histories. Repository data audit found daily French 48-industry value-weighted returns and the French daily factor download. The builder now also persists daily `Mkt-RF` as `french_mkt_rf_daily.parquet`; the prototype compounds that factor directly to monthly excess returns. This removes the earlier equal-weighted-industry market proxy. The factor cache is sourced from the Ken French daily Fama-French Factors file; preserve the CRSP vintage caveat when comparing to the paper.

## Proposed sandbox module (not created until full paper read)

`research/sandbox/sandbox_strategy_zak_state_similarity.py` (prototype started; not paper replication)

Expected requirements:
- Implement exact monthly signal timing; use only information available at formation.
- Respect the 36-month exclusion gap from the recent history if confirmed by the paper.
- Recompute rolling standardization using past data only.
- Keep 1D and 3D state variants separate if both are actually in the paper.
- Make the number of analogues / quantile and history length explicit registry modes only when paper-supported.
- Long and short legs separately reported; include long-only variant only as a labeled adaptation.
- Include transaction costs and turnover; match paper's baseline cost assumptions first.
- Compare to equal-weight industry, market, 12-1 industry momentum, and existing library industry strategies.
- Walk-forward and no-lookahead tests, including future-data perturbation tests.
- Direct `main()`, hard-coded defaults, no CLI prompts.
- Remain in `research/sandbox/`; do not add to production registry until reviewed.

## Exact information still required from full text

1. Reconcile 3-variable market state from abstract with 1-variable standardized return described in secondary review.
2. Formula for momentum and change-in-momentum.
3. Distance function / variable scaling / weighting.
4. Similarity cutoff and historical sample construction (including overlap control).
5. Forward industry return horizon and any overlapping observation treatment.
6. Portfolio weight formula (equal-weight? signal strength? gross/net exposure?).
7. Execution lag, turnover, shorting assumptions, and transaction-cost levels.
8. Exact reported table/figure benchmarks and out-of-sample split.

## Status

Full text reviewed and a paper-faithful 30-industry baseline implementation is in `research/sandbox/zakamulin_indrot_fulltext.py`. A 48-industry robustness run and a separately labeled long-only extension are also included. The production reconstruction remains untouched; this sandbox is not promoted to the runner registry.

### Validation (2026-11-28)

- Focused Zakamulin test workflow: **26 passed**.
- French-data backtest workflow: succeeded; regenerated the 30-industry monthly, 48-industry monthly, daily industry, daily RF/Mkt-RF, and monthly FF3 caches and uploaded them with the report as a 90-day artifact.
- Evaluation period: 1990-01-31 through 2025-12-31; paper baseline is gross of transaction costs.
- 30-industry signed long-short baseline: CAGR **12.82%**, annualized mean excess **9.99%**, volatility **12.16%**, excess Sharpe **0.82**, max drawdown **-23.75%**.
- Paper-reported 30-industry baseline: mean excess **9.85%**, volatility **12.17%**, Sharpe **0.81**, max drawdown **-20.92%**.
- 30-industry passive equal-weight benchmark: mean excess **8.87%**, volatility **15.88%**, Sharpe **0.56**, max drawdown **-52.96%**; paper reports 8.87%, 15.90%, 0.56, and -52.96%, respectively.
- 48-industry robustness long-short: CAGR **5.45%**, mean excess **2.95%**, volatility **8.16%**, excess Sharpe **0.36**, max drawdown **-18.71%**.
- Long-only 30-industry extension: CAGR **12.19%**, mean excess **9.79%**, volatility **15.09%**, excess Sharpe **0.65**, max drawdown **-46.58%**. This is not the paper's baseline.

The 30-industry mean, volatility, and Sharpe closely reproduce the paper; the max-drawdown estimate is 2.83 percentage points deeper and needs a convention/data-vintage audit. The 48-industry result is materially weaker and must not be presented as the paper's baseline.

## Full-text correction (2026-11-28)

The actual 34-page PDF has now been extracted and read. It confirms the three-variable state: current Mkt-RF, arithmetic mean of current plus prior 11 monthly Mkt-RF returns, and change in that 12-month mean `(Mkt-RF_t - Mkt-RF_{t-12})/12`. Each variable is independently standardized over 120 months and winsorized to ±3. Similarity is 3D Euclidean distance. Candidate indices are exactly `I_t={t-L+1,...,t-B-1}` with L=480 and B=36; select `ceil(0.20*|I_t|)` nearest. Forecasts are means of subsequent industry **excess** returns. The paper's signal is +1 for strictly positive forecast and -1 otherwise; each of N industries gets signed weight `1/N`, so this is not 100% long plus 100% short. Baseline is 30 French value-weighted industries; 48 is a robustness universe. The 1990-2025 baseline paper result is mean 9.85%, vol 12.17%, Sharpe 0.81, max drawdown 20.92%. See [four-paper full-text audit](zakamulin_four_papers_fulltext_audit_20261128.md).

The prior one-variable prototype and existing main-path reconstruction are not full-paper faithful. The main-path code additionally needs correction for one-period double lag and current use of raw industry returns, separate long/short side normalization, no winsorization, and floor neighbour count. Long-only is an extension, not the paper's baseline.


## Maximum-drawdown convention audit (2026-11-30)

The 30-industry baseline matches the paper's mean excess return, volatility, and Sharpe closely, and the passive benchmark matches all four reported statistics including MaxDD. The remaining -23.75% vs -20.92% baseline MaxDD gap is therefore isolated to the strategy path, not a general data or drawdown-metric mismatch. Added a diagnostic that compares: total-return wealth with/without an explicit initial-capital point, excess-return wealth with/without the initial point, and the `AlgoResult` equity curve; it also records the peak/trough dates. This will test whether the paper's MaxDD uses a different starting-point or excess-vs-total convention before changing any strategy mechanics. Added a unit test for the initial-capital distinction. The full French-data workflow will rerun and upload `zakamulin_6792618_drawdown_convention_audit.csv`.


## OOS end-date clipping correction (2026-11-30)

The first drawdown-audit run exposed a reporting-window bug: strategy and passive equity windows retained all dates after the specified OOS end (Dec-2025), so CAGR/End were printed through Sep-2026 even though the monthly return series was sliced at Dec-2025. Added `oos_equity_window` to retain the pre-OOS anchor month but clip the equity path at OOS_END for both strategy and passive benchmark statistics. Added a regression test asserting Dec-1989 anchor through Dec-2025 end and excluding 2026 data. This does not change the strategy signals or monthly OOS return series; it makes the reported period consistent with the paper. Full workflow rerun pending.


## OOS drawdown-path export (2026-11-30)

Added a monthly OOS path diagnostic for both the 30- and 48-industry paper long-short modes: total/risk-free/excess return, equity, drawdown, executed net/gross exposure, positive/negative industry share, and cash residual. Executed weights are explicitly `decision_weights.shift(1)`, matching the one-month signal lag. The file `zakamulin_6792618_oos_drawdown_path.csv` is now included in the research workflow artifact. A regression test verifies the one-month weight lag and drawdown path. This should help inspect the Jan-2018 to Mar-2020 drawdown episode; it does not change the strategy.


## Final OOS-clipped path audit (2026-11-30)

Workflow `46500620527` passed the full French-data research suite and uploaded artifact `15419960509`. The OOS equity windows now end exactly Dec-2025. Corrected 30-industry paper long-short metrics: CAGR 12.61%, mean excess 9.99%, volatility 12.16%, Sharpe 0.82, MaxDD -23.75%. Passive equal-weight 30-industry benchmark: 10.78%, 8.87%, 15.88%, 0.56, -52.96%. The 48-industry long-short extension has MaxDD -18.97%.

The drawdown convention audit confirms total-return wealth MaxDD -23.7537% with or without an explicit initial-capital point; excess-return wealth is -26.9034%; `AlgoResult` equity matches total-return wealth. Peak/trough: Jan-2018 to Mar-2020. The exported monthly path shows heavy long exposure in the key loss months: Oct-2018 total return -7.36% at net exposure 1.0; Dec-2018 -8.48% at net 0.867; May-2019 -7.94% at net 1.0; Feb-2020 -8.41% at net 1.0; Mar-2020 -6.88% at net 0.533. This identifies where the -23.75% drawdown accumulates but does not explain the paper's -20.92% without the authors' exact neighbor/weight path. Keep the residual open; do not alter the one-month lag or tune parameters.


## Final rerun after path-test validation (2026-11-30)

The complete French-data workflow was rerun at `46502530052` and passed all five research backtests; artifact `15418733019` (SHA-256 `54cd0b4fbfaa4b1a2686c9f8edddb29dafe3034cfd77de1c3a629e0f988428e1`). The strategy report now explicitly ends at Dec-2025 for all variants and passive benchmarks. The drawdown path CSV covers Jan-1990–Dec-2025 (432 months each for 30- and 48-industry universes). The focused strategy-only CI at `46502529995` passed, including the one-month lag/path tests; Ruff/code quality also passed after import sorting. The -23.75% vs -20.92% 30-industry MaxDD residual remains the only notable baseline metric gap.
