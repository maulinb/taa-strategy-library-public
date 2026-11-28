# Index Membership — Point-in-Time Constituent Data

Historical membership spells for major US equity indexes, used for
survivorship-bias-free backtesting.

## Files

| File | Index | Ever-members | Current |
|------|-------|--------------|---------|
| `sp500.csv` | S&P 500 | ~1,177 | ~501 |
| `nasdaq100.csv` | Nasdaq-100 | ~423 | ~102 |
| `dow30.csv` | Dow Jones Industrial Average | ~57 | 30 |
| `_meta.json` | Last-updated dates per index | — | — |

## Format

Pure CSV (opens in Excel/Sheets, parses with any CSV reader):

```
ticker,date_added,date_removed,source
A,2000-06-02,,fmp
AA,1996-01-01,2016-11-01,fmp
```

| Column | Description |
|--------|-------------|
| `ticker` | Canonical ticker (ticker changes like FB→META normalized) |
| `date_added` | Date the stock joined the index (YYYY-MM-DD) |
| `date_removed` | Date the stock left the index (YYYY-MM-DD); empty if still a member |
| `source` | `fmp` (Financial Modeling Prep) or `wikipedia` |

Rows sorted by ticker. One row per membership spell — a stock removed and
later re-added has two rows.

## Refresh

```bash
python data/build_index_membership.py --index sp500    # one index
python data/build_index_membership.py --index all      # all indexes
python data/build_index_membership.py --index sp500 --force  # full rebuild
```

The script is incremental: if `_meta.json` shows today's date, it skips.
Otherwise it diffs FMP's current constituents against the file — new tickers
get added, missing tickers get `date_removed` set to today. The file
accumulates history over time.

Commit updated files to version control.

## Data Sources

- **FMP** (`stable/{sp500,nasdaq,dowjones}-constituent`): current roster with
  `dateFirstAdded` join dates.
- **FMP** (`stable/historical-{sp500,nasdaq,dowjones}-constituent`): full
  change log (1957→present) used for initial backfill via reverse-replay.
- **Ticker changes** (FB→META, etc.) treated as continuous membership.

## Coverage Notes

- S&P 500: 1996→present via FMP change log. Validated against FMP
  `dateFirstAdded` (1–3 day announcement-vs-effective differences only).
- Nasdaq-100: 1996→present. Annual December reconstitution + interim changes.
- Dow 30: 1996→present. Infrequent changes.
- Russell 1000/2000: FMP has no constituent endpoints (404 as of 2026-10-10).

## Consumers

- `strategy_stockpick_pit.py` — point-in-time stock picker (loads these files)
- Future: sector rotation, breadth, any strategy needing historical membership
