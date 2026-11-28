# Proposal: Refactor ticker discovery to only provide valid tickers

**Status:** Investigation proposal (not an implementation)
**Date:** 2026-10-16
**Motivation:** Two ticker-discovery incidents on 2026-10-16

## Problem

`tools/collect_tickers.py` discovers tickers by regex-scanning strategy source
code for ticker-like tokens. This is inherently fragile:

1. It picks up **non-tickers**: macro series names (`PMI`), index names, and
   other uppercase tokens that are not tradable securities.
2. Junk tokens can **match real Yahoo securities**. `PMI` matched a 2025 IPO;
   `GEM`/`CAGR` matched real securities. The discovery cannot distinguish a
   real-but-wrong security from the intended one.
3. When a junk ticker has a short price history, the runner's common-period
   `dropna(axis=0)` **truncates the entire price panel** — silently corrupting
   results or skipping strategies outright.
4. The `NON_TICKERS` blocklist is **reactive**: it grows with each incident and
   risks blocking a future *valid* ticker that happens to collide with a
   blocked token. (Raised 2026-10-16: a global block on `PMI` would break any
   future legitimate use of that ticker.)

## Incidents (cited)

- **2026-10-16 — JPMDuration skip.** `tickers_from_source` picked up `PMI`
  (an ISM macro series read from `jpmduration_macro.csv`) as a Yahoo ticker.
  Yahoo's `PMI` has history only from 2025-08-29; `dropna(axis=0)` truncated
  the panel; the strategy's start-date calc landed past the panel end, leaving
  an empty frame → `AssertionError` in `AlgoResult` (empty table, not inf).
  Fixed by declaring `DATA_SOURCES` in `strategy_jpmduration.py` (commit
  `f25be1b`, FX-JPMDUR-SOURCES-01). Root cause independently verified.
- **2026-10-16 — GEM/CAGR junk tokens.** Junk tokens matching real Yahoo
  securities silently truncated ~380 strategy histories. Fixed by extending
  the blocklist (commit `a4ff8d0`). Same disease class as the PMI incident.

## Proposed direction

Flip from **discover-then-filter** to **declare-then-use**:

- Every strategy declares its data sources in a module-level `DATA_SOURCES`
  dict (`yahoo` / `fmp` / `fred` / `parquet` / `csv`) — the §8.10 mechanism
  introduced for JPMDuration.
- The runner provides **only declared tickers** to the price loader.
  Undeclared tokens in source are never downloaded.
- A strategy with no `DATA_SOURCES` declaration **fails loudly** at plan
  build, naming the missing declaration — never silently degrades.
- Data provenance becomes explicit: every ticker in every result can be
  traced to a cited source in the strategy file.

## Investigation scope

1. **Audit.** Of the 493 strategy files, how many already declare
   `DATA_SOURCES`? How many depend entirely on regex discovery today?
2. **Breakage analysis.** If regex discovery were disabled tomorrow, which
   strategies fail and why? Categorize: static tickers (easy to declare),
   dynamic/computed tickers (need a declaration mechanism), FRED/parquet/csv
   sources (already covered by the dict shape?).
3. **Validation.** Can the runner verify declarations at plan build —
   e.g., confirm every declared Yahoo ticker downloads, and warn on
   tickers with suspiciously short histories?
4. **Migration plan.** How to backfill `DATA_SOURCES` across the library
   without changing any strategy's results (declaration-only, no logic
   changes). Estimate per-file effort; identify files needing human review
   (dynamic tickers).
5. **Blocklist disposition.** Once declarations are universal, can
   `NON_TICKERS` shrink to a minimal safety net, or be removed?
6. **Audit every blacklisted token.** `NON_TICKERS` in
   `tools/collect_tickers.py` currently holds 200+ tokens across ad-hoc
   categories (single letters, FRED ids, factor names like HML/RMW/QMJ,
   strategy labels like DAA/CAA/GTAA, CBOE index codes, indicator names like
   SMA/RSI/MACD, OECD country codes, prose words). For each token, determine:
   - Is it *provably* not a tradable ticker (e.g., `MKT-RF`, `TRUE`, `N/A`)?
   - Could it *become* a valid ticker in the future, or collide with one
     already listed (e.g., `PMI` was blocked, then unblocked — a real
     security exists under that symbol)?
   - Is it still *needed*, i.e., does the definition-aware scan still
     collect it, or is the entry dead weight from an old incident?
   - Should it move to a narrower scope (per-strategy declaration) instead
     of a global ban?
   
   Deliverable: a reviewed ledger — keep / narrow / remove — for every
   entry, with justification. Tokens that are merely "unlikely tickers"
   (rather than impossible ones) are candidates for removal once
   declarations are universal, since declare-then-use makes the global
   blocklist redundant.

## Non-goals

- Changing any strategy's logic, universe, or results. This is a
  provenance/discovery refactor only.
- Blocking valid tickers. Any denylist that remains must be scoped and
  justified per-token, never a blanket ban on a plausible ticker.

## Success criteria

- No strategy can silently download a ticker it did not declare.
- Every ticker in the final results is traceable to a `DATA_SOURCES`
  entry in its strategy file.
- The regex scanner is either removed or demoted to a lint-time assistant
  (suggesting declarations), never a runtime source of truth.
