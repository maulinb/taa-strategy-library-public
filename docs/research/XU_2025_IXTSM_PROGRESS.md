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


## 2026-11-29 independent stress checks and accounting correction

- Confirmed focused GitHub Actions run `46268285792` completed successfully: **10 passed in 2.04s**. The workflow is running; the earlier queued state was stale.
- Ran an independent local formula-level stress harness over 1,500 synthetic business-day observations. Signal values stayed in the three permitted states, overlapping vintages expired as expected, weights remained fully invested, and transaction costs reduced terminal wealth (gross 1.101611 vs net 1.001177 in this synthetic path).
- The stress path exposed an important interpretation: between monthly rebalances, a drifted short notional can exceed 100% of NAV (minimum SPY weight -1.0373 in the local path). This is a natural consequence of self-financing weight drift, not an extra target leverage instruction. The prior bounded-weight test used a smoother path and did not cover this case; a dedicated regression now protects the intended drift behavior.
- Accounting audit found the strategy-specific transaction-cost layer changed `r` and `r_log` but left `r_ex_cash` and asset-level attribution gross. It now subtracts the same net return drag from excess return and the CASH attribution bucket. New tests cover those consistency rules.
- Commits: `c746c99` (net cost attribution), `12165a6` (stress and accounting tests), `acc4444` (test semantics correction).
- The above code/test changes have triggered a new focused workflow run; do not treat these newest additions as CI-certified until that run completes.


- Follow-up completed: expanded I-XTSM run `46269235131` passed **11 tests in 2.17s**; strict changed-file Ruff lint and format checks passed. Main CI run `46269245042` passed syntax, import gate, tier-2 builder smoke, strategy smoke, unit tests, secret scan, and dependency audit.
- The main CI's non-blocking `prices_daily` scanner reported one Tier-1 and six Tier-2 findings in unrelated existing strategies (`strategy_sharpe_ratio_stop_reentry.py`, `strategy_kumarmargin.py`, `strategy_overnight.py`, `strategy_sector_graph.py`, `strategy_stockmom.py`, `strategy_ttmsqueeze.py`, `strategy_vixbackreentry.py`). This is not an I-XTSM failure; it flags broader runner/data-injection concerns and is left untouched to avoid changing unrelated algorithms.
- Added two more causality/edge-case regressions: mutating the current month prices cannot alter the already-formed month-t signal across all five K values; exactly zero stock momentum maps to cash, not short. Commit `e3797f9`.


- Data-vintage/source audit: current S&P DJI index page lists Industrial Metals first value date 1976 and launch date 1991, while the April 2026 S&P GSCI methodology table lists SPGSIN launch date 2007-05-07 and base date 1970-01-02. These source fields conflict; neither establishes that a vendor's full daily history is freely downloadable or that pre-launch history is live rather than back-tested. Keep the paper replication marked blocked on an authenticated/verified historical series and exact index return variant (spot vs excess vs total return). Source refs reviewed: S&P DJI index page and April 2026 methodology PDF.


## Paper timing correction from full-text footnote audit

- Retrieved and audited the publisher's full text. Footnote 2 explicitly says the stock momentum lookback **excludes the most recent month's return**; the main text separately defines the GSCI-IND signal as the past one-month return. The earlier stock formula inadvertently included month t−1. Corrected it to use the K-month stock return ending at t−2, while leaving the metals signal as the one-month return ending at t−1. This asymmetry is intentional and is now stated explicitly in code and spec.
- Added tests that perturb the most recent completed month: the stock momentum signal must not change, while the metals one-month signal must change. Also changed the skip-month regression so a sharp most-recent-month SPY reversal is excluded from the stock signal.
- This is a substantive strategy correction; all prior I-XTSM CI passes apply to the earlier timing implementation only. New CI is required before the corrected version can be considered unit-tested.
- The publisher's data availability statement says the data are available from the corresponding author on reasonable request. Paper tables report 1990–2023 and SPY bid/ask analysis from Feb 1996–Dec 2023; exact replication therefore requires obtaining the authors' data or a licensed DataStream/Bloomberg-equivalent source, not merely substituting DBB/BIL.
- Paper text and footnote reviewed from the publisher's full text (DOI 10.1111/acfi.70001).


- Corrected timing regression result: focused run `46274377743` on commit `0cdcfe1` passed **13 tests in 2.94s**, including the corrected skip-month fixture and asymmetric signal-lag tests. The subsequent strict Ruff run caught formatting-only issues in the test file; these were corrected in `e5ec59c`. The formatting fix did not change test logic. New CI and Ruff runs are queued for `e5ec59c`.
- Attempted an independent full local checkout/test run from the execution container, but outbound DNS to GitHub is unavailable there (`Could not resolve host: github.com`). I therefore do not claim a local pytest run; the successful focused pytest result above ran on GitHub's hosted runner.
- The paper's publisher text confirms the authors use DataStream for S&P 500 and GSCI-IND data, Refinitiv bid/ask SPY data for Feb 1996–Dec 2023, and exclude SPY dividends in the ETF experiment. The full 1990–2023 replication and exact Table 11 replication are separate data tasks; our Yahoo adjusted-close SPY/BIL implementation is a tradable approximation, not a reproduction of those exact vendor datasets.


## First committed-data proxy backtest (all 25 K/H cells)

- Added `research/sandbox/run_xu_2025_ixtsm_proxy.py` and extended the focused workflow to execute all 25 combinations on the repository's committed daily data, with 0.5% one-way turnover costs and same-window SPY/BIL benchmarks.
- Focused run `46274791169` completed successfully: **13 unit tests passed in 2.48s**, and the 25-portfolio proxy backtest executed successfully.
- Data intersection: **2007-05-30 to 2026-10-15**, 4,877 daily observations. DBB raw close is used only for the industrial-metals signal; SPY unadjusted close for equity returns; BIL adjusted close for cash. The cached sample currently ends Oct 15, 2026.
- Best proxy cell is the paper's (12,3): net terminal wealth **6.419x**, CAGR **10.07%**, excess Sharpe **0.579**, max drawdown **−34.10%**. Gross terminal wealth is 7.073x; estimated cumulative cost drag is 0.653x.
- Same-window SPY buy-and-hold: terminal wealth **5.029x**, CAGR **8.69%**, excess Sharpe **0.450**, max drawdown **−56.47%**. BIL buy-and-hold: terminal wealth **1.308x**, CAGR **1.40%**, max drawdown **−0.78%**.
- Preliminary read: on this DBB/BIL proxy and stale committed cache, (12,3) beats SPY buy-and-hold on CAGR and materially reduces drawdown, but still has a substantial 34% drawdown. This is a promising proxy result, **not** an exact paper replication, not an out-of-sample result, and not a claim of live trading performance.
- The first proxy run exposed a direct-execution import-path issue; fixed in `c225b2b`. Ruff then found style-only formatting differences; the test-file import/spacing and proxy-runner formatting fixes are in `680da2a` and `91577b1`. Latest focused test/real-data rerun is pending.


## 2026-11-29 — latest hosted validation and data-source probe

- Focused workflow run `46275211112` completed successfully on commit `313538b`: **13 tests passed in 2.80s**, all 25 proxy portfolios completed, and the official-index history probe ran.
- Yahoo Finance's chart endpoint returned exactly one observation (2026-11-27) for each of `^SPGSIN`, `^SPGSINP`, and `^SPGSINTR`; `SPGSIN` returned no data. These are not usable historical series. `^GSPC` returned daily history from 1970-01-02 and SPY from 1993-01-29. The official GSCI-IND series therefore remains unavailable through this Yahoo route; continue with licensed DataStream/Refinitiv/Bloomberg or author-supplied data rather than treating the one-row quote as history.
- The focused workflow's strict changed-file Ruff lint and format checks passed on `313538b`. The main CI security scan, dependency audit, syntax check, strategy smoke tests, unit tests, import gate, and tier-2 builder smoke all passed. The non-blocking `prices_daily` scan failed with the existing repository-wide findings (1 Tier-1, 6 Tier-2); this is not specific to I-XTSM.
- Reconfirmed proxy sample metrics on the same committed cache: 2007-05-30 to 2026-10-15, 4,877 observations; I-XTSM (12,3) net terminal wealth 6.419x, CAGR 10.07%, excess Sharpe 0.579, max drawdown -34.10%; SPY buy-and-hold 5.029x, CAGR 8.69%, excess Sharpe 0.450, max drawdown -56.47%; BIL buy-and-hold 1.308x, CAGR 1.40%, max drawdown -0.78%. This is a DBB/BIL proxy, not a paper replication.
- Accounting audit: the strategy-specific cost function already deducted net costs from portfolio returns, excess returns, and CASH attribution, but left the `AlgoResult.fees` diagnostic ledger at zero because the generic fee engine is intentionally bypassed to avoid its legacy turnover timing. Corrected the ledger so the CASH fee column equals the custom daily net drag; added a regression that verifies the ledger/return reconciliation. Awaiting focused CI for this final accounting adjustment.
- Exact replication remains gated on the authors' DataStream/Refinitiv inputs (especially the GSCI-IND series and SPY bid/ask), plus a proper risk-free return index. DBB and BIL remain clearly labeled approximations.


## 2026-11-29 — official index series variants and robustness workflow

- Rechecked the official S&P DJI Industrial Metals page. It exposes distinct **Spot**, **Excess Return**, and **Total Return** variants, with identifiers `SPGSIN`, `SPGSINP`, and `SPGSINTR` (Bloomberg); these are not interchangeable. Spot reflects futures contract price levels; excess return adds roll return; total return also includes collateral yield. The paper's generic GSCI-IND label does not, by itself, settle which vendor variant was used, so this remains a replication decision requiring the paper's data appendix/authors' source file. Official page currently lists launch date May 1, 1991 and first value date Dec 30, 1976; do not mistake pre-launch back-history for live index publication.
- Yahoo chart probe returned only one observation for all three official ticker variants, so the current public Yahoo route remains unusable for historical daily observations. The official S&P page exposes an Export control, but the web listing alone does not establish anonymous downloadable full-history access.
- Added a configurable cost-grid option to the proxy runner and changed focused CI to run **0, 25, 50, and 100 basis-point** one-way turnover cost cases across all 25 K/H combinations. This will reveal whether the best (12,3) cell and its risk profile are robust to trading costs, rather than reporting only the 50bp case. CI is pending.
- The fee-ledger regression was tightened to ignore the expected initial NaN in the base AlgoResult fee row while requiring all non-CASH fee attribution to remain zero.


- Fee-ledger correction validation: focused workflow run `46280034075` reached the unit-test step and passed **13/13 tests** on the fee-ledger version. Code-quality run `46280034070` passed strict changed-file Ruff and formatting. The same focused job is continuing through the 25-cell baseline proxy rerun and Yahoo probe.
- Cost-grid code-quality run `46280085533` passed strict changed-file Ruff and formatting. The 0/25/50/100bp backtest workflow `46280085517` is still running; do not record sensitivity results until its CSV output is available.


## 2026-11-29 — final focused cost-grid validation

- Fixed the proxy runner's zero-cost reporting path: gross portfolios intentionally do not receive a transaction-cost diagnostic, so the runner now treats absent turnover as zero. Fixed Ruff formatting on the follow-up commit.
- Final focused workflow run `46281123188` on `a11a988` completed successfully: **13/13 tests passed**, all 25 (K,H) combinations ran at **0, 25, 50, and 100 bp** one-way turnover costs, the output CSV was produced, and the Yahoo history probe completed. Strict changed-file Ruff and the repository CI also passed on this commit.
- For the paper's preferred (12,3) cell, across the 2007-05-30–2026-10-15 proxy sample (4,877 daily observations): 0 bp → terminal wealth **7.073x**, CAGR **10.62%**, excess Sharpe **0.609**, max drawdown **−34.10%**; 25 bp → **6.738x**, **10.35%**, **0.594**, **−34.10%**; 50 bp → **6.419x**, **10.07%**, **0.579**, **−34.10%**; 100 bp → **5.825x**, **9.52%**, **0.548**, **−34.10%**. The (12,3) cell remains the highest-terminal-wealth configuration at each tested cost level.
- Same-window SPY buy-and-hold remains **5.029x**, **8.69% CAGR**, **0.450 excess Sharpe**, **−56.47% max drawdown**; BIL buy-and-hold **1.308x**, **1.40% CAGR**, **−0.78% max drawdown**.
- Interpretation: the result is cost-resilient within the tested 0–100 bp range on this proxy dataset and has substantially lower drawdown than SPY buy-and-hold, but a **34.1% drawdown is still material**. This remains an in-sample historical proxy backtest, not a live result or exact replication. The metals input is DBB, not official GSCI-IND; cash is BIL, not the paper's exact Treasury-bill/bond return series; SPY close data also do not reproduce the paper's bid/ask execution experiment.
- Yahoo's 2026-11-27 probe again returned only one daily row for each of `^SPGSIN`, `^SPGSINP`, and `^SPGSINTR`, and no history for `SPGSIN`; `^GSPC` and SPY histories were available. Licensed DataStream/Refinitiv/Bloomberg or author-supplied data are still required for exact replication.
- Status: **implementation and proxy validation complete; exact paper replication remains data-blocked.** Do not spend more time trying the same Yahoo ticker endpoint. Move on to the next distinct Zhou paper, while leaving the exact-data limitation clearly documented.
