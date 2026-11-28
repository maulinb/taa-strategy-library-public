# Source: Quanter Lab — "Ornstein-Uhlenbeck Mean Reversion Process Applied on S&P 500 Point-in-Time Constituents over 20 Years"

- URL: https://quanterlab.com/research/ornstein-uhlenbeck-mean-reversion-process-applied-on-s-p-500-point-in-time
- Captured: 2026-10-25 (full article text fetched; 1,220 lines).
- Type: practitioner research article (web source). Author: Serhat Girgin
  (Quanter Lab). Featured on Quantocracy "Recent Quant Links" 2026-10-24.
- Study window: 2006–2025 (forty six-month tests, each locked before it ran).

## Rules (complete, as published)

Every six months, on the first trading day of January and July:

1. Universe: S&P 500 members as they stood then; members with a reliable
   price history are ranked.
2. Half-life: for each stock, the logarithm of the past year of daily
   closes, minus its least-squares straight line; an AR(1) fit to what
   is left; half-life −ln(2)/ln(b) in trading days, where b is the AR(1)
   coefficient with Kendall's small-sample correction. When b is 1 or
   more there is no pull back to the line, and the half-life is set to
   its ceiling of 999 days.
3. Short half-life portfolio: the five stocks with the shortest half-life
   (about a week). Trending portfolio: rank every stock half on a long
   half-life and half on the slope of the past year's line, keep the top
   five.
4. Trade each of the five with the same Ornstein-Uhlenbeck rule. Every
   day, estimate the mean and stationary standard deviation from the
   past 60 trading days (Avellaneda & Lee 2010 settings) and compute
   the z-score. Buy when z < −1.25; sell when z rises above −0.5; stop
   out when z < −3.5 and do not re-buy until z is back above −3.5.
   Long only, fills at that day's close.
5. Sizing: equal shares — each of the five holds a fifth of the money
   while in a trade; out-of-trade fifths wait in cash. Half and full
   Kelly variants exist as separate studies (Kelly from the prior year's
   trades; <12 trades or <2 losses → a fifth; Kelly portfolios could
   hold up to twice their money).
6. Re-select every six months. 40 six-month tests, Jan 2006–Dec 2025.
   No trading costs, no interest on cash, prices without dividends.

## Claims (headline figures, 2006→2025, before trading costs)

- Short half-life: $1 → $2.78, 5.2%/yr, Sharpe 0.55, MaxDD −33% (2008);
  win rate 67%; 913 trades; ~9 trades/stock/year; ~3/4 of money in cash.
- Trending: $1 → $1.90, 3.3%/yr, Sharpe 0.29, MaxDD −41%; win rate 64%;
  844 trades.
- SPY: $1 → $5.38, 8.8%/yr, Sharpe 0.51, MaxDD −56%.
- At SPY's risk (each share 1.88× bigger): short half-life $1 → $5.75
  vs SPY $5.38 (9.1%/yr vs 8.8%/yr, MaxDD 55% vs 56%).
- Kelly: half Kelly $2.90, full Kelly $3.01; at SPY's risk full Kelly
  7.9%/yr (worse than equal shares). "Kelly changed little."
- Costs at 0.1% per purchase and sale: −1.8pp/yr (short half-life as
  run), −3.4pp at SPY's risk.
- Short half-life beat trending in 23 of 40 windows; paired Sharpe of
  the difference 0.14; block bootstrap P(short beats trending) = 74.9%.
- Median short half-life stock: half-life 4–9 trading days in every test.
  Most-picked short: NiSource (4 tests), TJX, ExxonMobil, Cencora,
  Mastercard, Dominion, Aptiv, FirstEnergy (3 each). Most-picked
  trending: AMD, NVIDIA (6 each), Apple, Meta (4 each).
- In the six-month tests where SPY fell, short half-life beat SPY 9
  times out of 10; where SPY rose, 7 times out of 30.
- Author's own caveats: the test cannot say how much of the gap comes
  from the half-life itself vs avoiding trending stocks; ~1/3 of 2006
  index members missing from the author's data; no recorded search
  lineage ("no count of alternatives tried is claimed").

## Our labeled deviations (documented in-file)

- Dividends included (adjusted closes) vs article's ex-dividend prices.
- Coverage: repo panel has no price column for ~150 of the 480 members
  on 2006-01-03, so early selections draw from a survivor-tilted pool.
- D10 data-quality screen: disqualify a candidate whose raw 252-day
  window has 5+ consecutive unchanged closes or any one-day |return| >
  100% (stale-vendor artifacts: CPWR, EP).
- Kelly modes not built (author: "changed little").
- Membership: removed ON the selection date is already out.
- Kendall correction applied to the daily z-score's stationary SD as
  well as to the half-life measurement.
- Five independent fifths (sleeves); boundary day carried with the
  previous window's holdings, exactly as the article states.
