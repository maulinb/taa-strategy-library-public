# Source: Evaluating Reversal Potential in Niche Alternative ETFs

- **Author:** David Belobrad, Junior Quant Analyst, Quantpedia
- **Date:** 23 February 2026
- **URL:** https://quantpedia.com/evaluating-reversal-potential-in-niche-alternative-etfs/
- **Captured:** 2026-10-27 (article text capture; no full-page PDF — no headless-browser PDF tool was available in the sandbox run; best-effort per the standing web-source rule)
- **Build:** `research/sandbox/sandbox_strategy_altrev.py` — verdict VERIFIED (see spec `docs/specs/altrev.md`)

## Claims (transcribed from the article's text tables)

Alternative ETFs (managed futures, merger arbitrage, buy-write) are thinly traded and hard to price in real time, so liquidity demand / hedging pressure pushes ETF prices away from NAV on sharp days; the dislocation mean-reverts the next day. Trade: short an ETF for one day when it closes at its trailing N-day maximum; long for one day when it closes at its trailing N-day minimum (N = 5 / 10 / 20). Multi-asset versions allocate capital equally across all assets signalling that day; the combined version runs both directions at once. Short positions' cost "is covered by allocating to BIL" (BIL = SPDR Bloomberg 1-3 Month T-Bill ETF).

Universe: DBMF (iMGP DBi Managed Futures, launched 2019-05-08), WTMF (WisdomTree Managed Futures, listed 2011-01-05), MNA (NYLI Merger Arbitrage, launched 2009-11-17), PBP (Invesco S&P 500 BuyWrite, began 2007-12-20). Data: EODHD. Single-asset results are shown as equity-curve figures only (no numeric tables); multi-asset results are text Tables 1–3 (see `article.txt`).

Published multi-asset numbers (CAR p.a. / vol p.a. / MaxDD / Sharpe / Calmar):
- Short on high: N=5: 8.94% / 6.89% / −12.65% / 1.28 / 0.71; N=10: 7.96% / 5.65% / −7.92% / 1.38 / 1.01; N=20: 6.15% / 4.94% / −7.37% / 1.23 / 0.84.
- Long on low: N=5: 14.55% / 9.22% / −21.31% / 1.52 / 0.68; N=10: 8.53% / 8.85% / −24.21% / 0.97 / 0.35; N=20: 4.67% / 8.32% / −24.15% / 0.59 / 0.19.
- Combined: N=5: 19.37% / 10.04% / −19.91% / 1.81 / 0.97; N=10: 14.63% / 9.58% / −19.91% / 1.47 / 0.73; N=20: 9.62% / 9.08% / −21.20% / 1.06 / 0.45.
- Benchmark (EW buy-and-hold of the four ETFs): 2.48% / 11.11% / −43.32% / 0.28 / 0.06.

## Caveats stated in the article

Analyses use end-of-day data (intraday volatility may bias results); the assets have low liquidity (trading larger amounts would likely erode the patterns; both long and short sides face execution challenges); high trade count means transaction costs would consume a substantial portion of profits. DBMF single-asset results are weaker than the others and are presented anyway to avoid selection bias.

## What is NOT in the article (inferred at build time, labelled in the build)

- Backtest window: unstated. Inferred as earliest asset inception (PBP, Dec 2007) → Feb 2026, confirmed by the benchmark match (see spec).
- Whether the N-day window includes the signal day: unstated. Read as trailing N closes incl. today (Donchian convention).
- Benchmark rebalancing: unstated. Read as monthly-rebalanced equal weight (matches published benchmark).
- Short/BIL mechanics: "the short cost is covered by allocating to BIL" is ambiguous. All three readings tested; BIL charged as a financing cost (−r_asset − r_BIL) fits best (see spec).
