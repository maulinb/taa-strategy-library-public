# Algorithm Strat: Han–Liu–Xu–Zhou Sharpe Ratio Timing with Stop Loss and Re-entry

## Source and replication status

Han, Yufeng; Liu, Hong; Xu, Jing; Zhou, Guofu, *Sharpe Ratio Timing with Stop Loss and Reentry*, SSRN 5511318, November 2026 version. The full PDF is stored at `docs/literature/ssrn-5511318.pdf`; extracted text is `research/paper_text/ssrn-5511318.txt`.

The implementation follows the three S&P 500 strategies in Sections 4.1–4.2 and the five-year rolling parameter-selection design. The production data are Yahoo Finance `^GSPC` close levels plus Kenneth French daily RF. This is a public-data implementation; it is not certified as an exact reproduction of the paper's original index-vendor series or its published Table 2 results.

## Universe and data inputs

- Risky asset: S&P 500 price index, Yahoo Finance ticker `^GSPC`.
- Defensive asset: daily risk-free asset derived from the Kenneth French daily factor file.
- S&P 500 price cache: `data/ssrn_5511318_sp500_daily.parquet`, loaded through `ensure_cache()` and built by `data/pull_ssrn_5511318_sp500_daily.py`. It preserves the exact 1964-12-31 anchor close needed to construct the 1965 warm-up returns.
- RF cache: `data/french_rf_daily.parquet`, loaded through `ensure_cache("french_rf_daily.parquet")`. The existing builder is `data/pull_french_industry_daily.py`.
- The cache's `RF` column is in percent per day; production divides by 100 before use.
- Align price and RF observations by trading date and drop dates without both values.
- Price index must be strictly positive; RF simple returns must exceed -100%.

## Signal definitions

Let (P_d) be the S&P 500 close and (f_d) the daily simple risk-free return. Daily market log excess return is

[
x_d = log(P_d/P_{d-1}) - log(1+f_d).
]

Aggregate daily log excess returns by calendar month:

[
X_t = sum_{d in t} x_d.
]

At the start of month (t), calculate the trailing 12-month Sharpe statistic using only months (t-12,ldots,t-1):

[
SR_{t-1} = rac{operatorname{mean}(X_{t-12},ldots,X_{t-1})}
{operatorname{sd}(X_{t-12},ldots,X_{t-1})},
]

using sample standard deviation ((ddof=1)). The monthly gate is open when (SR_{t-1}>a).

For daily stop/re-entry, define (sigma_{t-1}) as the sample standard deviation of daily log excess returns in the prior calendar month. During month (t), track month-to-date cumulative market log excess return (C_{d,t}=sum_{j=1}^{d}x_{j,t}).

- Stop: while invested, exit when (C_{d,t}/sigma_{t-1}<b). Once stopped, remain in cash unless re-entry is enabled.
- Re-entry: after a stop on day (d_s), track recovery (R_{d_s,d,t}=sum_{j=d_s}^{d}x_{j,t}), including the stop day. Re-enter when (R_{d_s,d,t}/sigma_{t-1}ge c). Repeated stop/re-entry cycles are allowed.
- The month-to-date cumulative statistic continues to include market returns on days spent in cash; the recovery statistic is tracked separately.

## Parameter selection and rebalance schedule

- Monthly strategy grid: (ain{0.03,0.06,ldots,0.57}) (19 values).
- Stop strategy grid: monthly grid crossed with (bin{0,0.05,ldots,0.95}) (380 combinations).
- Stop/re-entry grid: stop grid crossed with (cin{0.02,0.04,ldots,0.38}) (7,220 combinations).
- Training: five calendar years immediately before each test block.
- Testing: next five calendar years; re-estimate parameters at each five-year boundary.
- Rank parameter sets by annualized Sharpe of monthly aggregated strategy log excess returns over the training interval; select the top three.
- Average the daily decision weights of those three parameter sets over the following test block.
- The first out-of-sample test block begins in January 1971, following the paper's 1966–1970 training period.

## Portfolio construction and execution

- Long-only binary allocation between S&P 500 and cash: weights are either (1,0) or (0,1) for each selected parameter set.
- Average the top three selected parameter sets, so production weights may be fractional in increments of one third.
- Decision weights are close-of-day weights. The production class returns unshifted (B_d); the repository base runner applies its single next-session execution lag.
- Do not apply an additional shift inside the strategy.
- The paper's empirical equations attribute the return to the same day's close-of-day state. That same-day series remains a research diagnostic in the sandbox and is not the production executable convention.

## Registered modes

| Mode | Paper variant | Gate | Stop | Re-entry |
|---|---|---:|---:|---:|
| `sharpe_stop_monthly` | Monthly Sharpe timing | Yes | No | No |
| `sharpe_stop` | Sharpe timing with stop | Yes | Yes | No |
| `sharpe_stop_reentry` | Sharpe timing with stop and re-entry | Yes | Yes | Yes |

All modes use the paper's threshold grids, five-year train/test blocks, top-three averaging, and January 1971 first test year.

## Validation targets and limitations

Paper Table 2 (January 1971–December 2023) reports:

| Variant | Annual mean excess | Annual volatility | Sharpe | Maximum drawdown |
|---|---:|---:|---:|---:|
| Buy and hold | 3.10% | 15.5% | 0.20 | -66% |
| Monthly Sharpe timing | 2.11% | 8.45% | 0.25 | -38% |
| Sharpe + stop | 1.26% | 2.67% | 0.47 | -9% |
| Sharpe + stop + re-entry | 2.06% | 3.61% | 0.57 | -15% |

These are paper reference values, not current local results. The paper's maximum-drawdown wealth convention and original daily S&P 500 source must be confirmed before declaring numerical parity. The strategy currently uses a price index and daily RF; dividends are not included in the S&P 500 price level.

## Code and tests

- Implementation: `strategy_sharpe_ratio_stop_reentry.py`
- Registry: `SHARPESTOP_MODE_REGISTRY`
- Focused tests: `tests/test_sharpe_ratio_stop_reentry.py`
- Research and same-day diagnostics: `research/sandbox/sandbox_strategy_ssrn5511318.py`
