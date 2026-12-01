# Richman (2026) Ternary Regime Allocation Framework (TRAF)

**Paper:** Peter Richman, “Beyond Binary: A Ternary Regime Framework for Tactical Asset Allocation,” SSRN 6683618 (May 8, 2026).  
**Implementation:** `research/sandbox/sandbox_strategy_richmanternary.py`  
**Regression tests:** `tests/test_richmanternary.py`  
**Status:** Implemented in research; rule verified against the full paper and the author's published replication code. **Not promoted to the production strategy library.** Published performance is not reproduced by either our implementation or the author's code on our panel.

## Paper rule

At each month-end, calculate two indicator slopes from the S&P 500 total-return index:

- EMA slope: 13-month exponential moving average, compared with its prior-month value.
- MACD histogram slope: standard MACD (12, 26, 9), histogram compared with its prior-month value.

Classify the month-end state:

| State | Condition | Allocation for the following month |
|---|---|---|
| Green | EMA and MACD histogram both rising | 100% S&P 500 total return |
| Red | EMA and MACD histogram both falling | 100% 3-month Treasury bills |
| Blue | Any disagreement, including a flat slope | Keep the previous allocation |

The month-end signal is applied to the next month's return. The Blue state is sticky: it does not create a third asset allocation. Initial allocation before the first signal is 100% equity, as an explicit implementation assumption because the paper is silent on the starting allocation.

The defensive monthly return is approximated by FRED TB3MS / 100 / 12. Equity total return is spliced from Shiller dividend data and S&P 500 price history before 1993, then SPY adjusted-close returns. The indicator inputs are the cumulative total-return index, consistent with the paper's use of adjusted VFINX prices.

## Implemented modes

- `ternary_ema13`: paper's base EMA length.
- `ternary_ema11` and `ternary_ema15`: sensitivity modes.

All modes retain MACD 12/26/9. Default transaction costs are zero (0 bps), matching the repository convention unless a source specifies otherwise.

## Replication audit

Paper Exhibit 1 reports, for Jan 1977–Feb 2026:

| Metric | Paper TRAF | Our EMA-13 run |
|---|---:|---:|
| CAGR | 11.21% | 10.64% |
| Volatility | 9.84% | 11.96% |
| Sharpe | 0.63 | 0.55 |
| Max drawdown | -14.15% | -24.18% |
| Ulcer Index | 2.84 | 6.90 |
| Annualized turnover | 64.2% | 97.6% |

The implemented regime counts are Green 286 / Red 71 / Blue 233, versus the paper's Green 281 / Red 77 / Blue 232. The classification rule was corrected to use the **slope** of the MACD histogram, not its sign.

The author's replication code is archived at `docs/literature/richman-6683618-replication-code.txt`. It implements the same slope rule and next-month timing. Running that code on our panel produced approximately 10.77% CAGR / 0.56 Sharpe / -24.18% MaxDD / 6.88 Ulcer Index. Thus the replication gap persists even with the author's code.

A concrete inconsistency remains: under the stated monthly rule, September 1987 is Blue and retains the equity allocation into October 1987, exposing the portfolio to the S&P 500's approximately -21.5% October return. That alone is incompatible with the paper's reported -14.15% maximum drawdown. The same-month variant that avoids this exposure uses information unavailable at the prior month-end and is look-ahead biased; it is not an acceptable fix.

**Conclusion:** the rule implementation is verified, but the paper's reported performance is not independently reproducible from the stated rule and available data. Do not tune timing or assumptions to force the published figures. Do not describe this as a validated replication.

## Validation and test coverage

Run the standalone research comparison from the repository root:

```bash
python research/sandbox/sandbox_strategy_richmanternary.py
```

Run the dedicated regression tests:

```bash
python -m pytest tests/test_richmanternary.py -q
```

The tests have been added but were not executed in this change (the connected runtime could not reach GitHub to obtain a runnable checkout). Run them in the repository environment before sign-off. They cover:
- the three registered EMA modes and fixed MACD parameters;
- Green / Red / Blue classification using both indicator slopes;
- sticky Blue allocation and next-month signal execution, with a controlled monthly panel.

The standalone smoke test compares the paper-window metrics, regime counts, turnover, and total-return benchmark. A data refresh (`RICHMANTERNARY_REFRESH=1`) can change measured results; rerun the smoke test and update this specification if the pinned panel changes.

## Promotion recommendation

Keep TRAF in research until the dedicated test is run in the repository environment and a reviewer signs off on the replication discrepancy. If promoted later, label it explicitly as **“paper-rule implementation; published results not reproduced”** and preserve this audit. Do not present it as a successful reproduction of the paper's reported 11.21% CAGR / -14.15% MaxDD.
