# Clenow's Stocks on the Move, Tested Apart — source record

- **Post:** https://quanterlab.com/research/clenow-s-stocks-on-the-move-tested-apart-ten-years-after-the-book
- **Author:** Serhat Girgin, Quanter Lab
- **Published:** 2026-10-15
- **Captured:** 2026-10-18
- **Book source:** Andreas Clenow (2015), "Stocks on the Move" (book — no PDF; this post is the rule reference).

## What the page claims
- Faithful test of the book's rules on the S&P 500 **as it was each day**, 2006–2025, monthly checks, 0.1%/trade, dividends included.
- **Version A** (book's rules): $1 → $6.11 over 20 years; SPY $1 → $7.80. A: 12.0%/yr 2006–2014 (SPY 7.7%), 7.5%/yr 2015–2025 (SPY 13.4%). Sharpe A 0.57 vs SPY 0.61.
- Almost all pre-2015 outperformance came from **2008**: the market rule (buy new stocks only above SPY 200-day MA) kept A in cash (−0.5% vs SPY −36.8%).
- **Version B** (no market rule) did slightly worse than equal-weight RSP → stock picking did not beat owning all stocks.
- **Version C** (no smoothness): smoothness helped 2015–2021, cost a little since 2022.
- Verdict: the rules beat the market until 2014 on the back of 2008; since 2015 they lag. Documented negative for single-stock momentum.

## Our replication
- Sandbox: research/sandbox/sandbox_strategy_clenow.py
- Promoted: strategy_clenow.py (modes A/B/C)
- Validation (2015-10-30→2026-10-09): A 9.50%/0.54/−34.21%, B 12.23%/0.66/−30.57%, C 9.74%/0.54/−36.54% vs post 2015–2025 A 7.5%/0.57/−30%, B 9.9%/0.53, C 5.8%. Pattern + ordering match (price-only caveat).
