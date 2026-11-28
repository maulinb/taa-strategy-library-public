# Short-Term Correlated Stress Reversal Trading

- **URL:** https://quantpedia.com/short-term-correlated-stress-reversal-trading/
- **Authors:** Quantpedia
- **Captured:** 2026-10-17
- **PDF:** `paper-page.pdf` (in this folder)
- **Used by:** strategy_stressreversal.py

## What the source claims

- Paper/site: Quantpedia original research, "Short-Term Correlated Stress Reversal Trading" by Cyril Dujava (Quant Analyst, Quantpedia), published April 2025. URL: https://quantpedia.com/short-term-correlated-stress-reversal-trading/ - Status: verified (rules and numbers read directly from the article text + performance tables, Oct 2026). - What we implemented: daily 1-day reversal. A stress day is a simultaneous one-day decline in two risk-on assets, or a one-day decline in one risk-on asset paired with a rally in the risk-off asset (IEF), beyond a parametric threshold. On the close of a stress day, go long SPY; liquidate at the next day's close. The composite (paper's final strategy) averages the SPY 1-day returns of the three IEF-pair legs (IEF+/GLD-, IEF+/USO-, IEF+/SPY-) at 0% thresho
