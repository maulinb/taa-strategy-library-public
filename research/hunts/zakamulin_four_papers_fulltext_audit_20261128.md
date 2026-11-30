# Zakamulin Full-Text Audit — Four 2026 Papers

Date: 2026-11-28
Source files: the 45 PDFs committed under `docs/literature/zakamulin/`, extracted by the dedicated GitHub Actions workflow `Extract Zakamulin research PDFs`. This note records findings from the actual PDFs, not abstracts or third-party summaries.

## PDF extraction

- 45 PDF files processed successfully.
- 45 text files generated; 3.3 MB uncompressed text.
- Artifact: GitHub Actions run 46179806811, artifact `zakamulin-pdf-text`.
- The PDFs were already in the repository; the earlier blocker was binary decoding through the GitHub connector, not missing files.
- The extraction workflow is committed at `.github/workflows/extract-zakamulin-pdfs.yml`. It is being corrected to emit real line breaks in extracted text.

## 1. SSRN 6792618 — Industry Rotation Using Market-State Similarity

**Full-text verdict:** the abstract's three-variable market state is correct. The one-variable CXO summary is incomplete; it describes the rolling candidate search and parameters but omits two state variables and some implementation details.

### Exact state and similarity method

At month-end t, using monthly market excess return r(m,t):

- Current market excess return: q(R,t) = r(m,t).
- 12-month market Momentum: M(m,t) = (1/12) * sum(j=0..11) r(m,t-j). This is an arithmetic average including month t.
- Change in Momentum: delta M(m,t) = M(m,t) - M(m,t-1) = (r(m,t) - r(m,t-12))/12.
- Standardize each of these three series separately using a rolling 120-month mean and standard deviation.
- Winsorize each standardized value to [-3,+3].
- Current state is the 3-vector of winsorized standardized values.
- Similarity distance is ordinary 3-dimensional Euclidean distance; each standardized variable has equal weight.
- Candidate set is I(t) = {t-L+1, ..., t-B-1}, with L=480 months and B=36 months in the baseline.
- Select K(t)=ceil(f*|I(t)|), f=0.20, with the K smallest distances.
- For each industry i, forecast next-month excess return as the arithmetic mean of industry i's excess returns in month s+1 across selected historical states s.
- Signal x(i,t)=+1 if that forecast is strictly positive, and -1 otherwise (including exactly zero).
- Baseline portfolio return is (1/N)*sum_i x(i,t)*r(i,t+1): equal absolute weight 1/N across **all** industries, not 100% long plus 100% short separately. Gross risky exposure is 100%; net exposure varies with the number of positive/negative forecasts.
- Signal formed at t is applied to returns in t+1.

### Data and benchmark facts

- Main universe: 30 value-weighted Kenneth French industry portfolios; robustness universes: 10, 12, 17, 38, and 48 industries.
- Monthly market excess return, industry returns, risk-free rate, and factors are from Kenneth French data library, July 1926–December 2025.
- Baseline main OOS period: January 1990–December 2025. Also reports 1970, 1980, and 2000 starts.
- 1990–2025 baseline results: Similarity strategy mean return 9.85%, standard deviation 12.17%, Sharpe 0.81, max drawdown 20.92%; passive equal-weight industry benchmark 8.87%, 15.90%, 0.56, and 52.96%, respectively.
- 2000–2025: Similarity 9.90%, 12.79%, 0.77, -20.92%; passive 8.76%, 16.72%, 0.52, -52.96%.
- The main strategy is long-short with signed equal weights. A positive-only/long-only portfolio is not the paper's main strategy.
- Paper examines transaction costs, factor-adjusted performance, alternative universes and parameter sensitivity; extract those tables before making any headline claim beyond the baseline.

### Existing library implementation corrections required

The current `strategy_zakamulin_indrot.py` is not a faithful implementation:
1. It uses only Mkt-RF z-score; must use all three state variables.
2. It does not winsorize standardized state variables at ±3.
3. It uses absolute one-dimensional distance, not 3D Euclidean distance.
4. It floors the neighbour count rather than taking the paper's ceiling.
5. It currently assigns equal weights within the positive and negative groups separately (100% gross on each side); the paper assigns ±1/N to every industry.
6. It currently forecasts on raw industry returns, not industry excess returns.
7. It places signal weights at row t+1 even though AlgoResult itself holds B[t] over t→t+1 via B.shift(1). This creates an extra period of lag. Weights must be stored at decision date t; the result engine applies the single lag.
8. The 48-industry universe is a robustness universe, not the baseline 30-industry universe.
9. Existing long-only mode should remain clearly labeled as a library extension, not attributed to the paper.

Do not promote changes until tests verify state-vector construction, rolling standardization, winsorization, candidate boundaries, ceil neighbour count, signed 1/N weights, excess-return forecasts, and single-lag execution.

## 2. SSRN 6376479 — Rethinking Trend Following: Optimal Regime-Dependent Allocation

**Full-text verdict:** the current library's reconstruction uses the wrong optimization score. The paper's closed-form solution is not regime Sharpe (mean / standard deviation).

### Exact theory and allocation rule

For regime s, define:
- p(s) = probability of observing regime s.
- m(s) = E[r(t) | s(t-1)=s], conditional mean excess return.
- q(s) = E[r(t)^2 | s(t-1)=s], conditional **second moment**, not variance.
- a(s) = p(s)*m(s), and b(s)=p(s)*q(s), B=diag(b(s)).

The unconstrained Sharpe-maximizing regime weights satisfy:

`w*(s) ∝ m(s)/q(s)`.

Practical estimated scores are `score(s)=m_hat(s)/q_hat(s)`. Normalize by the largest positive score `c=max_s score(s)`; then project to the long-short box:

`w*(s)=max(score(s)/c, -1)`.

The maximum-score regime receives +100%; negative scores can be clipped at -100%; weak scores approach zero. The derivation follows a generalized Rayleigh quotient and is exact under the paper's model.

### Regime definitions and training design

- 2-state: Bull if trailing 12-month cumulative excess return is positive; Bear if nonpositive.
- 4-state: SLOW sign is trailing 12-month cumulative excess return; FAST sign is the most recent 1-month excess return. Bull=(+,+), Correction=(+,-), Bear=(-,-), Rebound=(-,+).
- U.S. total-market tests use expanding **training samples** beginning July 1926, extended in five-year increments through December 2003; weights are estimated in-sample and then held fixed through the subsequent OOS period ending December 2025.
- For 18 U.S. characteristic-portfolio datasets, common sample starts July 1963 and training ends December 1997; OOS is January 1998–December 2025.
- International country-index training starts January 1975 (Canada 1977), with training through December 2003 and subsequent OOS.
- The 2-state U.S. example trained through Dec 1968 gives OPT weights (Bull=1.00, Bear=0.05), OOS Sharpe 0.559 vs TSM 0.413.
- The 4-state U.S. example trained through Dec 1968 gives OPT weights (Bull=1.00, Correction=0.61, Bear=0.01, Rebound=0.09), OOS Sharpe 0.625 vs DSM 0.504.

### Existing library implementation corrections required

The current `strategy_zakamulin_opt.py` uses `abs(mean)/std` to rank regimes and signs it. The paper requires `mean / second_moment`, normalized by the largest positive score and lower-clipped at -1. The existing 60-month burn-in and rolling expanding re-estimation at every month do not match the paper's fixed in-sample training / fixed OOS weights in the reported experiment. The 2-/4-state signal definitions are close, but need exact cumulative excess-return semantics and the stated training cutoffs. Existing multi-asset TAA and long-only variants are extensions, not the paper's canonical reported rule.

## 3. SSRN 6910478 — Does Momentum Time Risk Rather Than Returns?

**Full-text verdict:** the paper supplies a fully specified risk-timing test and a model-implied volatility-timing strategy.

### Exact variables and models

- Monthly market excess return r(t) is formed by compounding daily market excess returns within calendar months.
- 12-month Momentum M(t) = sum(j=0..11) r(t-j), including month t.
- Monthly realized volatility RV(t) = sqrt(sum of squared daily market excess returns within month t).
- Predictive tests regress future monthly returns and realized volatility at horizons 1–4 on current 12-month Momentum and current monthly return, with Newey-West HAC inference.
- Reduced-form volatility model: `log RV(t+1)^2 = c + bM*M(t) + br*r(t) + error`.
- Persistence-controlled model adds `rho*log RV(t)^2`.
- Trading model is realized log-GARCH-X:
  `log RV(t+1)^2 = c + rho*log RV(t)^2 + alpha*log(z(t)^2) + betaM*M(t) + betar*r(t) + error`,
  where `z(t)=(r(t)-mu_hat)/RV(t)`.
- Long-short Momentum weight is sign(M(t)); long-only weight is 1{M(t)>0}.
- Model-implied volatility-timing raw weight is `exp(-forecast(log RV(t+1)^2))`. It is rescaled to target average exposure using the estimation window and clipped to [0,1.5] in the baseline.
- Initial estimation window: Jan 1927–Dec 1994. OOS: Jan 1995–Dec 2025. The log-GARCH-X model is re-estimated annually with an expanding estimation window.
- Table 5 OOS annualized results: volatility timing mean 7.18%, vol 9.48%, Sharpe 0.757; long-only Momentum 9.04%, 12.31%, 0.735; long-short Momentum 8.60%, 15.59%, 0.551; buy-and-hold 9.49%, 15.55%, 0.610.
- This supports risk reduction rather than return prediction as the main long-only mechanism. Do not use a simple inverse-volatility heuristic as a substitute for the specified log-GARCH-X forecast if claiming paper replication.

## 4. SSRN 7318318 — Rethinking Time-Series Momentum in Equity Portfolios

**Full-text verdict:** exact signal, timing and volatility estimator are available; the prior specification can now be advanced to implementation design.

### Exact directional strategy

- Own Momentum for portfolio i: arithmetic average of its current and preceding 11 monthly excess returns.
- Market Momentum: arithmetic average of current and preceding 11 monthly market excess returns; the same signal is applied to every portfolio in a given month.
- Signals observed through month t determine position for month t+1.
- Long-short: +1 if Momentum > 0, else -1.
- Long-only: +1 if Momentum > 0, else 0; the inactive allocation stays in the risk-free asset and is not redistributed to other portfolios.
- Equally weighted portfolio-dataset return: (1/N)*sum_i z(i,t)*r(i,t+1). In long-only modes the aggregate risky exposure can be below 100%.
- Volatility timing uses daily portfolio excess returns and an EWMA variance forecast:
  `sigma_hat(i,tau)^2 = 261 * sum(j>=0) (1-delta)*delta^j*(rd(i,tau-1-j)-mu_hat(i,tau))^2`,
  where `mu_hat` is the corresponding EWMA daily mean and `delta=60/61`. The forecast uses daily returns only through the final trading day of month t.
- Inverse-volatility multiplier is `sigma_target/sigma_hat(i,t)`, with common annualized target `sigma_target=10%`. Baseline has no leverage cap.
- Five base strategies are compared with and without volatility scaling (ten variants total): buy-and-hold; Own Momentum long-short; Own Momentum long-only; Market Momentum long-short; and Market Momentum long-only.
- Data: ten Kenneth French U.S. characteristic-sorted datasets—four univariate value-weighted decile sorts (Size, Book-to-Market, Operating Profitability, Investment; 10 portfolios each) and six bivariate value-weighted 5x5 sorts (Size×B/M, Size×OP, Size×Investment, B/M×OP, B/M×Investment, OP×Investment; 25 portfolios each). The main evaluation sample is January 1990–December 2025; July 1963–December 2025 is the full-sample robustness window. The 30-industry dataset is not one of the paper's ten datasets.
- Main conclusion: Market-Momentum Long-Only has the highest average Sharpe; Market-Momentum Long-Short has best six-factor alpha. Inverse-volatility timing helps weaker long-short strategies but adds little to the best Market-Momentum Long-Only specification.

### Implementation implication

The most useful first library implementation is a factorial research suite on the French portfolio datasets, not a single SPY-only strategy. It should use the actual daily French portfolio return data for the EWMA volatility overlay and preserve the paper's no-redistribution long-only aggregation. The existing library's single-asset momentum and volatility-managed strategies are not substitutes for this cross-sectional common-signal experiment.

## Work status (updated 2026-11-28)

- PDF text extraction succeeded for all 45 PDFs.
- Four priority papers (6792618, 6376479, 6910478, 7318318) have been reviewed from full text.
- SSRN 6792618 now has a sandbox implementation using the exact 30-industry monthly baseline and 48-industry robustness universe. The 30-industry 1990-2025 backtest reports 9.99% annualized mean excess, 12.16% volatility, 0.82 excess Sharpe, and -23.75% max drawdown, versus paper values 9.85%, 12.17%, 0.81, and -20.92%. The passive benchmark reproduces the paper's mean excess return (8.87%), Sharpe (0.56), and max drawdown (-52.96%) closely.
- The 6792618 focused tests passed (26 tests in the combined Zakamulin strategy-only workflow). The French-data backtest workflow completed and uploaded the generated data caches and reports.
- SSRN 6376479 has a separate fixed-training-window implementation and validation workflow. The current run uses a 48-industry extension, not the paper's principal market/characteristic-portfolio samples; its metrics are exploratory and must not be described as a direct replication.
- SSRN 6910478 now has a full-text sandbox implementation and completed January 1995–December 2025 OOS backtest. Volatility timing reproduces the paper's mean excess return/volatility/Sharpe at 7.20%/9.48%/0.759 versus 7.18%/9.48%/0.757; the three directional benchmarks also match closely. Focused tests passed. Repository-only extra diagnostics: volatility timing CAGR 9.54%, MaxDD -17.33%; long-only momentum CAGR 11.22%, MaxDD -20.06%; buy-and-hold MaxDD -50.14%.
- SSRN 7318318 now has a paper-faithful ten-dataset sandbox implementation, daily French data builder, ten strategy variants, six-factor alpha calculation, focused tests, and a French-data backtest workflow. The backtest is pending; no ten-dataset performance result is claimed yet. The separate 30-industry implementation is only a single-universe extension, not a paper dataset.
- Existing production strategies and original historical results remain untouched. New implementations stay in `research/sandbox/` until parity, robustness, and review are complete.


## Ten-dataset replication run completed (2026-11-28)

GitHub Actions run [46193066358](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46193066358) completed successfully on `main`. It rebuilt the French factor/industry caches, reran the 6792618, 6376479, and 6910478 validations, and completed the paper-faithful ten-dataset SSRN 7318318 experiment. The 25-file report/cache artifact is [zakamulin-6792618-backtest-and-french-caches](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46193066358/artifacts/15282587525).

### SSRN 7318318 — main OOS 1990-01 through 2025-12

Arithmetic averages across the ten Kenneth French datasets (not a pooled portfolio):

| Variant | CAGR | Mean excess | Volatility | Sharpe | Six-factor alpha | Max drawdown |
|---|---:|---:|---:|---:|---:|---:|
| Buy and hold | 11.33% | 9.48% | 16.46% | 0.578 | 0.08% | -53.10% |
| Buy and hold + volatility timing | 8.07% | 5.54% | 9.21% | 0.606 | -0.00% | -19.80% |
| Own momentum long-only | 9.44% | 7.00% | 11.19% | 0.630 | 0.27% | -21.98% |
| Own momentum long-only + volatility timing | 7.21% | 4.57% | 7.34% | 0.626 | 0.27% | -14.53% |
| Market momentum long-only | 11.05% | 8.72% | 13.13% | 0.669 | 0.90% | -31.40% |
| Market momentum long-only + volatility timing | 7.99% | 5.37% | 8.23% | 0.657 | 0.50% | -19.95% |
| Market momentum long-short | 9.66% | 7.96% | 16.57% | 0.484 | 1.72% | -48.74% |
| Market momentum long-short + volatility timing | 7.71% | 5.20% | 9.27% | 0.565 | 1.00% | -26.50% |

The market-momentum long-only variant has the highest mean Sharpe among the tested directional strategies (0.669), while market-momentum long-short has the highest mean six-factor alpha (1.72%). Volatility timing materially lowers drawdowns and volatility, but also lowers CAGR; it does not improve the already-strong market-momentum long-only Sharpe in this run (0.657 vs 0.669). This is a useful trade-off, not an unconditional improvement.

Full-sample 1963-2025 averages and per-dataset results are retained in the CSV/TXT artifact. These figures are the implementation's independent backtest results, not a claim that every paper table has been exactly replicated. The study's daily EWMA estimate, signal lag, ten-universe construction, and factor regressions remain subject to a final source-to-code parity review.

### Zhou, Zhu & Qiang (2012) data builder

The proxy-data rebuild passed in [run 46193111959](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46193111959). It produced 22,441 daily rows from 1926-07-01 through 2011-03-31 and 22,242 valid ex-dividend signal-price observations. The source panel is explicitly a Dow/S&P + Schwert + Shiller + French RF proxy, **not** a CRSP-exact replication. The fix bounds post-1962 dividend reconstruction to the requested paper sample so the shared S&P cache's later dates do not demand out-of-sample dividend observations.

The focused GMA/data tests passed in that run. Strict Ruff separately found two unused imports in the data builder; they were removed in commit `3c1d081`, and its follow-up code-quality run is pending.


## Continuation update — 2026-11-30

### SSRN 7318318 — ten-dataset cost validation is now complete

The later cost-validation workflow (run [46449957327](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46449957327)) completed successfully. Its artifact was inspected and contains 200 base rows plus 2,500 cost-validation rows (10 French datasets × 10 strategy variants × 5 one-way cost levels × 5 evaluation periods).

At 10 bp one-way costs, median full-OOS (1990-01 through 2025-12) results across the ten datasets are:

| Variant | Median net CAGR | Median net Sharpe | Median MaxDD |
|---|---:|---:|---:|
| Buy-and-hold | 11.41% | 0.580 | -53.10% |
| Market momentum long-only | 11.03% | 0.674 | -30.62% |
| Market momentum long-only + volatility timing | 7.89% | 0.669 | -19.10% |
| Own momentum long-only | 9.38% | 0.644 | -22.61% |
| Own momentum long-only + volatility timing | 7.04% | 0.638 | -14.79% |

For market-momentum long-only, median net CAGR / Sharpe / MaxDD by period were: 1990s 16.7% / 0.913 / -19.5%; 2000s 7.1% / 0.458 / -12.8%; 2010s 9.3% / 0.676 / -21.7%; and 2020-2025 11.4% / 0.580 / -27.8%. Volatility timing reduced median drawdown in each slice but reduced CAGR; its 2020-2025 Sharpe was 0.314. These are medians of independent dataset-level results, not a pooled portfolio. The cost grid is a bps sensitivity on drift-aware turnover, not a calibrated spread/market-impact or borrow-cost model.

**Status:** ten-dataset implementation, tests, OOS backtest, and stated cost sensitivity are complete. It remains sandbox research pending review of source-table parity and a more complete implementation-cost model; do not promote based only on the headline median.

### SSRN 6910478 — replication status confirmed

The expanding log-GARCH-X implementation and French-data OOS validation are complete. January 1995–December 2025 volatility-timing results reproduce the paper's annualized mean excess return / volatility / Sharpe at 7.20% / 9.48% / 0.759 versus 7.18% / 9.48% / 0.757. Preserve the documented average-exposure calibration assumption; do not simplify the model to a generic inverse-volatility heuristic.

### Remaining priority among these four papers

SSRN 6376479 remains the key unresolved paper-table validation: the market implementation is available, but the Table 2/5 OOS Sharpe discrepancy and regime-weight convention audit must be closed before treating it as replicated. SSRN 6792618 remains close on the baseline mean/volatility/Sharpe but has a MaxDD discrepancy and state/neighbor parity review outstanding.


## New Zakamulin implementation — SSRN 4217513 (2026-11-30)

Started a distinct, previously unimplemented paper: Zakamulin & Giner, *Optimal Trend Following Rules in Two-State Regime-Switching Models* (SSRN 4217513; Journal of Asset Management, 2024).

- Theory engine: `research/sandbox/zakamulin_optimal_trend_following.py`
- Tests: `tests/test_zakamulin_optimal_trend_following.py`
- Paper/replication specification: `research/hunts/zakamulin_4217513_optimal_trend_following_spec.md`
- Commits: `8204c0d` (module), `e5fa677` (initial tests), `4d355d8` (spec), `83445ab` (end-to-end NB/ESMSM weight builder), `e894db8` (wrapper test).

Implemented from equations in the paper: NB(q) duration MLE, expanded-state Markov transition matrix, aggregated macro-state transition probabilities, regime-implied return autocorrelation, Yule-Walker AR coefficients, normalized AR return weights, closed-form Markov EMA parameters, trailing-return indicator, and one-period-lagged long/cash execution. The end-to-end builder fits bull and bear duration distributions separately and constructs the 30-lag ESMSM return-weight vector from 100 AR coefficients.

**Not yet empirically replicated:** no Pagan–Sossounov turning-point implementation or validated 1875–1974 monthly source panel has been connected. Do not claim Table 3/4 reproduction or production readiness. There is also a source-text discrepancy: Table 2 minimum durations are 4/5 months while Table 3 reports NB shapes through q=6; the code respects standard NB support and records this issue rather than inventing likelihoods. The paper's reported Table 3 q=4 estimates (p=0.143 bull, p=0.192 bear) remain the first target for validation.

Next: verify the NB(q) parameterization against the complete PDF, reproduce the paper's turning points and duration MLE, then compare NB(4) weights and international-market Sharpe results against Table 4. The empirical design uses US-fitted weights from Jan 1875–Dec 1974, US OOS Jan 1975–Dec 2020, and full available samples for 15 non-US markets; compare with 12-month momentum, 10-month SMA, and buy-and-hold.


### 4217513 theory-engine follow-through

Added an end-to-end `fit_semi_markov_optimal_weights` wrapper that fits bull/bear NB durations separately, derives per-substate transition probabilities, computes 100 autocorrelations/AR coefficients, and returns normalized 30-lag weights. Added a wrapper-level synthetic test and a guard/test requiring positive Markov persistence for the closed-form EMA solution. Latest code/test commits: `fee9fb4`, `561c6d0`. GitHub Actions test execution is not confirmed in this session; these tests are committed but should be run in the repository CI before empirical use.


## SSRN 4217513 — price-only Pagan–Sossounov dating correction (2026-11-30)

- Source audit confirmed that Pagan–Sossounov (2003) defines turning points on a monthly **stock price index** (capital gains), not a dividend-reinvested total-return wealth index. The published dating algorithm uses unsmoothed raw prices, an eight-month window on either side, alternation, six-month endpoint censoring, a 16-month minimum cycle, a four-month minimum phase, and the 20% one-month exception. See the original article's Sections 2 and Appendix B: https://onlinelibrary.wiley.com/doi/10.1002/jae.664.
- The prior 4217513 calibration constructed the dating series by compounding the total-return market panel. That is a methodology mismatch even though the turning-point mechanics were implemented. The prior bull/bear duration discrepancy (29.24 / 11.96 months versus 23.56 / 16.07) therefore cannot be treated as a clean rejection of the paper's chronology.
- Corrected research/sandbox/zakamulin_two_state_optimal_trend.py to load Shiller's monthly S&P **price-only** P series for the P&S dating pass, while retaining total-return market returns for conditional return/volatility estimates within dated phases. This is explicitly labeled a public price-only proxy, not the paper's original NBER/CRSP capital-gain series. The fallback compounded-return dating path remains only for synthetic/unit-test compatibility and is labeled as such.
- Added a focused test proving that a supplied price-only series drives the dating output; updated .github/workflows/zakamulin-4217513.yml to compile the Shiller price loader and include it in the trigger paths.
- Commits: implementation a83e01fde97149febf95c00cd682628f65b9e4fb; missing-month-safe fallback a4707a43bf685073d691f9d8d3f6954ba1cd61dd; price-only test 2b48b7038d1071f760e20f93ef53742bf7301a09; workflow update d38febd336a34ca4013ee860eb9110a5870db674.
- **Validation pending:** the updated dedicated workflow has not yet reported a status at the time of this log entry. Reinspect the new artifact before quoting revised state durations, NB MLE, or Table 2 parity. The French 1926 return gap remains split for return-panel alignment; the Shiller P series itself supplies the uninterrupted price-only dating history.

- Follow-up integrity fix: price history is continuous across the French Jan–Jun 1926 market-return gap, but the return panel is not. Aligned subsegments now receive unique phase IDs so the NB duration summary cannot collapse same-numbered phases on opposite sides of a missing-return gap. Added a regression test with an eight-month synthetic return gap. Commits: `d85d7bcaa36359dbd2b34105739ada24201c623b` and `61dfd9a292877e167445cec42dce3a5c5fbe455a`. This fix is included in the newly-triggered validation run; no new metrics are claimed yet.

- Workflow dependency hardening: added `xlrd` to the dedicated Actions install list because the Shiller workbook loader explicitly requests the xlrd engine; without it, a clean runner could fail before reaching the CSV-mirror fallback. Commit `61034cd247e72bfa0e492b923cb1157f91face48`. The run in progress was launched before this dependency update, so inspect its setup step and use a post-update run for final validation.


### SSRN 4217513 — continuous-price chronology correction (2026-11-30)

- Artifact inspection of the first price-only run (workflow `46493579003`) confirmed 27 bull / 26 bear phases, mean durations 22.70 / 15.62 months, and NB MLE q=3 for both states. This is closer to Table 2 than the earlier total-return dating but remains not exact.
- A further code review found that the calibration then split the Shiller price history wherever the *return* panel had a missing month and re-ran the turning-point algorithm on each aligned segment. That is not correct: P&S turning points must be dated on the continuous price-only history; only after phase boundaries are fixed should observed market returns be aligned within phases.
- Corrected `estimate_pagan_sossounov_calibration` to date turns on each contiguous price segment first, calculate phase durations from price dates, and then align/drop missing market-return observations within those fixed phases for conditional return moments. NB duration fitting now uses the actual price-dated phase durations, including phases spanning the French Jan-Jun 1926 market-return gap. Added a regression assertion that a synthetic return gap does not split the continuous price chronology.
- Implementation commit `306875fc26c596c2e870f27bd2478d87fb7725bd`; test commit `5bf10ea031336a4fe76a80e914ba9508fb85620c`. The latest dedicated workflow `46494243277` has passed compilation and all focused tests; its frozen-weight OOS/data-artifact stage is still running. Do not yet quote the corrected Table 2 durations or new OOS metrics.


### SSRN 4217513 — source-aligned 1835–1997 price chronology (2026-11-30)

- The paper's cited Pagan–Sossounov source does not use Shiller P as its historical chronology. Pagan & Sossounov's Appendix A specifies Schwert monthly stock-price history for 1835–1870 and the S&P/NBER index from 1871 onward; it also says the four missing NYSE-closure observations in 1914 were linearly interpolated for the price-index chronology. See the original article and its Appendix A/B: https://onlinelibrary.wiley.com/doi/10.1002/jae.664.
- Added `data/pull_zakamulin_4217513_price_index.py` and registered local-only cache `zakamulin_4217513_price_index_private.parquet`. It splices Schwert unadjusted capital returns (1835–1870), NBER Macrohistory M1125AUSM343NNBR (1871–1956; only the documented Aug–Nov 1914 gap is linearly interpolated), and Shiller P (1957–1997). The source page prohibits redistribution/commercial use without permission; the private Schwert/composite cache is git-ignored and explicitly excluded from artifacts.
- The 4217513 calibration now loads this source-aligned chronology, retains the pre-1875 and post-1974 history for P&S symmetric-window/end-point censoring, and fits only phases fully contained in Jan-1875–Dec-1974. Total market returns are aligned only after price turning points are fixed.
- Added parser/splice tests and updated the dedicated workflow's compile/test paths. Commits: builder `bba871d80572b4b237b2dd0e3305414d98a1d123`; cache registration `080b610b59017da069a58966d42b640cfd241d1b`; module integration `a564ef1aed607e2d884fe8534380a1e4386b7838`; extend historical buffer `795b5eaffa4b69c1efb4f5051a8f8e36069fc7e2`; complete in-window phase filter `b5ffc216d59191021f804611826a905bba9a9b6f`; tests `54aa7ef402e80c3b937e4bac58b9224c4bc1e9dc`; workflow `52f343405a09ad68981f61c178467a8421c71665`.
- **Pending validation:** the latest workflow must confirm the historical source downloads, parser/splice tests, full Table 2 chronology, NB(q) MLE, and frozen-weight OOS outputs. Do not quote new metrics until that run completes. The previous price-only Shiller proxy run passed but remains diagnostic only; it produced 29 bull/28 bear phases, means 24.38/15.71 months, and NB MLE q=2/q=3, not the paper's q=4/q=4. The Table 3 source-data/likelihood discrepancy remains open.


### SSRN 6376479 — regime signal convention resolved by table parity (2026-11-30)

- The U.S. market workflow `46494982817` completed successfully. The convention audit establishes that the paper's 12-month cumulative market excess-return regime signal is the **arithmetic sum** of monthly excess returns, not compounded simple returns. This is the convention that reproduces the paper's exact 1968 examples.
- At the 1968-12 training cutoff, arithmetic-sum results: 2-state OPT Sharpe 0.5583 vs paper 0.559; 2-state TSM 0.4128 vs 0.413; 4-state OPT 0.6242 vs 0.625; 4-state DSM 0.5035 vs 0.504. The estimated 2-state OPT weights are {bull 1.000, bear 0.052} vs paper {1.00, 0.05}; 4-state OPT weights are {bull 1.000, correction 0.608, bear 0.007, rebound 0.089} vs paper {1.00, 0.61, 0.01, 0.09}. These are near-exact table matches and resolve the previous U.S. Table 2/5 discrepancy.
- The baseline `market_regimes` implementation in `research/sandbox/zakamulin_regime_optimal_fulltext.py` and per-asset classifier in `research/sandbox/zakamulin_regime_optimal_18_datasets.py` have now been changed to the arithmetic-sum convention. The convention-audit script retains compound-simple and compound-log only as diagnostics. Added regression tests that deliberately distinguish arithmetic sum (+12%) from compound return (negative) and assert the paper's state label.
- Commits: canonical market signal `68f0b3c55c277d1ba15102ff18b4443a096b3085`; 18-dataset classifier `cb669d64ec60bc84f6070e0eec703845b34a33f8`; market test `916c5f6206982eb6b45747c419471c5b074ca84c`; 18-dataset test `34f103b30f7d11d821f4dc535324774c8dd90ad0`. The 18-dataset full replication must be rerun on this corrected convention before its prior Table 8 comparisons are treated as final.

- Additional P&S algorithm correction (2026-11-30): the 20% exception for a phase shorter than four months is based on the **total price move between the two adjacent turning points**, not whether any single monthly return inside the phase exceeds 20%. Replaced the earlier single-month test with `abs(P_right/P_left - 1) >= 20%` and added a regression test where an interim +25% spike reverses to a +10% net phase move. Commits `ce4de466a4cfaa1e45328d4abfab3152d0cb7eeb`, `dcb424b0b000889066a339ff372dc2c37555a1f6`, `41e255bb097af10817020fc52f5be09e500f184a`. This change is included in the next dedicated 4217513 validation run; previous 1835-1997 composite-source results must be treated as provisional until rerun.

- Validation note: dedicated run `46495365304` compiled the implementation/builders successfully but its focused tests exposed two issues: the synthetic supplied-price test still expected the former Shiller-only label, and the Schwert parser called `.to_period()` on a pandas Series instead of a DatetimeIndex. Corrected both, explicitly normalized NBER CSV dates to a DatetimeIndex, and kept the new phase-amplitude regression test. Fix commits `b0ba5a6213d66c855f8b7dcd3aec56590dd240a5`, `83148aceea1352bbbd9b56bd2d47e7952d72a5ef`, `a2a685cdaff03d6166dc7f45a017336574a0ff4f`. The current full validation is queued as run `46496414858`; no source-aligned Table 2/NB4/OOS results are claimed until it passes.

- Canonical U.S. market replication rerun `46495632594` on the arithmetic-sum code completed successfully: compilation, focused tests, Tables 2/5 backtest, fixed-training cost validation, and convention audit all passed; result artifact `15413234334` uploaded. This validates the code change (the exact parity metrics above were already visible in the convention-audit artifact from `46494982817`). The separate 18-French-dataset rerun remains in progress.

- Corrected 18-dataset run `46495648697` completed successfully (all 18 French panels, focused tests, OOS backtest, artifact upload). Arithmetic-average Table 8 comparisons: TSM2 0.2123 vs 0.208; OPT2 0.5398 vs 0.506; DIF2 0.3276 vs 0.299; DSM4 0.5211 vs 0.496; OPT4 0.6548 vs 0.628; DIF4 0.1337 vs 0.132. Mean absolute per-dataset Sharpe errors: 0.0099, 0.0377, 0.0260, 0.0276 for TSM2/OPT2/DSM4/OPT4. This is close but not exact: the TSM baseline and 4-state improvement replicate well; optimized Sharpe levels remain ~0.025–0.034 above paper. The corrected results and unresolved audit are recorded in `zakamulin_6376479_regime_optimal_18_dataset_spec.md`. Do not tune parameters to match the table.

- Follow-up Table 8 denominator audit: the 18-dataset code previously used the standard deviation of excess returns, whereas the U.S. Tables 2/5 replication and standard portfolio Sharpe definition use mean excess return divided by the standard deviation of total strategy returns. Updated the 18-dataset metrics to use `total = RF + portfolio excess` in the denominator and added a discriminating unit test. Full 18-dataset rerun is pending; previous Table 8 figures above are now diagnostic only. Commits `27a30b0b7c56acd875c4ffadb8f32aed401f2924`, `c0e7cd031f16bc9172fef5e47a06badd8ed068cf`.

- The first full source-aligned run `46496414858` passed compilation and all 26 focused tests, then failed at the data-builder stage because direct execution of `python data/pull_zakamulin_4217513_price_index.py` did not put the repository root on `sys.path`, so `data.ensure_cache` could not be imported. Added an explicit repository-root path bootstrap to the builder (`a43d4edfedf42aefa8c2244317a245f460805196`). The next run must validate the actual Schwert/NBER/Shiller downloads and price splice before results can be accepted.

- Table 8 total-return-volatility run `46497072093` passed all tests and the full 18-dataset OOS build. Its averages are TSM2 0.2128, OPT2 0.5417, DIF2 0.3289, DSM4 0.5228, OPT4 0.6573, DIF4 0.1345. The denominator change did not reduce the OPT-level discrepancy; per-dataset mean absolute errors are 0.0103 / 0.0394 / 0.0276 / 0.0300 for TSM2 / OPT2 / DSM4 / OPT4. Preserve this as a denominator sensitivity, and investigate whether Table 8 averages per-asset Sharpe ratios rather than the Sharpe of an equal-weighted diversified portfolio. Do not change weights to force table matching.

- Table 8 aggregation diagnostic added: compute OOS Sharpe separately for each of the 476 constituent portfolios (per dataset), then average those Sharpe ratios, alongside the existing Sharpe of the equal-weighted diversified portfolio. This directly tests whether the paper's Table 8 averages individual asset Sharpe ratios rather than portfolio-level Sharpe. No strategy weights or returns are altered. Tests cover the one-period lag and total-return-volatility denominator. Full French-data rerun pending.

- The source-aligned 4217513 run `46497466272` completed successfully with 26 focused tests passed and uploaded artifact `15415506849`. Exact P&S chronology counts are now 29 bull / 30 bear; mean durations 24.97 / 15.73 months (paper 23.56 / 16.07), minima 4 / 5 (paper 4 / 5), maxima 71 / 43 (paper 73 / 44). With total-return market data, state means/vols are bull +26.94% / 15.76%, bear -18.51% / 18.38%, versus paper +25.11% / 16.27%, -24.00% / 17.86%. NB MLE remains q=3 for both states, not q=4. The one-month source-aligned run confirms the chronology but not the conditional return-moment/NB fit.
- Added a diagnostic to calculate conditional moments from the price-only price-index returns within the already dated phases, while separately retaining the total-return panel moments. The composite source-splice months (Jan-1871 and Jan-1957) are excluded from the price-return moment sample because the cross-source monthly return is not observed. This tests whether Table 2's return moments were calculated on capital gains rather than dividend-inclusive total returns; strategy OOS returns remain total-return based. Commits `df55baf437b7864537970f13b02f1c4370c0d7fe`, `173eede580390a457964f3c2e2cb8aa57e09e6e5`, `54b0c454ef125b962e82e24b7f422f1f6e3ae45c`. Revalidation pending.

- Price-only return-moment diagnostic completed (workflow `46498132174`, artifact `15416125211`). Using price-index returns within the already fixed P&S phases gives bull +21.63% / 12.71% vol and bear -23.91% / 14.02% vol, versus paper +25.11% / 16.27% and -24.00% / 17.86%. This nearly matches the bear mean but materially understates volatility and gives a lower bull mean. The dividend-inclusive total-return panel gives bull +26.94% / 15.76% and bear -18.51% / 18.38%. Thus neither return source reproduces all four Table 2 moments; the source-aligned phase counts/durations are robust, but conditional return-moment parity remains open. NB MLE q3/q3 also remains distinct from paper q4/q4. The price-return series excludes the two source-splice months (Jan-1871, Jan-1957) from moment calculations.

- Per-asset aggregation diagnostic run `46497852539` completed successfully (focused tests, 18 French panels, OOS backtest, artifacts). Mean per-asset Sharpe across datasets: TSM2 0.1577, OPT2 0.4381, DSM4 0.3591, OPT4 0.4628, materially below Table 8 averages; therefore the paper is not simply reporting the average of constituent-asset Sharpes under this implementation. Keep the diversified equal-weighted portfolio Sharpe as the primary interpretation; residual Table 8 optimized-level gap remains unresolved. See `zakamulin_6376479_regime_optimal_18_dataset_spec.md`.

- Final P&S return-diagnostic regression run `46498177006` completed successfully after the fallback-series guard and source-label tests were added (all focused tests, source builder, OOS backtest, and artifact upload passed). The price-only return moments are those reported above. Fixed-paper NB(4) U.S. OOS remains: CAGR 10.40%, vol 11.34%, Sharpe 0.5521, MaxDD -24.33%; 10-month SMA 11.11%, 12.04%, 0.5805, -24.33%; 12-month MOM 11.33%, 13.04%, 0.5611, -29.85%; buy-and-hold 12.67%, 15.55%, 0.5714, -50.31%. The paired Sharpe tests are not significant (NB4 vs SMA one-sided p=0.696; NB4 vs B&H p=0.569; NB4 vs MOM p=0.541). Thus the NB4 overlay improves drawdown versus buy-and-hold but does not beat 10M SMA or MOM on Sharpe in this reconstruction. Treat as a valid exploratory replication, not promotion-ready until the Table 2 moment/NB MLE discrepancies are resolved.


### SSRN 6792618 — MaxDD convention audit added (2026-11-30)

- The full-text 30-industry baseline still matches the paper's mean excess return, volatility, and Sharpe closely; the passive equal-weight benchmark matches all reported statistics including MaxDD. The strategy MaxDD remains -23.75% vs paper -20.92%, so the residual is isolated to the strategy equity path.
- Added `drawdown_convention_audit` to `research/sandbox/zakamulin_indrot_fulltext.py`. It reports MaxDD under total-return wealth with/without explicit initial capital, excess-return wealth with/without initial capital, and the existing `AlgoResult` equity curve, plus peak/trough dates. This is a diagnostic only; it does not change weights, signals, or execution.
- Added a regression test for the initial-capital convention, included the test path in the workflow triggers, and added the audit CSV to the French-data workflow artifact. Commits `89d7598e5d8c0770a9c119616aa1f21b9fae3ef7`, `49870a4a486717f05aeace983f1c65d24277d071`, `b673d05e5d9fef261967c83d82dc363269dfe977`. Full French-data validation pending.

- Denominator source check: the 637 full-text spec states that Table 8 strategy returns are weighted **excess returns**, so the canonical Sharpe denominator is the standard deviation of that excess-return stream. Reverted the Table 8 primary metric to excess-return volatility; total-return-volatility metrics remain separately reported as a sensitivity. Per-asset Sharpe diagnostics now use the same excess-return convention. The total-vol run did not resolve the gap. A fresh full 18-dataset validation is pending.

- The first 6792618 drawdown audit completed successfully (workflow `46499099347`, artifact `15415997324`). For the 30-industry paper long-short strategy, total-return MaxDD with/without an initial-capital point is -23.7537% either way; excess-return wealth MaxDD is -26.9034%; `AlgoResult` equity MaxDD matches total-return wealth at -23.7537%. The maximum drawdown runs from Jan-2018 to Mar-2020. Thus neither the initial-capital nor excess-vs-total convention explains the paper's -20.92% figure; the discrepancy is in the strategy path or another implementation/data convention. The 48-industry extension gives -18.97% MaxDD.
- That run also exposed a reporting bug: `monthly_stats_v2` received an equity path extending to Sep-2026 although the paper OOS return slice ends Dec-2025. Added `oos_equity_window` to clip both strategy and passive equity paths at OOS_END while retaining the Dec-1989 anchor, with a regression test. This fixes reported CAGR/end date, not strategy returns. Commits `0529fe71a1637b90fc80c1d78eb24c2e211f7374`, `9ba7fcddc6f93d89893184063a8aed54c7af1c38`. Full workflow rerun pending.

- Final 637 Table 8 run `46499530709` passed compile/tests and the full 18-dataset OOS build (artifact `15417111142`). Canonical excess-vol Sharpe averages: TSM2 0.2123, OPT2 0.5398, DSM4 0.5211, OPT4 0.6548; paper values 0.208, 0.506, 0.496, 0.628. OPT-level residuals remain +0.025 to +0.034; 4-state improvement is close (+0.0017). Current per-asset mean Sharpes under the paper excess-vol convention are 0.1576 / 0.4400 / 0.3585 / 0.4618, so Table8 is not the average of individual asset Sharpes. A 1998–2024 horizon sensitivity gives 0.2144 / 0.5372 / 0.5058 / 0.6425, reducing but not eliminating the 4-state gaps. Full detail in the 18-dataset spec. No parameter tuning performed.

- Follow-up 4217513 Table 2 diagnostic: added conditional moments from **market excess returns** (market total return minus the aligned risk-free return), alongside the already reported total-return and price-only moments. This tests the third plausible return convention used in the paper's market-regime model. A synthetic test verifies that subtracting a constant risk-free return changes annualized mean by exactly 12×RF while leaving volatility unchanged. Commits `a8e7f6b4f9f7ae07a7af5f1c49b9a636f651130c`, `7b3082b08f172cb10ab901967e92f049a245b975`. Full source-aligned rerun pending.

- Added `zakamulin_6792618_oos_drawdown_path.csv` to the research workflow artifact. It records the monthly 30-/48-industry long-short OOS total/RF/excess returns, equity, drawdown, and executed net/gross/long/short/cash exposures; executed weights are explicitly shifted one month. Added a regression test for the lag and path calculations. Commits `49257efb9db048b491b44d24863899d03f88889f`, `12e8104071e8b21ee5a4c034aa67e44f843388d9`, `068d1877a5d6c85dd350e61ab8f0d6addc03d189`. The next full French workflow will export the path for the Jan-2018 to Mar-2020 drawdown investigation.

- The first excess-return moment diagnostic run `46500401612` passed compilation but the focused tests caught a missing `has_risk_free` variable in the calibration function's sample-column setup. The function's existing `.copy()` loader had not matched the earlier patch. Corrected it to explicitly detect and align `risk_free_return` when present, while preserving synthetic fallback tests without RF. Commit `e810203a6ea97c13eeb42ecb2b8e246188b98cb7`. The next 4217513 run will revalidate the diagnostic and backtest.

- NB Table 3 estimation-window correction: the prior code fit duration MLE on the 1875–1974 Table 2 window. Table 3 p values imply duration means near q/p ≈28.0 months (bull) and 20.8 months (bear), distinct from Table 2's 23.56/16.07. The NB duration distribution is now fit on all completed P&S phases across the full 1835–1997 price history, while Table 2 state moments/counts remain restricted to 1875–1974. Added a synthetic regression test that verifies NB sample scope extends beyond the Table 2 window. Commits `7a6ba18411ed5ba009adf2db7a6373d134847a6f`, `0c5d5f49e60d8313abf20ce5bd5fc50d230a7284`. This is a material methodology correction; the new full-history NB fit must be validated against Table 3 before claiming q=4 parity.

- Final 6792618 OOS-clipped path run `46500620527` passed the full French-data suite; artifact `15419960509`. Correct Dec-2025 30-industry metrics are CAGR 12.61%, mean excess 9.99%, vol 12.16%, Sharpe 0.82, MaxDD -23.75%; passive benchmark MaxDD -52.96%; 48-industry long-short extension MaxDD -18.97%. The drawdown path confirms peak Jan-2018/trough Mar-2020; large losses occurred Oct-2018 (-7.36%, net exposure1.0), Dec-2018 (-8.48%, net0.867), May-2019 (-7.94%, net1.0), Feb-2020 (-8.41%, net1.0), Mar-2020 (-6.88%, net0.533). The -20.92% paper MaxDD gap remains unexplained at the exact neighbor/weight-path level; no timing or parameter tuning was applied. See `zakamulin_industry_state_similarity_spec.md`.

- NB Table 3 likelihood parameterization corrected. The paper's q-state expanded Markov model uses the count of self-transition months before q state advances, i.e. NB failures-before-q-successes with PMF `C(n+q-1,n) p^q (1-p)^n`, support n≥0. For observed phase-duration mean m, `p=q/(q+m)`; observed failure mean is `q(1-p)/p=m`, and total expanded-chain sojourn is `q/p=q+m`. This permits q=5/6 even when the shortest observed P&S phase is 4/5 months and explains the Table3 p values (q4 p=.143/.192 imply total sojourn 27.97/20.83 and observed phase durations 23.97/16.83). The prior shifted NB likelihood and q≤minimum-duration restriction were not paper-faithful. Updated both theoretical and empirical NB fitters and tests. Commits `4c4eb7d20d2a7f7dbab1020dad34a46a6a322d7f`, `6f58bff5ff08e8abfbf7a2a66e94148198ce4562`, `9ac7c0a764b711e498c8035ffa5ad7e7e743e3a3`, `7ba4d4d99260fef180340d98a027030994df77fb`. Revalidation pending.

- 6792618 strict Ruff CI caught unsorted imports in the new OOS path test module (the French backtest itself passed). Reordered imports alphabetically; commit `f316f804e1bec12f8ee2ee22caee08610878ece9`. A fresh strategy-only CI run is triggered by this test-file change.

- Corrected NB count-of-failures full-history run `46502313561` passed all focused tests, source builder, OOS backtest, and artifact upload (`15418682563`). Full 1835–1997 P&S duration sample has 46 bull/46 bear phases, means25.26/15.26, min4/4. NB MLE now q3 bull p=.1062 and q4 bear p=.2077; paper q4/q4 p=.143/.192. The q4 candidate p values from our data are .1367/.2077. Thus the corrected parameterization resolves the q5/6 support issue and materially improves the fit interpretation, but q selection/probability parity is still not exact. Table2 1875–1974 excess-return moments are bull +24.11% / 15.80%, bear -21.95% / 18.39%, closer to the paper than total-return or price-only moments. Counts 29/30 and minimum durations 4/5 match; durations 24.97/15.73 vs paper23.56/16.07. No forced q4 tuning. See the 4217513 spec.

- Final 6792618 rerun `46502530052` passed the complete French-data research suite; artifact `15418733019`, SHA-256 `54cd0b4fbfaa4b1a2686c9f8edddb29dafe3034cfd77de1c3a629e0f988428e1`. OOS stats now end Dec-2025; monthly drawdown path covers 432 months each for 30/48-industry universes. Strategy-only CI `46502529995` passed the one-month lag/path tests and Ruff/code quality passed after import sorting. MaxDD residual remains -23.75% vs paper -20.92%; all other 30-industry baseline metrics remain close.

- NB estimation-window scope is now explicitly under comparison. The prior inference that Table 3 necessarily uses the full 1835–1997 P&S chronology is not proven: Table 3 q4 probabilities also imply observed failure-count means close to the 1875–1974 Table 2 phase means. The empirical output now reports corrected NB count-failures fits separately for Table 2's 1875–1974 phases and the full 1835–1997 chronology. Full-history q3 bull/q4 bear remains one diagnostic, not yet the paper's Table 3 result. Commit `8d8c97d9ae7d6f3d07f029520c7ac984a17a3bfe` (dual-scope output) and `c7aaf2f0768c350cee2bfdfde3f9f036187845b0` (scope regression test). Revalidation pending.

- Dual-scope 4217513 NB comparison run `46503723799` passed the full workflow and tests; artifact `15417874759`. Corrected NB MLE on the 1875–1974 Table2 window: q3 bull p=.1073, q4 bear p=.2027; q4 candidates p=.1381/.2027. On the full 1835–1997 chronology: q3 bull p=.1062, q4 bear p=.2077; q4 candidates p=.1367/.2077. Table2-scope q4 p values are closer to paper q4 p=.143/.192, so 1875–1974 is the more plausible Table3 estimation window, but MLE still chooses q3 for bull. q3 vs q4 bull loglik difference is only 0.187 (-115.751 vs -115.938); keep the paper's fixed q4/q4 OOS parameters and report the empirical fit honestly. See 4217513 spec.
