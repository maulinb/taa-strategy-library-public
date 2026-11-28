# Fragility Case Study: Dual Momentum GEM

- **URL:** https://blog.thinknewfound.com/2019/01/fragility-case-study-dual-momentum-gem/am
- **Authors:** Newfound Research
- **Captured:** 2026-10-17
- **PDF:** `paper-page.pdf` (in this folder)
- **Used by:** strategy_diversifieddm.py

## What the source claims

- Paper/site: Corey Hoffstein / Newfound Research, "Fragility Case Study: Dual Momentum GEM" (Jan 2019) - URL: https://blog.thinknewfound.com/2019/01/fragility-case-study-dual-momentum-gem/amp/ - Status: verified replication of the public spec - What we implemented: 7 equal sleeves, each Antonacci-style GEM (SPY vs EFA relative, BIL absolute filter → AGG) with lookback k = 6..12 months; sleeves reset to equal weight each January and drift within the year. - Our deviations: A1–A4 flagged in header (annual reset convention, BIL as T-bill proxy, strict >0 filter, month-end closes). - Validation: single-lookback sleeves validated vs Newfound's 2009–2018 window in main(); composite vs median-of-specs comparison printed.
