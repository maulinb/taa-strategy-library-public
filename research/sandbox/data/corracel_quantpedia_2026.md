# Source snapshot — Quantpedia "Correlation Acceleration" (Mesicek, 2026)

- URL: https://quantpedia.com/correlation-acceleration-detecting-market-stress-through-rising-etf-correlations/
- Author: David Mesicek, Junior Quant Analyst, Quantpedia
- Published: Nov 6, 2026 (captured Nov 6, 2026 by the daily sweep; page text
  fetched via the sweep's live read — no PDF exists, this is a blog post).
- Data source stated on the page: EODHD.com.
- Sandbox build: research/sandbox/sandbox_strategy_corraccel.py
- Pinned daily panel: research/sandbox/data/corracel_daily.csv

## Rule (verbatim substance)

Universe: nine US sector ETFs — XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY
(36 unique pairwise combinations). For every trading day, compute the rolling
Pearson correlation for all 36 ETF pairs using both a 20-day and a 60-day
lookback window. corr20 = average of all 36 pairwise 20-day correlations;
corr60 = same over 60 days. Trading condition: corr20 > X × corr60.
X tested = 1.00, 1.01, …, 1.25. Whenever the condition is satisfied at the
close of day t, the strategy opens a short SPY position beginning on the
following trading day (one-day delay prevents look-ahead bias). Maximum short
exposure is limited to -1 SPY and overlapping signals are not stacked. The
position is held for one trading day. Evaluated standalone and combined with
SPY Buy & Hold (combined_return = SPY_return + strategy_return).

Robustness: same idea tested at 10v60 and 60v252 windows; only 20v60 reported
in detail. Robust region X = 1.12–1.25. The article is explicit that rising
correlation does not imply a falling market (sectors can synchronize in
rallies too) and that the standalone short is a diagnostic — the overlay is
the strategy.

## Published results table (Sector 20 vs 60, one-day, SPY + hedge overlay)

| X | Performance (cumulative) | Max Drawdown | Volatility | Sharpe | Calmar |
| --- | --- | --- | --- | --- | --- |
| SPY | 823.00% | -55.08% | 18.94% | 0.52 | 0.15 |
| 1.00 | 118.30% | -30.53% | 11.23% | 0.31 | 0.09 |
| 1.01 | 142.44% | -35.95% | 11.93% | 0.33 | 0.09 |
| 1.02 | 230.41% | -35.17% | 12.56% | 0.41 | 0.13 |
| 1.03 | 216.68% | -36.30% | 13.14% | 0.39 | 0.12 |
| 1.04 | 270.84% | -30.28% | 13.51% | 0.42 | 0.16 |
| 1.05 | 331.55% | -27.96% | 14.53% | 0.44 | 0.20 |
| 1.06 | 416.85% | -30.88% | 14.95% | 0.48 | 0.20 |
| 1.07 | 360.63% | -38.61% | 15.37% | 0.44 | 0.15 |
| 1.08 | 300.75% | -42.06% | 15.63% | 0.40 | 0.12 |
| 1.09 | 334.05% | -43.40% | 15.93% | 0.42 | 0.13 |
| 1.10 | 385.94% | -49.76% | 16.31% | 0.44 | 0.12 |
| 1.11 | 523.92% | -38.87% | 16.60% | 0.49 | 0.18 |
| 1.12 | 681.36% | -39.05% | 16.72% | 0.53 | 0.20 |
| 1.13 | 879.38% | -37.71% | 16.84% | 0.58 | 0.23 |
| 1.14 | 783.77% | -39.78% | 17.02% | 0.55 | 0.21 |
| 1.15 | 923.97% | -39.44% | 17.17% | 0.58 | 0.23 |
| 1.16 | 916.88% | -39.69% | 17.30% | 0.58 | 0.22 |
| 1.17 | 1022.48% | -40.92% | 17.41% | 0.60 | 0.23 |
| 1.18 | 912.44% | -44.25% | 17.60% | 0.57 | 0.20 |
| 1.19 | 1030.36% | -43.43% | 17.65% | 0.59 | 0.21 |
| 1.20 | 935.86% | -44.25% | 17.73% | 0.57 | 0.20 |
| 1.21 | 713.37% | -49.00% | 17.90% | 0.52 | 0.16 |
| 1.22 | 747.17% | -51.64% | 17.99% | 0.52 | 0.16 |
| 1.23 | 729.66% | -49.68% | 18.07% | 0.52 | 0.16 |
| 1.24 | 776.16% | -49.68% | 18.13% | 0.53 | 0.17 |
| 1.25 | 840.78% | -48.11% | 18.18% | 0.54 | 0.18 |

Sample window: NOT stated on the page. The sandbox build pins it by the SPY
anchor: first signal date mid-March 1999 (60 trading days after the sector
ETFs' Dec 16, 1998 inception), end latest close — SPY cumulative total
return over 1999-03-15 → 2026-11-02 is 826.84% vs the published 823.00%.
No CAGR published; Sharpe convention unstated (the build uses arithmetic
mean daily return, rf=0 — see assumption A2 in the strategy file).
