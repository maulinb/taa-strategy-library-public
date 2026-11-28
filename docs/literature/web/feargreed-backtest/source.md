# CNN Fear & Greed Index Strategy

- **URL:** https://backtest.substack.com/p/cnn-fear-greed-index-strategy-reddit
- **Authors:** Backtest
- **Captured:** 2026-10-17
- **PDF:** `paper-page.pdf` (in this folder)
- **Used by:** strategy_feargreed.py

## What the source claims

- Practitioner: backtest (Substack), "CNN Fear and Greed Index Strategy: Reddit Backtest Revisited" (~2026-10-01; revisits an August 30, 2024 Reddit post). - URL: https://backtest.substack.com/p/cnn-fear-greed-index-strategy-reddit - Status: RULE REPLICATION of a practitioner's published backtest post (NOT a peer-reviewed paper). The author rebuilt his original WealthLab run in Python and checked every trade against it; the post gives full trade statistics plus a data/rules appendix. - Source rules (trend): buy SPY at the next open after the CNN Fear & Greed Index closes at a 50-day high (ties included); sell at the next open after it closes at a 15-day low (ties included). One position at a time; cash when flat. No other filters. - Source rules (contrarian): buy SPY when F&G < 25, sell wh
