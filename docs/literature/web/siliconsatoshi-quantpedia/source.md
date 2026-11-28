# Silicon vs Satoshi: Tactical Asset Rotation Between Nasdaq-100 and Bitcoin

- **URL:** https://quantpedia.com/silicon-vs-satoshi-tactical-asset-rotation-between-nasdaq-100-and-bitcoin/
- **Authors:** Quantpedia
- **Captured:** 2026-10-17
- **PDF:** `paper-page.pdf` (in this folder)
- **Used by:** strategy_siliconsatoshi.py

## What the source claims

- Paper/site: Cyril Dujava (Quantpedia), "Silicon vs. Satoshi: Tactical Asset Rotation Between NASDAQ-100 and Bitcoin" (2 July 2026) - URL: https://quantpedia.com/silicon-vs-satoshi-tactical-asset-rotation-between-nasdaq-100-and-bitcoin/ - Status: implemented from the public rules as stated in the article (labeled reconstruction of a practitioner research note, not a peer-reviewed paper) - What we implemented: daily Donchian upper-channel breakout rotation between QQQ and BTC-USD with cash fallback; Variant A (equity priority) and Variant B (crypto priority); lookbacks 5/10/15/20/25/ 30/40/50 days; plus the paper's recommended 10/20/30-day signal average ensembles. - Our deviations: D1: Paper uses Bitfinex hourly BTC resampled to daily bars; we use BTC-USD daily closes from Yahoo Finance. 
