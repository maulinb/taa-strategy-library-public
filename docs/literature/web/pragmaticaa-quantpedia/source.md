# Pragmatic Asset Allocation Model for Semi-Active Investors

- **URL:** https://quantpedia.com/pragmatic-asset-allocation-model-for-semi-active-investors
- **Authors:** Quantpedia
- **Captured:** 2026-10-17
- **PDF:** `paper-page.pdf` (in this folder)
- **Used by:** strategy_pragmatic_aa.py

## What the source claims

- Paper/site: Quantpedia, "Pragmatic Asset Allocation Model for Semi-Active Investors" (2023; Quantpedia own-research) - URL: https://quantpedia.com/pragmatic-asset-allocation-model-for-semi-active-investorss/?a=6080 - Status: implemented from the public rules as stated in the article (labeled reconstruction of a practitioner research note, not a peer-reviewed paper) - What we implemented: the full six-step stack — (1) 12M momentum top-2 of Nasdaq/ACWI/EM, (2) 12M-trend filter, (3) cash for omitted sleeves, (4) yield-curve gate (3M > 10Y -> defensive), (5) hedging portfolio (Gold/US10Y/Cash via steps 1-2) replacing cash, (6) quarterly stop-loss on equity holdings; 4-tranche execution (each 25% of capital, annual rebalance, 1-month signal-to-invest delay). - Our deviations: D1: ETF proxies f
