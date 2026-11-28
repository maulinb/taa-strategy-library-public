# LT Gain 200

- **URL:** https://dualmomentumsystems.com/strategies/lt-gain-200
- **Authors:** Dual Momentum Systems
- **Captured:** 2026-10-17
- **PDF:** `paper-page.pdf` (in this folder)
- **Used by:** strategy_dmsltgain.py

## What the source claims

- Paper/site: Dual Momentum Systems (Randy Harris) — "LT Gain 200", "LT Gain 300", "LT Gain", "Triad 135" (Smart Leverage spec) pages, dualmomentumsystems.com; 2022-03 and 2024-04 reporting decks. - Status: labeled reconstruction from public pages/decks (no published paper; DMS withholds some construction detail). - What we implemented: 4 modes (15% trigger/12m cap older spec; 10% trigger/13m cap current spec); 25/25/50 1m/3m/6m weighted momentum IWB vs BIL; momentum-TDL defensive ladder; Smart Leverage state machine (arm on trigger drawdown, deploy on defensive->equity transition, spent-peak reset, deploy cap). - Deviations: momentum TDL for ALL modes (the yield-curve TDL was a documented 2-month interim, Mar-May 2022); BIL stands in for BOXX (Dec 2022 inception); TDL sign test on TLT wei
