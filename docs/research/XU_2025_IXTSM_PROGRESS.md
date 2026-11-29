# Xu, Li, Singh & Park (2025) I-XTSM — implementation log

## 2026-11-29 — paper-specific implementation started

- Audited `strategy_ixtsm.py` against the published 2025 paper source record.
- The existing module is not a faithful implementation: it uses OVX as the cross-asset input, imposes an AND gate, omits the paper's short state, uses 12-month cross-asset momentum in one mode, and omits the H-month overlapping portfolios. The paper's cross-asset variable is S&P GSCI Industrial Metals, fixed at one month, and its Table 2 state map is long / short / jump-out.
- Added a separate `IXTSM2025(Algo)` research module with all 25 K/H pairs, skip-most-recent-month stock momentum, fixed one-month metals signal, Table 2 state map, overlapping sleeves, and explicit short financing (SPY=-1, CASH=2).
- Added focused tests for the regime map, one-month metals horizon, skipped stock month, overlapping-vintage averaging, daily close-to-next-session timing, and AlgoResult integration.
- Added a strategy spec and focused GitHub Actions workflow. Commits: `edd0dfa`, `aee8ed2`, `8ed5ca8`, `e65ccb6`, followed by metadata correction.
- **Data limitation:** repository has DBB daily history beginning 2007, not the official GSCI-IND series. The official S&P index page identifies the index and historical index dates, but no downloadable full history was located in this pass. Therefore the implementation is an ETF-proxy adaptation until the official index data is obtained; it cannot reproduce the paper's Jan 1990–Dec 2023 sample.
- **Not yet validated:** the focused workflow was queued at run 46267988552 at the time of this note. No test pass or performance claim is made yet.
- **Open gates:** retrieve CI result; validate pandas/AlgoResult timing; construct a daily risk-free total-return index from a clearly sourced Treasury-bill series; run the 25 K/H grid on SPY + DBB proxy; add 0.5%-per-trade cost accounting; acquire official GSCI-IND series for a true replication.

- Follow-up audit corrected an important execution detail before validation: daily target weights are now drifted between month-end rebalances, rather than reset to targets every day. The strategy updates the target at month-end close and holds it for the next session onward, matching the framework's close-t / next-session convention.
- Added an optional `transaction_cost=0.005` rate for the paper's 0.5%-per-trade cost test; default remains gross. Added regressions for the mixed (+ stock, − metals) state, drift between monthly rebalances, and lower net wealth after costs. Commits: `3534873`, `f5e5b48`, and spec update `a63bdf4`.

- Cost-accounting review found the repository's generic fee helper uses an older turnover alignment. The paper engine now computes post-return drifted weights, charges 50bp × one-way turnover only at the month-end close when the target changes, and stores daily cost/turnover diagnostics. A regression asserts non-month-end drift incurs no transaction costs. Commits: `112d741`, `29d6f3b`.

- New data-source lead: Yahoo Finance lists the official S&P GSCI Industrial Metals spot index under ticker `^SPGSIN`; S&P identifies the series as the GSCI Industrial Metals index, with a 1991 launch date and historical first value date in 1976. The module now accepts `^SPGSIN` directly and retains DBB only as an explicitly labeled fallback. This may remove the 2007 proxy start limitation, but the Yahoo historical start date has not yet been verified. BIL is accepted as a tradable cash proxy, not as the paper's exact risk-free series. Source references: Yahoo `^SPGSIN` quote page and S&P DJI index factsheet.

- CI result: first focused run `46267988552` completed successfully with **7 tests passed** for the initial implementation. Subsequent changes added drift-aware holdings, explicit close-time costs, and official Yahoo ticker aliases; the expanded test run `46268285792` is queued, so those newer changes are not yet certified.
