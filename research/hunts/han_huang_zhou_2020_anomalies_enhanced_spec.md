# Han, Huang & Zhou (SSRN 2624650) — implementation and replication tracker

**Primary source:** `docs/literature/ssrn-2624650.pdf`  
**Extracted source:** `research/paper_text/ssrn-2624650.txt`  
**Rule sheet:** `docs/research/han_huang_zhou_2020_anomalies_enhanced_rule_sheet.md`  
**Target version:** March 2019 SSRN draft (first draft January 2015). Do not silently mix the later 2021 publication with the SSRN draft.

## 1. Source audit

The PDF's Section 2 and Appendix A define eight annual characteristic portfolios and three monthly enhancements. The stated sample is July 1963–December 2016. At each June formation in year \(t\), stocks are sorted into ten equal-weighted deciles using the fiscal-year \(t-1\) characteristic; stocks priced below $5 at formation are excluded. The long and short deciles are reversed for characteristics that predict lower future returns.

The source text reviewed does **not** specify NYSE breakpoints, an exact exchange/share-code universe, the CRSP/Compustat vendor vintage, CCM link dates, the precise publication-date field, or a cash-series identifier. Those are data conventions to resolve from author code or a verified source archive, not assumptions to smuggle into a claimed replication.

The Appendix A formulas are recorded in the rule sheet. A code audit found one substantive omission: negative book equity was allowed to produce finite BM/OP values and enter decile sorts. Appendix A explicitly deletes missing or negative book values for BM and OP. The engine now sets those two characteristics missing when book equity is nonpositive; a focused regression test was added.

## 2. Paper-to-code map

| Paper component | Current implementation |
|---|---|
| CRSP-style monthly RET + DLRET total returns | `build_monthly_total_return_panel` |
| December market equity and June absolute price | `build_formation_price_panels` |
| Tiered book equity and eight Appendix A characteristics | `compute_book_equity`, `compute_annual_characteristics` |
| $5 filter, ten equal-weighted deciles, long/short direction | `form_decile_membership` |
| Daily month-end MA(50) − MA(200) | `moving_average_signal` |
| Trailing 60-month CAPM alpha | `rolling_capm_alpha` |
| MA(2) − MA(12) alpha signal | `alpha_moving_average_signal` |
| Monthly leg returns, signal exits, cash, annual June re-formation | `simulate_anomaly_legs` |
| Previous-month realized daily variance and 12% annual target | `volatility_manage_spread` |

The simulator applies month-\(m\) signals after month-\(m\) returns, so the first affected return is month \(m+1\). It retains drifting survivor weights and moves exited holdings into the supplied money-market return. The short leg is represented as a long-only return basket whose return is subtracted from the long leg.

## 3. Files and commits

- `research/sandbox/han_huang_zhou_2020_anomalies_enhanced.py` — paper rule engine.
- `tests/test_han_huang_zhou_2020_anomalies_enhanced.py` — focused pure-logic regressions.
- `docs/research/han_huang_zhou_2020_anomalies_enhanced_rule_sheet.md` — source-derived rule sheet.
- `.github/workflows/test-han-huang-zhou-2020.yml` — dedicated no-network focused test/lint workflow.
- Engine introduction: `bb12860ebc1c349e8c8ff8fdbac33460a1f0da86`.
- Formation snapshots/spread accounting: `6ea48be62762c5dec7f09fa8ad38e31f0d64a8d3`.
- Input/denominator hardening: `85071da89af603a00df2e6c69af6bc20cfa85c3f`.
- Initial focused tests: `9572e4c29cabffa725b7847bbed2bd0683ecdf74`.
- Import-lint correction: `f299720203519849e5b87ec5f6bba8954a14a0e2`.
- Appendix A nonpositive book-equity exclusion: `111a45c3279bf2a29756497b7f838a3327afd2c3`.
- Regression test for nonpositive book equity: `5a4b07933845b5c6dd813d4a37a50660ceb62440`.

## 4. Validation state — 2026-12-02

- The focused test file contains **11 tests**. It has not yet been executed on the current head.
- The repository's existing `.github/workflows/ci.yml` does not include this test file. Its generic unit-test step runs only `tests/test_indicators.py`; the current paper needs its own focused workflow.
- The latest pre-fix CI run on the engine-introduction commit, [46946791125](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46946791125), failed in the unrelated BestFolio test `test_annual_rebalance_drifts_then_resets_on_day_252` with `AttributeError: LazyPortfolioAlgo has no attribute last_rebalance`. Do not attribute that failure to this paper.
- The paired code-quality run [46946791122](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46946791122) failed Ruff I001 in the new module's import block. Commit `f299720` removed the unnecessary `Mapping` import and uses the built-in `dict` annotation; this correction has not yet been rerun by Actions.
- No GitHub Actions runs were associated with commits `f299720`, `111a45c` or `5a4b079` when checked. No passing test/lint claim is made for those changes.
- No empirical output, CAGR, Sharpe, drawdown, table match, or promotion decision is claimed.

## 5. Data and replication blockers

The public repository's `data/` directory contains French factor/industry panels and market price caches, but no CRSP/Compustat/CCM panel for this paper; no `data_cache/` directory is present. A French factor or industry proxy is not a substitute for the eight stock-level anomaly portfolios.

The current engine consumes pre-linked PERMNO data and requires an explicit `accepted_date`/`available_date` field for annual fundamentals. The paper itself does not name that timestamp. Before empirical work:

1. Obtain a licensed WRDS/CRSP/Compustat export or an author-provided panel that covers the stated July 1963–December 2016 sample. Preserve the raw vintage and source manifest.
2. Resolve CCM link validity and any common-stock/exchange filters from the author source. Do not infer filters from generic Fama–French conventions.
3. Supply CRSP monthly returns with delisting returns, daily prices for the 50/200-day signals, December market equity, June prices, annual Compustat items and a documented availability-date field.
4. Resolve what happens to a holding after its delisting return. The simulator currently fails closed when a held stock has a missing return; do not forward-fill or replace it with zero.
5. Identify the paper's money-market return source. The engine accepts a cash-return series but the SSRN draft reviewed here does not name its identifier.
6. Rebuild the original, volatility-managed, alpha-managed and trend-managed legs; compare Tables 1–3. Then implement turnover/break-even-cost Table 7 and the paper's factor-adjusted/robustness tables.

## 6. Exact next action

**Do not run a proxy backtest.** First build a fail-closed input adapter for a verified author/WRDS export, with explicit schemas and provenance for CRSP daily/monthly data, Compustat annual data, CCM link history and delisting status. Add tests for link-date boundaries, delisting-to-cash handling, and the source's sample start/end. If no licensed or author data is available, stop at the validated pure-logic layer and keep the paper marked partial/data-blocked.
