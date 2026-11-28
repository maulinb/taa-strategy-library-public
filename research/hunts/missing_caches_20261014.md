# Missing Caches — Documentation (2026-10-14)

These data files are referenced by strategies but have NO builder script
and do NOT exist in fresh clones. Strategies using them will fail/skip
until the files are provided manually.

## MISSING entirely (no file, no builder)

| Cache file | Used by | Notes |
|------------|---------|-------|
| `data/annual_bookps.parquet` | strategy_stockpick.py | No builder found. Strategy fully dead without it. |
| `data/annual_fscores.parquet` | strategy_stockpick.py | No builder found. See `data/pull_piotroski_fscores.py` which builds `piotroski_fscores_pit.parquet` (different schema). |
| `data/ttm_fscores.parquet` | strategy_stockpick.py | No builder found. Same note as above. |
| `data/fund-price-history.csv` | strategy_haa3.py | No builder found. |
| `data/nasdaq100.csv` | strategy_stockpick_pit.py | Constituent list. Could be generated from `data/pull_ohlcv.py` or membership data. |
| `data/sp500.csv` | strategy_stockpick_pit.py, strategy_rafidynamic.py | Constituent list. Could be generated from `data/pull_ohlcv.py` or membership data. |

## Gitignored local-only (exist here, absent in fresh clones, no builder)

These are covered by `.gitignore` patterns (`data/*.csv`, `data/*_ohlcv.parquet`)
and must be regenerated in each fresh environment. No builder is registered.

| Cache file | Used by |
|------------|---------|
| `data/dow30_ohlcv.parquet` | strategy_finrl.py, strategy_riskconscious.py |
| `data/earnrev_revision.parquet` | strategy_earnrev.py, strategy_waffr.py |
| `data/erp_inputs.csv` | strategy_erptiming.py |
| `data/fundamentals_pit_annual.csv` | strategy_profitability.py, strategy_qvm.py, strategy_stockpick_pit.py |
| `data/fundamentals_pit_quarterly.csv` | strategy_stockpick_pit.py |
| `data/jump01_bear_spy.parquet` | strategy_jump01.py |
| `data/sp600_ohlcv.parquet` | strategy_canslim.py, strategy_netnet.py, strategy_oshaughnessy.py |

## Recommendation

1. For `nasdaq100.csv` / `sp500.csv`: add builders or document as manual downloads.
2. For fscore parquets: investigate whether `pull_piotroski_fscores.py` output
   can be adapted, or document the manual generation step.
3. For gitignored files: either register builders in `data/ensure_cache.py`
   or accept that fresh clones will skip the dependent strategies.
