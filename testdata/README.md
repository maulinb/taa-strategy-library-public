# Frozen test data (TAA_DATA_DIR)

A frozen snapshot of every data cache the strategies need, so a full or
partial library run skips the Yahoo / FMP / FRED pulls and cache builders.
It is **opt-in**: with no env vars set, runs behave exactly as before.

The snapshot is ~568 MB (1,239 files), too big for git, so it is **not**
committed. Only the builder script and this README live in the repo.

## Where it lives (the box)

- Folder: `/workspace/testdata_snapshot/` (`data/`, `data_cache/`)
- Archive: `/workspace/testdata_snapshot.tar.gz` (~356 MB) and
  `/workspace/testdata_snapshot.tar.gz.sha256`

Verify / unpack elsewhere:

    sha256sum -c testdata_snapshot.tar.gz.sha256
    tar xzf testdata_snapshot.tar.gz        # -> testdata_snapshot/

## Use it

    TAA_DATA_DIR=/workspace/testdata_snapshot SKIP_PLOTS=1 \
        python run_all_strategies.py --strategy strategy_gem4
    TAA_DATA_DIR=/workspace/testdata_snapshot SKIP_PLOTS=1 python run_all_strategies.py

What happens (`taa_testdata.activate()`, called from `run_all_strategies.main()`):

1. Snapshot files are copied into this checkout's `data/` and `data_cache/`
   when missing or different (byte compare). Repo-tracked files that are
   identical are left alone.
2. Offline mode is ON by default: non-loopback sockets raise `OSError`, and
   `data/ensure_cache.py` raises `FileNotFoundError` instead of launching a
   builder. A missing cache therefore fails loudly (never silently rebuilt).
   Set `TAA_OFFLINE=0` to keep the snapshot but allow network.
   `TAA_OFFLINE=1` without `TAA_DATA_DIR` blocks network on live data.

Without the flag: unchanged (live caches, builders, Yahoo → FMP/FRED fallbacks).

## Rebuild / refresh the snapshot

    python tools/build_testdata.py --out /workspace/testdata_snapshot \
        --extra /workspace/shared-data --source /path/to/populated/checkout --tar

`--source` may repeat (earlier wins). `--extra` adds loose files (e.g. the
President's `sector_etf_prices_11`, `regime_proxies`, `sgtrend_etf_ohlc`
parquets) and wins over sources. Results are only comparable between runs
on the same snapshot; record the sha256 alongside any baseline.

### Refresh live data and rebuild in one step (Oct 15, 2026)

    python run_all_strategies.py --refresh-data [--stale-days 3] [--rebuild-stale-caches]

This tops up stale tickers from Yahoo (FMP only for what Yahoo cannot supply,
`TAA_FMP_FALLBACK=0` to disable), checks the FRED/fundamentals/parquet
caches, then rebuilds this snapshot into `testdata_snapshot.new`, validates
it, and swaps it in with a new `.tar.gz`, `.sha256` and `MANIFEST.json`. Run it
**without** `TAA_DATA_DIR` set: with the snapshot active, the freshness
preflight is skipped (frozen data), and `--refresh-data` will not run.
Normal runs write `data/data_report.csv` marking any strategy that ran on
stale data. See AGENT_PROCEDURES §8.10.

## Caveats

- Running the snapshot makes `data/` match it; it overwrites newer live
  caches in that checkout. Use a dedicated clone for test runs.
- Strategies that call Yahoo directly with no local fallback, or caches the
  snapshot lacks, fail with a network-blocked / not-found error offline.

## Validation (2026-10-15)

10 strategies (gem4, ivy, gtaa5, vaa8, haa3, daa3, paa2, laa2, zweig,
goldencross; 69 variants) produced byte-identical CAGR/Sharpe lines offline
vs. a normal run on the same caches. Snapshot mode totalled 157 s (first run
includes the ~40 s initial sync) vs 163 s normal with warm caches. A fresh
clone with no caches fails all 10 in normal mode (no local
`taa_prices.csv`) until the caches are rebuilt from the network.
