# Sectoral Intramonth Momentum Cycle

- **URL:** https://quantpedia.com/sectoral-intramonth-momentum-cycle/
- **Authors:** Quantpedia
- **Captured:** 2026-10-17
- **PDF:** `paper-page.pdf` (in this folder)
- **Used by:** strategy_intramonth.py

## What the source claims

- Post: Dujava, C. (Quantpedia, Aug 2026). "Sectoral Intramonth Momentum Cycle: Exploiting Turn-of-the-Month Patterns in Sector ETF Strategies". - URL: https://quantpedia.com/sectoral-intramonth-momentum-cycle/ - Status: RULE REPLICATION on the same universe and window. We implement the post's exact three-leg composite calendar; our sample runs Dec 1998 -> Oct 2026 (the post runs to Jun 2026). - What we implemented: intramonth - composite long-short (the post's "Strat2"): long top-3 / short bottom-3 sectors (trailing 252-day ranking), sequenced through the three legs below. The post's headline: 5.99% p.a., Sharpe 0.55. intramonth_neutral - composite market-neutral (the post's "Strat1-SPY"): long top-3 sectors / short SPY in equal notional, same three legs. Published: 3.77% p.a., Sharpe 0.5
