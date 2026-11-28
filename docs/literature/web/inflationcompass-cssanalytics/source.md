# The Inflation Compass Model

- **URL:** https://cssanalytics.wordpress.com/2026/07/27/the-inflation-compass-model/
- **Authors:** David Varadi / CSS Analytics
- **Captured:** 2026-10-17
- **PDF:** `paper-page.pdf` (in this folder)
- **Used by:** strategy_inflationcompass.py

## What the source claims

- Paper/site: David Varadi (CSS Analytics) (2026), "The Inflation Compass Model" - URL: https://cssanalytics.wordpress.com/2026/07/27/the-inflation-compass-model/ - Local PDF: docs/literature/priority/cssanalytics-inflation-compass-2026.pdf - Status: verified replication - What we implemented: Growth (SPY>200d) × inflation (breakeven>2% + momentum); 4 regimes → XLE / XLK / XLU / 50-50 XLP+IEF. - Our deviations: None (fully specified per Varadi's post); pre-2003 trailing-CPI gauge per the card. - AUDIT FIX 2026-10-15: CPI lookahead fixed — CPIAUCSL YoY shifted +1m14d so each observation enters the gauge only after its BLS release (mid-following-month). Prior validation figures predate this fix. - Validation: Ours 21.51%/1.1043/-23.75% (2003-05-14→2026-10-08); Sep2026 ours -5.95% vs Scoreboa
