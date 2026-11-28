# SSRN 5511318 — Full-sample validation

**Paper:** Yufeng Han, Hong Liu, Jing Xu, and Guofu Zhou, “Sharpe Ratio Timing with Stop Loss and Reentry” (SSRN 5511318).

## Implementation and sample

- Daily S&P 500 index proxy: Yahoo Finance `^GSPC`; daily risk-free rate: Fama–French daily factors.
- Data span: 1966–2023; out-of-sample evaluation: January 1971–December 2023 (636 months).
- Five-year training windows, with parameter re-estimation every five years.
- Full parameter grid searched; top three training-Sharpe parameter sets averaged in each test window.
- Daily stop/re-entry decisions are made at the close and applied to the next session. The stop-day return is included in the recovery hurdle.
- Mean, volatility, and Sharpe are calculated from monthly aggregated log excess returns; maximum drawdown is calculated from daily compounded excess wealth.

## Table 2 comparison

| Strategy | Paper mean | Paper vol | Paper Sharpe | Paper max DD | Local mean | Local vol | Local Sharpe | Local max DD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Market | 3.10% | 15.50% | 0.20 | -66.0% | 3.20% | 15.48% | 0.207 | -65.85% |
| SRTiming | 2.11% | 8.45% | 0.25 | -38.0% | 1.69% | 8.45% | 0.200 | -35.45% |
| SRTiming + stop | 1.26% | 2.67% | 0.47 | -9.0% | 0.82% | 3.74% | 0.218 | -19.00% |
| SRTiming + stop + re-entry | 2.06% | 3.61% | 0.57 | -15.0% | 1.71% | 5.15% | 0.332 | -15.45% |

## Exposure and parameter diagnostics

- Months with any market exposure in the local run: SRTiming 322/636; stop 308/636; stop + re-entry 351/636.
- Median selected thresholds for the local stop + re-entry strategy, across fold-level top-three selections: (a=0.06, b=0.60, c=0.12).

## Interpretation and limitations

The market benchmark reproduces the paper closely, including volatility and maximum drawdown. The stop + re-entry variant also reproduces the paper's maximum drawdown closely (-15.45% versus -15.0%), but its local Sharpe is materially lower (0.332 versus 0.57).

The paper's daily stop/re-entry equations condition a day's return on cumulative performance through that day. With close-to-close daily data, same-day application is ambiguous and can introduce look-ahead. This implementation deliberately uses next-session execution instead. That timing convention can miss the stop-day loss and the recovery-day return that a same-day implementation would remove or capture. The local results are therefore a timing-correct reconstruction, not an exact numeric replication of the paper's daily execution convention.

The monthly-only SRTiming variant also enters the market in fewer months locally than the 365 months reported in the paper. This remains a signal/parameter-selection gap to investigate. Do not treat the local results as a validated exact reproduction.

## Run

From the repository root:

```bash
python research/sandbox/sandbox_strategy_ssrn5511318.py
```

The file has hard-coded defaults in `main()`; no command-line prompts are required. The strategy remains in the research sandbox and is not registered as a production algorithm.
