# Trading the Multi-Asset Drift Around U.S. Elections

- **URL:** https://quantpedia.com/trading-the-multi-asset-drift-around-u-s-elections/
- **Authors:** Quantpedia
- **Captured:** 2026-10-17
- **PDF:** `paper-page.pdf` (in this folder)
- **Used by:** strategy_electiondrift.py

## What the source claims

- Post: Dujava, C. (Quantpedia, Oct 7, 2026). "Trading the Multi-Asset Drift Around U.S. Elections". - URL: https://quantpedia.com/trading-the-multi-asset-drift-around-u-s-elections/ - Status: RULE REPLICATION on the same event set. We implement the post's exact 7-leg basket and D+1 short rule; our sample runs through Oct 2026 (the post runs to 2024; no federal election has occurred since, so the event set is identical: 13 elections, 9 with full 7-leg coverage). - What we implemented: electiondrift - equal-weight SHORT of the 7-leg basket on D+1 (first trading day after the election), flat (0) otherwise. The post's headline trade. electiondrift_d0long - equal-weight LONG of the same basket on D0 (election day). Documented in the post as the control arm (1.03% p.a., Sharpe 0.19); the post d
