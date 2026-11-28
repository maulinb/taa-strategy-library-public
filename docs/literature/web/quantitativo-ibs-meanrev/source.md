# Quantitativo — "A Mean Reversion Strategy with 2.11 Sharpe" — source record

Practitioner source (Substack newsletter, quantitativo.com).
Captured: 2026-10-23 (text extract via page fetch; full-page PDF
capture pending a browser session).

- **Post:** "A Mean Reversion Strategy with 2.11 Sharpe"
  https://www.quantitativo.com/p/a-mean-reversion-strategy-with-211
  (published 2024-05-20T22:08:57Z; author "Quantitativo").
- **What it is:** the author verifies ("Never disdain to make a
  verification" — Poincaré) a mean-reversion strategy read on another
  blog, first on SPY, then ports it to QQQ with three extensions.

## Rules, verbatim from the post

- Compute the **rolling mean of High minus Low** over the **last 25 days**;
- Compute the **IBS indicator**: (Close − Low) / (High − Low);
- Compute a **lower band** as the **rolling High** over the **last 10 days**
  minus 2.5 × the rolling mean of High minus Low (first bullet);
- **Go long** whenever **SPY closes under the lower band** (3rd bullet),
  and **IBS is lower than 0.3**;
- **Close the trade** whenever the **SPY close is higher than yesterday's
  high**.

"The logic behind this trading strategy is that the market tends to
bounce back once it drops too low from its recent highs."

## Experiments (author's headline stats; stat tables are chart images)

1. **Original rules, SPY:** "Running the original rules precisely as
   described in the blog led to slightly worse results: 1.39 Sharpe,
   7.1% annual return from 1993–2024 (vs. 8.3% Buy&Hold), despite being
   invested only 18% of the time."
2. **Original rules, QQQ:** "much better results" — 14.6% annualized,
   1.83 Sharpe, −24.7% MaxDD ("~25% drawdown", "one and a half years"
   long, 20.0% exposure; stated in the regime-filter comparison).
3. **+ Market regime filter** (trade only when price > 300-SMA; 100%
   cash below): Sharpe 1.83 → 2.25, annualized 14.6% → 7.4%, MaxDD
   −24.7% → −11.7%, exposure 20.0% → 11.7%, avg drawdown −2.8% → −2.1%.
   ("I experimented a bit with the number of days in the SMA — 150,
   200, 300 — to find what works best. After tweaking a bit, I found
   that 300 was the best option.")
4. **+ Dynamic stop** (exit when close > yesterday's high OR close <
   300-SMA; regime filter abandoned): Sharpe 1.83 → 2.11, annualized
   14.6% → 13.0%, MaxDD −24.7% → −20.3%, MaxDD duration 535 days →
   <1 year. ("We could see this new condition as a dynamic stop loss.")
   Leverage variant (QLD) tried and abandoned (−29% MaxDD).
5. **Long&Short** ("simultaneously traded QQQ in bull markets and PSQ
   (the inverse ETF) in bear markets"; author's pick): 2.02 Sharpe,
   8.9% annualized, −13.3% MaxDD.

Author's verdict: "If I had to pick one, I would choose the Long&Short
variation." Also proposes combining the regime-filter variant with
other strategies to raise exposure.

## Notes for the builder

- Author: "At first, I tried to apply stop-losses. But they never quite
  worked. Whenever I used them, they would not only cut losers but also
  cut winners, making things worse."
- All stats are gross (no costs mentioned); execution timing (close vs
  next open) is unstated — our build uses library Convention A
  (next-day execution), labeled in the file docstring.
- Headline stat tables are images in the post; figures above are
  transcribed from the post's prose. The 2.02/2.25/2.11 Sharpes are the
  Sharpe of the invested return stream (verified by replication:
  invested-days Sharpe matches; all-days Sharpe is lower).
