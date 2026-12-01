# Zhou, Zhu & Qiang (2012) — Rule Sheet

**Paper:** Guofu Zhou, Yingzi Zhu, and Sheng Qiang (2012), “Asset allocation: can technical analysis add value?”, *International Journal of Portfolio Analysis and Management* 1(1), 43–58.

- Publisher full text PDF: https://www.inderscience.com/filter.php?aid=46908
- DOI: https://doi.org/10.1504/IJPAM.2012.046908
- Related theoretical foundation: Zhu & Zhou (2009), “Technical analysis: An asset allocation perspective on the use of moving averages,” https://doi.org/10.1016/j.jfineco.2008.07.002

## Why this is a high-priority implementation

This paper turns the GMA concept into a discrete-time mean-variance allocation rule and tests it on the US stock market from January 1926 to March 2011. It explicitly compares GMA, pure MA, and fixed allocation, and evaluates the financial crisis and historical bear markets. This is more directly useful for a TAA implementation than the continuous-time theoretical derivation alone.

## Signal

For lookback L, compute the arithmetic moving average from the latest L daily ex-dividend prices, including the current close. Define eta[t] = 1 when S[t] > MA[t,L], otherwise 0. The paper studies multiple lookbacks; the 200-day rule performs best in its headline γ=4 comparison.

Daily MA signals are computed from prices excluding dividends; portfolio returns include dividends. T-bill rates proxy for the risk-free return.

## Generalized MA allocation

The risky-asset allocation is:

    w[t] = xi_fix + xi_mv * eta[t]

The paper defines unconditional sample moments:

- m1 = E[R[t+1]], the unconditional mean excess stock return.
- m2 = E[eta[t] * R[t+1]], the unconditional mean excess return of the pure MA rule.
- v1 = E[Var(R[t+1] | information at t)].
- v2 = E[Var(eta[t] * R[t+1] | information at t)].
- v12 = E[Cov(R[t+1], eta[t] * R[t+1] | information at t)].

Under mean-variance utility with risk aversion γ, the optimal coefficients from the paper's first-order conditions are:

    xi_fix = (m1*v2 - m2*v12) / (gamma * (v1*v2 - v12**2))
    xi_mv  = (m2*v1 - m1*v12) / (gamma * (v1*v2 - v12**2))

Under constant conditional variance σ² and binary eta with buy probability p, the moments simplify to v1=σ², v2=pσ², and v12=pσ². This gives:

    xi_fix = (m1 - m2) / (gamma * sigma² * (1-p))
    xi_mv  = (m2 - p*m1) / (gamma * sigma² * p * (1-p))

This simplified form is useful for independent implementation tests. The full paper uses GARCH(1,1) estimates for conditional volatility in its empirical application.

## Published implementation choices and results

- Sample: January 1926 through March 2011.
- Long-term mean return and volatility used in the empirical exercise: μ=9.06%, σ=15.25%.
- Conditional volatility: GARCH(1,1).
- MA signal: daily ex-dividend prices; returns include dividends.
- Risk-free asset: Treasury-bill rates.
- No leverage or short selling: equity allocation constrained to [0,1].
- Transaction costs are ignored.
- Rebalancing can be daily; the authors note monthly or quarterly rebalancing has little effect because signals persist.
- For γ=4, the 200-day MA works best among the reported windows for GMA and pure MA. The GMA's annual CE return is about 2 percentage points above fixed allocation; sample Sharpe is reported as 0.63 versus 0.46 for fixed allocation.
- The reported Sharpe is consistent with annualized mean excess return (net of T-bill RF) divided by annualized standard deviation of total portfolio returns. The code reports total-return volatility and excess-return volatility separately, and uses the former as the Sharpe denominator.
- During the recent financial crisis, γ=4 CE loss is reported as 36.39% for fixed allocation versus 8.51% for the strategy incorporating technical signals.

## Replication and adaptation boundaries

The paper's empirical rule estimates long-term moment parameters from the full historical sample. Using those full-sample parameters in a historical backtest would introduce look-ahead. A repository implementation must therefore distinguish:
1. A descriptive full-sample reconstruction (not tradable / not point-in-time).
2. A causal expanding or rolling estimate using only information available at each rebalance date (a live-tradable adaptation).

The causal adaptation should estimate m1, m2, v1, v2, and v12 using only completed return/signal pairs. A practical first version can use constant conditional variance; a second version can add a GARCH(1,1) forecast. Apply the paper's [0,1] equity constraint as the default empirical variant and report the unconstrained theoretical weights separately.

## Implementation status

Two causal variants are available in research/sandbox/sandbox_strategy_zhou_zhu_qiang_2012.py:

1. `volatility_method="constant"` retains the simplified constant-conditional-variance closed form as a baseline adaptation.
2. `volatility_method="garch11"` estimates a point-in-time GARCH(1,1) variance forecast and uses the paper's general conditional-moment equations. Since eta is binary and known at the decision time, the conditional variance of eta*R and conditional covariance of R with eta*R both equal eta*h; therefore v2=v12=E[eta*h].

For the GARCH path, the current defaults are a 1,260-session rolling estimation window and parameter refit every 21 sessions. These are transparent engineering choices, not parameters established by the paper; change them only as a documented sensitivity test. Parameters for a forecast dated t are fitted using observations strictly before t. The current signal at close t is then used to set the next-session allocation; the base Algo runner applies the execution lag. The direct-run report now uses `AlgoResult.r` from that base runner (rather than a duplicate return calculation), and its Sharpe uses mean excess return divided by total-return volatility; excess-return volatility is also reported as a diagnostic.

This remains a **causal live-trading adaptation**, not an exact replication of the paper's full-sample empirical tables. The historical-data acquisition path is now implemented in `research/sandbox/prepare_zhou_zhu_qiang_2012_data.py`.

### Historical data acquisition and proxy reconstruction

The builder downloads source files directly to `research/sandbox/data/` (gitignored) and writes `zhou_zhu_qiang_2012_daily.csv`. It requires `yfinance` and `xlrd` in addition to the repository's normal NumPy/Pandas stack:

    pip install yfinance xlrd
    python research/sandbox/prepare_zhou_zhu_qiang_2012_data.py

Sources and construction:

- **Schwert daily stock returns** (https://www.billschwert.com/dstock.htm): daily total return, capital-gain return, and estimated dividend yield. It covers the Dow Jones composite through 1928-01-03 and the S&P composite from 1928-01-04 through 1962-07-02. The source author requests citation to Schwert (1990), no redistribution, and no commercial use without permission.
- **Kenneth French daily factors** (https://mba.tuck.dartmouth.edu/pages/Faculty/ken.french/data_library.html): daily RF from 1926-07-01 onward. The dataset's Mkt-RF and RF fields are parsed, although the S&P proxy return series is used for the paper-style equity leg.
- **Robert Shiller monthly data** (https://www.econ.yale.edu/~shiller/data/ie_data.xls): monthly annualized dividend points, used to accrue dividends across each month's observed trading sessions after 1962.
- **Yahoo Finance `^GSPC`**: daily S&P price-index closes after 1962-07-02. Raw Yahoo data remain local and are not committed.

The builder now creates `ASSET_TR` (dividend-inclusive portfolio total-return index), `PRICE` (ex-dividend signal index), `PRICE_SEGMENT` (Dow or S&P price-source regime), `RF` (risk-free total-return index), and `FRENCH_MKT_TR` (a separately labelled broad-CRSP comparison index). The strategy code accepts a separate `price_col`, so dividends do not leak into the MA signal.

**Important limitations:** this is a best-available public-data proxy, not a CRSP-identical reproduction. Schwert's early daily series uses the Dow composite through 1928-01-03 and the S&P composite from 1928-01-04 through 1962-07-02. The MA now restarts at that source boundary using `PRICE_SEGMENT`; the previous artificial 199-session blank plus a second full lookback has been removed. From July 1962 onward, the proxy combines Yahoo `^GSPC` ex-dividend closes with daily dividend accrual approximated from Shiller's monthly dividend series. The market-return panel now begins in January 1926, but the French daily RF series begins 1926-07-01, so the GMA excess-return backtest still begins in July 1926; the Table 2 unconditional market-return sample uses the full January 1926 market panel. The exact S&P 500/CRSP historical source remains unverified and likely requires licensed CRSP index data.

The builder does not upload or commit the raw source files or the derived panel. The Schwert file's author explicitly says not to pass the data to others; users must download it directly from the source for their own permitted academic research.

Dedicated tests cover the constant-volatility closed form, the GARCH conditional-moment coefficients, positive point-in-time variance forecasts, future-data invariance, lagged signal pairing, separate ex-dividend signal prices, parser behavior, warm-up, bounds, and unshifted decision weights. Focused GitHub Actions tests are configured separately from full repository CI.

## 2026-11-29 executable-strategy validation

The causal implementation is an executable daily `Algo` strategy, not only a retrospective table calculator. It has two signal-estimation modes:
- `constant`: expanding constant-conditional-variance moments.
- `garch11`: point-in-time rolling GARCH(1,1), 1,260-session fit window, 21-session refits (engineering choices, not paper parameters).

The dedicated workflow previously completed successfully at commit `9bf3ecf61227f50682d9fd7b9a4736dfcdbc281c`:
- 21 focused strategy/data tests passed.
- Public-data proxy panel rebuilt successfully: 22,441 daily observations, 1926-07-01 to 2011-03-31, with 22,242 nonmissing ex-dividend signal prices.
- The complete GMA/GARCH, 200-day MA, buy-and-hold and risk-free comparison completed.

Causal proxy results (gross, 1926-07-01 to 2011-03-31):
| Variant | CAGR | Sharpe | MaxDD | Annual vol |
|---|---:|---:|---:|---:|
| Expanding constant-vol GMA | 7.15% | 0.552 | -24.90% | 7.05% |
| Point-in-time GARCH GMA | 8.12% | 0.571 | -26.07% | 8.60% |
| 200-day MA | 9.99% | 0.607 | -42.02% | 11.37% |
| Buy and hold | 9.20% | 0.395 | -84.10% | 18.22% |
| Risk-free | 3.31% | 0.000 | 0.00% | 0.20% |

These are causal proxy results, not the paper's exact CRSP replication. The GMA variants materially reduce drawdown and volatility versus buy-and-hold, but also trail the 200-day MA on CAGR and Sharpe. They should not be described as a universally superior strategy.

The full-sample retrospective Table 1 reconstruction is explicitly separate and uses full-sample moment estimates (not tradable). For the 200-day signal and gamma=4, its GMA row reports 10.17% CAGR, 0.608 Sharpe, -42.02% MaxDD and 7.58% annual CE, versus fixed allocation 6.19% CAGR, 0.395 Sharpe, -48.64% MaxDD and 5.09% CE. This is an indicative proxy comparison only.

The live-strategy backtest now also reports 0/10/25/50 bps cost sensitivity. Costs are charged on one-way turnover after return-induced weight drift (not merely target-weight differences). A direct regression test checks this accounting. The latest focused run after adding this cost accounting is pending; do not treat the new cost sensitivity as validated until that run completes.

Remaining paper-replication gaps: the proxy starts July 1926 rather than January 1926; early data splice Dow to S&P; daily post-1962 dividends are reconstructed from Shiller monthly data; and the source's CRSP-identical input series has not been established. The paper's full-sample estimates are retrospective by design, while the causal implementation is the appropriate version for live evaluation.

## Live SPY validation — 2026-11-29

The data builder now creates a second, modern SPY panel in addition to the 1926–2011 historical proxy:
- Raw SPY close from `data/spy_ohlc_daily.parquet` is the ex-dividend moving-average signal.
- Yahoo SPY cash distributions are applied on ex-dividend dates to reconstruct the total-return index: `(close[t] + dividend[t]) / close[t-1] - 1`.
- Daily French RF is used through its latest available date (2026-08-31 in this run). For the recent tail, the builder uses the prior month's FRED TB3MS observation, shifted one month for availability and converted to an approximate daily rate.
- The raw SPY OHLC cache is refreshed before the next focused workflow run.

Dedicated workflow [46234507459](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46234507459) completed successfully:
- 26 focused tests passed.
- Historical proxy panel rebuilt: 22,441 daily observations, 1926-07-01 to 2011-03-31.
- Live SPY panel built: 7,015 daily observations, 1999-01-04 to 2026-11-20.

Live SPY results (cash-dividend total returns, raw-close MA signal; gross and transaction-cost sensitivity):
| Strategy | Cost | CAGR | Sharpe | MaxDD | Vol |
|---|---:|---:|---:|---:|---:|
| GMA constant-vol | 0 bps | 1.57% | -0.108 | -21.44% | 3.93% |
| GMA constant-vol | 10 bps | 1.46% | -0.136 | -22.09% | 3.94% |
| GMA constant-vol | 25 bps | 1.28% | -0.179 | -23.04% | 3.94% |
| GMA constant-vol | 50 bps | 1.00% | -0.249 | -24.61% | 3.96% |
| GMA GARCH(1,1) | 0 bps | 2.58% | 0.146 | -11.56% | 3.82% |
| GMA GARCH(1,1) | 10 bps | 2.41% | 0.102 | -12.02% | 3.83% |
| GMA GARCH(1,1) | 25 bps | 2.15% | 0.037 | -12.69% | 3.85% |
| GMA GARCH(1,1) | 50 bps | 1.72% | -0.071 | -14.11% | 3.88% |
| 200-day MA | 0 bps | 5.45% | 0.348 | -20.87% | 11.10% |
| Buy and hold | 0 bps | 6.48% | 0.316 | -56.47% | 19.24% |
| Risk-free | 0 bps | 2.08% | 0.000 | 0.00% | 0.14% |

**Research conclusion:** the GARCH GMA has a much smaller drawdown than buy-and-hold in this sample, but its return and Sharpe are materially lower than both buy-and-hold and the simple 200-day MA. The constant-volatility variant has negative Sharpe. At 25–50 bps, GARCH GMA's excess performance is weak. This is an implemented and tested algorithm, but it is **not recommended for production promotion** based on this live-period test. Retain it as a research benchmark / low-volatility overlay candidate, not as a standalone return-maximizing strategy.

The 2026-11-29 follow-up workflow adds a refresh of the SPY OHLC tail before rebuilding the live panel; the 2026-11-20 endpoint above is therefore the first successful live-panel run, not the final latest-data run. The RF tail remains an approximation until the daily French RF cache is refreshed.

### Latest refreshed live run — 2026-11-29

Follow-up workflow [46234777447](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46234777447) completed successfully after refreshing the raw SPY OHLC cache:
- 26 focused tests passed.
- Live SPY panel now extends through 2026-11-27 (7,019 daily observations, 1999-01-04 to 2026-11-27).
- Refreshed live results: constant-vol GMA 1.60% CAGR / -0.101 Sharpe / -21.44% MaxDD; GARCH GMA 2.59% / 0.148 / -11.56%; 200-day MA 5.45% / 0.348 / -20.87%; buy-and-hold 6.59% / 0.321 / -56.47%; risk-free 2.08%.
- GARCH GMA after 25 bps: 2.16% CAGR / 0.039 Sharpe / -12.69% MaxDD; at 50 bps: 1.73% / -0.069 / -14.11%.

The no-go production conclusion is unchanged: GARCH GMA is a lower-volatility / lower-drawdown overlay in this sample, not a return- or Sharpe-improving standalone strategy. The refreshed raw-price cache is current through 2026-11-27; the risk-free tail still uses the lagged TB3MS approximation after the French RF daily cache ends.


## Original-paper numerical replication targets — audited 2026-11-29

The primary PDF retained in the Library was inspected directly (printed pp. 51–55; PDF pp. 9–13). These are the exact reported targets for a reproduction harness. Values below are annualized percentage points unless noted.

### Table 1 — full sample, January 1926–March 2011

Each cell group is ordered by MA lag 20 / 200 / 250 days.

| Risk aversion | Metric | GMA (20 / 200 / 250) | Pure MA (20 / 200 / 250) | Fixed |
|---|---|---|---|---:|
| 4 | CE | 6.25 / 6.85 / 6.76 | 4.41 / 7.47 / 6.83 | 4.70 |
| 4 | Mean | 8.10 / 8.57 / 8.44 | 6.94 / 10.16 / 9.66 | 7.32 |
| 4 | Std | 9.61 / 9.28 / 9.18 | 11.26 / 11.58 / 11.90 | 11.44 |
| 4 | Sharpe | 0.63 / 0.70 / 0.69 | 0.43 / 0.70 / 0.64 | 0.46 |
| 4 | Drawdown | 42.53 / 32.29 / 25.37 | 47.02 / 40.85 / 56.32 | 67.13 |
| 7 | CE | 5.00 / 5.57 / 5.48 | 2.50 / 5.46 / 4.71 | 3.58 |
| 7 | Mean | 7.06 / 7.84 / 7.67 | 6.94 / 10.16 / 9.66 | 5.08 |
| 7 | Std | 7.67 / 8.05 / 7.90 | 11.26 / 11.58 / 11.90 | 6.54 |
| 7 | Sharpe | 0.65 / 0.71 / 0.71 | 0.43 / 0.70 / 0.64 | 0.46 |
| 7 | Drawdown | 29.06 / 24.36 / 18.93 | 47.02 / 40.85 / 56.32 | 44.33 |
| 10 | CE | 4.29 / 4.68 / 4.59 | 0.60 / 3.45 / 2.59 | 3.13 |
| 10 | Mean | 6.29 / 7.12 / 6.89 | 6.94 / 10.16 / 9.66 | 4.18 |
| 10 | Std | 6.33 / 6.99 / 6.78 | 11.26 / 11.58 / 11.90 | 4.58 |
| 10 | Sharpe | 0.66 / 0.72 / 0.71 | 0.43 / 0.70 / 0.64 | 0.46 |
| 10 | Drawdown | 20.29 / 17.94 / 14.90 | 47.02 / 40.85 / 56.32 | 31.87 |

The pure-MA rows are independent of risk aversion in portfolio weights; their CE values change with the utility penalty. The paper's CE definition is annualized portfolio mean minus gamma/2 times annualized portfolio variance. Sharpe uses excess mean over total-return volatility.

### Table 2 — conditional market-return diagnostics

| MA lag | Statistic | Buy | Sell | Unconditional |
|---|---|---:|---:|---:|
| 20 | Mean | 8.29 | 8.44 | 8.33 |
| 20 | Std | 14.70 | 22.23 | 18.19 |
| 20 | Skewness | -0.12 | 0.04 | -0.01 |
| 20 | Kurtosis | 13.46 | 18.06 | 20.01 |
| 200 | Mean | 12.27 | 0.72 | 8.33 |
| 200 | Std | 14.27 | 24.09 | 18.19 |
| 200 | Skewness | -0.27 | 0.13 | -0.01 |
| 200 | Kurtosis | 15.28 | 15.59 | 20.01 |
| 250 | Mean | 11.36 | 2.31 | 8.33 |
| 250 | Std | 14.55 | 24.01 | 18.19 |
| 250 | Skewness | -0.99 | 0.46 | -0.01 |
| 250 | Kurtosis | 27.66 | 12.60 | 20.01 |

### Table 3 — 2007–2009 crisis comparison

For gamma 4 / 7 / 10 respectively, GMA 200-day target values:

| Metric | Gamma 4 | Gamma 7 | Gamma 10 |
|---|---:|---:|---:|
| CE return | -8.51 | -6.11 | -4.46 |
| Mean | -7.95 | -5.55 | -4.00 |
| Std | 5.31 | 4.03 | 3.02 |
| Sharpe | -1.90 | -1.90 | -2.02 |
| Drawdown | 11.34 | 8.18 | 5.99 |

Fixed-rule CE targets are -36.39 / -20.51 / -14.16 for gamma 4 / 7 / 10. The paper's text says the crisis performance period begins July 10, 2007, while the Table 3 note says October 10, 2007; its bear-market table identifies October 10, 2007 as the peak. This source-internal date inconsistency must be resolved or reported explicitly; do not silently select one date.

### Table 4 — bear-market target chronology

For L=200 and gamma=10, the paper lists 15 bear markets:

| Peak | Trough | Price drawdown % | GMA CE % | Pure MA CE % | Fixed CE % |
|---|---|---:|---:|---:|---:|
| 1929-09-09 | 1932-06-02 | -86.99 | -4.50 | -8.22 | -15.14 |
| 1932-09-08 | 1933-02-28 | -40.81 | -6.97 | -35.03 | -23.93 |
| 1933-07-18 | 1935-03-15 | -34.68 | -4.71 | -40.34 | -4.45 |
| 1937-03-11 | 1942-04-29 | -60.39 | -3.53 | -8.45 | -2.04 |
| 1946-05-31 | 1949-06-14 | -30.84 | -2.44 | -3.62 | -0.27 |
| 1956-08-03 | 1957-10-23 | -22.22 | -4.19 | -4.65 | -1.87 |
| 1961-12-13 | 1962-06-27 | -28.00 | -10.39 | -10.39 | -13.21 |
| 1966-02-10 | 1966-10-10 | -22.38 | -8.44 | -8.44 | -6.99 |
| 1968-12-02 | 1970-05-27 | -35.85 | -4.46 | -4.48 | -4.20 |
| 1973-01-12 | 1974-10-04 | -48.35 | -3.82 | -4.95 | -7.06 |
| 1980-12-01 | 1982-08-13 | -27.02 | -1.00 | -3.55 | 0.42 |
| 1987-08-26 | 1987-12-07 | -33.67 | -19.26 | -66.02 | -36.22 |
| 1990-07-17 | 1990-10-12 | -20.04 | -23.75 | -34.78 | -18.47 |
| 2000-03-27 | 2002-10-10 | -49.01 | -3.43 | -7.41 | -5.87 |
| 2007-10-10 | 2009-03-10 | -56.21 | -4.46 | -9.42 | -14.16 |

### Replication gates derived from this audit

1. Compare the code's Table 1 outputs against every row above, not only the 200-day gamma-4 headline.
2. Report the full-sample moment estimates separately from the rolling GARCH conditional variance path. The paper states that long-term moments use all available data and conditional volatility uses rolling GARCH(1,1); the precise GARCH fitting window/refit schedule remains unspecified in the paper.
3. Build Table 2 directly from market return observations grouped by the prior-close MA signal; it is an important independent check on signal alignment and the price/total-return split.
4. Reproduce Table 3 twice if necessary using the two competing start dates (July 10 and October 10, 2007) and label them explicitly.
5. Reproduce Table 4 with the published peak/trough chronology and annualized CE calculation. Do not infer the paper's CE from the raw price drawdown.
6. Keep the public historical panel labelled as a proxy: it starts 1926-07-01, uses an early Dow-to-S&P splice, and reconstructs later daily dividends from monthly Shiller data. A mismatch against the paper is not evidence of a strategy-code defect until the data-vintage difference is isolated.

### 2026-11-29 Table 1 artifact audit — unresolved GMA collapse

The latest successful workflow artifact (`46234777447`, artifact `zhou-zhu-qiang-2012-gma-proxy-backtest`) exposes a material mismatch:

- For the 200-day, gamma=4 row, the proxy's full-sample unconstrained state weights are approximately sell=-0.1276 and buy=1.0595.
- The exact [0,1] constrained optimizer therefore selects sell=0 and buy=1, making GMA identical to pure MA. The same collapse occurs at gamma=4 for the 20- and 250-day windows.
- Published Table 1 does not show this equivalence: at gamma=4 and L=200, GMA mean/std are 8.57%/9.28%, while pure MA mean/std are 10.16%/11.58%.

This is not a cosmetic reporting issue. The proxy's constrained optimum does not reproduce the paper's GMA construction. The source's statement that leverage and short sales are not allowed does not, by itself, document the precise numerical constraint procedure used to transform the unconstrained first-order solution into the reported portfolio weights.

Do not silently change the optimizer or loosen the [0,1] constraint. Next diagnostic work must isolate, one at a time:

1. Whether the original authors apply the [0,1] constraint to the final portfolio weight, to the two GMA coefficients, or solve the constrained mean-variance problem directly.
2. Whether the full-sample unconditional moments use excess returns exactly as in equations (1), (9) and (10), and whether the risk-free rate is subtracted in both m1 and m2 in the empirical implementation.
3. Whether the GARCH conditional variance is estimated from one full-sample GARCH fit, an expanding fit, or a rolling fit. The paper only says GARCH(1,1) rolling estimates; the current 1,260-session window and 21-session refit are not source-specified.
4. Whether using the proxy panel's July 1926 start, Dow/S&P splice, and reconstructed dividend series changes the sign/magnitude of m1-m2 enough to explain the boundary solution.

The successful artifact's causal proxy results and live SPY results remain valid for their explicitly described inputs, but the full-sample GMA-vs-pure-MA comparison must be marked **not replicated** until this is resolved. The Table 1 target values above are benchmark values, not a claim that the current implementation has reproduced them.

### 2026-11-29 rolling-GARCH window sensitivity — result

Workflow [46267694314](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46267694314) passed focused tests, proxy rebuild, backtest, and the three-window sensitivity audit. For the 200-day / gamma-4 row, GMA remains identical to pure MA under 756-, 1,260-, and 1,890-session GARCH windows (refit every 21 sessions): 10.1701% annualized mean, 11.3736% volatility, 0.6075 Sharpe, -42.0216% MaxDD; sell exposure 0, buy exposure 1. The unconstrained fixed coefficient stays near -0.125 to -0.128 and the momentum coefficient near 1.181 to 1.187. This confirms the boundary solution is not driven by the chosen GARCH window. The fixed comparator remains approximately 6.15–6.19% mean, 7.32–7.41% volatility, 0.395 Sharpe, and -48.2% to -48.6% MaxDD.

Conclusion: stop varying the GARCH window as the primary explanation. Next isolate the exact paper constraint/parameterization and proxy-data moment construction. Keep the [0,1] state-exposure constraint intact until the primary source supports a different interpretation. This remains a proxy diagnostic, not a numerical replication.


### Primary-source constraint interpretation confirmed (2026-11-29)

The publisher-hosted primary article explicitly states that leverage and short sales are disallowed and that stock-index allocations must remain between 0% and 100% (Section 3, pp. 51–52; https://www.inderscience.com/filter.php?aid=46908). Thus the implementation's constraints on both realized signal-state weights, `w_sell` and `w_buy`, are supported by the source. Equations (4), (8), and (11) confirm the GMA parameterization and unconstrained quadratic optimum. The current exact box-constrained optimizer should not be loosened or replaced with coefficient-wise clipping.

The paper further specifies full-sample long-term moments, rolling GARCH(1,1) conditional variance, ex-dividend prices for MA signals, and dividend-inclusive strategy returns. Since 756/1,260/1,890-session GARCH windows all retain the same boundary solution, the next audit is the independent Table 2 conditional market-return statistics and the precise daily risk-free/dividend/price alignment. Table 1 remains not replicated; this stays sandbox-only.

### 2026-11-30 historical data-source investigation and corrected proxy audit

The detailed source investigation is recorded in [`docs/research/zhou_zhu_qiang_2012_data_source_audit_2026-11-30.md`](zhou_zhu_qiang_2012_data_source_audit_2026-11-30.md). Key conclusions:

- Schwert's daily series is Dow Jones Composite through 1928-01-03 and S&P Composite from 1928-01-04 through 1962-07-02; it is not one continuous S&P 500 series.
- Shiller's monthly dividends are interpolated from S&P four-quarter totals. Spreading these annualized monthly dividends evenly across daily sessions is an approximation, not exact daily cash dividends.
- The French daily factor series starts 1926-07-01 and its market return is the broad CRSP universe, not S&P 500. `FRENCH_MKT_TR` is kept as a comparison only.
- The historical market panel now spans 1926-01-02 to 2011-03-31 (22,590 rows). It contains 601 Dow-segment price observations and 21,989 S&P-segment observations. RF and French market series have 149 missing observations before 1926-07-01. The strategy's RF-dependent GMA sample therefore still begins in July 1926.
- The Table 2 unconditional row is calculated over the full market-return sample, independently of signal warm-up. Buy/sell returns remain paired to the prior-close signal. The paper defines log excess returns in Section 2, but Table 2's note does not explicitly state simple versus log; the diagnostic uses gross log total returns as the primary reading and checks simple-return sensitivity separately.

**Corrected Table 2 diagnostic** (gross log total returns; annualized mean/std in %, daily skew and ordinary kurtosis):

| MA lag | State | Proxy mean | Paper mean | Proxy std | Paper std | Proxy skew | Paper skew | Proxy kurtosis | Paper kurtosis |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 20 | Buy | 14.79 | 8.29 | 14.70 | 14.70 | -0.14 | -0.12 | 13.90 | 13.46 |
| 20 | Sell | 0.32 | 8.44 | 22.29 | 22.23 | -0.47 | 0.04 | 20.56 | 18.06 |
| 20 | All | 8.76 | 8.33 | 18.22 | 18.19 | -0.43 | -0.01 | 22.50 | 20.01 |
| 200 | Buy | 13.31 | 12.27 | 14.29 | 14.27 | -0.42 | -0.27 | 14.80 | 15.28 |
| 200 | Sell | -0.35 | 0.72 | 24.14 | 24.09 | -0.33 | 0.13 | 18.07 | 15.59 |
| 200 | All | 8.76 | 8.33 | 18.22 | 18.19 | -0.43 | -0.01 | 22.50 | 20.01 |
| 250 | Buy | 13.25 | 11.36 | 14.29 | 14.55 | -0.46 | -0.99 | 14.66 | 27.66 |
| 250 | Sell | -0.54 | 2.31 | 24.41 | 24.01 | -0.31 | 0.46 | 17.85 | 12.60 |
| 250 | All | 8.76 | 8.33 | 18.22 | 18.19 | -0.43 | -0.01 | 22.50 | 20.01 |

The simple-return unconditional sensitivity is 10.42% mean, 18.20% std, -0.07 skew and 20.70 kurtosis, versus the paper's 8.33%, 18.19%, -0.01 and 20.01. The gross-log interpretation is closer on mean; both have similar volatility. Neither fully reproduces the higher moments. The 200-day conditional standard deviations closely match, but the 20-day conditional means remain far from the paper.

**Updated Table 1 result:** the 200-day / gamma=4 constrained GMA still collapses to pure MA across GARCH windows of 756, 1,260 and 1,890 sessions. The unconstrained coefficients are approximately xi_fix=-0.153 to -0.156 and xi_mv=1.239 to 1.246, so the source-supported [0,1] state-weight bounds produce sell=0 / buy=1. The reconstructed 200-day pure-MA/GMA result is 10.44% mean, 11.47% std, 0.626 Sharpe and -42.02% MaxDD; the paper's pure-MA target is 10.16%, 11.58%, 0.70 and -40.85%. The 20-day pure-MA mean is 10.66% versus the paper's 6.94%, a materially larger mismatch.

**Volatility-method replacement retained:** the paper-style full-sample path uses rolling GARCH(1,1) conditional variance in the general GMA moment equations, replacing the interim constant-variance shortcut. Constant volatility remains a labelled diagnostic/control. The causal/tradable path uses `volatility_method="garch11"` with strictly prior observations. The 756/1,260/1,890-session windows and 21-session refit cadence are implementation sensitivity choices, not parameters specified by the paper.

Focused tests passed (33 tests) on workflow [46566066516](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46566066516), and the proxy-data rebuild passed. The earlier proxy-backtest and rolling-GARCH sensitivity jobs completed successfully on [46565746211](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46565746211); the repeat backtest on the corrected test commit was still running at the time of this update.

**Disposition:** keep this in `research/sandbox/`. Do not promote as a paper-exact S&P 500 replication until the licensed daily CRSP S&P 500 price and total-return series, and a documented Jan–Jun 1926 daily T-bill RF series, are reconciled.
