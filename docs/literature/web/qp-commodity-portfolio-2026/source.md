# Commodity Portfolio Strategy for a Potential 2026 Inflationary and Supply Shock Regime

- **URL:** https://quantpedia.com/commodity-portfolio-strategy-for-a-potential-2026-inflationary-and-supply-shock-regime/
- **Authors:** David Mesicek, Junior Quant Analyst, Quantpedia
- **Published:** March 2026
- **Captured:** 2026-10-27
- **Text capture:** `article.md` (in this folder; full article text + transcribed results tables)
- **PDF:** `paper-page.pdf` (in this folder; text-rendered capture — no headless browser or PDF renderer was available in this environment, so the PDF is a paginated rendering of the captured article text, not a browser print-to-PDF)
- **Used by:** research/sandbox/sandbox_strategy_qpcommport.py (sandbox only, not promoted)

## What the source claims

- Paper/site: Quantpedia (2026), "Commodity Portfolio Strategy for a Potential 2026 Inflationary and Supply Shock Regime" - URL: https://quantpedia.com/commodity-portfolio-strategy-for-a-potential-2026-inflationary-and-supply-shock-regime/ - Status: RULE REPLICATION of a practitioner's published backtest (free Quantpedia research article with full methodology + results tables rendered as images). - What we implemented: the exact published rule. Universe = 10 single-commodity ETFs (CANE, CPER, CORN, GLD, PALL, PPLT, SLV, SOYB, USO, WHEAT). Three layers, all on a 12-month lookback: (a) cross-sectional momentum — rank by 12m return, hold top 3–4 equal-weight; (b) time-series MA filter — hold only ETFs above their moving average (24m best: 11.41% CAR / 0.63 Sharpe); (c) vol targeting — scale each ETF to a 10% vol target before ranking/construction. Published: EW benchmark 7.39% CAR / 0.48 Sharpe / −26.95% MaxDD; Top 3 16.17% / 0.72 / −31.41%; Top 4 15.72% / 0.76 / −26.30%; vol-targeted Top 2 8.68% / 0.90 / −11.85%; MA-24m 11.41% / 0.63 / −28.74%. Backtest window not stated in the text; our window scan identifies it as a ~10-year window starting late 2015 (best fit 2015-10-31 → 2026-02-27).

## Known article error (flagged, corrected in the build)

- The article lists the wheat ETF as "WHEAT". No such ticker exists. The Teucrium Wheat Fund trades as **WEAT** (NYSE Arca, inception 2011-09-19). Verified by web search 2026-10-27 and by a successful Yahoo Finance download of WEAT. The strategy maps role "WHEAT" → ticker "WEAT".

## Relationship to the sibling strategy (not a duplicate)

- strategy_commdualmom.py implements a different Quantpedia (2026) article — dual momentum over 4 commodity basket ETFs (DBA/DBB/DBE/DBP) with an absolute SMA veto. This article uses 10 single-commodity ETFs, no absolute SMA filter on the momentum modes, a standalone MA-filter mode, and a 10% vol-targeting layer. Variant/extension of the commodity-momentum family, not a duplicate.
