# GPMv: Generalized Protective Momentum Variant

- **URL:** https://dualmomentumsystems.com/strategies/gpmv
- **Authors:** Dual Momentum Systems
- **Captured:** 2026-10-17
- **PDF:** `paper-page.pdf` (in this folder)
- **Used by:** strategy_gpmv.py

## What the source claims

- Paper/site: Dual Momentum Systems (2022), "GPMv" - URL: dualmomentumsystems.com - Status: labeled reconstruction - What we implemented: GPM engine on long mutual-fund proxies; n_eff=n+1 (risk-on lean). - Our deviations: Source verified; exact tweak mechanics likely (proprietary site variant). - Validation: Ours 5.85%/0.6525/-16.84% (GPMv, 2010-11-01→2026-10-08) vs SPY B&H 11.85%/0.60/−50.7%, SPY-200D 9.79%/0.78/−24.4% (same window); no paper figure on file GPMv – Generalized Protective Momentum with Long-History Proxies (≈1990–2026) - Based on Keuning & Keller GPM, with DualMomentumSystems GPMv tweaks - Uses Vanguard/Fidelity/T. Rowe mutual funds as long-history proxies - Daily Price Drift + Monthly Rebalancing
