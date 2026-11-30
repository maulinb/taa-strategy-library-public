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
- No strategy CAGR, Sharpe, or MaxDD is claimed from repository code. The 2023 AEA version reports OOS spread mean 1.53% per month, monthly standard deviation 4.38%, annualized Sharpe 1.21, and max drawdown 22.56% for 1991–2021. The earlier 2020 conference version reported a different 1991–2019 sample/result (1.71% mean monthly return, 1.32 Sharpe). These are published results, not reproduced results.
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



## CRSP daily panel builder (added 2026-11-30)

New builder: `research/sandbox/prepare_liu_zhou_zhu_gp_crsp_panel.py`.
It consumes a licensed CRSP daily CSV extract (no CRSP data or credentials are
bundled) and constructs month-end formation rows with the next calendar
month's compounded total return as `next_ret`.

- Filters NYSE/AMEX/Nasdaq (EXCHCD 1/2/3), CRSP common shares (SHRCD 10/11),
  and month-end absolute price >= $5.
- Combines RET and DLRET multiplicatively when both are present.
- Uses market equity abs(PRC)*SHROUT as the value-weighting field.
- Builds SREV from the formation month's return; MOM from the prior 11 months
  ending one month before formation; and LREV from the 48 months ending 12
  months before formation.
- Builds the 11 daily MA signals as trailing mean absolute CRSP price divided
  by the formation-date price. This follows the normalization documented in
  Han, Zhou & Zhu (2016), cited by Liu et al.; see the original trend-factor
  paper DOI 10.1016/j.jfineco.2016.01.029.
- Stores the actual security feature-as-of date and next return-period end so
  the timestamp validator can reject temporal leakage.

Important conventions / data gates:
- The accessible Liu et al. text says "market capitalization (size)" but does
  not specify its transform. The builder uses log market equity; treat this
  as an explicit convention until the current July 2026 appendix confirms it.
- CRSP SHROUT is in thousands of shares, so abs(PRC)*SHROUT is in thousands of
  dollars. The scale does not affect cross-sectional standardization or
  value weights.
- Complete monthly returns are required by default; missing daily returns
  invalidate that security-month rather than silently assuming zero. This is
  conservative and must be reconciled with the authors' CRSP cleaning code.
- Provide at least 1000 daily observations and 60 months of monthly return
  history before the first requested formation month. The requested formation
  sample can begin in 1945, but the raw extract must start earlier.
- Delisting-return handling is only as complete as the supplied DLRET field.
  Verify CRSP vintage and missing-delisting treatment before replication.

The builder is a reproducible panel-construction step, not proof that the
current 2026 SSRN revision uses identical preprocessing. The primary source
for the accessible spread-GP specification is Liu, Zhou & Zhu, SSRN 3726609;
the accessible November 2020 PDF states the share-code and $5 filters, 15
characteristics, and 1945-2019 sample.


## S&P 500 data proxy (2026-11-30; exploratory, not CRSP)

A separate proxy builder now exists at
`research/sandbox/prepare_liu_zhou_zhu_sp500_proxy_panel.py`. It joins:

- FMP split-adjusted OHLCV closes for price/MA signals (tracked coverage
  2015-01-02 to 2026-10-09; 786 tickers in the panel);
- Yahoo auto-adjusted total-return closes for current S&P 500 constituents
  (1995-01-03 onward) and removed constituents (2015 onward);
- FMP PIT weighted-average diluted shares (monthly 2015-01 through
  2026-10), lagged one full month to avoid using month-end fundamentals
  that might have been accepted after the final trading date;
- historical S&P 500 membership spells (1,177 ticker spells, from 1996).

Because the raw daily OHLCV price history begins in 2015 and the model needs
1000 daily sessions plus 60 months of return history, complete proxy
formation rows begin around 2020. This allows a short train/validation/OOS
feasibility experiment, not a 1945-2019 paper replication.

The runner `research/sandbox/run_liu_zhou_zhu_sp500_proxy.py` uses a reduced
GP setup (Pop=100, Gen=10, two independent runs) and splits by realized
return-period end: Feb 2020-Dec 2022 training labels, Jan 2023-Dec 2024
validation labels, and Jan 2025-Oct 2026 OOS labels. The first validation
formation date is no earlier than the last training label date, and the first
OOS formation date is no earlier than the last validation label date; this
avoids using next-month labels across split boundaries. It reports spread mean, annualized
Sharpe, compounded spread-wealth CAGR, and drawdown. Those CAGR/drawdown
figures are descriptive for a long-short spread and are not a fully funded
investable-portfolio CAGR/MaxDD.

Important limitations: this is an S&P 500 subset, not the full CRSP universe;
FMP diluted shares are not CRSP shares outstanding; Yahoo/FMP price sources
are mixed; and Yahoo historical total-return closes do not guarantee exact
CRSP delisting-return treatment. No proxy result should be labeled a paper
replication or used to replace the licensed-CRSP result. The focused CI suite
and proxy workflow must pass before using its output.


### First proxy run (2026-11-30)

The first successful reduced-config proxy workflow produced 37,741 rows / 81 formation months (439–489 stocks/month), from 2020-01-31 through 2026-09-30. Pop=100, Gen=10, two runs, top-five ensemble:

| Period | Months | Mean monthly spread | Annualized Sharpe | Compounded spread-wealth CAGR | Max drawdown |
|---|---:|---:|---:|---:|---:|
| Validation (Jan 2023–Dec 2024 labels) | 24 | 0.1484% | 0.130 | 0.876% | -16.61% |
| OOS (Jan 2025–Oct 2026 labels) | 22 | 0.3098% | 0.374 | 3.304% | -9.76% |

Gross descriptive spread results only; the compounded CAGR/drawdown are not a fully funded long-short portfolio performance series. The OOS window is too short to infer robustness, and the data/proxy caveats above remain. This is not a CRSP replication and does not qualify for production promotion. The next diagnostic adds one-characteristic baselines without changing the GP configuration or tuning on OOS.


## Source-version clarification and all-stock extension

The accessible 2023 AEA conference PDF includes the full Internet Appendix (A.1 onward), even though the newer author-page appendix link and current SSRN PDF were unavailable during retrieval. It is therefore the implementation source for the all-stock extension in this repository: https://www.aeaweb.org/conference/2024/program/paper/A7Fhha3r. The code's sample endpoint is aligned to this 2023 version (OOS through 2021-12), not the earlier 2020 conference copy (OOS through 2019-12). The July 2026 SSRN revision may contain further changes; those are not assumed without accessible full text.


## GP all-stock mean-variance portfolio (Appendix A; separate objective)

Implementation: `research/sandbox/sandbox_strategy_liu_zhou_zhu_gp_allstock.py`.
This is not the decile-spread GPSR strategy. It uses the same 15 stock
characteristics and GP search engine, but each tree score becomes a signed
raw portfolio weight. At each formation date:

[
w_{i,t+1} = \frac{G(\Phi_{i,t})}{\sum_j |G(\Phi_{j,t})|},
\qquad \sum_i |w_{i,t+1}|=1.
]

The fitness is the annualized Sharpe ratio of the time series of portfolio
excess returns, `sum_i w_i * next_excess_ret_i`. There is no decile sort and
no market-cap weighting in the portfolio objective. The implementation
requires next-month excess returns; it can produce live weights from
characteristics alone. Evaluation can rescale gross exposure to 50% to match
the paper's reported OOS margin convention. Training fitness is scale
invariant and uses unit gross exposure.

The 2023 AEA Internet Appendix reports Pop=200 and tests Gen={10,20,40};
Gen=10 is selected on validation. Default config is Pop=200, Gen=10, five
independent runs, top-five ensemble. Published 1991-2021 OOS reference:
mean excess return 1.48% per month, standard deviation 2.55%, annualized
Sharpe 2.01, and max drawdown 7.79% at 50% margin. These are paper results,
not local replication results. The GP-weight-implied expected-return score
`ER = Sigma_hat * w` with 3/6/12-month daily covariance estimators is a
separate follow-on and is not yet implemented.

The CRSP panel builder now optionally accepts a monthly French RF series in
percent and creates `next_excess_ret = next_ret - next_rf`. It requires
CRSP SICCD and excludes SICCD 6798 REITs in addition to NYSE/AMEX/Nasdaq,
share codes 10/11, and the $5 price floor. The S&P 500 proxy builder uses
French FF3 monthly RF (percent) to generate the same excess-return field.


### Proxy baseline comparison (same 22-month OOS window)

| Score | Compounded spread-wealth CAGR | Annualized Sharpe | Max drawdown |
|---|---:|---:|---:|
| GP ensemble | 3.30% | 0.374 | -9.76% |
| Size | 10.18% | 0.606 | -12.59% |
| Momentum (12-2) | 3.94% | 0.280 | -31.44% |
| Long-term reversal | 1.04% | 0.160 | -26.34% |

The GP ensemble had the lowest drawdown of these simple diagnostics but did not beat the size baseline on CAGR or Sharpe. All results are short-window S&P 500 proxy statistics, not a paper replication; do not tune against this OOS window.


The covariance-implied ER helper is a diagnostic cross-sectional score, not a replacement for the GP portfolio optimizer. It computes `Sigma_hat @ w` using only daily excess returns available on or before each formation date; a regression test verifies that adding future daily observations does not change prior scores.


The S&P 500 proxy runner is also wired to construct daily excess returns from Yahoo adjusted closes less French daily RF, then compute Appendix A.2.2 implied-ER decile spreads for 63/126/252-day covariance windows and the identity-matrix baseline. The end-to-end proxy workflow is pending; no ER proxy metrics are claimed yet.
