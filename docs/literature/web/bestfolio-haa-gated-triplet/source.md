# BestFolio source capture — HAA-Gated Triplet

- Page: https://bestfolio.app/strategies/haa-gated-triplet
- Variant: standard (only one variant listed)
- Author: Baltassar
- Original publication: October 2026; page lists the strategy as published November 23, 2026.
- Accessed: 2026-11-29.

## Rule text captured from public methodology

At each month-end, score TIP on the sum of its 1, 3, 6 and 12-month returns. If TIP's score is not positive, hold 100% of the better of IEF and BIL on the same score. Otherwise score the ten assets on average 3/6/12-month momentum, retain those beating T-bills, take the top five, then hold the three least correlated with one another, one-third each.

The ten sleeves are US large caps, Nasdaq-100, US small caps, US real estate, intermediate Treasuries, long Treasuries, developed equities, emerging equities, commodities and gold.

## Historical stand-ins listed on the strategy page

- PDBC: DBC before 2014-11-07.
- IEFA: EFA before 2012-10-24.
- VNQ: VGSIX before 2004-09-29.
- EEM: VEIEX before 2003-04-14.
- TLT: VUSTX before 2002-07-26.
- IEF: VFITX before 2002-07-26.
- VNQ: FRESX before 2004-09-29 (the page lists a second VNQ stand-in entry).
- SPY: VFINX before 1993-01-29.

## Published model result

As of 2026-11-23, BestFolio reports 15.3% CAGR, 0.98 Sharpe above T-bills, 10.8% volatility and -22.6% daily-close maximum drawdown from 1974-01-31 through 2026-11-23. The backtest uses 10 bps one-way transaction costs, scaled up to 3x under stress. Its engine fills at the signal-day close; followers trade next open.

## Local implementation boundary

The repository implementation uses the ten current ETF tickers and does not backfill pre-inception mutual-fund proxies. It is therefore an ETF-era reconstruction, not a full replication of the 1974 BestFolio chain. BestFolio's published metrics must not be presented as local validation.
