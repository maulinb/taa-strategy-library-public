# Donchian Breakout Strategy

- **URL:** https://quantifiedstrategies.substack.com/p/donchian-breakout-strategy
- **Authors:** Quantified Strategies
- **Captured:** 2026-10-17
- **PDF:** `paper-page.pdf` (in this folder)
- **Used by:** strategy_donchian_ma.py

## What the source claims

- Paper/site: Quantified Strategies (Substack), "Donchian Breakout Strategy" (2026-08-10). - URL: https://quantifiedstrategies.substack.com/p/donchian-breakout-strategy - Status: LABELED RECONSTRUCTION (NOT "verified replication"). The exact channel parameters and portfolio rules sit behind a paywall: the article reports only the backtest statistics (78 trades, 51% win ratio, profit factor 2.7, 7.5% CAGR, 72% exposure, -18% MaxDD, from 2004, monthly bars) on SPY/EFA/EEM/GLD/TLT/DBC. - What we implemented: classic Turtle-System-2-style Donchian on each asset -- LONG when the daily close breaks above the prior 55-day highest high; exit to flat when the close breaks below the prior 20-day lowest low. Equal-weight across the assets currently in a breakout (base mode); the filtered mode additio
