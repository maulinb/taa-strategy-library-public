# Zakamulin (2015) — Market Timing with a Robust Moving Average

**Paper:** Valeriy Zakamulin, “Market Timing with a Robust Moving Average,” SSRN 2612307 (May 2015; revised June 2015). The detailed derivation also appears in “Anatomy of Market Timing with Moving Averages,” SSRN 2585056.

## Paper rule

The paper rewrites common moving-average indicators as weighted averages of monthly price changes. It searches three weight shapes: convex EMA, concave EMA, and hump-shaped double-crossover. For each shape it tests 100 decay values, lambda 0.00–0.99, and windows k=4,...,18.

Robustness selection is performed by:
- 30 overlapping 10-year historical blocks, with 5-year overlap;
- 15 window lengths, k=4,...,18;
- Sharpe-ratio ranks for all 300 candidate weighting schemes within each block/window pair;
- median rank across 450 observations.

The winning rule is the convex EMA of price changes with lambda=0.87. The paper reports that it has the highest median and mean Sharpe across windows (median 0.53, mean 0.53), and its performance is robust to alternative block segmentation, Sortino ranking, and one-way transaction costs from 0% to 0.5%. The paper's sample is January 1860–December 2014, with 1857–2014 source data.

## Implemented trading rule

Module: `research/sandbox/zakamulin_robust_moving_average.py`

For k=4,...,18, compute the convex EMA indicator at each month-end:

`I_t(k) = sum(j=0..k-1, lambda^j * (P_(t-j)-P_(t-j-1))) / sum(j=0..k-1, lambda^j)`

with lambda=0.87. Invest in the market for the next month when I_t(k)>0; otherwise hold cash/risk-free. This is the paper's ΔEMA(k) rule. The strategy uses the current month-end price change and does not shift the indicator before forming the decision; the framework applies exactly one execution lag through AlgoResult.

Comparators:
- 12-month equal-weight price-change momentum;
- 12-month price-minus-SMA rule (linear price-change weights);
- buy-and-hold.

## Data and replication caveats

- Signal uses Shiller monthly S&P Composite price index P, not total-return prices, consistent with the paper's use of unadjusted prices in signal construction.
- Portfolio returns use a Shiller-derived total-return proxy: (P_t + D_t/12)/P_(t-1)-1, with D treated as annualized dividends. This differs from the paper's stitched Schwert/Goyal total-return series.
- Cash uses Shiller's annualized Rate divided by 1200; missing rates are set to zero. This is a transparent convenience proxy, not the paper's reconstructed pre-1920 commercial-paper-based bill rate.
- Shiller data are monthly and begin later than the paper's January 1857 data. The local run starts at the first valid Shiller total-return observation (nominally 1871), not the paper's 1860 backtest start.
- The paper's robustness selection used the full 1860–2014 sample. This implementation uses the published winning lambda=0.87 as a fixed literature parameter; it does not reselect lambda on the local sample.
- No transaction costs are applied in the current runner. The paper's robustness claim was checked at 0–0.5% one-way costs, but this code has not yet reproduced that sensitivity table.
- This is a paper-based implementation with public-data proxies, not a completed empirical replication. Do not promote or infer live profitability until results, data parity, and cost sensitivity are reviewed.

## Tests

Focused tests cover:
- exact convex EMA weights and rolling window;
- equal/linear comparator construction;
- future-perturbation causality;
- decision-date weights and the framework's single next-month execution lag.

Tests have been added but not executed locally in this environment. CI is currently not relied upon due suspected billing/queue constraints.
