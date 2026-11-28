# DelphiAlpha — "How Market Feedback Loops Affect Alpha"

- URL: https://delphicalpha.substack.com/p/research-how-market-feedback-loops
- Published: 2026-10-13 (DelphiAlpha Substack, practitioner newsletter, not peer-reviewed)
- Captured: 2026-10-23 (text capture from the public post; no PDF — Substack)
- Build: research/sandbox/sandbox_strategy_feedbackfilter.py

## Spec as stated in the post (load-bearing excerpts)

Definitions:
- **Strong trend:** 20-day return large relative to the asset's own volatility. (No numeric cutoff stated.)
- **Push:** a week in which the price moved further in the trend's direction. Otherwise a **pause**.
- **Low liquidity:** the average of two ranks, price impact per dollar traded and daily range, each against the asset's previous year, is in the top third.

The filter: "each week, set to zero any position whose price moved further in its direction over the past week under low liquidity. Everything else is unchanged." Applied to three strategies, "all weekly with 10 bps round-trip costs":
- 20-day momentum;
- multi-lookback momentum (20, 60, 120, 250 days), volatility-scaled;
- moving-average crossover at three speeds, volatility-scaled.

"Without the filter, the volatility-scaled strategies have net Sharpe ratios of 0.2 to 0.5."

Sample: "The sample is 27 ETFs and 500 stocks from 2006, 48 futures from 2008 and 15 cryptocurrencies from 2018." Stocks are **current S&P 500 members** (author-disclosed, closing limitations paragraph). Sample window 2006–2026.

## Published results

- Stocks: filter better for all three strategies (t = 1.5 to 2.4), positive in 14 to 17 of 20 years and both halves. Net Sharpe 0.34 → 0.49 (multi-lookback), 0.21 → 0.35 (crossover). No CAGR or MaxDD published for the base strategies.
- ETFs: no clear effect (t = −0.1 to 0.9). Futures/currencies: worse (multi-lookback loses 0.7%/yr in futures, t = −2.4). Crypto: positive, t < 1.3, under five years.
- Mechanism: next-week shortfall after a push under low liquidity ≈ 36–41 bps per five days in ETFs and stocks vs ~7 bps in futures; after 20 days the relative shortfall is 29 bps (ETFs), 24 (futures), 33 (stocks). Regression interaction of push × low liquidity negative in all four asset classes (t = −2.0 to −3.1), robust across "all 45 cutoff choices" in ETFs, futures and stocks.
- Author caveats: twelve comparisons were made, so single t-statistics near 2 should be read with care; positioning data are weekly/twice-monthly; liquidity estimated from daily data, not quoted spreads.

## What the post does NOT specify

- Portfolio construction for the base strategies: no decile/quintile breadth, no per-name sizing rule beyond "volatility-scaled", no vol target, no numeric strong-trend threshold, no rebalance weekday.
- The author's companion construction post ("Daily Long/Short Trend Following: Parameters, Asset Classes, and Universe Depth", 2026-07-21) is paywalled; checked 2026-10-23, not accessible.

## Our second-look audit (2026-10-23)

See the SOURCE section of sandbox_strategy_feedbackfilter.py: no coding bug found; level gap attributed to window (ours 2016–2026 only), PIT vs current-members universe, and construction freedom; mechanism replicates at ~half strength (18.7 bps shortfall).
