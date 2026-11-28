# Global Navigator

- **URL:** https://dualmomentumsystems.com/strategies/global-navigator
- **Authors:** Dual Momentum Systems
- **Captured:** 2026-10-17
- **PDF:** `paper-page.pdf` (in this folder)
- **Used by:** strategy_dmsglobalnav.py

## What the source claims

- Paper/site: Randy Harris / Dual Momentum Systems (2026), "Global Navigator: Dual Momentum ETF Strategy" - URL: https://dualmomentumsystems.com/strategies/global-navigator - Status: verified replication - What we implemented: Monthly 25/25/50 1m/3m/6m momentum. Risk On if max(IWB,VXUS) > BIL; then IWB 100% or VXUS/DBEF 50-50 (drift). Risk Off: TDL - EDV first month then TLT if TLT momentum positive, else short duration LOCKED per episode. - Our deviations: Short-duration leg = BIL (BOXX only since 2023; same T-bill economics). Real-ETF window from VXUS/DBEF 2011; DMS 1980 start uses proxies. Base unleveraged only. - Validation: Ours 12.28%/0.89/-19.47% (2012-01-03->2026-10-09) vs DMS 13.9%/-23.1% (Jan 1980->Oct 2026): window-driven (ours misses 1980-2011); 42 intl months, 25 risk-off mont
