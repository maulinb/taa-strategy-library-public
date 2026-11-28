# 4 New Strategies for December, Plus a New Version of Buy the Dip | BestFolio Blog

Source: https://bestfolio.app/blog/new-strategies-december-2026
Published: 2026-11-24 (updated 2026-11-24T13:40:06.060810)
Captured: 2026-11-24 (text fetch; full text as returned).
Note: only the HAA Simple Upgrade section is load-bearing for the
strategy_haasimpleupgrade.py build; the rest is captured for context.

---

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

## Sadek Diversified Momentum

Bill Sadek runs this relative-strength model in Portfolio Visualizer and calls it S2 in his own research. He shared the rules with me in November. At each month-end close it scores 14 stock and bond funds: US growth and core funds, a dividend fund, a low-volatility fund, 3 international funds and 4 US bond funds. The score is 40% of the 1-month return, 30% of the 3-month, 20% of the 6-month and 10% of the 9-month. It holds the best 4, with 53.3% in the best, then 26.7%, 13.3% and 6.7%. A pick that closes below the average of its last 6 month-end closes is swapped for T-bills.

I backtested it from February 1997: it shows 11.2% CAGR, a 0.77 Sharpe and a -24.6% worst drawdown. Its edge over the S&P 500 comes from the bear markets: in 2008 it gained 2.4% while the index lost 36.8%. I've kept its page plain about the rest. Half the portfolio sits in one fund and it only decides at month-ends, so its worst fall came in February and March 2020, when it moved into bonds just before they fell too. It trades about 44% of the portfolio each month, which matters in a taxable account. And several of the 14 funds track nearly the same thing, so the 4 picks are often only 1 or 2 bets.

## HAA-Gated Triplet

Baltassar, a BestFolio member, designed this one in October 2026 by putting 2 of the catalog's rules together. The Momentum-Correlation Triplet picks the holdings: from 10 assets it keeps those whose 3, 6 and 12-month momentum beats T-bills, takes the top 5 and holds the 3 that moved least alike over the past year, a third each. HAA's TIPS canary decides whether it invests at all. When TIPS momentum turns negative, everything goes to the better of intermediate Treasuries or T-bills.

I backtested it from January 1974: it shows 15.3% CAGR, a 0.98 Sharpe and a -22.6% worst drawdown, in 1990. It doesn't beat its parents, and its page says so. HAA's standard version did better over the same years, with 16.2% a year and a 1.07 Sharpe. What it offers is a different set of holdings: the Triplet's picks with HAA's crash switch on top. That's why I added it.

## HAA Simple Upgrade

Baltassar's second design starts from HAA Simple, which holds the S&P 500 when the TIPS canary and the index's own momentum are both positive, and the better of intermediate Treasuries or T-bills otherwise. The upgrade borrows BAA's 4 canaries: US, developed and emerging stocks, and US bonds. When HAA Simple holds the S&P 500 and all 4 canaries are positive, it holds whichever of the S&P 500, the Nasdaq-100 or emerging markets has the best average of its 3, 6 and 12-month returns.

I backtested it from January 1974 too: it shows 18.1% CAGR, a 0.94 Sharpe and a -31.7% worst drawdown. HAA Simple shows 13.8%, 0.86 and -20.1% over the same years. So the upgrade buys return more than efficiency: a slightly higher Sharpe, with a deeper worst fall.

## Olympus

Manuel Bravo, u/hillionman on r/LETFs, froze the rules of Olympus on 11 November 2026, after auditing his own backtesting engine. 70% sits in a 5-leg core of 3x Nasdaq-100 (TQQQ), US and international small-cap value, managed futures and gold, 20% each. The TQQQ leg is cut back to 20% whenever it reaches 40% of the core, and it moves to managed futures and gold while the Nasdaq-100's 20-day volatility is high. The other 30% is a tamer relative of the Buy the Dip Volatility Switch below. It never shorts.

I tested it on our engine before I asked him to list it. Backtested from October 1995, it shows 17.0% CAGR, a 0.85 Sharpe and a -35.9% worst drawdown, from October 2007 to October 2008. Most of the risk is the 3x Nasdaq exposure, and the author picked the Nasdaq-100 knowing it had done well: with 3x S&P 500 in its place, the edge over the S&P 500 is no longer statistically clear. The volatility filter buys a shallower drawdown, not a higher return. It's hurt most when stocks, managed futures and gold fall together.

## Buy the Dip, Volatility Switch version

Manuel Bravo also posted this version of Buy the Dip on r/LETFs, and it went live on 10 November. It keeps the RSI dip and overheat rules on the Nasdaq-100 and replaces the 200-day trend band with a switch on its 20-day volatility. While volatility is calm it holds a third each of TQQQ, managed futures and gold. Once volatility goes above 35%, it holds managed futures, gold and intermediate Treasuries until volatility falls back under 25%. And it buys only half the dip in TQQQ when volatility is already high.

I rebuilt it from his post. Backtested from October 1985, it shows 28.2% CAGR, a 1.02 Sharpe and a -64.7% worst drawdown. That fall is October 1987, and it's the number I'd read first. The result is also very sensitive to when trades fill, so treat the CAGR as an upper bound for anyone who can't trade at the close.

## Thanks

My thanks to Bill Sadek, Baltassar and Manuel Bravo for sharing their rules with me and letting me publish them. Which of these would you run next to what you hold now? And if you have a strategy you'd like to see tested, write to email@bestfolio.app.

Past performance does not guarantee future results. Backtested results are hypothetical and do not represent actual trading.

Written with the help of AI tools and reviewed before publication.

## Additional Details

- **Description:** The December batch is live: Bill Sadek's S2 momentum model, 2 HAA designs from a BestFolio member, and Olympus from r/LETFs, plus a volatility-switch version of Buy the Dip.
- **Published:** 2026-11-24
- **Updated:** 2026-11-24T13:40:06.060810

Chart: https://bestfolio.app/media/new-strategies-december-2026/release-dec-batch-cagr-worstfall-20261124.png (not captured as a file)
