# Data Archive: How to Restore Pre-built Caches

**Archive:** `~/workspace/taa-data-20261015.tar.gz` (215M, built Oct 15, 2026)  
**Contents:** 97/97 registered caches, verified complete.

## Why this exists

The full library run needs ~1GB of price/fundamental data. Rebuilding from
scratch hits Yahoo/FMP/FRED rate limits and takes hours. This archive has
everything pre-built so a fresh checkout can run immediately.

## How to extract

```bash
# From the repo root:
cd ~/workspace/taa-repo
tar -xzf ~/workspace/taa-data-20261015.tar.gz
```

This extracts directly into `data/` (the tarball has `data/` as its root).

## What's inside

- `sp500_ohlcv.parquet` (56M) — S&P 500 OHLCV panel
- `sp500_pit_prices.parquet` (2.2M) — PIT prices
- `fundamentals_ttm_pit.parquet` (29M) — TTM fundamentals
- `thirteenf_prices.parquet` (42M) — 13F prices
- `thirteenf_events.csv` (1.2M) — 13F events
- Plus 92 other registered caches

## What's NOT in the archive (committed to git)

These smaller curated files are tracked in git:
- `data/fundamentals_pit_annual.csv` (909 symbols)
- `data/regime_proxies.parquet`
- `data/sector_etf_prices_11.parquet`
- `data/sgtrend_etf_ohlc.parquet`

## After extracting

Run with precached data (no downloads):
```bash
python3 run_all_strategies.py
```

The runner's `ensure_cache()` will see the files exist and skip rebuilding.
