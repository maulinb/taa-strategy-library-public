# Dual vs Single Momentum in Commodities

- **URL:** https://quantpedia.com/dual-vs-single-momentum-in-commodities-enhancing-risk-adjusted-returns-through-absolute-trend-filtering
- **Authors:** Quantpedia
- **Captured:** 2026-10-17
- **PDF:** `paper-page.pdf` (in this folder)
- **Used by:** strategy_commdualmom.py

## What the source claims

- Paper/site: Quantpedia (2026), "Dual vs. Single Momentum in Commodities: Enhancing Risk-Adjusted Returns through Absolute Trend Filtering" - URL: https://quantpedia.com/dual-vs-single-momentum-in-commodities-enhancing-risk-adjusted-returns-through-absolute-trend-filteringtering/ - Status: RULE REPLICATION of a practitioner's published backtest (free Quantpedia research article with full methodology + results tables). - What we implemented: the exact published rule. Universe = 4 commodity sector ETFs (DBA agriculture, DBB base metals, DBE energy, DBP precious metals). At each month-end, rank all 4 by X-month rate of change, select the top M, equally weight. Case B (dual): hold a selected asset only if its price is strictly greater than its X-month SMA (same X for momentum and SMA lookbacks — th
