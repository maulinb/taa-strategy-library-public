# Guofu Zhou Author-Paper Implementation Hunt — 2026-11-28

## Author identity
The supplied SSRN author URL uses `per_id=16976`, which resolves to **Guofu Zhou**, Washington University in St. Louis, Olin Business School. SSRN lists 169 scholarly papers:
https://papers.ssrn.com/sol3/cf_dev/AbsByAuth.cfm?per_id=16976

This is not Valeriy Zakamulin. Do not attribute Zakamulin's moving-average papers to this author.

## Existing implementations / avoid duplication
- Han, Liu, Xu & Zhou, **“Sharpe Ratio Timing with Stop Loss and Reentry”**, SSRN 5511318: already implemented in `research/sandbox/sandbox_strategy_ssrn5511318.py`. It remains a reconstruction pending a matched original data vintage.
- Han, Zhou & Zhu (2016), **“A Trend Factor: Any Economic Gains from Using Information over Investment Horizons?”**: already implemented as `strategy_trendfactor.py`.
- `research/sandbox/sandbox_strategy_slmom.py` and `research/sandbox/sandbox_strategy_stoplossmom.py` implement the Han, Zhou & Zhu (2016) 15% stop-loss rule as part of a later Sadaqat et al. (2026) US-PIT adaptation, with alternative stop execution assumptions. They are not a full CRSP 1926–2013 replication of the original Han-Zhou-Zhu study; do not duplicate the rule without a clear reason.
- `strategy_maxsharpe.py` is an AllocateSmartly tangency-portfolio reconstruction, not Sharpe-ratio market timing.

## Candidate paper queue
1. **Han, Zhou & Zhu — “Taming Momentum Crashes: A Simple Stop-Loss Strategy”**, SSRN 2407199. The 15% stop mechanism is already represented in `sandbox_strategy_slmom.py` / `sandbox_strategy_stoplossmom.py`; a separate original-sample CRSP replication would only be worthwhile if CRSP data and original portfolio construction can be matched. Not a direct ETF TAA algorithm.
   https://ssrn.com/abstract=2407199
2. **Han, Yang & Zhou — “A New Anomaly: The Cross-Sectional Profitability of Technical Analysis”**, SSRN 1656460. Moving-average timing applied to volatility-sorted portfolios; a distinct candidate with potential portfolio-level timing application.
   https://ssrn.com/abstract=1656460
3. **Zhu & Zhou — “Technical Analysis and Theory of Finance”**, SSRN 968216. Asset-allocation application of moving-average rules under return-predictability uncertainty. Extract the exact benchmark, signal, and allocation rules before deciding whether it is independently implementable.
   https://ssrn.com/abstract=968216
4. **Zhou & Zhu — “A Theory of Technical Trading Using Moving Averages”**, SSRN 2326650. Primarily theoretical; review for a distinct implementable rule, but do not invent one from the model.
   https://ssrn.com/abstract=2326650
6. **Gao, Han, Li & Zhou — “Market Intraday Momentum”**. Requires intraday data; defer until an accessible source dataset and exact strategy rules are established.
7. **Li, Yuan & Zhou — “Systematic Momentum: A New Class of Price Patterns”**. Potential cross-sectional/intraday research strategy; review data requirements and exact signal construction before prioritizing.

## Implementation rules for this project
- Work directly on `main` in `research/sandbox/`; do not create research branches for this author project unless the user explicitly asks.
- Keep each paper's implementation and tests in the sandbox. Do not add production registry entries or modify shared framework code without separate approval.
- Every module should have a hard-coded `main()`, no CLI prompts, and follow the repository `Algo` / `AlgoResult` contract when it can be represented as an allocation strategy.
- The base runner applies the single next-session execution lag. Returned weights are decision-date weights; do not add a second shift.
- No look-ahead. Use point-in-time universes and data where the paper requires them; disclose survivorship/data-vintage limitations.
- Preserve the source PDF, extracted text, rule sheet with page/equation references, implementation, tests, and backtest report on `main`.
- Label each result as strict replication, close replication, or rule reconstruction. Never call a proxy-data result a paper replication without matching the paper's data and published tables.
- For every candidate, first extract exact rules and data requirements, then implement, test timing/no-lookahead, run paper-period validation, and only then run broader SPY/ETF robustness experiments.

## Current implementation sequence

1. **SSRN 5511318:** source rules and code audit complete; 19 focused tests and the proxy backtest passed. Table 2 replication remains unresolved because same-day equation scoring is much too strong and causal-next results still differ from the paper.
2. **SSRN 1656460:** TM/HM regressions and subperiod diagnostics implemented; 19 focused tests, French size-proxy build, and proxy backtest passed. The primary CRSP volatility-decile dataset is still the blocker.
3. **SSRN 2407199:** the 15% stop-loss adaptation is already represented in the SLMOM sandbox; only pursue a separate implementation if the original CRSP portfolio construction can be matched.
4. Continue the remaining distinct candidates only after source PDF, exact rule sheet, data requirements, and implementation status are reconciled. Keep all new work on `main`.

## Current SSRN 5511318 audit status

- Source PDF: `docs/literature/ssrn-5511318.pdf`; extracted text: `research/paper_text/ssrn-5511318.txt`.
- Code/tests: `research/sandbox/sandbox_strategy_ssrn5511318.py`, `tests/test_ssrn5511318_sandbox.py`; equation-referenced rule sheet: `docs/research/han_liu_xu_zhou_2026_sharpe_ratio_timing_rule_sheet.md`.
- Focused workflow [46227322553](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46227322553) passed 19 tests and completed the five-year walk-forward proxy backtest.
- A monthly boundary timing fix now separates paper-equation same-day scoring from causal next-session execution. The paper-equation path changes the gate on the first trading day of the new month; the causal close-decision path sets it at the prior close.
- Table 2 is not reproduced. On the proxy, same-day equation stop/stop-reentry Sharpe ratios are 1.335/2.534, while causal-next Sharpe ratios are 0.358/0.341. Neither matches the paper's 0.47/0.57. Do not present either as a verified paper result.
- Remaining: obtain the original S&P/RF return series and resolve stop-day/reentry-day return attribution from Eqs. (37)–(40). The current implementation remains a rule reconstruction, not a numerical replication.

## 2026-11-29 continuation log — direct commits to main

### Han, Liu, Xu & Zhou (2026), SSRN 5511318
- Found and corrected a month-boundary mismatch between the paper-equation same-day scoring path and the causal close-to-next-session Algo path. The paper-equation selector now switches the monthly Sharpe gate on the first trading day of the new month; causal weights continue to set the next month's gate at the prior close.
- Added a regression test proving the old month's gate is used for its final return in paper-equation scoring, while causal close weights carry the next month's gate for the following session.
- Focused workflow run [46227322553](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46227322553) passed: 19 production/sandbox tests and the rolling five-year backtest completed; artifact uploaded.
- Proxy results do not match Table 2 for stop and stop/reentry. The same-day equation interpretation yields implausibly high Sharpe (1.335 and 2.534); causal-next yields 0.358 and 0.341. Neither is a verified replication. Original S&P/RF data and exact stop-day/reentry-day attribution remain open.
- Code commit: `36e6cc99f47a55b97a31464f3a34b72c597155bd`; regression test: `31cabb7de82603a93bdb32dac09cf8d0b1f186d5`; formatting: `d765145dcc74fa025d9fed8768ec385f5e1d29da`; rule-sheet update: `8a7ce847925a79a3d7b3b89de07f5d0c0f03602e`.

### Han, Yang & Zhou (2013), SSRN 1656460
- Reopened the primary August 2011 PDF and verified the market-timing equations and Table VIII.
- Added Treynor–Mazuy quadratic market timing (Eq. 7) and Henriksson–Merton option-like market timing (Eq. 8) regressions to the existing MAP factor sensitivity output. Coefficients and Newey–West t-statistics are now reported for the quadratic market term and positive-market interaction.
- Extended the HAC helper to return all regression coefficients and t-statistics; added synthetic regression tests and output-schema assertions.
- The paper specifies Newey–West robust inference but the inspected text does not pin down a truncation lag; current configurable default remains five lags and is not claimed as the exact paper bandwidth.
- Code commit: `b17c4930bc585a6e6ff8de8fa583807c15b0295d`; tests: `fe4c78a3fb49d84c820f2c16b2874c57ee940285`; paper-spec update: `3917b1e8196903bfb41ffb8caba70431d96014aa`.
- The proxy workflow is now complete (run 46227863307); TM/HM and subperiod outputs are recorded in `research/hunts/zhou_ssrn1656460_size_proxy_backtest_20261129.md`. The CRSP equal-weighted NYSE/Amex volatility-decile sample remains the main replication blocker.

All changes above were committed directly to `main`. No new branches were created.

### Han–Yang–Zhou (2013) proxy workflow completed — 2026-11-29

Focused Actions run [46227863307](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46227863307) completed successfully:
- Focused tests passed.
- French value-weighted size-decile proxy build passed (11,707 daily observations, 1963-07-01 to 2009-12-31).
- Full five-lookback MA timing, MAP factor/HAC, TM/HM and subperiod proxy backtest passed; report artifact uploaded.

Key 10-day results on size deciles: timing CAGR ranged from 9.63% (smallest decile) to 36.28% (largest); MAP mean ranged from -0.23% to 18.92%. For the largest size decile, CAPM alpha was 21.06% (t=13.94), FF3 alpha 22.98% (t=17.87), TM squared-market coefficient 1.112 (t=2.64), and HM up-market interaction 0.170 (t=4.14). These are strong proxy diagnostics but not paper results: the paper's primary portfolios are equal-weighted CRSP idiosyncratic-volatility deciles, not French value-weighted size deciles.

The highest size-decile 10-day MAP mean falls from 22.82% in 1963–1986 to 15.04% in 1986–2009 and 5.97% in 2004–2009; its HM interaction is no longer significant in the recent period. The detailed summary is committed at `research/hunts/zhou_ssrn1656460_size_proxy_backtest_20261129.md`; the full 66 KB output remains as an Actions artifact.

This closes the focused implementation/proxy-test gate, not the original CRSP replication gate. Next priority is sourcing/reconstructing the paper's actual volatility-sorted portfolios and matching Tables I–VIII.

### Han–Yang–Zhou (2013) primary CRSP input contract added — 2026-11-29

Added `research/sandbox/prepare_zhou_ssrn1656460_crsp_volatility_deciles.py`. It consumes a user-supplied licensed CRSP daily stock-file extract (permno/date/ret/retx/exchcd, optional shrcd/dlret) plus daily French factors; forms each year's deciles using prior-calendar-year daily-return volatility; reverses CRSP's high-to-low numbering so decile 1 is low volatility; builds separate equal-weighted total-return and ex-dividend price indices; and returns an auditable annual membership table. It never downloads or redistributes licensed CRSP data.

Synthetic tests were added for annual formation, no-lookahead membership, equal-count deciles, delisting-return handling, factor scaling, case-insensitive factor headers, and missing factor values outside the sample. The focused workflow trigger has been updated to include the new builder. **These newest builder tests are not yet confirmed green**; the latest generic Ruff/syntax checks are queued. The licensed CRSP extract itself is still needed for a primary-paper replication.

## 2026-11-29 continuation — expanded paper inventory and conditional models

### Han, Yang & Zhou (2013), SSRN 1656460
- Added the conditional FF3 model from Eq. (10): lagged Z variables and their interactions with the contemporaneous market excess return. The implementation is generic so it can accept the paper's monthly sentiment change, BAA-minus-AAA default spread, Pastor–Stambaugh liquidity factor, and combined specification.
- Added conservative monthly-to-daily availability mapping: a monthly observation is only carried into the following calendar month, then the conditional regression applies the paper's additional one-trading-observation lag. This prevents same-month lookahead.
- Added Table X state regressions: FF3 plus NBER recession dummy and prior-252-trading-day up-market dummy. The up-market state is built strictly from completed past returns; the recession dummy is a retrospective explanatory state, not a tradable signal.
- Added synthetic tests for conditional coefficient recovery, lag integrity, monthly availability, and state-regression output. Focused Actions validation for these additions is queued under run [46228646462](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46228646462); do not call the new code validated until it completes.
- The repository now also has a licensed-input CRSP builder at `research/sandbox/prepare_zhou_ssrn1656460_crsp_volatility_deciles.py`, with synthetic construction tests. It uses prior-year volatility, annual membership, equal-weighted daily returns, separate ex-dividend price-return indices, and daily factors. No licensed CRSP stock file has been supplied, so the actual primary-data replication is still blocked.
- The French size-proxy backtest report remains available at `research/hunts/zhou_ssrn1656460_size_proxy_backtest_20261129.md`. Its results are a robustness proxy, not the primary CRSP replication.

### Additional Guofu Zhou coauthor papers found
The author-specific inventory now includes these distinct candidates and explicitly avoids treating adjacent existing strategies as their implementation:
- Gao, Han, Li & Zhou, *Market Intraday Momentum* (SSRN 2440866): 30-minute data blocked.
- Detzel, Liu, Strauss, Zhou & Zhu, *Learning and Predictability via Technical Analysis* (SSRN 3115846): daily Bitcoin/stock MA-ratio forecast; no dedicated code.
- Han, Huang & Zhou, *Anomalies Enhanced* (SSRN 2624650): monthly anomaly-portfolio rebalancing; no dedicated code.
- Huang, Li, Wang & Zhou, *Time-Series Momentum: Is It There?* (SSRN 3165284): bootstrap/predictability study; generic TSMOM strategies are not a replication.
- Li, Yuan & Zhou, *Systematic Momentum* (SSRN 4062260): distinct systematic-component momentum; no dedicated code.
- Li, Yuan & Zhou, *Episodic Factor Pricing* (SSRN 6083826): separate factor pricing-on/off classifier; full paper and historical cross-sectional data blocked.
- Gao, Li, Yuan & Zhou, *The Anatomy of Industry Momentum* (SSRN 6371558): empirical reversal/decomposition study; not a standalone TAA rule.

Updated documentation:
- `docs/research/ZHOU_AUTHOR_PAPER_INVENTORY.md` is the curated paper/code/status matrix.
- `docs/LITERATURE.md` now has a supplemental Zhou/coauthor bibliography section; the existing core bibliography count is deliberately not inflated.
- The list is not a complete review of all 169 SSRN author records.

### 2026-11-29 extended author-page sweep — additional strategy-relevant papers

A second sweep of Guofu Zhou's current working-paper page found more distinct research beyond the first technical-analysis/asset-allocation list. These are inventoried separately; no strategy is claimed implemented merely because a related repository module exists.

- Beckmeyer, Filippou & Zhou, *A New Option Momentum: The Role of the Systematic Component* (SSRN 4404190): latent option-return factor decomposition; systematic-component momentum; option/underlying characteristic data required.
- Beckmeyer, Filippou, Zhou & Zhou, *Intraday Option Reversals* (SSRN 5081696): half-hour zero-delta straddle reversal; intraday option quote/trade data required.
- Da et al., *Intraday Option Return Predictability* (SSRN 5018430): same half-hour straddle continuation across days plus within-day reversal; intraday option data required.
- Tang, Zhou & Zhou, *Option Expected Hedging Demand* (SSRN 4729672): real-time option elasticity-of-delta / expected hedging demand predicts stock returns up to five days, then reverses; option-flow data required.
- Liu, Mao, Tang & Zhou, *Ex-Ante Risk Premia on Earnings Announcements* (SSRN 4342267): option-implied earnings-event premia and a market-timing overlay; OptionMetrics and event calendar required.
- Liu, Lu, Xu & Zhou, *Market Risk Premium Expectation* (SSRN 4310213): option-theoretic bound combined with traditional market predictors; potential market-timing signal.
- Chen, Hao, Yu & Zhou, *Leading Stocks and the Stock Market Expected Returns* (SSRN 4768908): machine-identified negative leaders predict aggregate market returns; point-in-time stock panel required.
- Gao, Li, Yuan & Zhou, *Systematic Momentum in Corporate Bond Returns* (SSRN 4374766): systematic-component bond momentum; bond-level data required.
- Gao, Li, Yuan & Zhou, *Momentum and Factor Momentum: A Re-Examination* (SSRN 5057525): betting-against-systematic factor and factor-momentum spanning tests; empirical replication, not a standalone TAA rule.
- Liu & Zhou, *Maximizing the Sharpe Ratio: A Genetic Programming Approach* (SSRN 3726609): direct GP optimization of spread portfolios and all-stock Sharpe.
- Liu & Zhou, *Optimal Portfolio Choice with Economic Constraints: A Genetic Programming Approach* (SSRN 4674858): direct GP portfolio-weight mapping under economic constraints.
- Filippou, He, Li & Zhou, *ETFs, Anomalies, and Market Efficiency* (SSRN 4056260): 200+ anomalies and Russell reconstitution design; empirical ownership/efficiency study rather than a direct allocation rule.

These additions bring the curated Zhou/coauthor inventory to a wider research map, but it remains deliberately selective. Guofu Zhou's SSRN author page lists 169 records; a record-by-record review is still not complete.

Further sweep of the current author working-paper page identified three additional high-priority candidates:
- Liu, Meng, Zhang & Zhou, *Narrative Risk and Expected Market Returns* (SSRN 4344929): WSJ-derived narrative risk measure from 1926–2024; potential aggregate market timing signal, but publication-time and LLM look-ahead controls are essential.
- Han, Zhou & Lu, *Long-Short Is Not Enough: Representing Characteristic-Return Relations* (SSRN 5145529): full ranked cross-section portfolio construction, potentially useful for improving Top-N momentum/anomaly Sharpe and drawdowns.
- Jiang, Li, Tong & Zhou, *Market Risk Premium: Best Linear Predictor in High Dimension* (SSRN 4995238): high-dimensional single optimal factor for market risk-premium prediction.

These were added to the curated author inventory and supplemental bibliography. They remain unimplemented until the full papers, appendices, and required point-in-time datasets are recovered.

### Focused-test correction after first 2013 run

The first focused run, [46228646462](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46228646462), reported 26 passed and one failure. The only failure was in the monthly-to-daily alignment test: it incorrectly expected the final monthly observation to disappear in May. The implementation correctly forward-fills the last available monthly observation until a newer observation arrives. Corrected the test expectation (May remains at the March observation's value); rerun is triggered by commit `c6acee05a7902fe4b64025ad0647e076a0fd01f1`. This is a test expectation correction, not a change to the alignment algorithm. The same run's French size-proxy build and proxy-backtest jobs both passed; only the focused test job failed.

## Algorithm completion push — 2026-11-29

### Zhu & Zhou (2009), SSRN 968216 — executable, tested, rejected for production
- Extended the existing \`EstimatedGeneralizedMATiming(Algo)\` with a separate ex-dividend signal-price input, explicit optional weight bounds, drift-aware one-way transaction costs, and limited-liability stop at account ruin.
- Added a live SPY workflow using the shared 1999–2026 cash-dividend total-return panel and daily risk-free series.
- Follow-up workflow [46236370438](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46236370438) passed 11 focused tests and completed the live backtest; strict Ruff changed-file validation passed in [46236370455](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46236370455). Full live workflow [46236370438](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46236370438) passed tests, live panel build and live backtest; strict Ruff validation passed separately.
- Live results: unconstrained theoretical GMA -23.23% CAGR / -0.194 Sharpe / -99.98% MaxDD gross; 10–50 bps causes account ruin. Long-only overlay 3.65% / 0.187 / -34.73%; geometric 200-day MA benchmark 5.68% / 0.366 / -20.00%; buy-and-hold 6.59% / 0.321 / -56.47%.
- Decision: retain as a completed negative result; do not promote. The daily single-SPY application is not the paper's monthly calibrated-utility replication.

### Zhou, Zhu & Qiang (2012) — executable, tested, rejected for production
- Completed constant-vol and point-in-time GARCH(1,1) causal \`Algo\` implementations, separate ex-dividend signal prices, a historical 1926–2011 panel, a live SPY panel built from raw closes plus Yahoo cash dividends, and drift-aware 0/10/25/50 bps costs.
- Workflow [46234777447](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46234777447) passed 26 tests and completed the refreshed live backtest through 2026-11-27.
- Live GARCH GMA: 2.59% CAGR / 0.148 Sharpe / -11.56% MaxDD gross; 25 bps 2.16% / 0.039 / -12.69%. 200-day MA 5.45% / 0.348 / -20.87%; buy-and-hold 6.59% / 0.321 / -56.47%.
- Decision: no production promotion. It is a drawdown-reduction overlay candidate but loses materially on CAGR and Sharpe.

### Han, Yang & Zhou (2013), SSRN 1656460 — pipeline repair in progress
- Fixed a self-dependency cycle in \`.github/workflows/test-zhou-1656460.yml\` so the conditional-predictor build now follows the size-proxy build and the backtest waits for both artifacts.
- Restored the intended monthly predictor carry-forward until the next monthly observation; the test explicitly expects the latest released value to remain available in later months.
- Added missing NumPy import to the public predictor builder and bounded retry/backoff for slow public source downloads.
- Follow-up workflow [46236143174](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46236143174) now passes the focused tests and rebuilds the French size-decile proxy; the public conditional-predictor download/alignment job is in progress. The CRSP volatility-decile builder is present, but licensed CRSP data remains unavailable; French size-decile proxy is not the paper's primary sample.

All work remains committed directly to \`main\`; no branches or PRs were created.

### 2013 conditional-data download reliability — 2026-11-29 follow-up
The Pastor–Stambaugh liquidity input now uses Lubos Pastor's Chicago Booth faculty mirror rather than the older Wharton URL, which was stalling in hosted CI. The Chicago Booth mirror is also referenced by the current public tidyfinance downloader. The new focused workflow will validate the revised source alongside the Baker–Wurgler and FRED inputs.

### 2013 NBER input reliability — 2026-11-29
The hosted FRED `USREC` CSV endpoint repeatedly timed out. Replaced that network dependency with a deterministic monthly series built from the official NBER peak/trough chronology: the peak month remains expansion, recession begins the following month, and the trough month is included. Added regression tests for the 1969–70 and 2007–09 cycles. This is the same retrospective NBER state concept used in the paper; the state remains explicitly non-tradable because the dates are announced after the fact.


## 2026-12-05 — Huang, Li, Wang & Zhou (2020), SSRN 3165284 full-text review

- Read the full 61-page author manuscript (submitted 2019-04-13) and confirmed the paper is an econometric reassessment of MOP time-series momentum, not a new stand-alone allocation algorithm. Added the equation/method/data/result rule sheet at `docs/research/huang_li_wang_zhou_2020_tsmom_is_it_there_rule_sheet.md`.
- Exact sample: 55 futures/forwards (24 commodities, 9 developed equity indices, 13 government bonds, 9 currency forwards), Jan-1985–Dec-2015; daily excess returns on nearest/next-nearest contracts compounded to monthly. OOS forecast period Jan-2000–Dec-2015 after 15-year initial training. Paper reports asset-level mean IS R² 0.39%, 8/55 significant at 10%; mean OOS R² -0.67%, 45/55 negative, 3 significant at 10%.
- Pooled h=12 t-statistic is 4.34, but 1,000-rep wild-bootstrap and pairs-bootstrap 97.5th-percentile critical statistics are 12.53 and 4.83. Fixed-effect pooled t=3.37 remains unsupported. Paper's key strategy comparison is TSM (sign of trailing 12-month return) versus TSH (sign of cumulative return from sample start), both equal-weighted across currently investable assets. In 1986–2015 the TSM-minus-TSH mean return gap is 0.14% (p=0.19); FF4 alpha gap 0.10% (p=0.29), AMP3 alpha gap -0.02% (p=0.84). Long legs explain most of both strategies; short legs are insignificant.
- Overlap audit: many TSMOM algorithms exist, including Zakamulin 7318318's common-signal/own-signal comparisons, but none is this paper's exact 55-contract econometric/bootstrap study or TSH comparator. Do not duplicate a generic TSMOM strategy or describe it as this paper's implementation.
- **Status: SOURCE REVIEWED / RULE SHEET COMMITTED / EMPIRICAL IMPLEMENTATION DATA-BLOCKED.** The repository has no verified complete 55-instrument MOP daily nearest/next-nearest excess-return panel and contract-roll map. French equity data and ETF proxies are not acceptable substitutes. Exact next step: verify availability of licensed MOP futures data and contract-roll metadata; if absent, retain the blocker and move to the next downloaded paper. No empirical replication, code implementation, or strategy promotion is claimed.


## 2026-12-06 — Li, Yuan & Zhou (SSRN 4062260 / Management Science 2026): interim appendix audit

- Confirmed publication as *Systematic Momentum: A New Class of Price Patterns*, Management Science 72(8), 7254–7278 (2026), DOI 10.1287/mnsc.2024.08236; online 2025-11-25. The downloaded 69-page SSRN PDF remains at `docs/literature/ssrn-4062260.pdf`; SSRN metadata says revised 2026-06-30. The final publisher version and local PDF require version comparison.
- Inspected publisher Internet Appendix (19 pages). Verified Russell 1000 Jan-1993–Dec-2020 main sample, Russell 3000 robustness, 13 intraday periods (overnight 16:00–10:00 plus twelve half-hours), SYS/RET/RES decomposition (RES=RET−SYS), four SYS constructions (15 RP, 15 EL, 60 PCA, 60 LASSO), lagged-interval SYS decile portfolios held for the next interval, 13 individual interval portfolios and combined All portfolio. Low-frequency variants use lagged day/week/month SYS and hold the next corresponding period. Daily conditional SYS momentum uses top risk-concentration quintile; Equation (10) remains to be extracted.
- Appendix Table A.4 annualized long-short Russell 3000 results (1993–2020): All column 90.48% (t=23.89) for 15 RP, 94.95% (24.89) for 15 EL, 121.35% (26.89) for 60 PCA, and 131.52% (28.51) for 60 LASSO. Overnight returns: 9.42%, 10.54%, 14.88%, and 13.42%. These are paper-reported results, not local results.
- Main-text SYS estimation equations, anomaly standardization, fitting windows/tuning and risk concentration are not yet extracted. This is an interim appendix audit, not a full paper implementation specification.
- GitHub code search on main for systematic component momentum, systematic return momentum, risk concentration, and RP anomalies/PCA/LASSO returned no matching code. Generic cross-sectional/factor momentum and the Han–Zhou–Zhu trend factor are not equivalent.
- Added `docs/research/li_yuan_zhou_2025_systematic_momentum_interim_audit.md`. No strategy code, tests, empirical replication or production registration is claimed.
- Data gate: faithful work requires survivorship-aware 13-period intraday stock returns and point-in-time 15 RP/15 EL or 60 anomaly characteristics. Daily OHLCV, SPY or return-only momentum cannot substitute.
- **Exact next action:** inspect the three publisher replication-file downloads; extract and compare SYS equations and Equation (10) from final publisher PDF vs local SSRN revision; check local intraday/anomaly caches. If inputs are absent, mark DATA_BLOCKED and move to the next distinct paper rather than approximating SYS.
