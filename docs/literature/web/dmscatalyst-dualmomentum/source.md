# Catalyst

- **URL:** https://dualmomentumsystems.com/strategies/catalyst
- **Authors:** Dual Momentum Systems
- **Captured:** 2026-10-17
- **PDF:** `paper-page.pdf` (in this folder)
- **Used by:** strategy_dmscatalyst.py

## What the source claims

- Paper/site: Randy Harris / Dual Momentum Systems (2026), "Catalyst: Macro Regime ETF Strategy" - URL: https://dualmomentumsystems.com/strategies/catalyst - Status: verified replication - What we implemented: Monthly: growth=IWB vs 8m SMA; inflation=5Y breakeven vs 2% + 3m direction; 6-regime table -> XLE / XLE+QQQ / QQQ / SGOL+PDBC+DBMF / +CAOS / CAOS; 15% XLE circuit breaker (dormant); rebalance on regime change or 10pp dri - Our deviations: Real-ETF window from CAOS inception (2023); DMS 2003 start uses proxies. Breakeven via fredgraph.csv (FRED API unreliable). - Validation: Ours 21.99%/1.49/-14.34% (2023-04-03->2026-10-09) vs DMS 23.9%/-14.4% (May 2003->Oct 2026): MaxDD exact to 0.06pp; CAGR close despite 3.5Y vs 23Y window Created on Oct 9 2026 @author: maulin DMS CATALYST — Randy H
