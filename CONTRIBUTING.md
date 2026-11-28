# Contributing: Strategy File Standard

Every strategy file in this library MUST carry these seven docstring
sections. This is non-negotiable for new files and must be maintained on
every change. `tests/test_docs.py` enforces coverage.

## The seven sections (exact headers)

1. **SOURCE** — paper/site/author/year/URL, replication status (`verified` /
   `labeled reconstruction` / `original research` / `community spec`), what
   was implemented, deviations, validation (our result vs source claim).
2. **ALGORITHM INTUITION** — core idea in plain language; what bet is it making?
3. **WHEN IT WORKS / WHEN IT DOESN'T** — regimes with historical examples.
4. **PAPER-UNIQUE ITEMS** — thresholds/lookbacks/universe choices from the
   paper vs our spec; what distinguishes this implementation.
5. **DRAWDOWN ANATOMY** — 2-3 worst episodes: dates, depth, cause (flash crash
   / grinding bear / whipsaw / V-recovery / etc.), mechanism (why the logic
   produced the loss), recovery time, lesson. Mark observed vs inferred.
6. **WHERE TO FIND RESULTS** — pointers: paper map row, full library run CSV,
   strategy-specific validation files, plots/.
7. **MAINTENANCE NOTE FOR AI AGENTS** — identical contract wording in every
   file: modifying logic/thresholds/universe/rebalance/data MUST update the
   matching sections; stale docs are worse than no docs; mark "needs review"
   over wrong.

## Code conventions

- **Registry + Algo**: module-level `*REGISTRY` dict (mode → config) plus an
  `Algo` subclass with `from_registry(mode)`. The runner discovers modes
  through the registry — a mode not in a module-level registry never runs.
- **Ticker roles are per-algorithm**: each registry entry carries its own
  `"tickers"` dict (role → actual ticker). Algo logic reads from config,
  never ticker literals.
- **PIT membership**: stock-pickers use `data/investable_universe.py` — trade
  only what's in the index at each date.
- **Data**: call `ensure_cache("x.csv")` at import for every required cache.
  Never `pd.read_csv` a cache path directly without ensuring it. Never
  silently skip data over rate limits or auth issues — retry with backoff,
  fail loudly.
- **No lookahead**: month-end signals apply to the next period. Document any
  intentional forward-looking calendar use as Convention A with an explicit
  comment.
- **No zero-filling through warmup**: no weights before sufficient data.
- **Fail loudly**: no bare `except: pass/continue` in signal/weight logic;
  degrade only with loud warnings.
