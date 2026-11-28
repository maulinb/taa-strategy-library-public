# BestFolio blog — "4 New Strategies for December, Plus a New Version of Buy the Dip" (HAA Simple Upgrade section)

Captured 2026-11-24 from
https://bestfolio.app/blog/new-strategies-december-2026
(published 2026-11-24). This file holds ONLY the HAA Simple Upgrade
section of the December-batch announcement (the full post covers five
strategies; the other four are not part of this build).

The December batch is live. I added 4 new strategies and a new version of one that's already in the catalog. 2 were designed by a BestFolio member, 1 is the momentum model a long-time member uses in his own research, and 2 come from the same author on r/LETFs.

The numbers below come from our own production backtests, the same ones the strategy pages show, and I haven't adjusted anything. Sharpe is measured above cash (T-bills), as on every strategy page.

| Strategy (variant) | CAGR (%) | Sharpe ratio | Worst drawdown (%) | Backtest start (year) |
| --- | --- | --- | --- | --- |
| Sadek Diversified Momentum | 11.2% | 0.77 | -24.6% | 1997 |
| HAA-Gated Triplet | 15.3% | 0.98 | -22.6% | 1974 |
| HAA Simple Upgrade | 18.1% | 0.94 | -31.7% | 1974 |
| Olympus | 17.0% | 0.85 | -35.9% | 1995 |
| Buy the Dip (Volatility Switch) | 28.2% | 1.02 | -64.7% | 1985 |

The start dates differ by more than 20 years, so I'd compare the rows with care. A backtest from 1974 has lived through the 1970s inflation and the 1987 crash. One from 1997 has not. The last 2 rows carry 3x Nasdaq-100 exposure, and their worst drawdowns show it.

## HAA Simple Upgrade

Baltassar's second design starts from HAA Simple, which holds the S&P 500 when the TIPS canary and the index's own momentum are both positive, and the better of intermediate Treasuries or T-bills otherwise. The upgrade borrows BAA's 4 canaries: US, developed and emerging stocks, and US bonds. When HAA Simple holds the S&P 500 and all 4 canaries are positive, it holds whichever of the S&P 500, the Nasdaq-100 or emerging markets has the best average of its 3, 6 and 12-month returns.

I backtested it from January 1974 too: it shows 18.1% CAGR, a 0.94 Sharpe and a -31.7% worst drawdown. HAA Simple shows 13.8%, 0.86 and -20.1% over the same years. So the upgrade buys return more than efficiency: a slightly higher Sharpe, with a deeper worst fall.

[The rest of the post covers Sadek Diversified Momentum, HAA-Gated Triplet, Olympus and Buy the Dip (Volatility Switch), plus thanks to Bill Sadek, Baltassar and Manuel Bravo.]

Past performance does not guarantee future results. Backtested results are hypothetical and do not represent actual trading.

Written with the help of AI tools and reviewed before publication.

- **Published:** 2026-11-24
- **Updated:** 2026-11-24T13:40:06.060810
