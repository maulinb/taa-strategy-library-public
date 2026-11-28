# Source: Quanter Lab — "Unhinged Momentum Against Timed Momentum"

- URL: https://quanterlab.com/research/unhinged-momentum-against-timed-momentum-the-rate-of-change-applied-to-time-it
- Captured: 2026-10-23 (full article text fetched; 2,422 lines).
- Type: practitioner research article (web source). Author: Serhat Girgin
  (Quanter Lab). Featured on Quantocracy "Recent Quant Links" 2026-10-22.
- Study window: 2006–2025 (forty six-month tests, each locked before it ran).

## Rules (complete, as published)

Every six months, on the first trading day of January and July:

1. Universe: S&P 500 members as they stood then; members with a reliable
   price history are ranked.
2. Trend: OLS slope of the log of daily closes over the last 126 trading
   days, × 252 (annualized pace). Keep the ten steepest.
3. Unhinged momentum: buy the ten equal-weight, hold six months.
4. Timed momentum: hold each of the ten only while its 20-trading-day
   rate of change agrees — ROC = 100 × (close / close 20 trading days
   earlier − 1). Buy when ROC crosses from below the entry level to
   above; sell when it crosses from above the exit level to below. Long
   only; signal read at the close; position held from that close.
5. Levels from the past only: before each six months, try 25 pairs —
   entry {0,2,4,6,8}%, exit {0,−2,−4,−6,−8}% — on the same ten stocks over
   the 730 calendar days before the start; keep the pair with the best
   Sharpe ratio. That pair trades the next six months, unchanged.
6. Each position gets a fixed tenth of the money; out-of-trade tenths wait
   in cash earning 0%. Every trade pays 0.1% of its value. Prices leave
   out dividends in all three lines (portfolios and SPY).

## Claims (headline figures, 2006→2025)

- Unhinged: 11.2% CAGR, Sharpe 0.50, −77% MaxDD (May 2008 → Mar 2009).
- Timed: 8.0% CAGR, Sharpe 0.52, −33% MaxDD; in stocks 59% of days.
- SPY: 8.8% CAGR, Sharpe 0.53, −56% MaxDD. (Sharpes on joined daily path,
  no cash rate taken off.)
- Timed beat unhinged in 12 of 40 tests; in the 13 down-tests, 9 times;
  in the 27 up-tests, 3 times. From 2010: unhinged 17.2%/yr, SPY 12.0%,
  timed 8.0%. For each unit of risk, neither portfolio beat SPY.
- Optimizer chose 19 different pairs across the 40 tests; most common:
  entry 0% / exit −4% (6 times). Most 25-pair surfaces nearly flat.
- Crash anatomy: the July-2008 ten were 6-of-10 oil/gas/coal/steel; 2008
  returns: unhinged −61%, timed −23%, SPY −38%.

## Our labeled deviations (documented in-file)

- Dividends included (adjusted closes) vs article's ex-dividend prices.
- Stricter history requirement (full 2y + 126d) for walk-forward on the
  same ten; article ranks any member with "reliable" history.
- Semiannual cadence kept (article's own); buy capped at available cash.
- Validation window locked to 2006→2025-12-31 (article's end).
