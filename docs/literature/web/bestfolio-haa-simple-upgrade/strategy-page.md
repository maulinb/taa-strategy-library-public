# HAA Simple Upgrade Strategy by Baltassar | BestFolio

Source: https://bestfolio.app/strategies/haa-simple-upgrade
Captured: 2026-11-24 (text fetch; full free text as returned).
Note: the methodology paragraph truncates mid-formula at the paywall
boundary ("12 x 1-month + 4…"). Current signals / Signals tab require
Pro access and were not captured.

---

Important: BestFolio provides information for educational purposes only. Nothing on this site constitutes investment advice. Past performance does not guarantee future results.

At each month-end, score TIP and SPY on the sum of their 1, 3, 6 and 12-month returns. Backtest max drawdown: -31.6%.

## Strategy & methodology

At each month-end, score TIP and SPY on the sum of their 1, 3, 6 and 12-month returns; TIP or SPY not above zero: hold the better of IEF and BIL on the same score; Otherwise check BAA's canaries SPY, IEFA, IEMG and AGG on 12 x 1-month + 4…

Strategy type: Tactical asset allocation

Rebalance frequency: Monthly

Original publication:

2026-10; results after that are out-of-sample for the original research. All results are backtest simulations.

Data through: Backtest data through 2026-11-23.

Simulated history

**Stand-in funds and until when (3)**

- EEM: VEIEX before Apr 14, 2003
- IEF: VFITX before Jul 26, 2002
- SPY: VFINX before Jan 29, 1993

Before these dates the backtest uses a stand-in, not the fund itself, so the results over those stretches show how the rules would have behaved, not what the fund returned.

**Research data and disclosures**

At each month-end, score TIP and SPY on the sum of their 1, 3, 6 and 12-month returns. Backtest max drawdown: -31.6%. This is a tactical asset allocation strategy. BestFolio supplies the public rule or approach and backtest context; current signals, allocations, and paid interactive data remain restricted to Pro access. Users review the published signal and place any resulting trades in their own brokerage. Displayed returns remain hypothetical and do not represent a customer's brokerage record. The facts above show how current the data is.

BestFolio supplies

The monthly signal email and this strategy page; current signals and email alerts require Pro access.

Customer action

Review the published signal and place any required trades in your own brokerage. BestFolio does not execute orders.

Costs and exclusions

Backtests are net of a modeled one-way transaction cost (10 bps, scaled up to 3x under stress); taxes, fund-expense drift, or market impact are not modeled. No tax, no slippage beyond the stated cost.

Published result: Engine drift-until-flip-v1, data version 3780ef08, published 2026-11-09

## Is HAA Simple Upgrade still working in 2026?

HAA Simple Upgrade returned 19.7% over the trailing 12 months and 64.8% over 36 months through 2026-11-23, compared with a full-backtest annualized return of 18.1%. Its full-backtest maximum drawdown was -31.6%. The full sample contains 13315 daily NAV observations from 1974-01-31. These are model results, not investor account returns or a promise. As of 2026-11-23 it is -11.2% below its high-water mark of 2026-06-22, 5 months ago, and its longest run below a previous high was 3.5 years. Recent returns do not establish that the strategy will keep working.

*HAA Simple Upgrade, USD model NAV. Trailing returns are cumulative; CAGR is annualized. All drawdowns use daily closes.*

| Period | Return | CAGR | Max drawdown | Observations | Dates |
| --- | --- | --- | --- | --- | --- |
| Trailing 12 months | 19.7% | Not annualized | -15.2% | 252 | 2025-11-21 to 2026-11-23 |
| Trailing 36 months | 64.8% | Not annualized | -15.2% | 753 | 2023-11-22 to 2026-11-23 |
| Full backtest | 658020.4% | 18.1% | -31.6% | 13315 | 1974-01-31 to 2026-11-23 |

Last verified Nov 23, 2026

**Common questions about these results**

### Are these live investor returns?

No. These are the latest model NAV results from the published backtest. A recent date alone does not make a result an independently observed live record. Investor costs, taxes and execution can differ.

### Why can a strategy lag for a year?

A tactical model can hold defensive assets during a rally or change positions during reversals. A short window can differ substantially from its full history. Compare cumulative returns over matching dates and inspect drawdowns as well.

### How long has it spent below a previous high?

Its last high-water mark was 2026-06-22, 5 months before 2026-11-23, and it is -11.2% below that level now. The longest run below a previous high in the full backtest was 3.5 years. Recovering from a drawdown can take years, and a strong trailing return does not mean a past high has been regained.

### Where can I check the signals behind these results?

The Signals tab on this page lists each dated model decision for the selected variant; for Pro strategies they are visible to Pro members. The methodology page explains the backtest assumptions.

## Related strategies

- HAA (Hybrid Asset Allocation) by Wouter J. Keller & Jan Willem Keuning Sharpe 1.07
- HAA-Gated Triplet by Baltassar Sharpe 0.98
- DAA (Defensive Asset Allocation) by Wouter J. Keller & Jan Willem Keuning Sharpe 0.97
- BAA (Bold Asset Allocation) by Wouter J. Keller Sharpe 0.94

## Related research

- 4 New Strategies for December, Plus a New Version of Buy the Dip (https://bestfolio.app/blog/new-strategies-december-2026)

## Additional Details

- **Description:** HAA Simple with one upgrade. The TIPS canary and SPY's own momentum decide between SPY and the better of intermediate Treasuries or T-bills, as in HAA Simple. When it holds SPY and BAA's four canaries (US, developed, emerging stocks and US bonds) all have positive momentum, it holds whichever of SPY, the Nasdaq-100 or emerging markets has the best 3/6/12-month momentum. Designed by Baltassar, a BestFolio member.
