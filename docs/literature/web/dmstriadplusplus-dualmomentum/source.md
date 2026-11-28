# Triad

- **URL:** https://dualmomentumsystems.com/strategies/triad/
- **Authors:** Dual Momentum Systems
- **Captured:** 2026-10-17
- **PDF:** `paper-page.pdf` (in this folder)
- **Used by:** strategy_dmstriadplusplus.py

## What the source claims

- Paper/site: Dual Momentum Systems (Randy Harris) — "Triad" page (dualmomentumsystems.com/strategies/triad/, retrieved Oct 2026) and 2022-05-07 blog "TDL and the Triad Trio" (Smart Leverage spec). - Status: labeled reconstruction from public pages (no published paper; some construction detail withheld by DMS). - What we implemented: base Triad (30/35/35 sleeves; 6m selection; 8m trend; IEF fallback; 5pp guardrail reset) + Smart Leverage on the equity sleeve (triad_135 = 2x SSO, triad_plusplus = 3x UPRO = current "Triad 170"). - Deviations: VXUS currency-hedged sibling not modeled (A6); sleeve 1 gold-only before PDBC inception (Nov 2014). - Validation: Smart Leverage deployment matches DMS stats (~25% of months, 19 episodes, ~8mo avg); ++ mode 16.82% CAGR / -18.20% MaxDD vs DMS 17.7% / -17
