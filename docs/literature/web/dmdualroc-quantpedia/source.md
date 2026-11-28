# Active Dual Momentum GTAA Strategy

- **URL:** https://quantpedia.com/active-dual-momentum-gtaa-strategy/
- **Authors:** Quantpedia
- **Captured:** 2026-10-17
- **PDF:** `paper-page.pdf` (in this folder)
- **Used by:** strategy_dmdualroc.py

## What the source claims

- Paper/site: Quantpedia article #6080, "Active Dual Momentum GTAA" (author attributed as Beluska, 2026, per secondary research notes). - URL: https://quantpedia.com (article id 6080; rules reproduced from secondary research notes: https://github.com/johngavin/historical/issues/414) - Status: labeled reconstruction (rules implemented from the published summary; full article text not independently verified) - What we implemented: 9-ETF universe (SHY, IEF, UUP, GLD, USO, SPY, EFA, QQQ, EEM); two sub-strategies — 10-week RoC top-3 and 25-week RoC top-3, each equal-weighted 1/3 per pick, combined 50/50; absolute-momentum filter (only positive-RoC names held, residual to cash); weekly rebalance on Wednesday's close. - Our deviations: cash leg = BIL (1-3m T-bills; article says "implicit cash leg
