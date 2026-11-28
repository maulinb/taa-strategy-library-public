# Data Gaps Blocking Strategy Failures

These are the data gaps that still block failures. If the dev team already
has the first three as files, sharing them or committing their builders
would unblock the most strategies, roughly 25 to 30. Otherwise Maulin can
try building them from the FMP key.

## 1. S&P 500 price and membership history (~15 strategies blocked)

**Files needed:**
- `sp500_ohlcv.parquet` — S&P 500 individual stock OHLCV
- `sp500_pit_prices.parquet` — point-in-time prices
- Point-in-time S&P 500 members list

**Blocked strategies:** xsmom, weinstein, vcp, tco, streversal, canslim,
minervini, goldencross, mag7_regime, conservative, tlh_stock, and ~4 more.

## 2. Fundamentals

**Files needed:**
- `fundamentals_ttm_pit.parquet` — trailing-twelve-month fundamentals, PIT
- `fundamentals_pit_annual.csv` — builder in progress (see QF10_QF11_DATA.md)

**Blocked strategies:** trending_value, tango_fundtiming, qvm,
shareholder_yield, among others.

## 3. 13F holdings and insider trades

**Files needed:**
- 13F holdings cache (thirteenf_events.csv / thirteenf_prices.parquet)
- Insider trades cache (insider_opportunistic.csv)

**Blocked strategies:** buffetteffect, insider, stockpick, stockpick_pit.
These timed out trying to download live during the study (15-min limit).

## 4. Dow 30 constituents

**Blocked strategies:** riskconscious, dogsofthedow.

## 5. Small ETF and index caches

- Turtle ETF OHLC (`turtle_etf_ohlc.parquet`) — 4 strategies; builder now
  has retry logic, just needs a clean download
- VIX3M cache
- OVX volatility index (^OVX)
- NAAIM exposure data
- Handful of others

Most of these just need a download without Yahoo rate-limiting.
