# Dual Momentum Allocation Between Physical Gold and Bitcoin

- **URL:** https://quantpedia.com/dual-momentum-allocation-between-physical-gold-and-bitcoin-digital-gold/
- **Authors:** Quantpedia
- **Captured:** 2026-10-17
- **PDF:** `paper-page.pdf` (in this folder)
- **Used by:** strategy_goldbtc_dualmom.py

## What the source claims

- Paper/site: Radovan Vojtko & Cyril Dujava (Quantpedia), "Dual Momentum Allocation Between Physical Gold and Bitcoin (Digital Gold)" (6 May 2026) - URL: https://quantpedia.com/dual-momentum-allocation-between-physical-gold-and-bitcoin-digital-gold/ - Status: implemented from the public rules as stated in the article (labeled reconstruction of a practitioner research note, not a peer-reviewed paper) - What we implemented: Antonacci-style dual momentum on GLD vs BTC-USD — weekly rebalance at Wednesday's close; relative momentum picks the stronger leg over the lookback; absolute filter sends the sleeve to cash when the winner's trailing return is negative; 8-week headline mode plus the 4/8/12-week signal-average composite with a 20% volatility cap. - Our deviations: D1: BTC data is BTC-USD d
