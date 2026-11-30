# Han, Liu, Xu & Zhou (2026) — Sharpe Ratio Timing with Stop Loss and Reentry

## Source and version

- Authors: Yufeng Han, Hong Liu, Jing Xu, Guofu Zhou.
- SSRN: https://ssrn.com/abstract=5511318
- DOI: https://doi.org/10.2139/ssrn.5511318
- Repository PDF: `docs/literature/ssrn-5511318.pdf`
- Extracted text: `research/paper_text/ssrn-5511318.txt`
- Extracted version identifies itself as November 2026 and contains 64 pages. This rule sheet is based on that repository text, not the earlier 40-page 2025 version.

## Paper's three strategies

Let (r_{d,t}) be the daily **log excess return** on the market on trading day (d) of month (t). Let (r^c_{1,d,t}) be the cumulative daily log excess return from the first trading day of month (t) through day (d).

### 1. Monthly Sharpe-ratio timing

At the beginning of month (t), estimate the Sharpe ratio using the past 12 monthly log excess returns, ending in month (t-1). Invest in the market for month (t) if

[
SR_{t-1} > a,
]

otherwise remain in the risk-free asset. The strategy's monthly log excess return is the month's market log excess return when invested, and zero otherwise. The threshold (a) is estimated using the training sample.

### 2. Sharpe-ratio timing with stop

First apply the same monthly gate. While invested, monitor cumulative month-to-date daily log excess return. The strategy records the market's day-(d) log excess return only when

[
rac{r^c_{1,d,t}}{sigma_{t-1}} ge b,
]

and records zero otherwise. Here (sigma_t) is the sample standard deviation of daily log excess returns within month (t):

[
sigma_t^2 =
rac{sum_{d=1}^{D_t}(r_{d,t}-ar r_t)^2}{D_t-1}.
]

The stop threshold (b) is estimated using the training sample. Once stopped, the strategy remains out of the market for the rest of that month.

### 3. Sharpe-ratio timing with stop and reentry

Use the same monthly gate and stop rule. After a stop on day (d_s), continue to monitor cumulative log excess return from the stop day. Reenter when

[
rac{r^c_{d_s,d,t}}{sigma_{t-1}} ge c.
]

The paper permits repeated stop-and-reentry events within a month. A footnote reports a slightly weaker result when reentry is limited to once per month.

## Parameter estimation and walk-forward procedure

- Training window: five years.
- Test window: the following five years.
- Re-estimate thresholds recursively at each five-year boundary.
- Select the top three parameter sets by training-sample Sharpe ratio.
- The test-period strategy return is the average return of the three strategies associated with those parameter sets.
- Threshold grid (footnote 9):
  - (a in {0.03,0.06,ldots,0.57}): 19 values.
  - (b in {0,0.05,ldots,0.95}): 20 values.
  - (c in {0.02,0.04,ldots,0.38}): 19 values.
  - Full stop-and-reentry grid: (19 	imes 20 	imes 19 = 7,220) combinations.
  - The simple strategy only searches (a); the stop strategy searches ((a,b)); stop-and-reentry searches ((a,b,c)).

## Data and evaluation periods

- Main S&P 500 sample: daily returns January 1966–December 2023.
- First five years are used for training; OOS starts January 4, 1971 and ends December 2023.
- Robustness samples described in Section 4.2:
  - CRSP equal- and value-weighted market indices, January 1926–December 2024.
  - Fama-French industry portfolios and 25 size/book-to-market double-sorted portfolios, January 1927–December 2024.
  - 178 top-decile portfolios sorted by firm characteristics from Chen and Zimmermann (2022).
- Convert daily simple returns to log returns; subtract the daily risk-free rate to obtain daily log excess returns.
- Aggregate daily log excess returns within each month; estimate the monthly Sharpe signal from the trailing 12 monthly log excess returns.

## S&P 500 results reported in the paper

Section 5.1.1 / Table 2 reports:

| Strategy | Annual mean excess return | Annual volatility | Sharpe | Maximum drawdown |
|---|---:|---:|---:|---:|
| Buy and hold | 3.10% | 15.5% | 0.20 | -66% |
| Volatility timing | 0.36% | 9.47% | 0.04 | -59% |
| Sharpe-ratio timing | 2.11% | 8.45% | 0.25 | -38% |
| Sharpe timing + stop | 1.26% | 2.67% | 0.47 | -9% |
| Sharpe timing + stop + reentry | 2.06% | 3.61% | 0.57 | -15% |

The paper describes the volatility-timing benchmark as investing when the previous month's volatility is below a threshold and says the threshold parameters are estimated on rolling five-year training windows and updated every five years. The inspected text does not provide the volatility-threshold search grid or full selection details; do not invent those and claim an exact replication.

## CRSP robustness targets (Table 5)

The CRSP out-of-sample period is January 1931–December 2024. All quantities below are annualized; Max Draw is the paper's maximum drawdown.

| Strategy | VW mean | VW vol | VW Sharpe | VW MaxDD | EW mean | EW vol | EW Sharpe | EW MaxDD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Market | 6.57% | 18.3% | 0.36 | -77% | 17.0% | 23.9% | 0.71 | -70% |
| Volatility timing | 4.92% | 13.2% | 0.37 | -58% | 11.7% | 18.7% | 0.62 | -68% |
| Sharpe timing | 3.25% | 10.1% | 0.32 | -34% | 8.48% | 15.1% | 0.56 | -45% |
| Sharpe timing + stop | 1.98% | 4.25% | 0.47 | -12% | 6.59% | 8.09% | 0.81 | -15% |
| Sharpe timing + stop + reentry | 3.62% | 3.91% | 0.93 | -9% | 8.94% | 6.67% | 1.34 | -10% |

The paper also reports the minimum annualized monthly return for VW as -1.00% for stop-and-reentry versus -4.14% for the market, and for EW as -1.19% versus -3.80%. These are additional robustness targets, not results reproduced by the current Yahoo `^GSPC` implementation.

## Implementation in this repository

- Production strategy: `strategy_sharpe_ratio_stop_reentry.py` (three registered modes)
- Production tests: `tests/test_sharpe_ratio_stop_reentry.py`
- Research implementation and same-day diagnostics: `research/sandbox/sandbox_strategy_ssrn5511318.py`
- Research tests: `tests/test_ssrn5511318_sandbox.py`
- Backtest workflow: `.github/workflows/ssrn5511318-backtest.yml`
- Production data inputs: dedicated Yahoo `^GSPC` close cache `ssrn_5511318_sp500_daily.parquet` (built from 1964-12-30 and requiring the exact 1964-12-31 anchor) plus the existing `french_rf_daily.parquet` cache (RF in percent, divided by 100). This avoids the shared runner's default 1980+ price-panel start. It is a public-data S&P proxy, not a verified match to the paper's original S&P 500 return series or its CRSP robustness datasets.
- The sandbox downloader independently obtains the December 31, 1964 anchor close plus the full January–December 1965 lookback history. The production Algo loads the dedicated price cache and aligns it with the French RF cache. The scored paper sample begins January 1966; the first OOS test begins January 1971.
- The paper's equations (37)–(40) define same-day daily strategy returns after the close-of-day stop/reentry test. This convention is used for the paper-exact replication series. It is not executable at that same close without intraday information.
- The `Algo` implementation separately follows the repository's causal convention: close-of-day decisions are applied on the next session. The backtest reports both `PAPER_EXACT` and `CAUSAL_NEXT`; do not conflate them.
- The training selector uses the same-day paper return convention and rejects training windows containing incomplete signal-history months.
- The production class returns close-of-day decision weights; the base runner applies the single next-session execution lag. It does not shift weights internally.
- The stop statistic is month-to-date cumulative market log excess return, including days spent in cash after a stop. The re-entry recovery statistic is tracked separately from the stop day (inclusive). A regression test covers this distinction.
- Maximum drawdown is computed from cumulative daily **total-return wealth** (market log return while invested, risk-free log return while in cash). Section 5.1.1 defines maximal drawdown as the largest drop in price; it is not a drawdown of excess-return wealth. Monthly mean, volatility, and Sharpe continue to use monthly aggregated daily log excess returns.

## Remaining validation

1. Run the main-branch backtest and compare all three S&P strategies to Table 2.
2. Confirm the paper's S&P data series and whether Yahoo `^GSPC` close is sufficiently close; price-only versus total-return construction can materially affect results.
3. Determine whether the paper's maximum drawdown is calculated from excess wealth or total wealth.
4. Resolve the volatility-timing benchmark threshold calibration from an authoritative source or leave it explicitly unreplicated.
5. Add CRSP and French portfolio robustness only when the exact source series and return definitions are available.
6. Treat the production integration as a rule-faithful implementation, not a numerical replication, until paper-table parity and data-source deviations have been reviewed.

## Status

Full 64-page November 2026 text is present in the repository and the S&P sandbox implementation/tests are on `main`. The production Algo, three registry modes, dedicated 1964+ S&P cache builder, builder-grade spec, and focused production tests have been added. The implementation uses a Yahoo/French public-data proxy and remains a **rule reconstruction, not a verified numerical replication**; the focused GitHub Actions run and Table 2 comparison are pending. A regression fix now preserves month-to-date cumulative returns across cash days during stop/re-entry.

## 2026-11-29 implementation audit — monthly boundary convention

A boundary-timing issue was found in the shared daily state machine. In the causal execution convention, the next month's Sharpe gate must be set at the prior month's final close so the base runner applies it on the first session of the new month. That is correct for close-to-next-session weights. It is not correct to reuse that same weight series for the paper's same-day scoring convention: it would apply the next month's gate to the prior month's final return.

The state machine now has two explicit modes:
- **Causal next-session mode** (default): activate the next month's gate at the prior month's final close; the base runner's single lag applies it on the first session of the new month.
- **Paper-exact same-day mode**: activate the new gate at the first session of the new month, before that session's same-day stop/reentry test; retain the prior month's gate for the prior month's final return.

The walk-forward parameter selector now uses paper-exact month-gate timing when scoring the paper's same-day daily log-excess returns. Tradable weights retain causal next-session timing. A regression test verifies that the last trading day of month t uses month t's gate in the paper-exact series, while the causal close decision already carries month t+1's gate for next-session execution.

Commits on `main`:
- `36e6cc99f47a55b97a31464f3a34b72c597155bd` — separate paper-exact month-gate timing from causal execution.
- `31cabb7de82603a93bdb32dac09cf8d0b1f186d5` — add monthly-boundary regression test.
- `804ed8884becfb7838b0e8d078d7473796ce6941` — format the test to repository Ruff rules.

This corrects a timing mismatch in the paper-scoring path; it does not change the causal strategy's execution convention or claim Table 2 numerical replication. Await the focused Actions result before marking the fix validated.

## 2026-11-29 main-branch boundary fix and backtest result

The monthly gate timing was split into two explicit state-machine modes, with a regression test for the final trading day of a month. The paper-equation selector now scores the current month's gate from the first trading day of that month; the causal Algo path still sets the next month's gate at the prior close for next-session execution.

Focused validation completed successfully in Actions run [46227322553](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46227322553):
- 19 production and sandbox tests passed.
- Yahoo S&P 500 / French daily RF panel built.
- Rolling five-year walk-forward backtest completed and artifact uploaded.
- Ruff strict and Python syntax checks passed on the subsequent main commit.

The local proxy results are:

| Strategy | Paper Table 2 mean / vol / Sharpe / MaxDD | Local paper-equation mean / vol / Sharpe / MaxDD | Local causal-next mean / vol / Sharpe / MaxDD |
|---|---:|---:|---:|
| Market | 3.10% / 15.5% / 0.20 / -66% | 3.20% / 15.48% / 0.207 / -65.85% | — |
| Monthly Sharpe timing | 2.11% / 8.45% / 0.25 / -38% | 1.63% / 8.52% / 0.191 / -38.10% | 1.69% / 8.45% / 0.200 / -35.45% |
| Stop | 1.26% / 2.67% / 0.47 / -9% | 7.65% / 5.73% / 1.335 / -5.23% | 2.12% / 5.93% / 0.358 / -13.50% |
| Stop + reentry | 2.06% / 3.61% / 0.57 / -15% | 18.69% / 7.38% / 2.534 / -5.03% | 2.42% / 7.09% / 0.341 / -24.13% |

Interpretation:
- The market benchmark and monthly-only strategy are reasonably close on volatility and drawdown, but the monthly strategy's mean/Sharpe remain below the paper.
- The paper-equation same-day stop/reentry interpretation produces dramatically higher mean and Sharpe than the published table. It must not be treated as a validated numerical replication or a tradable result.
- The causal-next-session results are materially less inflated and closer in mean, but volatility, Sharpe and drawdown still do not match the paper. The Yahoo price proxy and unverified original S&P/RF source series remain material limitations.
- The remaining discrepancy requires a line-by-line interpretation of the paper's stop-day/reentry-day return attribution in Eqs. (37)–(40), plus verification of the original index/RF inputs. Do not tune thresholds or shift returns merely to force Table 2 parity.

The boundary fix is committed on `main`: code `36e6cc99f47a55b97a31464f3a34b72c597155bd`, regression test `31cabb7de82603a93bdb32dac09cf8d0b1f186d5`, formatting cleanup `d765145dcc74fa025d9fed8768ec385f5e1d29da`, and this audit update. The code/test changes are direct commits to `main`; no branch or PR was created.


## 2026-11-29 drawdown convention correction

The November 2026 paper's Section 5.1.1 explicitly defines maximal drawdown as the largest drop in price. The earlier sandbox runner incorrectly calculated this statistic from cumulative daily log **excess** returns. The runner now supplies daily total log returns for drawdown:
- Market buy-and-hold: S&P 500 log price return.
- Strategy while invested: S&P 500 log return.
- Strategy while in cash: daily log risk-free return.
- Causal-next-session results use the same total-return sleeve after shifting the close decision by one session.

Annualized mean, volatility, and Sharpe remain calculated from monthly aggregated daily log excess returns, as in the paper's signal and evaluation design. Focused tests now distinguish total-return drawdown from excess-return drawdown and verify the daily total/risk-free log-return helpers. This corrects the metric definition; Table 2 numerical parity remains pending the next hosted backtest and the public-data proxy comparison.
