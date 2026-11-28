# tools/ — operator scripts

Command-line utilities for working with the library. Run from the repo root
(e.g. `python3 tools/count_modes.py`). These are operator CLIs, not data
builders — builders live in `data/` and are wired through
`data/ensure_cache.py`.

| Script | What it does |
|---|---|
| `count_modes.py` | Prints the expected strategy-mode count (mirrors the runner's planning logic); the README's annotated count is verified against this |
| `check_tickers.py` | Validates every declared ticker is a real Yahoo symbol (static; `--online` to verify via Yahoo) |
| `collect_tickers.py` | Static AST scan collecting tickers declared across strategy files |
| `check_csv_columns.py` | Read-only audit: every ensure_cache CSV must have field count == header length |
| `check_timing_convention.py` | AST analysis classifying shift/timing conventions across strategy files (lookahead-bias aid) |
| `scan_prices_daily.py` | Scans strategies for `prices_daily` misuse (Tier 1/2 audit) |
| `data_freshness.py` | Entry points for the data-freshness preflight / `--refresh-data` flow |
| `gen_data_sources.py` | Generates the `DATA_SOURCES` ticker→source mapping |
| `build_testdata.py` | Collects data/cache files for the frozen test-data snapshot |
| `indep_harness.py` | Runs every mode of one strategy file on a locally-built panel (independent re-verification) |
| `generate_dashboard.py` | Builds the standalone offline HTML dashboard (`taa_library_dashboard.html` at repo root) from runner outputs |
