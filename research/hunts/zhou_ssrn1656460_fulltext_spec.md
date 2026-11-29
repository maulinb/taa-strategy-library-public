# Han, Yang & Zhou (2013) — SSRN 1656460 Full-Text Specification

Paper: Yufeng Han, Ke Yang and Guofu Zhou, “A New Anomaly: The Cross-Sectional Profitability of Technical Analysis.” SSRN 1656460, August 2011; published in Journal of Financial and Quantitative Analysis 48(5), 1433–1461 (2013).

Full text located at:
- https://assets.super.so/e46b77e7-ee08-445e-b43f-4ffd88ae0a0e/files/fdd40098-28ad-4ab1-a1f6-8002d2bca86a.pdf
- https://papers.ssrn.com/sol3/papers.cfm?abstract_id=1656460

## Primary volatility-decile experiment

- Ten portfolios formed from NYSE/Amex stocks sorted into deciles by annual standard deviation of daily returns, estimated using the prior calendar year's daily returns.
- Stocks are assigned at the end of each year and the deciles rebalanced annually.
- Decile portfolio prices/index levels and daily returns are equal-weighted.
- Decile rank is reversed relative to the raw CRSP volatility sort: Decile 1 is the lowest volatility; Decile 10 is the highest volatility.
- Sample: July 1, 1963–December 31, 2009, aligned with daily Fama–French factors.
- Primary MA length: 10 trading days; robustness lengths: 20, 50, 100 and 200 days.
- At close t-1, signal is 1 if P[t-1] is strictly above its trailing L-day arithmetic moving average, otherwise 0. That signal determines the holding for day t.
- When in the market, earn the decile's daily return; otherwise earn the 30-day Treasury-bill return.
- Define MAP[t] = MA-timing portfolio return[t] − buy-and-hold decile return[t]. This is a zero-cost long timing / short underlying decile spread, not the NAV of the timing strategy.

## Reported research

The paper's main results are:
- Average MAP returns rise from 8.42% to 18.70% annualized across volatility deciles, except the highest decile is slightly below the ninth.
- CAPM alphas range from about 9.31% to 21.76% annualized; Fama–French three-factor alphas from about 9.83% to 23.72%.
- MAP market betas are negative, consistent with the timing strategy avoiding some market declines.
- MAP/UMD correlations are very low (reported approximately -0.01 to 0.07).
- The authors also test TM/HM market-timing regressions, conditional FF3 models with sentiment/default/liquidity variables, business-cycle interactions, subperiods, average holding duration, trading frequency and transaction costs.
- Reported break-even costs are positive across deciles and MA windows; the lowest cited case is approximately 28.80 bps (MA10, decile 8), while MA50 reaches approximately 111.52 bps for the lowest-volatility decile.

## Transaction-cost convention

Equation (6) charges a cost tau when the risky decile position changes:
- remain invested: risky return, no cost;
- enter the risky portfolio: risky return minus tau;
- remain in T-bills: risk-free return, no cost;
- exit the risky portfolio: risk-free return minus tau.

There are no T-bill transaction costs in the paper. The implementation must detect a state transition from the prior close's signal to the preceding day's signal and charge one tau per entry or exit. Do not charge a cost on every day spent invested.

## Separate size-decile robustness experiment

The paper also uses ten value-weighted size decile portfolios formed from NYSE/Amex/Nasdaq stocks, ranked by market capitalization and rebalanced annually. Smaller size deciles are more volatile, so these are used as an approximate proxy for volatility deciles. They are not the paper's primary equal-weighted NYSE/Amex volatility portfolios.

The repository's Ken French daily value-weighted size-decile cache can support this robustness experiment. A cumulative index built from the French daily total returns is only a proxy for the paper's portfolio price signal; it is not an exact ex-dividend price-index reconstruction. Label it clearly.

## Existing repository implementation and gap

Existing code:
- research/sandbox/sandbox_strategy_zhou_ssrn1656460.py
- tests/test_zhou_ssrn1656460_sandbox.py

The existing module implements the binary MA timing rule, five horizons, prior-close execution, MAP return differences, CAPM/FF3/FF3+UMD regressions, Newey–West HAC inference, transition-only transaction costs, holding/trading diagnostics, and break-even cost estimates. The public-data size-decile proxy builder is separate from the primary CRSP volatility-decile input contract. The remaining major gaps are the original equal-weighted CRSP volatility-decile source panel, exact ex-dividend price indices, full table-level reconciliation, and the paper's conditional FF3/business-cycle interaction models. TM/HM regressions and 10-day subperiod reports are now implemented and tested on the size-decile proxy.

## Implementation sequence

1. Keep the exact CRSP volatility-decile implementation as a separate input contract (DECILE_1–DECILE_10, price index, daily total returns, RF). Do not fabricate the equal-weighted deciles from unrelated public ETF data.
2. Build a clearly labeled public-data size-decile robustness panel from the Ken French daily value-weighted size portfolios and RF; map largest size to paper size rank 1 and smallest size to rank 10.
3. Preserve separate price-signal and total-return series when exact CRSP price indexes are available. For the French proxy, explicitly label the total-return-index signal approximation.
4. Implement daily MAPs and CAPM, FF3 and FF3+UMD OLS regressions with Newey–West HAC standard errors. The paper's exact HAC lag truncation is not pinned down in the extracted text; document the chosen lag.
5. Add the paper's transition-only transaction-cost formula, holding-day/trading-frequency statistics, and break-even cost calculation. Reconcile the latter directly against Table VI before claiming exact reproduction.
6. **Completed on the size-decile proxy:** TM/HM timing regressions and 10-day split-sample outputs are implemented, tested, and reported. Next compare Tables V, VII, and VIII once the primary CRSP volatility-decile panel is available.
7. Keep all code in research/sandbox/; no production registry changes until the full paper's primary equal-weighted volatility-decile experiment is reproduced or the remaining data limitation is explicit.

## Acceptance gate

A French size-decile proxy result is a robustness check, not a replication of the primary CRSP volatility-decile result. Promote the paper only after data provenance, annual portfolio reconstitution, price/return separation, signal lag, factor alignment, HAC inference, and transaction costs have been tested and the paper's tables reconciled.

## Primary-paper market-timing diagnostics — Sections V.A, Eqs. (7)–(8), Table VIII

The full primary PDF confirms two additional regressions on daily MAP returns:

- **Treynor–Mazuy (TM), Eq. (7):** `MAP_t = alpha + beta_mkt * MktRF_t + beta_mkt2 * MktRF_t^2 + error_t`. The market-timing statistic is the coefficient on squared market excess return; a positive significant coefficient indicates convex timing ability.
- **Henriksson–Merton (HM), Eq. (8):** `MAP_t = alpha + beta_mkt * MktRF_t + gamma_mkt * MktRF_t * 1(MktRF_t > 0) + error_t`. The market-timing statistic is the coefficient on the positive-market interaction; a positive significant coefficient indicates market timing.

These regressions are now included in `run_factor_sensitivity` for each decile and MA horizon, with alpha, beta/gamma, Newey–West t-statistics, and adjusted R-squared. The HAC helper now returns coefficient and t-statistic diagnostics for each included regressor. Tests use synthetic data with positive quadratic and up-market interaction effects.

The primary paper identifies Newey–West (1987) robust t-statistics in the table notes but the inspected text does not pin down the truncation lag. The implementation keeps `hac_maxlags=5` as a transparent configurable convention; it is not asserted to be the paper's exact bandwidth. The primary paper's Table VIII remains a comparison target once the exact CRSP volatility-decile panel is available.

Source anchors: Section V.A, PDF pp. 15–16 (printed pages), Eqs. (7)–(8); Table VIII, printed pp. 36–37.

## Subperiod diagnostics — Table V and Table VII

Added `run_subperiod_sensitivity` for the 10-day MAP. It reports the full 1963–2009 sample, the paper's two equal-length subperiods (1963-07-01–1986-09-30 and 1986-10-01–2009-12-31), and the recent size-decile period (2004-01-02–2009-12-31). The MA signal is constructed once from the full available price history before restricting returns to each evaluation window, so the second/recent period does not lose its prior-close moving-average history at the boundary. Outputs include MAP mean/volatility/skew, success rate, switches, CAPM/FF3/FF3+UMD HAC alphas, and TM/HM market-timing coefficients/t-statistics.

The main sandbox report now prints these subperiod diagnostics for each decile. These remain proxy results when run on the French value-weighted size deciles; Table V and VII comparisons against the paper's original portfolios are not claimed until the CRSP primary volatility-decile panel is available.

## Primary data-source acquisition check — 2026-11-29

The paper's Section II says the primary deciles are NYSE/Amex stocks sorted annually by standard deviation of daily returns, with **equal-weighted portfolio index levels and daily returns**, rebalanced each year. The WUSTL research-center summary also identifies CRSP as the source of the ten volatility-decile portfolios ([paper PDF](https://assets.super.so/e46b77e7-ee08-445e-b43f-4ffd88ae0a0e/files/fdd40098-28ad-4ab1-a1f6-8002d2bca86a.pdf); [WUSTL summary](https://olin.wustl.edu/faculty-and-research/research-centers/wfa-center-finance-accounting/_files/docs/See-Far-Sp2015.pdf)).

The current [Kenneth French Data Library](https://mba.tuck.dartmouth.edu/pages/faculty/Ken.french/data_library.html) lists monthly `Portfolios Formed on Residual Variance` and `25 Portfolios Formed on Size and Residual Variance`, but the catalog does not list a daily version of the exact equal-weighted NYSE/Amex annual-volatility deciles required here. These monthly residual-variance portfolios are not a substitute for the paper's daily portfolio price/index series. The existing French value-weighted size-decile panel remains a separate robustness proxy.

**Conclusion:** an exact daily replication requires the underlying CRSP stock-level daily returns/prices and annual portfolio reconstitution. Do not fabricate the primary deciles from the French size data or from monthly residual-variance returns. If a licensed CRSP extract is supplied, the existing primary input contract can consume the resulting ten daily portfolio index/return series.

## Conditional Fama–French model — Eq. (10), Table XI

The primary-paper full text specifies the conditional model:

`MAP_{j,t,L} = alpha_j + beta_mkt MktRF_t + beta_smb SMB_t + beta_hml HML_t + beta_Z Z_{t-1} + gamma_Z (Z_{t-1} * MktRF_t) + epsilon_{j,t}`.

The conditioning variable is lagged one observation and interacted with the contemporaneous market excess return. Table XI reports separate panels for:
- change in Baker–Wurgler investor sentiment;
- default spread (BAA minus AAA corporate bond yield);
- Pastor–Stambaugh tradable liquidity factor;
- a combined specification with all three conditioning variables and a recession dummy.

Implemented a generic `conditional_ff3_hac` estimator and `run_conditional_factor_sensitivity` wrapper. The helper applies the one-observation lag internally, includes each lagged Z and its market interaction, and returns HAC coefficients/t-statistics. Tests construct synthetic returns from known lagged Z and interaction terms and verify that modifying the final same-day Z observation cannot alter any regression estimate.

**Data are not silently substituted:** the current French size-proxy panel does not include the paper's sentiment, default-spread, liquidity, or recession series. The conditional regression is therefore implemented and unit-tested, but Table XI has not yet been run. The original paper uses different availability windows by panel (sentiment 1965-07 to 2007-12; liquidity 1968-07 to 2009-12; combined 1968-07 to 2007-12). These windows must be respected when constructing the source panel.

Source anchor: Section V.B, Eq. (10), Table XI, printed pp. 17–19 and 39–40. See the primary full-text PDF at https://bashtage.github.io/kevinsheppard.com/files/teaching/mfe/advanced-econometrics/Han_Yang_Zhou.pdf.

## CRSP primary-panel builder added — 2026-11-29

Added `research/sandbox/prepare_zhou_ssrn1656460_crsp_volatility_deciles.py` as a local-input builder for a licensed CRSP Daily Stock File extract. It does not attempt to download or redistribute CRSP data and does not require WRDS credentials in the repository.

Input contract:
- CRSP daily fields: `permno`, `date`, `ret`, `retx`, `exchcd`; optional `shrcd` and `dlret`.
- Daily French factors: `RF`, `Mkt-RF`, `SMB`, `HML`, `Mom` (percent units by default).
- For portfolio year y, volatility is the sample standard deviation of each stock's daily total returns in calendar year y-1; exchange eligibility is taken from its final formation-year observation.
- Decile 1 is the lowest-volatility group, reversing CRSP's default high-to-low convention as described in the paper.
- Within each annual membership cohort, daily total returns and ex-dividend price returns are equal-weighted across available constituents. The builder chains them into separate total-return and price indices, and compounds the daily RF series.
- Optional share-code filters remain caller-controlled because the paper's stated construction does not specify a precise share-code filter. The default minimum of two daily observations is only the mathematical minimum for sample standard deviation.

The builder returns both the daily panel (DECILE_1..DECILE_10 total-return indices, corresponding *_PRICE indices, RF index, and factor returns) and an auditable stock-year membership/volatility table. Synthetic regression tests have been added for annual formation, prior-year-only membership (no look-ahead), equal-count deciles, factor scaling, case-insensitive factor headers, and delisting-return combination; the focused CI run is pending.

This makes the exact CRSP input pipeline implementable once the licensed extract is supplied; it does not itself solve the CRSP access/data-vintage requirement. The equal-weighted daily construction and price-index chaining should still be reconciled against the original CRSP portfolio-index procedure before claiming a full replication.
