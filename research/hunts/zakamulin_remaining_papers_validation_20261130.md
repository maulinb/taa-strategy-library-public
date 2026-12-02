# Zakamulin remaining-paper validation status — 2026-11-30

This note records the latest main-branch empirical validations for the four priority papers. These are research/sandbox replications and extensions, not production strategy promotions. Transaction costs are zero by default unless a paper-specific sensitivity grid is explicitly being reported.

## 6792618 — Industry Rotation Using Market-State Similarity

**Status:** Full-text rule implemented and OOS validation run; retain as research-only pending an independent timing/universe audit.

- OOS: January 1990–December 2025.
- Paper-style 30-industry long/short: CAGR **12.61%**, excess Sharpe **0.82**, volatility **12.16%**, MaxDD **−23.75%**.
- 48-industry robustness: CAGR **12.50%**, excess Sharpe **0.84**, volatility **11.68%**, MaxDD **−18.97%**.
- Long-only extensions are separately labeled and are not the paper's long/short rule.
- Workflow: [46550331167](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46550331167), successful full-text validation job.
- Interpretation: strong risk-adjusted historical result, but not evidence of forward performance. Keep the 30-industry paper rule distinct from the 48-industry robustness and the long-only variants.

## 6376479 — Rethinking Trend Following: Optimal Regime-Dependent Allocation

**Status:** Full-text implementation and multi-dataset replication run; remaining differences from the paper are explicitly documented. No production promotion.

- The expanded 18-dataset replication covers **476 portfolios/assets**. Aggregate total-volatility Sharpe results:
  - 2-state TSM: **0.2128** vs paper **0.208**.
  - 2-state OPT: **0.5417** vs paper **0.506**.
  - 4-state DSM: **0.5228** vs paper **0.496**.
  - 4-state OPT: **0.6573** vs paper **0.628**.
- Per-asset-average Sharpe values are lower than the aggregate total-volatility Sharpe values; do not conflate the two aggregation conventions.
- U.S. market fixed-training OOS runs extend through December 2025. At the 1968 training cutoff, the two-state OPT Sharpe is **0.5583** vs paper **0.559**, and the four-state OPT Sharpe is **0.6242** vs paper **0.625**. The trailing-12-month arithmetic-sum convention is the closest match to the paper's reported calibration.
- The 48-industry extension trained through 1968 and evaluated 1969–2025 has CAGR **10.39%**, Sharpe **0.50**, MaxDD **−27.70%**, versus a matched passive equal-weight benchmark CAGR **10.75%**, Sharpe **0.43**, MaxDD **−52.70%**. This is an extension, not the paper's primary result.
- Workflows: [46550331324](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46550331324) (18 datasets) and [46550331218](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46550331218) (U.S. market/cost and convention audit), both successful.
- Interpretation: close calibration on the fixed-training U.S. benchmark; the 18-dataset aggregates are modestly above paper Sharpe values. Retain the documented aggregation and universe caveats.

## 6910478 — Does Momentum Time Risk Rather Than Returns?

**Status:** Full-text log-GARCH-X volatility-timing implementation and OOS run completed; research-only.

- OOS: January 1995–December 2025.
- Buy-and-hold: CAGR **11.21%**, excess Sharpe **0.611**, MaxDD **−50.14%**.
- Long-only momentum: CAGR **11.22%**, excess Sharpe **0.735**, MaxDD **−20.06%**.
- Log-GARCH-X volatility timing: CAGR **9.54%**, excess Sharpe **0.759**, MaxDD **−17.33%**.
- Long-short momentum: CAGR **10.23%**, excess Sharpe **0.552**, MaxDD **−38.79%**.
- Workflow: [46550331167](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46550331167), successful full-text validation job.
- Interpretation: volatility timing improves risk-adjusted performance and drawdown versus the buy-and-hold/long-only comparisons in this run, but it reduces CAGR. Keep the volatility forecast and exposure rule separate from the underlying momentum signal.

## 7318318 — Rethinking Time-Series Momentum in Equity Portfolios

**Status:** Ten-dataset paper replication and cost sensitivity completed; research-only.

- OOS: January 1990–December 2025; ten characteristic-sorted datasets.
- Equal-weighted average across datasets, zero costs:
  - Market-signal long-only: CAGR **11.05%**, Sharpe **0.669**, MaxDD **−31.40%**.
  - Own-signal long-only: CAGR **9.44%**, Sharpe **0.630**, MaxDD **−21.98%**.
  - Market-signal long-only plus volatility timing: CAGR **7.99%**, Sharpe **0.657**, MaxDD **−19.95%**.
  - Own-signal long-only plus volatility timing: CAGR **7.21%**, Sharpe **0.626**, MaxDD **−14.53%**.
- A 0–50 bp one-way cost grid was run across ten datasets, five subperiods, and ten strategy modes (2,500 rows). At 50 bp, market-signal long-only averages CAGR **10.64%**, Sharpe **0.640**, MaxDD **−32.47%**; own-signal long-only averages CAGR **8.79%**, Sharpe **0.576**, MaxDD **−23.16%**. Cost effects are monotone in the expected direction across the tested grid.
- Workflow: [46550331176](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46550331176), successful ten-dataset replication and cost-grid job.
- Interpretation: common market signals and long-only positioning outperform own-signal and long-short alternatives on average Sharpe in this sample. Volatility timing reduces drawdown but does not improve average Sharpe or CAGR for the market-signal long-only baseline.

## 4282126 — Optimal Trend-Following With Transaction Costs

**Status:** Theoretical implementation and empirical diagnostics exist, but the empirical input series does not yet match the paper's Table 1 moments. Do not report the current headline backtest as a paper replication.

The original run used the current French daily size portfolio series. It did not reproduce the paper's small-stock return moments. The official French library explains that CRSP FIZ was discontinued after the December-2024 release and CIZ was used from January 2025 onward. A separate December-2024 FIZ builder has now been added, with distinct VW, EW, and RF caches; the backtest compares FIZ and current vintages rather than silently mixing them.

- Official archive: `https://mba.tuck.dartmouth.edu/pages/faculty/Ken.French/ftp_202412/`
- Builder: `data/pull_french_4282126_fiz.py`
- Successful validation workflow: [46556421845](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46556421845): 16 focused tests passed; December-2024 FIZ source panels built; FIZ/current backtests and artifacts completed.
- FIZ and current value-weighted Lo 20 moments are nearly identical (FIZ: 12.75% annualized mean, 15.95% vol, skew −0.763, excess kurtosis 13.85; current: 12.86%, 15.97%, −0.764, 13.84). Both remain far from Table 1 (15.46%, 27.12%, +0.79, 1.54). Equal-weighted Lo 20 also fails the moment check.
- The CRSP FIZ/CIZ vintage change is therefore not the explanation. The paper's stated data description is insufficient to resolve its reported moments; exact source-file/processing convention remains an open replication blocker. The FIZ builder and both-vintage comparison are retained, but no paper-parity or OOS performance claim is made.

## 5618712 — The Fragility of Optimization (AR(12) Trend Following and OCA)

**Status:** Initial implementation and complete 22-portfolio OOS run passed; paper Sharpe parity is not yet satisfactory. Research-only.

- OOS: January 1960–December 2024, 780 months, 12 French value-weighted industries and 10 size portfolios.
- Buy-and-hold mean Sharpe: **0.4063** vs paper **0.413** for industries; **0.4396** vs **0.445** for size portfolios.
- Trend-following mean Sharpe: **0.4260** vs paper **0.465** for industries; **0.4841** vs **0.543** for size portfolios.
- Optimal capital allocation mean Sharpe: **0.2485** vs paper **0.407** for industries; **0.3254** vs **0.505** for size portfolios.
- OCA is unconstrained as specified, with mean risky weights around 1.93 (industries) and 1.66 (size) and some weights below −17 / above +20. At theta=1, none of the 12 industry streams and only 3/10 size streams remain solvent when compounded. The base AlgoResult wealth path clips returns below −100%; raw OCA returns are therefore separately calculated for Sharpe diagnostics.
- Workflow [46555918344](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46555918344) passed tests, data build, and the OOS run.
- Sensitivity workflow [46557472703](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46557472703) passed. Using current month-end RF as the TF threshold raises mean Sharpe to **0.4464** (industries) and **0.5142** (size), closer to paper values but still below; this remains a sensitivity because the theoretical paper assumes a constant RF. Using excess-return rather than total-return volatility in OCA leaves its Sharpe unchanged (**0.2484** and **0.3252**).\n- Interpretation: buy-and-hold parity is close; TF has an RF-threshold ambiguity; OCA has a material unexplained Sharpe gap. The next step is a forecast-moment estimation audit, not parameter tuning. No production promotion.

## 3997837 — A Regime-Switching Model of Stock Returns with Momentum and Mean Reversion

**Status:** Paper-specific theoretical replication completed; historical empirical replication remains open. This is not a standalone portfolio strategy.

The full text has been audited. The ESMSM engine is shared with SSRN 4217513 rather than duplicated. Added the exact overlapping k-month first-order autocorrelation AC1(k) calculation (Proposition 1 / Eq. 3), a paper-specific runner using the S&P Composite and DJIA Table 1 calibrations, tests, and a dedicated workflow. Workflow [46556583704](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46556583704) passed all 6 focused tests and generated the model-implied tables.

For NB(4), the model-implied return ACF first turns negative at lag **11** for the S&P Composite and lag **10** for the DJIA; AC1(k) first turns negative at horizons **12** and **11**, respectively. NB(1) remains positive and monotonically decays. These are model-implied theoretical results using published Table 1 moments and mean durations, not empirical ACF estimates from historical observations.

Remaining empirical gate: reproduce the historical S&P Composite/DJIA input series, Pagan–Sossounov durations, FAST-MCD autocorrelations, and the paper's 1,000-permutation null confidence bands. Do not report CAGR or promote this model as an investable strategy.

## 5527080 — Mean-Variance Strikes Back: Reassessing the Superiority of 1/N Diversification

**Status:** U.S. 18-dataset replication implemented and first OOS comparison substantially reproduces the paper; international and concentration extensions remain open.

Workflow [46558427318](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46558427318) built all 18 French value-weighted monthly panels, ran all five estimation windows, and completed 5,000 synchronous stationary-bootstrap replications.

For T=120, median MV Sharpe is **0.733** versus paper **0.733**, median sample-scaled 1/N Sharpe **0.322** versus **0.322**, and MV wins **17/18** datasets as in the paper. The median dataset-level Sharpe difference is 0.409 versus paper 0.426; global stationary-bootstrap p-value is 0.0056 versus 0.001. Seventeen of eighteen 1/N dataset Sharpes match to 0.001; the largest row-level discrepancy is Size × Net Share Issues. The 90-month sensitivity also closely matches the paper. T=40/50 medians and 40–60 month global p-values remain discrepant.

The paper's one-sided Jobson–Korkie/Memmel test has been added and is in the latest validation workflow. Remaining scope: investigate the Net Share Issues panel and short-window estimator conventions without tuning; compare final individual p-values; add expected-block-length 5–20 sensitivity; reproduce the 20 developed-country and regional portfolios; and only then assess the 49-industry HHI extension if firm-level market-cap inputs can be sourced. No production promotion yet.



## Latest continuation — 2026-12-02

### SSRN 6376479

The latest paper-faithful U.S. workflow [46789542433](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46789542433) passed on commit `9b709c75`: 23 focused tests passed, the eight fixed-training U.S. cutoffs ran, the cost grid completed, and the artifact was inspected. The arithmetic-sum 12-month excess-return regime convention reproduces the 1968 paper values to rounding: TSM 0.4128 vs 0.413; 2-state OPT 0.5583 vs 0.559; DSM 0.5035 vs 0.504; 4-state OPT 0.6242 vs 0.625. OPT weights also match the paper's 1968 values to rounding. The paper text specifies trailing 12-month cumulative excess return but does not explicitly state simple-compounding versus summation; arithmetic sum is retained as the operational convention because it reproduces both published tables and weights, while compound simple/log materially fails parity. This remaining wording ambiguity is documented in the 45-paper tracker. The 10 bp cost grid median across cutoffs gives 4-state OPT 9.26% CAGR / 0.6584 net excess Sharpe / -17.39% MaxDD, and 2-state OPT 11.10% / 0.6495 / -22.41%. Still research-only: realistic spreads, impact, borrow/financing and execution costs are not modeled, and the 18-dataset aggregate discrepancy remains open.

### SSRN 2209048 — next distinct paper

Full text reviewed; no existing exact implementation found. It is a long-horizon annual forecasting/allocation model, not a monthly signal. Before code, verify the cached Shiller parquet contains the official real dividend-adjusted total-return price series and reproduce the paper's annual 1871–2011 return moments. The next implementation gate is recorded in research/hunts/zakamulin_45_paper_review_tracker_20261128.md; do not substitute price-only SPY or tune to reported moments if the source series is unavailable.


## 2026-12-02 continuation — SSRN 2209048 annual source and forecast validation

The paper-specific workflow [46797819512](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46797819512) completed successfully. It passed compilation, all 31 focused tests, the official annual Shiller panel build, 10,000-permutation recursive OOS forecasts, and artifact upload.

- The annual Chapter 26 `Return` field (official `Data` worksheet, column 15) yields 141 annual log real total returns from 1871–2011 and reproduces all Table 1 moments to rounding. This supersedes the earlier monthly real-total-return-index source audit and the incorrect PPI-construction hypothesis recorded in the initial spec.
- Recursive forecast output: 77 OOS origins, 847 horizon-selection rows, and 480 stratified AC1/VR rows. Selected k counts: 10 (13), 12 (29), 13 (8), 14 (12), 15 (15). Long-horizon AC1 p-values at k=15–17 are significant in the full and post-1926 samples across 1–5 bins, but not in 1871–1956.
- Table 5 ratios are close for MR and LTY but not PE10/PD. Full-period current vs paper: MR 1.3526 vs 1.35; PE10 1.5039 vs 1.44; PD 1.1250 vs 1.33; LTY 0.4678 vs 0.44. The first and second subperiods show the same pattern: do not tune to the paper; audit predictor vintage/timing.
- Remaining: implement all four horizon-sequence bootstrap methods and conservative 10,000-replication p-values; resolve PE10/PD predictor definitions; identify the historical-mean volatility estimator and implement q=1/q=15 Table 6 allocation. Until then this is a partial forecast-model implementation, not a complete investable strategy.

### Next unimplemented paper — Zhou et al. (2020), SSRN 2624650

The primary PDF is already present at `docs/literature/ssrn-2624650.pdf`; the inventory records no dedicated implementation. Extract and read the PDF, transcribe the dynamic anomaly-portfolio rebalancing rule, verify exact French anomaly datasets and point-in-time timing, and compare with existing static anomaly and rebalancing modules before coding. Do not begin from the inventory summary alone.
