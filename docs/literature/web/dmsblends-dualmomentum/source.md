# Permanent Portfolio DMS

- **URL:** https://dualmomentumsystems.com/strategies/permanent-portfolio-dms
- **Authors:** Dual Momentum Systems
- **Captured:** 2026-10-17
- **PDF:** `paper-page.pdf` (in this folder)
- **Used by:** strategy_dmsblends.py

## What the source claims

- Paper/site: Dual Momentum Systems (2026), "DMS Permanent Portfolio" - URL: https://dualmomentumsystems.com/strategies/permanent-portfolio-dms - Status: verified replication - What we implemented: 12.5% CLSE / 12.5% HFGM / 25% SGOL / 25% DBMF / 25% CAOS; annual rebalance + 15%/35% quadrant bands - Our deviations: Mode named permpor_dms; HFGM inception 2025 constrains window - Validation: Ours: 20.96% CAGR / 1.90 Sharpe / -7.08% MaxDD (2025-05-01 to 2026-10-09) vs DMS 10.0% / -10.9% (1980-2026, proxy histories); window too short for source validation - 2026-10-12 fix (audit): _run_component_daily_returns now applies shift(1) uniformly — every component run_daily_direct is Convention A (B_d[t] = weights decided at close t, unshifted), so the synthetic component price legs all carry the 1-da
