# SSRN 4282126 — Optimal Trend-Following With Transaction Costs

## Full-text source

Valeriy Zakamulin and Javier Giner, revision March 18, 2023, SSRN 4282126. Full extracted PDF: docs/literature/zakamulin/zakamulin_2023_optimal_trend_following_transaction_costs_ssrn4282126.pdf.

## Paper's investable rule

The strategy switches between the risky small-stock portfolio and the risk-free asset. The position at t is determined from the prior close's indicator:

\[
R_t = \begin{cases}r_t,& I_{t-1}(s,l)>0\\r_{f,t},&\text{otherwise.}\end{cases}
\]

The paper defines the SMA return indicator as

\[
I^{SMA}_t(n)=\frac{1}{n+1}\sum_{i=0}^{n-1}(n-i)r_{t-i}
\]

and the SMA-crossover indicator as

\[
I^{SMAC}_t(s,l)=I^{SMA}_t(l)-I^{SMA}_t(s).
\]

The price-based equivalent is fast s-day SMA minus slow l-day SMA. The empirical study fixes the slow window at 25 trading days and searches 1 <= s <= 13 for the short window that maximizes the historical Sharpe ratio at each transaction-cost level.

## Costs and evaluation

- One-way proportional transaction cost tau is charged when the risky/cash position changes.
- Evaluate at tau in {0, 0.1%, ..., 1.0%} (retain the paper's reported 0%, 0.25%, and 1% theoretical points).
- Compare buy-and-hold, the 25-day SMA rule, and the optimized s-by-25 SMA crossover.
- The paper's empirical data are daily value-weighted returns on the bottom quintile (20%) of U.S. stocks sorted by market capitalization, plus RF, January 1952–December 2021.
- Paper-reported historical break-even costs: 0.65% for 25-day SMA and 0.95% for the optimized crossover. The theoretical break-even estimates are 0.425% and 0.875%, respectively.

## Data mapping and caveats

The repository's Ken French daily 5-size-portfolio cache used for SSRN 7116239 has an exact Lo 20 bottom-quintile series and daily RF. Reuse those sources; do not substitute the 10th size decile or an equal-weighted small-stock proxy. Record the French data vintage and confirm the sample begins in January 1952. The paper's reported empirical exercise is a full-sample historical optimization, not a clean untouched holdout. Report it as such and add a separate chronological robustness split without presenting that split as the paper's original result.

## Implementation checklist

1. Reuse the exact Lo 20 value-weighted daily series and daily RF.
2. Build a positive wealth/price index from daily total returns; signal at close t, apply position to return t+1.
3. Implement SMA(25) and SMA(s)-SMA(25), s=1,...,13, with warm-up rows unavailable.
4. Charge one-way tau * abs(w_t-w_(t-1)) against strategy wealth when position changes; verify equivalence to the paper's reversal-cost convention.
5. For each tau, select s by in-sample Sharpe, and separately report the selected s, CAGR, Sharpe, turnover, cost drag, and drawdown.
6. Test signal/execution lag, exact Lo 20 mapping, transaction-cost arithmetic, and no-lookahead in the signal.
7. Keep the code in research/sandbox/; do not add a production registry entry before paper-vs-code reconciliation.

## Exact theory audit — 2026-11-29

The full 2023 journal PDF was inspected through Section 8. The paper's theory is now explicitly represented in code, separately from its historical SMA-crossover experiment.

### AR(25) calibration and theoretical model

- The daily return process is AR(25), with linearly declining coefficients:
  `phi_i = b * (p-i+1)`, `b = 2*kappa/[p(p+1)]`, `p=25`, `kappa=0.35`.
- Annual parameters: risky mean 15.5%, risky volatility 27%, risk-free rate 4%; the paper assumes 250 trading days per year.
- For a normalized return-weight vector theta (sum(theta)=1), construct P(n,n), Q(n,n), and P(n,p) from the theoretical AR autocorrelation function.
- Indicator autocorrelation: `Gamma1 = theta' Q theta / (theta' P theta)`.
- Reversal probability under the paper's zero-indicator-mean approximation: `P(Rev)=1/2 - asin(Gamma1)/pi`.
- Expected transaction cost: `tau * P(Rev)`; transaction-cost variance: `tau^2 * P(Rev) * (1-P(Rev))`.
- The paper's Monte Carlo evidence supports `Cov(R,TC) approximately 0`; the implemented Sharpe approximation therefore uses `Var(R)+Var(TC)`.
- The expected strategy return and variance use the paper's bivariate-normal closed forms (Eqs. 38-45). Direct numerical optimizers maximize expected return and Sharpe subject to sum(theta)=1 (Eqs. 46-47).
- A second, fast theoretical optimizer searches SMA crossover short return windows s=0,...,13 against the fixed 25-return slow window. This is the paper's low-dimensional approximation to the 25-weight direct optimization.

### Exact timing and cost conventions

- The paper's standard price SMA(n) includes today's price and n-1 prior prices; it corresponds to the paper's I_SMA(n-1) return indicator. Therefore SMA(25) uses 24 return lags, and the paper explicitly notes SMA(25) is equivalent to SMAC(1,25). The empirical crossover search is price windows s=1,...,13 against slow window 25. In return-weight form, SMAC(s,25) uses I_SMA(24)-I_SMA(s-1).
- Position decided from close t is applied to return t+1.
- A one-way cost tau is **subtracted additively** from the strategy return on a position reversal only. Cash itself is cost-free. Do not use multiplicative NAV haircut arithmetic for the paper's Eq. (19)-(20).
- The empirical study selects s in 1,...,13 on the full January 1952–December 2021 sample; this is an in-sample historical search, not an untouched holdout. The repository additionally reports a 1952–1986 / 1987–2021 chronological robustness split, clearly separated from the paper result.
- Daily metrics and Table 1 moments use 250 trading days per year, as stated in the paper.

### Current implementation

- Code: `research/sandbox/zakamulin_transaction_cost_trend.py`.
- Data: exact French value-weighted bottom size quintile (Lo 20) and French daily RF; a separate equal-weighted Lo 20 parser/cache is used only as a source-parity diagnostic, never as a replacement.
- Theory outputs: `zakamulin_4282126_theoretical_smac_grid.csv`, direct-optimizer metrics and direct-optimizer weights.
- Empirical outputs: full-sample selected crossover, 25-return SMA, buy-and-hold, input moment audit, and chronological holdout.
- Focused tests cover the price/return window mapping, s=0 case, additive reversal cost, one-period execution lag, source parser separation, and AR(25)/Sheppard reversal/theoretical Sharpe equations.

**The full empirical workflow has run, but this is not yet a paper replication.** Workflow [46267537903](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46267537903) passed the 7116239 forecast tests, built 21 French daily return series, executed this trend/cost backtest, and uploaded the combined results artifact. The source-moment parity check reveals a material mismatch (see below); do not promote the headline backtest returns as validated paper performance. The paper's reported empirical break-even costs are 0.65% for SMA(25) and 0.95% for the optimized crossover; theoretical break-even values are 0.425% and 0.875%.

### Theoretical figure checks and remaining numerical discrepancy

The direct AR(25) optimizer now reproduces the paper's distinctive weight shapes: the no-cost solution peaks at lag 0, the 0.25% solution peaks at lag 6, and the 1% solution peaks at lag 9. The 0.25% direct-optimum shape is also closely approximated by the paper's SMAC(7,25) return weights, which peak at lag 6. The fast SMA approximation searches the paper's stated price-window range s=1,...,13.

The current analytical model's computed break-even costs still need to be compared carefully with Figure 10: the paper reports 0.425% for SMA(25) and 0.875% for the optimized crossover. Do not force the results by multiplying transaction costs or changing return assumptions. If the workflow retains a mismatch after the price-window correction, report it as a theoretical-model discrepancy and inspect the implementation of the expected-return/variance formulas and the annual parameter convention.


## Empirical run and source-parity warning — 2026-11-29

The combined workflow produced a 1952-01-02 to 2021-12-31 sample (17,641 daily observations). The French value-weighted Lo 20 proxy has annualized mean return 12.86%, annualized volatility 15.97%, skew -0.7638, and excess kurtosis 13.84, compared with the paper's 15.46%, 27.12%, +0.79, and 1.54. The equal-weighted Lo 20 proxy is 23.27% mean, 13.65% vol, skew -0.7492, and excess kurtosis 14.70. Neither matches the paper's Table 1 moments. The proxy mismatch is large enough that the strategy performance cannot be described as a paper replication.

Chronological robustness: choose the fast SMA window on 1952–1986 and freeze it for 1987–2021 (8,822 daily OOS observations). The selected fast window was 1 day for costs 0–0.4%, 2 days at 0.5–0.8%, and 3 days at 0.9–1.0%. At zero cost, CAGR 18.56%, excess Sharpe 1.233, MaxDD -36.62%; at 0.1% one-way cost, CAGR 16.22%, Sharpe 1.068, MaxDD -40.44%; at 0.25%, CAGR 12.79%, Sharpe 0.819, MaxDD -46.08%; at 0.5%, CAGR 9.11%, Sharpe 0.541, MaxDD -52.40%; at 1.0%, CAGR 2.46%, Sharpe 0.034, MaxDD -82.70%. This is a useful cost-sensitivity diagnostic, but the input distribution mismatch dominates interpretation.

Next: identify the exact small-stock series/vintage used in the paper and reproduce Table 1 moments before interpreting or optimizing the SMA crossover. Preserve the current French VW and EW variants as diagnostics only; do not silently substitute EW for VW. Keep the strategy in the sandbox.


## FIZ-vintage validation — 2026-11-30

A separate parser/cache now downloads the official December-2024 historical French archives (CRSP FIZ) and retains VW, EW, and RF series separately. The runner compares the pinned FIZ vintage with the current library series. Workflow [46556421845](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46556421845) passed: 16 focused tests, FIZ source build, both-vintage backtest, and result-artifact upload.

**The FIZ comparison did not resolve the Table 1 mismatch.** Over 1952-01-02 through 2021-12-31 (17,641 daily observations):

| Series / vintage | Annualized mean | Annualized vol | Skew | Excess kurtosis |
|---|---:|---:|---:|---:|
| FIZ value-weighted Lo 20 | 12.75% | 15.95% | −0.763 | 13.85 |
| Current value-weighted Lo 20 | 12.86% | 15.97% | −0.764 | 13.84 |
| FIZ equal-weighted Lo 20 | 22.86% | 13.64% | −0.753 | 14.74 |
| Paper Table 1 | 15.46% | 27.12% | +0.79 | 1.54 |

The FIZ and current value-weighted series are nearly identical, so the discrepancy is not explained by the 2025 FIZ-to-CIZ transition. The equal-weighted series also does not match and is not the paper's stated value-weighted portfolio. Do not relabel one as the paper series or tune the strategy to force a match. The paper's data description and stated French source are not sufficient to explain these moments; the original authors' precise file/series selection or data-processing convention remains an open replication blocker.

The chronological holdout (fast SMA window selected only on 1952–1986, held fixed for 1987–2021) using the FIZ series reports:
- zero one-way cost: CAGR 18.37%, excess Sharpe 1.223, MaxDD −38.45%;
- 10 bp one-way: CAGR 16.04%, Sharpe 1.058, MaxDD −42.28%;
- 50 bp one-way: CAGR 7.15%, Sharpe 0.393, MaxDD −68.74%;
- 100 bp one-way: CAGR 2.27%, Sharpe 0.017, MaxDD −83.26%.

These are implementation diagnostics on the available French series, not paper-replication performance claims. The full-sample parameter search remains in-sample and must not be interpreted as an OOS result. Keep the implementation in the research sandbox until the source-series discrepancy is resolved.


### Universe-definition lead from source cross-check — 2026-12-09

A fresh cross-check of the published article confirms the wording: the authors describe a value-weighted portfolio of the bottom quintile of *all firms in the aggregate U.S. stock market*, sorted by market capitalization. The standard Ken French five-size-portfolio construction uses NYSE market-equity breakpoints, even though the resulting portfolios include NYSE, AMEX and NASDAQ stocks. That is not necessarily the same universe as recomputing the 20th-percentile breakpoint over all eligible U.S. firms. This is now the leading, testable explanation for why the French Lo20 daily moments (negative skew and very high excess kurtosis) do not resemble Table 1 (positive skew and modest excess kurtosis).

This remains a hypothesis, not a solved replication. Do not simply substitute an EW series or infer that an all-exchange breakpoint will match. Next source-level work is to inspect the raw December-2024 FIZ daily archive's other size-sorted sections and documentation, identify whether it offers a portfolio using all-stock breakpoints or only NYSE breakpoints, and if not, determine whether the paper's authors used a CRSP-defined all-stock quintile. Rebuild the bottom quintile only from an authorized CRSP panel with the paper's value-weighting and membership rules; compare the four Table 1 moments and dates before rerunning strategy results. The archived workflow artifact confirms the current French VW Lo20 moments are 12.75% mean / 15.95% vol / -0.763 skew / 13.85 excess kurtosis; no source series has been selected by closeness.

Primary-source links: SSRN full text https://ssrn.com/abstract=4282126; French portfolio construction notes https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library/det_port_form_sz.html. The French notes describe NYSE breakpoints, while the paper's wording does not explicitly say whether its quintile cutpoints are NYSE-only or all-market. Thus the precise breakpoint convention remains unresolved.
