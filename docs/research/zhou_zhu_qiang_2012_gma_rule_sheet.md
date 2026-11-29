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

The builder creates three distinct fields: `ASSET_TR` (dividend-inclusive portfolio total-return index), `PRICE` (ex-dividend signal index), and `RF` (risk-free total-return index). The strategy code now accepts a separate `price_col`, so dividends do not leak into the MA signal. It also permits gaps in the signal-price series without dropping otherwise valid portfolio-return observations.

**Important limitations:** this is a best-available public-data proxy, not a CRSP-identical reproduction. The pre-1928 signal and equity-return history uses the Dow composite because that is the early portion of Schwert's daily series; the series switches to the S&P composite in 1928. A 200-session signal warm-up is imposed after that index-family switch. From July 1962 onward, daily dividends are reconstructed from Shiller's monthly dividend series and spread across that month's trading sessions. The daily RF series starts 1926-07-01, so the generated sample starts July 1926 rather than January 1926. These choices are explicit and must remain visible in every result table. The paper's exact S&P500/CRSP historical data source still requires licensed source verification if exact replication is the objective.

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
