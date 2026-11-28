# SSRN 5539560 — French monthly data coverage manifest

This manifest is paired with `data/pull_french_softmax_monthly.py`. Run the builder on the machine/workflow that holds the data cache to see which local outputs are reused and which must be downloaded.

**Important:** GitHub's source tree does not expose ignored local Parquet caches. Therefore a repository listing alone cannot establish whether those binary caches exist in the user's local working copy. The builder checks the actual filesystem at runtime and prints `REUSE` or `FETCH/WRITE` for every required panel.

## Exact paper universes and expected outputs

| # | French monthly value-weighted universe | Start | Output | Known cache overlap |
|---:|---|---|---|---|
| 1 | Size deciles (10) | 1926-07 | `french_softmax_size_10_vw_monthly.parquet` | Existing size daily cache is daily-formed; not a monthly substitute |
| 2 | Book-to-market deciles (10) | 1926-07 | `french_softmax_beme_10_vw_monthly.parquet` | Existing B/M daily cache is daily-formed; not a monthly substitute |
| 3 | Size × B/M (25) | 1926-07 | `french_softmax_size_beme_25_vw_monthly.parquet` | Existing 6-portfolio 2×3 cache is a different universe; daily 25 is daily-formed |
| 4 | Size × short-term reversal (25) | 1926-02 | `french_softmax_size_strev_25_vw_monthly.parquet` | No confirmed matching monthly cache |
| 5 | Size × long-term reversal (25) | 1931-01 | `french_softmax_size_ltrev_25_vw_monthly.parquet` | No confirmed matching monthly cache |
| 6 | Dividend yield (10) | 1926-07 | `french_softmax_dp_10_vw_monthly.parquet` | No confirmed matching monthly cache |
| 7 | Earnings/price (10) | 1951-07 | `french_softmax_ep_10_vw_monthly.parquet` | No confirmed matching monthly cache |
| 8 | Cashflow/price (10) | 1951-07 | `french_softmax_cfp_10_vw_monthly.parquet` | No confirmed matching monthly cache |
| 9 | Net share issues (10) | 1963-07 | `french_softmax_ni_10_vw_monthly.parquet` | No confirmed matching monthly cache |
| 10 | Variance (10) | 1963-07 | `french_softmax_var_10_vw_monthly.parquet` | No confirmed matching monthly cache |
| 11 | B/M × operating profitability (25) | 1963-07 | `french_softmax_beme_op_25_vw_monthly.parquet` | Existing daily panel is daily-formed; not a monthly substitute |
| 12 | B/M × investment (25) | 1963-07 | `french_softmax_beme_inv_25_vw_monthly.parquet` | Existing daily panel is daily-formed; not a monthly substitute |

## Reuse rules

- Existing exact monthly outputs are reused when readable and the expected portfolio count matches.
- Daily French panels are **not** aggregated into substitutes. Daily and monthly portfolios are formed/reconstituted on different schedules and are not methodologically interchangeable.
- The existing French FF3/FF5 monthly caches contain the RF series; use the RF column from the paper-compatible vintage after checking date/index/units. Do not fetch another RF series by default.
- The existing 6-portfolio size/B/M panel is not a substitute for the paper's 25-portfolio size/B/M universe.
- Outputs use month-end DatetimeIndex, decimal returns, and NaN for French missing-value sentinels.
- French revises historical observations as CRSP vintages change. Record the source vintage and build date in the replication run metadata.

## Run

`python data/pull_french_softmax_monthly.py`

The builder reports the exact local cache coverage, reuses matching files, and fetches only missing or invalid outputs. Use `--force` only for an intentional full vintage refresh.

## Validation status

- Exact local binary cache coverage: pending runtime inventory (ignored Parquet files are not visible in GitHub tree).
- Downloader and parser: added; focused parser tests added.
- Full downloads / cache reuse: pending workflow or local execution.
- RF: reuse existing French monthly factor cache, with unit and vintage parity check before backtest.
