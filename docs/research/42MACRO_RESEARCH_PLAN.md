# 42 Macro Strategy Research and Reconstruction Plan

**Status:** KISS, VAMS, Risk Matrix, Dispersion, Crowding, Dr. Mo, Positioning, and Macro Weather independent proxies implemented and historically validated; Probable Range event study validated; Four Horsemen public-data diagnostic dashboard implemented  
**Repository:** `maulinb/taa-strategy-library-public`  
**Initial implementation order:** KISS → VAMS → Macro Risk Matrix → Dispersion → Crowding  
**Last updated:** 2026-11-30

## 1. Objective

Build an independently researched, reproducible family of tactical-allocation and market-state models inspired by methodology that 42 Macro has described publicly.

The objective is to determine whether these independently specified models improve absolute and risk-adjusted returns, drawdowns, and regime resilience relative to appropriate benchmarks and existing strategies in this library.

This is **not** a claim that we can reproduce 42 Macro's complete proprietary models. We will not use, solicit, scrape, or reverse-engineer protected subscriber-only material. We will use public descriptions, independently sourced market/economic data, and clearly documented quantitative methods.

## 2. Source and provenance policy

Start with the public FAQ supplied for this research:

- [42 Macro KISS FAQ / implementation rules](https://42macro.com/embed-kiss) — maximum asset-class exposures, regime-conditioned targets, VAMS multipliers, and default ETFs.
- [42 Macro Education: GRID regimes](https://42macro.com/education) — bottom-up regime definitions and distinction between bottom-up and top-down confirming-market regime.
- [42 Macro FAQ: Where are the allocations of the KISS Portfolio?](https://42macro.com/faq/where-are-the-allocations-of-the-kiss-portfolio/) — member allocation publication location.

Verified public KISS construction rules (checked 2026-11-29): maximum exposure is 60% stocks / 30% gold / 10% Bitcoin; risk-on regimes (GOLDILOCKS/REFLATION) target 60/30/10; INFLATION targets 30/15/5; DEFLATION targets 30/30/5. Bullish/Neutral/Bearish VAMS scales each asset-class target by 100%/50%/0%. Standard default ETFs disclosed in the KISS FAQ are VT, GLDM, FBTC, and USFR.

The exact top-down GRID confirming-market calculation and VAMS formula are not disclosed in these sources. The sandbox candidate therefore uses a separately labeled bottom-up industrial-production/CPI quadrant proxy and an independent risk-adjusted momentum/trend proxy. It is not an exact KISS replica. The reproducible baseline reads the repository's committed FRED panel: INDPRO (industrial production, used explicitly as an activity proxy rather than GDP) and CPIAUCSL (CPI-U), each with a one-month conservative availability lag. The panel contains revised current-vintage observations, not frozen ALFRED vintages; historical revision bias remains a limitation. An optional ALFRED real-time-period path is now implemented in `data/pull_42macro_alfred_vintages.py` and `run_42macro_kiss_backtest.py --macro-source alfred`; it requires `FRED_API_KEY`, reconstructs each decision-date macro panel from release/vintage intervals, and is covered by synthetic revision-timing tests. The live ALFRED download and performance run remain pending a configured API key. The ALFRED mode uses quarterly real GDP (GDPC1) rather than the current-vintage baseline's INDPRO proxy; the proprietary top-down GRID/VAMS formulas remain unavailable. Both KISS and the shared proxy-validation runners now default to zero transaction costs; pass `--fee-bps 10` for the prior 10 bp sensitivity convention. Historical 10 bp tables below are retained as historical runs, not the current default.

**Latest reproducible KISS proxy run (2026-12-01):** The public-rule independent proxy backtest completed on GitHub Actions over 2018-06-26 through 2026-11-27 (2,118 daily observations). Using the current-vintage lagged macro panel (not ALFRED), the zero-cost result was 12.18% CAGR, -11.62% maximum drawdown, 1.365 Sharpe, and 8.72% annualized volatility. Same-window VT buy-and-hold returned 11.07% CAGR / -34.24% MaxDD / 0.665 Sharpe; static 60/30/10 VT/GLDM/BTC-USD returned 15.21% CAGR / -43.62% MaxDD / 0.741 Sharpe. The strategy therefore traded some upside for materially lower drawdown in this sample; this is a BTC-USD spot proxy, not FBTC, and not a replication of proprietary KISS signals. A predeclared 4x4 momentum/trend sensitivity grid produced CAGRs from 8.85% to 12.18% and MaxDD from -9.20% to -13.09%, so results are not a single-parameter outlier but are still a limited-history, in-sample diagnostic rather than untouched OOS evidence. At 10 bp per one-way traded notional, baseline CAGR was 11.66%, MaxDD -12.14%, Sharpe 1.311.

**ALFRED status (2026-12-01):** The release-date/vintage reconstruction and four synthetic tests passed, including a test that excludes a revision stamped on the same date as a month-end close. The workflow did *not* run the live ALFRED download or vintage-aware performance backtest: GitHub Actions confirmed that the repository secret `FRED_API_KEY` is not configured, and the workflow explicitly skipped that step. No vintage panel or performance artifact was generated. Add `FRED_API_KEY` as a repository Actions secret and rerun the workflow to complete the live point-in-time test. Until then, all historical KISS performance above remains explicitly current-vintage and subject to revision bias.


Before coding any additional rule attributed to 42 Macro:

1. Locate an official, publicly accessible source that states the rule.
2. Record the exact source URL, title, publication/update date (if available), and the specific rule it supports.
3. Separate source-confirmed rules from our own implementation choices.
4. Do not treat earlier conversational summaries, unsourced allocation tables, marketing descriptions, or inferred formulas as verified source material.
5. If an exact formula or parameter is not public, label the component **independent reconstruction** and document alternatives tested.

In particular, **do not hard-code any previously mentioned KISS regime weights or VAMS thresholds until they have been checked against an authoritative public source**.

## 3. Model inventory and feasibility

| Model / research module | Initial assessment | Implementation boundary |
|---|---|---|
| KISS portfolio | High feasibility for publicly disclosed portfolio rules | Implement only verified allocation, instrument, and rebalance rules; mark unknown details explicitly |
| VAMS | High feasibility as an independent model | Build a volatility-adjusted momentum signal; do not claim formula-level equivalence |
| Macro Risk Matrix | High feasibility as an independent model | Build a four-state growth/inflation classifier if the public regime definitions support it |
| Dispersion | High feasibility as a quantitative research model | Define transparent cross-sectional dispersion measures and test their portfolio use |
| Crowding | High feasibility as a quantitative proxy model | Use public price, volume, positioning, and/or flow data where available; disclose proxy limitations |
| Positioning | Partial feasibility | Use public CFTC, fund-flow, and other licensed/accessible positioning datasets; document coverage and lags |
| Dr. Mo | Partial feasibility | A separately designed asset-level risk/position overlay only; no claim to reproduce proprietary calls |
| GRID | Unverified definition | Do not implement until its public definition and relationship to other models are established |
| Macro Weather | Unverified definition | Research the official public description before specifying an algorithm |

The first five are the initial research queue. The remaining items are a discovery backlog, not approved specifications.

## 4. Initial implementation sequence

### 4.1 KISS — disclosed portfolio baseline

**Goal:** Reproduce the publicly disclosed KISS portfolio construction rules to the extent that authoritative public sources specify them.

Research and record:

- Eligible asset classes and exact instruments.
- Strategic/default allocations and any regime-dependent target weights.
- Regime definitions and the data used to classify them.
- VAMS or other overlays applied to target allocations.
- Cash instrument and treatment of unallocated capital.
- Signal observation dates, execution dates, and rebalance frequency.
- Treatment of missing data, instrument inception, and cash distributions.

**Acceptance criteria:**

- Every implemented rule has a source citation or is explicitly marked as an independent assumption.
- The baseline does not use unavailable or future information.
- Weights are valid, sum to 100% (including cash), and obey documented exposure constraints.
- Tests cover regime transitions, signal timing, missing data, and rebalance dates.
- Report performance only after the implementation and data have passed validation.

### 4.2 VAMS — independent volatility-adjusted momentum

**Goal:** Develop a transparent momentum signal that scales asset exposure according to risk-adjusted trend strength.

Candidate research dimensions (not yet asserted as 42 Macro's formula):

- Multiple momentum horizons (for example 1, 3, 6, and 12 months).
- Realized volatility estimates with explicit lookback windows.
- Momentum divided by volatility, or other documented risk-normalization methods.
- Trend persistence and signal agreement across horizons.
- Bullish / neutral / bearish state thresholds.
- Full / partial / zero target exposure as a testable overlay.

Test candidate definitions separately. Do not select thresholds using the final test period. Keep the signal calculation and execution timing explicit.

### 4.3 Macro Risk Matrix — independent growth/inflation classifier

**Goal:** Construct a point-in-time classifier for the four growth/inflation quadrants, if supported by the source definitions:

- Growth accelerating / inflation decelerating.
- Growth accelerating / inflation accelerating.
- Growth decelerating / inflation accelerating.
- Growth decelerating / inflation decelerating.

Research candidate inputs such as PMI/new orders, real activity, employment, CPI/PCE inflation, inflation expectations, and market-based confirmation. Define acceleration using only data available on each historical decision date.

**Required controls:**

- Use release dates and publication lags, not just observation-period dates.
- Preserve historical vintages where available; otherwise disclose revised-data bias.
- Define missing/stale-data behavior before backtesting.
- Test classification stability and transition frequency.
- Keep the regime classifier separate from portfolio allocation logic.

### 4.4 Dispersion — standalone quantitative model

**Goal:** Measure the spread of returns across a defined asset or equity universe.

Candidate measures:

- Cross-sectional standard deviation of returns.
- Interquartile range and robust dispersion.
- Sector/asset-class dispersion.
- Breadth and concentration measures.
- Dispersion changes and rolling percentiles.

Specify the universe, point-in-time membership, return horizon, rebalance timing, and intended use (risk filter, allocation overlay, or standalone strategy). Avoid survivorship bias.

### 4.5 Crowding — standalone quantitative proxy model

**Goal:** Identify unusually concentrated or consensus exposures using independently available data.

Candidate proxies:

- Cross-sectional momentum concentration.
- Factor and sector concentration.
- Correlation and volatility concentration.
- Volume/turnover and price-extension measures.
- Public futures positioning and fund-flow data where accessible and appropriately lagged.

Do not describe a proxy as actual investor positioning unless the data measures investor positions. Test each component individually before combining them.

## 5. Backtest and validation standards

Follow the repository's `docs/AGENT_PROCEDURES.md`, `algo.py`, and existing strategy conventions.

Non-negotiable requirements:

- Implement strategies as `Algo` subclasses using the shared base `run`; do not reimplement the execution engine.
- Use the standard `AlgoResult` output and registry conventions.
- No look-ahead, forward-filled future values, revised-data leakage, or survivorship bias.
- Signals formed at a close or after an economic release may only affect a subsequent executable period.
- Use point-in-time universe membership when applicable.
- Do not zero-fill indicator warmup periods or silently substitute missing data.
- Register every regenerable cache and its builder in `data/ensure_cache.py`.
- Keep new candidate strategy code in `research/sandbox/` until it satisfies promotion requirements.
- Keep fees optional where the strategy framework supports that convention; report gross and net results when feasible.
- Do not modify `algo.py`, `result.py`, or the runner for strategy-specific convenience.

For every completed model, report at minimum:

- CAGR, annualized volatility, Sharpe, Sortino, Calmar, and maximum drawdown.
- Benchmark-relative return and drawdown.
- Turnover, trade/rebalance count, and estimated transaction costs.
- Exposure and cash utilization.
- Performance by macro regime and major market episode.
- In-sample, validation, and untouched out-of-sample results.
- Sensitivity to reasonable parameter changes.
- Data coverage, warmup, and effective test dates.

Use the library's existing metric definitions and benchmark conventions; state any differences explicitly. Do not optimize to a target CAGR or drawdown and then present that same sample as independent validation.

## 6. Data research

Prefer reproducible, timestamp-aware public sources. Potential sources to evaluate include:

- Yahoo Finance or another documented provider for ETF/market prices and distributions.
- FRED for macroeconomic and financial series.
- CFTC Commitments of Traders for futures positioning.
- Public fund holdings/flows where historical availability and licensing permit.

For each series, document source, identifier, units, observation frequency, publication/release lag, revision behavior, coverage, and builder script. Do not assume current downloadable history is point-in-time history.

## 7. Registry and naming proposal

Proposed eventual strategy module names (subject to repository naming conventions and source review):

- `strategy_42macro_kiss.py`
- `strategy_42macro_vams.py`
- `strategy_42macro_macro_risk_matrix.py`
- `strategy_42macro_dispersion.py`
- `strategy_42macro_crowding.py`

Potential registry family prefix: `42macro_`.

Do not create empty placeholder strategies or add speculative entries to the live runner. Add each strategy only when its specification, data requirements, and tests are ready.

## 8. Research tracker

| Order | Work item | Status | Exit condition |
|---:|---|---|---|
| 1 | Verify public KISS rules and source provenance | Complete | Official KISS FAQ and education pages recorded; exact top-down GRID/VAMS formulas marked proprietary/undisclosed |
| 2 | Implement KISS disclosed baseline in sandbox | Implemented — BTC spot variant; first historical proxy backtest completed (11.21% net CAGR, -9.61% net MaxDD); broader validation pending | `research/sandbox/sandbox_strategy_42macro_kiss.py`; disclosed target map + independently labeled macro/VAMS proxies; `tests/test_42macro_kiss.py`; run CI and historical backtest before promotion |
| 3 | Build independent VAMS candidates | Standalone proxy implemented; synthetic tests plus future-perturbation causality test added; shared historical validation runner wired, execution pending | Compare states, exposure scaling, turnover, benchmarks, and out-of-sample behavior |
| 4 | Build independent Macro Risk Matrix | First 8-market Bayesian-style proxy implemented in research/sandbox/sandbox_strategy_42macro_risk_matrix.py; synthetic validation pending | Expand market coverage, calibrate likelihoods without leakage, and validate daily regime transitions |
| 5 | Build Dispersion model | Price-dispersion proxy implemented; synthetic tests plus future-perturbation causality test added; shared historical validation runner wired, execution pending | Defined universe, signal, and validated backtest |
| 6 | Build Crowding proxy model | Price-based breadth/correlation proxy implemented; synthetic tests plus future-perturbation causality test added; shared historical validation runner wired, execution pending | Validate thresholds, turnover, historical robustness, and compare with Dispersion |
| 7 | Compare standalone and combined results | Not started | Out-of-sample comparison with existing library strategies |

Update this tracker as work is completed. Never mark a model implemented, validated, or source-faithful solely because a design document exists.

## 9. Decision log

- 2026-11-29: Establish a separate 42 Macro-inspired research family.
- 2026-11-29: Verified KISS target allocation and VAMS exposure multiplier rules against the official 42 Macro KISS FAQ; exact proprietary signal formulas remain unimplemented.
- 2026-11-29: Added a sandbox KISS candidate, a lagged FRED GDP/CPI proxy cache builder, cache registration, and synthetic unit tests. Historical performance and CI are not yet validated.
- 2026-11-29: Prioritize KISS, VAMS, Macro Risk Matrix, Dispersion, and Crowding.
- 2026-11-29: Treat proprietary or undocumented formulas as unknown; use transparent independent reconstructions only.
- 2026-11-29: Verify the KISS allocation details against authoritative public sources before encoding them.

- 2026-11-29: KISS CI confirmed all 7 unit/parser tests pass. Live macro download timed out; changed the builder to use the repository's committed INDPRO/CPIAUCSL panel first, explicitly labeling INDPRO as a real-activity proxy rather than GDP. Added an offline-cache test; rerun the live BTC spot backtest.

- 2026-11-29: Added a standalone VAMS-style Algo candidate using the disclosed 100%/50%/0% multipliers and an explicitly independent 6-month risk-adjusted momentum / 10-month trend classifier. Added synthetic tests and wired them into the research CI workflow. This is not the proprietary vendor formula; historical performance remains unmeasured.

## 10. First reproducible KISS backtest result (updated 2026-11-30)

A successful GitHub Actions run (workflow run 46364387235) completed the BTC spot-history KISS proxy backtest:

- Window: 2018-06-26 through 2026-11-27; 2,118 daily observations.
- Instruments: VT, GLDM, BTC-USD spot (substitute for FBTC), and USFR.
- Macro inputs: committed `data/fred_cache.csv`, using INDPRO as a real-activity proxy (not GDP) and CPIAUCSL; each series has a one-month conservative availability lag. The builder produced 942 monthly observations from 1948-05-31 through 2026-10-31.
- Gross: CAGR 11.7206%, max drawdown -9.1474%, Sharpe 1.3158, annualized volatility 8.7365%, ending wealth 2.5454.
- Net: CAGR 11.2026%, max drawdown -9.6143%, Sharpe 1.2619, annualized volatility 8.7405%, ending wealth 2.4476.
- Trading cost: 10 bp per dollar of one-way traded notional; average daily turnover 1.8485%, cumulative turnover 39.1505.
- Same-window benchmarks: VT buy-and-hold 11.10% CAGR / -34.24% MaxDD / 0.666 Sharpe; static initial 60/30/10 VT/GLDM/BTC buy-and-hold 15.12% / -43.62% / 0.738; USFR buy-and-hold 2.77% / -0.40% / 5.427. The 60/30/10 comparator is fixed initial holdings, not monthly rebalanced.
- Caveat: BTC spot is not FBTC ETF performance; the activity/inflation and VAMS signals are independent proxies, not 42 Macro's proprietary formulas. This single historical window is not out-of-sample validation or evidence of vendor replication.
- Validation: all 10 KISS tests, 4 VAMS tests, 4 Risk Matrix tests, 4 Dispersion tests, and 4 Crowding tests passed in the same workflow.
- Run: https://github.com/maulinb/taa-strategy-library-public/actions/runs/46364387235

- 2026-11-30: Re-ran KISS BTC spot backtest successfully in Actions run 46364387235 using the committed INDPRO/CPIAUCSL panel after live macro endpoints timed out. Results: 11.73% gross / 11.21% net CAGR; -9.15% gross / -9.61% net MaxDD. All five 42 Macro module test suites passed.
- 2026-11-30: Added same-window benchmarks in Actions run 46449817954. KISS net CAGR 11.20%, -9.61% MaxDD, 1.262 Sharpe; VT 11.10% / -34.24% / 0.666; fixed-initial-weight 60/30/10 buy-and-hold 15.12% / -43.62% / 0.738. Added one-pass transaction-cost sensitivity reporting at 0/5/10/25/50 bp; pending CI on commit 172c06e.
- 2026-11-30: Fixed the KISS-related Risk Matrix import-order lint issue. Full code-quality workflow also reports pre-existing lint errors in unrelated Liu/Zhou/Zhu and other sandbox/test files; those are outside this KISS change.

## 11. Independent Global Macro Risk Matrix proxy

The official education material describes the proprietary Global Macro Risk Matrix as a daily Bayesian inference process over dozens of markets spanning equities, fixed income, currencies, and commodities. Each indicator is assessed with VAMS; indicators consistent with a GRID regime contribute to that regime's confirming-market share. The exact market universe, likelihoods, priors, and transformations are not public.

Our first candidate (`sandbox_strategy_42macro_risk_matrix.py`) is deliberately narrower and transparent:

- Eight public-market proxies: VT, HYG, DBC, GLDM, TLT, UUP, BTC-USD, and VIXY.
- Each market gets an independent VAMS-style state from 126-day momentum / volatility and a 200-day trend filter.
- A hand-specified regime/market direction matrix maps each bullish or bearish state to confirmation or contradiction.
- Equal prior probabilities and a fixed 0.65 match likelihood produce a normalized four-regime posterior; this is Bayesian arithmetic with heuristic likelihood assumptions, not a calibrated replication.
- The selected regime drives the disclosed KISS target map; asset-level VAMS scales the VT/GLDM/BTC target weights, with USFR receiving the residual.
- The market-direction matrix and likelihood are research assumptions. They must be sensitivity-tested and must not be attributed to 42 Macro.

Official description: https://www.42macro.com/education (Chapter 3, Market Regime Confirmation).

- 2026-11-29: Added the first eight-market Bayesian-style risk matrix proxy and synthetic tests. It is a transparent independent reconstruction; exact vendor universe and likelihood model remain proprietary. Historical validation pending.


## 12. Independent cross-asset Dispersion proxy

The public education material says the proprietary Dispersion Model tracks extremes in cross-asset performance alongside fund-flow and survey-data measures of consensus/crowding. The exact inputs, transformations, and thresholds are not public. See [42 Macro Education, Chapter 7](https://www.42macro.com/education).

The sandbox candidate `research/sandbox/sandbox_strategy_42macro_dispersion.py` isolates one observable component and is explicitly **not** the vendor model:

- Universe: VT, HYG, TLT, GLDM, DBC, UUP, and BTC-USD; USFR is the cash sleeve.
- Signal: cross-sectional standard deviation of trailing 21-session simple returns.
- Normalization: percentile against the prior 252 sessions; the current observation is excluded from its own reference distribution.
- Exposure rule: equal-weight the risky sleeve in ordinary conditions; when the dispersion percentile reaches the configurable 90th-percentile default, scale the risky sleeve to 50% and put the residual in USFR.
- Timing: close-timestamped signal; downstream execution must shift weights to the next session.
- All thresholds and exposure scaling are independent research assumptions, not vendor parameters.

Synthetic tests cover cross-sectional calculation, exclusion of current observation from the percentile history, cash warmup, fully invested weights, and configuration validation. Historical performance has not yet been measured. The new test is now included in the 42 Macro GitHub Actions workflow.



## 13. Independent cross-asset Crowding proxy

42 Macro publicly describes its proprietary Dispersion/Crowding work in terms of cross-asset extremes, fund flows, and survey measures of consensus. Exact inputs and formulae are not disclosed. The candidate `research/sandbox/sandbox_strategy_42macro_crowding.py` deliberately uses a simpler, reproducible price-only approximation; it is **not** the vendor model and does not claim to measure actual investor positioning.

- Universe: VT, SPY, QQQ, HYG, TLT, GLDM, DBC, and UUP; USFR is the cash sleeve.
- Breadth: fraction of risk assets with positive trailing 63-session returns.
- Consensus: mean pairwise correlation of daily asset returns over the trailing 63 sessions.
- Normalization: the correlation value's percentile versus the prior 252 sessions; current observation excluded.
- Risk rule: if breadth is at least 85% and correlation percentile is at least 75%, scale equal-weight risk exposure to 50%, holding the residual in USFR.
- Signal is close-dated; downstream execution must shift it to the next session.
- Parameters are independent defaults for testing, not vendor parameters.

Synthetic tests check correlation/breadth behavior, prior-only percentile history, portfolio weight sums, cash behavior, and parameter validation. Historical performance is not yet measured. CI includes this test suite.


## 14. KISS VAMS lookback sensitivity (2026-11-30)

A predeclared 4 x 4 grid varied only the independent VAMS proxy's momentum lookback (3, 6, 9, 12 months) and trend window (6, 8, 10, 12 months). All 16 variants reused the same downloaded prices, macro panel/vintage, monthly regime dates, 10 bp one-way transaction-cost assumption, and execution convention. Results are in GitHub Actions run [46459833301](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46459833301), commit `c40c54f`.

| Momentum / trend (months) | Net CAGR | Net MaxDD | Net Sharpe |
|---|---:|---:|---:|
| 3 / 6 | 11.40% | -10.18% | 1.338 |
| 3 / 8 | 11.09% | -10.20% | 1.308 |
| 3 / 10 | 11.41% | -8.46% | 1.337 |
| 3 / 12 | 11.29% | -7.87% | 1.308 |
| 6 / 6 | 10.92% | -10.55% | 1.254 |
| 6 / 8 | 10.79% | -10.58% | 1.233 |
| 6 / 10 (baseline) | 11.21% | -9.61% | 1.263 |
| 6 / 12 | 11.81% | -9.14% | 1.253 |
| 9 / 6 | 11.43% | -10.20% | 1.283 |
| 9 / 8 | 11.42% | -9.26% | 1.277 |
| 9 / 10 | 11.70% | -9.26% | 1.285 |
| 9 / 12 | 12.90% | -11.40% | 1.265 |
| 12 / 6 | 11.22% | -10.20% | 1.253 |
| 12 / 8 | 11.11% | -9.26% | 1.236 |
| 12 / 10 | 11.48% | -9.49% | 1.255 |
| 12 / 12 | 12.62% | -11.40% | 1.236 |

Interpretation: results vary meaningfully but do not collapse when moving away from the baseline. The highest-CAGR settings (9/12 and 12/12) also have the largest drawdowns in this grid; the lowest-drawdown setting (3/12) has a lower CAGR. The 6/10 baseline remains a middle-of-the-pack compromise, not a grid winner. Do not select a new default from this same full-sample grid: it is an in-sample parameter sweep and creates selection bias.

A follow-on run adds chronological descriptive subperiod diagnostics (2018–2022 and 2023–2026) for every grid point. Those splits are useful stability checks but are not a genuine untouched holdout because the research design and grid were already informed by the full sample. A truly prospective holdout or frozen walk-forward protocol is still required before promotion.

Validation: the focused backtest workflow passed all 26 synthetic tests and completed all 16 variants. BTC-USD spot is still used as the BTC sleeve proxy; the reported baseline uses current-vintage INDPRO/CPIAUCSL with conservative one-month lags. The optional ALFRED release-aware mode uses GDPC1 quarterly real GDP and CPIAUCSL monthly CPI; its live vintage download and backtest are pending FRED_API_KEY. No result here establishes replication of 42 Macro's proprietary signals.


### Chronological subperiod diagnostics (same 10 bp cost)

The follow-on run [46471547274](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46471547274) completed successfully with all 26 focused tests passing and printed both subperiods for all 16 grid variants. The two windows are 2018-06-26 through 2022-12-30 (1,138 daily observations) and 2023-01-03 through 2026-11-30 (981 observations); metrics below compound returns from 1.0 at each subperiod start.

| Momentum / trend | 2018–2022 CAGR | 2018–2022 MaxDD | 2023–2026 CAGR | 2023–2026 MaxDD |
|---|---:|---:|---:|---:|
| 3 / 10 | 8.80% | -8.46% | 14.55% | -7.74% |
| 3 / 12 | 8.58% | -7.02% | 14.55% | -7.87% |
| 6 / 10 (baseline) | 7.91% | -9.61% | 15.20% | -7.74% |
| 6 / 12 | 8.95% | -9.14% | 15.27% | -8.42% |
| 9 / 10 | 9.12% | -9.26% | 14.80% | -8.42% |
| 9 / 12 | 11.46% | -10.20% | 14.62% | -11.40% |
| 12 / 10 | 8.15% | -9.26% | 15.51% | -8.42% |
| 12 / 12 | 10.36% | -10.20% | 15.31% | -11.40% |

The most important stability observation is that **every tested parameter pair had a higher CAGR in 2023–2026 than in 2018–2022**. The relative ranking changes: 9/12 and 12/12 lead in the earlier segment but carry deeper drawdowns, while 6/10 and several other pairs are competitive in the later segment. This cautions against reading the full-period CAGR ranking as a stable parameter hierarchy. These are chronological descriptive slices, not a clean untouched holdout; the same 2018–2026 history informed the research. A genuine prospective test still requires freezing all choices and running forward without retuning.

The split diagnostics are now in the runner; the focused workflow succeeded on commit `c17f2a4`. The runner formatting was subsequently corrected in commit `63a66a2`, with its own backtest and code-quality workflows pending at the time of this note.


The KISS, standalone VAMS, and Risk Matrix proxies classify the ratio of trailing momentum to annualized realized volatility using an explicit 0.5 threshold, combined with a trend condition. This threshold is an independent research assumption, not a published 42 Macro parameter. Regression tests verify that identical raw momentum can produce different states at different volatility levels in all three implementations.

## 15. Historical validation of the four independent proxy modules

The runner `research/sandbox/run_42macro_proxy_validation.py` evaluates VAMS, Global Macro Risk Matrix, Dispersion, and Crowding on a shared daily panel. The panel includes VT, GLDM, BTC-USD, USFR, HYG, DBC, TLT, UUP, VIXY, SPY, and QQQ. Because BTC-USD is included in the common panel, the common sample begins with the available BTC spot history; this is a deliberate same-window comparison, not the longest possible history for each ETF-only model.

The evaluation convention is consistent across models: weights calculated at close t are held over the next close-to-close return (B.shift(1)); transaction costs are 10 bp times the L1 change in target weights, matching the existing KISS runner's convention. Each model is compared with an equal-weight risky-sleeve benchmark and USFR cash on its own required universe. The report includes gross and net CAGR, MaxDD, Sharpe, Sortino, Calmar, volatility, turnover, cash utilization, active allocation days, and reset-wealth chronological subperiod metrics for 2018–2022 and 2023–2026.

Synthetic future-perturbation tests have been added for all four modules: modifying only prices after a cutoff must leave every portfolio weight through that cutoff unchanged. These are causal-invariance tests, not proof of point-in-time data quality or strategy profitability.

Historical results remain pending until the GitHub Actions validation job completes successfully. All four models remain independent proxies, not exact proprietary formula reproductions.


## 16. Corrected full-history validation and threshold sensitivity (2026-11-30)

The focused GitHub Actions run on `main` completed successfully: [run 46511490576](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46511490576). The shared daily price panel spans 2018-06-26 through 2026-11-30. All five synthetic test suites passed before the live backtests. We report 10 bp costs using the established L1 target-weight-change convention.

| Independent model | Net CAGR | Net MaxDD | Net Sharpe |
|---|---:|---:|---:|
| KISS public-rule proxy (BTC-USD spot) | 11.66% | -12.14% | 1.31 |
| VAMS independent proxy | 11.92% | -16.64% | 1.12 |
| Global Macro Risk Matrix independent proxy | 9.95% | -16.65% | 1.06 |
| Cross-asset Dispersion independent proxy | 8.91% | -22.36% | 0.85 |
| Cross-asset Crowding independent proxy | 8.57% | -17.30% | 0.92 |

These are proxy results, not proprietary 42 Macro performance claims. BTC-USD spot is not equivalent to FBTC ETF returns. The common sample begins with available BTC spot history. The equal-weight risky benchmark is daily rebalanced and zero-cost, so it is an idealized reference rather than an investable cost-matched portfolio.

### 16.1 Predeclared VAMS / Risk Matrix threshold grid

Before this run, the volatility-adjusted momentum cutoff was tested at 0.25, 0.50, 0.75, and 1.00. Each cell uses the same sample and 10 bp cost convention. These are descriptive sensitivity results, not an out-of-sample parameter selection exercise.

| Model | Threshold | Net CAGR | Net MaxDD | Net Sharpe | 2018–22 CAGR | 2023–26 CAGR |
|---|---:|---:|---:|---:|---:|---:|
| VAMS | 0.25 | 12.42% | -17.29% | 1.12 | 7.67% | 18.22% |
| VAMS | 0.50 | 11.92% | -16.64% | 1.12 | 8.55% | 15.98% |
| VAMS | 0.75 | 12.20% | -18.38% | 1.16 | 8.68% | 16.46% |
| VAMS | 1.00 | 11.87% | -13.99% | 1.18 | 9.06% | 15.24% |
| Risk Matrix | 0.25 | 10.34% | -13.77% | 1.06 | 6.17% | 15.40% |
| Risk Matrix | 0.50 | 9.95% | -16.65% | 1.06 | 6.61% | 13.96% |
| Risk Matrix | 0.75 | 8.10% | -16.94% | 0.89 | 4.93% | 11.90% |
| Risk Matrix | 1.00 | 9.95% | -15.84% | 1.09 | 7.57% | 12.81% |

The grid shows meaningful parameter sensitivity. VAMS at 1.00 has the lowest drawdown and highest Sharpe among its four tested thresholds, while 0.25 has the highest CAGR and worst drawdown. For Risk Matrix, 0.25 has the best CAGR and lowest drawdown among tested values; 1.00 has a marginally higher Sharpe. Neither pattern establishes a stable optimum, because all thresholds were assessed on the same historical sample.

### 16.2 Current research disposition

- **KISS:** retain as the primary public-rule baseline. Its net CAGR is 11.66% with -12.14% MaxDD on the current common sample. The updated drawdown is deeper than the earlier preliminary result; do not carry forward the old -9.61% figure as current.
- **VAMS:** retain as a promising independent overlay, not a promoted default. The 1.00 threshold is a candidate for a frozen prospective test because it improves historical drawdown/Sharpe without maximizing CAGR.
- **Global Macro Risk Matrix:** continue research, but do not promote based on the current proxy. The Bayesian-style market map and likelihood are independent assumptions, and turnover is high (6.12% average daily L1 turnover before costs).
- **Dispersion / Crowding:** remain exploratory. Neither currently justifies integration into the core allocation stack.
- **Validation status:** focused tests, live KISS BTC backtest, shared historical model validation, and the predeclared threshold grid all completed successfully in run 46511490576. Strict changed-file Ruff and formatting checks also passed on the same code state.

The chronological splits (2018–2022 and 2023–2026) are descriptive only. The full history has already influenced model design; a genuine prospective evaluation still requires freezing all rules and thresholds and evaluating new observations without retuning.


## 17. Risk Matrix state-persistence filter (2026-11-30)

The daily Risk Matrix proxy changes when its underlying VAMS market states change. The baseline produced relatively high daily target-weight turnover (6.12% average daily L1 change; 129.7 cumulative L1 turnover over the common sample). To test whether this is partly signal noise, an optional `state_confirmation_days` setting was added. A market state is accepted only after the same non-missing state appears for N consecutive observations; missing observations break a pending confirmation streak but preserve the last confirmed state. The default is 1 day, which preserves baseline behavior.

The focused run [46512305978](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46512305978) completed successfully. All five 42 Macro test files passed, including nine Risk Matrix tests covering Bayesian classification, causality, consecutive-state confirmation, missing-state handling, and invalid confirmation settings.

| Consecutive state confirmation | Net CAGR | Net MaxDD | Net Sharpe | Avg daily L1 turnover | Total L1 turnover |
|---:|---:|---:|---:|---:|---:|
| 1 day | 9.94% | -16.65% | 1.06 | 6.12% | 129.70 |
| 3 days | 11.21% | -15.17% | 1.16 | 2.65% | 56.25 |
| 5 days | 11.56% | -16.46% | 1.14 | 1.92% | 40.70 |

The 3-day filter improves all three return/risk metrics versus the unfiltered Risk Matrix proxy and reduces total turnover by approximately 57%. The 5-day filter reduces turnover by approximately 69% and gives the highest CAGR in this small grid, but has a deeper drawdown and slightly lower Sharpe than the 3-day setting. These settings are research variants, not published 42 Macro parameters, and must not be described as exact vendor rules.

**Disposition:** retain the unfiltered version as the transparent baseline and keep 3-day / 5-day confirmation as candidate research variants. Neither replaces KISS as the current primary public-rule proxy: KISS remains at 11.66% net CAGR, -12.14% MaxDD, and 1.31 Sharpe on the same sample. The Risk Matrix filter's improvement is encouraging, but all choices have been evaluated on the same historical data; freeze one candidate before any prospective validation.


## 18. KISS / 3-day Risk Matrix blend test (2026-11-30)

A common-universe blend test was added to determine whether the 3-day-confirmed Risk Matrix adds diversification value to KISS. The runner loads the same public-rule macro cache, calculates KISS and 3-day-confirmed Risk Matrix close-of-day weights on the shared VT / GLDM / BTC-USD / USFR sleeve, and tests fixed KISS shares of 25%, 50%, and 75%. Blended weights are shifted once for next-session holdings and charged 10 bp per dollar of L1 target-weight change.

Results from successful run [46514239379](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46514239379):

| KISS share | 3-day Risk Matrix share | Net CAGR | Net MaxDD | Net Sharpe | Avg daily L1 turnover |
|---:|---:|---:|---:|---:|---:|
| 25% | 75% | 11.35% | -13.47% | 1.21 | 2.44% |
| 50% | 50% | 11.46% | -11.84% | 1.26 | 2.23% |
| 75% | 25% | 11.57% | -11.78% | 1.30 | 2.02% |
| KISS alone | 0% | 11.66% | -12.14% | 1.31 | 1.83% |

The 75% KISS / 25% Risk Matrix blend modestly improves historical MaxDD by about 0.36 percentage points, but gives up about 0.09 percentage points of CAGR and has a slightly lower Sharpe. It also increases average daily turnover relative to KISS alone. The 50/50 and 25/75 blends are weaker on all three headline return/risk metrics than KISS alone.

**Disposition:** the simple static blend does not demonstrate sufficient incremental value to replace or augment KISS as the primary proxy. Keep it as a documented negative/neutral result rather than tuning blend weights further on the same full sample. A more principled combination would need an independently motivated regime-dependent allocation rule and a frozen prospective test before consideration.


## 19. Dr. Mo and next-generation 42 Macro research modules (2026-11-30)

Official public sources distinguish KISS (a systematic trend-following portfolio for retail investors) from the 42 Discretionary Risk Management Overlay ("Dr. Mo"), described as a risk-management signaling tool for opportunistic trades and investments across global markets, sectors, and style factors. The public education material also identifies the VAMS, Crowding, Positioning, and Dispersion models, and a Macro Weather Model that produces a three-month outlook across major asset classes. Public sample reports show asset-level VAMS states and Probable Range boundaries, but do not disclose their full formulas.

Sources:
- https://42macro.com/faq (KISS vs. Dr. Mo distinction and research products)
- https://42macro.com/education (six macro cycles, GRID, VAMS, Crowding, Positioning, Dispersion, Macro Weather)
- https://42macro.com/a-glimpse-into-how-42-macro-models-work (Macro Weather components and three-month outlook)
- https://42macro.com/sample_reports/2024-10-26_Slides.pdf (public examples of VAMS and Probable Range outputs)
- https://42macro.com/how-to-navigate-the-fourth-turning (Positioning Model uses 14 indices relative to historical time series and thresholds associated with major bull/bear peaks and troughs)

### Dr. Mo independent proxy — first implementation

Added `research/sandbox/sandbox_strategy_42macro_drmo.py` and `tests/test_42macro_drmo.py`. This is explicitly an independent asset-level overlay, not a replication of discretionary vendor calls. It uses:
- 126-session momentum divided by 126-session annualized volatility;
- a 200-session trend filter to classify bullish / neutral / bearish states;
- equal-weighted opportunity sleeves with 100% / 50% / 0% multipliers;
- an empirical lower-tail boundary for trailing 5-session returns, calibrated from the preceding 252 sessions (current observation excluded); a breach halves that asset's trend-derived weight, with the residual held in USFR;
- close-timestamped signals and next-session execution through the existing validation convention.

The default universe is SPY, QQQ, HYG, TLT, GLDM, DBC, and UUP, with USFR as cash. All parameters are independent research assumptions. No fees are embedded in the strategy; the shared comparison runner reports the standard gross and 10 bp sensitivity.

Tests cover valid fully funded weights, cash residuals, warmup behavior, future-perturbation causality, and invalid configurations. The shared historical validation runner and GitHub Actions workflow now include this candidate.

### Remaining public-model queue

1. **Four Horsemen of Economic Risk** — research as a macro diagnostic dashboard (demographics, leverage, politics, balance of payments), not initially a trading strategy.
2. **Global Liquidity Monitor** — public descriptions identify global liquidity as a leading macro cycle but do not disclose a complete model formula.

Macro Weather and Probable Range are implemented and have completed their initial historical validations. Do not combine it or the remaining modules into KISS until each passes standalone data-quality, timing, and out-of-sample validation. Keep KISS configuration frozen during this research phase.


## 20. Positioning Model independent public-data proxy (2026-11-30)

The public description of 42 Macro's Positioning Model refers to 14 indices evaluated against their own historical time series, but does not provide a complete public list of index definitions, polarities, or aggregation rules. The implementation in this repository is therefore an independently specified public-data proxy, not an exact reconstruction.

Added:
- `research/sandbox/sandbox_strategy_42macro_positioning.py`
- `tests/test_42macro_positioning.py`
- Integration into `run_42macro_proxy_validation.py` and the main-branch 42 Macro workflow.

### Inputs and signal construction

The proxy creates 14 transparent market-derived features from the shared adjusted-close panel:
1. 63-session returns for VT, SPY, QQQ, HYG, DBC, GLDM, TLT, UUP, VIXY, BTC-USD, and USFR, with signs oriented so positive means stronger risk appetite;
2. SPY and QQQ deviations from their 200-session moving averages;
3. Negative SPY 63-session realized volatility.

It adds AAII's weekly bull/bear spread as a 15th, separately identified survey input when available. The repository's current AAII cache begins in January 2023; it is not treated as a full-history 14-index dataset. The cache records survey-week dates, so the adapter shifts each observation one business day to approximate Thursday publication and only forward-fills after that date. AAII reports its results on Thursdays; its historical dataset has been available from 1987, but the current local cache is much shorter.

Each feature is standardized against its own prior 756-session history (minimum 252 prior observations); today's observation is excluded from its own reference distribution. The mean available z-score is the positioning/crowding composite, requiring at least seven valid features:
- composite at or above +1.0: crowded optimism, 25% risky exposure;
- composite at or below -1.0: washed-out positioning, 100% risky exposure;
- otherwise: 65% risky exposure.
The risky sleeve is split equally between SPY and QQQ; residual capital is held in USFR. These are research assumptions, not published vendor parameters. The close-dated signal is held from the next session using the common runner convention.

### Data timing and limitations

- AAII publishes its weekly survey on Thursday; local historical observations are shifted from survey-week Wednesday to Thursday before daily forward-fill.
- CFTC COT data is a promising direct futures-positioning input, but it is not yet included in this candidate. CFTC's standard weekly report describes positions as of Tuesday and is normally released Friday at 3:30 p.m. ET. A future COT adapter must align to the actual release date, not the Tuesday report date; holiday changes must be handled from the official release calendar.
- NAAIM's public-facing page notes a three-month delay for displayed values; its live/historical partner feed is not assumed available in this public repository.
- The 14 market-derived features are proxies for market-implied optimism/crowding, not direct holdings or trader-position records. Do not label them as the vendor's 14 proprietary indices.

### Validation protocol

Tests cover 14-feature construction, delayed AAII alignment, prior-only z-scores, extreme-state exposure mapping, fully funded nonnegative weights, warm-up cash behavior, and invariance of past weights to future indicator changes. The shared historical validation runner reports gross and 10 bp turnover-cost sensitivity alongside the other independent models. No threshold grid or full-sample optimization is used at this stage.

Official/public data references:
- 42 Macro Positioning Model description: https://42macro.com/how-to-navigate-the-fourth-turning
- AAII survey methodology and Thursday publication: https://www.aaii.com/sentimentsurvey
- CFTC COT report definitions and usual Tuesday-to-Friday publication lag: https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm
- CFTC release calendar: https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm
- NAAIM Exposure Index public access and delay note: https://naaim.org/programs/naaim-exposure-index/

### Completed historical validation (2026-11-30)

The main-branch focused GitHub Actions run completed successfully on 2,119 daily observations from 2018-06-26 through 2026-11-30. All seven synthetic strategy test suites passed, the live BTC spot-history check passed, and the shared historical validation completed.

| Metric | Full sample | 2018–2022 | 2023–2026 |
|---|---:|---:|---:|
| Gross CAGR | 11.58% | 6.36% | 17.96% |
| Net CAGR (10 bp) | 11.20% | 5.77% | 17.85% |
| Net max drawdown | -25.65% | -25.65% | -14.36% |
| Net Sharpe | 0.77 | 0.41 | 1.32 |

Full-sample net volatility was 15.34%, average daily turnover 1.36%, total turnover 28.8 (sum of absolute weight changes), and mean risky exposure 54.49%. The equal-weight risky benchmark returned 16.18% CAGR with -30.86% max drawdown and 0.81 Sharpe; cash returned 2.78% CAGR. These are descriptive historical results, not evidence of a stable predictive edge.

**Assessment:** The proxy reduced drawdown versus the fully invested risky benchmark, but the -25.65% full-sample drawdown and 0.77 Sharpe are not compelling relative to the existing VAMS/KISS candidates. It had a materially weaker 2018–2022 period and a stronger 2023–2026 period. Keep it as a research candidate / possible exposure overlay, not a promoted standalone allocation strategy. Do not tune the thresholds against this same full sample. The missing direct CFTC positioning inputs and the short AAII cache are important limitations.

The focused workflow completed successfully: https://github.com/maulinb/taa-strategy-library-public/actions/runs/46527996120

**Positioning proxy status: implemented, tested, historically validated, documented; not promoted.** Next research target: Macro Weather, as a separately labeled public-data proxy.


## 21. Macro Weather independent public-data proxy (2026-11-30)

42 Macro publicly describes Macro Weather as a three-month outlook for stocks, bonds, the US dollar, commodities, and Bitcoin. Its ten named components are growth, inflation, unemployment, corporate profits, fiscal policy, global liquidity, credit, interest rates, fear, and greed. Public descriptions do not disclose the proprietary indicator list, principal-component loadings, forecast equations, or thresholds. This repository implementation is an independent public-data proxy, not a reproduction of those proprietary calculations.

### Inputs

The public FRED cache is created by `data/pull_42macro_weather_macro.py` and saved to `data/42macro_weather_macro.csv`. It uses 18 series across the ten components:

| Component | Public indicators |
|---|---|
| Growth | INDPRO, RSAFS |
| Inflation | CPIAUCSL, PCEPI |
| Unemployment | UNRATE, PAYEMS |
| Corporate profits | CPATAX, A466RD3Q052SBEA |
| Fiscal policy | FGEXPND, FGRECPT |
| Global liquidity | WALCL, M2SL |
| Credit | BAMLH0A0HYM2, NFCI |
| Interest rates | DGS10, T10Y2Y |
| Fear | VIXCLS, STLFSI4 |
| Greed | SPY 63-session momentum; optional AAII bull/bear spread |

The indicators are public economic/market proxies; several are US-only and do not constitute a complete global-liquidity dataset. CPATAX and A466RD3Q052SBEA are related BEA corporate-profit series, not independent sources of corporate earnings expectations.

### Signal construction and execution

- Each input is transformed into a trailing approximately three-month change: 3 monthly observations, 1 quarterly observation, 13 weekly observations, or 63 daily observations. Rate/spread series use absolute changes; index/level series use percentage changes.
- Each transformed series is standardized against its own prior ten-year history. The current observation is excluded from its reference mean and standard deviation.
- Conservative fixed availability lags are applied before daily forward-fill: 45 calendar days for monthly data, 150 days for quarterly, 7 days for weekly, and 1 day for daily. These are deliberately conservative approximations, not exact historical release calendars.
- The ten component scores are equal-weighted averages of available constituent z-scores. Each asset-class score is a transparent signed weighted combination of the ten components; the loading table is explicit in the source code and is not estimated from full-sample returns.
- A score at or above +0.50 produces a bullish outlook and 100% of that asset class's 20% base allocation; a score at or below -0.50 produces a bearish outlook and 0%; intermediate scores receive 50% of base allocation. Missing asset-class scores remain in USFR. The portfolio is long-only, fully funded, and capped at 100%.
- Rebalance monthly at the last trading session of each month; close-dated signals are applied from the next session. No transaction costs are embedded in the strategy; the shared runner reports gross and the standard 10 bp turnover-cost sensitivity.

The 10-year rolling z-score is motivated by the public sample report's presentation of trailing-10-year delta-adjusted z-scores, but our transformation, loadings, thresholds, and portfolio rules are independent assumptions.

### Known limitations

- Fixed lag approximations prevent use of observations immediately at their reference-period dates, but do not fully recreate the exact release calendar. The panel is current-vintage FRED history, not point-in-time ALFRED vintages; historical revisions can still create look-ahead bias in revised macro values.
- AAII sentiment is optional and its currently committed local cache has much shorter history than the 10-year normalization window; the SPY momentum proxy is the greed feature with full daily coverage.
- US macro series are used as a proxy for the ten named macro cycles. The model does not include full global liquidity, country-specific policy, or a true cross-country cycle decomposition.
- Asset-class loadings are qualitative hypotheses and must not be tuned on the full evaluation period. Treat the output as a research candidate pending walk-forward and subperiod validation.

### Tests and integration

Added:
- `research/sandbox/sandbox_strategy_42macro_macro_weather.py`
- `data/pull_42macro_weather_macro.py`
- `tests/test_42macro_macro_weather.py`

Integrated the Macro Weather candidate into `research/sandbox/run_42macro_proxy_validation.py` and the main-branch 42 Macro workflow. Synthetic tests cover ten-component construction, prior-only normalization, minimum component coverage, month-end allocation changes, fully funded long-only weights, and invariance of historical weights to future component changes.

Official/public references:
- 42 Macro, “The 42 Macro Investment Process”: https://www.42macro.com/the-42-macro-investment-process
- 42 Macro, “A Glimpse Into How 42 Macro Models Work”: https://www.42macro.com/a-glimpse-into-how-42-macro-models-work
- 42 Macro, “A Crude Reality for Stocks?” (ten named components): https://www.42macro.com/a-crude-reality-for-stocks
- FRED API documentation: https://fred.stlouisfed.org/docs/api/fred/
- FRED series documentation for corporate profits, federal government receipts/expenditures, and financial stress: https://fred.stlouisfed.org/series/CPATAX ; https://fred.stlouisfed.org/series/FGEXPND ; https://fred.stlouisfed.org/series/FGRECPT ; https://fred.stlouisfed.org/series/STLFSI4

### Historical validation results (2026-11-30)

The main-branch 42 Macro workflow completed successfully on 2,119 daily observations from 2018-06-26 through 2026-11-30. All eight synthetic strategy suites passed, the live BTC spot-history check passed, and the shared historical validation completed. Strict Ruff lint and format checks also passed on the subsequent main-branch code-quality run.

| Metric | Full sample | 2018–2022 | 2023–2026 |
|---|---:|---:|---:|
| Gross CAGR | 9.65% | 8.84% | 10.62% |
| Net CAGR (10 bp) | 9.51% | 8.60% | 10.60% |
| Net max drawdown | -14.28% | -14.28% | -5.62% |
| Net Sharpe | 1.14 | 0.88 | 1.75 |

Full-sample net volatility was 8.28%, average daily turnover 0.52%, total turnover 11.0 (sum of absolute weight changes), mean risky exposure 50.22%, and mean cash exposure 49.78%. The fully invested equal-weight five-asset benchmark returned 14.88% CAGR with -26.35% max drawdown and 1.01 Sharpe; cash returned 2.78% CAGR. The strategy's 10 bp sensitivity reduced CAGR by approximately 0.14 percentage points.

**Assessment:** This is a low-volatility, cash-aware allocation proxy with meaningfully lower drawdown than the fully invested equal-weight basket, but it gives up substantial CAGR. Its net CAGR also trails the existing KISS and VAMS public proxies. Its Sharpe is competitive with VAMS and better than the equal-weight basket, but this alone is not sufficient evidence of a durable predictive advantage. Keep it as a research candidate / defensive allocation overlay; do not promote it or tune its qualitative loadings on this same sample. A later walk-forward study should test the asset-class three-month directional forecasts directly and evaluate whether a blend improves KISS without degrading returns.

The focused workflow: https://github.com/maulinb/taa-strategy-library-public/actions/runs/46535729747

**Macro Weather proxy status: implemented, tested, historically validated, documented; not promoted.** The next research item is the Global Liquidity Monitor.


## 22. Probable Range independent empirical proxy and event study (2026-11-30)

Public 42 Macro sample reports display lower and upper Probable Range price boundaries and the mean five-session forward percentage change conditional on price moving below the lower boundary or above the upper boundary. They also publish event sample counts for individual instruments. The underlying range formula, distributional assumptions, calibration window, and boundary probabilities are not publicly specified. The implementation here is therefore an independent empirical proxy, not a reproduction.

### Publicly observable behavior

The 2026-04-16 public sample report shows, among other examples, five-session forward returns and event counts for the US dollar, gold, Treasury yields, VIX, S&P 500, NASDAQ 100, global equities, commodities, and Bitcoin. It explicitly labels the statistics as conditional five-day forward changes after a price crosses the lower or upper boundary. See pages 43–51 of the [42 Macro sample report](https://42macro.com/sample_reports/sample-leadoff-morning.pdf).

### Independent construction

Added `research/sandbox/sandbox_strategy_42macro_probable_range.py` with a causal rolling empirical forecast interval:

- Calculate trailing compounded five-session returns for each price series.
- At close t, estimate the 5th and 95th percentiles from the prior 252 available five-session returns. The current five-session return is excluded from its own reference distribution; minimum calibration history is 126 observations.
- Convert those return quantiles to price levels by multiplying the close at t by one plus the respective quantile.
- Detect a lower/upper breach at t+1 by comparing the next close with the boundaries that were available at t. A signal never compares a close with a boundary that uses that same close.
- Measure the next five-session return from the breach close. The event-study default applies a five-session cooldown across both breach directions for each asset, avoiding overlapping forward-return windows.
- Report event count, mean and median forward return, contrarian hit rate, t-statistic, approximate 95% confidence interval, unconditional forward-return mean, and mean excess versus the unconditional baseline.
- Run a predeclared 10th/90th percentile sensitivity alongside the 5th/95th default. Do not select a quantile by full-sample performance.

The event study uses the shared adjusted-close panel: VT, SPY, QQQ, HYG, TLT, GLDM, DBC, UUP, VIXY, and BTC-USD. It is a diagnostic and timing research module, not a standalone allocation strategy. No transaction costs are embedded; the analysis is based on price changes and event counts.

### Timing and limitations

All boundaries are calculated using information available at the prior close and breaches are acted upon only at the next close. Forward returns are measured after the breach close. This prevents look-ahead in the event definition. Historical event windows can still be statistically dependent even after the non-overlap filter, and confidence intervals are descriptive rather than a guarantee of predictive significance.

The shared ETF panel begins in 2018 and uses BTC-USD spot rather than a Bitcoin futures series. It does not reproduce the Bloomberg instrument universe or history in 42 Macro's reports. The empirical quantile method, 252-session lookback, 5-session horizon, and non-overlap rule are all research assumptions.

### Tests and integration

Added `tests/test_42macro_probable_range.py`. Tests cover warm-up and boundary ordering, prior-close breach timing, exact five-session forward return calculation, invariance of historical boundaries/signals to future price changes, non-overlapping event selection across both sides, and invalid quantile rejection.

The event study is integrated into `research/sandbox/run_42macro_proxy_validation.py` and the main-branch 42 Macro workflow. Results are reported for both 5/95 and 10/90 quantile bands.

Official/public references:
- 42 Macro sample report, pages 43–51: https://42macro.com/sample_reports/sample-leadoff-morning.pdf
- 42 Macro 2021 public slide deck with earlier Probable Range examples: https://mebfaber.com/wp-content/uploads/2021/11/2021-10-06_Slides_Update_Version-1.pdf

### Historical event-study results (2018-06-26 to 2026-11-30)

The focused 42 Macro workflow completed successfully on the shared 2,119-session price panel. All nine synthetic strategy suites passed, the live BTC spot-history check passed, and the Probable Range event study ran for both the 5/95 and 10/90 bands. Strict Ruff lint and format checks passed for the new implementation, tests, and runner integration.

The 5/95 band produced relatively few non-overlapping events: SPY had 14 lower and 4 upper breaches; QQQ had 10 lower and 6 upper; BTC had 15 lower and 5 upper. At 10/90, counts increased to 35/14 for SPY, 43/13 for QQQ, and 34/16 for BTC.

Selected 10/90 lower-breach results:
- SPY: 35 events, +0.63% mean five-session return, 65.7% positive; approximate 95% CI -0.84% to +2.10%.
- QQQ: 43 events, +0.90% mean, 65.1% positive; CI -0.39% to +2.19%.
- GLDM: 40 events, +0.78% mean, 67.5% positive; CI -0.18% to +1.75%.
- BTC-USD: 34 events, +2.35% mean, 67.6% positive; CI -1.36% to +6.06%.

These lower-breach means are directionally encouraging for several assets, but all four confidence intervals include zero. Upper breaches do not show a consistent contrarian response: for example, QQQ had a -0.85% mean with only a 38.5% negative-return hit rate, while BTC-USD had a +4.43% mean with a 31.3% negative-return hit rate. Most other upper-breach confidence intervals are also wide and include zero. The VIXY result is particularly sensitive to its own decay/volatility behavior and should not be generalized to other assets.

**Assessment:** This empirical range proxy does not establish a robust, cross-asset mean-reversion edge. The 5/95 band often produces too few events for useful inference; the 10/90 band increases sample sizes but its apparent lower-breach rebound effects are not statistically decisive, and upper breaches are not reliably contrarian. Keep this as an event-study diagnostic, not a promoted trading strategy. Do not optimize quantiles, lookback, or asset-specific rules against this same full sample. A future study should use walk-forward calibration, instrument-specific contract/roll histories where relevant, and robust dependence-aware inference.

Successful focused workflow: https://github.com/maulinb/taa-strategy-library-public/actions/runs/46536915659

**Probable Range proxy status: implemented, tested, historically event-studied, documented; not promoted.** The next research item is the Four Horsemen of Economic Risk diagnostic dashboard.


## 23. Four Horsemen of Economic Risk independent public-data dashboard (2026-11-30)

A public 42 Macro presentation (January 2023, slides 91–94) explicitly shows the four cross-country diagnostic axes:
- **Demographics:** five-year-forward old-age dependency ratio versus five-year-forward working-age population CAGR.
- **Leverage:** private non-financial-sector credit/GDP ratio five-year z-score versus private non-financial-sector debt-service ratio five-year z-score.
- **Politics:** Gini coefficient versus prime-working-age employment-to-population ratio.
- **Balance of payments:** current-account balance as a percentage of GDP versus sovereign fiscal balance as a percentage of GDP.

The presentation cites Bloomberg/OECD/BIS data, but does not disclose the complete underlying proprietary data transformations, country-selection rules, or a combined risk-scoring formula. The repository therefore implements a public-data approximation and clearly labels its composite risk score as an independent research convention.

### Public data and calculations

Added `data/pull_42macro_four_horsemen_data.py`, which downloads:
- **UN World Population Prospects 2024, Medium variant:** population by five-year age group for 2026 and 2031. Working age is ages 15–64; old age is 65+. The dashboard calculates the 2031 old-age dependency ratio and 2026–2031 working-age population CAGR. These are UN projections, not observed future values.
- **BIS Credit to the Non-Financial Sector (WS_TC):** private non-financial-sector credit as a percentage of GDP, market-value measure, adjusted for breaks.
- **BIS Debt Service Ratios (WS_DSR):** private non-financial-sector debt-service ratio. Both leverage metrics are standardized against the preceding 20 quarterly observations, excluding the current quarter; a full five-year history is required.
- **ILOSTAT:** employment-to-population ratio for ages 25–54, both sexes, preferring ILO modelled estimates when available.
- **World Bank:** Gini index (`SI.POV.GINI`), current-account balance (% GDP, `BN.CAB.XOKA.GD.ZS`), and general-government net lending/borrowing (% GDP, `GC.NLD.TOTL.GD.ZS`).

Staleness limits are explicit: Gini observations must be within ten years, prime-age EPR within five years, and current-account/fiscal-balance observations within three years. The output retains each metric's source year or quarter so users can see that the dashboard is not a perfectly synchronized point-in-time panel. WPP projections use the 2024 vintage.

### Independent risk scores

For each pillar, the two axes are converted to cross-sectional percentile ranks and equally weighted. The adverse direction is high old-age dependency, low working-age population growth, high credit/DSR z-scores, high Gini, low prime-age EPR, and more-negative current-account/fiscal balances. The overall score is the equal-weighted mean of the four pillar scores and is populated only when all four pillars are available. Scores are relative percentiles within the available country samples; they are not default probabilities, sovereign credit ratings, or trading signals.

### Initial data snapshot

The successful main-branch workflow generated a 254-country/area dashboard. Coverage by pillar was:
- Demographics: 237 country/area observations.
- Leverage: 32.
- Politics: 131.
- Balance of payments: 108.
- Complete four-pillar coverage: 26 countries/areas.

The highest relative overall risk scores in the 26-case complete sample were Brazil (75.5), South Africa (65.7), Mexico (64.4), Türkiye (63.0), United States (57.4), France (57.3), Italy (56.4), Canada (55.1), Malaysia (54.6), and Poland (50.6). These rankings are a descriptive snapshot, not a conclusion that these countries are at imminent crisis risk. The broad pillar samples include UN country/area entries and territories; the composite is limited to cases with complete coverage.

The workflow also uploads `four_horsemen_dashboard.csv` as the `four-horsemen-country-risk-dashboard` artifact for 14 days. Users can regenerate it locally with the data puller and dashboard runner.

### Tests and validation

Added:
- `research/sandbox/sandbox_strategy_42macro_four_horsemen.py`
- `data/pull_42macro_four_horsemen_data.py`
- `research/sandbox/run_42macro_four_horsemen_dashboard.py`
- `tests/test_42macro_four_horsemen.py`
- `.github/workflows/42macro-four-horsemen.yml`

Six synthetic tests cover the demographic formulas, five-year leverage z-scores, history requirements, stale-data rejection, relative risk ordering, and complete-case overall scores. The main-branch workflow successfully downloaded all four public data sources, built the dashboard, and uploaded the CSV. Strict Ruff lint and format checks passed.

Successful dashboard run: https://github.com/maulinb/taa-strategy-library-public/actions/runs/46539276767

Official/public references:
- 42 Macro, “Four Horsemen of Economic Risk,” January 2023 public presentation, slides 91–94: https://www.macrovoices.com/guest-content/list-guest-publications/4911-42-macro-macrovoices-01-2023/file
- UN World Population Prospects 2024: https://population.un.org/wpp/
- BIS Credit to the Non-Financial Sector: https://www.bis.org/statistics/totcredit.htm
- BIS Debt Service Ratios: https://www.bis.org/statistics/dsr.htm
- ILOSTAT employment-to-population ratio by sex and age: https://rplumber.ilo.org/data/indicator/?id=EMP_DWAP_SEX_AGE_RT_A
- World Bank Gini index: https://data.worldbank.org/indicator/SI.POV.GINI
- World Bank current-account balance (% GDP): https://data.worldbank.org/indicator/BN.CAB.XOKA.GD.ZS
- World Bank net lending/borrowing (% GDP): https://data.worldbank.org/indicator/GC.NLD.TOTL.GD.ZS

**Four Horsemen status: implemented, tested, and successfully generated a public-data dashboard; not a trading strategy.** Next: research the Global Liquidity Monitor as a separate public-data diagnostic.
