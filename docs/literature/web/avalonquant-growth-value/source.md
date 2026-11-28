# Source: AvalonQuant — "Can Growth-Value Style Selection Beat the S&P 500? I Ran the Numbers"

- URL: https://avalonquant.com/blog/2026/10/can-growth-value-style-selection-beat-the-sp-500-i-ran-the-numbers.html
- Published: 2026-10-08T00:52:53Z; Updated: 2026-10-11T00:16:34Z
- Captured: 2026-10-24 (text fetch; full-page PDF not capturable from this environment)
- Original paper cited: Barberis & Shleifer (2003), "Style Investing", Journal of Financial Economics.

## Rule as published (incomplete)

- Monthly rebalance; at the final trading session of each month, evaluate trailing
  momentum and allocate entirely to the leading style (growth vs value), provided
  the performance gap clears a "strict dominance threshold" to prevent whipsaws.
- Universe: TQQQ, UPRO, SPXL, TLT, GLD, SHY.
- Emergency exit: if the S&P 500 drops below its 200-day SMA, rotate out of equities
  into defensive safe havens (TLT and GLD).
- NOT disclosed: momentum lookback, dominance-threshold value, TLT-vs-GLD
  defensive split, cost assumptions beyond "calculation integrity" claims.

## Published numbers

- 2016-10-24 → 2026-10-06: CAGR 33.9%, Sharpe 1.07, MaxDD −34.0%, total +1727.8%
  ($10,000 → $182,780) vs SPY +324.5%. (The site's index page lists 29.5% / 0.97
  for the same strategy — unexplained discrepancy between the two pages.)
- OOS 2022-12-30 → 2026-10-05: 29.7%/yr, −28.2% MaxDD, return/drawdown 1.053
  vs SPY 22.2% / −18.8% (1.181) — lagged the benchmark risk-adjusted.
- Bear episodes: 2018Q4 −21.6% (SPY −19.2%); 2020 Feb–Mar −19.8% (SPY −33.7%);
  2022 −22.5% (SPY −24.5%).
- Author's own robustness audit FAILS: deflated Sharpe 0.61 (< 0.95 confidence —
  "may reflect selection luck"); not forward-verified, paper-trading in progress.

## Disposition

REJECTED 2026-10-24 (practitioner lane): rules not published + author's own
negative robustness + concept overlap with root strategy_valueboom.py and
strategy_tqqquptrend.py. See research/sandbox/REJECTED.md.
